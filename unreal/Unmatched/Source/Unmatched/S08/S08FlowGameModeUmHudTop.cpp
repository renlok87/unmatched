// VS-2 HB-14...HB-16 (S08/UI/UmTopStrip.h) and HB-50 (S08/UI/UmHudTurnStrip.h): TOP + CONN, STATUS, turn banner, and
// turn stage strip on the game-mode side.
#include "S08FlowGameMode.h"

#include "S08Contracts.h"
#include "S08FlowGameModeUmHudInternal.h"
#include "S08TraceLog.h"
#include "UI/UmGameHud.h"
#include "UI/UmHudRoot.h"
#include "UI/UmHudTurnStrip.h"
#include "UI/UmTopStrip.h"
#include "HAL/PlatformTime.h"

void AS08FlowGameMode::BuildUmTopStrip() {
  UUmGameHud* Game = UmHudRoot ? UmHudRoot->GetGameHud() : nullptr;
  if (!UmHud.IsValid() || !Game) return;
  TWeakObjectPtr<AS08FlowGameMode> WeakThis(this);
  const TArray<FString> Lines = UmHud->TopStrip.Build(
      *Game, UmHud->Blocks, HudPress, [WeakThis](const FS09HudPressOutcome& Outcome, const TCHAR* What) {
        AS08FlowGameMode* Self = WeakThis.Get();
        const FString Which(What);
        if (Self) Self->HandleHudPressOutcome(Outcome, TFunction<FS09Reason()>(), [WeakThis, Which]() {
          if (AS08FlowGameMode* S = WeakThis.Get()) S->HandleUmTopPress(*Which);
        });
      });
  ArtHud.PendingTrace.Append(Lines);
}

void AS08FlowGameMode::TickUmTurnStrip() {
  if (!UmHud.IsValid() || !UmHud->TopStrip.GetTurnStrip()) return;
  FS09TurnStripInput In;
  In.bShow = Hud.bValid && !Hud.bGameOver && !IsResultScreenShown();
  In.bOwnTurn = Hud.bViewerTurn;
  const FS09ActionTracker::FSlots Side = Hud.bViewerTurn ? ActionTracker.Own() : ActionTracker.Opponent();
  In.Slots = FMath::Max(1, Side.Slots);
  for (int32 I = 0; I < Side.Spent; ++I) In.Spent.Add(ActionTracker.SpentType(I));
  const FS09PlayerPanel* Active = Hud.bViewerTurn ? Hud.ViewerPanel() : Hud.OpponentPanel();
  const int32 Limit = Active && Active->HandMaxSize > 0 ? Active->HandMaxSize : 7;
  In.bOverLimit = Active && Active->HandCount > Limit;
  In.bDiscardNow = Hud.bHasPendingDiscard && Hud.PendingDiscard.Count > 0;
  const FS09TurnStatusInput Status = BuildTurnStatusInput();
  const bool bChoice = CommandUi.Mode == ES09CommandMode::PendingChoice || Status.bOpponentChoice;
  const bool bCombat = CommandUi.Combat.bPresent && Hud.Phase.StartsWith(TEXT("COMBAT"));
  const FName Attack(TEXT("attack"));
  auto Run = [&In](FName Type, ES09StripStep Step, bool bSpent) {
    In.Current = Type;
    In.Step = Step;
    In.bStepSpent = bSpent;
  };
  if (bCombat && Hud.Phase == TEXT("COMBAT")) {
    Run(Attack, ES09StripStep::AttackDefense, true);
    In.bMyStep = !Hud.bViewerTurn && CommandUi.Mode == ES09CommandMode::CombatDefense;
  } else if (bCombat) {
    Run(Attack, ES09StripStep::AttackReveal, true);
  } else if (MatchPresentation->CombatStage.IsActive()) {
    Run(Attack, MatchPresentation->CombatStage.ShowsOutcome(NowMs()) ? ES09StripStep::AttackResult : ES09StripStep::AttackReveal, true);
  } else if (CommandUi.Mode == ES09CommandMode::AttackDraft) {
    Run(Attack, ES09StripStep::AttackDeclare, false);
  } else if (CommandUi.Mode == ES09CommandMode::SchemeChoice) {
    Run(FName(TEXT("scheme")), ES09StripStep::SchemePlay, false);
  } else if (Flow.IsValid() && !FS08Contracts::PendingManeuverId(Flow->GetAppliedSnapshot()).IsEmpty()) {
    Run(FName(TEXT("maneuver")), ES09StripStep::ManeuverMove, true);
  } else if (bChoice && In.Spent.Num() > 0 && !In.Spent.Last().IsNone()) {
    // a deferred choice of the last action (an after-combat effect, the scheme's effect, a maneuver's PLACE)
    const FName Last = In.Spent.Last();
    Run(Last,
        Last == Attack                ? ES09StripStep::AttackResult
        : Last == TEXT("scheme")      ? ES09StripStep::SchemeEffect
                                      : ES09StripStep::ManeuverMove,
        true);
  }
  In.bChoice = bChoice;
  UmHud->TopStrip.ApplyTurnStrip(S09TurnStrip::Build(In));
}

void AS08FlowGameMode::TickUmTopStrip() {
  FUmTopStripTick T;
  // with the live match HUD, like the portraits; the result screen takes the whole picture
  T.bShow = Hud.bValid && !IsResultScreenShown();
  T.TurnCount = Hud.TurnCount;
  const bool bStarted = Flow.IsValid() && Flow->GetStage() == ES08Stage::Started;
  T.bStreamReady = !bStarted || Flow->IsStreamReady();
  T.bStarted = bStarted;  // VS-5 E4: wasReady latches in the match only (the start is syncing, not lost)
  T.bManeuverSlow = bStarted && Flow->IsCommandSlow();
  T.bInFlight = HudBusyReason().IsSet();
  T.bRecovering = bStarted && Flow->IsAwaitingStateRecovery();
  T.NowSeconds = FPlatformTime::Seconds();
  T.Cue = &TurnCue;
  T.CueNowMs = static_cast<double>(NowMs());
  const FString ConnLine = UmHud->TopStrip.Tick(T);
  if (!ConnLine.IsEmpty() && bStarted) FS08Trace::Write(FString::Printf(TEXT("%s seq=%d"), *ConnLine, Hud.SequenceNumber));
}

bool AS08FlowGameMode::ApplyUmHudStatus(const FS09TurnStatusInput& In) {
  return UmHud.IsValid() && !UmHudBlockOnSlate(TEXT("status")) && UmHud->TopStrip.ApplyStatus(In);
}

void AS08FlowGameMode::HandleUmTopPress(const TCHAR* What) {
  // ВР-VS2-44: «≡» is Esc without a selection -> PAUSE (SC-24, step H16; until that screen exists the press is answered,
  // CUE-003 in HandleHudPressOutcome, and traced); «Журнал» toggles the LOG list of class S (VS-4 HB-39)
  const bool bLog = FCString::Strcmp(What, TEXT("log")) == 0;
  if (bLog && UmHud.IsValid() && UmHud->Feed.LogOnUmg()) {
    UmHud->Feed.SetLogOpen(!UmHud->Feed.IsLogOpen());
    FS08Trace::Write(FString::Printf(TEXT("HUD-TOP press=log target=UI-HUD-LOG open=%d"), UmHud->Feed.IsLogOpen() ? 1 : 0));
    return;
  }
  if (!bLog && OpenUmPause(TEXT("top"))) {  // VS-7 S4 SC-24
    FS08Trace::Write(TEXT("HUD-TOP press=menu target=UI-SCR-PAUSE"));
    return;
  }
  FS08Trace::Write(FString::Printf(TEXT("HUD-TOP press=%s target=%s pending=1"), What, bLog ? TEXT("UI-HUD-LOG") : TEXT("UI-SCR-PAUSE")));
}
