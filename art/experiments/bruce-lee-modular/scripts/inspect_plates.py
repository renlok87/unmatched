"""Generate 200% inspection crops of the verified live frames. Only scratch files are written."""

import hashlib
import json
from PIL import Image
from ensemble import ROOT, SHOTS

CROPS = {
    "01_guard_and_cuff": (1, (643, 197, 954, 520)),
    "02_front": (2, (245, 122, 736, 651)),
    "02_eyes_and_temples": (2, (1006, 218, 1880, 663)),
    "02_hairline": (2, (995, 19, 1828, 407)),
    "02_wraps_and_fingers": (2, (14, 1178, 939, 1692)),
    "02_collar_zip": (2, (224, 663, 741, 958)),
    "02_footwear": (2, (995, 1225, 1874, 1832)),
    "04_track": (4, (18, 301, 603, 759)),
    "04_sash": (4, (667, 308, 1252, 745)),
    "04_tunic": (4, (1308, 304, 1902, 743)),
    "03_strike_and_block": (3, (535, 94, 1439, 490)),
    "03_settle_and_salute": (3, (1457, 82, 2048, 535)),
    "05_contact": (5, (0, 148, 608, 548)),
    "05_support": (5, (238, 501, 675, 858)),
    "06_arthur": (6, (104, 244, 827, 929)),
    "06_marmoreal": (6, (651, 41, 1269, 1040)),
    "06_medusa": (6, (1091, 214, 1833, 935)),
}


def main():
    qa = json.loads((ROOT / "work/ue5_qa_audit.json").read_bytes())
    if qa["status"] != "PASS" or qa["p0"]:
        raise ValueError("Run the UE audit before inspecting its plates")
    path = ROOT / "scratch/inspection"
    path.mkdir(exist_ok=True, parents=True)
    manifest = {}
    for index, (filename, size) in enumerate(SHOTS.items(), 1):
        source = ROOT / "renders" / filename
        sha = hashlib.sha256(source.read_bytes()).hexdigest()
        if sha != qa["renders"][filename]["sha256"]:
            raise ValueError("Changed after audit " + filename)
        with Image.open(source) as image:
            if image.size != size:
                raise ValueError("Wrong dimensions " + filename)
            for name, (panel, box) in CROPS.items():
                if panel != index:
                    continue
                area = image.crop(box)
                out = path / (name + ".png")
                area.resize((2 * area.width, 2 * area.height), Image.Resampling.LANCZOS).save(out)
                manifest[name] = {"source": filename, "box": box, "scale": 2, "source_sha256": sha}
    (path / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf8")
    print(len(manifest), "crops for visual inspection in", path)


if __name__ == "__main__":
    main()
