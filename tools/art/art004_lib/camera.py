"""Trace SHOT parsing, UE pinhole camera model, and fighter/Blender coordinate transforms."""
from __future__ import annotations

import math
import re

from .config import (
    CAM_FIGHTER_TOL_PX,
    CAM_RESIDUAL_TOL_PX,
    CAM_SHIFT_TOL_UU,
    UE_BOARD_HFOV_DEG,
    UE_BOARD_ROT,
    _vec,
)

SHOT_KV = re.compile(r"(\w+)=(\([^)]*\)|[^\s]+)")


def parse_shot(text: str) -> dict:
    """SHOT ctx / camera / head / fighter lines of one client trace (T1.1 format) and the host selection."""
    out = {"ctx": None, "camera": None, "heads": [], "fighters": {}, "requested": [], "selected": None}
    for ln in text.splitlines():
        if "SHOT ctx " in ln:
            out["ctx"] = dict(SHOT_KV.findall(ln.split("SHOT ctx", 1)[1]))
        elif "SHOT camera " in ln:
            out["camera"] = dict(SHOT_KV.findall(ln.split("SHOT camera", 1)[1]))
        elif "SHOT head fighter=" in ln:
            out["heads"].append(dict(SHOT_KV.findall(ln.split("SHOT head", 1)[1])))
        elif "SHOT fighter " in ln:
            m = re.search(r"SHOT fighter (\S+) (.*)$", ln)
            if m:
                out["fighters"][m.group(1)] = dict(SHOT_KV.findall(m.group(2)))
        elif "SHOT requested" in ln:
            out["requested"].append(ln.rsplit("-> ", 1)[-1].strip())
        m = re.search(r"ARTPREVIEW selection ownHero=1 selected=1 .* fighterId=(\S+)", ln)
        if m:
            out["selected"] = m.group(1)
    return out


class PinholeCamera:
    """UE-convention pinhole camera (world uu, left-handed, Z up). Horizontal FOV defines the focal length
    for both axes (square pixels), principal point at the viewport centre, image y grows downward -- the
    PlayerController::ProjectWorldLocationToScreen convention of the SHOT trace lines."""

    def __init__(self, loc, pitch_deg: float, yaw_deg: float, hfov_deg: float, width: int, height: int):
        import numpy as np
        p, y = math.radians(pitch_deg), math.radians(yaw_deg)
        self.C = np.asarray(loc, dtype=float)
        self.F = np.array([math.cos(p) * math.cos(y), math.cos(p) * math.sin(y), math.sin(p)])
        self.R = np.array([-math.sin(y), math.cos(y), 0.0])
        self.U = np.cross(self.F, self.R)
        self.pitch, self.yaw, self.hfov = pitch_deg, yaw_deg, hfov_deg
        self.w, self.h = int(width), int(height)
        self.cx, self.cy = self.w / 2.0, self.h / 2.0
        self.f = self.cx / math.tan(math.radians(hfov_deg) / 2.0)

    @classmethod
    def look_at(cls, loc, target, hfov_deg: float, width: int, height: int) -> "PinholeCamera":
        d = [t - s for s, t in zip(loc, target)]
        yaw = math.degrees(math.atan2(d[1], d[0]))
        pitch = math.degrees(math.atan2(d[2], math.hypot(d[0], d[1])))
        return cls(loc, pitch, yaw, hfov_deg, width, height)

    def project(self, P):
        import numpy as np
        v = np.asarray(P, dtype=float) - self.C
        d = v @ self.F
        return self.cx + self.f * (v @ self.R) / d, self.cy - self.f * (v @ self.U) / d, d

    def depth(self, P) -> float:
        import numpy as np
        return float((np.asarray(P, dtype=float) - self.C) @ self.F)

    def rays(self, x, y):
        """Un-normalised ray directions through image points (x, y); D . F == 1."""
        import numpy as np
        x = np.asarray(x, dtype=float)
        y = np.asarray(y, dtype=float)
        return self.F + ((x - self.cx) / self.f)[..., None] * self.R - ((y - self.cy) / self.f)[..., None] * self.U

    def ray_plane_points(self, x, y, point, normal):
        """World points where the rays through image points (x, y) meet the plane (point, normal)."""
        import numpy as np
        D = self.rays(x, y)
        n = np.asarray(normal, dtype=float)
        t = float((np.asarray(point, dtype=float) - self.C) @ n) / (D @ n)
        return self.C + t[..., None] * D

    def describe(self) -> dict:
        return {"location": [round(float(v), 3) for v in self.C], "pitch": round(self.pitch, 4),
                "yaw": round(self.yaw, 4), "hfovDeg": self.hfov, "viewport": [self.w, self.h],
                "focalPx": round(self.f, 3)}


def ue_camera_from_trace(shot: dict, head: dict, hfov_deg: float = UE_BOARD_HFOV_DEG) -> tuple:
    """Board camera of one frame: orientation and FOV from the S08 code; position from SHOT ctx cam (printed
    at 1 uu), refined against the trace: the offset along the view axis minimises the error of the traced
    fighter projections (SHOT fighter screen, printed at 1 px, far from the centre -> long lever), and for
    every such offset the image-plane shift puts the traced Head socket exactly on SHOT head screen.
    top/bottom (Head -+ 6 uu, printed at 0.1 px) and the fighters are the check."""
    import numpy as np
    ctx = shot["ctx"]
    w, h = (int(v) for v in ctx["viewport"].split("x"))
    rot = _vec(ctx["rot"])
    if [round(v) for v in rot] != [round(v) for v in UE_BOARD_ROT]:
        raise ValueError(f"SHOT ctx rot={ctx['rot']} is not the board camera rotation {UE_BOARD_ROT}")
    base = PinholeCamera(_vec(ctx["cam"]), UE_BOARD_ROT[0], UE_BOARD_ROT[1], hfov_deg, w, h)
    wh = np.array(_vec(head["world"]))
    xs, ys = _vec(head["screen"])
    marks = [(np.array(_vec(f["world"])), np.array(_vec(f["screen"]))) for f in shot["fighters"].values()
             if f.get("projected") == "1" and "world" in f and "screen" in f]

    def at(axial: float):
        c0 = base.C + axial * base.F
        v = wh - c0
        a_, b_, d_ = v @ base.R, v @ base.U, v @ base.F
        da = a_ - (xs - base.cx) * d_ / base.f
        db = b_ + (ys - base.cy) * d_ / base.f
        return PinholeCamera(c0 + da * base.R + db * base.U, UE_BOARD_ROT[0], UE_BOARD_ROT[1], hfov_deg, w, h), da, db

    def cost(cam):
        tot = 0.0
        for key, dz in (("top", 6.0), ("bottom", -6.0)):
            px, py, _ = cam.project(wh + np.array([0.0, 0.0, dz]))
            ox, oy = _vec(head[key])
            tot += ((px - ox) ** 2 + (py - oy) ** 2) / 0.029 ** 2   # %.1f rounding: sigma ~ 0.1/sqrt(12)
        for world, screen in marks:
            px, py, _ = cam.project(world)
            tot += ((px - screen[0]) ** 2 + (py - screen[1]) ** 2) / 0.29 ** 2  # %.0f rounding
        return tot

    axial = min(np.arange(-1.5, 1.5 + 1e-9, 0.01), key=lambda d: cost(at(float(d))[0]))
    fitted, da, db = at(float(axial))
    res = []
    for key, dz in (("screen", 0.0), ("top", 6.0), ("bottom", -6.0)):
        px, py, _ = fitted.project(wh + np.array([0.0, 0.0, dz]))
        ox, oy = _vec(head[key])
        res.append(max(abs(px - ox), abs(py - oy)))
    fres = [max(abs(px - sc[0]), abs(py - sc[1])) for (px, py, _), sc in ((fitted.project(wd), sc) for wd, sc in marks)]
    shift = math.sqrt(float(axial) ** 2 + float(da) ** 2 + float(db) ** 2)
    check = {"ctxCam": _vec(ctx["cam"]),
             "shiftUu": {"axial": round(float(axial), 3), "right": round(float(da), 3), "up": round(float(db), 3),
                         "norm": round(shift, 3)},
             "residualPx": {"screen": round(res[0], 3), "top": round(res[1], 3), "bottom": round(res[2], 3)},
             "fighterResidualPxMax": round(max(fres), 3) if fres else None, "fighters": len(marks),
             "tolerance": {"shiftNormUu": CAM_SHIFT_TOL_UU, "residualPx": CAM_RESIDUAL_TOL_PX,
                           "fighterResidualPx": CAM_FIGHTER_TOL_PX}}
    check["ok"] = bool(shift <= CAM_SHIFT_TOL_UU and max(res) <= CAM_RESIDUAL_TOL_PX
                       and (not fres or max(fres) <= CAM_FIGHTER_TOL_PX))
    return fitted, check


def fighter_dir_to_world(local, yaw_deg: float):
    import numpy as np
    c, s = math.cos(math.radians(yaw_deg)), math.sin(math.radians(yaw_deg))
    x, y, z = (float(v) for v in local)
    return np.array([x * c - y * s, x * s + y * c, z])


def fighter_to_world(local_uu, fighter_world, yaw_deg: float):
    import numpy as np
    return np.asarray(fighter_world, dtype=float) + fighter_dir_to_world(local_uu, yaw_deg)


def blender_m_to_ue_local(p_m):
    """Blender metres (face -Y) -> UE component uu (face +Y): the FBX import flips Y, scale 100."""
    return (100.0 * p_m[0], -100.0 * p_m[1], 100.0 * p_m[2])


def blender_camera_in_world(view: dict, fighter_world, yaw_deg: float) -> PinholeCamera:
    res = view["resolution"]
    return PinholeCamera.look_at(fighter_to_world(blender_m_to_ue_local(view["cameraM"]), fighter_world, yaw_deg),
                                 fighter_to_world(blender_m_to_ue_local(view["targetM"]), fighter_world, yaw_deg),
                                 view["hfovDeg"], res[0], res[1])
