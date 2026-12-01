// Opt-in UMG HUD evidence capture and performance budget harnesses:
//   - VS-2 / VS-3 / VS-4 exit frames (-S08ExitShots, 05-production-plan §3)
//   - VS-3 HUD budget meter (-S08HudPerf, HUD-RULES П8, UI/UmHudPerf.h)
//   - VS-3 SC-01 per-screen-state frames (-S08ScreenShots, non-Shipping only)
//   - VS-4 V4 inspector & HB-47 skeleton frames (-S08InspectShots, invoked only in non-Shipping)
#include "S08FlowGameMode.h"

#include "S08FlowGameModeUmHudInternal.h"
#include "S08TraceLog.h"
#include "UI/UmConnectionBadge.h"
#include "UI/UmGameHud.h"
#include "UI/UmHudActions.h"
#include "UI/UmHudBanner.h"
#include "UI/UmHudCombatCenter.h"
#include "UI/UmHudCombatEdge.h"
#include "UI/UmHudDeckPanel.h"
#include "UI/UmHudHand.h"
#include "UI/UmHudPending.h"
#include "UI/UmHudRoot.h"
#include "UI/UmScreenBase.h"
#include "UI/UmScreenInspect.h"
#include "DynamicRHI.h"
#include "RenderTimer.h"
#include "Engine/World.h"
#include "Framework/Application/SlateApplication.h"
#include "Framework/Application/SlateUser.h"
#include "GameFramework/PlayerController.h"
#include "HAL/PlatformTime.h"
#include "Input/Events.h"
#include "InputCoreTypes.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"

namespace S08UmHudShots {
const TCHAR* ExitEdgeState(const UUmHudCombatEdge* E) {
  return E && E->GetModel().bShow ? UmHudCombatEdge::StateName(E->GetModel().State) : TEXT("-");
}

/** Moves Slate's cursor user to the centre of W (absolute desktop space) as a synthetic pointer move. */
bool ExitPointAt(const UWidget* W, FVector2D& OutAbs) {
  if (!W || !FSlateApplication::IsInitialized()) return false;
  const TSharedPtr<SWidget> Slate = W->GetCachedWidget();
  if (!Slate.IsValid() || Slate->GetCachedGeometry().GetLocalSize().IsNearlyZero()) return false;
  const FGeometry& Geo = Slate->GetCachedGeometry();
  OutAbs = FVector2D(Geo.GetAbsolutePositionAtCoordinates(FVector2f(0.5f, 0.5f)));
  FSlateApplication& App = FSlateApplication::Get();
  const TSharedPtr<FSlateUser> User = App.GetCursorUser();
  if (!User.IsValid()) return false;
  const FVector2D Last = FVector2D(User->GetCursorPosition());
  User->SetCursorPosition(OutAbs);
  App.ProcessMouseMoveEvent(FPointerEvent(App.GetUserIndexForMouse(), FSlateApplication::CursorPointerIndex,
                                          FVector2f(OutAbs), FVector2f(Last), TSet<FKey>(), EKeys::Invalid, 0.0f,
                                          FModifierKeysState()),
                            false);
  App.QueryCursor();
  return true;
}
}  // namespace S08UmHudShots

// ------------------------------------------------------------------------------------------------ VS-2 exit frames

bool AS08FlowGameMode::UmExitShotsOn() {
  if (!UmHud.IsValid() || !bAutoS09 || S09ShotDir.IsEmpty()) return false;
  FUmHudRuntime& R = *UmHud;
  if (R.ExitShots < 0) R.ExitShots = FParse::Param(FCommandLine::Get(), TEXT("S08ExitShots")) ? 1 : 0;
  return R.ExitShots == 1;
}

void AS08FlowGameMode::NoteUmExitShotsTurn(bool bOwn, bool bInitial, bool bGameOver) {
  NoteUmInspectShotsTurn(bOwn, bInitial, bGameOver);  // VS-4 V4 evidence (-S08InspectShots)
  if (bInitial || bGameOver || !UmExitShotsOn()) return;
  FUmHudRuntime& R = *UmHud;
  // VS-4 HB-12 cursor frames: the first own turn after the hover frame, its auto plan held 4.5 s for them
  if (bOwn && R.bExitHoverDone && R.ExitCursorStep == 0 && R.ExitCursorTurnAt < 0.0f) {
    R.ExitCursorTurnAt = Elapsed;
    S09SchemeQuietUntil = FMath::Max(S09SchemeQuietUntil, Elapsed + 4.5f);
    FS08Trace::Write(FString::Printf(TEXT("EXITSHOT cursor turn seq=%d at=%.2f hold=4.5"),
                                     Flow.IsValid() ? Flow->GetAppliedSnapshot().SequenceNumber : -1, Elapsed));
  }
  float& At = bOwn ? R.ExitOwnAt : R.ExitOppAt;
  // VS-3 set A hover (ВР-VS3-73): tried at the first own turn + 3.4 s; a turn whose start still shows the last combat
  // (or a choice) passes it on to the next own turn, which holds its auto plan 2.6 s for it
  if (bOwn && !R.bExitHoverDone && R.ExitHoverAt < 0.0f) {
    R.HoverTurnAt = Elapsed;
    R.HoverDelay = At >= 0.0f ? 1.0f : 3.4f;
    if (At >= 0.0f) {
      S09SchemeQuietUntil = FMath::Max(S09SchemeQuietUntil, Elapsed + 2.6f);
      FS08Trace::Write(FString::Printf(TEXT("EXITSHOT hover turn seq=%d at=%.2f hold=2.6"),
                                       Flow.IsValid() ? Flow->GetAppliedSnapshot().SequenceNumber : -1, Elapsed));
    }
  }
  if (At >= 0.0f) return;  // only the first turn of each side
  At = Elapsed;
  // the own turn stays at rest past its + 3 s frame and the VS-3 hover frame (+ 3.4 s hover, + 3.9 s frame); the other
  // client sees the opponent thinking as long
  if (bOwn) S09SchemeQuietUntil = FMath::Max(S09SchemeQuietUntil, Elapsed + 5.0f);
  FS08Trace::Write(FString::Printf(TEXT("EXITSHOT turn=%s seq=%d at=%.2f hold=%s"), bOwn ? TEXT("own") : TEXT("opp"),
                                   Flow.IsValid() ? Flow->GetAppliedSnapshot().SequenceNumber : -1, Elapsed,
                                   bOwn ? TEXT("5.0") : TEXT("0")));
}

void AS08FlowGameMode::TickUmExitShots() {
  if (!UmExitShotsOn()) return;
  FUmHudRuntime& R = *UmHud;
  struct FPlanned {
    bool bOwn;
    float Dt;
    const TCHAR* Leaf;
  };
  static const FPlanned Plan[] = {{true, 0.5f, TEXT("s09-exit-own-t0.5.png")},
                                  {true, 3.0f, TEXT("s09-exit-own-t3.0.png")},
                                  {false, 0.5f, TEXT("s09-exit-opp-t0.5.png")},
                                  {false, 3.0f, TEXT("s09-exit-opp-t3.0.png")}};
  for (int32 I = 0; I < UE_ARRAY_COUNT(Plan); ++I) {
    const float At = Plan[I].bOwn ? R.ExitOwnAt : R.ExitOppAt;
    if ((R.ExitTaken & (1u << I)) || At < 0.0f || Elapsed < At + Plan[I].Dt) continue;
    if (Hud.bValid && (Hud.bGameOver || Hud.bViewerTurn != Plan[I].bOwn)) {  // VS-5 E4: the turn passed (or the match)
      FS08Trace::Write(FString::Printf(TEXT("EXITSHOT skip %s turn-changed dt=%.2f"), Plan[I].Leaf, Elapsed - At));
      (Plan[I].bOwn ? R.ExitOwnAt : R.ExitOppAt) = -1.0f;
      continue;
    }
    R.ExitTaken |= 1u << I;
    FS08Trace::Write(FString::Printf(TEXT("EXITSHOT shot %s dt=%.2f"), Plan[I].Leaf, Elapsed - At));
    TakeEvidenceShot(S09ShotDir / Plan[I].Leaf);  // the evidence queue orders it after a shot in flight
    return;
  }
  TickUmExitShotsVs3();
}

// ------------------------------------------------------------------------------------------------ VS-3 exit frames
// 05-production-plan §3 VS-3 (opt-in -S08ExitShots with -S09Flow and -S09ShotDir, ВР-VS3-68...): set A - the hover of
// a hand card at the own exit turn, the attack selected (the auto attack's draft held for its frame), the hand of 3 / 7
// / 9 cards; set C - the defense window on both clients (the defender's window held for its frame, the attacker's
// «Ждём защиту…»), the reveal, the no-defense stamp, the last 10 s of the timer. Files s09-exit-*.png (published by
// run-combat-demo with the VS-2 ones), trace 'EXITSHOT ...' with the states the frame shows (no card names).

void AS08FlowGameMode::TickUmExitShotsVs3() {
  FUmHudRuntime& R = *UmHud;
  if (!Hud.bValid || Hud.bGameOver || IsResultScreenShown()) return;
  UUmHudHand* Hand = R.Hand.Get();
  const bool bHandShown = Hand && Hand->GetModel().bShow;
  const int32 HandN = bHandShown ? Hand->GetModel().RowCount() : -1;
  const FString HandState = bHandShown ? Hand->StateName() : FString(TEXT("-"));
  const UUmHudCombatEdge* EOwn = R.Combat.GetEdge(EUmEdgeSide::Own);
  const UUmHudCombatEdge* EOpp = R.Combat.GetEdge(EUmEdgeSide::Opp);
  const UUmHudCombatCenter* Center = R.Combat.GetCenter();
  const FString States = FString::Printf(
      TEXT("hand=%d/%s edges=%s/%s center=%s turn=%s seq=%d"), HandN, *HandState, S08UmHudShots::ExitEdgeState(EOwn),
      S08UmHudShots::ExitEdgeState(EOpp),
      Center && UmGameHudSlots::ShownByProperty(Center) ? UmHudCombatCenter::StateName(Center->GetModel().State) : TEXT("-"),
      Hud.bViewerTurn ? TEXT("own") : TEXT("opp"), Hud.SequenceNumber);
  // ---- set A: the hover (ВР-VS3-73): an own turn + 3.4 s (the first) / + 1.0 s (a later one), the middle card of the
  // resting row with no combat on screen, its frame + 0.5 s ----
  const bool bEdgesShown = (EOwn && EOwn->GetModel().bShow) || (EOpp && EOpp->GetModel().bShow);
  if (!R.bExitHoverDone && R.HoverTurnAt >= 0.0f && Hand) {
    if (R.ExitHoverAt < 0.0f) {
      if (Elapsed >= R.HoverTurnAt + R.HoverDelay) {
        TArray<int32> Rows;
        for (int32 I = 0; I < Hand->GetModel().Cards.Num(); ++I) {
          if (Hand->RestRectSu(I).bIsValid) Rows.Add(I);
        }
        const bool bReady = Rows.Num() > 0 && HandState == TEXT("rest") && !bEdgesShown && Hud.bViewerTurn;
        if (!bReady) {
          // wait up to 1 s in this turn, then leave it to the next own turn
          if (Elapsed >= R.HoverTurnAt + R.HoverDelay + 1.0f) {
            R.HoverTurnAt = -1.0f;
            FS08Trace::Write(FString::Printf(TEXT("EXITSHOT hover postponed %s"), *States));
          }
        } else {
          // the pointer's path: a point in the middle card's strip of the resting row (HoverAtSu, 04 §2.6)
          const int32 Pick = Rows[Rows.Num() / 2];
          Hand->HoverAtSu(Hand->RestRectSu(Pick).GetCenter());
          if (Hand->GetHoverIndex() != Pick) Hand->SetHoverIndex(Pick);
          R.ExitHoverAt = Elapsed;
          FS08Trace::Write(FString::Printf(TEXT("EXITSHOT hover card=%d of %d"), Rows.IndexOfByKey(Pick), Rows.Num()));
        }
      }
    } else if (R.ExitHoverPath.IsEmpty()) {
      if (Elapsed >= R.ExitHoverAt + 0.5f && !IsEvidenceCaptureBusy()) {
        R.ExitHoverPath = S09ShotDir / TEXT("s09-exit-hand-hover.png");
        FS08Trace::Write(FString::Printf(TEXT("EXITSHOT shot s09-exit-hand-hover.png %s"), *States));
        TakeEvidenceShot(R.ExitHoverPath);
        return;
      }
    } else if (FPaths::FileExists(R.ExitHoverPath) || Elapsed >= R.ExitHoverAt + 3.0f) {
      Hand->ClearHover();
      R.bExitHoverDone = true;
      FS08Trace::Write(TEXT("EXITSHOT hover cleared"));
    }
  }
  // ---- the held conditions: a frame once the state has held long enough (its animations landed) ----
  const auto Open = [](const UUmHudCombatEdge* E) {
    const EUmEdgeState S = E && E->GetModel().bShow ? E->GetModel().State : EUmEdgeState::Hidden;
    return S == EUmEdgeState::Back || S == EUmEdgeState::Shield || S == EUmEdgeState::Chosen;
  };
  const auto Is = [](const UUmHudCombatEdge* E, EUmEdgeState S) { return E && E->GetModel().bShow && E->GetModel().State == S; };
  const bool bReveal = (Is(EOwn, EUmEdgeState::Reveal) || Is(EOpp, EUmEdgeState::Reveal)) && !Open(EOwn) && !Open(EOpp);
  const bool bWait = Center && UmGameHudSlots::ShownByProperty(Center) && Center->GetModel().State == EUmCenterState::Wait;
  // the hand frames of set A show the turn, not a combat (ВР-VS3-70): no edge on screen for 3 and 7
  const bool bCombatShown = bEdgesShown;
  struct FCond {
    const TCHAR* Leaf;
    bool bNow;
    float HoldSec;
  };
  const FCond Conds[] = {
      {TEXT("s09-exit-hand-n3.png"), HandN == 3 && HandState == TEXT("rest") && !bCombatShown, 0.8f},
      {TEXT("s09-exit-hand-n7.png"), HandN == 7 && HandState == TEXT("rest") && !bCombatShown, 0.8f},
      {TEXT("s09-exit-hand-n9.png"), HandN == 9 && (HandState == TEXT("rest") || HandState == TEXT("discard")), 0.6f},
      {TEXT("s09-exit-defense-wait.png"), bWait, 0.8f},
      {TEXT("s09-exit-defense-warn.png"), Is(EOwn, EUmEdgeState::Shield) && EOwn->GetTimerState() == EUmTimerState::Warning, 0.6f},
      {TEXT("s09-exit-reveal.png"), bReveal, 0.9f},
      {TEXT("s09-exit-nodefense.png"), Is(EOwn, EUmEdgeState::NoDefense) || Is(EOpp, EUmEdgeState::NoDefense), 0.6f},
  };
  for (const FCond& C : Conds) {
    const FString Leaf(C.Leaf);
    if (R.ExitDone.Contains(Leaf)) continue;
    if (!C.bNow) {
      R.ExitSince.Remove(Leaf);
      continue;
    }
    const float* Since = R.ExitSince.Find(Leaf);
    if (!Since) {
      R.ExitSince.Add(Leaf, Elapsed);
      continue;
    }
    if (Elapsed - *Since < C.HoldSec || IsEvidenceCaptureBusy()) continue;
    R.ExitDone.Add(Leaf);
    FS08Trace::Write(FString::Printf(TEXT("EXITSHOT shot %s held=%.2f %s"), C.Leaf, Elapsed - *Since, *States));
    TakeEvidenceShot(S09ShotDir / Leaf);
    return;  // one request per frame
  }
  TickUmExitShotsVs4();
}

// ------------------------------------------------------------------------------------------------ VS-4 exit frames
// HB-49 (04 §7.2 set D) and the VS-2 leftovers of 05 §3 VS-4: the own pending head collapsed (HoldUmExitPending, from
// the auto answer), the software cursor of HB-12 over a hand card and over the end-turn button (Slate's faux cursor:
// the OS pointer never moves), the link badge of HB-14 in syncing / lost (a slow command, a dropped stream - see
// tools/s10/delay-graphql-query-proxy.cjs), the turn banner under a shown combat centre (ВР-VS3-56). Files
// s09-exit-*.png, trace 'EXITSHOT ...'.

bool AS08FlowGameMode::HoldUmExitPending() {
  // set D «свёрнуто»: the first own head shown as a compact / modal UMG window - collapse (as the key C), frame,
  // expand, then the auto answer goes on
  if (!UmExitShotsOn() || !UmPendingOwnsCommandPanel()) return false;
  FUmHudRuntime& R = *UmHud;
  if (R.ExitPendingStep >= 4) return false;
  const UUmHudPending* Pending = R.Pending.Get();
  const EUmPendingView View = Pending ? Pending->GetModel().View : EUmPendingView::Hidden;
  switch (R.ExitPendingStep) {
    case 0:
      if (View != EUmPendingView::Compact && View != EUmPendingView::Modal) return false;
      TogglePendingCollapseCommand();
      R.ExitPendingStep = 1;
      R.ExitPendingAt = Elapsed;
      FS08Trace::Write(FString::Printf(TEXT("EXITSHOT pending collapse from=%s seq=%d"), UmHudPending::ViewName(View),
                                       Hud.SequenceNumber));
      return true;
    case 1:
      if (Elapsed < R.ExitPendingAt + 0.6f || IsEvidenceCaptureBusy()) {
        if (Elapsed < R.ExitPendingAt + 6.0f) return true;
      }
      R.ExitPendingPath = S09ShotDir / TEXT("s09-exit-pending-collapsed.png");
      R.ExitPendingAt = Elapsed;
      R.ExitPendingStep = 2;
      FS08Trace::Write(FString::Printf(TEXT("EXITSHOT shot s09-exit-pending-collapsed.png view=%s seq=%d"),
                                       UmHudPending::ViewName(View), Hud.SequenceNumber));
      TakeEvidenceShot(R.ExitPendingPath);
      return true;
    case 2:
      if (!FPaths::FileExists(R.ExitPendingPath) && Elapsed < R.ExitPendingAt + 4.0f) return true;
      if (View == EUmPendingView::Collapsed) TogglePendingCollapseCommand();
      R.ExitPendingStep = 3;
      R.ExitPendingAt = Elapsed;
      return true;
    default:
      if (Elapsed < R.ExitPendingAt + 0.4f) return true;
      R.ExitPendingStep = 4;
      FS08Trace::Write(FString::Printf(TEXT("EXITSHOT release pending view=%s"), UmHudPending::ViewName(View)));
      return false;
  }
}

void AS08FlowGameMode::TickUmExitShotsVs4() {
  FUmHudRuntime& R = *UmHud;
  // ---- HB-12 cursor: a hand card (pointer) and the end-turn button (pointer / denied) ----
  if (R.ExitCursorTurnAt >= 0.0f && R.ExitCursorStep < 5 && FSlateApplication::IsInitialized()) {
    UUmHudHand* Hand = R.Hand.Get();
    const UUmHudActions* Actions = R.Actions.Get();
    const auto Restore = [&R]() {
      if (R.bExitCursorFaux) FSlateApplication::Get().UsePlatformCursorForCursorUser(true);
      R.bExitCursorFaux = false;
    };
    const auto Line = [this]() {
      APlayerController* PC = GetWorld() ? GetWorld()->GetFirstPlayerController() : nullptr;
      return UmHudRoot ? UmHudRoot->CursorShotLine(PC ? PC->CurrentMouseCursor.GetValue() : EMouseCursor::Default)
                       : FString(TEXT("-"));
    };
    if (R.ExitCursorStep == 0 || R.ExitCursorStep == 2) {
      const bool bFirst = R.ExitCursorStep == 0;
      if (bFirst && Elapsed < R.ExitCursorTurnAt + 1.0f) return;
      if (!bFirst && !FPaths::FileExists(R.ExitCursorPath) && Elapsed < R.ExitCursorAt + 4.0f) return;
      const UWidget* Target = nullptr;
      if (bFirst && Hand && Hud.bViewerTurn && Hand->GetModel().bShow && Hand->StateName() == TEXT("rest")) {
        const TArray<FUmHandCardModel>& Cards = Hand->GetModel().Cards;
        if (Cards.Num() > 0) Target = Hand->FindCard(Cards[Cards.Num() / 2].Card.InstanceId);
      } else if (!bFirst && Actions) {
        Target = Actions->GetButton(EUmActionKey::EndTurn);
      }
      if (!R.bExitCursorFaux) {
        FSlateApplication::Get().UsePlatformCursorForCursorUser(false);  // Slate's faux cursor: the OS pointer stays
        R.bExitCursorFaux = true;
      }
      FVector2D Abs;
      if (!S08UmHudShots::ExitPointAt(Target, Abs)) {
        if (Elapsed < R.ExitCursorTurnAt + 3.0f) return;
        FS08Trace::Write(FString::Printf(TEXT("EXITSHOT cursor %s target missing - skipped"), bFirst ? TEXT("card") : TEXT("button")));
        Restore();
        R.ExitCursorStep = 5;
        return;
      }
      R.ExitCursorStep = bFirst ? 1 : 3;
      R.ExitCursorAt = Elapsed;
      FS08Trace::Write(FString::Printf(TEXT("EXITSHOT cursor at=%s abs=(%.0f,%.0f)"), bFirst ? TEXT("card") : TEXT("button"),
                                       Abs.X, Abs.Y));
      return;
    }
    if (R.ExitCursorStep == 1 || R.ExitCursorStep == 3) {
      if (Elapsed < R.ExitCursorAt + 0.5f || IsEvidenceCaptureBusy()) return;
      const TCHAR* Leaf = R.ExitCursorStep == 1 ? TEXT("s09-exit-cursor-card.png") : TEXT("s09-exit-cursor-button.png");
      R.ExitCursorPath = S09ShotDir / Leaf;
      R.ExitCursorAt = Elapsed;
      ++R.ExitCursorStep;
      FS08Trace::Write(FString::Printf(TEXT("EXITSHOT shot %s %s"), Leaf, *Line()));
      TakeEvidenceShot(R.ExitCursorPath);
      return;
    }
    if (R.ExitCursorStep == 4 && (FPaths::FileExists(R.ExitCursorPath) || Elapsed >= R.ExitCursorAt + 4.0f)) {
      Restore();
      R.ExitCursorStep = 5;
      FS08Trace::Write(TEXT("EXITSHOT cursor done"));
    }
  }
  if (!Hud.bValid || Hud.bGameOver || IsResultScreenShown() || !Flow.IsValid()) return;
  // ---- HB-14 link states and the banner under the combat centre: held conditions ----
  const EUmConnState Conn = R.TopStrip.GetConn();
  const UUmHudBanner* Banner = R.TopStrip.GetBanner();
  const UUmHudCombatCenter* Center = R.Combat.GetCenter();
  const bool bCenter = Center && UmGameHudSlots::ShownByProperty(Center);
  struct FCond {
    const TCHAR* Leaf;
    bool bNow;
    float HoldSec;
  };
  const FCond Conds[] = {
      {TEXT("s09-exit-conn-syncing.png"), Conn == EUmConnState::Syncing, 0.1f},  // VS-5 E4: the match start's subscription
      {TEXT("s09-exit-conn-lost.png"), Conn == EUmConnState::Lost && Flow->GetAppliedSnapshot().SequenceNumber > 0, 0.1f},
      {TEXT("s09-exit-banner-combat.png"), Banner && Banner->GetAlpha() > 0.9f && bCenter && R.BannerShiftSu > 0.0f, 0.1f},
  };
  for (const FCond& C : Conds) {
    const FString Leaf(C.Leaf);
    if (R.ExitDone.Contains(Leaf)) continue;
    if (!C.bNow) {
      R.ExitSince.Remove(Leaf);
      continue;
    }
    const float* Since = R.ExitSince.Find(Leaf);
    if (!Since) {
      R.ExitSince.Add(Leaf, Elapsed);
      continue;
    }
    if (Elapsed - *Since < C.HoldSec || IsEvidenceCaptureBusy()) continue;
    R.ExitDone.Add(Leaf);
    FS08Trace::Write(FString::Printf(TEXT("EXITSHOT shot %s held=%.2f conn=%s bannerShift=%.0f seq=%d"), C.Leaf,
                                     Elapsed - *Since, UmConnection::StateName(Conn), R.BannerShiftSu, Hud.SequenceNumber));
    TakeEvidenceShot(S09ShotDir / Leaf);
    return;
  }
}

bool AS08FlowGameMode::HoldUmExitAttack() {
  // set A «выбрана атака»: the auto attack's complete draft (attacker, target, card - the card raised in the hand) stays
  // until its frame is written; ResumeUmExitAttack sends it (the first own attack of the run only)
  if (!UmExitShotsOn() || UmHud->bExitAttackDone) return false;
  FUmHudRuntime& R = *UmHud;
  if (R.ExitAttackHoldAt < 0.0f) {
    R.ExitAttackHoldAt = Elapsed;
    FS08Trace::Write(FString::Printf(TEXT("EXITSHOT hold attack seq=%d"), Hud.SequenceNumber));
    RefreshHud();  // the hand shows the selected attack card
  }
  return true;
}

void AS08FlowGameMode::ResumeUmExitAttack() {
  if (!UmHud.IsValid() || UmHud->ExitAttackHoldAt < 0.0f || UmHud->bExitAttackDone) return;
  FUmHudRuntime& R = *UmHud;
  if (R.ExitAttackPath.IsEmpty()) {
    if (Elapsed < R.ExitAttackHoldAt + 0.6f || IsEvidenceCaptureBusy()) {
      if (Elapsed < R.ExitAttackHoldAt + 8.0f) return;
    } else {
      R.ExitAttackPath = S09ShotDir / TEXT("s09-exit-attack-selected.png");
      R.ExitAttackAskedAt = Elapsed;
      const UUmHudHand* Hand = R.Hand.Get();
      FS08Trace::Write(FString::Printf(TEXT("EXITSHOT shot s09-exit-attack-selected.png hand=%s seq=%d"),
                                       Hand ? *Hand->StateName() : TEXT("-"), Hud.SequenceNumber));
      TakeEvidenceShot(R.ExitAttackPath);
      return;
    }
  } else if (!FPaths::FileExists(R.ExitAttackPath) && Elapsed < R.ExitAttackAskedAt + 6.0f) {
    return;
  }
  R.bExitAttackDone = true;
  FS08Trace::Write(FString::Printf(TEXT("EXITSHOT release attack written=%d"),
                                   !R.ExitAttackPath.IsEmpty() && FPaths::FileExists(R.ExitAttackPath) ? 1 : 0));
  if (!ConfirmCombat()) {
    // as the auto attack itself: the gate closed meanwhile - back out of the draft, retry later
    CommandUi.Mode = ES09CommandMode::None;
    CommandUi.AttackAttackerId.Reset();
    CommandUi.AttackTargetId.Reset();
    CommandUi.AttackCardId.Reset();
    NextCommandAt = Elapsed + 1.0f;
  }
}

bool AS08FlowGameMode::HoldUmExitDefense() {
  // set C «окно защиты»: the defender's first window stays open (slot «Карта не выбрана», the timer, the two buttons)
  // until its frame is written - also the attacker's «Ждём защиту…» holds as long
  if (!UmExitShotsOn() || UmHud->bExitDefenseDone) return false;
  FUmHudRuntime& R = *UmHud;
  if (R.ExitDefenseHoldAt < 0.0f) {
    R.ExitDefenseHoldAt = Elapsed;
    FS08Trace::Write(FString::Printf(TEXT("EXITSHOT hold defense seq=%d"), Hud.SequenceNumber));
  }
  if (R.ExitDefensePath.IsEmpty()) {
    // the UMG window is drawn after the 600 ms declare (ВР-VS3-59); the Slate rollback draws its block at once
    const UUmHudCombatEdge* Own = R.Combat.GetEdge(EUmEdgeSide::Own);
    const bool bWindow = !UmCombatOnUmg() || (Own && Own->GetModel().bShow && Own->GetModel().State == EUmEdgeState::Shield &&
                                              Own->GetTimerState() != EUmTimerState::Off);
    if (!bWindow) {
      R.ExitDefenseSince = -1.0f;
    } else if (R.ExitDefenseSince < 0.0f) {
      R.ExitDefenseSince = Elapsed;
    }
    if (R.ExitDefenseSince >= 0.0f && Elapsed >= R.ExitDefenseSince + 0.8f && !IsEvidenceCaptureBusy()) {
      R.ExitDefensePath = S09ShotDir / TEXT("s09-exit-defense-window.png");
      R.ExitDefenseAskedAt = Elapsed;
      FS08Trace::Write(FString::Printf(TEXT("EXITSHOT shot s09-exit-defense-window.png edge=%s timer=%s seq=%d"),
                                       S08UmHudShots::ExitEdgeState(Own),
                                       Own ? UmHudCombatEdge::TimerStateName(Own->GetTimerState()) : TEXT("-"),
                                       Hud.SequenceNumber));
      TakeEvidenceShot(R.ExitDefensePath);
      return true;
    }
    if (Elapsed < R.ExitDefenseHoldAt + 6.0f) return true;
    FS08Trace::Write(TEXT("EXITSHOT defense window never drawn - released WITHOUT the frame"));
    R.bExitDefenseDone = true;
    return false;
  }
  if (!FPaths::FileExists(R.ExitDefensePath) && Elapsed < R.ExitDefenseAskedAt + 4.0f) return true;
  R.bExitDefenseDone = true;
  FS08Trace::Write(TEXT("EXITSHOT release defense"));
  return false;
}

// ------------------------------------------------------------------------------------------------ VS-3 HUD budget

void AS08FlowGameMode::TickUmHudPerf() {
  // HUD-RULES П8 (opt-in -S08HudPerf, UI/UmHudPerf.h): the UMG HUD root collapsed / shown in alternating blocks
  if (!UmHud.IsValid() || !UmHudRoot) return;
  FUmHudRuntime& R = *UmHud;
  if (R.Perf < 0) {
    R.Perf = FParse::Param(FCommandLine::Get(), TEXT("S08HudPerf")) ? 1 : 0;
    int32 Block = 90;
    FParse::Value(FCommandLine::Get(), TEXT("S08HudPerfBlock="), Block);
    R.PerfMeter.BlockFrames = FMath::Clamp(Block, 20, 600);
  }
  if (R.Perf != 1) return;
  const bool bAborted = Flow.IsValid() && Flow->GetStage() == ES08Stage::Started && Flow->IsRoomAborted();
  const bool bLive = Hud.bValid && !Hud.bGameOver && !bAborted && !IsResultScreenShown();
  if (!bLive) {
    if (R.PerfStartAt >= 0.0f && (Hud.bGameOver || bAborted || IsResultScreenShown())) FinishUmHudPerf(TEXT("match-end"));
    return;
  }
  if (R.PerfStartAt < 0.0f) {
    R.PerfStartAt = Elapsed + 8.0f;  // the start hand, the camera and the first snapshots settle
    FS08Trace::Write(FString::Printf(TEXT("HUDPERF start at=%.1f block=%d skip=%d root=umg"), R.PerfStartAt,
                                     R.PerfMeter.BlockFrames, R.PerfMeter.SkipFrames));
    return;
  }
  if (Elapsed < R.PerfStartAt) return;
  const bool bPause = IsEvidenceCaptureBusy() || EvidenceShotQueue.Num() > 0;
  TArray<FString> Lines;
  const bool bShow = R.PerfMeter.Step(static_cast<float>(FPlatformTime::ToMilliseconds(GGameThreadTime)),
                                      static_cast<float>(FPlatformTime::ToMilliseconds(RHIGetGPUFrameCycles())), bPause,
                                      Lines);
  for (const FString& L : Lines) FS08Trace::Write(L);
  if (bShow != R.bPerfShown) {
    R.bPerfShown = bShow;
    UmHudRoot->SetVisibility(bShow ? ESlateVisibility::SelfHitTestInvisible : ESlateVisibility::Collapsed);
  }
}

void AS08FlowGameMode::FinishUmHudPerf(const TCHAR* Why) {
  if (!UmHud.IsValid() || UmHud->Perf != 1) return;
  FUmHudRuntime& R = *UmHud;
  R.Perf = 2;
  if (UmHudRoot && !R.bPerfShown) UmHudRoot->SetVisibility(ESlateVisibility::SelfHitTestInvisible);
  R.bPerfShown = true;
  FS08Trace::Write(R.PerfMeter.Summary(Why));
}

// ------------------------------------------------------------------------------------------------ VS-3 SC-01

void AS08FlowGameMode::TickUmScreenShots() {
#if !UE_BUILD_SHIPPING
  // ВР-SC14 (evidence queue I-03): the first frame of every UI-SCR-* id + state of this run, <UI-ID>-<state>.png in the
  // shot directory; the frame is the evidence queue's (it orders it after a shot in flight)
  if (!UmHud.IsValid() || S09ShotDir.IsEmpty()) return;
  FUmHudRuntime& R = *UmHud;
  if (R.ScreenShots < 0) R.ScreenShots = FParse::Param(FCommandLine::Get(), TEXT("S08ScreenShots")) ? 1 : 0;
  if (R.ScreenShots == 0) return;
  TArray<TPair<FString, FString>> Shown;
  // the GAME screen (UUmGameHud): the state as WriteUmHudShotLines names it
  if (UmHudRoot && UmHudRoot->GetGameHud() && R.Blocks.UmgRoot() && Hud.bValid && !UmFlowScreensCoverLegacy()) {  // VS-7 S3: not under ROOM / LOADING
    const bool bCombat = CommandUi.Combat.bPresent || MatchPresentation->CombatStage.IsActive();
    const bool bPending = CommandUi.Mode == ES09CommandMode::PendingChoice;
    Shown.Add(TPair<FString, FString>(TEXT("UI-SCR-GAME"), Hud.bGameOver ? TEXT("over")
                                                           : bCombat     ? TEXT("combat")
                                                           : bPending    ? TEXT("pending")
                                                           : Hud.bViewerTurn ? TEXT("own")
                                                                             : TEXT("opp")));
  }
  // every screen / modal built on UUmScreenBase that is shown and fully faded in
  for (const UUmScreenBase* S : UmScreens::LiveScreens()) {
    if (S && S->IsShown() && S->GetAlpha() >= 1.0f && S->GetUiId().StartsWith(TEXT("UI-SCR-"))) {
      Shown.Add(TPair<FString, FString>(S->GetUiId(), S->GetScreenState().ToString().ToLower()));  // packaged FName spelling
    }
  }
  for (const TPair<FString, FString>& P : Shown) {
    const FString Key = P.Key + TEXT("|") + P.Value;
    if (R.ScreenShotKeys.Contains(Key)) continue;
    R.ScreenShotKeys.Add(Key);
    const FString File = UmScreens::ShotFileName(P.Key, P.Value);
    FS08Trace::Write(FString::Printf(TEXT("SCREENSHOT id=%s state=%s file=%s"), *P.Key, *P.Value, *File));
    TakeEvidenceShot(S09ShotDir / File);
    break;  // one request per frame; the next state waits for the next tick
  }
#endif
}

// ------------------------------------------------------------------------------------------------ VS-4 V4 inspect evidence

void AS08FlowGameMode::NoteUmInspectShotsTurn(bool bOwn, bool bInitial, bool bGameOver) {
  if (!UmHud.IsValid() || UmHud->InspectShots != 1 || !bOwn || bInitial || bGameOver || UmHud->InspectTurnAt >= 0.0f) return;
  // the first non-initial own turn: the auto plan waits while the inspector shows its states
  UmHud->InspectTurnAt = Elapsed;
  S09SchemeQuietUntil = FMath::Max(S09SchemeQuietUntil, Elapsed + 7.5f);
  FS08Trace::Write(FString::Printf(TEXT("INSPECTSHOT turn at=%.2f hold=7.5"), Elapsed));
}

void AS08FlowGameMode::TickUmInspectShots() {
  // VS-4 V4 evidence (opt-in -S08InspectShots, with -S08ScreenShots and -S09ShotDir): the H13 states in a live match -
  // the own hand card, the opponent's hidden hand, the own deck grid and a grid card, 1.4 s each from the first
  // non-initial own turn + 1 s (TickUmScreenShots frames UI-SCR-INSPECT-own / -hidden / -deck); HB-47: while the deck
  // lists still load (a slow reply, tools/s10/delay-graphql-query-proxy.cjs) the own deck panel opens and its skeleton
  // is framed 0.8 s later (s09-hb47-skeleton.png)
  FUmHudRuntime& R = *UmHud;
  if (R.InspectShots < 0) {
    R.InspectShots = FParse::Param(FCommandLine::Get(), TEXT("S08InspectShots")) ? 1 : 0;
    // -S08InspectShotsSkeleton=<s>: the skeleton frame not before that long after the first live HUD frame (the board's
    // textures stream in during the first seconds of a match); the panel open >= 0.4 s and its skeleton drawn
    FParse::Value(FCommandLine::Get(), TEXT("S08InspectShotsSkeleton="), R.SkeletonAfter);
    R.SkeletonAfter = FMath::Max(0.3f, R.SkeletonAfter);
  }
  if (R.InspectShots != 1 || !Flow.IsValid() || !Hud.bValid || IsResultScreenShown()) return;
  if (R.SkeletonFirstAt < 0.0f) R.SkeletonFirstAt = Elapsed;
  if (!R.bSkeletonShotDone && UmDeckPanelOnUmg()) {
    const bool bLoading = Flow->GetDeckListsState() != FS08FlowController::EDeckListsState::Loaded;
    if (bLoading && !DeckPanel.IsOpen()) {
      // (again after an auto-close: the turn start closes the panel, 04 §2.9)
      ToggleDeckPanel(ES09DeckSide::Own, TEXT("inspect-shots"));
      R.SkeletonOpenAt = Elapsed;
    } else if (bLoading && R.SkeletonOpenAt >= 0.0f && Elapsed - R.SkeletonOpenAt >= 0.4f && Elapsed - R.SkeletonFirstAt >= R.SkeletonAfter &&
               R.DeckBlocks.GetPanel() && R.DeckBlocks.GetPanel()->IsSkeletonShown() && !UmInspectShown() && !S09ShotDir.IsEmpty()) {
      FS08Trace::Write(FString::Printf(TEXT("INSPECTSHOT skeleton waited=%.2f file=s09-hb47-skeleton.png"), Elapsed - R.SkeletonOpenAt));
      TakeEvidenceShot(S09ShotDir / TEXT("s09-hb47-skeleton.png"));
      R.bSkeletonShotDone = true;
      R.SkeletonDoneAt = Elapsed;
    } else if (!bLoading) {
      R.bSkeletonShotDone = true;  // the lists came first: no skeleton to frame
      FS08Trace::Write(TEXT("INSPECTSHOT skeleton none (lists loaded)"));
    }
  }
  if (R.InspectTurnAt < 0.0f || R.InspectShotStep > 4 || !R.bSkeletonShotDone) return;
  // the inspector states after the skeleton frame (both own the screen)
  const float T = Elapsed - FMath::Max(R.InspectTurnAt, R.SkeletonDoneAt);
  if (T < 1.0f + 1.4f * R.InspectShotStep) return;
  UUmScreenInspect* S = R.Inspect.Get();
  const FS09PlayerPanel* Own = Hud.ViewerPanel();
  const int32 Step = R.InspectShotStep++;
  FS08Trace::Write(FString::Printf(TEXT("INSPECTSHOT step=%d t=%.2f"), Step, T));
  if (Step == 0 && Own && Own->Cards.Num() > 0) {
    NoteUmInspectSource(static_cast<uint8>(EUmInspectSource::Hand));
    InspectCard(Own->Cards[0]);
    InspectedHandIndex = 0;
    InspectedSource = 0;
  } else if (Step == 1) {
    FS09CardView Hidden;  // the opponent's hand: the backs only
    Hidden.bHidden = true;
    Hidden.CardId = TEXT("hidden");
    NoteUmInspectSource(static_cast<uint8>(EUmInspectSource::OppHand));
    InspectCard(Hidden);
  } else if (Step == 2) {
    OpenUmInspectDeck(true);
  } else if (Step == 3 && S && S->IsOpen()) {
    S->OpenDeckCard(0);
  } else if (Step == 4 && S) {
    S->Close(TEXT("owner"));
  }
  RefreshHud();
}
