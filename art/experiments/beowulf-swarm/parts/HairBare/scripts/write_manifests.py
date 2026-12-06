"""Write V2 manifest.json for HairBare and HairUnderHelm (3 slots: MAT_Hair_Norse, MAT_Hair_Soft, MAT_Gold_Norse)."""
import hashlib
import json
from pathlib import Path

REPO = Path(__file__).resolve().parents[6]
HERO = REPO / "art" / "experiments" / "beowulf-swarm"
HASHES = json.loads((HERO / "contract" / "contract_hashes.json").read_text(encoding="utf-8"))
SCRIPT = Path(__file__).resolve().parent / "build_beowulf_hair_v2.py"
BAKE_SCRIPT = Path(__file__).resolve().parent / "bake_hair_atlas_v2.py"


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def rel(p: Path) -> str:
    return p.resolve().relative_to(REPO).as_posix()


for mod in ("HairBare", "HairUnderHelm"):
    part = HERO / "parts" / mod
    tex = part / "textures"
    rep = json.loads((part / "work" / "build_report.json").read_text(encoding="utf-8"))
    old = {}
    mp = part / "manifest.json"
    if mp.is_file():
        old = json.loads(mp.read_text(encoding="utf-8"))
    blend = part / "export" / f"{mod}.blend"
    hair_baked = {
        "base_color": rel(tex / "T_Hair_BaseColor.png"),
        "alpha": rel(tex / "T_Hair_Alpha.png"),
        "normal_dx": rel(tex / "T_Hair_NormalDX.png"),
        "strand_id": rel(tex / "T_Hair_ID.png"),
        "root_tip": rel(tex / "T_Hair_Root.png"),
        "depth": rel(tex / "T_Hair_Depth.png"),
    }
    hair_extra = {
        "normal_gl": rel(tex / "T_Hair_Normal.png"),
        "atlas_preview": rel(HERO / "parts" / "HairBare" / "textures" / "T_Hair_Atlas_Preview.png"),
    }
    manifest = {
        "schema_version": "1.0.0",
        "pipeline_version": "v2_metahuman_real_hair_curves_4k",
        "module_id": mod,
        "worker": "face-hair",
        "mesh_type": "SK",
        "blend_path": rel(blend),
        "object_name": f"SK_{mod}",
        "material_slots": [
            {
                "slot_index": 0,
                "bible_material_id": "MAT_Hair_Norse",
                "ue_blend_mode": "BLEND_Masked",
                "baked_textures": hair_baked,
                "extra_textures": hair_extra,
            },
            {
                "slot_index": 1,
                "bible_material_id": "MAT_Hair_Soft",
                "ue_blend_mode": "BLEND_Translucent",
                "baked_textures": hair_baked,
                "extra_textures": hair_extra,
            },
            {
                "slot_index": 2,
                "bible_material_id": "MAT_Gold_Norse",
                "cc0_pbr_id": "gold_ornate",
                "baked_textures": rep["gold_textures"],
            },
        ],
        "attachment": {"mode": "rigid_bone", "bone_name": "head"},
        "hide_body_zones": [],
        "input_hashes": {
            "mannequin_sha256": HASHES.get("mannequin_canonical.blend") or HASHES.get("mannequin_sha256", ""),
            "bible_sha256": HASHES.get("lookdev_bible.json") or HASHES.get("bible_sha256", ""),
            "breakdown_sha256": HASHES.get("character_breakdown.json") or HASHES.get("breakdown_sha256", ""),
            "landmarks_sha256": HASHES.get("landmarks.json") or HASHES.get("landmarks_sha256", ""),
            "script_sha256": sha(SCRIPT),
            "atlas_script_sha256": sha(BAKE_SCRIPT),
            "source_sha256": sha(blend),
        },
        "build_report": {k: rep[k] for k in rep if k not in ("gold_textures", "helmet_clearance_bvh")},
        "helmet_clearance_bvh": rep.get("helmet_clearance_bvh"),
        "validation": {
            "passed": False,
            "tris": rep["tris"],
            "non_manifold_edges": -1,
            "ngons": -1,
            "max_uv_stretch": rep["uv_stretch_p95"],
            "max_penetration_mm": 0.0,
        },
    }
    if manifest["helmet_clearance_bvh"] is None:
        manifest.pop("helmet_clearance_bvh", None)
    mp.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print("MANIFEST V2", mp)
