"""Focused checks for UE's validation counts and PNG evidence."""

import base64
import io
import sys
from pathlib import Path
from unittest.mock import Mock

import pytest
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "review"))
from ue_asset_evidence import capture_asset_preview, validate_assets
from ue_live import UeError


def test_does_not_pass_when_unreal_validates_only_the_present_asset():
    ue = Mock()
    ue.call.side_effect = [True, False, {"numChecked": 1, "numValid": 1, "numInvalid": 0, "numSkipped": 0}]
    result = validate_assets(ue, ["/Game/A", "/Game/B", "/Game/A"])
    assert not result["passed"]
    assert result["missing"] == ["/Game/B"]
    ue.call.assert_called_with("asset", "ValidateAssets", {"assetPaths": ["/Game/A"]})


@pytest.mark.parametrize("fields", [{"numSkipped": 1}, {"numChecked": 0}, {"bAssetLimitReached": True}])
def test_does_not_pass_incomplete_validation(fields):
    ue = Mock()
    complete = {"numChecked": 1, "numValid": 1, "numInvalid": 0, "numSkipped": 0}
    ue.call.side_effect = [True, {**complete, **fields}]
    assert not validate_assets(ue, ["/Game/A"])["passed"]


def test_rejects_blank_preview_and_clears_previous_evidence(tmp_path):
    ue = Mock()
    dest = tmp_path / "preview.png"
    dest.write_bytes(b"stale")
    buffer = io.BytesIO()
    Image.new("RGB", (4, 4), (42, 42, 42)).save(buffer, "PNG")
    ue.call.return_value = {
        "images": [{"mimeType": "image/png", "data": base64.b64encode(buffer.getvalue()).decode()}]
    }
    with pytest.raises(UeError, match="uniform frame"):
        capture_asset_preview(ue, "/Game/A", dest)
    assert not dest.exists()
