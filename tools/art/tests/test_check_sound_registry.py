"""Unit tests for tools/art/check_sound_registry.py (AUD-P1-36)."""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import check_sound_registry as csr  # noqa: E402


def _make_repo(tmp_path: Path, csv_rows: str, inl: str, uassets: list[str]) -> Path:
    (tmp_path / "docs/game-design/audio").mkdir(parents=True)
    (tmp_path / "unreal/Unmatched/Source/Unmatched/S08").mkdir(parents=True)
    (tmp_path / "docs/game-design/audio/03-sound-registry.csv").write_text(
        "id,category,status,file\n" + csv_rows, encoding="utf-8"
    )
    (tmp_path / "unreal/Unmatched/Source/Unmatched/S08/S08AudioBankData.inl").write_text(inl, encoding="utf-8")
    for rel in uassets:
        p = tmp_path / "unreal/Unmatched/Content" / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(b"uasset")
    return tmp_path


def test_sound_registry_passes_when_csv_bank_and_disk_align(tmp_path):
    repo = _make_repo(
        tmp_path,
        "MUS-MENU-L1,music,in-game,/Game/Audio/Music/SW_MUS_MENU_L1\n"
        "UI-SELECT,ui,in-game,/Game/Audio/UI/SW_UI_SELECT_*\n"
        "UI-HOVER,ui,none-by-design,\n",
        'S08_AUDIO_BANK(TEXT("MUS-MENU-L1"), TEXT("/Game/Audio/Music/SW_MUS_MENU_L1.SW_MUS_MENU_L1"))\n'
        'S08_AUDIO_BANK(TEXT("UI-SELECT"), TEXT("/Game/Audio/UI/SW_UI_SELECT_01.SW_UI_SELECT_01"))\n',
        ["Audio/Music/SW_MUS_MENU_L1.uasset", "Audio/UI/SW_UI_SELECT_01.uasset"],
    )
    res = csr.check_sound_registry(repo)
    assert res["ok"] is True


def test_sound_registry_reads_stage_magic_inl_and_flags_pattern_mismatch(tmp_path):
    repo = _make_repo(
        tmp_path,
        "STG-WIN-A,sting,in-game,/Game/Audio/Stings/SW_STG_WIN_A\n"
        "VO-HARPY-ATTACK-H1,vo,in-game,/Game/Audio/VO/Harpy/SW_VO_HARPY_ATTACK_01_H1\n",
        'S08_AUDIO_BANK(TEXT("VO-HARPY-ATTACK-H1"), TEXT("/Game/Audio/VO/Harpy/SW_VO_HARPY_ATTACK_01_H1.SW_VO_HARPY_ATTACK_01_H1|/Game/Audio/VO/Harpy/SW_VO_HARPY_ATTACK_02_H1.SW_VO_HARPY_ATTACK_02_H1"))\n',
        [
            "Audio/Stings/SW_STG_WIN_A.uasset",
            "Audio/VO/Harpy/SW_VO_HARPY_ATTACK_01_H1.uasset",
            "Audio/VO/Harpy/SW_VO_HARPY_ATTACK_02_H1.uasset",
        ],
    )
    (repo / "unreal/Unmatched/Source/Unmatched/S08/S08StageMagicAudioBankData.inl").write_text(
        'S08_AUDIO_BANK(TEXT("STG-WIN-A"), TEXT("/Game/Audio/Stings/SW_STG_WIN_A.SW_STG_WIN_A"))\n',
        encoding="utf-8",
    )
    res = csr.check_sound_registry(repo)
    assert res["ok"] is False
    assert res["missingInCsv"] == []
    assert res["csvIngameNotInBank"] == []
    assert len(res["bankPathPatternMismatch"]) == 1
    assert "SW_VO_HARPY_ATTACK_02_H1" in res["bankPathPatternMismatch"][0]


def test_sound_registry_flags_missing_ids_and_missing_uassets(tmp_path):
    repo = _make_repo(
        tmp_path,
        "MUS-MENU,music,in-game,/Game/Audio/Music/SW_MUS_MENU_*\n"
        "STG-MISSING,sting,in-game,/Game/Audio/Stings/SW_STG_MISSING\n",
        'S08_AUDIO_BANK(TEXT("MUS-MENU-L1"), TEXT("/Game/Audio/Music/SW_MUS_MENU_L1.SW_MUS_MENU_L1"))\n'
        'S08_AUDIO_BANK(TEXT("CMB-LUNGE-BLUNT"), TEXT("/Game/Audio/Combat/SW_CMB_LUNGE_BLUNT_01.SW_CMB_LUNGE_BLUNT_01"))\n',
        ["Audio/Music/SW_MUS_MENU_L1.uasset"],
    )
    res = csr.check_sound_registry(repo)
    assert res["ok"] is False
    assert set(res["missingInCsv"]) == {"MUS-MENU-L1", "CMB-LUNGE-BLUNT"}
    assert res["missingBankUassets"] == ["CMB-LUNGE-BLUNT: /Game/Audio/Combat/SW_CMB_LUNGE_BLUNT_01"]
    assert set(res["csvIngameNotInBank"]) == {"MUS-MENU", "STG-MISSING"}
    assert res["csvIngameMissingUasset"] == ["STG-MISSING: /Game/Audio/Stings/SW_STG_MISSING"]
