// VS-3 HB-30...HB-33 (S08/UI/UmHudCombatBlocks.h): combat edges (own left, opponent right) and combat centre on the
// game-mode side.
#include "S08FlowGameMode.h"

#include "S08ArtLook.h"
#include "S08BoardActor.h"
#include "S08FlowGameModeUmHudInternal.h"
#include "S08Team.h"
#include "S08TraceLog.h"
#include "UI/UmCardMedia.h"
#include "UI/UmGameHud.h"
#include "UI/UmHudBanner.h"
#include "UI/UmHudCombatBlocks.h"
#include "UI/UmHudPending.h"
#include "UI/UmHudRoot.h"
#include "UI/UmHudStatusLine.h"
#include "UI/UmScreenInspect.h"
#include "UI/UmWorldLayer.h"
#include "Dom/JsonObject.h"
#include "HAL/PlatformTime.h"

namespace S08UmHudCombat {
/** The committed card of a combat by its instance id in the viewer's projection (a hidden placeholder stays hidden). */
FS09CardView CombatCard(const FS09HudModel& InHud, const FString& InstanceId) {
  FS09CardView Out;
  Out.bHidden = true;
  if (InstanceId.IsEmpty()) return Out;
  for (const FS09PlayerPanel* Panel : {InHud.ViewerPanel(), InHud.OpponentPanel()}) {
    if (!Panel) continue;
    for (const FS09CardView& Card : Panel->Discard) {
      if (Card.InstanceId == InstanceId) return Card;
    }
  }
  return Out;
}
}  // namespace S08UmHudCombat

void AS08FlowGameMode::BuildUmCombat() {
  UUmGameHud* Game = UmHudRoot ? UmHudRoot->GetGameHud() : nullptr;
  if (!UmHud.IsValid() || !Game) return;
  TWeakObjectPtr<AS08FlowGameMode> WeakThis(this);
  FUmCombatBlocks::FCallbacks C;
  // «Защититься» = Enter, «Без защиты» = N: the same commands (the answer in the frame of the release, UI-INP-011)
  C.OnDefend = [WeakThis](const FS09HudPressOutcome& O) {
    if (AS08FlowGameMode* Self = WeakThis.Get()) {
      Self->HandleHudPressOutcome(O, TFunction<FS09Reason()>(), [WeakThis]() {
        if (AS08FlowGameMode* S = WeakThis.Get()) S->ConfirmCombat();
      });
    }
  };
  C.OnNoDefense = [WeakThis](const FS09HudPressOutcome& O) {
    if (AS08FlowGameMode* Self = WeakThis.Get()) {
      Self->HandleHudPressOutcome(O, TFunction<FS09Reason()>(), [WeakThis]() {
        if (AS08FlowGameMode* S = WeakThis.Get()) S->NoDefenseCommand();
      });
    }
  };
  // 04 §2.7: the right button on a combat card opens the inspector (VS-4 H13: UMG INSPECT; a back - the hidden card)
  C.OnInspect = [WeakThis](const FS09CardView& Card) {
    AS08FlowGameMode* Self = WeakThis.Get();
    if (!Self) return;
    Self->NoteUmInspectSource(static_cast<uint8>(EUmInspectSource::Combat));
    Self->InspectCard(Card);
    Self->InspectedHandIndex = -1;
    Self->DiscardBrowserIndex = -1;
    Self->RefreshHud();
  };
  ArtHud.PendingTrace.Append(UmHud->Combat.Build(*Game, UmHud->Blocks, HudPress, MoveTemp(C)));
}

bool AS08FlowGameMode::UmCombatOnUmg() const { return UmHud.IsValid() && UmHud->Combat.EdgesOnUmg(); }

bool AS08FlowGameMode::UmCombatCenterOnUmg() const { return UmHud.IsValid() && UmHud->Combat.CenterOnUmg(); }

bool AS08FlowGameMode::UmCombatOwnsDefenseWindow() const {
  // 2026-10-15 playtest: the UMG edge draws the window from its next refresh - until then the English Slate block
  // flashed for a frame; with the UMG combat on, the Slate block never draws (the gate layer keeps it)
  return UmCombatOnUmg() && !S08ArtLook::S08Markers();
}

void AS08FlowGameMode::RefreshUmCombat() {
  if (!UmHud.IsValid() || !UmHud->bLayout || !UmCombatOnUmg()) return;
  FUmHudRuntime& R = *UmHud;
  FUmCombatInput In;
  In.Layout = &R.Layout;
  const bool bAborted = Flow.IsValid() && Flow->GetStage() == ES08Stage::Started && Flow->IsRoomAborted();
  In.bLive = Hud.bValid && !Hud.bGameOver && !bAborted && !IsResultScreenShown();
  In.ViewerId = ViewerIdNow();
  In.bRu = UmCardMedia::PreferredLang() != TEXT("en");
  In.NowMs = NowMs();
  In.NowSec = FPlatformTime::Seconds();
  In.SpeedMul = CombatSpeedMul();
  In.Stage = &MatchPresentation->CombatStage;
  const FS08CombatInfo& Combat = CommandUi.Combat;
  In.bResolvePhase = Hud.Phase == TEXT("COMBAT_RESOLVE");
  In.bOpen = Combat.bPresent && (Hud.Phase == TEXT("COMBAT") || In.bResolvePhase);
  In.AppliedSeq = Hud.SequenceNumber;
  In.Combat = Combat;
  // the fighters of the combat shown: the staging's only while it owns the HUD (not yielded by a new open combat), else combatInfo's
  const bool bStaged = !In.bOpen && UmCombatStaged(In.Stage, In.NowMs);
  const FString AttackerId = bStaged ? MatchPresentation->CombatStage.GetInput().AttackerId : Combat.AttackerId;
  const FString TargetId = bStaged ? MatchPresentation->CombatStage.GetInput().TargetId : Combat.TargetFighterId;
  auto Fighter = [this](const FString& Id, const FString& Fallback) {
    FUmCombatFighter Out;
    Out.Id = Id;
    Out.Name = Fallback;
    const FS08BoardFighter* F = MatchState.Fighters.FindByPredicate([&Id](const FS08BoardFighter& X) { return X.Id == Id; });
    if (!F) return Out;
    Out.Name = UmWorldLayer::DisplayName(*F).ToString();
    Out.OwnerId = F->OwnerId;
    Out.TeamSlot = BoardActor && BoardActor->TeamOfFighter(*F) == ES08TeamSlot::P2 ? 1 : 0;
    Out.DeckSlug = S08UmHudInternal::DeckHeroSlug(MatchState.Fighters, F->OwnerId);
    return Out;
  };
  In.Attacker = Fighter(AttackerId, bStaged ? MatchPresentation->CombatStage.GetInput().AttackerLabel : FString());
  In.Target = Fighter(TargetId, bStaged ? MatchPresentation->CombatStage.GetInput().TargetLabel : FString());
  if (In.bOpen) {
    if (!Combat.BonusAttackName.IsEmpty()) {
      const FS09PlayerPanel* AttackerPanel = nullptr;
      for (const FS09PlayerPanel* Panel : {Hud.ViewerPanel(), Hud.OpponentPanel()}) {
        if (Panel && Panel->PlayerId == In.Attacker.OwnerId) AttackerPanel = Panel;
      }
      In.AttackCard = FS09CombatReveal::BonusAttackCardView(
          Combat, AttackerPanel ? AttackerPanel->Discard : TArray<FS09CardView>());
    } else {
      In.AttackCard = S08UmHudCombat::CombatCard(Hud, Combat.bHasAttackerCard ? Combat.AttackerCardId : FString());
    }
    In.DefenseCard = S08UmHudCombat::CombatCard(Hud, Combat.bHasDefenderCard ? Combat.DefenderCardId : FString());
  }
  // the own defender in the defense window: the draft, the reasons and the server-anchored deadline (HB-31)
  if (In.bOpen && !In.bResolvePhase && CommandUi.Mode == ES09CommandMode::CombatDefense) {
    In.DraftDefenseId = CommandUi.DefenseCardId;
    In.bHasLegalDefense = !Flow.IsValid() || CommandUi.HasLegalDefenseCard(Flow->GetAppliedSnapshot(), MatchState.Fighters);
    In.BusyWhy = HudBusyReason();
    if (Combat.bHasTimeoutAt) {
      const FString Key = FString::Printf(TEXT("%lld"), Combat.TimeoutAt.GetTicks());
      if (Key != R.TimerKey) {
        // the snapshot's server time (metadata.lastActionAt); the local clock only when the server sent none
        R.TimerKey = Key;
        FDateTime ServerAt;
        FString At;
        const TSharedPtr<FJsonObject> Meta = Flow.IsValid() && Flow->GetAppliedSnapshot().Metadata.IsValid()
                                                 ? Flow->GetAppliedSnapshot().Metadata->AsObject()
                                                 : nullptr;
        const bool bServer = Meta.IsValid() && Meta->TryGetStringField(TEXT("lastActionAt"), At) && FDateTime::ParseIso8601(*At, ServerAt);
        R.TimerWindowSec = Combat.bHasStartedAt ? static_cast<float>((Combat.TimeoutAt - Combat.StartedAt).GetTotalSeconds()) : 30.0f;
        if (R.TimerWindowSec <= 0.0f) R.TimerWindowSec = 30.0f;
        const double Raw = bServer ? (Combat.TimeoutAt - ServerAt).GetTotalSeconds() : Combat.SecondsUntilDeadline();
        const double Left = FMath::Clamp(Raw, 0.0, static_cast<double>(R.TimerWindowSec));
        R.TimerDeadlineSec = In.NowSec + Left;
        FS08Trace::Write(FString::Printf(TEXT("HUD-TIMER anchor left=%.1f window=%.0f src=%s seq=%d"), Left, R.TimerWindowSec,
                                         bServer ? TEXT("server") : TEXT("local"), Hud.SequenceNumber));
      }
      In.DeadlineSec = R.TimerDeadlineSec;
      In.WindowSec = R.TimerWindowSec;
    }
  }
  if (const UUmHudStatusLine* Status = R.TopStrip.GetStatus()) {
    // HUD "Стол": STATUS lives in the decision column, not over the field - nothing hangs under it
    if (Status->IsShown() && !R.Layout.bTable) In.StatusBottomSu = static_cast<float>(R.Layout.Rect(EUmHudBlock::Status).Min.Y) + Status->GetBodySizeSu().Y;
  }
  // VS-5 E4 (VS-4 «Открыто» п. 2): the resolve window's button on the own edge (the Slate one gives way)
  In.bResolveButton = In.bOpen && In.bResolvePhase && CommandUi.Mode == ES09CommandMode::CombatResolve && UmHudOwnsSlateBlock(TEXT("resolve"));
  In.ResolveWhy = HudBusyReason().IsSet() ? HudBusyReason() : CommandUi.PendingQueue.Num() > 0 ? FS09Reason::Make(TEXT("why.wait.opponent.choice")) : FS09Reason();
  for (const FString& Line : R.Combat.Refresh(In)) {
    FS08Trace::Write(Line);
    // run I acceptance (AB-8): the auto client frames the first no-defense stamp once its 200 ms appear has landed
    if (Line.StartsWith(TEXT("HUD-STAMP no-defense")) && bAutoS09 && !S09ShotDir.IsEmpty() && ShotStampAtElapsed < 0.0f) {
      ShotStampAtElapsed = Elapsed + 0.25f;
    }
  }
  // ВР-VS3-56: the turn banner never lies over the combat centre - it moves 8 su under the shown panel
  if (UUmHudBanner* Banner = R.TopStrip.GetBanner()) {
    const UUmHudCombatCenter* Center = R.Combat.GetCenter();
    FBox2D Panel = Center && UmGameHudSlots::ShownByProperty(Center) ? Center->PanelRectSu() : FBox2D(ForceInit);
    const FBox2D BannerRect = R.Layout.Rect(EUmHudBlock::Banner);
    // VS-5 E4: an open choice under STATUS (the compact / modal of PENDING) takes the banner under it the same way
    const UUmHudPending* PendingW = R.Pending.Get();
    const FBox2D PendingRect = PendingW && UmGameHudSlots::ShownByProperty(PendingW) && PendingW->GetModel().View != EUmPendingView::Toast
                                   ? PendingW->PanelRectSu() : FBox2D(ForceInit);
    if (PendingRect.bIsValid && BannerRect.bIsValid && PendingRect.Intersect(BannerRect) && (!Panel.bIsValid || PendingRect.Max.Y > Panel.Max.Y)) Panel = PendingRect;
    float Shift = 0.0f;
    if (Panel.bIsValid && BannerRect.bIsValid && Panel.Intersect(BannerRect)) {
      Shift = static_cast<float>(Panel.Max.Y + 8.0 - BannerRect.Min.Y);
    }
    if (!FMath::IsNearlyEqual(Shift, R.BannerShiftSu, 0.5f)) {
      R.BannerShiftSu = Shift;
      Banner->SetRenderTranslation(FVector2D(0.0f, Shift));
      FS08Trace::Write(FString::Printf(TEXT("HUD-BANNER shift=%.0f under=%s"), Shift, Shift > 0.0f ? TEXT("combat") : TEXT("-")));
    }
  }
}
