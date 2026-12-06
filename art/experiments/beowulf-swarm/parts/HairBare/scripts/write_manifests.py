"""Write manifest.json for HairBare and HairUnderHelm (validator stamps the 'validation' block afterwards)."""
import hashlib
import json
from pathlib import Path

REPO = Path(__file__).resolve().parents[6]
HERO = REPO / "art" / "experiments" / "beowulf-swarm"
HASHES = json.loads((HERO / "contract" / "contract_hashes.json").read_text(encoding="utf-8"))
SCRIPT = Path(__file__).resolve().parent / "build_beowulf_hair.py"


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
    manifest = {
        "schema_version": "1.0.0",
        "module_id": mod,
        "worker": "face-hair",
        "mesh_type": "SK",
        "blend_path": rel(blend),
        "object_name": f"SK_{mod}",
        "material_slots": [
            {
                "slot_index": 0,
                "bible_material_id": "MAT_Hair_Norse",
                "baked_textures": {
                    "base_color": rel(tex / "T_Hair_BaseColor.png"),
                    "alpha": rel(tex / "T_Hair_Alpha.png"),
                    "strand_id": rel(tex / "T_Hair_ID.png"),
                    "root_tip": rel(tex / "T_Hair_Root.png"),
                    "normal_gl": rel(tex / "T_Hair_Normal.png"),
                },
                "extra_textures": {"depth": rel(tex / "T_Hair_Depth.png")},
            },
            {
                "slot_index": 1,
                "bible_material_id": "MAT_Gold_Norse",
                "cc0_pbr_id": "gold_ornate",
                "baked_textures": rep["gold_textures"],
            },
        ],
        "attachment": {"mode": "rigid_bone", "bone_name": "head"},
        "hide_body_zones": [],
        "input_hashes": {
            "mannequin_sha256": HASHES["mannequin_sha256"],
            "bible_sha256": HASHES["bible_sha256"],
            "breakdown_sha256": HASHES["breakdown_sha256"],
            "landmarks_sha256": HASHES["landmarks_sha256"],
            "script_sha256": sha(SCRIPT),
            "source_sha256": sha(blend),
        },
        "build_report": {k: rep[k] for k in rep if k not in ("gold_textures", "helmet_clearance_bvh")},
        "helmet_clearance_bvh": rep.get("helmet_clearance_bvh"),
        "validation": old.get("validation") or {
            "passed": False, "tris": rep["tris"], "non_manifold_edges": -1, "ngons": -1,
            "max_uv_stretch": rep["uv_stretch_p95"], "max_penetration_mm": 0.0,
        },
    }
    if manifest["helmet_clearance_bvh"] is None:
        manifest.pop("helmet_clearance_bvh", None)
    if old.get("qa_review"):
        manifest["qa_review"] = old["qa_review"]
    mp.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print("MANIFEST", mp)
