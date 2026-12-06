using UnrealBuildTool;
public class Unmatched : ModuleRules {
  public Unmatched(ReadOnlyTargetRules Target) : base(Target) {
    PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
    PublicDependencyModuleNames.AddRange(new string[] {
      "Core", "CoreUObject", "Engine", "InputCore",
      // S08 (GD-028/GD-029): HTTP + graphql-transport-ws + JSON contracts + grey-flow Slate UI
      "HTTP", "WebSockets", "Json", "Slate", "SlateCore",
      // W4-C hybrid HUD (user decision 2026-09-28): the art HUD plate/icon are
      // UMG widget classes (S08ArtHudWidgets.h) with WBP children.
      "UMG",
    });
    // W4-C: editor-only authoring of the art HUD widget blueprints
    // (S08ArtHudAuthoring.cpp, WITH_EDITOR) - UnrealEditor-Cmd of the art
    // worktree builds WBP_S08ArtPlate/WBP_S08ArtIcon from the code default
    // tree. Never linked into the game target.
    if (Target.bBuildEditor) {
      PrivateDependencyModuleNames.AddRange(new string[] { "UnrealEd", "UMGEditor", "Kismet", "AssetRegistry" });
    }
    // ART-004 T1.1 -S08Perf reads RHIGetGPUFrameCycles/GDynamicRHI (RHI) and
    // GGameThreadTime/GRenderThreadTime (RenderCore). The monolithic game
    // target links them implicitly; the modular UnmatchedEditor target (T2.2
    // automation tests) needs the explicit private dependencies.
    PrivateDependencyModuleNames.AddRange(new string[] { "RHI", "RenderCore" });
    // VS-7 SC-14: ROOM «Копировать» puts the room code on the clipboard (FPlatformApplicationMisc::ClipboardCopy).
    PrivateDependencyModuleNames.Add("ApplicationCore");
    // ENV-MAPS P5c track V: the "fx" section of the environment layouts spawns UNiagaraComponents
    // (S08EnvLayout.cpp SpawnFx) and the editor-only S08EnvFxAuthoring.cpp tunes the derived systems under
    // /Game/EnvKit/FX (tools/art/env_kit/ue_import_fab_fx.py). Niagara is an engine plugin enabled by default.
    PrivateDependencyModuleNames.Add("Niagara");
    // AU-S5: -S08AudioRecord records the main submix of the client (Audio::FMixerDevice::StartRecording) and writes it
    // as a WAV (Audio::FSoundWavePCMWriter, TSampleBuffer from SignalProcessing) for the loudness pass.
    PrivateDependencyModuleNames.AddRange(new string[] { "AudioMixer", "AudioMixerCore", "SignalProcessing" });
    // SEL video showcases: looped H.264 MP4s via WmfMedia + UMediaPlayer/UMediaTexture for heroes without a HiPoly mesh.
    PrivateDependencyModuleNames.Add("MediaAssets");
    // ART-005 / stage 3 T3.2: the -ArtPreview board profiles (zone palette and
    // glyphs per zone key, light profiles, board matches) are data read at
    // runtime from <Project>/Config/ArtBoards; staged into the pak (UFS) so
    // the packaged client reads the same file (S08BoardArt.h).
    RuntimeDependencies.Add("$(ProjectDir)/Config/ArtBoards/S08ArtBoardProfiles.json", StagedFileType.UFS);
    // ENV-MAPS track C: the environment layouts of the original-map boards (S08EnvLayout.h), read at runtime
    // from <Project>/Config/ArtBoards/EnvLayouts/<map>.layout.json. The wildcard is resolved by UBT on every
    // build (FileFilter.ResolveWildcard; an absent folder stages nothing): a layout added later needs a
    // rebuild of the target before packaging.
    RuntimeDependencies.Add("$(ProjectDir)/Config/ArtBoards/EnvLayouts/*.layout.json", StagedFileType.UFS);
    // 29-Map Interactive Diorama Hotspots (S08DioramaHotspots.h): per-map interactive hotspot definitions read at
    // runtime from <Project>/Config/ArtBoards/DioramaHotspots/<slug>.hotspots.json.
    RuntimeDependencies.Add("$(ProjectDir)/Config/ArtBoards/DioramaHotspots/*.json", StagedFileType.UFS);
    // 29-Map Weather System (S08Weather.h): presets, anomaly variants, and per-map enclosure/weather rules.
    RuntimeDependencies.Add("$(ProjectDir)/Config/ArtBoards/S08WeatherProfiles.json", StagedFileType.UFS);
    // AUD-P1-17: exclude dev/test bench fixtures and Art Tuner params from Shipping builds.
    if (Target.Configuration != UnrealTargetConfiguration.Shipping) {
      // W4-A -Bench: the game states the backend-less render bench replays (S08FlowGameMode.cpp RunRenderBench),
      // one per original map (default Marmoreal, -BenchFixture=<file> for Sarpedon; real boards only since
      // 2026-10-04); generated from the topology fixtures by tools/art/render/env_bench_fixtures.cts.
      RuntimeDependencies.Add("$(ProjectDir)/Config/Bench/S08BenchMarmoreal.json", StagedFileType.UFS);
      RuntimeDependencies.Add("$(ProjectDir)/Config/Bench/S08BenchSarpedon.json", StagedFileType.UFS);
      RuntimeDependencies.Add("$(ProjectDir)/Config/Bench/S08BenchBaskervilleManor.json", StagedFileType.UFS);
      RuntimeDependencies.Add("$(ProjectDir)/Config/Bench/S08BenchSherwoodForest.json", StagedFileType.UFS);
      RuntimeDependencies.Add("$(ProjectDir)/Config/Bench/S08BenchSoho.json", StagedFileType.UFS);
      // Art Tuner (docs/art-pipeline/ART-TUNER-PLAN.md): the rows of the -ArtTuner panel (S08ArtTuner.h).
      RuntimeDependencies.Add("$(ProjectDir)/Config/ArtTuner/S08ArtTunerParams.json", StagedFileType.UFS);
    }
    // W4-C: the art HUD string table (LOCTABLE_FROMFILE_GAME, Content-relative)
    // is a CSV, not an asset - staged into the pak like the board profiles.
    RuntimeDependencies.Add("$(ProjectDir)/Content/Localization/StringTables/S08ArtHud.csv", StagedFileType.UFS);
    // HUD icon motion v3 (S08IconMotion.h): the animation contract, a copy of
    // docs/unreal/contracts/hud/icon-motion.json written by motion_contract.py.
    RuntimeDependencies.Add("$(ProjectDir)/Config/S08IconMotion.json", StagedFileType.UFS);
    // VS-1 CP-02 (UI/UmCardMedia.h): the key registry of the card scans / backs / portraits (key -> object path, uv,
    // disc), written by tools/art/cards/ue_import_card_media.py; the textures themselves are cooked from /Game/S08.
    RuntimeDependencies.Add("$(ProjectDir)/Config/Cards/S08CardMedia.json", StagedFileType.UFS);
    // VS-4 HB-46: the fighter plate names (UI/UmWorldLayer.h)
    RuntimeDependencies.Add("$(ProjectDir)/Config/Cards/S08FighterNames.json", StagedFileType.UFS);
    RuntimeDependencies.Add("$(ProjectDir)/Config/Heroes/S08HeroesV2.json", StagedFileType.UFS);
    RuntimeDependencies.Add("$(ProjectDir)/Content/Movies/Showcases/*.mp4", StagedFileType.NonUFS);
    // VS-2 HB-12: the hot spots of the software cursors (UUmCursor reads them; tools/art/hud_skins_import.py --cursors)
    RuntimeDependencies.Add("$(ProjectDir)/Config/Cursors/S08CursorHotspots.json", StagedFileType.UFS);
    // HI-07 and docs/game-design/18 (THIRD_PARTY_NOTICES registry): the notices and license texts of the
    // third-party components the client ships (Roboto, Apache 2.0) - a loose file next to the game, not in the pak.
    RuntimeDependencies.Add("$(ProjectDir)/Licenses/THIRD_PARTY_NOTICES.txt", StagedFileType.NonUFS);
  }
}
