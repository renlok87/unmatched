"""Import the compiled Soho game surface and selection thumbnail into this checkout."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import unreal


HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
DERIVED = REPO / "scraped-data/derived/maps"
sys.path[:0] = [str(HERE), str(HERE.parent / "concept_paste")]
import ue_import_concept_paste as paste
import ue_import_map_surface as surface


def main():
    project = Path(unreal.Paths.project_dir()).resolve()
    if project != REPO / "unreal/Unmatched":
        raise RuntimeError(f"Unexpected editor project {project}")
    plan = surface.verify_sources(["soho"], DERIVED)
    if not plan["soho"]["ok"]:
        raise RuntimeError(f"Invalid Soho source layers: {plan}")
    result, ok = surface.run_import(plan, False)
    if not ok:
        raise RuntimeError(f"Soho surface import failed: {result}")
    source = DERIVED / "soho/authored-thumb.png"
    thumb = paste.import_texture({
        "source": str(source),
        "sha256": sha256(source.read_bytes()).hexdigest(),
        "asset": "/Game/S08/UI/Boards/T_BoardThumb_soho",
        "linear": False,
        "size": [384, 249],
    }, False)
    report = {
        "project": project.as_posix(),
        "engine": unreal.SystemLibrary.get_engine_version(),
        "surface": result["soho"],
        "thumbnail": thumb,
    }
    out = Path(unreal.Paths.project_saved_dir()) / "EnvMaps/soho-field-import.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
