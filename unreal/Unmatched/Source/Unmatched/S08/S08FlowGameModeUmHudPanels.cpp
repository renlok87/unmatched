// VS-2 HB-18...HB-21 (S08/UI/UmHudPanels.h): PANEL-LOC, PANEL-OPP (ВР-01 diagonal), and OPP-HAND on the game-mode side.
#include "S08FlowGameMode.h"

#include "S08ArtHudStyle.h"
#include "S08ArtLook.h"
#include "S08FlowGameModeUmHudInternal.h"
#include "S08TurnPortraitWidget.h"
#include "UI/UmGameHud.h"
#include "UI/UmHudPanels.h"
#include "UI/UmHudRoot.h"
#include "UI/UmScreenInspect.h"

void AS08FlowGameMode::BuildUmPanels() {
  UUmGameHud* Game = UmHudRoot ? UmHudRoot->GetGameHud() : nullptr;
  if (!UmHud.IsValid() || !Game || !S08ArtLook::Enabled()) return;
  const FS08ArtHudPlateStyle Chips;
  TWeakObjectPtr<AS08FlowGameMode> WeakThis(this);
  ArtHud.PendingTrace.Append(UmHud->Panels.Build(
      *Game, UmHud->Blocks, TurnHudLook, Chips.TeamChipColor(0), Chips.TeamChipColor(1), HudPress,
      [WeakThis](const FS09HudPressOutcome& Outcome, const TCHAR* Which) {
        const bool bOpp = FCString::Strcmp(Which, TEXT("opp")) == 0;
        if (AS08FlowGameMode* Self = WeakThis.Get()) Self->HandleHudPressOutcome(Outcome, TFunction<FS09Reason()>(), [WeakThis, bOpp]() {
          // 04 §2.2 / §2.3: a click on a panel (or the opponent's backs) opens the deck panel of its side (HB-28 later)
          if (AS08FlowGameMode* S = WeakThis.Get()) S->ToggleDeckPanel(bOpp ? ES09DeckSide::Opponent : ES09DeckSide::Own, TEXT("panel"));
        });
      },
      [WeakThis]() {
        FS09CardView Hidden;  // 04 §2.3: the backs never open a face - the inspector says "Скрытая информация"
        Hidden.bHidden = true;
        Hidden.CardId = TEXT("hidden");
        if (AS08FlowGameMode* Self = WeakThis.Get()) {
          Self->NoteUmInspectSource(static_cast<uint8>(EUmInspectSource::OppHand));
          Self->InspectCard(Hidden);
          Self->RefreshHud();
        }
      }));
  if (!UmHud->Panels.PanelsOnUmg()) return;
  OwnPortrait = UmHud->Panels.GetLoc()->Portrait;
  OpponentPortrait = UmHud->Panels.GetOpp()->Portrait;
  ArtHud.PendingTrace.Add(FString::Printf(TEXT("HUD-TURN config portraits=1 %s ringIcon=%d banner=%d panels=umg"),
                                          *TurnHudLook.Describe(), OwnPortrait->HasRingIcon() ? 1 : 0,
                                          FMath::RoundToInt32(FS09TurnCue::BannerMs)));
}

void AS08FlowGameMode::TickUmPanels() {
  FUmPanelsTick T;
  // with the live match HUD; the result screen keeps them only in its board view (TickTurnHud's rule)
  const int64 Now = static_cast<int64>(NowMs());
  T.bShow = Hud.bValid && (!IsResultScreenShown() || ResultView.BoardBarAlpha(Now) > 0.0f);
  if (Flow.IsValid()) T.GameId = Flow->GetRoom().GameId;
  T.Own = Hud.ViewerPanel();
  T.Opp = Hud.OpponentPanel();
  T.Fighters = &HudFighters();
  T.OwnHeroName = T.Own ? PlayerHeroName(T.Own->PlayerId) : FString();
  T.OppHeroName = T.Opp ? PlayerHeroName(T.Opp->PlayerId) : FString();
  T.bViewerTurn = Hud.bViewerTurn;
  T.bGameOver = Hud.bGameOver;
  T.bBotActing = Flow.IsValid() && Flow->IsBotActing();
  // the mark of the death stage (contact + 1100), or a fighter shown dead that no stage holds (a join mid-game)
  T.IsCrossed = [this, Now](const FString& Id) {
    if (MatchPresentation->DeathStage.HeartState(Id, Now) != ES09HeartState::Alive) return true;
    const FS08BoardFighter* F = HudFighters().FindByPredicate([&Id](const FS08BoardFighter& X) { return X.Id == Id; });
    return F && F->Health <= 0 && !MatchPresentation->DeathStage.IsStaged(Id);
  };
  UmHud->Panels.Tick(T);
}

float AS08FlowGameMode::UmHudPanelLocRightSu() const {
  // -1: the panels are not UMG (the Slate column rule); 0: PANEL-LOC is hidden; else its right edge (su)
  if (!UmHud.IsValid() || !UmHud->Panels.PanelsOnUmg()) return -1.0f;
  const UUmHudPlayerPanel* Loc = UmHud->Panels.GetLoc();
  const FBox2D Rect = UmHud->Layout.Rect(EUmHudBlock::PanelLoc);
  return Loc && UmGameHudSlots::ShownByProperty(Loc) && Rect.bIsValid ? static_cast<float>(Rect.Max.X) : 0.0f;
}
