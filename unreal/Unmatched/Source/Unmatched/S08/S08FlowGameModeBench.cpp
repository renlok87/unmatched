// W4-A backend-less render bench (-Bench) and DE-021 move-pose review bench.
#include "S08FlowGameMode.h"
#include "S08FlowGameModeInternal.h"
#include "S08BoardActor.h"
#include "S08FighterActor.h"
#include "S08HeroesV2.h"
#include "S08Render.h"
#include "S08TraceLog.h"
#include "S08ArtView.h"
#include "S08LiveTune.h"
#include "Dom/JsonObject.h"
#include "DynamicRHI.h"
#include "Engine/Engine.h"
#include "Engine/World.h"
#include "HAL/IConsoleManager.h"
#include "HAL/PlatformMisc.h"
#include "Misc/App.h"
#include "Misc/CommandLine.h"
#include "Misc/Paths.h"
#include "RenderTimer.h"

bool AS08FlowGameMode::ApplyBenchMovePose(const FString& PreferredId, double HoldMs, FString& OutPosedId,
                                          FString& OutError) {
  TSet<FIntPoint> Occupied;
  for (const FS08BoardFighter& F : MatchState.Fighters) {
    if (F.IsAlive()) Occupied.Add(FIntPoint(F.X, F.Y));
  }
  auto World = [this](const FIntPoint& Cell) { return MatchState.BoardModel.CellToWorld(Cell.X, Cell.Y); };
  auto Approach = [&](const FS08BoardFighter& F) {
    return FS08MoveAnim::ReviewPath(
        FIntPoint(F.X, F.Y), [this](const FIntPoint& Cell) { return MatchState.BoardModel.Neighbours(Cell); },
        [&Occupied](const FIntPoint& Cell) { return !Occupied.Contains(Cell); }, World);
  };
  // Candidates: the explicit fighter, else the viewer's hero, the other heroes, then the sidekicks (the Marmoreal
  // fixture's Medusa stands between two harpies - no free approach - so King Arthur is posed there).
  FString Wanted;
  FParse::Value(FCommandLine::Get(), TEXT("BenchMovePoseFighter="), Wanted);
  TArray<const FS08BoardFighter*> Order;
  for (const int32 Pass : {0, 1, 2, 3}) {
    for (const FS08BoardFighter& F : MatchState.Fighters) {
      const bool bTake = Pass == 0 ? (!Wanted.IsEmpty() && F.Id == Wanted)
                       : Pass == 1 ? (Wanted.IsEmpty() && F.Id == PreferredId)
                       : Pass == 2 ? (Wanted.IsEmpty() && F.bIsHero)
                                   : Wanted.IsEmpty();
      if (bTake && F.IsAlive()) Order.AddUnique(&F);
    }
  }
  const FS08BoardFighter* Hero = nullptr;
  TArray<FIntPoint> Path;
  for (const FS08BoardFighter* F : Order) {
    Path = Approach(*F);
    if (Path.Num() == 3 && BoardActor && BoardActor->FindFighterActor(F->Id)) {
      Hero = F;
      break;
    }
  }
  if (!Hero) {
    OutError = Wanted.IsEmpty() ? FString(TEXT("no fighter with a free two-edge approach"))
                                : FString::Printf(TEXT("fighter '%s' missing or without a free two-edge approach"), *Wanted);
    return false;
  }
  const FString HeroId = Hero->Id;
  AS08FighterActor* Actor = BoardActor->FindFighterActor(HeroId);
  const FIntPoint Dest(Hero->X, Hero->Y);
  FS08Cue Cue;
  Cue.Type = ES08CueType::FighterMoved;
  Cue.FighterId = HeroId;
  Cue.Path = Path;
  Cue.FromX = Path[0].X;
  Cue.FromY = Path[0].Y;
  Cue.ToX = Dest.X;
  Cue.ToY = Dest.Y;
  Cue.Kind = ES08MoveKind::Move;
  Cue.PathSource = ES08PathSource::Trail;
  // Speed "normal", no reduced motion: the review frame shows the move itself, whatever the saved settings say.
  const TArray<FS08MovePlan> Plans = FS08MoveAnim::BuildPlans({Cue}, FS08MotionSettings(), World);
  if (Plans.Num() != 1 || Plans[0].bSnapped) {
    OutError = TEXT("the review move did not plan");
    return false;
  }
  // Inside the travel (the settle would end the move): 420 = the middle of the second edge - full lean, hop peak,
  // the vertex turn (120 ms) done.
  const double Hold = FMath::Clamp(HoldMs, 1.0, Plans[0].ArriveMs() - 1.0);
  const int64 Start = NowMs();
  BoardActor->PlayFighterMoves(Plans, MoveAnimParams, Start);
  BenchMovePoseClockMs = Start + static_cast<int64>(FMath::RoundToDouble(Hold));
  BoardActor->TickFighterMoves(BenchMovePoseClockMs);
  bBenchMovePose = Actor->IsMoving();
  if (!bBenchMovePose) {
    OutError = TEXT("the figure did not start its review move");
    return false;
  }
  OutPosedId = HeroId;
  const FS08MovePose& Pose = Actor->GetMovePose();
  FS08Trace::Write(FString::Printf(
      TEXT("MS-ANIM bench-pose hero=%s path=(%d,%d)>(%d,%d)>(%d,%d) hold=%.0f step=%.0f hop=%.3f lean=%.1f ease=%d ")
          TEXT("edge=%d hopUU=%.1f leanDeg=%.1f yaw=%.1f"),
      *HeroId, Path[0].X, Path[0].Y, Path[1].X, Path[1].Y, Path[2].X, Path[2].Y, Hold, Plans[0].StepMs,
      MoveAnimParams.HopHeightRel, MoveAnimParams.TravelLeanDeg, MoveAnimParams.bEaseEnds ? 1 : 0, Pose.Edge, Pose.HopUU,
      Pose.LeanDeg, Pose.YawDeg));
  return true;
}

// ---- W4-A render bench (-Bench) -------------------------------------------
// Backend-less, deterministic scene: a captured game state on an original map
// (default Config/Bench/S08BenchMarmoreal.json since 2026-10-04 - real boards
// only; S08BenchSarpedon.json via -BenchFixture; staged as UFS) goes through the same
// SyncBoardFromApplied path as a live snapshot, so the board, the light
// profile, the fighters and the game layer are exactly the -ArtPreview ones.
// Per view (default K1 + K2 5x on the viewer's hero): warm-up (first view),
// settle, a measurement window (frame / GPU / game / render thread ms; GPU
// from RHIGetGPUFrameCycles, which excludes idle bubbles on D3D12), optional
// CsvProfile Start/Stop (per-pass GPU with -csvGpuStats), ProfileGPU, then one
// SHOT with the RENDER fingerprint. Frame rate is unlimited (t.MaxFPS 0,
// VSync 0) unless -BenchFps=N. Flags: -Bench -ArtPreview -BenchOut=<dir>
// [-BenchFixture=<json>] [-BenchViews=K1+K2x5] [-BenchWarmup=30]
// [-BenchSettle=8] [-BenchMeasure=20] [-BenchCsv] [-BenchNoProfileGPU]
// [-BenchShotDelay=3] (seconds from the end of the measurement window to the
// shot; it only waits for the ProfileGPU frame, so it applies only with
// -BenchNoProfileGPU: AN-18 clip-pose sheets pass 0, the default keeps 3).
namespace S08GmBench {
#if !UE_BUILD_SHIPPING
struct FS08BenchState {
  bool bInit = false;
  int32 Step = 0;
  float NextAt = 0.0f;
  float Warmup = 30.0f;
  float Settle = 8.0f;
  float Measure = 20.0f;
  TArray<FString> Views;
  int32 View = 0;
  FString OutDir;
  bool bProfileGpu = true;
  float ShotDelay = 3.0f;  // -BenchShotDelay=, used only without ProfileGPU (which needs its 3 s frame)
  bool bCsv = false;
  FString HeroId;
  FString ShotPath;
  float StepStart = 0.0f;
  bool bSettleLogged = false;
  TArray<float> FrameMs, GpuMs, GameMs, RenderMs;
  // AN-17 (ВР-17): -BenchClipPose - the pose stand, the outer loop over Poses x Views
  bool bClipPose = false;
  TArray<S08HeroesV2::FBenchClipPoseSpec> Poses;
  int32 Pose = 0;
};
FS08BenchState GS08Bench;

void S08BenchSetCvar(const TCHAR* Name, const FString& Value) {
  if (IConsoleVariable* V = IConsoleManager::Get().FindConsoleVariable(Name)) {
    V->Set(*Value, ECVF_SetByConsole);
  }
}
#endif  // !UE_BUILD_SHIPPING

float S08BenchViewZoom(const FString& View) {
  // "K1" = overview, "K2x5" = zoom 5 on the hero, "K2x1.6" = 1.6,
  // "K1x0.65" = wheel zoom-out of the overview (ENV-MAPS first frames).
  // ENV-U9: every zoom is relative to the overview, which on the map-image
  // boards is the fit x 1.25 = 2340.2 uu ("K1"); "K2x1.6" = 1462.6 uu there
  // (the pre-ENV-U9 K2x1.6 framing, 1170.1 uu, is "K2x2"); "K1x0.65" stops
  // at the far limit fit / 0.65 = 2880.2 uu (zoom 0.81, the same frame as
  // the first frames' K1x0.65); "K1x1.25" = a centred zoom-in with nothing
  // selected = the fit, 1872.2 uu (the pre-ENV-U9 K1 framing).
  int32 X = INDEX_NONE;
  if (View.FindChar(TCHAR('x'), X)) return FCString::Atof(*View.Mid(X + 1));
  return 1.0f;
}
}  // namespace S08GmBench

void AS08FlowGameMode::RunRenderBench() {
#if !UE_BUILD_SHIPPING
  S08GmBench::FS08BenchState& B = S08GmBench::GS08Bench;
  if (B.Step == 99) return;
  auto Finish = [&](const FString& Line) {
    // A PNG can exist before its worker has queued the final SHOT captured hash.
    DrainPendingScreenshotWrites();
    FS08Trace::Write(Line);
    FS08Trace::Close();
    B.Step = 99;
    FGenericPlatformMisc::RequestExit(false);
  };
  const TCHAR* Cmd = FCommandLine::Get();
  if (!B.bInit) {
    B.bInit = true;
    FParse::Value(Cmd, TEXT("BenchWarmup="), B.Warmup);
    FParse::Value(Cmd, TEXT("BenchSettle="), B.Settle);
    FParse::Value(Cmd, TEXT("BenchMeasure="), B.Measure);
    FString Views = TEXT("K1+K2x5");
    FParse::Value(Cmd, TEXT("BenchViews="), Views);
    Views.ParseIntoArray(B.Views, TEXT("+"), true);
    FParse::Value(Cmd, TEXT("BenchOut="), B.OutDir);
    B.bProfileGpu = !FParse::Param(Cmd, TEXT("BenchNoProfileGPU"));
    FParse::Value(Cmd, TEXT("BenchShotDelay="), B.ShotDelay);
    B.ShotDelay = FMath::Max(0.0f, B.ShotDelay);
    B.bCsv = FParse::Param(Cmd, TEXT("BenchCsv"));
    FString Fixture = ArtView.IsValid() ? ArtView->Fixture
                                        : FPaths::Combine(FPaths::ProjectConfigDir(), TEXT("Bench"), TEXT("S08BenchMarmoreal.json"));
    FParse::Value(Cmd, TEXT("BenchFixture="), Fixture);
    // ENV-MAPS live tune: the fixture init below, then the session owns the views (S08FlowGameModeLiveTune.cpp)
    const bool bLiveTune = S08LiveTune::Enabled();
    if (!bLiveTune && !ArtView.IsValid() && (B.OutDir.IsEmpty() || B.Views.Num() == 0)) {
      Finish(TEXT("BENCH FAILED usage: -BenchOut=<dir> and -BenchViews=K1+K2x5 are required"));
      return;
    }
    FS08Snapshot Snap;
    TSharedPtr<FJsonObject> Root;
    if (!S08GmInternal::LoadGameStateFixture(Fixture, Snap, &Root) || !Root.IsValid()) {
      Finish(FString::Printf(TEXT("BENCH FAILED fixture load %s"), *Fixture));
      return;
    }
    Root->TryGetStringField(TEXT("benchViewerId"), BenchViewerId);
    Root->TryGetStringField(TEXT("benchBoardId"), BenchBoardId);
    if (!FS08BoardModel::DecodeFighters(Snap.Fighters, MatchState.Fighters) || !MatchState.BoardModel.Decode(Snap.BoardState)) {
      Finish(TEXT("BENCH FAILED fighters/board decode"));
      return;
    }
    for (const FS08BoardFighter& F : MatchState.Fighters) {
      if (F.OwnerId == BenchViewerId && F.bIsHero) B.HeroId = F.Id;
    }
    float Fps = 0.0f;
    const bool bFps = FParse::Value(Cmd, TEXT("BenchFps="), Fps);
    // Art View keeps the client's own frame cap (60 FPS, AGENTS.md "Unreal GPU load") unless -BenchFps= is given
    if (!ArtView.IsValid() || bFps) {
      S08GmBench::S08BenchSetCvar(TEXT("t.MaxFPS"), FString::SanitizeFloat(Fps));
      S08GmBench::S08BenchSetCvar(TEXT("r.VSync"), TEXT("0"));
      S08GmBench::S08BenchSetCvar(TEXT("r.ProfileGPU.ShowUI"), TEXT("0"));
    }
    if (bLiveTune) LiveTuneBeforeBuild();
    SyncBoardFromApplied();
    // MS-T-08 (04 §6.4): -BenchMoveDraft lays a draft over the fixture; a mismatch or a refused operation takes no frame
    FString MoveDraftPath;
    if (FParse::Value(Cmd, TEXT("BenchMoveDraft="), MoveDraftPath) && !MoveDraftPath.IsEmpty()) {
      FString MoveDraftError;
      if (!ApplyBenchMoveDraft(Snap, MoveDraftPath, MoveDraftError)) {
        Finish(FString::Printf(TEXT("BENCH FAILED move-draft %s: %s"), *FPaths::GetCleanFilename(MoveDraftPath),
                               *MoveDraftError));
        return;
      }
    }
    // DE-021 (W-12): -BenchMovePose=<ms> holds the viewer's hero <ms> into a move - the A/B frames of hop and lean
    double MovePoseMs = 0.0;
    if (FParse::Value(Cmd, TEXT("BenchMovePose="), MovePoseMs) && MovePoseMs > 0.0) {
      FString MovePoseError, PosedId;
      if (!ApplyBenchMovePose(B.HeroId, MovePoseMs, PosedId, MovePoseError)) {
        Finish(FString::Printf(TEXT("BENCH FAILED move-pose: %s"), *MovePoseError));
        return;
      }
      B.HeroId = PosedId;  // the K2 views focus the moving figure
    }
    // AN-17 (ВР-17): -BenchClipPose - the pose stand over Poses x Views (S08FlowGameModeFigures.cpp)
    B.bClipPose = BenchParseClipPoses(Cmd, B.Poses, B.HeroId, B.Views.Num());
    B.HeroId = S08FxBenchFocus(Cmd, B.HeroId);  // VS-6 F3: -BenchFocusFighter= (the K2 views of the death / ability FX)
    // DE-028 (W-28): -BenchTurnHud=<ms> lays the two DE-023 turn portraits (the fixture's heroes, my turn) over the
    // scene with their clock frozen <ms> after my turn started - the A/B frames of the ring (-S08TurnRingIcon=<id>),
    // the tracker and the heart (-S08HeartGlow) on a real board. Review tooling only: the live HUD is not built here.
    double TurnHudMs = -1.0;
    if (FParse::Value(Cmd, TEXT("BenchTurnHud="), TurnHudMs) && TurnHudMs >= 0.0) {
      GalleryPortraitsBegin(/*bFromBenchFixture=*/true);
      GalleryPortraitsAt(static_cast<float>(TurnHudMs));
      FS08Trace::Write(FString::Printf(TEXT("BENCH turn-hud at=%.0f portraits=%d"), TurnHudMs, GalleryPortraits.Num()));
    }
    // DE-029 (W-17): -BenchResult=results|board - the result screen over the fixture's terminal body on a real map
    // (the frame of the modal and of the final board); -BenchResultLoser gives the viewer the defeat. Review tooling.
    FString ResultMode;
    if (FParse::Value(Cmd, TEXT("BenchResult="), ResultMode) && !ResultMode.IsEmpty()) {
      BenchResultBegin(Snap, ResultMode.Equals(TEXT("board"), ESearchCase::IgnoreCase),
                       FParse::Param(Cmd, TEXT("BenchResultLoser")));
    }
    // DE-030 (W-19): -BenchDeckPanel=own|opp -BenchDeckLists=<gameDeckLists answer> - the deck side panel over the
    // fixture's hands and discard piles on a real map. Review tooling.
    FString DeckSide, DeckListsPath;
    if (FParse::Value(Cmd, TEXT("BenchDeckPanel="), DeckSide) && !DeckSide.IsEmpty() &&
        FParse::Value(Cmd, TEXT("BenchDeckLists="), DeckListsPath) && !DeckListsPath.IsEmpty()) {
      if (!BenchDeckPanelBegin(Snap, DeckSide, DeckListsPath)) {
        Finish(FString::Printf(TEXT("BENCH FAILED deck-panel %s"), *FPaths::GetCleanFilename(DeckListsPath)));
        return;
      }
    }
    // Z-2 FX (VS-6): -BenchFx=<mode> stages an FX look deterministically for the bench views - the FX-02 print
    // placard, the hover / defense / hit channel states of FX-06/17/19 (S08FlowGameModeFx.cpp).
    FString BenchFxSpec;
    if (FParse::Value(Cmd, TEXT("BenchFx="), BenchFxSpec, /*bShouldStopOnSeparator=*/false) &&
        !BenchFxSpec.TrimStartAndEnd().IsEmpty()) {
      S08FxBenchStep(BenchFxSpec);
    }
    // 29-Map Interactive Diorama Hotspots: -BenchHotspot=<id|all> spawns frozen deterministic bursts + +35% light peak.
    FString BenchHotspotSpec;
    if (FParse::Value(Cmd, TEXT("BenchHotspot="), BenchHotspotSpec) && !BenchHotspotSpec.TrimStartAndEnd().IsEmpty()) {
      if (BoardActor) BoardActor->TriggerBenchHotspots(BenchHotspotSpec.TrimStartAndEnd());
    }
    FS08Trace::Write(FString::Printf(
        TEXT("BENCH scene fixture=%s board=%dx%d fighters=%d viewer=%s hero=%s art=%d profile=%s views=%s warmup=%.0f settle=%.0f measure=%.0f fps=%.0f profileGpu=%d csv=%d"),
        *FPaths::GetCleanFilename(Fixture), MatchState.BoardModel.Width, MatchState.BoardModel.Height, MatchState.Fighters.Num(),
        *BenchViewerId, B.HeroId.IsEmpty() ? TEXT("-") : *B.HeroId,
        BoardActor && BoardActor->IsArtActive() ? 1 : 0,
        BoardActor && !BoardActor->GetArtProfileId().IsEmpty() ? *BoardActor->GetArtProfileId() : TEXT("-"),
        *Views, B.Warmup, B.Settle, B.Measure, Fps, B.bProfileGpu ? 1 : 0, B.bCsv ? 1 : 0));
    if (!B.bProfileGpu && !FMath::IsNearlyEqual(B.ShotDelay, 3.0f)) {
      FS08Trace::Write(FString::Printf(TEXT("BENCH shot-delay=%.2f"), B.ShotDelay));
    }
    B.Step = 1;
    B.NextAt = Elapsed + B.Warmup;
    if (ArtView.IsValid()) {
      ArtViewAfterBuild(B.HeroId);
      B.Step = 97;  // Art Tuner M1: the free view from here on (ArtViewTick), no view walk, no exit
    }
    if (bLiveTune) {
      LiveTuneAfterBuild(B.Warmup, B.Settle, B.Measure, Fps, Fixture, B.HeroId);
      B.Step = 98;  // the live-tune session from here on (RunLiveTune)
    }
    return;
  }
  if (B.Step == 98) {
    RunLiveTune();
    return;
  }
  if (B.Step == 97) return;
  const FString View = B.Views.IsValidIndex(B.View) ? B.Views[B.View] : FString();
  switch (B.Step) {
    case 1:  // warm-up (shader/PSO caches, Lumen surface cache and history)
      if (Elapsed < B.NextAt) return;
      FS08Trace::Write(FString::Printf(TEXT("BENCH warmup done elapsed=%.1f"), Elapsed));
      S08FxBenchFieldFinish(true);  // VS-6 F1: the -BenchFx field state again (the board refreshed it) + the systems
      B.Step = B.bClipPose ? 7 : 2;  // AN-17: the pose stand applies its first pose before the first view
      return;
    case 2: {  // view setup
      BenchSetupView(View, B.HeroId);
      S08FxBenchFieldFinish();  // VS-6 F1: the view setup reselects - the -BenchFx field state lands again
      B.StepStart = Elapsed;
      B.bSettleLogged = false;
      B.Step = 3;
      return;
    }
    case 3: {  // camera settle, then a Lumen / TSR history settle
      const bool bSettled = BenchCameraSettled();
      if (!bSettled && Elapsed - B.StepStart < 20.0f) return;
      if (!B.bSettleLogged) {
        B.bSettleLogged = true;
        B.NextAt = Elapsed + B.Settle;
        FS08Trace::Write(FString::Printf(TEXT("BENCH view=%s camera settled=%d dist=%.1f target=%.1f zoom=%.2f"),
                                         *View, bSettled ? 1 : 0, BoardInput->CameraZoom.Current, BoardInput->CameraZoom.Target,
                                         BoardInput->CameraZoom.ZoomOf(BoardInput->CameraZoom.Current)));
      }
      if (Elapsed < B.NextAt) return;
      B.FrameMs.Reset();
      B.GpuMs.Reset();
      B.GameMs.Reset();
      B.RenderMs.Reset();
      if (B.bCsv && GEngine) GEngine->Exec(GetWorld(), TEXT("CsvProfile Start"));
      B.StepStart = Elapsed;
      B.Step = 4;
      return;
    }
    case 4:  // measurement window
      B.FrameMs.Add(static_cast<float>(FApp::GetDeltaTime() * 1000.0));
      B.GpuMs.Add(static_cast<float>(FPlatformTime::ToMilliseconds(RHIGetGPUFrameCycles())));
      B.GameMs.Add(static_cast<float>(FPlatformTime::ToMilliseconds(GGameThreadTime)));
      B.RenderMs.Add(static_cast<float>(FPlatformTime::ToMilliseconds(GRenderThreadTime)));
      if (Elapsed - B.StepStart < B.Measure) return;
      if (B.bCsv && GEngine) GEngine->Exec(GetWorld(), TEXT("CsvProfile Stop"));
      FS08Trace::Write(FString::Printf(TEXT("BENCH measure view=%s window=%.1f %s"), *View, Elapsed - B.StepStart,
                                       *S08GmInternal::PerfStats(B.FrameMs, B.GpuMs, B.GameMs, B.RenderMs)));
      FS08Trace::Write(S08RenderFingerprint(
          GetWorld(), BoardActor ? BoardActor->GetAppliedRender() : FS08AppliedRender(), TEXT("BENCH")));
      if (B.bProfileGpu && GEngine) {
        GEngine->Exec(GetWorld(), TEXT("ProfileGPU"));
        FS08Trace::Write(FString::Printf(TEXT("BENCH profilegpu view=%s requested (dump in Unmatched.log, LogRHI)"), *View));
      }
      B.NextAt = Elapsed + (B.bProfileGpu ? 3.0f : B.ShotDelay);
      B.Step = 5;
      return;
    case 5:  // shot (after the ProfileGPU frame)
      if (Elapsed < B.NextAt) return;
      // ENV-MAPS P7c: the camera of the frame itself (the 'camera settled' line is written when the tween enters the 1 %
      // band, e.g. Fitx1.45 2707.3 of 2714.6; the tween ends on the target before the settle + measure windows end)
      FS08Trace::Write(FString::Printf(TEXT("BENCH view=%s shot-camera dist=%.1f target=%.1f exact=%d focus=%s"), *View,
                                       BoardInput->CameraZoom.Current, BoardInput->CameraZoom.Target,
                                       FMath::IsNearlyEqual(BoardInput->CameraZoom.Current, BoardInput->CameraZoom.Target, 0.05f) ? 1 : 0,
                                       *BoardInput->CameraZoom.CurrentFocus.ToCompactString()));
      B.ShotPath = FPaths::Combine(B.OutDir, B.bClipPose ? BenchClipPoseShotName(View, B.Poses[B.Pose])
                                                         : S08LiveTune::ShotFileName(View));
      if (B.bClipPose) BenchTraceFigRects(View);  // AN-17: one figrect per figure at the shot frame
      TakeEvidenceShot(B.ShotPath);
      B.NextAt = Elapsed + 15.0f;
      B.Step = 6;
      return;
    case 6:
      if (!FPaths::FileExists(B.ShotPath) && Elapsed < B.NextAt) return;
      FS08Trace::Write(FString::Printf(TEXT("BENCH shot view=%s saved=%d path=%s"), *View,
                                       FPaths::FileExists(B.ShotPath) ? 1 : 0, *B.ShotPath));
      ++B.View;
      if (B.View < B.Views.Num()) {
        B.Step = 2;
        return;
      }
      if (B.bClipPose && B.Pose + 1 < B.Poses.Num()) {  // AN-17: the next pose over the same views
        ++B.Pose;
        B.View = 0;
        B.Step = 7;
        return;
      }
      Finish(FString::Printf(TEXT("BENCH done views=%d%s elapsed=%.1f"), B.Views.Num(),
                             B.bClipPose ? *FString::Printf(TEXT(" poses=%d"), B.Poses.Num()) : TEXT(""),
                             Elapsed));
      return;
    case 7:  // AN-17 (ВР-17): -BenchClipPose - every living v2 figure holds pose B.Pose (frozen) for all its views
      BenchHoldClipPoses(B.Poses[B.Pose], B.Pose + 1, B.Poses.Num());
      B.Step = 2;
      return;
    default:
      return;
  }
#endif  // !UE_BUILD_SHIPPING
}

void AS08FlowGameMode::BenchSetupView(const FString& View, const FString& HeroId) {
  const float Zoom = S08GmBench::S08BenchViewZoom(View);
  // ENV-U9: a "K1..." view never selects the hero (centred on the board); "K2..." focuses it.
  const bool bCentredView = View.StartsWith(TEXT("K1"));
  if (View.StartsWith(TEXT("Fitx")) && Zoom > 0.0f && BoardInput->CameraZoom.Fit > 0.0f) {
    // ENV-MAPS P7: "Fitx<m>" = centred at the board fit x m (the concept camera C0 of the map dioramas:
    // Fitx1.45 = 2714.6 uu on Marmoreal / Sarpedon), clamped to the wheel limits. Note: <m> multiplies the
    // distance here, unlike the K-views' zoom ratio.
    SelectFighter(FString());
    const FS08ZoomStep ZoomStep = BoardInput->CameraZoom.BenchDistance(BoardInput->CameraZoom.Fit * Zoom);
    FS08Trace::Write(FString::Printf(TEXT("BENCH view=%s centred fit-mul=%.3f target=%.1f fit=%.1f clamp=%d"), *View,
                                     Zoom, ZoomStep.To, BoardInput->CameraZoom.Fit, ZoomStep.bClamped ? 1 : 0));
  } else if (Zoom > 1.0f && !bCentredView && !HeroId.IsEmpty()) {
    SelectFighter(HeroId);
    const FS08ZoomStep ZoomStep = BoardInput->CameraZoom.FocusZoom(Zoom);
    FS08Trace::Write(FString::Printf(TEXT("BENCH view=%s focus hero=%s zoom=%.2f target=%.1f clamp=%d"), *View,
                                     *HeroId, Zoom, ZoomStep.To, ZoomStep.bClamped ? 1 : 0));
  } else if (Zoom > 1.0f && bCentredView) {
    // "K1x1.25": nothing selected, so the follow rig (>= 1.2x) has no target and the focus stays at the centre.
    SelectFighter(FString());
    const FS08ZoomStep ZoomStep = BoardInput->CameraZoom.FocusZoom(Zoom);
    FS08Trace::Write(FString::Printf(TEXT("BENCH view=%s centred zoom=%.2f target=%.1f fit=%.1f clamp=%d"), *View,
                                     Zoom, ZoomStep.To, BoardInput->CameraZoom.Fit, ZoomStep.bClamped ? 1 : 0));
  } else if (Zoom > 0.0f && Zoom < 1.0f) {
    // ENV-MAPS "K1x0.65": zoom-out from the overview by wheel notches (the
    // player's own path), stopping at the requested zoom or the far limit
    // (fit / OverviewOutRatio: 0.65x of the overview on grids, 0.8125x =
    // 2880.2 uu = one notch on the ENV-U9 map boards).
    SelectFighter(FString());
    FS08ZoomStep ZoomStep = BoardInput->CameraZoom.ReturnToOverview();
    const float Wanted = BoardInput->CameraZoom.Overview / Zoom;
    for (int32 Notch = 0; Notch < 16 && BoardInput->CameraZoom.Target < Wanted - 0.5f && ZoomStep.Limit != ES08ZoomLimit::Far;
         ++Notch) {
      ZoomStep = BoardInput->CameraZoom.Wheel(-1);
    }
    FS08Trace::Write(FString::Printf(TEXT("BENCH view=%s zoom-out wanted=%.2f target=%.1f zoom=%.2f limit=%s"),
                                     *View, Zoom, BoardInput->CameraZoom.Target, BoardInput->CameraZoom.ZoomOf(BoardInput->CameraZoom.Target),
                                     S08ZoomLimitName(ZoomStep.Limit)));
  } else {
    SelectFighter(FString());
    BoardInput->CameraZoom.ReturnToOverview();
    FS08Trace::Write(FString::Printf(TEXT("BENCH view=%s overview target=%.1f fit=%.1f"), *View, BoardInput->CameraZoom.Target,
                                     BoardInput->CameraZoom.Fit));
  }
  // MS-T-08: a -BenchMoveDraft scene keeps the draft's selection on the board in every view (the camera focus above
  // only moves the camera)
  // DE-021 -BenchMovePose: a travelling figure shows no reach plates (the camera still follows the selection)
  if (bBenchMovePose && BoardActor) BoardActor->SetSelectedFighter(FString(), TSet<uint64>());
  if (bBenchMoveDraft && BoardActor) {
    if (CommandUi.IsPendingMovePlace()) {
      BoardActor->SetSelectedFighter(CommandUi.PendingFighterId, CommandUi.PendingCells); // MS-T-12 pending scene
    } else {
      BoardActor->SetSelectedFighter(CommandUi.SelectedFighterId, CommandUi.ReachableCells);
    }
  }
}

bool AS08FlowGameMode::BenchCameraSettled() const {
  const float DistErrPct = BoardInput->CameraZoom.Target > 0.0f
      ? 100.0f * FMath::Abs(BoardInput->CameraZoom.Current - BoardInput->CameraZoom.Target) / BoardInput->CameraZoom.Target : 100.0f;
  const float FocusErr = FVector::Dist(BoardInput->CameraZoom.CurrentFocus, BoardInput->CameraZoom.TargetFocus);
  return DistErrPct < 1.0f && FocusErr < 1.0f;
}
