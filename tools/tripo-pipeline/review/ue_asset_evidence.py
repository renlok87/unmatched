"""Asset Registry validation and PNG previews from a live UE 5.9 editor."""

import base64
import hashlib
import io

from PIL import Image

from ue_live import UeError


def validate_assets(ue, paths):
    """Check existence explicitly because Unreal's validator can skip unresolved paths."""
    paths = sorted(set(paths))
    missing = [path for path in paths if not ue.call("asset", "Exists", {"path": path})]
    present = [path for path in paths if path not in missing]
    result = ue.call("asset", "ValidateAssets", {"assetPaths": present}) if present else {}
    return {
        "passed": bool(paths) and not missing
        and result.get("numChecked") == len(paths)
        and result.get("numValid") == len(paths)
        and result.get("numInvalid") == result.get("numSkipped") == 0
        and not result.get("bAssetLimitReached") and not result.get("errors"),
        "assets": paths,
        "missing": missing,
        "validation": result,
    }


def capture_asset_preview(ue, asset, output):
    """Write one usable CaptureAssetImage PNG and return its evidence metadata."""
    output.unlink(missing_ok=True)
    result = ue.call("app", "CaptureAssetImage", {"assetPath": asset})
    images = result.get("images", []) if isinstance(result, dict) else []
    if len(images) != 1 or images[0].get("mimeType") != "image/png":
        raise UeError(f"{asset}: expected one PNG from CaptureAssetImage")
    try:
        data = base64.b64decode(images[0].get("data", ""), validate=True)
        with Image.open(io.BytesIO(data), formats=["PNG"]) as image:
            image.verify()
        with Image.open(io.BytesIO(data), formats=["PNG"]) as image:
            size = image.size
            if all(lo == hi for lo, hi in image.convert("RGB").getextrema()):
                raise UeError(f"{asset}: CaptureAssetImage returned a uniform frame")
    except (ValueError, OSError, SyntaxError) as exc:
        raise UeError(f"{asset}: invalid CaptureAssetImage PNG: {exc}") from exc
    output.write_bytes(data)
    return {"asset": asset, "file": output.name, "size": list(size), "sha256": hashlib.sha256(data).hexdigest()}
