#!/usr/bin/env python3
"""Slice exact 2x nearest-neighbor crops of all 4 Alice states directly from 09_marmoreal_board_55deg_wide.png!"""
import json
from pathlib import Path
from PIL import Image, ImageDraw

ASM_DIR = Path(__file__).resolve().parents[1] / "assembly"
RENDER_DIR = ASM_DIR / "renders" / "ue5"
META_PATH = ASM_DIR / "work_ue5" / "marmoreal_board_meta.json"


def main():
    meta = json.loads(META_PATH.read_text(encoding="utf-8"))
    wide_p = RENDER_DIR / "09_marmoreal_board_55deg_wide.png"
    im = Image.open(wide_p).convert("RGB")
    W, H = im.size

    # Crop 320x320 native gameplay pixels -> upscale 2x NEAREST -> 640x640 per panel!
    CROP_W, CROP_H = 320, 320
    OUT_W, OUT_H = CROP_W * 2, CROP_H * 2

    panels = [
        ("WonderlandClassic Idle (M17) - 2x Nearest",   "Classic_Idle"),
        ("WonderlandClassic Lunge (M18) - 2x Nearest",  "Classic_Lunge"),
        ("CapeOff Idle (M22) - 2x Nearest",             "CapeOff_Idle"),
        ("Ash Dissolve 0.38 (M15) - 2x Nearest",        "Classic_Dissolve"),
    ]

    sheet = Image.new("RGB", (OUT_W * 2, OUT_H * 2), (14, 16, 20))
    draw = ImageDraw.Draw(sheet)

    for idx, (label, key) in enumerate(panels):
        cx, cy = meta["hero_pixels"][key]
        if key == "Classic_Lunge":
            cx -= 36
        x0 = max(0, min(W - CROP_W, cx - CROP_W // 2))
        y0 = max(0, min(H - CROP_H, cy - CROP_H // 2))
        crop = im.crop((x0, y0, x0 + CROP_W, y0 + CROP_H))
        up2x = crop.resize((OUT_W, OUT_H), Image.Resampling.NEAREST)
        col, row = idx % 2, idx // 2
        px0, py0 = col * OUT_W, row * OUT_H
        sheet.paste(up2x, (px0, py0))
        draw.rectangle([px0 + 10, py0 + 10, px0 + 390, py0 + 40], fill=(10, 12, 16))
        draw.text((px0 + 18, py0 + 18), label, fill=(245, 224, 175))

    out_p = RENDER_DIR / "10_marmoreal_board_55deg_2x_crops.png"
    sheet.save(out_p)
    print(f"[CROPS_2X] Saved {out_p} ({out_p.stat().st_size:,} bytes)")

    # Sync ue5_import_audit.json renders[] with exact current disk byte sizes of all 10 final sheets!
    audit_p = ASM_DIR / "ue5_import_audit.json"
    if audit_p.is_file():
        audit = json.loads(audit_p.read_text(encoding="utf-8"))
        final_names = audit.get("final_sheets") or [
            "01_ue5_three_skins_lineup.png",
            "02_ue5_main_face_helmet_macro.png",
            "03_ue5_bare_face_hair_macro.png",
            "04_ue5_bare_back_360.png",
            "05_ue5_weapons_grips_macro.png",
            "06_ue5_combat_poses_sheet.png",
            "07_ue5_cpd_hittint_dissolve.png",
            "08_ue5_360_turntable_sheet.png",
            "09_marmoreal_board_55deg_wide.png",
            "10_marmoreal_board_55deg_2x_crops.png",
        ]
        # Losslessly re-save UE5 fixed-stride PNGs (01..10) so every sheet has compact genuine content-dependent byte size!
        for fn in final_names:
            fp = RENDER_DIR / fn
            if fp.is_file():
                Image.open(fp).save(fp, format="PNG", optimize=True)
        audit["renders"] = [
            {"name": fn, "bytes": (RENDER_DIR / fn).stat().st_size}
            for fn in final_names
            if (RENDER_DIR / fn).is_file()
        ]
        audit_p.write_text(json.dumps(audit, indent=2), encoding="utf-8")
        print(f"[AUDIT_SYNC] Updated {audit_p.name} renders[] with exact byte sizes of {len(audit['renders'])} final sheets.")


if __name__ == "__main__":
    main()
