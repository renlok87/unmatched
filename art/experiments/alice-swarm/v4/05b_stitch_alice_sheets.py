#!/usr/bin/env python3
"""Stitch UE 5.9 raw Alice showcase captures into final annotated sheets 05, 06, and 08 + run V4 pixel-luminance readback audit."""
import json
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw

RENDER_DIR = Path(__file__).resolve().parents[1] / "assembly" / "renders" / "ue5"


def _audit_v4_luminance() -> dict:
    """Automated V4 ACES Exposure & Material Calibration readback (#72 §4) on sheets 02 & 03."""
    p02 = RENDER_DIR / "02_ue5_main_face_helmet_macro.png"
    p03 = RENDER_DIR / "03_ue5_bare_face_hair_macro.png"
    report = {}
    if not (p02.is_file() and p03.is_file()):
        print("[LUMA-AUDIT] Skipped: 02 or 03 missing.")
        return report

    im02 = np.asarray(Image.open(p02).convert("RGB"), dtype=np.float32)
    im03 = np.asarray(Image.open(p03).convert("RGB"), dtype=np.float32)
    h, w, _ = im02.shape
    luma02 = 0.2126 * im02[:, :, 0] + 0.7152 * im02[:, :, 1] + 0.0722 * im02[:, :, 2]
    luma03 = 0.2126 * im03[:, :, 0] + 0.7152 * im03[:, :, 1] + 0.0722 * im03[:, :, 2]

    # 1. Face cheek/forehead luminance (target 158..198 / 255) on both 02 and 03
    y0f, y1f, x0f, x1f = int(h * 0.22), int(h * 0.50), int(w * 0.38), int(w * 0.62)
    for tag, arr, lum in (("02_face", im02, luma02), ("03_face", im03, luma03)):
        roi = arr[y0f:y1f, x0f:x1f]
        rl = lum[y0f:y1f, x0f:x1f]
        # Warm skin pixel mask: R > G > B, R - B >= 12, exclude dark pupils/lashes/brows (>95) & pure studio BG
        mask = (roi[:, :, 0] > roi[:, :, 1]) & (roi[:, :, 1] > roi[:, :, 2]) & ((roi[:, :, 0] - roi[:, :, 2]) >= 12.0) & (rl > 95.0)
        vals = rl[mask]
        med = float(np.median(vals)) if vals.size > 50 else -1.0
        p95 = float(np.percentile(vals, 95)) if vals.size > 50 else -1.0
        rgb_med = [round(float(np.median(roi[:, :, c][mask])), 1) for c in range(3)] if vals.size > 50 else []
        report[tag] = {
            "median_luma": round(med, 1), "p95_luma": round(p95, 1), "rgb_median": rgb_med,
            "target_range": [150, 184], "pass": (150.0 <= med <= 184.0), "px": int(vals.size),
        }

    # 2. Warm-ivory apron bib (target 195..224 / 255) on 03 (CapeOff -> bib unobstructed at bottom-center)
    y0a, y1a, x0a, x1a = int(h * 0.80), int(h * 0.99), int(w * 0.38), int(w * 0.62)
    roi_a = im03[y0a:y1a, x0a:x1a]
    rl_a = luma03[y0a:y1a, x0a:x1a]
    # Bright warm ivory: R >= G >= B-8, neutral saturation (R - B < 45), brighter than dress/BG (> 140)
    mask_a = (rl_a > 140.0) & (np.abs(roi_a[:, :, 0] - roi_a[:, :, 1]) < 24.0) & ((roi_a[:, :, 0] - roi_a[:, :, 2]) >= -4.0) & ((roi_a[:, :, 0] - roi_a[:, :, 2]) < 48.0)
    vals_a = rl_a[mask_a]
    med_a = float(np.median(vals_a)) if vals_a.size > 50 else -1.0
    p95_a = float(np.percentile(vals_a, 95)) if vals_a.size > 50 else -1.0
    rgb_a = [round(float(np.median(roi_a[:, :, c][mask_a])), 1) for c in range(3)] if vals_a.size > 50 else []
    report["03_apron_bib"] = {
        "median_luma": round(med_a, 1), "p95_luma": round(p95_a, 1), "rgb_median": rgb_a,
        "target_range": [195, 224], "pass": (195.0 <= med_a <= 224.0), "px": int(vals_a.size),
    }

    # 3. Deep midnight-navy capelet shoulders (target 26..58 / 255) on 02
    y0c, y1c = int(h * 0.64), int(h * 0.96)
    roi_c_l = im02[y0c:y1c, int(w * 0.10):int(w * 0.36)]
    roi_c_r = im02[y0c:y1c, int(w * 0.64):int(w * 0.90)]
    roi_c = np.concatenate([roi_c_l, roi_c_r], axis=1)
    rl_c = 0.2126 * roi_c[:, :, 0] + 0.7152 * roi_c[:, :, 1] + 0.0722 * roi_c[:, :, 2]
    # Navy fabric: B > R + 6 and dark/mid (< 130), excluding dark neutral studio BG (B - R <= 5)
    mask_c = ((roi_c[:, :, 2] - roi_c[:, :, 0]) >= 6.0) & (rl_c > 8.0) & (rl_c < 130.0)
    vals_c = rl_c[mask_c]
    med_c = float(np.median(vals_c)) if vals_c.size > 50 else -1.0
    rgb_c = [round(float(np.median(roi_c[:, :, c][mask_c])), 1) for c in range(3)] if vals_c.size > 50 else []
    report["02_capelet_navy"] = {
        "median_luma": round(med_c, 1), "rgb_median": rgb_c,
        "target_range": [26, 58], "pass": (26.0 <= med_c <= 58.0), "px": int(vals_c.size),
    }

    out_json = RENDER_DIR / "luminance_audit.json"
    out_json.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print("[LUMA-AUDIT] V4 Automated Pixel-Luminance Readback:")
    for k, v in report.items():
        status = "PASS" if v["pass"] else "TUNE"
        print(f"  {k:16s}: median={v['median_luma']:5.1f} (target {v['target_range'][0]}..{v['target_range'][1]}) rgb={v['rgb_median']} px={v['px']} -> [{status}]")
    return report


def _stitch_grid(out_name: str, items: list, cols: int, rows: int, cell_w: int, cell_h: int) -> Path:
    sheet = Image.new("RGB", (cols * cell_w, rows * cell_h), (18, 20, 24))
    draw = ImageDraw.Draw(sheet)
    for idx, (label, fname) in enumerate(items):
        p = RENDER_DIR / fname
        if not p.is_file():
            raise FileNotFoundError(f"Missing UE5 raw render: {p}")
        im = Image.open(p).convert("RGB").resize((cell_w, cell_h), Image.Resampling.LANCZOS)
        c, r = idx % cols, idx // cols
        x0, y0 = c * cell_w, r * cell_h
        sheet.paste(im, (x0, y0))
        box_w = max(290, len(label) * 7 + 30)
        draw.rectangle([x0 + 10, y0 + 10, x0 + box_w, y0 + 38], fill=(12, 14, 18))
        draw.text((x0 + 18, y0 + 18), label, fill=(242, 224, 180))
    out_p = RENDER_DIR / out_name
    sheet.save(out_p)
    print(f"[STITCH] Saved {out_p} ({out_p.stat().st_size:,} bytes)")
    return out_p


def main():
    _stitch_grid(
        "05_ue5_weapons_grips_macro.png",
        [
            ("Vorpal Blade - 5-Finger Grip (Front)",        "_raw_m05_grip_front.png"),
            ("Vorpal Blade - Grip Back, Guard & Fuller",    "_raw_m05_grip_back.png"),
            ("Left Hip - Cobalt Vial, Brass Key & Hand L",  "_raw_m05_vial_handl.png"),
            ("Right Hip - Scabbard Mount & Chape",          "_raw_m05_scabbard.png"),
        ],
        cols=2, rows=2, cell_w=800, cell_h=800,
    )
    # Crisp 2-row high-res layout + bottom 6-panel ARKit Facial Expression Macro Strip on 06_ue5_combat_poses_sheet.png!
    cw, ch = 900, 1000
    eh = 520
    sheet06 = Image.new("RGB", (cw * 4, ch * 2 + eh), (18, 20, 24))
    draw06 = ImageDraw.Draw(sheet06)
    row1 = [
        ("1. Idle",        "_raw_pose_01_idle.png"),
        ("2. WalkCycle",   "_raw_pose_02_walk.png"),
        ("3. LungeAttack", "_raw_pose_03_lunge.png"),
        ("4. Block",       "_raw_pose_04_block.png"),
    ]
    row2 = [
        ("5. HitReact",    "_raw_pose_05_hit.png"),
        ("6. Victory",     "_raw_pose_06_victory.png"),
        ("7. DeathSettle", "_raw_pose_07_death.png"),
    ]
    for idx, (label, fname) in enumerate(row1):
        im = Image.open(RENDER_DIR / fname).convert("RGB").resize((cw, ch), Image.Resampling.LANCZOS)
        x0, y0 = idx * cw, 0
        sheet06.paste(im, (x0, y0))
        draw06.rectangle([x0 + 12, y0 + 12, x0 + 280, y0 + 44], fill=(12, 14, 18))
        draw06.text((x0 + 22, y0 + 22), label, fill=(242, 224, 180))
    x_off_r2 = cw // 2
    for idx, (label, fname) in enumerate(row2):
        im = Image.open(RENDER_DIR / fname).convert("RGB").resize((cw, ch), Image.Resampling.LANCZOS)
        x0, y0 = x_off_r2 + idx * cw, ch
        sheet06.paste(im, (x0, y0))
        draw06.rectangle([x0 + 12, y0 + 12, x0 + 280, y0 + 44], fill=(12, 14, 18))
        draw06.text((x0 + 22, y0 + 22), label, fill=(242, 224, 180))

    # V18 Dedicated 7-panel NATIVE 520x520 ARKit Facial Expression Macro Strip embedded directly at bottom of Sheet 06!
    arkit_panels = [
        ("ARKit 1: Idle (Neutral)",     "_raw_arkit_01_idle.png"),
        ("ARKit 2: Walk (Soft Smile)",  "_raw_arkit_02_walk.png"),
        ("ARKit 3: Lunge (Battle Cry)", "_raw_arkit_03_lunge.png"),
        ("ARKit 4: Block (Fierce)",     "_raw_arkit_04_block.png"),
        ("ARKit 5: Hit (Pain Wince)",   "_raw_arkit_05_hit.png"),
        ("ARKit 6: Victory (Smile)",    "_raw_arkit_06_victory.png"),
        ("ARKit 7: Death (Defeated)",   "_raw_arkit_07_death.png"),
    ]
    n_ak = len(arkit_panels)
    ew = (cw * 4) // n_ak  # 3600 // 7 = 514px native resolution!
    x_pad_ak = (cw * 4 - ew * n_ak) // 2
    for idx_e, (lbl_e, fn_e) in enumerate(arkit_panels):
        pe = RENDER_DIR / fn_e
        if pe.is_file():
            ce = Image.open(pe).convert("RGB").resize((ew, eh), Image.Resampling.LANCZOS)
            ex0, ey0 = x_pad_ak + idx_e * ew, ch * 2
            sheet06.paste(ce, (ex0, ey0))
            draw06.rectangle([ex0 + 6, ey0 + 6, ex0 + 260, ey0 + 34], fill=(12, 14, 18))
            draw06.text((ex0 + 14, ey0 + 13), lbl_e, fill=(242, 224, 180))

    out06 = RENDER_DIR / "06_ue5_combat_poses_sheet.png"
    sheet06.save(out06)
    print(f"[STITCH] Saved {out06} ({out06.stat().st_size:,} bytes)")
    _stitch_grid(
        "08_ue5_360_turntable_sheet.png",
        [
            ("0 deg - Front",          "_raw_tt_00_000_front.png"),
            ("45 deg - Front-Left",    "_raw_tt_01_045_front_l.png"),
            ("90 deg - Vial Side",     "_raw_tt_02_090_vial_side.png"),
            ("135 deg - Back-Left",    "_raw_tt_03_135_back_l.png"),
            ("180 deg - Back",         "_raw_tt_04_180_back.png"),
            ("225 deg - Back-Right",   "_raw_tt_05_225_back_r.png"),
            ("270 deg - Vorpal Side",  "_raw_tt_06_270_sword_side.png"),
            ("315 deg - Front-Right",  "_raw_tt_07_315_front_r.png"),
        ],
        cols=4, rows=2, cell_w=600, cell_h=750,
    )
    _audit_v4_luminance()

    # V7 Debug Verification Strip: 6-panel 4x zoomed combat face crops proving live ARKit expressions (#100)!
    expr_boxes = [
        ("1. Idle (Neutral)",     "_raw_pose_01_idle.png",    (385, 240, 515, 370)),
        ("3. Lunge (Battle Cry)", "_raw_pose_03_lunge.png",   (365, 245, 495, 375)),
        ("4. Block (Fierce)",     "_raw_pose_04_block.png",   (385, 250, 515, 380)),
        ("5. Hit (Pain Wince)",   "_raw_pose_05_hit.png",     (355, 265, 485, 395)),
        ("6. Victory (Smile)",    "_raw_pose_06_victory.png", (385, 245, 515, 375)),
        ("7. Death (Defeated)",   "_raw_pose_07_death.png",   (395, 330, 525, 460)),
    ]
    expr_sheet = Image.new("RGB", (320 * 3, 320 * 2), (18, 20, 24))
    edraw = ImageDraw.Draw(expr_sheet)
    for idx_e, (lbl_e, fn_e, bx_e) in enumerate(expr_boxes):
        pe = RENDER_DIR / fn_e
        if pe.is_file():
            ce = Image.open(pe).convert("RGB").crop(bx_e).resize((320, 320), Image.Resampling.LANCZOS)
            ex0, ey0 = (idx_e % 3) * 320, (idx_e // 3) * 320
            expr_sheet.paste(ce, (ex0, ey0))
            edraw.rectangle([ex0 + 6, ey0 + 6, ex0 + 210, ey0 + 30], fill=(12, 14, 18))
            edraw.text((ex0 + 12, ey0 + 12), lbl_e, fill=(242, 224, 180))
    expr_out = RENDER_DIR.parents[1] / "work" / "verify_06_expressions.png"
    expr_out.parent.mkdir(parents=True, exist_ok=True)
    expr_sheet.save(expr_out)
    print(f"[EXPR-AUDIT] Saved {expr_out} ({expr_out.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
