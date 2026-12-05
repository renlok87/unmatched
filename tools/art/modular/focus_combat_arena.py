"""Interactive UE 5.9 startup script for /Game/Experiments/ModularCombat/L_ModularCombatArena.
Arms all 4 AAA modular heroes (Sherlock Holmes, Dr. Jekyll, Sinbad, The Porter) with live looping
animations so Simulate (Alt+S) animates all 4 heroes + LeaderPose wearables + socketed props in real time,
and frames the viewport cleanly in Game View!
"""
import unreal as u

ELL = u.EditorLevelLibrary
ELS = u.get_editor_subsystem(u.LevelEditorSubsystem)

ANIM_PLAN = {
    "Sherlock":  ("/Game/Experiments/SherlockHolmesModular/Animations/Anim_Sherlock_LungeAttack", 0.0),
    "DrJekyll":  ("/Game/Experiments/DrJekyllModular/Animations/Anim_DrJekyll_Victory", 0.25),
    "Sinbad":    ("/Game/Experiments/SinbadModular/Animations/Anim_Sinbad_LungeAttack", 0.35),
    "ThePorter": ("/Game/Experiments/ThePorterModular/Animations/Anim_Porter_DefenseBlock", 0.15),
    "Dracula":   ("/Game/Experiments/DraculaModular/Animations/Anim_Dracula_LungeAttack", 0.10),
    "RobinHood": ("/Game/Experiments/RobinHoodModular/Animations/Anim_RobinHood_Victory", 0.30),
}


def main():
    # Override WorldSettings DefaultGameMode -> GameModeBase so Simulate (Alt+S) never spawns the Unmatched Sign-in HUD!
    world = ELL.get_editor_world()
    if world is not None:
        ws = world.get_world_settings()
        if ws is not None:
            ws.set_editor_property("default_game_mode", u.GameModeBase)

    armed = 0
    for actor in ELL.get_all_level_actors():
        label = actor.get_actor_label()
        if not label.endswith("_Body"):
            continue
        for key, (anim_path, t0) in ANIM_PLAN.items():
            if label.startswith(f"{key}_"):
                anim = u.load_asset(anim_path)
                if anim and hasattr(actor, "skeletal_mesh_component"):
                    smc = actor.skeletal_mesh_component
                    smc.set_editor_property(
                        "visibility_based_anim_tick_option",
                        u.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES,
                    )
                    smc.set_update_animation_in_editor(True)
                    smc.override_animation_data(anim, is_looping=True, is_playing=True, position=float(t0), play_rate=1.0)
                    armed += 1
                    u.log(f"[LIVE_COMBAT_ARENA] Armed {label} -> {anim.get_name()} (looping)")
                break

    if world is not None:
        try:
            cur_pkg = world.get_outer().get_path_name()
            if cur_pkg == "/Game/Experiments/ModularCombat/L_ModularCombatArena":
                ELS.save_current_level()
        except Exception:
            pass

    cam_loc = u.Vector(960.0, 0.0, 152.0)
    cam_tgt = u.Vector(0.0, 0.0, 96.0)
    cam_rot = u.MathLibrary.find_look_at_rotation(cam_loc, cam_tgt)
    ELL.set_level_viewport_camera_info(cam_loc, cam_rot)
    try:
        ELS.editor_set_game_view(True)
    except Exception:
        pass
    u.log(f"[LIVE_COMBAT_ARENA] Viewport framed & {armed} modular heroes armed for live playback!")


if __name__ == "__main__":
    main()
