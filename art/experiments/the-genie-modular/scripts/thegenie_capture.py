"""UE capture with an explicit high-resolution target for each perspective."""

import traceback
import unreal as u
import modular_common_ue5 as mcu


class SupersampledCapture(mcu.UE5ShowcaseCaptureV2):
    def tick(self, _dt):
        try:
            self.frame += 1
            if self.state == "warmup":
                if self.frame < 90:
                    return
                self.state = "setup_shot"
            if self.shot_idx >= len(self.shots):
                self.finish(ok=True)
                return
            shot = self.shots[self.shot_idx]
            if self.state == "setup_shot":
                self._apply_visibility(shot.get("visible_groups", None))
                w, h = shot["res"]
                self.rt = u.RenderingLibrary.create_render_target2d(
                    self.world, w, h, u.TextureRenderTargetFormat.RTF_RGBA8
                )
                self.cap.set_editor_property("texture_target", self.rt)
                assert (
                    self.rt.get_editor_property("size_x") == w and self.rt.get_editor_property("size_y") == h
                )
                loc = u.Vector(*shot["loc"])
                tgt = u.Vector(*shot["tgt"])
                self.cam_actor.set_actor_location_and_rotation(
                    loc, u.MathLibrary.find_look_at_rotation(loc, tgt), False, False
                )
                self.cap.set_editor_property("fov_angle", float(shot["fov"]))
                self.cap.capture_scene()
                self.wait_until = self.frame + 16
                self.state = "warmup_cap"
            elif self.state == "warmup_cap":
                if self.frame < self.wait_until:
                    return
                self.cap.capture_scene()
                self.wait_until = self.frame + 12
                self.state = "capture"
            elif self.state == "capture":
                if self.frame < self.wait_until:
                    return
                self.cap.capture_scene()
                self.wait_until = self.frame + 8
                self.state = "export"
            elif self.state == "export":
                if self.frame < self.wait_until:
                    return
                fname = shot["name"]
                u.RenderingLibrary.export_render_target(self.world, self.rt, str(self.render_dir), fname)
                out_p = self.render_dir / fname
                sz = out_p.stat().st_size if out_p.is_file() else 0
                mcu.log("UE5_CAPTURE_V2", f"Exported {fname} ({sz:,} bytes)")
                self.audit.setdefault("renders", []).append({"name": fname, "bytes": sz})
                self.shot_idx += 1
                self.state = "setup_shot"
        except Exception:
            u.log_error(traceback.format_exc())
            self.finish(ok=False)
