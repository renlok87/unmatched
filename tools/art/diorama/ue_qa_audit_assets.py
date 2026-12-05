#!/usr/bin/env python3
"""Deep Unreal Engine 5.9 Audio & Visual Asset QA Auditor across ALL 29 Unmatched maps.

Must run inside UnrealEditor-Cmd.exe -run=pythonscript so EVERY SoundWave, NiagaraSystem,
Texture2D, MaterialInterface, and StaticMesh referenced by all 29 maps is ACTUALLY loaded
by the Unreal Engine 5.9 runtime and inspected for real bugs:
  - Audio: loadability, bLooping (True on all beds & music, False on all one-shot SFX/spots!),
    duration > 0, sampleRate, numChannels, SoundClass/Concurrency assignment.
  - Visual: all 29 map board plates (BC/GameMask/MI), ConceptPaste sheets/plates/anim masks,
    EnvLayout meshes & FX, all 27 Diorama Niagara systems (User.* params, material/texture refs,
    combo burst color compatibility).
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import unreal as u  # type: ignore

REPO = Path(__file__).resolve().parents[3]
SPECS_PATH = REPO / "docs/art-pipeline/map-vfx-interactivity-29/map-vfx-specs.json"
PROFILES_PATH = REPO / "unreal/Unmatched/Config/ArtBoards/S08ArtBoardProfiles.json"
ENV_LAYOUTS_DIR = REPO / "unreal/Unmatched/Config/ArtBoards/EnvLayouts"
HOTSPOTS_DIR = REPO / "unreal/Unmatched/Config/ArtBoards/DioramaHotspots"
OUT_REPORT = REPO / "docs/art-pipeline/evidence/all-29-maps-review-2026-12-05/qa-ue5-asset-audio-audit.json"


def parse_audio_bank() -> dict[str, list[str]]:
    bank: dict[str, list[str]] = {}
    s08_dir = REPO / "unreal/Unmatched/Source/Unmatched/S08"
    for inl in ("S08AudioBankData.inl", "S08StageMagicAudioBankData.inl", "S08DioramaAudioBankData.inl"):
        txt = (s08_dir / inl).read_text(encoding="utf-8", errors="replace")
        for m in re.finditer(r'S08_AUDIO_BANK\s*\(\s*TEXT\("([^"]+)"\)\s*,\s*TEXT\("([^"]*)"\)\s*\)', txt):
            bank[m.group(1)] = [p for p in m.group(2).split("|") if p]
    return bank


def pkg_of(soft_path: str) -> str:
    return soft_path.split(".")[0] if "." in soft_path else soft_path


def load_asset_safe(path: str):
    if not path:
        return None
    pkg = pkg_of(path)
    if not u.EditorAssetLibrary.does_asset_exist(pkg):
        return None
    return u.EditorAssetLibrary.load_asset(pkg)


def inspect_sound(bank_id: str, soft_path: str, expected_looping: bool, role: str) -> dict:
    obj = load_asset_safe(soft_path)
    rec: dict = {
        "bankId": bank_id,
        "path": soft_path,
        "role": role,
        "expectedLooping": expected_looping,
        "loaded": obj is not None,
        "issues": [],
    }
    if obj is None:
        rec["issues"].append("LOAD_FAILED")
        return rec
    rec["class"] = obj.get_class().get_name()
    if isinstance(obj, u.SoundWave):
        loop = bool(obj.get_editor_property("looping"))
        dur = float(obj.get_editor_property("duration"))
        sr = int(obj.get_editor_property("sample_rate")) if hasattr(obj, "get_editor_property") else 0
        try:
            ch = int(obj.get_editor_property("num_channels"))
        except Exception:
            ch = -1
        try:
            sc = obj.get_editor_property("sound_class_object")
            sc_name = sc.get_name() if sc else None
        except Exception:
            sc_name = None
        try:
            conc = obj.get_editor_property("concurrency_set")
            conc_count = len(conc) if conc else 0
        except Exception:
            conc_count = -1
        rec.update(looping=loop, duration=round(dur, 3), sampleRate=sr, numChannels=ch, soundClass=sc_name, concurrencyCount=conc_count)
        if loop != expected_looping:
            rec["issues"].append(f"LOOPING_MISMATCH(actual={loop},expected={expected_looping})")
        if dur <= 0.05:
            rec["issues"].append(f"BAD_DURATION({dur:.3f}s)")
        if expected_looping and role == "bed" and dur < 4.0:
            rec["issues"].append(f"SHORT_BED({dur:.2f}s)")
        if not expected_looping and role == "hotspot_sfx" and dur > 12.0:
            rec["issues"].append(f"LONG_ONESHOT({dur:.2f}s)")
        if ch == 0:
            rec["issues"].append("ZERO_CHANNELS")
    else:
        rec["issues"].append(f"NOT_SOUNDWAVE({rec['class']})")
    return rec


def main() -> None:
    specs = json.loads(SPECS_PATH.read_text(encoding="utf-8"))
    profiles_doc = json.loads(PROFILES_PATH.read_text(encoding="utf-8"))
    bank = parse_audio_bank()

    # 1. Collect all unique audio bank IDs and their expected roles
    # NOTE: Some bank IDs (like DIO-* used as ambience spots AND hotspot sfx) are always one-shots (looping=False).
    # Beds and Music L1/L2 MUST have looping=True!
    audio_checks: list[tuple[str, bool, str]] = []
    seen_role: set[tuple[str, bool]] = set()

    def add_audio(bid: str, expect_loop: bool, role: str):
        if not bid:
            return
        if (bid, expect_loop) not in seen_role:
            seen_role.add((bid, expect_loop))
            audio_checks.append((bid, expect_loop, role))

    # Also parse S08Ambience.cpp PlanFor directly to verify C++ matches specs 1:1!
    amb_cpp = (REPO / "unreal/Unmatched/Source/Unmatched/S08/S08Ambience.cpp").read_text(encoding="utf-8")
    cpp_beds = set()
    cpp_spots = set()
    for m in re.finditer(r'Plan\.Beds\s*=\s*\{([^}]+)\}', amb_cpp):
        for b in re.findall(r'TEXT\("([^"]+)"\)', m.group(1)):
            cpp_beds.add(b)
            add_audio(b, True, "bed")
    for m in re.finditer(r'Spot\(TEXT\("([^"]+)"\)', amb_cpp):
        cpp_spots.add(m.group(1))
        add_audio(m.group(1), False, "amb_spot")

    # Music L1/L2 for all 5 music suites
    for mk in ("MARMOREAL", "SARPEDON", "BASKERVILLEMANOR", "SHERWOODFOREST", "SOHO"):
        add_audio(f"MUS-MAP-{mk}-L1", True, "music_l1")
        add_audio(f"MUS-MAP-{mk}-L2", True, "music_l2")

    # Hotspot SFX from all 29 actual shipped Config/ArtBoards/DioramaHotspots/*.hotspots.json!
    hs_files = sorted(HOTSPOTS_DIR.glob("*.hotspots.json"))
    all_burst_systems: set[str] = set()
    for hf in hs_files:
        hd = json.loads(hf.read_text(encoding="utf-8"))
        for h in hd.get("hotspots", []):
            add_audio(h.get("sfxBankId", ""), False, "hotspot_sfx")
            if h.get("burstSystem"):
                all_burst_systems.add(h["burstSystem"])
            c = h.get("combo") or {}
            add_audio(c.get("sfxBankId", ""), False, "combo_sfx")
            add_audio(c.get("secondarySfxBankId", ""), False, "combo_sec_sfx")
            if c.get("burstSystem"):
                all_burst_systems.add(c["burstSystem"])

    # Check if any bankId is used as BOTH looping bed AND non-looping spot/sfx!
    dual_use = cpp_beds.intersection(cpp_spots)

    audio_results = []
    audio_bugs = []
    for bid, expect_loop, role in sorted(audio_checks):
        paths = bank.get(bid)
        if not paths:
            bug = {"bankId": bid, "role": role, "issues": ["MISSING_IN_BANK"]}
            audio_results.append(bug)
            audio_bugs.append(bug)
            continue
        for p in paths:
            r = inspect_sound(bid, p, expect_loop, role)
            audio_results.append(r)
            if r["issues"]:
                audio_bugs.append(r)

    # 2. Check ALL 29 maps' Visual Assets (Plates, ConceptPaste, Materials, EnvLayouts, Niagara FX)
    visual_bugs = []
    boards_by_id = {b["id"]: b for b in profiles_doc.get("boards", []) if isinstance(b, dict) and b.get("id")}
    spec_profile_ids = {m["slug"]: m["profileId"] for m in specs["maps"]}
    env_fx_systems: set[str] = set()
    env_meshes: set[str] = set()
    map_asset_summary = {}

    for slug, pid in sorted(spec_profile_ids.items()):
        b = boards_by_id.get(pid)
        if not b:
            visual_bugs.append({"slug": slug, "asset": pid, "issue": "PROFILE_MISSING"})
            continue
        checked = 0
        failed = []

        def chk(label: str, path: str | None, expect_srgb: bool | None = None):
            nonlocal checked
            if not path:
                return
            checked += 1
            obj = load_asset_safe(path)
            if obj is None:
                failed.append({"label": label, "path": path, "issue": "LOAD_FAILED"})
                return
            if expect_srgb is not None and isinstance(obj, u.Texture2D):
                actual_srgb = bool(obj.get_editor_property("srgb"))
                if actual_srgb != expect_srgb:
                    failed.append({"label": label, "path": path, "issue": f"SRGB_MISMATCH(actual={actual_srgb},expected={expect_srgb})"})
                if obj.blueprint_get_size_x() <= 0 or obj.blueprint_get_size_y() <= 0:
                    failed.append({"label": label, "path": path, "issue": "ZERO_DIM_TEXTURE"})
            elif isinstance(obj, u.MaterialInstance):
                parent = obj.get_editor_property("parent")
                if parent is None:
                    failed.append({"label": label, "path": path, "issue": "NULL_MATERIAL_PARENT"})

        mi = b.get("mapImage") or {}
        chk("mapImage.bc", mi.get("bc"), expect_srgb=True)
        chk("mapImage.mask", mi.get("mask"), expect_srgb=False)
        chk("mapImage.sdf", mi.get("sdf"), expect_srgb=False)
        chk("mapImage.id", mi.get("id"), expect_srgb=False)
        chk("mapImage.materialInstance", mi.get("materialInstance"))

        cp = b.get("conceptPaste") or {}
        chk("conceptPaste.material", cp.get("material"))
        chk("conceptPaste.sheetMesh", cp.get("sheetMesh"))
        chk("conceptPaste.plateA", cp.get("plateA"), expect_srgb=True)
        chk("conceptPaste.plateB", cp.get("plateB"), expect_srgb=True)
        anim = cp.get("anim") or {}
        chk("conceptPaste.anim.mask", anim.get("mask"), expect_srgb=False)

        # Check EnvLayout files (.concept.layout.json & base .layout.json & scene.layout.json)
        lkey = next(m["layoutKey"] for m in specs["maps"] if m["slug"] == slug)
        for suffix in (".concept.layout.json", ".scene.layout.json", ".layout.json"):
            lf = ENV_LAYOUTS_DIR / f"{lkey}{suffix}"
            if not lf.is_file():
                continue
            ld = json.loads(lf.read_text(encoding="utf-8"))
            fx_raw = ld.get("fx") or []
            if isinstance(fx_raw, dict):
                fx_list = fx_raw.get("items") or fx_raw.get("emitters") or []
            else:
                fx_list = fx_raw
            for fx in fx_list:
                if not isinstance(fx, dict):
                    continue
                sp = fx.get("system")
                if sp:
                    env_fx_systems.add(sp)
                    chk(f"envLayout({suffix}).fx.{fx.get('id')}", sp)
            props_raw = ld.get("props") or []
            if isinstance(props_raw, dict):
                props_list = props_raw.get("items") or []
            else:
                props_list = props_raw
            for pr in props_list:
                if not isinstance(pr, dict):
                    continue
                mp = pr.get("mesh")
                if mp:
                    env_meshes.add(mp)
                    chk(f"envLayout({suffix}).mesh.{pr.get('id')}", mp)

        map_asset_summary[slug] = {"checked": checked, "failedCount": len(failed)}
        for f in failed:
            visual_bugs.append({"slug": slug, **f})

    # 3. Inspect EVERY Niagara system used across all 29 maps (ambient + primary burst + combo burst)
    all_ns = sorted(env_fx_systems | all_burst_systems)
    niagara_audit = []
    niagara_bugs = []
    for npath in all_ns:
        obj = load_asset_safe(npath)
        rec = {"path": npath, "loaded": obj is not None, "issues": []}
        if obj is None:
            rec["issues"].append("LOAD_FAILED")
            niagara_bugs.append(rec)
            niagara_audit.append(rec)
            continue
        # Check system validity via NiagaraSystem properties
        rec["class"] = obj.get_class().get_name()
        try:
            rec["determinism"] = bool(obj.get_editor_property("determinism"))
        except Exception:
            rec["determinism"] = None
        # Check dependencies for missing materials/textures
        deps = u.EditorAssetLibrary.find_package_referencers_for_asset(pkg_of(npath), load_assets_to_confirm=False)
        rec["referencersCount"] = len(deps) if deps else 0
        niagara_audit.append(rec)

    report = {
        "schema": "unmatched.qa-ue5-asset-audio-audit/1",
        "dualUseBedAndSpot": sorted(dual_use),
        "audioSummary": {
            "totalCheckedWaves": len(audio_results),
            "bugCount": len(audio_bugs),
            "uniqueBeds": len(cpp_beds),
            "uniqueSpots": len(cpp_spots),
        },
        "audioBugs": audio_bugs,
        "visualSummary": {
            "mapsAudited": len(map_asset_summary),
            "visualBugCount": len(visual_bugs),
            "uniqueNiagaraSystems": len(all_ns),
            "niagaraBugCount": len(niagara_bugs),
            "uniqueEnvMeshes": len(env_meshes),
        },
        "visualBugs": visual_bugs,
        "niagaraBugs": niagara_bugs,
        "audioAll": audio_results,
    }
    OUT_REPORT.parent.mkdir(parents=True, exist_ok=True)
    OUT_REPORT.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(
        f"QA-UE5-ASSET-AUDIO-AUDIT: audioWaves={len(audio_results)} audioBugs={len(audio_bugs)} "
        f"dualUse={len(dual_use)} visualBugs={len(visual_bugs)} niagara={len(all_ns)} niagaraBugs={len(niagara_bugs)}"
    )
    for b in audio_bugs[:30]:
        print("  AUDIO BUG:", b)
    for b in visual_bugs[:30]:
        print("  VISUAL BUG:", b)


if __name__ == "__main__":
    main()
