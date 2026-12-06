"""Write parts/BodyFace/manifest.json (module_manifest.schema.json v1.0.0). Plain CPython."""
import hashlib
import json
from pathlib import Path

PART = Path(__file__).resolve().parents[1]
HERO = PART.parents[1]
REPO = HERO.parents[2]
REL = lambda p: str(Path(p).resolve().relative_to(REPO)).replace("\\", "/")  # noqa: E731


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


hashes = json.loads((HERO / "contract" / "contract_hashes.json").read_text(encoding="utf-8"))
tex = PART / "export" / "textures"
old = {}
mp = PART / "manifest.json"
if mp.is_file():
    old = json.loads(mp.read_text(encoding="utf-8"))
manifest = {
    "schema_version": "1.0.0",
    "module_id": "BodyFace",
    "worker": "body-anatomy",
    "mesh_type": "SK",
    "blend_path": "art/experiments/beowulf-swarm/parts/BodyFace/export/BodyFace.blend",
    "object_name": "Mannequin_Body",
    "material_slots": [
        {
            "slot_index": 0,
            "bible_material_id": "MAT_Body_Skin",
            "baked_textures": {
                "base_color": REL(tex / "T_Body_BaseColor.png"),
                "roughness": REL(tex / "T_Body_Roughness.png"),
                "normal_gl": REL(tex / "T_Skin_MicroPore_N.png"),
                "ao": REL(tex / "T_Body_AO.png"),
            },
        },
        {
            "slot_index": 1,
            "bible_material_id": "MAT_Eye_Cornea",
            "baked_textures": {
                "base_color": REL(tex / "T_Eye_Iris_BC.png"),
            },
        },
    ],
    "attachment": {"mode": "leader_body"},
    "hide_body_zones": [],
    "input_hashes": {
        "mannequin_sha256": hashes["mannequin_sha256"],
        "bible_sha256": hashes["bible_sha256"],
        "source_sha256": sha(PART / "source" / "neutral_face_front.png"),
        "script_sha256": sha(PART / "scripts" / "build_bodyface.py"),
    },
    "validation": old.get("validation") or {
        "passed": False, "tris": 0, "non_manifold_edges": 0, "ngons": 0,
        "max_uv_stretch": 0.0, "max_penetration_mm": 0.0,
    },
    "extra_objects": {
        "Mannequin_Eye_L": "MAT_Eye_Cornea",
        "Mannequin_Eye_R": "MAT_Eye_Cornea",
        "Prop_EyelashCards": {"material": "MAT_Eyelash_Cards", "alpha": REL(tex / "T_Eyelash_RGBA.png")},
    },
}
if "qa_review" in old:
    manifest["qa_review"] = old["qa_review"]
mp.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
try:
    import jsonschema
    schema = json.loads((REPO / "tools/art/modular-swarm/schema/module_manifest.schema.json").read_text(encoding="utf-8"))
    jsonschema.validate(manifest, schema)
    print("SCHEMA OK")
except ImportError:
    print("jsonschema missing; skipped schema check")
print("WROTE", mp)
