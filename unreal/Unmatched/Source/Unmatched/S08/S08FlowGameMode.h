// GD-029/030/031: BOOT -> LOGIN -> LOBBY -> ROOM -> BOARD grey flow.
// Phase 2 renders the authoritative board + fighters from the applied
// snapshot (GD-030) and drives gameplay commands through the single state
// store with an in-flight gate (GD-031). Packaged demo drive:
//   -S08Auto -S08Create (host) or -S08Code=XXXXXX (joiner),
//   -S08HeroId=<prisma id>, -S08Maneuver (auto maneuver when the board is
//   live and it is this client's turn; -S08ManeuverPlan=boost3 fills the
//   opened draft with a boost card and three moves before the confirm - M1,
//   MS-AT-32), -S08Shot=<abs path> (1920x1080
//   HighResShot after the maneuver), -S08DropWsAfter=<seconds> (test hook:
//   abrupt WS loss mid-run to prove reconnect convergence),
//   -S08ExitAfter=<seconds>.
// Demo credentials NEVER travel on the process command line (visible to any
// local process listing): the driver injects them as the per-process
// environment variables S08_EMAIL / S08_PASSWORD.
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"
#include "S08FlowController.h"
#include "S08MatchSessionSubsystem.h"
#include "S08AudioDirectorComponent.h"
#include "S08MatchPresentationComponent.h"
#include "S08BoardInputComponent.h"
#include "S08BoardModel.h"
#include "S08ArtHud.h"
#include "../S09/S09MatchState.h"
#include "../S09/S09HudModel.h"
#include "../S09/S09ManeuverUi.h"
#include "../S09/S09MoveInput.h"
#include "../S09/S09HudPress.h"
#include "../S09/S09CombatStage.h"
#include "../S09/S09PresentationCatchup.h"
#include "../S09/S09DeathStage.h"
#include "../S09/S09ResultScreen.h"
#include "../S09/S09DeckPanel.h"
#include "../S09/S09PendingPresent.h"
#include "../S09/S09OpponentView.h"
#include "../S09/S09TurnStatus.h"
#include "../S09/S09TurnHud.h"
#include "../S09/S09HandLimit.h"
#include "../S09/S09CardSlot.h"
#include "S08CueDispatcher.h"
#include "S08CueSound.h"
#include "S08MusicDirector.h"
#include "S08VoDirector.h"
#include "S08Ambience.h"
#include "S08AudioCues.h"
#include "S08MoveAnim.h"
#include "S08ShotQueue.h"
#include "S08TurnPortraitWidget.h"
#include "Fx/S08FieldFx.h"
#include "Fx/S08LastPathFade.h"
#include "Fx/S08CombatFx.h"
#include "Fx/S08AbilityFx.h"
#include "Fx/S08CuePostProcess.h"
#include "../S09/S09AbilityStage.h"
#include "S08FlowGameMode.generated.h"

struct FS08MoveDraftView;
namespace S08HeroesV2 {
struct FBenchClipPoseSpec;
}

class SEditableTextBox;
class SConstraintCanvas;
class STextBlock;
class SVerticalBox;
class SHorizontalBox;
class AS08BoardActor;
class ACameraActor;
class UUserWidget;

/** Bounded auto-send accounting for one command head (S10 review P1(1)):
 *  attempts are counted ONLY when the command actually left the client - a
 *  gate-blocked tick (stream reconnecting, recovery lock held) consumes no
 *  budget, so a temporarily disconnected head is not silently exhausted and
 *  permanently held. An Observe() with a changed key starts a fresh window
 *  (per pending head / per turn). Pure state machine - unit-testable
 *  without a world. */
struct FS09AutoSendBudget {
  explicit FS09AutoSendBudget(int32 InMax) : Max(InMax) {}
  /** Fresh window when the head key changed (new head / new turn). */
  void Observe(const FString& Key) {
    if (Key != CurrentKey) {
      CurrentKey = Key;
      Sends = 0;
    }
  }
  bool Exhausted() const { return Sends >= Max; }
  /** Count one ACTUAL dispatch - callers invoke this only on a confirmed
   *  send (or a definitive server rejection of one), never on a gate block. */
  void CountSend() { ++Sends; }
  /** Refund one send when an answered rate-limit (429) rejects a pending choice (TBUG-009). */
  void RefundSend() { if (Sends > 0) --Sends; }
  int32 Sends = 0;
  const int32 Max;
private:
  FString CurrentKey;
};

/** Sol6 review P2(5): the EXACT draft transitions the S09AUTO driver
 *  performs, extracted as pure functions so the production paths (RunS09Auto
 *  / the OnCommandRejected handler) and their tests cannot diverge. No
 *  world, no UI - state in, state out. */
struct FS09AutoDraftTransitions {
  /** RunS09Auto pending auto-answer: the bounded budget counts ONLY an
   *  actual dispatch. A gate-blocked tick (recovery lock held / stream
   *  reconnecting) consumes nothing and the draft stays intact for a later
   *  tick - a temporarily blocked head is never silently exhausted.
   *  Pass-through of bDispatched (the caller traces "picked" on true). */
  static bool PendingAutoAnswer(bool bDispatched, FS09AutoSendBudget& Budget) {
    if (bDispatched) Budget.CountSend();
    return bDispatched;
  }
  /** Definitive server rejection of a DISPATCHED attack (OnCommandRejected -
   *  the server answered, so the command is provably NOT applied; unknown
   *  outcomes never route here, they arm the controller's recovery lock
   *  instead): close the draft, count one bounded retry, hold the next
   *  attempt for a second. Returns the new NextCommandAt. */
  static float AttackDraftRejected(ES09CommandMode& Mode, FString& AttackerId,
                                   FString& TargetId, FString& CardId,
                                   FS09AutoSendBudget& Budget, float Elapsed) {
    Mode = ES09CommandMode::None;
    AttackerId.Reset();
    TargetId.Reset();
    CardId.Reset();
    Budget.CountSend();
    return Elapsed + 1.0f;
  }
  // TBUG-009: bounded auto-resolve cadence, rate-limit/conflict backoff, and REVEALED_CARD_CHOICE pick reset.
  static constexpr float ResolveRetryIntervalSec = 1.5f;
  static constexpr float RateLimitBackoffSec = 3.0f;
  static constexpr float JoinerResolveStaggerSec = 0.5f;
  // BUG-LIVE-02: VS_AI host yields primary resolveCombat to in-process server AiTurnService (watchdog only).
  static constexpr float VsAiHostResolveStaggerSec = 0.75f;

  static bool TryAutoResolveCombat(const FString& CombatBudgetKey, float Elapsed, bool bIsJoiner,
                                   FS09AutoSendBudget& ResolveBudget, FString& StaggerKey,
                                   float& StaggerUntilSec, float& BackoffUntilSec,
                                   bool bVsAiRoom = false, bool bHasPendingChoice = false) {
    // BUG-LIVE-03: never fire resolveCombat while a pending choice is open.
    if (bHasPendingChoice) return false;
    ResolveBudget.Observe(CombatBudgetKey);
    if (ResolveBudget.Exhausted()) return false;
    const float StaggerSec = bVsAiRoom ? VsAiHostResolveStaggerSec
                                       : (bIsJoiner ? JoinerResolveStaggerSec : 0.0f);
    if (StaggerSec > 0.0f && StaggerKey != CombatBudgetKey) {
      StaggerKey = CombatBudgetKey;
      StaggerUntilSec = Elapsed + StaggerSec;
      return false;
    }
    if (Elapsed < StaggerUntilSec) return false;
    if (Elapsed < BackoffUntilSec) return false;
    return true;
  }

  /** BUG-LIVE-02 / BUG-LIVE-03: benign VS_AI race where server AI already resolved combat or paused on a pending choice. */
  static bool IsBenignVsAiResolveRace(bool bVsAiRoom, const FString& RuleCode) {
    return RuleCode == TEXT("COMBAT_ALREADY_RESOLVED") ||
           (bVsAiRoom && RuleCode == TEXT("PENDING_CHOICE_OPEN"));
  }

  static void NoteAutoResolveDispatched(float Elapsed, FS09AutoSendBudget& ResolveBudget,
                                        float& BackoffUntilSec) {
    ResolveBudget.CountSend();
    BackoffUntilSec = FMath::Max(BackoffUntilSec, Elapsed + ResolveRetryIntervalSec);
  }

  static bool ApplyAutoRejectBackoff(const FString& Tag, bool bRateLimited, bool bConflict, float Elapsed,
                                     FS09AutoSendBudget& PendingBudget, float& BackoffUntilSec) {
    if (!bRateLimited && !bConflict) return false;
    BackoffUntilSec = FMath::Max(BackoffUntilSec, Elapsed + RateLimitBackoffSec);
    if (bRateLimited && Tag == TEXT("PEND resolve")) {
      PendingBudget.RefundSend();
    }
    return true;
  }

  static void ResetStalePendingCardPicks(TArray<FString>& PendingCardIds) {
    PendingCardIds.Reset();
  }
};


/** S10/GD-040: the EXACT step order the opt-in packaged ABORTED-proof drive
 *  (-S10AbortProof) performs, extracted as a pure function so the drive and
 *  its test cannot diverge. Without the flag NOTHING ever leaves Idle (no
 *  auto path touches the normal UI). The single leaveGame fires only AFTER
 *  the interrupted-screen evidence settled, the lobby shot only once the
 *  post-leave Lobby stage arrived, and completion only after that shot
 *  settled. No world, no UI, no screenshots - step state in, step out. */
struct FS10AbortProofTransitions {
  enum class EStep { Idle, ScreenShotWait, LeaveOnce, LobbyShotWait, Complete };
  /** @param bAbortProofEnabled the -S10AbortProof CLI opt-in.
   *  @param bAbortedLive authoritative ABORTED room row on the live match
   *  (Stage Started) - the only thing that can wake the drive.
   *  @param bInLobby post-leave Lobby stage (this drive's own leave).
   *  @param bEvidenceSettled the current shot's file exists (or its bounded
   *  wait expired - "proceeding without the shot" is a settled state too). */
  static EStep Advance(EStep Step, bool bAbortProofEnabled, bool bAbortedLive,
                       bool bInLobby, bool bEvidenceSettled) {
    if (!bAbortProofEnabled) return EStep::Idle;
    switch (Step) {
      case EStep::Idle:
        return bAbortedLive ? EStep::ScreenShotWait : EStep::Idle;
      case EStep::ScreenShotWait:
        return bAbortedLive && bEvidenceSettled ? EStep::LeaveOnce : EStep::ScreenShotWait;
      case EStep::LeaveOnce:
        return bInLobby && !bAbortedLive ? EStep::LobbyShotWait : EStep::LeaveOnce;
      case EStep::LobbyShotWait:
        return bEvidenceSettled ? EStep::Complete : EStep::LobbyShotWait;
      case EStep::Complete:
        return EStep::Complete;
    }
    return EStep::Idle;
  }
};


namespace S08GmAutoDrive {
/** BUG-LIVE-01: one-cell maneuver step respecting directed MovementNeighbours with 0-boost pre-check / rollback. */
UNMATCHED_API bool StepOneCell(FS09CommandUi& Ui, const FS08Snapshot& Snap, const FS08BoardModel& Board,
                               const TArray<FS08BoardFighter>& Fighters, const FString& FighterId);
}  // namespace S08GmAutoDrive

UCLASS()
class AS08FlowGameMode : public AGameModeBase {
  GENERATED_BODY()
public:
  AS08FlowGameMode();
  ~AS08FlowGameMode() override;
  virtual void BeginPlay() override;
  virtual void Tick(float DeltaSeconds) override;
  virtual void EndPlay(const EEndPlayReason::Type Reason) override;

  /** Inspector lines from one card view: identity/type/values/full printed
   *  text for a public face, a single faceless line for a placeholder. Pure
   *  (no UI state) so the privacy of the hidden branch is unit-testable. */
  static void BuildInspectorLines(const FS09CardView& Card, TArray<FString>& OutLines);
  /** S10/GD-040: a terminal screen owns the keyboard - the GAME_OVER result
   *  panel or the live-room ABORTED interruption panel (both promise "L or
   *  Enter returns you to the lobby"). Every gameplay binding is dead there,
   *  and L/Enter must map to the lobby return instead of sinking into the
   *  gameplay key handler. Pure, unit-testable without a world. */
  static bool TerminalScreenOwnsKeys(ES08Stage Stage, bool bGameOver, bool bRoomAborted);

  // ---- AU-S6 (docs/game-design/audio/08-screen-audio-hooks.md): the sound API of the screens and modals
  /** A sound of a screen or modal by its bank id (UI bus; STG-* on the music bus). Unknown id: a trace line, silence. */
  UFUNCTION(BlueprintCallable, Category = "Unmatched|Audio")
  void PlayScreenSound(FName BankId);
  /** The pause screen is open: the music ducks -10 dB while it stays open. */
  UFUNCTION(BlueprintCallable, Category = "Unmatched|Audio")
  void SetAudioPaused(bool bPaused);
  /** The hero confirmed in the room: its select sting (STG-SELECT-<HERO>) when the bank has one. */
  UFUNCTION(BlueprintCallable, Category = "Unmatched|Audio")
  void PlayHeroSelectSting(const FString& HeroName);
  /** Contract 2.3 (AUD-P0-26 / AUD-P1-28 / AUD-ARC-04): unified modal/overlay input gate. */
  bool HasModalInput() const;
#if !UE_BUILD_SHIPPING
  /** Live Weather Switcher console/UI dispatcher (`s08.Weather ...`, implemented in S08WeatherSwitcher.cpp). */
  void ExecuteWeatherConsoleCommand(const TArray<FString>& Args, FString& OutReply);
  // Real-UI 36x36 tournament & 453-card coverage harness (S08FlowGameModeTourney.cpp, -S09Tourney=<dir>).
  void InitTourney();
  void TickTourney();
  void NoteTourneyRejection(const FString& Tag, const FString& Reason);
  void NoteTourneyApplied(const FS08Snapshot& Snapshot);
  TSharedPtr<struct FS09TourneyRuntime> Tourney;
#endif

private:
#if WITH_AUTOMATION_TESTS && !UE_BUILD_SHIPPING
  friend class FS08LittleRedMixTest;
  friend class FS08BruceLeeMixerTest;
  friend class FS08LittleRedVoiceTest;
#endif
  void BuildUi();
  void RefreshUi();
  void RunAutoDrive();
  void AutoAdvance();
  // ---- GD-030 board ----
  void HandleApplied(const FS08Snapshot& Snapshot, ES08SeqDecision Decision);
  void HandleCues(const TArray<FS08Cue>& Cues);
  void SyncBoardFromApplied();
  void SyncCombatFocus();
  void SetupCameraForBoard();
  void UpdateBoardCamera(float DeltaSeconds);
  // ---- TASK-022 input ----
  void HandleClick();
  bool TryHandleDioramaHotspotClick(class APlayerController* PC);
  void SelectFighter(const FString& FighterId);
  void TryManeuverTo(int32 CellX, int32 CellY);
  void FinishPendingManeuver(int32 CellX, int32 CellY);
  // ---- GD-032/033 HUD + command UI ----
  void RefreshHud();
  void RefreshHudCommandPanel();
  void BuildHudWidgets();
  void HandleHudKeys();
  void HandleHandCardClick(int32 HandIndex, ES09InputSource Source = ES09InputSource::Click);
  void InspectCard(const FS09CardView& Card);
  // ---- GD-032 public discard browser ----
  /** Selects a card of one PUBLIC pile (0 = own, 1 = opponent) into the
   *  inspector. Read-only browsing: never mutates a draft, a hand pick or a
   *  server command; hidden entries still inspect as faceless placeholders. */
  void HandleDiscardCardClick(int32 PileIndex, int32 CardIndex);
  /** Arrow navigation while the browser is open: bSwitchPile toggles own
   *  <-> opponent, Direction -1/+1 steps the selection (wraps), 0 keeps it. */
  void StepDiscardBrowserSelection(bool bSwitchPile, int32 Direction);
  void BeginManeuverCommand();
  void ConfirmDraft();
  void CancelDraft();
  void EndTurnCommand();
  // ---- MS-T-06: reasons by key (move-selection 02 §1.1, 03 §8.2) ----
  /** Toast of a why.* / ms.* reason by key (FS09Reason::Text: EN table,
   *  CellLabel, no grid coordinates) for Seconds; trace "TOAST why=<key>". */
  void ShowReason(const FS09Reason& Reason, float Seconds = 4.0f);
  /** A classified server rejection (FS08FlowController::OnRejection): banner
   *  4 s, the named space marked (CUE-004 ring); the draft reaction itself is
   *  the refetched snapshot (class И keeps, С rebuilds or closes). */
  void HandleRejection(const FS08Rejection& Rejection);
  // ---- MS-T-07: move-selection input (03 §3, 04 §6.2) ----
  /** The space under the cursor - a ray to the board plane (decor and figures
   *  never pick it) - and the fighter actor hit; false off the board. */
  bool PickBoardUnderCursor(class APlayerController* PC, FIntPoint& OutCell, FString& OutFighterId) const;
  /** Applies an FS09MoveInput result: sends, toasts, D/I closing, the board
   *  highlight. */
  void ApplyMoveInput(const FS09InputResult& Result);
  // ---- DE-014 (W-21, UI-INP-011): HUD presses never lost, never silent ----
  /** One pressable HUD element (S09HudPress.h) with the SButton look of
   *  Padding / Tint / Label (hit-test invisible); on the click Blocked() is
   *  asked AT THAT MOMENT - a reason shows CUE-004 (toast by key), none runs
   *  Action. The look is dimmed when Blocked() already holds at build time. */
  TSharedRef<SWidget> MakeHudPress(FName Id, TFunction<FS09Reason()> Blocked, TFunction<void()> Action,
                                   const FMargin& Padding, const FLinearColor& Tint,
                                   const TSharedRef<SWidget>& Label);
  /** The arbiter resolved a release: trace HUD-PRESS, then the action or CUE-004. */
  void HandleHudPressOutcome(const FS09HudPressOutcome& Outcome, const TFunction<FS09Reason()>& Blocked,
                             const TFunction<void()>& Action);
  /** The press reason of a command blocked by the in-flight gate. */
  FS09Reason HudBusyReason() const;
  /** DE-015: the first answered board release of the own turn closes the
   *  TURN-INPUT watch (src=board; refused = a CUE-004 key). */
  void NoteTurnBoardInput(const FIntPoint& Cell, const FString& FighterId, const FS09InputResult& Result);
  /** The one send path of a confirmed maneuver (Enter in FS09MoveInput, the
   *  older ConfirmDraft, the -S08Maneuver driver). */
  void SubmitConfirmedManeuver(const FS09ManeuverCommand& Command);
  FS09InputView MoveInputView() const;
  /** The game viewport has the OS focus (MS-E-104). */
  bool ViewportHasFocus() const;
  // ---- GD-034 combat UI ----
  void BeginAttackDraft();        // A: open the local attack draft
  void NoDefenseCommand();        // N: defender closes the window (no card)
  void ResolveCombatCommand();    // R: resolve (COMBAT_RESOLVE / no-defense)
  void DeclinePendingChoiceCommand(); // X: decline an optional boost choice
  void StayPendingInPlaceCommand();   // MS-T-12: "Stay in place" of a pending MOVE (zero-step resolve)
  // ---- UIBUG-010: Alice start-of-game stance choice & Heorot portable doors ----
  struct FHeorotDoorOption {
    FString DoorwayId;
    FString Label;
    bool bClosed = false;
    int32 ActorX = -1;
    int32 ActorY = -1;
    FString RelocateFromId;
  };
  bool CanChooseAliceStartStance() const;
  bool ConfirmAliceStartStance();
  TArray<FHeorotDoorOption> AvailableHeorotDoorActions() const;
  bool ToggleHeorotDoorCommand(const FHeorotDoorOption& Option);
  // ---- DE-020 (W-11; SD-10, SD-19, SD-28, SD-56) ----
  /** After a player's attack pick (click / key): a complete draft goes at once (no confirm), or opens the hero
   *  ability prompt (King Arthur) - the deferred choice without a timer. */
  void AfterAttackPick(ES09InputSource Source);
  /** The ability prompt's "Attack without BOOST" (N / button). */
  void AttackWithoutAbilityBoostCommand();
  /** C / the plate / the toast's details: collapse or expand the own pending choice. */
  void TogglePendingCollapseCommand();
  /** Skipped-effect notes (toast + CUE-004) and the presentation of the own head, per applied snapshot. */
  void FeedPendingPresentation(const FS08Snapshot& Snapshot);
  void PlaySchemeCommand();       // G: open/close the EXACT-instance scheme picker
  /** Enter inside the scheme picker: sends the selected EXACT instance or
   *  rejects a stale/dead selection (never substitutes another card). */
  void ConfirmSchemeCommand();
  /** Enter dispatch by the open combat mode (attack/defense/boost confirm). */
  /** @return true when the command was actually dispatched (S09AUTO uses the
   * false case to back out of the draft instead of parking in it - the P1
   * regression where "ATTACK sent" was logged while the controller had
   * dropped the command). */
  bool ConfirmCombat();
  /** Detects the combat-closed transition and freezes LastCombatResult. */
  void TrackCombatResult(const FS08Snapshot& Snapshot, ES08SeqDecision Decision);
  // ---- DE-018 (W-14) combat staging: the result snapshot is applied at once, its presentation runs the F-01
  // scale (reveal -> holds -> slam -> pause -> LungeAttack -> contact -> HitReact / "-N" / HP) ----
  /** Builds the staging input from the last open-combat snapshot and the closing one and starts it. */
  void StartCombatStage(const FS08Snapshot& Closing, const FS08Snapshot& Baseline, const FS08CombatInfo& Combat,
                        int32 Damage, int32 HpBefore, bool bRedirectedOnClose);
  /** Emits the due staging boundaries (lines + events) - every tick, and before any other cue is fed. */
  void TickCombatStage();
  /** Click / Space / Enter during a staging hold: skips the holds (true = the input was consumed). */
  bool TryCombatSkip();
  /** R-03: the catch-up policy of the staging (S09PresentationCatchup.h) - per applied snapshot (Applied) or on the
   *  game clock (nullptr): a staging lagging behind newer snapshots plays its short version or is cut. */
  void RunPresentationCatchup(const FS08Snapshot* Applied);
  void RunCombatEvents(const TArray<FS09CombatStageEvent>& Events);
  void WriteCueLines(const TArray<FString>& Lines);
  /** CUE-011 pieces outside or inside a staging: the damage number (+ evidence shot scheduling) and the hit. */
  void PresentDamageNumber(const FString& FighterId, int32 Damage, int32 Seq, float LifeSeconds);
  /** DE-032: DueMs = the contact boundary of a staged hit (its sound's `due`), -1 for an unstaged one. */
  void PresentHit(const FString& FighterId, int32 Seq, int32 TintMs, int64 DueMs = -1);
  // ---- MS-T-16 move animation (CUE-007, S08MoveAnim.h) ----
  /** Any key or mouse button but Space and the wheel while a figure travels: every move jumps to its final pose in the
   *  same frame (MS-E-70 / MS-E-110). The input is not consumed - it acts on the logical (snapshot) state as usual. */
  void TryMoveSkip();
  /** Damage cues that wait for the arrival of their moving target (MS-E-48 cascade), presented when due. */
  void TickDeferredDamage();
  /** Re-derives ShownFighters (HUD view) and, with bSyncBoard, pushes the board view to the board actor. */
  void RefreshShownFighters(bool bSyncBoard);
  /** Fighters as the HUD shows them: the staging holds the target's HP until contact + 80 ms. */
  const TArray<FS08BoardFighter>& HudFighters() const;
  const FS08BoardFighter* FindShownFighter(const FString& FighterId) const;
  /** Edge-of-field cards (SD-48 p. 4) and the outcome label of the running staging (RefreshHud). */
  void BuildCombatStageHud();
  // ---- DE-019 death by stages and the result gate (S09DeathStage.h) ----
  /** After a board sync: every fighter that was alive on the board and is not any more falls now - its death is
   *  staged with the figure's own plan (the CUE death trace, CUE-013). */
  void NoteBoardDeaths(const TArray<FS08BoardFighter>& BoardView);
  /** Death lines due now and the result gate; the tick the result screen opens rebuilds the HUD. */
  void TickDeathStage();
  /** The result screen (GD-036 panel) is shown: GAME_OVER is applied AND the gate opened (the hero's death played
   *  out + 1000 ms). Before that the GAME_OVER state is applied but presented as the board. */
  bool IsResultScreenShown() const { return Hud.bGameOver && MatchPresentation && MatchPresentation->ResultGate.IsShown(); }
  int64 NowMs() const { return static_cast<int64>(FMath::RoundToDouble(static_cast<double>(Elapsed) * 1000.0)); }
  void RunS09Auto();
  void TakeS09Shots();
  /** Run F G-LIVE (DE-031): the deck side panel frames of the S09 auto client (S08FlowGameModeDeckPanel.cpp). */
  void TakeS09DeckPanelShots();
  // ---- GD-036 result screen + lobby return ----
  /** LeaveGame from the result screen; safe to press repeatedly (one send). */
  void ReturnToLobbyCommand();
  /** S09AUTO tail: result shot -> leaveGame -> lobby shot -> early exit. */
  void DriveS09ResultFlow();
  /** S10/GD-040 opt-in (-S10AbortProof) packaged ABORTED proof: interruption
   *  screen shot -> ONE leaveGame -> lobby shot -> clean early exit. Dormant
   *  without the flag; never sends a gameplay command after the abort. */
  void RunS10AbortProof();
  /** Public name of a committed combat card instance (own/opponent discard
   *  piles, both already revealed to this seat); falls back to a placeholder
   *  that leaks no identity. Used by the resolve AND pending panels. */
  FString CommittedCardLabel(const FString& InstanceId) const;
  void RunS09HudProbe();
  void SimulateSlateKeyProbe(const FKey& Key, bool bUp);
  void UpdateLegacyRootVisibility();
  /** Stage transition hook: entering Started resets the previous duel's
   *  result-drive state; leaving Started tears the runtime board AND the
   *  gameplay HUD down so the post-duel Lobby cannot render stale in-game
   *  artifacts (manual leave and S09AUTO alike). */
  void OnStageChanged(ES08Stage OldStage, ES08Stage NewStage);
  /** Drops every gameplay-scoped view model (HUD, command UI, combat result
   *  tracking, hand baseline, discard browser, inspector, maneuver draft) and
   *  re-renders. Idempotent; called on every exit from Started. */
  void ClearGameplayHud();
  /** AUD-P1-21 / AUD-ARC-04: atomic reset of all match-scoped presentation/FX/staging state. */
  void ResetMatchPresentation();
  /** AUD-P2-14: reset file-local FX bench singletons on EndPlay / PIE exit. */
  void S08FxResetBenches();
  void S08CombatFxResetBench();
  /** MS-T-04 (MS-R-55): binds the command UI's draft write-through / read-back
   *  to the controller's maneuver draft cache (survives ClearGameplayHud). */
  void BindManeuverDraftCache();
  /** GD-036: user-facing Lobby entry panel (authenticated user) rendered in
   *  the HUD overlay - the legacy grey-flow form stays an F10 overlay. */
  void BuildLobbyPanel();
  // Probe mode has no backend: handlers must read the fixture snapshot.
  const FS08Snapshot& EffectiveSnapshot() const {
    return bS09Probe ? S09ProbeSnapshot : Flow->GetAppliedSnapshot();
  }
  // ---- demo drive ----
  void RunAutoManeuver();
  /** Evidence PNG (InPath empty = AutoShotPath). I-03 (D-1 of run H): at most one FScreenshotRequest per frame - a
   *  shot asked while one is in flight (or after another one this frame) waits in EvidenceShotQueue and is captured in
   *  a following frame under its own name ("SHOT queued" / "SHOT dequeued"); the SHOT ctx / RENDER / fighter lines are
   *  written when the request really leaves. */
  void TakeEvidenceShot(const FString& InPath);
  void CaptureEvidenceShot(const FString& BasePath);
  /** Start of Tick: lets the oldest queued evidence shot out when no capture is in flight and none left this frame. */
  void DrainEvidenceShotQueue();
  bool IsEvidenceCaptureBusy() const;
  // ---- ART-004 stage 3 T2.2: art HUD (plate, compact labels, exact-size
  // combat icon), zoom config and INPUT/CAMERA/PLATE/SHOT traces ----
  void BuildArtHudWidgets(const TSharedRef<SConstraintCanvas>& Canvas);
  void UpdateArtHud(float DeltaSeconds);
  void UpdateHover();
  void UpdateCombatIcon(bool bActive);
  void UpdatePlate(bool bActive);
  /** W5b-R D-1/D-5: screen tags, the combat icon anchor and the damage number, one deterministic layout per change
   *  of its inputs (plate -> target tag -> icon -> damage number -> other tags, far to near). */
  void UpdateBoardLabels(bool bActive, const FString& IconTarget, const FString& IconSource);
  /** W5b-R: honest SHOT lines - the widget / icon / tag / damage / HUD panel lines of the shots requested in this
   *  frame, written at the END of the frame from the widgets' actual visibility and painted geometry (the T5.2 icon
   *  was traced visible=1 at request time and hidden later in the same tick). */
  void HandleEndFrame();
  void WriteArtHudLateLines(const FString& File, uint64 RequestFrame);
  /** UGameViewportClient::OnScreenshotCaptured: the engine hands the captured pixels to this delegate INSTEAD of
   *  writing the file - offloads SHA-256 + PNG compression + atomic .tmp->rename to ThreadPool (BUG-LIVE-09). */
  void HandleScreenshotCaptured(int32 Width, int32 Height, const TArray<FColor>& Colors);
  /** BUG-LIVE-09: drains completed async screenshot trace lines onto TraceLines + FS08Trace on the Game Thread. */
  void FlushCompletedScreenshotLines();
  /** BUG-LIVE-09: synchronously waits for all in-flight ThreadPool PNG/SHA-256 workers and flushes their trace lines
   *  before FS08Trace::Close() / RequestExit / EndPlay so final PNGs (e.g. restore_auto.png) are never truncated. */
  void DrainPendingScreenshotWrites();
  /** Viewport rect of a figure's on-screen box keyed by fighter id (alive fighters with a projection). */
  TMap<FString, FS08ScreenRect> FigureScreenRects() const;
  void ApplyWheel(int32 Direction, ES08InputSource Source);
  void ApplySpace(ES08InputSource Source);
  void TraceOsClick(const FKey& Button);
  void RunArtPreviewInputPlan();
  void EmulateInputStep(ES08InputStep Step);
  void WriteArtHudShotLines();
  /** W4-C: `SHOT widget id=<ui-id> impl=<umg|slate> ...` painted bboxes of
   *  every plate/icon part of every view (compare mode: UMG + Slate twin).
   *  Prefix "HUD sample=N " = the compare-mode periodic parity samples. */
  void WriteArtHudWidgetLines(const FString& Prefix = FString(), bool bLate = false);
  /** Viewport-pixel projection (same call as the SHOT fighter lines). */
  bool ProjectToViewport(const FVector& World, FVector2D& OutScreen) const;
  /** On-screen box of a fighter's visible figure (base disc to figure top). */
  bool FigureScreenRect(const FString& FighterId, FS08ScreenRect& OutRect) const;
  /** The current selection whose destination cells the plate must not cover:
   *  pending draft > maneuver draft > plain board selection. */
  void CurrentSelection(FString& OutFighterId, TSet<uint64>& OutLegalCells) const;
  TArray<FS08CellQuad> ProjectCells(const TArray<FIntPoint>& Cells) const;
  /** Painted geometry of a HUD widget in viewport pixels. */
  bool WidgetViewportRect(const TSharedPtr<SWidget>& Widget, FS08ScreenRect& OutRect) const;
  /** Viewport pixels per HUD canvas slate unit (1.0 at 1920x1080). */
  float HudPixelsPerUnit() const;
  FString PlateFighterIdNow() const;
  const FS08BoardFighter* FindFighter(const FString& FighterId) const;

  // ROAD-01 Stage 1: session controller acquired from US08MatchSessionSubsystem.
  TSharedPtr<FS08FlowController> Flow;
  TWeakObjectPtr<US08MatchSessionSubsystem> MatchSession;
  FDelegateHandle FlowOnStageHandle;
  FDelegateHandle FlowOnRoomHandle;
  FDelegateHandle FlowOnErrorHandle;
  FDelegateHandle FlowOnLeaveFailedHandle;
  FDelegateHandle FlowOnCommandRejectedHandle;
  FDelegateHandle FlowOnRejectionHandle;
  FDelegateHandle FlowOnTraceHandle;
  FDelegateHandle FlowOnAppliedHandle;
  FDelegateHandle FlowOnCuesHandle;
  TWeakPtr<SEditableTextBox> EmailBox;
  TWeakPtr<SEditableTextBox> PasswordBox;
  TWeakPtr<SEditableTextBox> CodeBox;
  TWeakPtr<STextBlock> StatusLine;
  TWeakPtr<STextBlock> RoomLine;
  TWeakPtr<STextBlock> PlayersLine;
  TWeakPtr<STextBlock> ProblemLine;
  TWeakPtr<STextBlock> BoardLine;
  TWeakPtr<STextBlock> ToastLine;
  TSharedPtr<SVerticalBox> TraceBox;
  TArray<FString> TraceLines;
  // Legacy login/lobby/debug Root (room code + traces live here): collapsed
  // during gameplay and in probe mode so published shots cannot leak codes;
  // F10 re-opens it as an operator-only debug overlay.
  TSharedPtr<SVerticalBox> LegacyRoot;
  /** AUD-P0-20: per-scale immutable FButtonStyle cache owned by this GameMode (no mutated static). */
  TMap<int32, TSharedPtr<struct FButtonStyle>> HudPressStylesByPx;
  bool bDebugPanelForced = false;
  TSharedPtr<SVerticalBox> HandBox;     // GD-032 own hand strip (exact ids)
  TSharedPtr<SVerticalBox> PanelsBox;   // GD-032 counters + inspector
  TSharedPtr<SVerticalBox> CommandBox;  // GD-033 draft/action panel
  TSharedPtr<SVerticalBox> CombatEdgeLeft;    // DE-018: attack card at the left edge of the field
  TSharedPtr<SVerticalBox> CombatEdgeRight;   // DE-018: defense card / cross at the right edge
  TSharedPtr<SVerticalBox> CombatOutcomeBox;  // DE-018: "A vs D" + outcome label, top centre
  TWeakPtr<STextBlock> ToastHudLine;    // gameplay toast (legacy panel hidden)
  TWeakPtr<class SBorder> ToastHudBorder;
  TSharedPtr<class SConstraintCanvas> HudCanvas; // root of the HUD overlay
  TWeakPtr<SEditableTextBox> LobbyCodeBox; // HUD lobby panel join-code field
  // S10/GD-039: the visible lobby mode control (checkbox pair) - the next
  // createGame carries this mode; VS_AI starts one human + the server bot.
  FString LobbyCreateMode = TEXT("ONE_V_ONE");
  // Capture mechanism: "request" = FScreenshotRequest(bShowUI=true) [default],
  // "slate" = FSlateApplication::TakeScreenshot of the HUD canvas widget.
  FString S09ShotMode;

  // ---- GD-032/033 state ----
  FS09HudModel Hud;
  FS09CommandUi CommandUi;
  TSet<FString> PreviousOwnHandIds;
  // ---- UIBUG-010 / UIBUG-005 local UI state ----
  int32 AliceStanceOptionIndex = -1;
  bool bAliceStanceCollapsed = false;
  bool bWasRecoveringInAttackDraft = false;

  // ---- ROAD-01 Stage 2/3 extracted owners ----
  // MatchState consolidates BoardModel, Fighters, ShownFighters, SlotHeldFighters, and AppliedCount.
  FS09MatchState MatchState;

  // AudioDirector owns Music, Vo, Ambience, CueSound, DeadlineBeeper, audio components, CueSoundAssets, SubtitleBox.
  UPROPERTY()
  TObjectPtr<US08AudioDirectorComponent> AudioDirector;

  // MatchPresentation owns CombatStage, AbilityStage, DeathStage, ResultGate, CardSlot, HandLower,
  // FieldFx, OldPathFade, CombatFx, AbilityFx, DeferredDamage, PresentationCatchup, CueDispatcher.
  UPROPERTY()
  TObjectPtr<US08MatchPresentationComponent> MatchPresentation;

  // BoardInput owns CameraZoom, MoveInput, MoveHoverCell, MovePlatesKey, UpdateBoardCamera, cursor raypick, TryMoveSkip.
  UPROPERTY()
  TObjectPtr<US08BoardInputComponent> BoardInput;

  // ---- DE-032 / AU-S4..S6 audio adapters (delegate to AudioDirector) ----
  void InitCueSound();
  /** The saved volumes in force now (`CUE audio`): master = the audio device's transient primary volume. */
  void ApplyAudioSettings(bool bStart);
  void PlayCueSound(const FS08SoundRequest& Request);
  /** A ui sound (CUE-002/003/004) in this frame - the frame of the visual response of the release. */
  void PlayUiSound(const TCHAR* CueId, const FString& Subject);
  void PlayBoardUiSound(const FS09InputResult& Result, const FString& FighterId);
  /** CUE-007: one step sound per edge of every plan of this seq (a replaced move drops its pending steps). */
  void ScheduleStepSounds(const TArray<FS08MovePlan>& Plans);
  void TickStepSounds();
  void PlayHitSound(const FString& FighterId, int32 Seq, int64 DueMs);
  void PlayTurnSound(int32 Seq, bool bOwnTurn);
  void PlayResultSting(int32 Seq, int64 ScreenMs);
  void InitAudioRuntime();
  void ShutdownAudioRuntime();
  void TickAudioRuntime();
  void FlushPendingHits();
  class USoundBase* LoadAudio(const FString& SoftPath);
  void PlayBankSfx(const FString& BankId, const TCHAR* SoundClass, const TCHAR* Tag, float GainMul = 1.0f);
  void PlayCueBank(const TCHAR* CueId, const FString& Subject, int32 Seq, const FString& BankId);
  void DelaySound(int32 InMs, const FString& BankId, const TCHAR* SoundClass, const TCHAR* Tag);
  void DelaySoundVo(const FString& Event, const FString& Speaker, int32 InMs, bool bAnswer = false,
                    const FString& OwnerId = FString());
  void StartTheme(const FString& Theme);
  void StartAmbience(const FString& MapKey, TArray<FString>& OutLines);
  void OfferVoLine(const FString& Event, const FString& SpeakerKey, bool bAnswer = false, int32 HarpyIndex = 1,
                   const FString& VoiceOwnerId = FString(), const FString& RequiredLine = FString());
  void OfferTeamVoLine(const FString& Event, const FString& TeamKey, const FString& OwnerId, bool bAnswer = false,
                       const FString& RequiredLine = FString());
  FString AudioKeyOf(const FString& FighterId, int32* OutHarpyIndex = nullptr) const;
  FString HeroKeyOfOwner(const FString& OwnerId) const;
  void AudioOnApplied(const FS08Snapshot& Snapshot, const TArray<FS08BoardFighter>& Before);
#if WITH_AUTOMATION_TESTS && !UE_BUILD_SHIPPING
  friend class FS08HuntsmanVoiceRuntimeTest;
#endif
  void AudioOnAttackDeclared(const FString& AttackerId, int32 Seq, bool bAbilityBoost = false);
  void AudioOnDefensePlayed(const FString& TargetId, int32 Seq);
  void AudioOnCombatEvent(const FS09CombatStageEvent& Event);
  void AudioOnHit(const FString& FighterId, int32 Seq, int64 DueMs);
  void AudioOnDeath(const FString& FighterId, bool bHero, int32 Seq, int32 DissolveAtMs);
  void AudioOnCardSlot(const FS09SlotCard& Card);
  void AudioOnTurn(bool bOwnTurn);
  void AudioOnIdle(const FString& Speaker);
  void QueueResultAudio(const FString& Speaker, bool bWin);
  /** CUE-016: the director picks the sting of the own hero and outcome; returns its bank id. */
  FString AudioOnResult();
  void NoteAudioInput();
  void AudioOnStage(ES08Stage OldStage, ES08Stage NewStage);
  void ResetAudioMatch();
  void StopMatchVoice(const TCHAR* Reason);
  void AudioOnPendingOpen(const FString& HeadId);
  void AudioOnPendingAnswered(const FString& HeadId, const FString& FighterId, bool bUsed,
                              const FString& Type = FString());
  void AudioOnRoom(const FS08RoomState& Room);
  void AudioOnRevive(const FString& FighterId);
  void AudioOnSkippedEffect();
  void AudioNotePlace(const FString& FighterId, int32 Seq);
  void TickAudioWatchers();
  void AudioOnDraftOpen(const FString& ManeuverId, int32 Movable);
  void AudioOnEffectTrail(int32 Seq, const TArray<FString>& Pushed);
  void AudioTickDeadline();
  void StartAudioRecording();
  void InstallMasterLimiter();
  void RemoveMasterLimiter();
  void StopAudioRecording(const TCHAR* Why);
  bool bS09SlowDefenseDone = false;    // AU-S6 'slowdefense': the held first defense went
  bool bS09SlowDefenseTraced = false;
  // MS-T-16: the motion settings (US08UserSettings + flags, read at BeginPlay) and move pose parameters.
  FS08MotionSettings MoveMotion;
  bool bLastNextLevelModels = false;
  FString LastWeatherModeSetting;
  FDelegateHandle SettingsChangedHandle;
  void RefreshMotionSettings();
  void TickBoardWeather(float DeltaSeconds);
#if !UE_BUILD_SHIPPING
  // In-Game Live Weather Switcher (F8 bar, s08.Weather console, -S08WeatherSweepDir automated sweep; S08WeatherSwitcher.cpp).
  TSharedPtr<struct FS08WeatherSwitcherSession> WeatherSwitcher;
  void InitWeatherSwitcher();
  void TickWeatherSwitcher(float DeltaSeconds);
  void ShutdownWeatherSwitcher();
  void SetWeatherSwitcherVisible(bool bVisible);
  void StartWeatherSweep(const FString& DirOverride);
  void StopWeatherSweep(const TCHAR* Reason);
  bool IsWeatherSweepActive() const;
  bool IsCursorOverWeatherSwitcher(float ViewportX, float ViewportY) const;
  void NotifyWeatherThunderSubtitleEmitted();
#endif
  /** DE-025 (UI-ACC-013, SD-49): the combat animation multiplier - 0 none, 0.5 fast, 1 normal, 1.5 slow. */
  float CombatSpeedMul() const { return static_cast<float>(S08Motion::SpeedMul(MoveMotion.Speed)); }
  FS08MoveAnimParams MoveAnimParams;
  // ---- DE-029 (W-17; 01 F-06, D-DE-06; 02 SD-24, SD-45; 02-ux-ui-spec §2.9): the full-screen result modal and
  // "посмотреть доску" (S09/S09ResultScreen.h, S08FlowGameModeResult.cpp) ----
  /** The modal (dim + centred panel) over the whole canvas and the board-view bar; built once with the HUD. */
  void BuildResultScreenWidgets(const TSharedRef<class SConstraintCanvas>& Canvas);
  /** RefreshHud on GAME_OVER after the gate: the summary and the panel content (state-driven, idempotent). */
  void RebuildResultScreen();
  /** Every frame: opens the view when the gate opens; the intro / crossfade opacity and the hit-test of both layers. */
  void TickResultScreen();
  /** "Посмотреть доску" <-> "К итогам" (250 ms crossfade). */
  void ToggleResultBoard(const TCHAR* Why);
  /** The keys of the open result screen (02 §2.9); true when a key was taken. */
  bool HandleResultKeys(class APlayerController* PC);
  /** DE-029 review tooling (-Bench -BenchResult=results|board [-BenchResultLoser]): the bench fixture turned into the
   *  server's terminal body of a hero kill (GAME_OVER, winnerId, the loser hero at HP 0) and the result screen opened
   *  over it - the frame of the modal and of the final board on a real map. No room row: the duration stays unknown. */
  void BenchResultBegin(const FS08Snapshot& Fixture, bool bBoard, bool bViewerLoses);
  bool bBenchResult = false;
  FS08Snapshot BenchResultSnapshot;
  FS09ResultView ResultView;
  FS09ResultSummary ResultSummary;
  FString ResultSummaryTraced;
  TSharedPtr<class SBorder> ResultOverlay;
  TSharedPtr<class SBox> ResultPanelBox;
  TSharedPtr<class SBorder> ResultBoardBar;
  // ---- DE-030 (W-19; 01 F-05; 02 SD-29, SD-41): the deck side panel (S09/S09DeckPanel.h,
  // S08FlowGameModeDeckPanel.cpp) ----
  /** The persistent canvas slot of the panel (content by RefreshHud, opacity by TickDeckPanel). */
  void BuildDeckPanelWidgets(const TSharedRef<class SConstraintCanvas>& Canvas);
  /** RefreshHud: the auto-close on a new input demand, the deck-list prefetch, the content while visible. */
  void RefreshDeckPanel();
  void RebuildDeckPanelContent();
  void TickDeckPanel();
  /** K / Shift+K / the side buttons and tabs: open Side, or close it when it is the open one. */
  void ToggleDeckPanel(ES09DeckSide Side, const TCHAR* Why);
  void CloseDeckPanel(const TCHAR* Why);
  /** K, Shift+K and Esc (while open) - true when the key was the panel's. */
  bool HandleDeckPanelKeys(class APlayerController* PC);
  /** What asks me for input now (S09DeckPanel::InputDemandKey). */
  FString DeckDemandKeyNow() const;
  /** Re-parses the controller's deck lists when their revision changed. */
  void SyncDeckLists();
  /** Review tooling (-Bench -BenchDeckPanel=own|opp -BenchDeckLists=<file>): the panel over the bench scene. */
  bool BenchDeckPanelBegin(const FS08Snapshot& Fixture, const FString& SideName, const FString& ListsPath);
  FS09DeckPanelView DeckPanel;
  TArray<FS09DeckList> DeckLists;
  int32 DeckListsRevision = -1;
  bool bBenchDeckPanel = false;
  FString DeckPanelSelected;  // the row showing its card text (read-only)
  FString DeckModelTraced;
  TSharedPtr<class SBorder> DeckPanelBorder;
  TSharedPtr<class SBox> DeckPanelBox;
  // auto plan tokens: attack | defend | nodefense | resolve | scheme
  TArray<FString> S09CombatPlan;
  bool bS09ShotDefense = false;
  bool bS09ShotResolve = false;
  bool bS09ShotResult = false;
  bool bS09ShotResolveRevealed = false; // resolve window AFTER the reveal (GD-033 proof)
  bool bS09ShotDamage = false;
  float DamageShotAtElapsed = -1.0f;
  // W5b-R: the damage number of the first COMBAT (host evidence; the first damage of a game can be an ability).
  bool bS09ShotDamageCombat = false;
  float DamageCombatShotAtElapsed = -1.0f;
  float DamageCombatShotDeadline = -1.0f;
  FString LastTeamMappingLine;
  FDelegateHandle EndFrameHandle;
  FDelegateHandle ScreenshotCapturedHandle;
  // BUG-LIVE-09: thread-safe shared state for background ThreadPool PNG compression & atomic writes.
  TSharedPtr<struct FS08AsyncScreenshotState> AsyncScreenshotState;
  FString S09ShotDefensePath;
  FString S09ShotResolvePath;
  FString S09ShotResultPath;
  FString S09ShotResolveRevealedPath;
  // Bounded UI-capture waits (GD-034 rework): -1 = not requested; the drive
  // proceeds WITHOUT the shot once Elapsed passes the request + 12s, and the
  // missing file is reported instead of silently claimed.
  float ShotDefenseAtElapsed = -1.0f;
  float ShotResolveAtElapsed = -1.0f;
  float ShotPendingAtElapsed = -1.0f;
  float ShotBlockedAtElapsed = -1.0f;
  float ShotResultAtElapsed = -1.0f;
  float HudTickAccumulator = 0.0f; // countdown re-render while combat is open
  int32 LastAutoMode = -1; // S09AUTO drive diagnostics: last logged mode
  // Seq the previous-hand baseline was taken from; a same-seq re-apply (WS
  // push + HTTP refetch of one state) must not absorb the freshly drawn
  // card into the baseline or the *new* marker dies before the boost pick.
  int32 PreviousHandSeq = 0;
  /** Lightweight per-match viewer combat telemetry shown on the Game Over summary strip. */
  struct FS08MatchStats {
    FString GameId;
    int32 DamageDealt = 0;
    int32 DamageTaken = 0;
    int32 MaxHit = 0;
    int32 CombatsTotal = 0;
    int32 CombatsWon = 0;
    int32 HealingDone = 0;
    void ResetFor(const FString& InGameId) {
      if (InGameId == GameId) return;
      GameId = InGameId;
      DamageDealt = DamageTaken = MaxHit = CombatsTotal = CombatsWon = HealingDone = 0;
    }
    FString FormatSummary(bool bRu) const {
      if (CombatsTotal <= 0 && DamageDealt <= 0 && DamageTaken <= 0 && HealingDone <= 0) return FString();
      TArray<FString> Parts;
      Parts.Add(bRu ? FString::Printf(TEXT("Урон: %d"), DamageDealt) : FString::Printf(TEXT("Damage: %d"), DamageDealt));
      if (MaxHit > 0) Parts.Add(bRu ? FString::Printf(TEXT("Макс. удар: %d"), MaxHit) : FString::Printf(TEXT("Max hit: %d"), MaxHit));
      if (CombatsTotal > 0) {
        Parts.Add(bRu ? FString::Printf(TEXT("Бои: %d/%d"), CombatsWon, CombatsTotal)
                      : FString::Printf(TEXT("Combats: %d/%d"), CombatsWon, CombatsTotal));
      }
      if (DamageTaken > 0) Parts.Add(bRu ? FString::Printf(TEXT("Получено: %d"), DamageTaken) : FString::Printf(TEXT("Taken: %d"), DamageTaken));
      if (HealingDone > 0) Parts.Add(bRu ? FString::Printf(TEXT("Лечение: +%d"), HealingDone) : FString::Printf(TEXT("Healed: +%d"), HealingDone));
      return FString::Join(Parts, TEXT("  ·  "));
    }
  };
  FS08MatchStats MatchStats;
  FS09CardView InspectedCard;
  bool bInspecting = false;
  int32 InspectedHandIndex = -1;
  // ---- GD-032 public discard browser (both piles are public information;
  // the model only ever holds server-filtered faces) ----
  bool bDiscardBrowserOpen = false;
  int32 DiscardBrowserPile = 0;   // 0 = own discard, 1 = opponent discard
  int32 DiscardBrowserIndex = -1; // selected card in the open pile
  int32 InspectedSource = 0;      // 0 hand, 1 own discard, 2 opponent discard
  int32 OwnTurnIndex = -1;   // S09 auto: how many own turns already driven
  int32 TurnStartSeq = -1;   // S09 auto: seq when the current own turn opened
  float NextCommandAt = 0.0f; // S09 rate limit between server commands
  bool bAutoS09 = false;
  bool bAutoS09Boost = false; // joiner variant: boost with the newly drawn card
  int32 S09FirstConfirmSeq = -1; // seq after the first confirmed maneuver
  bool bS09ShotHud = false;
  bool bS09ShotDiscard = false;
  bool bS09ShotDraft = false;  // live shot with the FIRST maneuver draft open
  // VC Frames review hooks (-ArtPreview only; ВР-VC-27..29): the 'refuse' plan token clicks one refused space per match
  // through the real move input (FX-10 stamp frame); -ArtPreviewHealProbe stages one heal of King Arthur (FX-25)
  bool bS09RefuseDone = false;
  float S09RefuseShotAt = -1.0f;
  FString S09RefuseShotPath;
  bool bS09HealProbeDone = false;
  bool bS09SidekickAttacked = false;  // 'sidekickfirst': the first sidekick attack was sent (the hero then plays as before)
  FString S09ShotDiscardPath; // UI capture writes a few frames late: hold the
                              // discard confirm until this file exists.
  FString S09ShotDraftPath;   // same hold for the first maneuver draft shot
  FString S09ShotPendingPath;   // hold the auto-answer until this file exists
  // One queue-head UI shot per distinct variety type:stage:mode (GD-035):
  // captures the stage-2 replacement head too, not only the first head.
  TSet<FString> S09PendingShotKeys;
  float ShotDraftAtElapsed = -1.0f;
  float ShotHudAtElapsed = -1.0f;
  float ShotDiscardAtElapsed = -1.0f;
  // Run D G-LIVE (move-selection 06 MS-AT-30): the opponent-client frames - the first opponent move in flight (its
  // first plan's mid point, MS-T-16 / DE-021) and its last-move highlight + feed line just after it (MS-T-17).
  bool bS09ShotOppMove = false;
  bool bS09ShotOppLast = false;
  float ShotOppMoveAtElapsed = -1.0f;
  float ShotOppLastAtElapsed = -1.0f;
  // Run E G-LIVE: one frame each of the S11e HUD moments that only a live match shows - the first own-turn banner
  // (DE-023), the first hand-limit rule toast (DE-024) and the first source-card slot per owner (DE-026).
  bool bS09ShotBanner = false;
  bool bS09ShotHint = false;
  bool bS09ShotSlotOpp = false;
  bool bS09ShotSlotOwn = false;
  float ShotBannerAtElapsed = -1.0f;
  float ShotHintAtElapsed = -1.0f;
  float ShotSlotOppAtElapsed = -1.0f;
  float ShotSlotOwnAtElapsed = -1.0f;
  // Run I acceptance (AB-8): one frame of the first "no defense" stamp (marker-x-stamp) in the combat panel.
  bool bS09ShotStamp = false;
  float ShotStampAtElapsed = -1.0f;
  // Run F G-LIVE (DE-031): the deck side panel (DE-030) in a live match - the auto client opens it in the opponent's
  // turn once both discard piles hold a card, frames my deck, then the opponent's, and leaves it open so my next turn
  // closes it (trace 'DECK panel close ... why=input:turn'); the final board of the result screen (DE-029).
  bool bS09ShotDeckOwn = false;
  bool bS09ShotDeckOpp = false;
  int32 S09DeckShotStage = 0;  // 0 idle, 1 own open, 2 own shot asked, 3 opp open, 4 done
  int32 S09DeckShotTries = 0;
  int32 S09DeckShotTurn = -1;  // one attempt per opponent turn (the auto client's turns are short)
  float S09DeckShotAt = -1.0f;
  bool bS09ShotResultBoard = false;
  float ShotResultBoardAtElapsed = -1.0f;
  FString S09ShotResultBoardPath;
  // Run F G-LIVE (DE-026 tail): -S09SchemeQuiet=<s> - after its own scheme the auto client waits this long before its
  // next ACTION (the scheme's own choices are still answered at once), so the opponent's slot releases the held
  // scheme by time (release=time) instead of by the next action. 0 (default) = off.
  float S09SchemeQuietSec = 0.0f;
  float S09SchemeQuietUntil = -1.0f;
  int32 LastSeenTurnCount = -1; // S09 auto: own-turn boundary detection
  // Rate-limited diagnostics (a stranded mandatory head used to emit one
  // trace line per tick - 98k lines / 9.7 MB in the GD-035 capture).
  FString S09PendingWaitTraceKey; // head id already logged as unanswerable
  // Bounded auto-answers per pending head: once
  // that many ACTUALLY DISPATCHED server commands left the SAME head open
  // (server reject / lost mutation), the driver stops re-answering it - one
  // diagnostic, the stuck head stays visibly blocked instead of flooding the
  // trace with retries. Gate-blocked ticks consume no budget (P1(1)).
  FS09AutoSendBudget S09PendingAutoBudget{3};
  // S10 review P1(5): bounded attack retries per turn - every definitive
  // server rejection of a dispatched attack (e.g. the 401-answered case)
  // closes the AttackDraft and counts here; a fresh turn re-opens the window.
  FS09AutoSendBudget S09AttackAutoBudget{3};
  FString S09AttackRejectTraceKey; // turn already traced as retry-exhausted
#if !UE_BUILD_SHIPPING
  // TBUG-009: bounded resolveCombat retries per (CombatSeq, CombatKey) + backoff + joiner stagger.
  FS09AutoSendBudget S09ResolveAutoBudget{3};
  FString S09ResolveExhaustedTraceKey;
  FString S09ResolveStaggerKey;
  float S09ResolveStaggerUntilSec = -1.0f;
  float S09AutoBackoffUntilSec = -1.0f;
  uint64 S09LastRejectSerial = 0;
#endif
  FString S09RevealTraceKey;      // combat target+seq already traced revealed
  FString S09PendingRevealTraceKey;  // same, for the owner PENDING panel's revealed line
  // DE-020: the deferred-choice service (skipped-effect notes, modal / compact / toast, collapse, memory).
  FS09SkippedEffectsFeed SkippedEffects;
  FS09LastEffectFeed LastEffects;  // 2026-10-21 playtest F5c: metadata.lastEffect (the area of «Беспокойные духи»)
  FS09PendingPresenter PendingPresenter;
  FString PendingStepTraceKey;      // MS-PENDING step=... once per (head, step)
  FString PendingNoTargetsTraceKey; // MS-REJECT pending.no.targets once per head
  FString S09ResolveBlockedTraceKey; // pending head already traced as blocking resolve
  FString S09ShotBlockedPath;     // resolve window blocked by the other seat's pending
  FString S09BoostHoldKey;        // BOOST_CHOICE head already held for the reveal capture
  float S09BoostHoldUntil = -1.0f;
  FString S09ShotDir;
  // ---- GD-036 result/lobby-return drive state ----
  bool bS09ShotResultScreen = false;   // result-screen capture requested
  FString S09ShotResultScreenPath;     // hold the lobby leave until it exists
  float ShotResultScreenAtElapsed = -1.0f; // bounded 12s wait for that file
  // Elapsed when the result panel was first BUILT; the capture waits a
  // settle interval past it so Slate has painted many full frames before
  // the shot (the 11:47 run caught the host panel mid-paint).
  float ResultPanelBuiltAtElapsed = -1.0f;
  bool bS09LobbyReturnSent = false;    // leaveGame sent exactly once
  bool bS09AutoLeaveRetryBlocked = false; // a failed auto leave needs a manual retry
  bool bS09ShotLobby = false;          // lobby-arrival capture requested
  FString S09ShotLobbyPath;
  float ShotLobbyAtElapsed = -1.0f;
  // Lobby capture waits until the transition toast cleared + a settle beat.
  float LobbyShotNotBeforeElapsed = -1.0f;
  bool bS09DuelComplete = false;       // result+lobby evidence done -> exit
  int32 S09ResultTraceSeq = -1;        // dedupe: one RESULT trace line per seq
  // ---- S10/GD-040 packaged ABORTED proof drive (opt-in -S10AbortProof) ----
  bool bS10AbortProof = false;
  FS10AbortProofTransitions::EStep S10AbortProofStep =
      FS10AbortProofTransitions::EStep::Idle;
  bool bS10AbortScreenShotTaken = false; // one s10-aborted-screen.png request
  FString S10AbortScreenShotPath;
  float S10AbortScreenShotAtElapsed = -1.0f; // bounded 12s wait for that file
  float S10AbortPanelBuiltAtElapsed = -1.0f; // interruption-panel paint settle
  bool bS10AbortLeaveSent = false;        // one leaveGame - the only post-abort send
  bool bS10AbortLobbyShotTaken = false;   // one s10-aborted-lobby.png request
  FString S10AbortLobbyShotPath;
  float S10AbortLobbyShotAtElapsed = -1.0f;
  float S10AbortLobbyNotBeforeElapsed = -1.0f; // toast cleared + settle beat
  bool bS10AbortProofComplete = false;    // early exit fired exactly once
  // W4-A -Bench: backend-less render bench on a captured game state of an original map
  // (default Config/Bench/S08BenchMarmoreal.json): warm-up, per-view frame/GPU timing,
  // ProfileGPU, optional CSV GPU stats and one shot per view (K1, K2 5x) with
  // the RENDER fingerprint. Driver: tools/art/render/render_bench.py.
  bool bBench = false;
  FString BenchViewerId;   // fixture player whose fighters are "own" (blue)
  FString BenchBoardId;    // Board row id of the fixture (art profile match)
  void RunRenderBench();
  // ---- MS-T-08 move plates (S08MoveHighlight.h, S08FlowGameModeMoveDraft.cpp) ----
  /** The board's view provider: the plates of the CommandUi draft (draft / inspection / pending MOVE-PLACE); false =
   *  the plain reachable set (legacy quick select, other pending types). */
  bool BuildMoveDraftViewFor(const FString& FighterId, const TSet<uint64>& Reachable, FS08MoveDraftView& OutView);
  /** Tick: re-draws the plates when the draft changed without a selection change (assign, boost, order, in flight). */
  void SyncMovePlates();
  /** -BenchMoveDraft=<abs path> (04 §6.4): the draft of the fixture file over the bench game state; false with the
   *  reason (a 'MS-BENCH mismatch id=' id, a refused operation) - the bench then takes no frame. */
  bool ApplyBenchMoveDraft(const FS08Snapshot& Snapshot, const FString& Path, FString& OutError);
  bool bBenchMoveDraft = false;
  /** -BenchMovePose=<ms> (DE-021, W-12 A/B frames for DE-028): a hero plays a two-edge move onto its own fixture cell
   *  (FS08MoveAnim::ReviewPath) with the -S08MoveHop= / -S08MoveLean= / -S08MoveEase parameters, held <ms> into the
   *  move for every view (the move clock stays at BenchMovePoseClockMs). The figure: -BenchMovePoseFighter=<id>, else
   *  the viewer's hero (PreferredId), else the first other hero, else any fighter with a free two-edge approach.
   *  OutPosedId = that figure (the K2 views focus it); false with the reason. */
  bool ApplyBenchMovePose(const FString& PreferredId, double HoldMs, FString& OutPosedId, FString& OutError);
  bool bBenchMovePose = false;
  int64 BenchMovePoseClockMs = 0;
  // ---- Z-1 figures (S08FlowGameModeFigures.cpp, ВР-Z1R-01): the clip-pose stand and the facing adapters ----
  /** AN-17 (ВР-17): -BenchClipPose=<Clip>@<f1>,<f2>[;<Clip>@...] (+ -BenchClipPoseFighter=<key|id>, which sets
   *  InOutHeroId for the K2 views) of Cmd; true with at least one pose. A bad list is traced and gives no poses. */
  bool BenchParseClipPoses(const TCHAR* Cmd, TArray<S08HeroesV2::FBenchClipPoseSpec>& OutPoses, FString& InOutHeroId,
                           int32 ViewCount);
  /** AN-17: every living v2 figure holds Spec (frozen); traced per figure + one summary; returns the posed count. */
  int32 BenchHoldClipPoses(const S08HeroesV2::FBenchClipPoseSpec& Spec, int32 PoseNumber, int32 PoseCount);
  /** AN-17: bench-<view>-<clip>-f<NN>|-q<pct>-1920x1080.png. */
  static FString BenchClipPoseShotName(const FString& View, const S08HeroesV2::FBenchClipPoseSpec& Spec);
  /** AN-17 (ВР-17): 'ARTPREVIEW figrect fighter=<id> view=<view> x y w h' per living v2 figure of a -BenchClipPose
   *  view - the screen rectangle of the figure with its pedestal (the component bounds, projected). */
  void BenchTraceFigRects(const FString& View);
  /** AN-24 / AN-25 (ВР-06): the figure side of one combat staging event - Face turns the attacker to the target,
   *  Lunge commits a deferred snap (reduced motion / speed "none"), End returns an attacker that played no clip. */
  void FiguresOnCombatEvent(const FS09CombatStageEvent& Event);
  // ---- VC Frames review hooks (S08FlowGameModeReviewHooks.cpp; -ArtPreview only, never the normal game) ----
  /** True with -ArtPreview (the review flag gates every hook below). */
  static bool ReviewHooksOn();
  /** 'refuse' plan token (ВР-VC-27): once per match, in the own maneuver draft, the hero is selected and one empty space
   *  outside its tiers is clicked through the real move input (CUE-004, FX-10 stamp), framed 80 ms later
   *  (s09-fx10-refuse.png). True while the draft must wait (the frame not written yet). */
  bool S09RefuseProbeStep(const FS08BoardFighter& Hero);
  /** 'sidekickfirst' plan token (ВР-VC-28): every own living melee sidekick approaches the nearest enemy too. */
  void S09SidekickApproach();
  /** 'sidekickfirst': until the first sidekick attack (and for at most 10 own turns) the hero neither approaches nor
   *  attacks while an own living melee sidekick is on the board - the harpies lead (the match still ends: it lets go). */
  bool S09HoldHeroForSidekicks() const;
  /** -ArtPreviewHealProbe (ВР-VC-29): the first staged combat damage of a living King Arthur hero is answered by one heal of the
   *  same amount (the FX-25 path: CUE-012, motes, «+N», the s09-fx25-heal.png hook frame). */
  void S08HealProbeOnDamage(const FString& FighterId, int32 Damage, int32 Seq);
  /** AN-24 frame (ВР-VC-28): a harpy's lunge is framed 100 ms in (s09-an24-harpy-lunge.png). */
  void S08An24LungeShot(const FString& AttackerId, int64 LungeAtMs);
  /** F4: hands the game clock (NowMs) to a freshly spawned board actor for the FACING traces. */
  void FiguresAttachBoard();
  // ---- MS-T-17 the opponent view (S09OpponentView.h, S08FlowGameModeOpponent.cpp) ----
  /** An applied snapshot: the planning indicator (MS-S-11, 'MS-OPP planning='), the MS-P-03 tracker and the feed. */
  void FeedOpponentView(const FS08Snapshot& Snapshot);
  /** Tick: the reveal after the move animation, the fade, the event-feed line, the edge arrow. */
  void TickOpponentView();
  /** V-14 / V-15 of the tracker for the plates (empty when nothing is drawn). */
  FS08MoveDraftInput::FLastMove LastMovePlateInput() const;
  /** The edge-arrow slot of the HUD canvas (BuildHudWidgets). */
  void BuildOpponentHudWidgets(const TSharedRef<SConstraintCanvas>& Canvas);
  /** The indicator and the feed lines of RefreshHud (side panel / over the hand). */
  void AddOpponentPanelLines();
  void AddEventFeedLines();
  FS09LastMoveTracker LastMoveTracker;
  FS09EventFeed EventFeed;
  bool bOpponentPlanning = false;
  bool bOpponentPlanningKnown = false;
  S09OpponentView::FEdgeArrow EdgeArrowNow;
  FString EdgeArrowTraceKey;
  SConstraintCanvas::FSlot* EdgeArrowSlot = nullptr;
  TSharedPtr<STextBlock> EdgeArrowGlyph;
  // ---- DE-022 (W-13): the opponent's verb, the action tracker, my fighter moved by the opponent's effect and the
  // "what to do now" line (S09OpponentView.h, S09TurnStatus.h, S08FlowGameModeOpponent.cpp) ----
  /** The tracker row of a side ("actions" + one block per slot, spent = opacity 0.4 as the v3 spend). */
  void AddActionTrackerRow(bool bOpponent);
  /** "Your fighter X: Y effect" over the feed while the opponent's effect moves my fighter. */
  void AddYoursCalloutLine();
  /** The "what to do now" line over the hand (traced 'MS-STATUS text=' on change). */
  void AddTurnStatusLine();
  FS09TurnStatusInput BuildTurnStatusInput() const;
  /** The hero name of a player (the feed's {player}); "You" / "Opponent" without a hero on the board. */
  FString PlayerHeroName(const FString& PlayerId) const;
  FString ViewerIdNow() const;
  ES09OpponentVerb OpponentVerbNow = ES09OpponentVerb::None;
  bool bOpponentVerbKnown = false;
  FS09ActionTracker ActionTracker;
  FS09EffectSources EffectSources;
  /** The EFFECT trail of the last applied seq: its source card and my fighters it moved (the feed line at reveal). */
  int32 EffectTrailSeq = -1;
  FString EffectTrailCard;
  TArray<FString> EffectTrailYours;
  /** The callout of 03 §7 п. 3: from the trail's snapshot until its move animation ended and >= 1000 ms passed. */
  bool bYoursCallout = false;
  FString YoursCalloutText;
  double YoursCalloutSinceMs = 0.0;
  FString TurnStatusTraceKey;
  // ---- DE-023 (W-15 HUD; 01 F-07, F-12): the persistent UMG portraits (ring, tracker, heart) and the "Your turn"
  // banner (S09/S09TurnHud.h, S08/S08TurnPortraitWidget.h, S08FlowGameModeTurnHud.cpp) ----
  /** Builds the two portraits (bottom-left column: the opponent above, mine below) and the banner; art look only. */
  void BuildTurnHudWidgets(const TSharedRef<SConstraintCanvas>& Canvas);
  /** VS-3 (VS-2 review): the UMG root failed without -S08SlateHud - the Slate portrait column after all (UmSlatePortraits.h). */
  void BuildTurnPortraitFallback(const TCHAR* Reason);
  TWeakPtr<SConstraintCanvas> TurnHudCanvas;
  /** An applied snapshot: the turn cue (ring, banner), the tracker's server marks and turn reset. */
  void FeedTurnHud(const FS08Snapshot& Snapshot);
  /** Every frame: names / HP / heart events from the HUD fighters, the tracker marks (local choice), the opponent
   *  tracker fade, the banner opacity, visibility. */
  void TickTurnHud();
  /** The own action was just chosen and sent (beginManeuver / attack / scheme): the tracker marks it before the answer. */
  void NoteActionChosen(const TCHAR* What);
  /** True while the portraits carry the trackers (the Slate tracker rows of DE-022 are then not drawn). */
  bool TurnHudTrackers() const { return OwnPortrait != nullptr; }
  FS08TurnHudLook TurnHudLook;
  FS09TurnCue TurnCue;
  FS09TrackerMarks TrackerMarks;
  FS09HeartWatch OwnHeart;
  FS09HeartWatch OpponentHeart;
  /** Run I (AB-7): the type of the own action last chosen (NoteActionChosen) - the DE slot of the local mark. */
  FName OwnChosenType;
  bool bTrackerResetPending = true;
  bool bTurnRingAtRest = false;
  FString TurnHudShownKey;
  TSharedPtr<class SBorder> TurnBanner;
  /** The bottom-left column of the two portraits (an obstacle of the hand panel and of the fighter plate). */
  TSharedPtr<class SVerticalBox> TurnPortraitColumn;
  /** Run E review: the right edge of the portrait column (slate units) while it is shown, else 0. */
  float HandObstacleRightSu() const;
  FString HandLayoutTraceKey;
  // ---- DE-024 (W-23; 02 SD-42, SD-43): the hand limit - the one-shot rule toast (UI-ACC-012) over the hand strip and
  // one discard picker for the limit and an effect's DISCARD_CARDS (S09/S09HandLimit.h, S08FlowGameModeHandLimit.cpp) ----
  /** The persistent rule toast (built once inside the hand panel, collapsed until shown; a hit-test target only over
   *  itself, never focusable - keys and board clicks stay with the game). */
  TSharedRef<SWidget> BuildHandLimitHint();
  /** An applied snapshot: the toast shows the first time in the match the own hand grows to the limit, closes at the
   *  end of that turn or GAME_OVER. */
  void FeedHandLimitHint(const FS08Snapshot& Snapshot);
  /** A click on the toast closes it for the rest of the match. */
  void DismissHandLimitHint();
  void ApplyHandLimitHintVisibility();
  FS09HandLimitHint HandLimitHint;
  bool bRuleHints = true;
  bool bRuleHintOffTraced = false;
  TSharedPtr<class SBox> HandHintBox;
  TSharedPtr<class STextBlock> HandHintText;
  // ---- DE-026 (W-18; 01 F-10; 02 SD-02, SD-26, SD-28 п. 4, SD-54): the hand lowered during a board pick and the
  // source-card slot (S09/S09CardSlot.h, S08FlowGameModeCardSlot.cpp) ----
  /** The slot at the top left, under the command panel (built once; hit-test invisible - a click on it is a click
   *  on the field, i.e. the skip of the opponent's scheme hold). */
  void BuildCardSlotWidgets(const TSharedRef<SConstraintCanvas>& Canvas);
  /** An applied snapshot (before the board sync): a new seq releases a held effect, a played card enters the slot;
   *  the opponent's scheme holds the fighters of FightersBefore and the cues of its seq. */
  void FeedCardSlot(const FS08Snapshot& Snapshot, const TArray<FS08BoardFighter>& FightersBefore);
  /** Every frame: the slot's times, the release of the held effect, the hand lowering, the widgets. */
  void TickCardSlot();
  /** A click / Space / Enter during the hold of the opponent's scheme starts its effect. True when the input is
   *  consumed (the hold hides my own choice it opened, or the skip happened in the opponent's turn). */
  bool TryCardSlotSkip();
  /** HandleCues: the cues of the held seq and of its continuations wait for the release (true = held). */
  bool HoldCardSlotCues(const TArray<FS08Cue>& Cues);
  /** HandleCues: the held moves released by this newer seq join its own cues (true, OutJoined = the set to play). */
  bool TakeCardSlotCarry(const TArray<FS08Cue>& Cues, TArray<FS08Cue>& OutJoined);
  /** The carried held moves play alone (the newer seq brought no cues, or other cues came first). */
  void FlushCardSlotCarry();
  /** The fighters as they stood before the held opponent's scheme (HUD view and board view). */
  void ApplyCardSlotHold(TArray<FS08BoardFighter>& View) const;
  /** The held effect starts: the board and the HUD go to the snapshot, the held cues play (bPlayCues) or are
   *  dropped. CarryToSeq >= 0: released inside the apply of that newer seq - the held moves wait for its cues and
   *  play joined with them (run E review: never dropped). */
  void OnCardSlotReleased(bool bPlayCues, const TCHAR* Why, int32 CarryToSeq = -1);
  void RebuildCardSlotWidget();
  /** The OS cursor is over a HUD panel (the lowered hand counts with its raised rectangle). False without a cursor. */
  bool CursorOverHud() const;
  TSharedPtr<class SBox> CardSlotBox;
  /** One -Bench view's camera: selection + zoom per the view name, traced 'BENCH view=...' (RunRenderBench case 2;
   *  also the live-tune shot). */
  void BenchSetupView(const FString& View, const FString& HeroId);
  /** RunRenderBench case 3: the camera within 1 % / 1 uu of its target. */
  bool BenchCameraSettled() const;
  // ENV-MAPS live tune (S08LiveTune.h, S08FlowGameModeLiveTune.cpp): -ArtLiveTune=<dir> with the -Bench flags turns the
  // bench into a file-protocol server after its fixture init. Null without the flag.
  TSharedPtr<struct FS08LiveTuneSession> LiveTune;
  /** Bench init: the session (journal marks) before the board build; called by RunRenderBench. */
  void LiveTuneBeforeBuild();
  void LiveTuneAfterBuild(float BenchWarmup, float BenchSettle, float BenchMeasure, float BenchFps, const FString& Fixture,
                          const FString& HeroId);
  void RunLiveTune();
  void LiveTuneHandleCommand(const FString& Path, int32 Seq);
  void LiveTuneReload(const struct FS08LiveCommand& Cmd, struct FS08LiveResult& Result);
  void LiveTuneStartShot();
  void LiveTuneShotTick();
  void LiveTuneFinishShot(bool bOk, const FString& Error);
  void LiveTuneSetClocks(float Target, const FString& View);
  void LiveTuneWriteDone(struct FS08LiveResult& Result);
  TSharedPtr<class FJsonObject> LiveTuneState() const;
  // Art Tuner M1 (S08ArtView.h, S08FlowGameModeArtView.cpp, docs/art-pipeline/ART-TUNER-PLAN.md): -ArtView=<map> = the -Bench
  // fixture init without a backend and without the view walk, a free camera and live fx. Null without the flag.
  TSharedPtr<struct FS08ArtViewSession> ArtView;
  void ArtViewBegin();
  void ArtViewAfterBuild(const FString& HeroId);
  void ArtViewTick(float DeltaSeconds);
  void ArtViewSetView(const FString& View);
  void ArtViewRefreshOverlay();
  /** -ArtTuner on the command line (the panel; S08ArtTuner.h). */
  bool ArtTunerEnabled() const;
  // HUD icon motion v3 (S08AnimatedIconWidget.h, S08FlowGameModeIconGallery.cpp, ICON-MOTION-PLAN.md):
  // -S08IconGallery = backend-less gallery of every icon looping its demo script; -S08IconGalleryShots=<dir>
  // with -S08IconGalleryTimes=<ms,ms,...> freezes the clock at each time and takes a UI shot, then exits.
  bool IconGalleryBegin();
  void IconGalleryTick(float DeltaSeconds);
  /** DE-023 review tooling (-S08IconGallery -S08IconGalleryPortraits): the two turn portraits over the gallery with
   *  sample data, replayed at the gallery clock (ring appear, a spent slot and the heart damage all start at 0).
   *  bFromBenchFixture (DE-028, -Bench -BenchTurnHud=<ms>): the names, HP and team colours of the bench fixture's two
   *  heroes instead of the sample, over the real board - the A/B sheet frames of the ring, the tracker and the heart. */
  void GalleryPortraitsBegin(bool bFromBenchFixture = false);
  void GalleryPortraitsAt(float TMs);
  bool bIconGallery = false;
  FString IconGalleryShotDir;
  TArray<float> IconGalleryTimes;
  int32 IconGalleryShot = 0;
  int32 IconGalleryWait = 0;
  bool bIconGalleryShotPending = false;
  int32 IconGalleryPerfLeft = -1;
  int32 IconGalleryPerfTotal = 0;
  TArray<float> IconGalleryGtMs;
  TArray<float> IconGalleryGtHiddenMs;
  // Art Tuner M2/M3 (S08ArtTuner.h, S08FlowGameModeArtTuner.cpp, S08ArtTunerPanel.cpp): the panel's model, apply, save and
  // the live-tune actions tune / tunerState / tunerSave / tunerReset / tunerPanel / artView. Null without -ArtTuner.
  TSharedPtr<struct FS08ArtTunerSession> ArtTuner;
  bool bArtTunerFlag = false;
  /** The profiles path of the last live-tune reload (the tuner's base; empty = the startup source). */
  FString ArtTunerProfilesPath;
  void ArtTunerTick();
  bool ArtTunerBegin();
  void ArtTunerEnd();
  bool ArtTunerRebase(const FString& ProfilesPath, TArray<FString>& OutWarnings);
  /** The one path of a value change (panel row, live-tune "tune", the saved file at start): registry row -> validated
   *  writes -> the model -> the profile parser; a refused document leaves the model unchanged. */
  bool ArtTunerSetValue(const FString& PointerOrId, const TSharedPtr<class FJsonValue>& Value, FString& OutError);
  /** Pushes the pending document onto the board (throttled unless bForce). */
  void ArtTunerApplyPending(bool bForce);
  bool ArtTunerSave(const FString& PathOverride, FString& OutPath, FString& OutError);
  /** One group (empty = all) back to the profile file's values. */
  void ArtTunerReset(const FString& GroupId);
  void ArtTunerSetPanelOpen(bool bOpen);
  /** One row back to the profile file's value (the panel's reset arrow). */
  void ArtTunerResetRow(const FString& RowId);
  TSharedPtr<class FJsonObject> ArtTunerState() const;
  void LiveTuneTuner(const struct FS08LiveCommand& Cmd, struct FS08LiveResult& Result);
  void LiveTuneArtView(const struct FS08LiveCommand& Cmd, struct FS08LiveResult& Result);
  void LiveTuneHotspot(const struct FS08LiveCommand& Cmd, struct FS08LiveResult& Result);
  void LiveTuneWeather(const struct FS08LiveCommand& Cmd, struct FS08LiveResult& Result);
  void LiveTuneStartAudioQa();
  void LiveTuneAudioQaTick();
  void LiveTuneFinishAudioQa(bool bOk, const FString& Error);
  // -S09HudProbe=<dir>: backend-less packaged probe - renders the fixture-04
  // HUD states and captures UI-inclusive shots + a Slate key-input check.
  bool bS09Probe = false;
  FString S09ProbeDir;
  int32 S09ProbeStep = 0;
  float S09ProbeNextAt = 0.0f;
  int32 S09KeyProbeSeen = 0;
  // Key-route split (P1): 1 = armed for the real Slate event path, 2 = armed
  // for the direct PlayerController::InputKey fallback, 0 = idle.
  int32 S09KeyRouteArmed = 0;
  int32 S09SlateKeySeen = 0;
  int32 S09DirectKeySeen = 0;
  int32 S09ProbePickCount = -1;
  FS08Snapshot S09ProbeSnapshot;
  TSet<FString> S09ProbePreviousIds;

  UPROPERTY()
  TObjectPtr<AS08BoardActor> BoardActor;

  UPROPERTY()
  TObjectPtr<ACameraActor> BoardCamera;

  FS08ArtHudRuntime ArtHud;
  // Keeps the exact-size combat icon textures alive while the brush uses them.
  UPROPERTY()
  TArray<TObjectPtr<UObject>> ArtHudAssets;
  // W4-C: the UMG art HUD widgets (plate, icon) hosted in HudCanvas slots.
  UPROPERTY()
  TArray<TObjectPtr<UUserWidget>> ArtHudWidgets;
  // -S08IconGallery: the gallery widget (null without the flag).
  UPROPERTY()
  TObjectPtr<class US08IconGalleryWidget> IconGallery;
  // DE-023: the persistent portraits (null without the art look).
  UPROPERTY()
  TObjectPtr<US08TurnPortraitWidget> OwnPortrait;
  UPROPERTY()
  TObjectPtr<US08TurnPortraitWidget> OpponentPortrait;
  UPROPERTY()
  TArray<TObjectPtr<US08TurnPortraitWidget>> GalleryPortraits;
  // Run I (AB-8): the marker-x-stamp of "no defense" in the combat panel - one persistent widget (RefreshHud rebuilds
  // the panel; the stamp plays its appear once per combat, NoDefenseStampKey).
  UPROPERTY()
  TObjectPtr<class US08AnimatedIconWidget> NoDefenseStamp;
  FString NoDefenseStampKey;
  // ---- VS-6 Z-2 FX base (S08/Fx/S08CueFxSpawner.h, the adapter in S08FlowGameModeFx.cpp) ----
  /** FX-03: the registry spawner (prewarm, spawn, grade) of the combat VFX base. */
  UPROPERTY()
  TObjectPtr<class US08CueFxSpawnerComponent> CueFxSpawner;
  /** FX-03: prewarm + the dispatcher's vfx / clip / sfx asset resolver + the profile grade; once per board. */
  void S08FxBoardReady();
  /** FX-06: the hover moved between figures (or left): the CUE-001 row + the rim of FX-05. */
  void S08FxHoverChanged(const FString& NewId, const FString& OldId);
  /** FX-17: CUE-009 defense played - the cream rim pulse on the defender (ВР-23). */
  void S08FxDefensePlayed(const FString& DefenderId);
  /** Z-2: -BenchFx=<mode> - a deterministic FX state for the bench views (the FX-02 placard; the rim / flash
   *  channel frames of FX-06/17/19 written straight to CPD, the curves stay in the unit tests and the demo). */
  void S08FxBenchStep(const FString& Spec);
  // ---- VS-6 F1 field FX (S08/Fx/S08FieldFx.h; the adapter in S08/Fx/S08FlowGameModeFx.cpp; state on MatchPresentation) ----
  /** FX-07 / FX-09 / FX-10: the CUE-002 / CUE-003 / CUE-004 row of a board release (the sound's decision). */
  void S08FxBoardInput(const FS09InputResult& Result, const FIntPoint& Cell, const FString& FighterId);
  /** FX-09: an attack target picked by a click (CUE-003 + the pulse in board.target). */
  void S08FxTargetConfirmed(const FString& TargetId);
  /** FX-13: the CUE-007 rows and the dust at the landing of every plan of a seq. */
  void S08FxMovePlans(const TArray<FS08MovePlan>& Plans);
  /** FX-16: CUE-008 declared - the chevrons from event + 150 ms. */
  void S08FxAttackDeclared(const FString& AttackerId, const FString& TargetId, int32 Seq);
  /** FX-16: a `CUE fx done id=CUE-008 ... cut=interrupt` line cuts the live chevrons. */
  void S08FxCueLines(const TArray<FString>& Lines);
  /** The due CUE-007 feeds, the dust and the delayed chevrons (once per frame, after the combat staging). */
  void S08FxTick();
  /** -BenchFx field modes (select / target / choice / pending* / pulse / lastpath / dust / chevrons); false when the
   *  mode is not one of them. Finish lands the accumulated plate view. */
  bool S08FxBenchField(const FString& Mode, const TArray<FString>& Parts);
  void S08FxBenchFieldFinish(bool bWarmupDone = false);
  // ---- VS-6 F2 combat FX of a figure (S08/Fx/S08CombatFx.h; state on MatchPresentation) ----
  /** FX-21 / FX-23: a hit of TargetId (the contact frame or an unstaged hit's own frame) - the star at C+70. */
  void S08FxHit(const FString& TargetId, int32 Seq, bool bStaged);
  /** FX-23 (ВР-FX05): damage 0 - the cream rim of the target, no flash, no star. */
  void S08FxBlock(const FString& TargetId, int32 Seq);
  /** FX-25: a FighterHealed cue - shown at the snapshot + 200 ms, or at the end of the staging of its seq. */
  void S08FxHealCue(const FString& FighterId, int32 Amount, int32 Seq);
  void S08FxCombatEnd(int32 Seq);
  /** FX-22: the number of the layout into the art HUD damage widget (life, reduced motion). */
  void S08FxShowNumber(class US08ArtDamageWidget& Widget, const FString& FighterId, int32 Amount, int32 Seq);
  void S08FxCombatTick();
  bool S08FxBenchCombat(const FString& Mode, const TArray<FString>& Parts);
  void S08FxBenchCombatFinish();
  /** The FX capture hook of FX-17 (-S08FxShots / -S08ExitShots): the defense rim frame at its peak. */
  void S08FxDefenseShot(const FString& DefenderId);
  // ---- VS-6 F3 death and ability FX (S08/Fx/S08AbilityFx.h, S09/S09AbilityStage.h; state on MatchPresentation) ----
  /** FX-28 / FX-30: the AbilityTriggered cues of an applied seq start the gaze staging (before the damage cues). */
  void S08FxAbilityCues(const TArray<FS08Cue>& Cues);
  /** FX-30: the gaze staging owns this damage cue (presented at its contact, not at the snapshot). */
  bool S08FxAbilityHoldsDamage(const FS08Cue& Cue) const;
  /** FX-28 / FX-32: the combat staging's FlipAttack with Arthur's boost - CUE-014 and NS_FX_ArthurArc at Weapon. */
  void S08FxAbilityOnCombatEvent(const FS09CombatStageEvent& Event);
  /** The gaze staging, the embers of the dissolving figures (FX-26 / FX-27), the bench systems; once per frame. */
  void S08FxAbilityTick();
  void RunAbilityEvents(const TArray<FS09AbilityStageEvent>& Events);
  bool S08FxBenchAbility(const FString& Mode, const TArray<FString>& Parts);
  void S08FxBenchAbilityFinish();
  /** -BenchFocusFighter=<id|KingArthur|Merlin|Medusa|Harpy>: the K2 views of the bench focus this fighter. */
  FString S08FxBenchFocus(const TCHAR* Cmd, const FString& HeroId) const;
  // ---- VS-6 F4 outcome and link post process (S08/Fx/S08CuePostProcess.h; the adapter in
  // S08/Fx/S08FlowGameModeOutcomeFx.cpp) ----
  UPROPERTY()
  TObjectPtr<class APostProcessVolume> CuePostFx;
  FS08CuePostProcessState CuePostState;
  FS08NetWatch NetWatch;
  int32 S08FxStaleSeq = MIN_int32;       // FX-36: shows of seq <= this are the missed ones (the last reconnect's R)
  bool bS08FxOutcomeNoneTraced = false;  // FX-34: the "outcome=none" line once per game over
  /** FX-34 grade start, FX-35 / FX-36 link edges, the component's settings; once per frame (from S08FxTick). */
  void S08FxOutcomeTick();
  /** FX-36 (D4): a snapshot applied while the link is lost is the recovered state - the reconnect of its seq runs
   *  before its cues (first line of HandleApplied). */
  void S08FxNetOnApplied(int32 Seq, bool bApply);
  /** D4 + FX-36: the dispatcher's reconnect, the stagings cut (cut=reconnect), the live systems deactivated, the queued
   *  FX of seq <= R dropped. */
  void S08FxReconnect(int32 RecoveredSeq, const TCHAR* Src);
  /** A show of Seq after the reconnect (seq <= R): traced "FX skip what=<what> seq=<n> reason=stale" - true = skip. */
  bool S08FxStale(int32 Seq, const TCHAR* What) const;
  /** -BenchFx=outcome,<w>[,victory|defeat] / desat,<w>: frozen weights of the bench views. */
  bool S08FxBenchOutcome(const FString& Mode, const TArray<FString>& Parts);
  // ---- VS-2 HB-06: the UMG HUD root, its layout / FIELD and the H2 layout fixes of the Slate blocks
  // (S08FlowGameModeUmHud.cpp; rollback -S08SlateHud[=<blocks>]) ----
  void BuildUmHud();
  void UpdateUmHudField(const FVector& CameraLocation, const FRotator& CameraRotation, float HFovDeg);
  void RefreshUmHudLayout();
  void HandleUmHudScaleChanged(const struct FUmHudScaleState& State);
  void HandleUmHudEndPlay();
  void WriteUmHudShotLines();
  void TickUmHud();
  void UmHudDeckPanelLayering(float DeckAlpha);
  bool UmHudBlockOnSlate(const TCHAR* Key) const;
  /** The bars around the constrained camera rectangle (su): the legacy Slate HUD canvas keeps inside them too. */
  FMargin UmHudInsetSu() const;
  TSharedRef<SWidget> UmHudWrapEdge(const TSharedRef<SWidget>& Edge, bool bLeft);
  float UmHudHandLowerCap(float OffsetSu) const;
  FMargin UmHudToastOffset() const;
  void UmGalleryBegin(int32 SizePx);
  /** VS-3: the gallery clock reaches the card sheets (-S08IconGalleryCards). */
  void UmGalleryAt(float TMs);
  // VS-2 HB-14...HB-16: TOP + CONN, STATUS and the banner (S08/UI/UmHudTop, UmHudStatusLine, UmHudBanner)
  void BuildUmTopStrip();
  void TickUmTopStrip();
  /** HB-50 (2026-10-16): the turn strip model from the tracker, the combat, the drafts, pendingManeuver, choices and the
   *  discard (S09TurnStrip::Build). */
  void TickUmTurnStrip();
  /** The UMG STATUS took the line (false: -S08SlateHud=status, the Slate text in the hand panel stays). */
  bool ApplyUmHudStatus(const FS09TurnStatusInput& In);
  void HandleUmTopPress(const TCHAR* What);
  // VS-2 HB-18...HB-21: PANEL-LOC, PANEL-OPP, OPP-HAND (S08/UI/UmHudPanels.h)
  void BuildUmPanels();
  void TickUmPanels();
  /** The right edge of PANEL-LOC (su) for the hand obstacle; -1 when the panels are on the Slate path. */
  float UmHudPanelLocRightSu() const;
  // VS-3 HB-24 / HB-25: HAND (S08/UI/UmHudHand.h; rollback -S08SlateHud=hand)
  void BuildUmHand();
  /** Feeds the UMG hand from the applied snapshot and the command state; false = the Slate chips draw the hand. */
  bool RefreshUmHand();
  bool UmHandOnUmg() const;
  void HandleUmHandPress(const FS09HudPressOutcome& Outcome, const FString& InstanceId);
  void HandleUmHandPlay(const FString& InstanceId);
  void HandleUmHandInspect(const FString& InstanceId);
  /** The pointer (viewport px) is over the UMG hand (its resting rows, raised): the SD-26 lowering waits. */
  bool UmHudCursorOverHand(float X, float Y) const;
  // VS-3 HB-27 / HB-28 / HB-47: DECKS and the deck panel (S08/UI/UmHudDeckBlocks.h, UmHudDecks.h, UmHudDeckPanel.h; rollback
  // -S08SlateHud=decks|deckpanel)
  void BuildUmDecks();
  /** Feeds the chips and the visible panel (the applied snapshot, the deck lists, the side, the filter). */
  void RefreshUmDecks();
  /** The UMG panel's opacity and skeleton each frame; false = the Slate panel draws (TickDeckPanel goes on). */
  bool TickUmDeckPanel(float Alpha);
  bool UmDeckPanelOnUmg() const;
  /** D and the discard chip: the panel on «Ваша» with «Только сброс» (the Slate discard browser merged into it). */
  void OpenUmDeckDiscard(const TCHAR* Why);
  void HandleUmDeckRowInspect(const FString& CardId);
  bool UmHudCursorOverDeckPanel(float X, float Y) const;
  // VS-3 HB-30...HB-33: the combat edges and centre (S08/UI/UmHudCombatBlocks.h; rollback -S08SlateHud=combat |
  // combatcenter); fed every frame (the staging's clock, the 4 Hz timer runs in the edge)
  void BuildUmCombat();
  void RefreshUmCombat();
  /** The UMG edges draw the combat (the Slate edge panels stay empty). */
  bool UmCombatOnUmg() const;
  /** The UMG centre draws the score and the outcome (the Slate outcome box stays empty). */
  bool UmCombatCenterOnUmg() const;
  /** The UMG edge draws the defense window now and no gate layer asks for the Slate block (-S09Markers). */
  bool UmCombatOwnsDefenseWindow() const;
  // VS-4 HB-35 / HB-37 (S08/UI/UmHudPending.h, UmHudSourceSlot.h; rollback -S08SlateHud=pending | slot): the deferred
  // choice at CENTER and the source card at SLOT
  void BuildUmPending();
  /** Feeds UUmHudPending (RefreshHud and a cheap per-frame key: staging, slot hold, command in flight). */
  void RefreshUmPending();
  /** The UMG block draws the deferred choices: the Slate command panel gives up its pending / discard / ability / wait
   *  blocks and the lines of the attack draft and the resolve window (not under -S09Markers, ВР-VS4-02). */
  bool UmPendingOwnsCommandPanel() const;
  /** Esc with an own choice open: «Назад» or why.choice.required (true = answered). */
  bool UmPendingEscape();
  /** The source of the open own head as the UI names it ('' unknown) - STATUS «Сделайте выбор: {choice}». */
  FString UmPendingSourceName() const;
  bool UmSlotOnUmg() const;
  /** Every frame from TickCardSlot: FS09SourceSlot -> UUmHudSourceSlot. */
  void TickUmSourceSlot();
  // VS-4 HB-39...HB-41 (S08/UI/UmHudFeedBlocks.h; rollback -S08SlateHud=log | toast | sub): the log, the toasts, the
  // subtitle - the hooks of the feed, the toast producers, the VO line, the board refusal
  void BuildUmFeed();
  void TickUmFeed();
  /** A revealed trail's line (TickOpponentView, after FS09EventFeed took it). */
  void UmHudLogTrail(const struct FS09LastMovement& Trail, const FString& CardName, const TArray<FString>& YourFighters);
  /** 2026-10-15 playtest: one journal row per closed combat («Король Артур → Медуза: урон 6», ms.log.attack). */
  void UmHudLogCombat(const FString& AttackerId, const FString& AttackerOwnerId, const FString& TargetId, int32 Damage,
                      int32 Seq, const FString& AttackCardName = FString(), const FString& AttackCardId = FString(),
                      int32 AttackVal = -1, int32 DefenseVal = -1);
  /** 2026-10-21 playtest F5c: the journal line of an area effect (lastEffect) - «Беспокойные духи: Гарпия 1 — урон 2». */
  void UmHudLogEffect(const struct FS09LastEffect& Area);
  /** ShowReason: the UMG toast of a keyed message (CUE-004 refusals, the skipped effect, ...). */
  void UmHudToastReason(const FS09Reason& Reason, float Seconds);
  /** RefreshUi: what the Slate toast line still shows - all of it with -S08SlateHud=toast, the non-keyed developer
   *  strings under -S09Markers, nothing in the default view (the keyed ones are UMG toasts). */
  FString UmHudSlateToast(const FString& Shown) const;
  /** OfferVoLine: the UMG capsule shows the line (true: the Slate SubtitleBox stays collapsed). */
  bool UmHudShowSubtitle(const FString& SpeakerName, const FString& Line, int64 DurationMs);
  void UmHudHideSubtitle();
  /** ApplyHandLimitHintVisibility: the hand-limit rule as a sticky warning toast (true: the Slate hint stays collapsed). */
  bool UmHudSyncHandLimit();
  /** A refused space (ShowIllegalCell): badge-refuse over it for 350 ms. */
  void UmHudRefuseCell(int32 CellX, int32 CellY);
  /** A refused HUD press (HandleHudPressOutcome): badge-refuse next to the button for 350 ms. */
  void UmHudRefusePress(FName PressedId);
  /** The open class S log list or a sticky toast's cross under the cursor (CursorOverHud). */
  bool UmHudCursorOverFeed(float X, float Y) const;
  // VS-4 HB-43 (S08/UI/UmHudActions.h; rollback -S08SlateHud=actions): ACTIONS - the four disc buttons; a click is the
  // key's command (DE-015: PressUmActionKey, the same path as M / A / G / E); UI-ACC-017 key hints (HUD-KEYHINTS)
  void BuildUmActions();
  /** Feeds UUmHudActions from the applied snapshot and the command state (RefreshHud and a cheap per-frame key). */
  void RefreshUmActions();
  bool UmActionsOnUmg() const;
  /** The command of a key: 0 M (maneuver), 1 A (attack draft toggle), 2 G (scheme; closes a local attack draft first,
   *  ВР-VS4-41), 3 E (end turn). The keys and the UMG cells call it. */
  void PressUmActionKey(int32 Key);
  /** Run B G-LIVE flag step 'hudendturn' on the UMG cell: a press and a release through UUmButton's handlers; false
   *  without the UMG block (the Slate element then). */
  bool PressUmEndTurnForFlag();
  /** UI-ACC-017 of this run (US08UserSettings::KeyHintsNow), traced 'HUD-KEYHINTS mode= shown=' on a change. */
  bool UmKeyHintsNow();
  /** VS-4 FX-38 (S08/UI/UmZoneBadges.h; rollback -S08SlateHud=zone): the zone icons of the hovered space, every frame. */
  void TickUmZoneBadges();
  // VS-4 V4 (H13) SC-21...SC-23 / CP-22: the UMG INSPECT modal (UI/UmScreenInspect.h; rollback -S08SlateHud=inspect)
  void BuildUmInspect();
  void TickUmInspect();
  bool UmInspectOnUmg() const;
  bool UmInspectShown() const;
  /** The open modal owns the keys; a right click on the slot card and the key I open it. True = input consumed. */
  bool UmInspectOwnsInput();
  struct FUmInspectContext UmInspectContextNow() const;
  void NoteUmInspectSource(uint8 Source);
  void OpenUmInspectDeck(bool bOwnSide);
  void HandleUmLogInspect(const FString& CardId);
  // VS-4 CP-21: the G-CUE lines of the played-card flash (CUE-006 subject=card)
  void UmNoteCardFlashes(const TArray<float>& Flashes, int32 Seq);
  void TickUmCardFlashCue();
  // VS-4 V4 evidence (opt-in -S08InspectShots): the H13 states and the HB-47 skeleton in a live match
  void NoteUmInspectShotsTurn(bool bOwn, bool bInitial, bool bGameOver);
  void TickUmInspectShots();
  /** VS-3 SC-01 (ВР-SC14): -S08ScreenShots - one evidence frame per new UI-SCR-* id + state (<UI-ID>-<state>.png). */
  void TickUmScreenShots();
  // VS-2 exit frames (opt-in -S08ExitShots): own / opponent turn start + 0.5 s and + 3 s
  void NoteUmExitShotsTurn(bool bOwn, bool bInitial, bool bGameOver);
  /** ВР-VS2-77: the late SHOT lines of the VS-2 blocks first shown in the shot frame. */
  void WriteUmHudLateLines();
  void TickUmExitShots();
  // VS-3 exit frames (opt-in -S08ExitShots, 05 §3 VS-3 sets A and C): the hover, the hand of 3 / 7 / 9, the attack
  // selected, the defense window on both clients, the reveal, the stamp; the auto attack / defense hold for their frames
  bool UmExitShotsOn();
  void TickUmExitShotsVs3();
  bool HoldUmExitAttack();
  void ResumeUmExitAttack();
  bool HoldUmExitDefense();
  // VS-4 exit frames (opt-in -S08ExitShots, HB-49 sets D and the VS-2 leftovers): the own pending head collapsed, the
  // software cursor over a hand card and a button (HB-12), the link states syncing / lost (HB-14), the turn banner
  // under the combat centre
  void TickUmExitShotsVs4();
  bool HoldUmExitPending();
  // VS-3 HUD budget (opt-in -S08HudPerf, HUD-RULES П8, UI/UmHudPerf.h): the UMG root collapsed / shown in blocks
  void TickUmHudPerf();
  void FinishUmHudPerf(const TCHAR* Why);
  // VS-5 E4 (VS-4 «Открыто» пп. 2, 3, 5; S08FlowGameModeUmHudVs5.cpp): the Slate command panel / reconnect line give
  // their block to UMG by default (Block: draft | scheme | resolve | reconnect; -S09Markers / -S08SlateHud keep them);
  // the drawn UMG blocks in px (TickUmFeed) - the world tags and the plate keep out of them
  bool UmHudOwnsSlateBlock(const TCHAR* Block) const;
  TArray<FS08ScreenRect> UmHudBlocksPx;
  UPROPERTY()
  TObjectPtr<class UUmHudRoot> UmHudRoot;
  UPROPERTY()
  TObjectPtr<UUserWidget> UmGallery;
  TSharedPtr<struct FUmHudRuntime> UmHud;
  // VS-7 S1 (S08FlowGameModeUmScreens.cpp): the menu backdrop SC-02 (Marmoreal K1 without figures under BOOT...ROOM) and
  // the BOOT / LOGIN screens SC-03...SC-07 in the root's Screens; rollback -S08SlateHud=menubg|boot|login
  void BuildUmFlowScreens();
  void TickUmFlowScreens();
  /** A UMG route screen covers the legacy Slate flow panel (it hides; F10 still forces it). */
  bool UmFlowScreensCoverLegacy() const;
  /** A login / a resume in flight: the busy cursor (HB-12). */
  bool UmFlowScreensBusy() const;
  /** The first match snapshot: the menu's Marmoreal board when the match is on it (no second copy), else null (the
   *  menu board goes, the match board spawns: Sarpedon swaps under the loading). */
  AS08BoardActor* UmMenuBackdropHandOver(const FString& RoomBoardId);
  void HandleUmFlowLoginError(const FS08GraphQLError& Error);
  TSharedPtr<struct FUmFlowScreensRuntime> UmFlowScreens;
  // VS-7 S2 (S08FlowGameModeUmLobby.cpp): LOBBY SC-08...SC-13 in the root's Screens; rollback -S08SlateHud=lobby
  void BuildUmLobby();
  /** The route wants LOBBY: logged in without a room (the BOOT pass done) or back in the lobby; never -S08Auto. */
  bool UmLobbyWanted(bool bPassDone) const;
  class UUmScreenLobby* GetUmLobby() const;
  void TickUmLobby(bool bShowing);
  void HandleUmLobbyFlowError(const FS08GraphQLError& Error);
  TSharedPtr<struct FUmLobbyRuntime> UmLobby;
  // VS-7 S3 (S08FlowGameModeUmRoom.cpp): ROOM SC-14...SC-18 and the match loading SC-19 / SC-20 in the root's Screens;
  // rollback -S08SlateHud=room | loading
  void BuildUmRoom();
  /** The route: "room" (the stage Room; the countdown / «Партия начинается…» after the start), "loading" (Started until
   *  the first snapshot's scene is up) or ""; never -S08Auto. Steps the countdown. */
  FString UmRoomRoute();
  class UUmScreenRoom* GetUmRoom() const;
  class UUmScreenLoading* GetUmLoading() const;
  bool UmRoomBusy() const;
  void ApplyUmRoomCanvas(const FVector2D& CanvasSu, bool bClassS, float PxPerSu);
  void TickUmRoom(bool bShowing);
  void TickUmLoading(bool bShowing);
  void TickUmRoomDrive();
  void OpenUmRoomLeave();
  void OpenUmRoomDeck();
  void HandleUmRoomFlowError(const FS08GraphQLError& Error);
  TSharedPtr<struct FUmRoomRuntime> UmRoomRt;
  // VS-7 S4 (S08FlowGameModeUmPause.cpp): PAUSE and the settings SC-24...SC-30 in the root's Modals; rollback -S08SlateHud=pause
  void BuildUmPause();
  /** PAUSE over the current route (GAME / LOBBY / ROOM); false without the UMG PAUSE or on another route. */
  bool OpenUmPause(const TCHAR* Why);
  void CloseUmPause(const TCHAR* Why);
  bool UmPauseShown() const;
  /** The open PAUSE owns the keyboard and the board (and the Esc that closed it this frame). */
  bool UmPauseOwnsInput();
  /** Every frame from TickUmFlowScreens (Route = the shown route screen, "" = GAME): Esc, the model, the gate, the frames. */
  void TickUmPause(const FString& Route);
  void ApplyUmPauseSetting(FName Key, const FString& Value);
  TSharedPtr<struct FUmPauseRuntime> UmPauseRt;
  // Developer / QA Match Lab (S08FlowGameModeUmQa.cpp): non-Shipping deterministic hand-refill overlay (F9)
  void BuildUmQaMenu();
  void OpenUmQaMenu(const TCHAR* Why);
  void CloseUmQaMenu(const TCHAR* Why);
  void ToggleUmQaMenu(const TCHAR* Why);
  bool UmQaMenuShown() const;
  void TickUmQaMenu(const FString& Route);
  TSharedPtr<struct FUmQaRuntime> UmQaRt;
  // VS-7 S5 (S08FlowGameModeUmEnd.cpp): RECONNECT SC-31...SC-33 (the root's Reconnect slot), GAMEOVER SC-34...SC-37 and
  // ABORTED SC-38 (Modals); rollback -S08SlateHud=reconnect | gameover | aborted
  void TickUmEndScreens();
  /** The RECONNECT overlay is up: no board click, Esc swallowed. */
  bool UmEndOwnsInput() const;
  bool UmGameOverOnUmg() const;
  bool UmAbortedOnUmg() const;
  /** «Сыграть ещё» runs, or the session expired in a match before «Ко входу»: no LOBBY / ROOM / LOGIN route yet. */
  bool UmEndHoldsRoute() const;
  /** -S08EndDrive (review tooling) drives the result screen: the -S09Flow result tail waits. */
  bool UmEndDriveOwnsResult() const;
  /** The live HUD layout (FIELD; null before the first layout). */
  const struct FUmHudLayout* UmHudLayoutNow() const;
  TSharedPtr<struct FUmEndRuntime> UmEndRt;

  FString SelectedFighterId;
  TSet<uint64> ReachableCells;
  FString Toast;
  float ToastUntil = 0.0f;
  float IllegalUntil = 0.0f;
  bool bCommandSlowShown = false; // MS-E-89: the 3 s why.syncing banner of the open command
  // DE-014: press arbitration of the Slate HUD by element id (survives RefreshHud).
  TSharedPtr<FS09HudPressArbiter> HudPress = MakeShared<FS09HudPressArbiter>();
  // DE-015: the TURN-INPUT trace pair - own-turn input open from the applied snapshot (SD-47).
  FS09TurnInputWatch TurnInputWatch;
  bool bLegacyQuickMove = false;      // -S08LegacyQuickMove: TASK-022 two-click move (MS-R-32)
  bool bAutoManeuverAwaitDraft = false; // -S08Maneuver: confirm once the draft opens (MS-R-62)
  FString AutoManeuverPlan;             // -S08ManeuverPlan=<plan>: run on the opened draft first (M1)
  bool bAutoManeuverNoStepTraced = false; // M1: "no free hero step" traced once
  // Run B G-LIVE (opt-in evidence): -S08ManeuverDraftHold=<s> keeps the opened draft (MS-S-06, the V-17 rings of
  // DE-017) s seconds before the plan / confirm; -S08ManeuverDraftShot=<abs png> takes the frame of it.
  float AutoManeuverDraftHold = 0.0f;
  FString AutoManeuverDraftShot;
  float AutoDraftOpenAt = -1.0f;
  bool bAutoDraftShotTaken = false;
  // Run B G-LIVE: the live element of each HUD id (MakeHudPress), for the flag step 'hudendturn' (DE-014).
  TMap<FName, TWeakPtr<SS09HudPress>> HudPressWidgets;
  FString TracedToast;             // the last toast written to the trace (MS-AT-18)
  int32 ManeuverTargetX = -1;
  int32 ManeuverTargetY = -1;
  bool bAwaitManeuverFinish = false; // begin leg sent, waiting for pending id
  int32 ManeuverStartSeq = 0;
  float ShotAtElapsed = -1.0f;

  float PollAccumulator = 0.0f;
  float Elapsed = 0.0f;
  bool bAuto = false;
  bool bAutoCreate = false;
  bool bAutoManeuver = false;
  bool bShotTaken = false;
  FS08ShotQueue EvidenceShotQueue; // I-03: one FScreenshotRequest per frame, FIFO
  bool bAutoManeuverDone = false;
  bool bSawCue = false; // joiner evidence shot trigger: an authoritative event arrived
  FString AutoEmail, AutoPassword, AutoCode, AutoHeroId, AutoShotPath;
  FString AutoCreateMode = TEXT("ONE_V_ONE"); // -S08Mode=VS_AI drives the auto create
  float AutoExitAfter = 0.0f;
  float AutoDropWsAfter = 0.0f; // >0: drop the live WS at this elapsed time
  bool bWsDroppedForTest = false;
  float AutoManeuverAfter = 0.0f; // >0: hold the auto maneuver until this elapsed time
  float ArtPreviewShotAfter = -1.0f; // optional live-board still when movement is blocked
  float ArtPreviewFocusZoom = 0.0f; // opt-in K2 probe: overview distance / zoom
  bool bArtPreviewSelectOwnHero = false;
  bool bArtPreviewDidSelectOwnHero = false;
  int32 AutoStep = 0;
};
