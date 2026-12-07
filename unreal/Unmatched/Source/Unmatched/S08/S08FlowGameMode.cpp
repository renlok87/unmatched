// Core lifecycle (BeginPlay, Tick, EndPlay, stage transitions) and perf probe for AS08FlowGameMode.
#include "S08FlowGameMode.h"
#include "S08FlowGameModeInternal.h"
#include "S08BoardActor.h"
#include "S08AudioDirectorComponent.h"
#include "S08IconMotion.h"
#include "S08ArtLook.h"
#include "S08Render.h"
#include "S08ArtHudViews.h"
#include "S08TraceLog.h"
#include "S08ArtTuner.h"
#include "S08ArtView.h"
#include "S08LiveTune.h"
#include "S08UserSettings.h"
#include "DynamicRHI.h"
#include "Engine/Engine.h"
#include "Engine/GameInstance.h"
#include "Engine/GameViewportClient.h"
#include "Engine/World.h"
#include "Framework/Application/SlateApplication.h"
#include "GameFramework/GameUserSettings.h"
#include "HAL/IConsoleManager.h"
#include "HAL/PlatformMisc.h"
#include "InputCoreTypes.h"
#include "Misc/App.h"
#include "Misc/CommandLine.h"
#include "Misc/CoreDelegates.h"
#include "Modules/ModuleManager.h"
#include "RenderTimer.h"
#include "Styling/SlateTypes.h"
#include "UnrealClient.h"
#include "Widgets/Layout/SConstraintCanvas.h"
#include "Widgets/SBoxPanel.h"

namespace S08GmInternal {

FS08ArtProbeState& ArtProbe() {
  static FS08ArtProbeState Instance;
  return Instance;
}

float PerfPercentile(TArray<float> Values, float Fraction) {
  if (Values.Num() == 0) return 0.0f;
  Values.Sort();
  const int32 Index = FMath::Clamp(FMath::CeilToInt(Fraction * Values.Num()) - 1, 0,
                                   Values.Num() - 1);
  return Values[Index];
}

float PerfMean(const TArray<float>& Values) {
  if (Values.Num() == 0) return 0.0f;
  double Sum = 0.0;
  for (const float V : Values) Sum += V;
  return static_cast<float>(Sum / Values.Num());
}

FString PerfStats(const TArray<float>& FrameMs, const TArray<float>& GpuMs,
                  const TArray<float>& GameMs, const TArray<float>& RenderMs) {
  const float MeanFrame = PerfMean(FrameMs);
  int32 Hitches = 0;
  float MaxFrame = 0.0f;
  for (const float V : FrameMs) {
    if (V > 50.0f) ++Hitches;
    MaxFrame = FMath::Max(MaxFrame, V);
  }
  return FString::Printf(
      TEXT("frames=%d fps=%.2f frameMs avg=%.2f p50=%.2f p95=%.2f p99=%.2f max=%.2f hitches50=%d ")
      TEXT("gpuMs avg=%.2f p50=%.2f p95=%.2f gameMs avg=%.2f p95=%.2f renderMs avg=%.2f p95=%.2f"),
      FrameMs.Num(), MeanFrame > 0.0f ? 1000.0f / MeanFrame : 0.0f, MeanFrame,
      PerfPercentile(FrameMs, 0.50f), PerfPercentile(FrameMs, 0.95f),
      PerfPercentile(FrameMs, 0.99f), MaxFrame, Hitches, PerfMean(GpuMs),
      PerfPercentile(GpuMs, 0.50f), PerfPercentile(GpuMs, 0.95f), PerfMean(GameMs),
      PerfPercentile(GameMs, 0.95f), PerfMean(RenderMs),
      PerfPercentile(RenderMs, 0.95f));
}

void WritePerfConfig() {
  const IConsoleVariable* MaxFps =
      IConsoleManager::Get().FindConsoleVariable(TEXT("t.MaxFPS"));
  const IConsoleVariable* VSync = IConsoleManager::Get().FindConsoleVariable(TEXT("r.VSync"));
  const UGameUserSettings* Settings = GEngine ? GEngine->GetGameUserSettings() : nullptr;
  FS08Trace::Write(FString::Printf(
      TEXT("PERF config tMaxFPS=%.1f frameRateLimit=%.1f vsync=%d smoothFrameRate=%d fixedFrameRate=%d rhi=%s"),
      MaxFps ? MaxFps->GetFloat() : -1.0f, Settings ? Settings->GetFrameRateLimit() : -1.0f,
      VSync ? VSync->GetInt() : -1, GEngine && GEngine->bSmoothFrameRate ? 1 : 0,
      GEngine && GEngine->bUseFixedFrameRate ? 1 : 0,
      GDynamicRHI ? GDynamicRHI->GetName() : TEXT("none")));
}

}  // namespace S08GmInternal

// ENV-MAPS live tune: the -Bench measure line format for S08FlowGameModeLiveTune.cpp (S08LiveTune.h).
FString S08LiveTunePerfStats(const TArray<float>& FrameMs, const TArray<float>& GpuMs, const TArray<float>& GameMs,
                             const TArray<float>& RenderMs) {
  return S08GmInternal::PerfStats(FrameMs, GpuMs, GameMs, RenderMs);
}

AS08FlowGameMode::AS08FlowGameMode() {
  PrimaryActorTick.bCanEverTick = true;
  DefaultPawnClass = nullptr;
  // ROAD-01 Stages 2 & 3: default subobject components own audio runtime, match presentation, and board input.
  AudioDirector = CreateDefaultSubobject<US08AudioDirectorComponent>(TEXT("AudioDirector"));
  MatchPresentation = CreateDefaultSubobject<US08MatchPresentationComponent>(TEXT("MatchPresentation"));
  BoardInput = CreateDefaultSubobject<US08BoardInputComponent>(TEXT("BoardInput"));
}

AS08FlowGameMode::~AS08FlowGameMode() = default;

void AS08FlowGameMode::BeginPlay() {
  Super::BeginPlay();

  FString HttpUrl;
  FString WsUrl;
  US08MatchSessionSubsystem::ResolveEndpoints(HttpUrl, WsUrl);

  // ROAD-01 Stage 1: acquire/bind FS08FlowController through US08MatchSessionSubsystem.
  if (UGameInstance* GI = GetGameInstance()) {
    MatchSession = GI->GetSubsystem<US08MatchSessionSubsystem>();
    if (MatchSession.IsValid()) {
      Flow = MatchSession->CreateOrGetSession(HttpUrl, WsUrl, /*bForceRecreate=*/true);
    }
  }
  if (!Flow.IsValid()) {
    Flow = MakeShared<FS08FlowController>(HttpUrl, WsUrl);
  }
  BindManeuverDraftCache();
  TWeakObjectPtr<AS08FlowGameMode> WeakSelf(this);
  ES08Stage PrevFlowStage = ES08Stage::Boot;
  FlowOnStageHandle = Flow->OnStage.AddLambda([WeakSelf, PrevFlowStage](ES08Stage Stage) mutable {
    AS08FlowGameMode* Self = WeakSelf.Get();
    if (!Self) return;
    Self->OnStageChanged(PrevFlowStage, Stage);
    PrevFlowStage = Stage;
    Self->RefreshUi();
  });
  FlowOnRoomHandle = Flow->OnRoom.AddLambda([WeakSelf](const FS08RoomState& Room) {
    AS08FlowGameMode* Self = WeakSelf.Get();
    if (!Self) return;
    Self->AudioOnRoom(Room);  // AU-S5: create / join / leave / ready
    Self->RefreshUi();
    // S10/GD-040: a terminal room row while the match is LIVE re-renders the
    // HUD even without a fresh snapshot - the interruption screen (ABORTED)
    // or the settled result screen must appear immediately.
    if (Self->Flow.IsValid() && Self->Flow->GetStage() == ES08Stage::Started) Self->RefreshHud();
  });
  FlowOnErrorHandle = Flow->OnFlowError.AddLambda([WeakSelf](const FS08GraphQLError& Error) {
    AS08FlowGameMode* Self = WeakSelf.Get();
    if (!Self) return;
    // BUG-LIVE-02 / BUG-LIVE-03: benign VS_AI resolveCombat race - wait silently for WS snapshot.
    if (FS09AutoDraftTransitions::IsBenignVsAiResolveRace(Self->Flow.IsValid() && Self->Flow->IsVsAiRoom(),
                                                          Error.RuleCode)) {
      Self->RefreshHud();
      return;
    }
    Self->TraceLines.Add(TEXT("[error] ") + Error.Code + TEXT(": ") + Error.Message);
#if !UE_BUILD_SHIPPING
    Self->NoteTourneyRejection(Error.Code, Error.Message);
#endif
    // GD-038 (ACC-021): an expired session routes the player back to the
    // login screen - visible, no automatic retry anywhere.
    if (Error.Code == TEXT("SESSION_EXPIRED")) {
#if UE_BUILD_SHIPPING
      Self->Toast = TEXT("session expired - sign in again");
#else
      Self->Toast = TEXT("session expired - sign in again (F10 panel)");
#endif
      Self->ToastUntil = Self->Elapsed + 10.0f;
    }
    Self->RefreshUi();
    Self->RefreshHud();
  });
  FlowOnLeaveFailedHandle = Flow->OnLeaveFailed.AddLambda([WeakSelf](const FS08GraphQLError& Error) {
    AS08FlowGameMode* Self = WeakSelf.Get();
    if (!Self || !Self->bS09LobbyReturnSent) return;
    Self->bS09LobbyReturnSent = false;
    Self->bS09AutoLeaveRetryBlocked = true;
    Self->Toast = TEXT("lobby return failed: ") + Error.Message + TEXT(" (press L to retry)");
    Self->ToastUntil = Self->Elapsed + 6.0f;
    FS08Trace::Write(TEXT("RESULT lobby-return failed: ") + Error.Code);
    Self->RefreshHud();
  });
  FlowOnCommandRejectedHandle = Flow->OnCommandRejected.AddLambda([WeakSelf](const FString& Tag, const FString& Reason) {
    AS08FlowGameMode* Self = WeakSelf.Get();
    if (!Self) return;
#if !UE_BUILD_SHIPPING
    Self->NoteTourneyRejection(Tag, Reason);
#endif
    // S10 review P1(5): a definitively rejected attack (the server ANSWERED -
    // e.g. the 401-then-refresh path - so the command is provably not
    // applied) must not leave the AttackDraft parked: S09AUTO returned on
    // every tick at the line below the plan while mode stayed AttackDraft.
    // Close the draft and count the bounded per-turn retry; the next tick
    // re-decides against fresh authoritative state.
    if (Tag != TEXT("ATTACK")) return;
    if (Self->CommandUi.Mode != ES09CommandMode::AttackDraft) return;
    Self->NextCommandAt = FS09AutoDraftTransitions::AttackDraftRejected(
        Self->CommandUi.Mode, Self->CommandUi.AttackAttackerId, Self->CommandUi.AttackTargetId,
        Self->CommandUi.AttackCardId, Self->S09AttackAutoBudget, Self->Elapsed);
    FS08Trace::Write(FString::Printf(
        TEXT("S09AUTO attack rejected by the server (%d/%d retries this turn) - draft reset; the command is never blindly resent"),
        Self->S09AttackAutoBudget.Sends, Self->S09AttackAutoBudget.Max));
    Self->RefreshHud();
  });
  // MS-T-06: classified server rejections of the maneuver commands.
  FlowOnRejectionHandle = Flow->OnRejection.AddUObject(this, &AS08FlowGameMode::HandleRejection);
  FlowOnTraceHandle = Flow->OnTrace.AddLambda([WeakSelf](const FString& Line) {
    AS08FlowGameMode* Self = WeakSelf.Get();
    if (!Self) return;
    Self->TraceLines.Add(Line);
    if (Self->TraceLines.Num() > 200) Self->TraceLines.RemoveAt(0, Self->TraceLines.Num() - 200);
    FS08Trace::Write(Line);
    Self->RefreshUi();
  });
  // GD-031: every applied/merged snapshot re-renders the authoritative board.
  FlowOnAppliedHandle = Flow->OnApplied.AddUObject(this, &AS08FlowGameMode::HandleApplied);
  FlowOnCuesHandle = Flow->OnCues.AddUObject(this, &AS08FlowGameMode::HandleCues);
  // MS-T-16 (04 §6.3): the motion settings of this run - US08UserSettings overridden by -S08ReducedMotion /
  // -S08AnimSpeed - drive the move animation and the MS-CUE schedule; -S08MoveHop / -S08MoveLean / -S08MoveEase are the
  // A/B review parameters (DE-028; defaults = 01 F-02 + AN-21 ВР-12: no hop, lean 10 deg, ease 80 ms on the ends).
  MoveMotion = S08Motion::Current();
  MoveAnimParams = FS08MoveAnimParams::FromCommandLine(FCommandLine::Get());
  Flow->SetMoveMotion(MoveMotion);
  // run D G-LIVE: the trace file opens further down (FS08Trace::Open) - the line waits in PendingTrace like the other
  // boot lines; written directly it was lost in every packaged client trace.
  ArtHud.PendingTrace.Add(FString::Printf(
      TEXT("MS-ANIM settings reduced=%d speed=%s shake=%d saved=%d hop=%.3f lean=%.1f leanIn=%.0f turn=%.0f settle=%.0f ease=%d easeMs=%.0f"),
      MoveMotion.bReducedMotion ? 1 : 0, S08Motion::SpeedName(MoveMotion.Speed), MoveMotion.bScreenShake ? 1 : 0,
      US08UserSettings::Get() ? 1 : 0, MoveAnimParams.HopHeightRel, MoveAnimParams.TravelLeanDeg,
      MoveAnimParams.LeanInMs, MoveAnimParams.TurnMs, MoveAnimParams.SettleMs, MoveAnimParams.bEaseEnds ? 1 : 0,
      MoveAnimParams.EaseMs));
  // DE-025: the stored settings (UI-ACC-012/013, the volumes - DE-032 applies them) and the combat speed of this run.
  if (const US08UserSettings* Settings = US08UserSettings::Get()) {
    ArtHud.PendingTrace.Add(FString::Printf(TEXT("SETTINGS saved %s combatSpeed=%.2f audioApplied=1"),
                                            *Settings->Describe(), CombatSpeedMul()));
  }
  InitCueSound();  // DE-032: the CUE sounds and the saved volumes (`CUE audio … applied=start`)
  InitAudioRuntime();  // AU-S4: music, VO + subtitles, ambience
  // R-03: the catch-up policy of the combat staging (K / T from the CVars s09.Catchup.* or -S09Catchup*=)
  MatchPresentation->PresentationCatchup.Configure(FS09CatchupConfig::Current());
  ArtHud.PendingTrace.Add(MatchPresentation->PresentationCatchup.GetConfig().TraceLine());
  SettingsChangedHandle = US08UserSettings::OnChanged.AddUObject(this, &AS08FlowGameMode::RefreshMotionSettings);
  bLastNextLevelModels = S08HeroesV2::ModularEnabled();
  LastWeatherModeSetting = US08UserSettings::WeatherModeNow();

  BuildUi();
  // W5b-R: SHOT lines of the HUD layer at the END of the requesting frame (actual visibility + painted geometry) and
  // the pixel provenance of every capture (the engine hands the pixels to this delegate instead of writing the PNG).
  EndFrameHandle = FCoreDelegates::OnEndFrame.AddUObject(this, &AS08FlowGameMode::HandleEndFrame);
  ScreenshotCapturedHandle =
      UGameViewportClient::OnScreenshotCaptured().AddUObject(this, &AS08FlowGameMode::HandleScreenshotCaptured);
  // BUG-LIVE-09: preload ImageWrapper DLL once at BeginPlay so the first screenshot capture never stalls ~250-400ms.
  FModuleManager::Get().LoadModule(TEXT("ImageWrapper"));

#if !UE_BUILD_SHIPPING
  // CLI: -S08Auto [-S08Create] [-S08HeroId=prisma-id]
  //      [-S08Maneuver] [-S08Shot=abs path] [-S08DropWsAfter=seconds]
  //      [-S08ExitAfter=seconds]. Login credentials come from the
  //      per-process environment (S08_EMAIL/S08_PASSWORD) and the joiner room
  //      code from S08_ROOM_CODE - NOT from the command line, where any local
  //      process listing could read them. -S08Code= stays as a manual
  //      (interactive) fallback only.
  bAuto = FParse::Param(FCommandLine::Get(), TEXT("S08Auto"));
  bAutoCreate = FParse::Param(FCommandLine::Get(), TEXT("S08Create"));
  bAutoManeuver = FParse::Param(FCommandLine::Get(), TEXT("S08Maneuver"));
  // M1 (MS-AT-32): opt-in plan of the driver on the opened draft; without the
  // flag the one-step driver is unchanged.
  AutoManeuverPlan = FS09MoveInput::AutoManeuverPlanFromCommandLine();
  if (!AutoManeuverPlan.IsEmpty() && !FS09MoveInput::IsKnownManeuverPlan(AutoManeuverPlan)) {
    UE_LOG(LogTemp, Warning, TEXT("S08 unknown -S08ManeuverPlan=%s - ignored"), *AutoManeuverPlan);
    AutoManeuverPlan.Reset();
  }
  // MS-R-32: the TASK-022 two-click quick move only behind this dev flag.
  bLegacyQuickMove = FS09MoveInput::LegacyQuickMoveEnabled();
  AutoEmail = FPlatformMisc::GetEnvironmentVariable(TEXT("S08_EMAIL"));
  AutoPassword = FPlatformMisc::GetEnvironmentVariable(TEXT("S08_PASSWORD"));
  AutoCode = FPlatformMisc::GetEnvironmentVariable(TEXT("S08_ROOM_CODE"));
  if (AutoCode.IsEmpty()) {
    FParse::Value(FCommandLine::Get(), TEXT("S08Code="), AutoCode);
  }
  FParse::Value(FCommandLine::Get(), TEXT("S08HeroId="), AutoHeroId);
  FParse::Value(FCommandLine::Get(), TEXT("S08Shot="), AutoShotPath);
  FParse::Value(FCommandLine::Get(), TEXT("S08DropWsAfter="), AutoDropWsAfter);
  FParse::Value(FCommandLine::Get(), TEXT("S08ManeuverAfter="), AutoManeuverAfter);
  FParse::Value(FCommandLine::Get(), TEXT("S08ManeuverDraftHold="), AutoManeuverDraftHold);
  FParse::Value(FCommandLine::Get(), TEXT("S08ManeuverDraftShot="), AutoManeuverDraftShot);
  AutoManeuverDraftHold = FMath::Clamp(AutoManeuverDraftHold, 0.0f, 10.0f);
  FParse::Value(FCommandLine::Get(), TEXT("S08ExitAfter="), AutoExitAfter);
  // Review tooling (S08ArtLook::ReviewTooling, -ArtPreview): the evidence shot, the K2 focus zoom and the own-hero
  // selection. The art look itself is the default (S08ArtLook::Enabled).
  if (S08ArtLook::ReviewTooling()) {
    FParse::Value(FCommandLine::Get(), TEXT("ArtPreviewShotAfter="), ArtPreviewShotAfter);
    FParse::Value(FCommandLine::Get(), TEXT("ArtPreviewFocusZoom="), ArtPreviewFocusZoom);
    bArtPreviewSelectOwnHero = FParse::Param(
        FCommandLine::Get(), TEXT("ArtPreviewSelectOwnHero"));
  }
  // S10/GD-039: the auto host create mode (-S08Mode=VS_AI drives the packaged
  // one-client VS_AI gate; anything else stays ONE_V_ONE).
  {
    FString Mode;
    FParse::Value(FCommandLine::Get(), TEXT("S08Mode="), Mode);
    if (Mode == TEXT("VS_AI")) AutoCreateMode = TEXT("VS_AI");
  }
  // GD-033 demo drive: -S09Flow (host plan: zero-move, step, multi-fighter,
  // end turn, discard) / -S09Flow + -S09FlowBoost (joiner plan: boost the
  // freshly drawn card). -S09ShotDir=<abs> writes numbered evidence shots.
  bAutoS09 = FParse::Param(FCommandLine::Get(), TEXT("S09Flow"));
  bAutoS09Boost = FParse::Param(FCommandLine::Get(), TEXT("S09FlowBoost"));
  FParse::Value(FCommandLine::Get(), TEXT("S09ShotDir="), S09ShotDir);
  FParse::Value(FCommandLine::Get(), TEXT("S09SchemeQuiet="), S09SchemeQuietSec);  // run F G-LIVE, see the header
  S09SchemeQuietSec = FMath::Clamp(S09SchemeQuietSec, 0.0f, 10.0f);
  // S10/GD-040 opt-in packaged proof harness: -S10AbortProof arms the
  // interruption evidence drive (screen shot -> ONE leaveGame -> lobby shot
  // -> clean early exit). Without the flag the drive stays fully dormant -
  // the normal UI path never changes.
  bS10AbortProof = FParse::Param(FCommandLine::Get(), TEXT("S10AbortProof"));
  // GD-034 combat plan ('+'-separated tokens, works with -S09Flow; ',' is a
  // UE command-line value separator and truncates FParse::Value):
  //   attack    approach + attack with the first legal pair
  //   defend    pick the first legal defense card when the window opens
  //   nodefense defender closes the window with no card
  //   resolve   press resolve in COMBAT_RESOLVE
  //   scheme    play one scheme card in the next own action phase
  //   ranged    (opt-in, ENV-MAPS P5a) with 'attack': zone-only ranged picks
  //             first and never deferred for a may-boost card; ranged
  //             sidekicks maneuver to a zone-only (shared zone, no link) spot
  //   ownresult (opt-in, ENV-MAPS P5a) the combat-result shot only for a combat
  //             this seat attacked
  //   abilityboost (opt-in, AU-S6) attackers whose hero ability boosts the attack
  //             (King Arthur) go first, never wait for a may-boost card, and add
  //             the first ability boost card - the live check of FX-ARTHUR-BOOST
  //   feint     (opt-in, AU-S6) the defense picks Feint when it is legal - it
  //             cancels the attack card with its boost (FX-ARTHUR-BOOST-FIZZLE)
  //   slowdefense (opt-in, AU-S6) the first defense waits until 3.5 s are left of
  //             the server window (UI-TIMER-WARN / UI-TIMER-TICK)
  //   storms    (opt-in, AU-S6) the scheme pick prefers Command the Storms (it
  //             moves the opposing fighters: BRD-PUSH)
  //   sidekickfirst (opt-in, VC Frames ВР-VC-28) the melee sidekicks approach
  //             first and attack first; the hero holds until the first sidekick
  //             attack (the live harpy attack of AN-24)
  //   refuse    (opt-in, VC Frames ВР-VC-27, -ArtPreview only) one refused space
  //             click per match in the own maneuver draft (the FX-10 frame)
  {
    FString Plan;
    FParse::Value(FCommandLine::Get(), TEXT("S09Combat="), Plan);
    if (!Plan.IsEmpty()) {
      Plan.ParseIntoArray(S09CombatPlan, TEXT("+"), true);
    }
  }
  // Backend-less packaged probe: fixture-driven HUD states + UI shots.
  FParse::Value(FCommandLine::Get(), TEXT("S09HudProbe="), S09ProbeDir);
  bS09Probe = !S09ProbeDir.IsEmpty();
  FParse::Value(FCommandLine::Get(), TEXT("S09ShotMode="), S09ShotMode);
  InitTourney();
#endif  // !UE_BUILD_SHIPPING

  // ENV-MAPS live tune: the journal keeps the boot lines for the shots' bench.trace.log (off without the flag)
  if (S08LiveTune::Enabled()) FS08Trace::SetJournal(true);
  FS08Trace::Open();
  for (const FString& Line : ArtHud.PendingTrace) FS08Trace::Write(Line);
  ArtHud.PendingTrace.Reset();
#if !UE_BUILD_SHIPPING
  InitWeatherSwitcher();
#endif
  // W4-A: -S08RenderPreset=High (bench + evidence scripts) puts every sg.*
  // group on the acceptance reference before the first measured frame.
  {
    const FString Preset = S08ApplyRenderPresetFromCommandLine();
    if (!Preset.IsEmpty()) {
      FS08Trace::Write(FString::Printf(TEXT("RENDER preset applied=%s flag=S08RenderPreset"), *Preset));
    }
  }
#if !UE_BUILD_SHIPPING
  // HUD icon motion v3: -S08IconGallery is backend-less too (no login, no room, no board HUD).
  if (IconGalleryBegin()) return;
  // W4-A -Bench: backend-less render bench (no login, no room, no HUD).
  // Art Tuner M1: -ArtView=<map> takes the same backend-less path (S08FlowGameModeArtView.cpp)
  if (S08ArtView::Enabled()) ArtViewBegin();
  bArtTunerFlag = S08ArtTunerSpec::Enabled();
  // AUD-P1-17 / AUD-P2-15: gate -Bench and all automated test drivers behind !UE_BUILD_SHIPPING.
  bBench = FParse::Param(FCommandLine::Get(), TEXT("Bench")) || ArtView.IsValid();
  if (bBench) {
    FS08Trace::Write(TEXT("BENCH start (W4-A backend-less render bench)"));
    RefreshUi();
    return;
  }
  if (bAutoS09 || bAutoS09Boost) {
    FS08Trace::Write(FString::Printf(TEXT("S09AUTO config flow=%d boost=%d shotDir=%s"),
                                     bAutoS09 ? 1 : 0, bAutoS09Boost ? 1 : 0, *S09ShotDir));
  }
  if (bS10AbortProof) {
    FS08Trace::Write(TEXT("S10ABORTPROOF armed (opt-in packaged ABORTED harness)"));
  }
  if (bS09Probe) {
    FS08Trace::Write(FString::Printf(TEXT("S09PROBE start dir=%s shotMode=%s"),
                                     *S09ProbeDir,
                                     S09ShotMode.IsEmpty() ? TEXT("request") : *S09ShotMode));
    RefreshUi();
    return; // no backend drive in probe mode
  }
#endif  // !UE_BUILD_SHIPPING
  UE_LOG(LogTemp, Display, TEXT("S08_FLOW_READY map=%s api=%s"), *GetWorld()->GetMapName(), *HttpUrl);
  TraceLines.Add(TEXT("BOOT"));
  BuildUmFlowScreens();  // VS-7 S1: the menu backdrop SC-02 and BOOT / LOGIN SC-03...SC-07 (S08FlowGameModeUmScreens.cpp)
#if !UE_BUILD_SHIPPING
  if (bAuto) RunAutoDrive();
#endif
  RefreshUi();
}

bool AS08FlowGameMode::HasModalInput() const {
  const bool bAborted = Flow.IsValid() && Flow->IsRoomAborted();
  return UmEndOwnsInput() || bAborted || IsResultScreenShown() ||
         UmPauseShown() || UmInspectShown() || UmFlowScreensCoverLegacy();
}

// ---- DE-025 settings without a restart --------------------------------------

void AS08FlowGameMode::RefreshMotionSettings() {
  const FS08MotionSettings Now = S08Motion::Current();
  const US08UserSettings* Settings = US08UserSettings::Get();
  FS08Trace::Write(FString::Printf(TEXT("SETTINGS changed %s motionChanged=%d"),
                                   Settings ? *Settings->Describe() : TEXT("missing"), Now == MoveMotion ? 0 : 1));
  ApplyAudioSettings(false);  // DE-032: the volumes apply at once (`CUE audio … applied=change`)
  const bool bNextLevelNow = S08HeroesV2::ModularEnabled();
  if (bNextLevelNow != bLastNextLevelModels) {
    bLastNextLevelModels = bNextLevelNow;
    FS08Trace::Write(FString::Printf(TEXT("SETTINGS nextLevelModels=%d source=runtime"), bNextLevelNow ? 1 : 0));
    if (BoardActor && MatchState.Fighters.Num() > 0) {
      SyncBoardFromApplied();
    }
  }
  const FString WeatherNow = US08UserSettings::WeatherModeNow();
  if (WeatherNow != LastWeatherModeSetting) {
    LastWeatherModeSetting = WeatherNow;
    FS08Trace::Write(FString::Printf(TEXT("SETTINGS weather=%s source=runtime"), *WeatherNow));
    if (BoardActor) {
      BoardActor->RefreshWeatherFromSettings();
      if (!bBench) TickBoardWeather(0.0f);
    }
  }
  if (Now == MoveMotion) return;
  MoveMotion = Now;
  if (Flow) Flow->SetMoveMotion(MoveMotion);
  // The same tokens as the boot line, so a reader of the trace sees which speed the next seq / combat uses.
  FS08Trace::Write(FString::Printf(TEXT("MS-ANIM settings changed reduced=%d speed=%s shake=%d combatSpeed=%.2f"),
                                   MoveMotion.bReducedMotion ? 1 : 0, S08Motion::SpeedName(MoveMotion.Speed),
                                   MoveMotion.bScreenShake ? 1 : 0, CombatSpeedMul()));
}

void AS08FlowGameMode::Tick(float DeltaSeconds) {
  Super::Tick(DeltaSeconds);
  Elapsed += DeltaSeconds;
  FlushCompletedScreenshotLines();
  if (ArtHud.CaptureHitchT0Ms >= 0) {  // VC C4 (ВР-VC-21): the frame after a capture - its stall, game clock
    FS08Trace::Write(FString::Printf(TEXT("SHOT hitch file=%s t0=%lld t1=%lld ms=%lld"), *ArtHud.CaptureHitchFile,
                                     static_cast<long long>(ArtHud.CaptureHitchT0Ms), static_cast<long long>(NowMs()),
                                     static_cast<long long>(NowMs() - ArtHud.CaptureHitchT0Ms)));
    ArtHud.CaptureHitchT0Ms = -1;
  }
  DrainEvidenceShotQueue(); // I-03: a queued evidence shot goes out before this frame asks for new ones
  if (bIconGallery) {
    IconGalleryTick(DeltaSeconds);
    return;
  }
  PollAccumulator += DeltaSeconds;
  // ART-004 T1.1 opt-in frame timing (-S08Perf). FApp::GetDeltaTime() is the
  // real frame interval (it includes the t.MaxFPS wait), so fps is the
  // effective rate; GPU/game/render thread times are the same engine globals
  // the CSV profiler records (GPUTime, GameThreadTime, RenderThreadTime).
  if (!S08GmInternal::ArtProbe().bPerfInit) {
    S08GmInternal::ArtProbe().bPerfInit = true;
    S08GmInternal::ArtProbe().bPerf = FParse::Param(FCommandLine::Get(), TEXT("S08Perf"));
    S08GmInternal::ArtProbe().WindowStart = Elapsed;
  }
  if (S08GmInternal::ArtProbe().bPerf) {
    const float FrameMs = static_cast<float>(FApp::GetDeltaTime() * 1000.0);
    const float GpuMs = static_cast<float>(FPlatformTime::ToMilliseconds(RHIGetGPUFrameCycles()));
    const float GameMs = static_cast<float>(FPlatformTime::ToMilliseconds(GGameThreadTime));
    const float RenderMs = static_cast<float>(FPlatformTime::ToMilliseconds(GRenderThreadTime));
    S08GmInternal::ArtProbe().WindowFrameMs.Add(FrameMs);
    S08GmInternal::ArtProbe().WindowGpuMs.Add(GpuMs);
    S08GmInternal::ArtProbe().WindowGameMs.Add(GameMs);
    S08GmInternal::ArtProbe().WindowRenderMs.Add(RenderMs);
    if (Elapsed >= S08GmInternal::PerfWarmupSeconds) {
      S08GmInternal::ArtProbe().RunFrameMs.Add(FrameMs);
      S08GmInternal::ArtProbe().RunGpuMs.Add(GpuMs);
      S08GmInternal::ArtProbe().RunGameMs.Add(GameMs);
      S08GmInternal::ArtProbe().RunRenderMs.Add(RenderMs);
    }
    if (Flow.IsValid() && Flow->GetStage() == ES08Stage::Started) {
      S08GmInternal::ArtProbe().StartedFrameMs.Add(FrameMs);
      S08GmInternal::ArtProbe().StartedGpuMs.Add(GpuMs);
      S08GmInternal::ArtProbe().StartedGameMs.Add(GameMs);
      S08GmInternal::ArtProbe().StartedRenderMs.Add(RenderMs);
    }
    if (ArtHud.bPlateVisible) {
      S08GmInternal::ArtProbe().ArtHudFrameMs.Add(FrameMs);
      S08GmInternal::ArtProbe().ArtHudGpuMs.Add(GpuMs);
      S08GmInternal::ArtProbe().ArtHudGameMs.Add(GameMs);
      S08GmInternal::ArtProbe().ArtHudRenderMs.Add(RenderMs);
      // Alternate: steady frames only (a swap re-lays out the shown pair).
      if (static_cast<ES08ArtHudImpl>(ArtHud.Impl) == ES08ArtHudImpl::Alternate && ArtHud.bAlternateStarted &&
          ArtHud.FramesSinceSwap > 5 && ArtHud.PlateViews.IsValidIndex(ArtHud.ActiveView)) {
        const int32 I = FCString::Strcmp(ArtHud.PlateViews[ArtHud.ActiveView]->ImplName(), TEXT("umg")) == 0 ? 0 : 1;
        S08GmInternal::ArtProbe().AltFrameMs[I].Add(FrameMs);
        S08GmInternal::ArtProbe().AltGpuMs[I].Add(GpuMs);
        S08GmInternal::ArtProbe().AltGameMs[I].Add(GameMs);
        S08GmInternal::ArtProbe().AltRenderMs[I].Add(RenderMs);
        S08GmInternal::ArtProbe().PeriodGameMs.Add(GameMs);
        S08GmInternal::ArtProbe().PeriodGpuMs.Add(GpuMs);
      }
    }
    if (Elapsed - S08GmInternal::ArtProbe().WindowStart >= S08GmInternal::PerfWindowSeconds) {
      if (!S08GmInternal::ArtProbe().bPerfConfigLogged) {
        S08GmInternal::ArtProbe().bPerfConfigLogged = true;
        S08GmInternal::WritePerfConfig();
        FS08Trace::Write(S08RenderFingerprint(
            GetWorld(), BoardActor ? BoardActor->GetAppliedRender() : FS08AppliedRender(), TEXT("PERF")));
      }
      FS08Trace::Write(FString::Printf(
          TEXT("PERF window t=%.1f-%.1f %s"), S08GmInternal::ArtProbe().WindowStart, Elapsed,
          *S08GmInternal::PerfStats(S08GmInternal::ArtProbe().WindowFrameMs, S08GmInternal::ArtProbe().WindowGpuMs,
                        S08GmInternal::ArtProbe().WindowGameMs, S08GmInternal::ArtProbe().WindowRenderMs)));
      S08GmInternal::ArtProbe().WindowStart = Elapsed;
      S08GmInternal::ArtProbe().WindowFrameMs.Reset();
      S08GmInternal::ArtProbe().WindowGpuMs.Reset();
      S08GmInternal::ArtProbe().WindowGameMs.Reset();
      S08GmInternal::ArtProbe().WindowRenderMs.Reset();
    }
  }
  if (Flow.IsValid()) {
    // GD-028 recovery: bounded-backoff WS reconnect (idle when attached).
    // MS-T-06: also the 3 s / 10 s clock of a maneuver command.
    Flow->TickConnectivity(DeltaSeconds);
    if (Flow->IsCommandSlow() && !bCommandSlowShown) {
      bCommandSlowShown = true; // MS-E-89: 3 s without an answer
      ShowReason(FS09Reason::Make(TEXT("why.syncing")), 7.0f);
    } else if (!Flow->IsCommandSlow() && bCommandSlowShown) {
      bCommandSlowShown = false;
      // The answer (or the deadline) came: the syncing banner goes with it.
      if (Toast == FS09Reason::Make(TEXT("why.syncing")).Text()) {
        Toast.Reset();
        ToastUntil = 0.0f;
        RefreshUi();
      }
    }
    // Test hook: abrupt transport loss after the stream is live.
    if (AutoDropWsAfter > 0.0f && !bWsDroppedForTest && Flow->IsStreamAttached() &&
        Elapsed >= AutoDropWsAfter) {
      bWsDroppedForTest = true;
      Flow->DropWsForTest();
    }
    // Lobby freshness without named-subscription barrier: re-query game(id).
    if (PollAccumulator >= 3.0f) {
      PollAccumulator = 0.0f;
      if (Flow->WantsPolling()) Flow->PollRoom();
      AutoAdvance();
    }
    // Second leg of the click/auto maneuver: beginManeuver drew a card and
    // opened pendingManeuver; complete it with the remembered destination.
    if (bAwaitManeuverFinish) {
      const FString PendingId = FS08Contracts::PendingManeuverId(Flow->GetAppliedSnapshot());
      if (!PendingId.IsEmpty()) {
        bAwaitManeuverFinish = false;
        FinishPendingManeuver(ManeuverTargetX, ManeuverTargetY);
      }
    }
    // MS-R-62: the -S08Maneuver driver confirms its draft (the pre-draft
    // target carried in with src=auto) once the snapshot opened it.
    bool bDraftHeld = false;
    if (bAutoManeuverAwaitDraft && AutoManeuverDraftHold > 0.0f && CommandUi.Mode == ES09CommandMode::ManeuverDraft &&
        !Flow->IsManeuverInFlight()) {
      // Run B G-LIVE: the opened draft stays as the snapshot opened it (rings, tiers) for the hold; the frame is taken
      // once the plates had time to show, never on top of another pending capture.
      if (AutoDraftOpenAt < 0.0f) {
        AutoDraftOpenAt = Elapsed;
        FS08Trace::Write(FString::Printf(TEXT("AUTO maneuver draft hold=%.1f selected=%s"), AutoManeuverDraftHold,
                                         CommandUi.SelectedFighterId.IsEmpty() ? TEXT("-")
                                                                               : *CommandUi.SelectedFighterId));
      }
      if (!bAutoDraftShotTaken && !AutoManeuverDraftShot.IsEmpty() && Elapsed >= AutoDraftOpenAt + 0.6f &&
          !FScreenshotRequest::IsScreenshotRequested() && ArtHud.PendingCapturePath.IsEmpty()) {
        bAutoDraftShotTaken = true;
        const bool bMainShotTaken = bShotTaken; // the draft frame never stands in for the run's evidence shot
        TakeEvidenceShot(AutoManeuverDraftShot);
        bShotTaken = bMainShotTaken;
      }
      bDraftHeld = Elapsed < AutoDraftOpenAt + AutoManeuverDraftHold ||
                   (!AutoManeuverDraftShot.IsEmpty() && !bAutoDraftShotTaken &&
                    Elapsed < AutoDraftOpenAt + AutoManeuverDraftHold + 3.0f);
    }
    if (bAutoManeuverAwaitDraft && !bDraftHeld && CommandUi.Mode == ES09CommandMode::ManeuverDraft &&
        !Flow->IsManeuverInFlight()) {
      bAutoManeuverAwaitDraft = false;
      // M1 (MS-AT-32): -S08ManeuverPlan fills the draft (boost card + moves,
      // src=auto) first; a refused plan keeps only Ok moves and still confirms
      // so the demo gate (seq + 2) closes - the summary line says ok=0.
      if (!AutoManeuverPlan.IsEmpty()) {
        FString Summary;
        FS09MoveInput::RunAutoManeuverPlan(AutoManeuverPlan, CommandUi, Flow->GetAppliedSnapshot(), MatchState.BoardModel,
                                           MatchState.Fighters, Summary);
        FS08Trace::Write(Summary);
        if (BoardActor) BoardActor->SetSelectedFighter(CommandUi.SelectedFighterId, CommandUi.ReachableCells);
      }
      FS08Trace::Write(FString::Printf(TEXT("AUTO maneuver draft open moves=%d - confirm"), CommandUi.Moves.Num()));
      ConfirmDraft();
    }
  }
  // DE-014: a HUD press whose pressed instance was rebuilt away and whose
  // release landed off every HUD element (Slate delivered it to the viewport)
  // still resolves - refused with a reason after a rebuild, else cancelled.
  if (HudPress->IsPressed() && FSlateApplication::IsInitialized() &&
      !FSlateApplication::Get().GetPressedMouseButtons().Contains(EKeys::LeftMouseButton)) {
    const FS09HudPressOutcome Stray = HudPress->Release(NAME_None, GFrameCounter);
    if (Stray.Result == ES09HudPressResult::Refused) HandleHudPressOutcome(Stray, nullptr, nullptr);
  }
  // MS-T-16: the moves advance on the game clock; a skip key lands them this frame, then the due cascade damage.
  // DE-021 -BenchMovePose: the bench hero's move is held at its review moment.
  if (BoardActor) BoardActor->TickFighterMoves(bBenchMovePose ? BenchMovePoseClockMs : NowMs());
  if (BoardActor) {
    TArray<FS08DioramaSfxEvent> DioramaSfx;
    BoardActor->TickDioramaHotspots(DeltaSeconds, static_cast<double>(Elapsed), S08IconMotion::IsReducedMotion(),
                                    DioramaSfx);
    const bool bAudioQaActive = LiveTune.IsValid() && LiveTune->State == FS08LiveTuneSession::EState::AudioQa;
    if (!bBench || bAudioQaActive) {
      for (const FS08DioramaSfxEvent& Sfx : DioramaSfx) {
        if (!Sfx.BankId.IsEmpty()) {
          PlayBankSfx(Sfx.BankId, TEXT("SFX"), TEXT("diorama"), Sfx.GainMul);
          if (bAudioQaActive) {
            ++LiveTune->AudioQaSfxPlayed;
            if (!AudioDirector || !AudioDirector->LoadAudio(AudioDirector->CueSound.PickVariant(Sfx.BankId))) {
              LiveTune->AudioQaMissingSfx.AddUnique(Sfx.BankId);
            }
          }
        }
      }
    }
  }
#if !UE_BUILD_SHIPPING
  TickWeatherSwitcher(DeltaSeconds);
#endif
  TickBoardWeather(DeltaSeconds);
  if (!bBenchMovePose) TickStepSounds();  // DE-032: the step sound in the frame its edge starts
  TickAudioRuntime();  // AU-S4: hits of the frame, delayed sounds, music gains, VO end, subtitles, ambience
  TryMoveSkip();
  TickDeferredDamage();
  TickOpponentView();  // MS-T-17: the last-move reveal after the move, its fade, the feed line, the edge arrow
  TickTurnHud();       // DE-023: portraits (names, HP, heart, tracker marks, opponent fade) and the turn banner
  TickCardSlot();      // DE-026: the source-card slot (the release of a held scheme effect) and the hand lowering
  // DE-018: the combat staging runs on the game clock; a click / Space / Enter during its holds is the skip and
  // is not handled a second time below (a HUD press keeps its own action).
  TickCombatStage();
  S08FxTick();       // VS-6 F1: CUE-007 feeds + dust at the landing, the chevrons at event + 150 ms
  TickDeathStage();  // DE-019: death lines and the result gate (after the staging released this frame's fall)
  TickResultScreen();  // DE-029: the modal opens with the gate; intro 500 ms, board crossfade 250 ms
  TickUmEndScreens();  // VS-7 S5: RECONNECT, GAMEOVER (the UMG face of the result modal), ABORTED
  TickDeckPanel();     // DE-030: the deck side panel - open 80 ms, close 150 ms
  TickUmHud();         // VS-2 HB-06: the H2 layout fixes of the Slate blocks (toast / subtitle stack)
  TickUmFlowScreens();  // VS-7 S1: the menu backdrop and the route screens BOOT / LOGIN
  // Contract 2.3 (AUD-P0-26): strict modal input priority: Reconnect > Pause > Inspect > RouteScreens > Gameplay.
  if (!UmEndOwnsInput() && !UmPauseOwnsInput() && !UmInspectOwnsInput() && !UmFlowScreensCoverLegacy() &&
      !TryCombatSkip() && !TryCardSlotSkip()) {
    HandleClick();
    HandleHudKeys();
  }
  // Sync the in-flight gate every tick, not only on applied snapshots: a
  // mutation-reply (e.g. a rejected endTurn) can clear Flow's flag AFTER the
  // last apply, and the stale CommandUi copy would block the next command
  // until an unrelated snapshot arrives (stuck auto-decline in the S09 demo).
  if (Flow.IsValid()) CommandUi.bCommandInFlight = Flow->IsManeuverInFlight();
#if !UE_BUILD_SHIPPING
  TakeS09Shots();
  RunS09Auto();
  TickTourney();
  RunS10AbortProof();
  if (bS09Probe) RunS09HudProbe();
  if (bBench) RunRenderBench();
#endif
  SyncMovePlates();
  // GD-034: the server deadline countdown must tick without a new snapshot.
  if (CommandUi.Mode == ES09CommandMode::CombatDefense ||
      CommandUi.Mode == ES09CommandMode::CombatResolve ||
      (CommandUi.Mode == ES09CommandMode::PendingChoice && CommandUi.Combat.bPresent)) {  // + the choice's countdown
    HudTickAccumulator += DeltaSeconds;
    if (HudTickAccumulator >= 0.25f) {
      HudTickAccumulator = 0.0f;
      RefreshHud();
      AudioTickDeadline();  // AU-S5: the defense deadline beeps
    }
  }
  if (ToastUntil > 0.0f && Elapsed > ToastUntil) {
    ToastUntil = 0.0f;
    Toast.Reset();
    RefreshUi();
  }
  // MS-AT-18: every toast lands in the trace once (ShowReason writes the
  // keyed form; the rest are written here) - the "no (x,y)" search sees all.
  if (!Toast.IsEmpty() && Toast != TracedToast) {
    TracedToast = Toast;
    FS08Trace::Write(FString::Printf(TEXT("TOAST text=\"%s\""), *Toast));
  }
  if (IllegalUntil > 0.0f && Elapsed > IllegalUntil) {
    IllegalUntil = 0.0f;
    if (BoardActor) BoardActor->HideIllegalCell();
  }
  // An opt-in visual probe uses the same local selection path as a click,
  // without sending a gameplay mutation. The packaged screenshot then shows
  // the authored selection-ring mesh against the live board and HUD.
  if (bArtPreviewSelectOwnHero && !bArtPreviewDidSelectOwnHero &&
      ArtPreviewShotAfter >= 2.0f && Elapsed >= ArtPreviewShotAfter - 2.0f &&
      BoardActor && BoardActor->IsArtActive() && Flow.IsValid() &&
      Flow->GetStage() == ES08Stage::Started) {
    for (const FS08BoardFighter& Entry : MatchState.Fighters) {
      if (Entry.OwnerId == Flow->GetUserId() && Entry.bIsHero && Entry.IsAlive()) {
        SelectFighter(Entry.Id);
        bArtPreviewDidSelectOwnHero = true;
        FS08Trace::Write(FString::Printf(
            TEXT("ARTPREVIEW selection ownHero=1 selected=%d fighter=%s reachable=%d fighterId=%s"),
            SelectedFighterId == Entry.Id ? 1 : 0, *Entry.Name,
            ReachableCells.Num(), *Entry.Id));
        // The flag selection is input emulation, not a user click (E4).
        FS08Trace::Write(FString::Printf(TEXT("INPUT select src=flag fighter=%s flag=ArtPreviewSelectOwnHero"),
                                         *Entry.Id));
        if (ArtPreviewFocusZoom > 0.0f && BoardInput->CameraZoom.IsReady()) {
          const FS08ZoomStep Step = BoardInput->CameraZoom.FocusZoom(ArtPreviewFocusZoom);
          FS08Trace::Write(FString::Printf(
              TEXT("ARTPREVIEW camera focus requested zoom=%.2f overview=%.0f target=%.0f"),
              ArtPreviewFocusZoom, BoardInput->CameraZoom.Overview, BoardInput->CameraZoom.Target));
          FS08Trace::Write(FString::Printf(TEXT("INPUT zoom src=flag zoom=%.2f flag=ArtPreviewFocusZoom"),
                                           ArtPreviewFocusZoom));
          FS08Trace::Write(FString::Printf(
              TEXT("CAMERA focus src=flag from=%.1f to=%.1f requested=%.1f zoom=%.2f clamp=%d limit=%s animMs=%.0f"),
              Step.From, Step.To, Step.Requested, BoardInput->CameraZoom.ZoomOf(Step.To), Step.bClamped ? 1 : 0,
              S08ZoomLimitName(Step.Limit), Step.Seconds * 1000.0f));
          if (Step.bClamped) {
            FS08Trace::Write(FString::Printf(
                TEXT("CAMERA clamp limit=%s src=flag dist=%.1f requested=%.1f zoom=%.2f"),
                S08ZoomLimitName(Step.Limit), Step.To, Step.Requested, BoardInput->CameraZoom.ZoomOf(Step.To)));
          }
        }
        break;
      }
    }
  }
#if !UE_BUILD_SHIPPING
  if (ArtView.IsValid()) ArtViewTick(DeltaSeconds);
  if (bArtTunerFlag) ArtTunerTick();
#endif
  UpdateBoardCamera(DeltaSeconds);
  UpdateArtHud(DeltaSeconds);
  // ART-004 T1.1 K2 gate: log once when the requested focus zoom has arrived
  // (|distance - target| < 1 % of the target and the focus point within 1 uu).
  if (bArtPreviewDidSelectOwnHero && ArtPreviewFocusZoom > 0.0f &&
      !S08GmInternal::ArtProbe().bCameraSettledLogged && BoardInput->CameraZoom.Target > 0.0f) {
    const float DistErrPct = 100.0f * FMath::Abs(BoardInput->CameraZoom.Current - BoardInput->CameraZoom.Target) /
                             BoardInput->CameraZoom.Target;
    const float FocusErr = FVector::Dist(BoardInput->CameraZoom.CurrentFocus, BoardInput->CameraZoom.TargetFocus);
    if (DistErrPct < 1.0f && FocusErr < 1.0f) {
      S08GmInternal::ArtProbe().bCameraSettledLogged = true;
      FS08Trace::Write(FString::Printf(
          TEXT("CAMERA settled elapsed=%.2f dist=%.1f target=%.1f errPct=%.3f focusErr=%.2f focus=(%.0f,%.0f,%.0f)"),
          Elapsed, BoardInput->CameraZoom.Current, BoardInput->CameraZoom.Target, DistErrPct, FocusErr,
          BoardInput->CameraZoom.CurrentFocus.X, BoardInput->CameraZoom.CurrentFocus.Y, BoardInput->CameraZoom.CurrentFocus.Z));
    }
  }
  // Cobble's opening six figures can occupy every orthogonal square around
  // Medusa. Capture the authoritative, HUD-inclusive settled board even when
  // the historical one-step S08 demo has no legal move on this map.
  if (!bShotTaken && ArtPreviewShotAfter >= 0.0f && Elapsed >= ArtPreviewShotAfter &&
      !AutoShotPath.IsEmpty() && BoardActor && BoardActor->IsArtActive() &&
      Flow.IsValid() && Flow->GetStage() == ES08Stage::Started &&
      Flow->GetAppliedSnapshot().SequenceNumber > 0) {
    TakeEvidenceShot(FString());
  }
  if (!bShotTaken && Flow.IsValid() && !Flow->IsManeuverInFlight()) {
    // Host path: maneuver complete = begin (seq+1) and submit (seq+2) both
    // applied, pending cleared. Joiner path: an authoritative cue arrived
    // (it saw the same event over the stream). Give the renderer a beat
    // before the evidence shot.
    const FS08Snapshot& Snap = Flow->GetAppliedSnapshot();
    const bool ManeuverSettled =
        bAutoManeuver && bAutoManeuverDone && FS09MoveInput::AutoManeuverSettled(ManeuverStartSeq, Snap);
    const bool CueSeen = !bAutoManeuver && bSawCue;
    if (ShotAtElapsed < 0.0f && (ManeuverSettled || CueSeen)) {
      ShotAtElapsed = Elapsed + 1.5f;
    }
    if (ShotAtElapsed >= 0.0f && Elapsed >= ShotAtElapsed) {
      TakeEvidenceShot(FString());
    }
  }
  if (AutoExitAfter > 0.0f && Elapsed > AutoExitAfter) {
    UE_LOG(LogTemp, Display, TEXT("S08_FLOW_COMPLETE elapsed=%f"), Elapsed);
    if (S08GmInternal::ArtProbe().bPerf && !S08GmInternal::ArtProbe().bPerfSummaryLogged) {
      S08GmInternal::ArtProbe().bPerfSummaryLogged = true;
      if (!S08GmInternal::ArtProbe().bPerfConfigLogged) {
        S08GmInternal::WritePerfConfig();
        FS08Trace::Write(S08RenderFingerprint(
            GetWorld(), BoardActor ? BoardActor->GetAppliedRender() : FS08AppliedRender(), TEXT("PERF")));
      }
      FS08Trace::Write(FString::Printf(
          TEXT("PERF summary scope=afterWarmup warmup=%.0f elapsed=%.1f %s"),
          S08GmInternal::PerfWarmupSeconds, Elapsed,
          *S08GmInternal::PerfStats(S08GmInternal::ArtProbe().RunFrameMs, S08GmInternal::ArtProbe().RunGpuMs,
                        S08GmInternal::ArtProbe().RunGameMs, S08GmInternal::ArtProbe().RunRenderMs)));
      FS08Trace::Write(FString::Printf(
          TEXT("PERF summary scope=started elapsed=%.1f %s"), Elapsed,
          *S08GmInternal::PerfStats(S08GmInternal::ArtProbe().StartedFrameMs, S08GmInternal::ArtProbe().StartedGpuMs,
                        S08GmInternal::ArtProbe().StartedGameMs, S08GmInternal::ArtProbe().StartedRenderMs)));
      // W4-C: frames with the art HUD plate on screen, per implementation.
      FS08Trace::Write(FString::Printf(
          TEXT("PERF summary scope=artHud impl=%s elapsed=%.1f %s"),
          S08ArtHudImplName(static_cast<ES08ArtHudImpl>(ArtHud.Impl)), Elapsed,
          *S08GmInternal::PerfStats(S08GmInternal::ArtProbe().ArtHudFrameMs, S08GmInternal::ArtProbe().ArtHudGpuMs,
                        S08GmInternal::ArtProbe().ArtHudGameMs, S08GmInternal::ArtProbe().ArtHudRenderMs)));
      if (static_cast<ES08ArtHudImpl>(ArtHud.Impl) == ES08ArtHudImpl::Alternate) {
        for (int32 I = 0; I < 2; ++I) {
          FS08Trace::Write(FString::Printf(
              TEXT("PERF summary scope=%s impl=%s swaps=%d periodS=%.1f elapsed=%.1f %s gameP50=%.3f gameP99=%.3f"),
              I == 0 ? TEXT("artHudUmg") : TEXT("artHudSlate"), I == 0 ? TEXT("umg") : TEXT("slate"), ArtHud.Swaps,
              ArtHud.AlternateSeconds, Elapsed,
              *S08GmInternal::PerfStats(S08GmInternal::ArtProbe().AltFrameMs[I], S08GmInternal::ArtProbe().AltGpuMs[I], S08GmInternal::ArtProbe().AltGameMs[I],
                            S08GmInternal::ArtProbe().AltRenderMs[I]),
              S08GmInternal::PerfPercentile(S08GmInternal::ArtProbe().AltGameMs[I], 0.50f), S08GmInternal::PerfPercentile(S08GmInternal::ArtProbe().AltGameMs[I], 0.99f)));
        }
      }
    }
    DrainPendingScreenshotWrites();
    if (AudioDirector) {
      AudioDirector->StopAudioRecording(TEXT("auto-exit"), NowMs());
    }
    FS08Trace::Close();
    FGenericPlatformMisc::RequestExit(false);
  }
}

void AS08FlowGameMode::EndPlay(const EEndPlayReason::Type Reason) {
  // AUD-P0-18: remove viewport Slate widgets and clear BoardActor / tuner / global state before teardown.
  DrainPendingScreenshotWrites();
#if !UE_BUILD_SHIPPING
  ShutdownWeatherSwitcher();
#endif
  ArtTunerEnd();
  if (BoardActor) {
    BoardActor->SetMoveDraftViewProvider(nullptr);
    BoardActor->SetGameClock(nullptr);
  }
  if (GEngine && GEngine->GameViewport) {
    if (HudCanvas.IsValid()) GEngine->GameViewport->RemoveViewportWidgetContent(HudCanvas.ToSharedRef());
    if (LegacyRoot.IsValid()) GEngine->GameViewport->RemoveViewportWidgetContent(LegacyRoot.ToSharedRef());
  }
  HudCanvas.Reset();
  LegacyRoot.Reset();
  HudPressStylesByPx.Reset();
  if (UmHud.IsValid()) HandleUmHudEndPlay();  // VS-2 HB-06: the scale listener of the HUD root
  ShutdownAudioRuntime();
  FCoreDelegates::OnEndFrame.Remove(EndFrameHandle);
  US08UserSettings::OnChanged.Remove(SettingsChangedHandle);
  UGameViewportClient::OnScreenshotCaptured().Remove(ScreenshotCapturedHandle);
  // AUD-P2-14: reset process-global probe/bench singletons for clean multi-PIE isolation.
  S08GmInternal::ArtProbe() = S08GmInternal::FS08ArtProbeState();
  S08FxResetBenches();
  S08CombatFxResetBench();
  FS08Trace::Close();
  if (Flow.IsValid()) {
    Flow->OnStage.Remove(FlowOnStageHandle);
    Flow->OnRoom.Remove(FlowOnRoomHandle);
    Flow->OnFlowError.Remove(FlowOnErrorHandle);
    Flow->OnLeaveFailed.Remove(FlowOnLeaveFailedHandle);
    Flow->OnCommandRejected.Remove(FlowOnCommandRejectedHandle);
    Flow->OnRejection.Remove(FlowOnRejectionHandle);
    Flow->OnTrace.Remove(FlowOnTraceHandle);
    Flow->OnApplied.Remove(FlowOnAppliedHandle);
    Flow->OnCues.Remove(FlowOnCuesHandle);
    Flow.Reset();
  }
  if (MatchSession.IsValid()) {
    MatchSession->ResetSession();
    MatchSession.Reset();
  }
  Super::EndPlay(Reason);
}

void AS08FlowGameMode::OnStageChanged(ES08Stage OldStage, ES08Stage NewStage) {
  AudioOnStage(OldStage, NewStage);  // AU-S5: the menu theme, the login sounds, the end of a mix recording
  // Entering Started: a fresh match must not inherit the previous duel's
  // result-drive state (the RESULT trace dedupe would swallow the new game's
  // first matching seq, and a spent leave/shot flags pair would skip the
  // result tail entirely).
  if (NewStage == ES08Stage::Started) {
    ResultPanelBuiltAtElapsed = -1.0f;
    S09ResultTraceSeq = -1;
    bS09LobbyReturnSent = false;
    bS09AutoLeaveRetryBlocked = false;
    bS09ShotResultScreen = false;
    S09ShotResultScreenPath.Reset();
    ShotResultScreenAtElapsed = -1.0f;
    bS09ShotLobby = false;
    S09ShotLobbyPath.Reset();
    ShotLobbyAtElapsed = -1.0f;
    LobbyShotNotBeforeElapsed = -1.0f;
    bS09DuelComplete = false;
    return;
  }
  // Leaving Started: tear the runtime board down. The 11:47 lobby shots
  // showed the stale 5x6 board + fighter labels behind the lobby form - a
  // finished duel must not leak in-game artifacts into the Lobby.
  if (BoardActor) {
    BoardActor->SetMoveDraftViewProvider(nullptr);
    BoardActor->SetGameClock(nullptr);
    BoardActor->Destroy();
    BoardActor = nullptr;
  }
  // BoardCamera stays: the view target keeps pointing at it (destroying a
  // live view target would blank the frame); the empty arena behind the
  // lobby panel is the intended neutral backdrop.
  MatchState.Fighters.Reset();
  MatchState.BoardModel = FS08BoardModel();
  SelectedFighterId.Reset();
  ReachableCells.Reset();
  // The gameplay HUD must go with it - on EVERY exit path (manual leaveGame
  // reply AND the S09AUTO tail), not only the auto-driven result flow: the
  // model still holds the terminal snapshot (bGameOver) and would keep the
  // result panel rendering OVER the lobby screen.
  if (OldStage == ES08Stage::Started) {
    ClearGameplayHud();
  }
}

void AS08FlowGameMode::BindManeuverDraftCache() {
  // The draft outlives this command UI in the controller: a re-entry into the
  // same match restores it for the same pendingManeuver.id (MS-R-55).
  CommandUi.StoreDraftHook = [this](const FS08ManeuverDraftCache& Draft) {
    if (Flow.IsValid()) Flow->StoreManeuverDraft(Draft);
  };
  CommandUi.RecallDraftHook = [this](const FString& ManeuverId, FS08ManeuverDraftCache& OutDraft) {
    return Flow.IsValid() && Flow->RecallManeuverDraft(ManeuverId, OutDraft);
  };
}

void AS08FlowGameMode::ResetMatchPresentation() {
  // AUD-P0-19 / AUD-P1-21 / AUD-ARC-04 / ROAD-01: atomic reset delegated to US08MatchPresentationComponent.
  if (MatchPresentation) MatchPresentation->ResetMatchPresentation();
  MatchState.ResetProjections();
  if (AudioDirector) {
    TArray<FString> DropLines;
    AudioDirector->DropStepSounds(NowMs(), TEXT("leave"), DropLines);
  }
}
