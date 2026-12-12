"""Respect Unreal's render ticks. Publish plates only after all requested targets were written."""

from pathlib import Path
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ensemble import SHOTS, ROOT

HERE = Path(__file__).resolve().parent


def publish(staging, studio):
    from PIL import Image

    out = ROOT / "renders"
    out.mkdir(exist_ok=True)
    for index, (filename, size) in enumerate(SHOTS.items(), 1):
        if (index < 6) != studio:
            continue
        if index == 2:
            contact = Image.new("RGB", size)
            for i, key in enumerate(("portrait", "portrait3", "hands", "gear")):
                with Image.open(staging / (key + ".png")) as raw:
                    if raw.size != (2880, 2880):
                        raise ValueError("Incorrect macro resolution")
                    pane = raw.convert("RGB").resize((960, 960), Image.Resampling.LANCZOS)
                    contact.paste(pane, (960 * (i % 2), 960 * (i // 2)))
            contact.save(out / filename)
        else:
            with Image.open(staging / filename) as raw:
                if raw.size != tuple(2 * x for x in size):
                    raise ValueError("Incorrect dimensions " + filename)
                raw.convert("RGB").resize(size, Image.Resampling.LANCZOS).save(out / filename)


if __name__ == "__main__":
    publish(Path(sys.argv[1]), sys.argv[2] == "studio")
else:
    import unreal as u
    import modular_common_ue5 as mc
    from live import protect, require, digest, RENDERS

    class Capture(mc.UE5ShowcaseCaptureV2):
        def __init__(self, *args):
            super().__init__(*args)
            # 2x spatial supersampling. Only resolution changes in the external PNG writer.
            self.shots = [{**shot, "res": tuple(x * 2 for x in shot["res"])} for shot in self.shots]
            studio = "board" not in self.audit
            self.rt.set_editor_property("target_gamma", 1.47 if studio else 1.445)
            options = self.cap.get_editor_property("post_process_settings")
            options.set_editor_property("auto_exposure_bias", -0.70 if studio else -0.19)
            options.set_editor_property("override_vignette_intensity", True)
            options.set_editor_property("vignette_intensity", 0.19 if studio else 0.07)
            options.set_editor_property("override_bloom_intensity", True)
            options.set_editor_property("bloom_intensity", 0.36)
            self.cap.set_editor_property("post_process_settings", options)
            self.audit["capture"] = {
                "supersample": 2,
                "gamma": self.rt.get_editor_property("target_gamma"),
                "exposure": options.get_editor_property("auto_exposure_bias"),
            }
            self.frame = -155
            self.raw_files = [self.render_dir / shot["name"] for shot in self.shots]
            for file in self.raw_files:
                file.unlink(missing_ok=True)

        def tick(self, dt):
            # Resize the transient target with the rendering API. Editing a width over
            # 2048 through a details-panel property clamps it in an unattended editor.
            if self.state == "warmup" and self.frame >= 89:
                self.state = "setup_shot"
            # Give the two high-poly board neighbours repeated views from the actual
            # capture camera. Shader completion alone does not guarantee that their
            # geometry has streamed into this view from the editor's unrelated camera.
            if self.state == "warmup_cap" and "board" in self.audit and self.frame % 3 == 0:
                self.cap.capture_scene()
                self.audit["capture"]["board_warmup_draws"] += 1
            if self.state != "setup_shot" or self.shot_idx >= len(self.shots):
                return super().tick(dt)
            try:
                self.frame += 1
                shot = self.shots[self.shot_idx]
                self._apply_visibility(shot.get("visible_groups"))
                width, height = shot["res"]
                u.RenderingLibrary.resize_render_target2d(self.rt, width, height)
                require((self.rt.size_x, self.rt.size_y) == (width, height), "Render target size")
                where = u.Vector(*shot["loc"])
                rot = u.MathLibrary.find_look_at_rotation(where, u.Vector(*shot["tgt"]))
                self.cam_actor.set_actor_location_and_rotation(where, rot, False, False)
                self.cap.set_editor_property("fov_angle", shot["fov"])
                self.cap.capture_scene()
                if "board" in self.audit:
                    self.audit["capture"]["board_warmup_draws"] = 0
                    self.wait_until = self.frame + 81
                else:
                    self.wait_until = self.frame + 16
                self.state = "warmup_cap"
            except Exception as exc:
                self.audit["error"] = str(exc)
                u.log_error(str(exc))
                self.finish(False)

        def finish(self, ok=True):
            try:
                if ok:
                    for file in self.raw_files:
                        require(file.exists() and file.stat().st_size > 25000, "Empty frame " + str(file))
                    studio = "board" not in self.audit
                    subprocess.run(
                        [
                            "python",
                            str(HERE / "core_capture.py"),
                            str(self.render_dir),
                            "studio" if studio else "board",
                        ],
                        check=True,
                        creationflags=subprocess.CREATE_NO_WINDOW,
                    )
                    self.audit["raw_sha256"] = {f.name: digest(f) for f in self.raw_files}
                    self.audit["plate_sha256"] = {
                        k: digest(RENDERS / k) for i, k in enumerate(SHOTS) if (i < 5) == studio
                    }
                    self.audit["protected_after"] = protect()
                    require(
                        self.audit["protected_before"] == self.audit["protected_after"],
                        "Changed protected files",
                    )
            except Exception as exc:
                ok = False
                self.audit["error"] = str(exc)
                u.log_error(str(exc))
            super().finish(ok)
