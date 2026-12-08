// VS-3 HB-27 / HB-28 / HB-47 (S08/UI/UmHudDeckBlocks.h): DECKS chips and deck panel on the game-mode side.
#include "S08FlowGameMode.h"

#include "S08FlowGameModeUmHudInternal.h"
#include "S08IconMotion.h"
#include "S08TraceLog.h"
#include "UI/UmCardMedia.h"
#include "UI/UmGameHud.h"
#include "UI/UmHudDeckBlocks.h"
#include "UI/UmHudHand.h"
#include "UI/UmHudRoot.h"
#include "UI/UmScreenInspect.h"
#include "UI/UmWorldLayer.h"
#include "Widgets/Layout/SBorder.h"

void AS08FlowGameMode::BuildUmDecks() {
  UUmGameHud* Game = UmHudRoot ? UmHudRoot->GetGameHud() : nullptr;
  if (!UmHud.IsValid() || !Game) return;
  TWeakObjectPtr<AS08FlowGameMode> WeakThis(this);
  // every press answers in the frame of its release (UI-INP-011), then the game mode acts
  auto Answer = [WeakThis](const FS09HudPressOutcome& Outcome, TFunction<void(AS08FlowGameMode&)> Act) {
    if (AS08FlowGameMode* Self = WeakThis.Get()) {
      Self->HandleHudPressOutcome(Outcome, TFunction<FS09Reason()>(), [WeakThis, Act]() {
        if (AS08FlowGameMode* S = WeakThis.Get()) Act(*S);
      });
    }
  };
  FUmDeckBlocks::FCallbacks C;
  // HB-27 p. 3: the deck chip - the panel on «Ваша»; the discard chip - the same with «Только сброс»
  C.OnChip = [Answer](const FS09HudPressOutcome& O, bool bDiscard) {
    Answer(O, [bDiscard](AS08FlowGameMode& S) {
      if (bDiscard) {
        S.OpenUmDeckDiscard(TEXT("chip"));
      } else {
        S.ToggleDeckPanel(ES09DeckSide::Own, TEXT("chip"));
      }
    });
  };
  // a tab switches the side; the selected tab stays (ToggleDeckPanel would close it)
  C.Panel.OnTab = [Answer](const FS09HudPressOutcome& O, ES09DeckSide Side) {
    Answer(O, [Side](AS08FlowGameMode& S) {
      if (!S.DeckPanel.IsOpen() || S.DeckPanel.Side() != Side) S.ToggleDeckPanel(Side, TEXT("tab"));
    });
  };
  C.Panel.OnClose = [Answer](const FS09HudPressOutcome& O) { Answer(O, [](AS08FlowGameMode& S) { S.CloseDeckPanel(TEXT("button")); }); };
  C.Panel.OnFilter = [Answer](const FS09HudPressOutcome& O) {
    Answer(O, [](AS08FlowGameMode& S) {
      S.UmHud->DeckBlocks.SetFilter(!S.UmHud->DeckBlocks.GetFilter());
      FS08Trace::Write(FString::Printf(TEXT("DECK panel filter discard=%d why=button"), S.UmHud->DeckBlocks.GetFilter() ? 1 : 0));
      S.RefreshUmDecks();
    });
  };
  C.Panel.OnRow = [Answer](const FS09HudPressOutcome& O, const FString& CardId) {
    Answer(O, [CardId](AS08FlowGameMode& S) { S.HandleUmDeckRowInspect(CardId); });
  };
  C.Panel.OnAll = [Answer](const FS09HudPressOutcome& O, ES09DeckSide Side) {
    Answer(O, [Side](AS08FlowGameMode& S) { S.OpenUmInspectDeck(Side == ES09DeckSide::Own); });  // VS-4 SC-23
  };
  C.Panel.OnRetry = [Answer](const FS09HudPressOutcome& O) {
    Answer(O, [](AS08FlowGameMode& S) {
      if (S.Flow.IsValid()) S.Flow->EnsureDeckLists(/*bRetryFailed=*/true);
      S.RefreshHud();
    });
  };
  ArtHud.PendingTrace.Append(UmHud->DeckBlocks.Build(*Game, UmHud->Blocks, HudPress, MoveTemp(C)));
}

bool AS08FlowGameMode::UmDeckPanelOnUmg() const { return UmHud.IsValid() && UmHud->DeckBlocks.PanelOnUmg(); }

void AS08FlowGameMode::RefreshUmDecks() {
  if (!UmHud.IsValid() || !UmHud->bLayout) return;
  FUmHudRuntime& R = *UmHud;
  FUmDeckBlocksInput In;
  In.Layout = &R.Layout;
  const bool bAborted = Flow.IsValid() && Flow->GetStage() == ES08Stage::Started && Flow->IsRoomAborted();
  In.bLive = Hud.bValid && !Hud.bGameOver && !bAborted && !IsResultScreenShown();
  In.bRu = UmCardMedia::PreferredLang() != TEXT("en");
  In.Own = Hud.ViewerPanel();
  In.Opp = Hud.OpponentPanel();
  if (In.Own) {
    In.OwnHero = UmWorldLayer::DisplayNameOf(PlayerHeroName(In.Own->PlayerId));
    In.OwnSlug = S08UmHudInternal::DeckHeroSlug(MatchState.Fighters, In.Own->PlayerId);
  }
  if (In.Opp) {
    In.OppHero = UmWorldLayer::DisplayNameOf(PlayerHeroName(In.Opp->PlayerId));
    In.OppSlug = S08UmHudInternal::DeckHeroSlug(MatchState.Fighters, In.Opp->PlayerId);
  }
  In.Lists = &DeckLists;
  const FS08FlowController::EDeckListsState State =
      Flow.IsValid() ? Flow->GetDeckListsState() : FS08FlowController::EDeckListsState::None;
  In.ListState = bBenchDeckPanel || State == FS08FlowController::EDeckListsState::Loaded ? EUmDeckListState::Loaded
                 : State == FS08FlowController::EDeckListsState::Failed                ? EUmDeckListState::Failed
                                                                                       : EUmDeckListState::Loading;
  In.bPanelOpen = DeckPanel.IsOpen();
  In.bPanelVisible = DeckPanel.IsVisible(NowMs());
  In.Side = DeckPanel.Side();
  In.Hand = R.Hand.Get();
  const FString ModelLine = R.DeckBlocks.Refresh(In);
  if (!ModelLine.IsEmpty() && ModelLine != DeckModelTraced) {
    FS08Trace::Write(ModelLine);
    DeckModelTraced = ModelLine;
  }
}

bool AS08FlowGameMode::TickUmDeckPanel(float Alpha) {
  if (!UmDeckPanelOnUmg()) return false;
  // the Slate panel stays collapsed: the UMG panel draws
  if (DeckPanelBorder.IsValid() && DeckPanelBorder->GetVisibility() != EVisibility::Collapsed) {
    DeckPanelBorder->SetVisibility(EVisibility::Collapsed);
  }
  const FString Loader = UmHud->DeckBlocks.TickPanel(Alpha, DeckPanel.IsOpen(), static_cast<double>(NowMs()),
                                                     S08IconMotion::IsReducedMotion(), [this]() { RefreshUmDecks(); });
  if (!Loader.IsEmpty()) FS08Trace::Write(Loader);
  return true;
}

void AS08FlowGameMode::OpenUmDeckDiscard(const TCHAR* Why) {
  if (!UmDeckPanelOnUmg()) return;
  FUmDeckBlocks& B = UmHud->DeckBlocks;
  // D / the discard chip: «Ваша» with «Только сброс»; again on that view - closed
  if (DeckPanel.IsOpen() && DeckPanel.Side() == ES09DeckSide::Own && B.GetFilter()) {
    CloseDeckPanel(Why);
    return;
  }
  if (DeckPanel.IsOpen()) {
    if (DeckPanel.Side() != ES09DeckSide::Own) ToggleDeckPanel(ES09DeckSide::Own, Why);
    B.SetFilter(true);
  } else {
    B.RequestFilterOnOpen();
    ToggleDeckPanel(ES09DeckSide::Own, Why);
  }
  FS08Trace::Write(FString::Printf(TEXT("DECK panel filter discard=1 why=%s"), Why));
  RefreshUmDecks();
}

void AS08FlowGameMode::HandleUmDeckRowInspect(const FString& CardId) {
  // 04 §2.9: a row opens the inspector on the catalog card (the Slate inspector until H13, left of the panel)
  const ES09DeckSide Side = DeckPanel.Side();
  const FS09PlayerPanel* Data = Side == ES09DeckSide::Own ? Hud.ViewerPanel() : Hud.OpponentPanel();
  const FS09DeckList* List = Data ? S09DeckPanel::FindList(DeckLists, Data->PlayerId) : nullptr;
  if (!List) return;
  const FS09DeckPanelModel Model = FS09DeckPanelModel::Build(Side, *Data, List);
  const FS09DeckRow* Row = Model.Rows.FindByPredicate([&CardId](const FS09DeckRow& X) { return X.Card.CardId == CardId; });
  if (!Row) return;
  NoteUmInspectSource(static_cast<uint8>(UmHud.IsValid() && UmHud->DeckBlocks.GetFilter() ? EUmInspectSource::Discard
                                                                                         : EUmInspectSource::DeckRow));
  InspectCard(Row->AsCardView());
  InspectedHandIndex = -1;
  DiscardBrowserIndex = -1;
  InspectedSource = 3;  // the deck panel
  FS08Trace::Write(FString::Printf(TEXT("DECK panel row inspect side=%s"), S09DeckPanel::SideName(Side)));
  RefreshHud();
}

bool AS08FlowGameMode::UmHudCursorOverDeckPanel(float X, float Y) const {
  const UUmHudDeckPanel* Panel = UmHud.IsValid() && UmHud->bLayout ? UmHud->DeckBlocks.GetPanel() : nullptr;
  const float Px = Panel && UmHud->Layout.PxPerSu > 0.0f ? UmHud->Layout.PxPerSu : 1.0f;
  return Panel && Panel->ContainsSu(FVector2D(X / Px, Y / Px) - UmHud->OriginSu);
}
