// VS-4 V4 (H13) SC-21...SC-23 / CP-22 (S08/UI/UmScreenInspect.h) and CP-21 (CUE-006 played-card flash): card & deck
// inspect modal and flash cue lifecycle on the game-mode side.
#include "S08FlowGameMode.h"

#include "S08FlowGameModeUmHudInternal.h"
#include "S08IconMotion.h"
#include "S08TraceLog.h"
#include "UI/UmCardWidget.h"
#include "UI/UmHudHand.h"
#include "UI/UmHudLog.h"
#include "UI/UmHudRoot.h"
#include "UI/UmHudSourceSlot.h"
#include "UI/UmScreenInspect.h"
#include "UI/UmScreenRouter.h"
#include "UI/UmWorldLayer.h"
#include "Components/Overlay.h"
#include "Components/OverlaySlot.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "InputCoreTypes.h"

void AS08FlowGameMode::BuildUmInspect() {
  if (!UmHud.IsValid() || !UmHudRoot || !UmHudRoot->Modals) return;
  FUmHudRuntime& R = *UmHud;
  if (R.Blocks.IsSlate(FName(TEXT("inspect")))) {
#if !UE_BUILD_SHIPPING
    ArtHud.PendingTrace.Add(TEXT("HUD-INSPECT-UMG impl=slate reason=-S08SlateHud=inspect"));
#endif
    return;
  }
  UUmScreenInspect* S = CreateWidget<UUmScreenInspect>(UmHudRoot, UUmScreenInspect::WidgetClass());
  if (!S) {
    ArtHud.PendingTrace.Add(TEXT("HUD-INSPECT-UMG impl=umg created=0 reason=create-failed"));
    return;
  }
  if (UOverlaySlot* O = UmHudRoot->Modals->AddChildToOverlay(S)) {
    O->SetHorizontalAlignment(HAlign_Fill);
    O->SetVerticalAlignment(VAlign_Fill);
  }
  R.Inspect = S;
  TWeakObjectPtr<AS08FlowGameMode> WeakThis(this);
  UUmScreenInspect::FInput In;
  In.OnClose = [WeakThis](const TCHAR* Why) {
    AS08FlowGameMode* Self = WeakThis.Get();
    if (!Self || !Self->UmHud.IsValid()) return;
    // read-only: closing clears the inspect state, nothing is sent (UI-INP-006)
    Self->bInspecting = false;
    Self->InspectedHandIndex = -1;
    Self->UmHud->bInspectDeck = false;
    Self->UmHud->InspectKey.Reset();
    FS08Trace::Write(FString::Printf(TEXT("INSPECT close why=%s"), Why));
    Self->RefreshHud();
  };
  In.OnPage = [WeakThis](int32 DeckIndex) {
    AS08FlowGameMode* Self = WeakThis.Get();
    if (!Self) return;
    // CRD-INSPECT-PAGE rides on a new inspected id (TickAudio); the deck model stays the grid's
    Self->InspectedCard = FS09CardView();
    Self->InspectedCard.InstanceId = DeckIndex >= 0 ? FString::Printf(TEXT("grid:%d"), DeckIndex) : FString(TEXT("grid"));
    FS08Trace::Write(FString::Printf(TEXT("INSPECT page index=%d"), DeckIndex));
  };
  S->SetInput(HudPress, MoveTemp(In));
  if (UUmScreenRouter* Router = UmHudRoot->EnsureScreenRouter()) {
    Router->RegisterGameInspect(S);
    Router->AddLeaveHook(FName(TEXT("hud-inspect")), [WeakThis](const TCHAR* /*Reason*/) {
      AS08FlowGameMode* Self = WeakThis.Get();
      if (!Self || !Self->UmHud.IsValid()) return;
      Self->bInspecting = false;
      Self->InspectedHandIndex = -1;
      Self->UmHud->bInspectDeck = false;
      Self->UmHud->InspectKey.Reset();
      Self->UmHud->InspectSeenHead.Reset();
    });
    Router->AddNewMatchHook(FName(TEXT("hud-feed")), [WeakThis](const FString& GameId) {
      AS08FlowGameMode* Self = WeakThis.Get();
      if (!Self || !Self->UmHud.IsValid()) return;
      FUmHudRuntime& HudRt = *Self->UmHud;
      Self->bInspecting = false;
      Self->InspectedHandIndex = -1;
      HudRt.bInspectDeck = false;
      HudRt.InspectKey.Reset();
      HudRt.InspectSeenHead.Reset();
      if (!GameId.IsEmpty() && GameId != HudRt.FeedGameId) {
        if (!HudRt.FeedGameId.IsEmpty()) {
          if (UUmHudLog* L = HudRt.Feed.GetLog()) L->Clear();
          HudRt.SeqTurns.Reset();
          FS08Trace::Write(FString::Printf(TEXT("HUD-LOG clear game=%s"), *GameId));
        }
        HudRt.FeedGameId = GameId;
      }
    });
  }
  FString Missing;
  ArtHud.PendingTrace.Add(FString::Printf(TEXT("HUD-INSPECT-UMG impl=umg created=1 source=%s parts=%d missing=%s"), *S->SourceName(),
                                          S->HasAllParts(&Missing) ? 1 : 0, Missing.IsEmpty() ? TEXT("-") : *Missing));
}

bool AS08FlowGameMode::UmInspectOnUmg() const { return UmHud.IsValid() && UmHud->Inspect.IsValid(); }

bool AS08FlowGameMode::UmInspectShown() const { return UmInspectOnUmg() && UmHud->Inspect->IsOpen(); }

FUmInspectContext AS08FlowGameMode::UmInspectContextNow() const {
  FUmInspectContext C;
  C.Own = Hud.ViewerPanel();
  C.Opp = Hud.OpponentPanel();
  if (C.Own) {
    C.OwnHero = UmWorldLayer::DisplayNameOf(PlayerHeroName(C.Own->PlayerId));
    C.OwnSlug = S08UmHudInternal::DeckHeroSlug(MatchState.Fighters, C.Own->PlayerId);
  }
  if (C.Opp) {
    C.OppHero = UmWorldLayer::DisplayNameOf(PlayerHeroName(C.Opp->PlayerId));
    C.OppSlug = S08UmHudInternal::DeckHeroSlug(MatchState.Fighters, C.Opp->PlayerId);
  }
  C.Lists = &DeckLists;
  return C;
}

void AS08FlowGameMode::NoteUmInspectSource(uint8 Source) {
  if (UmHud.IsValid()) UmHud->InspectSourceNext = static_cast<EUmInspectSource>(Source);
}

void AS08FlowGameMode::OpenUmInspectDeck(bool bOwnSide) {
  // SC-23: «Весь состав» of the deck panel - the grid of that side's deck list (catalogue order, F-05)
  if (!UmInspectOnUmg()) return;
  const FUmInspectModel M = UmInspect::FromDeck(bOwnSide, EUmInspectSource::DeckAll, UmInspectContextNow());
  if (M.Mode != EUmInspectMode::Deck) {
    FS08Trace::Write(TEXT("INSPECT deck refused why=no-list"));
    return;
  }
  UmHud->bInspectDeck = true;
  UmHud->bInspectDeckOwn = bOwnSide;
  UmHud->InspectSourceNext = EUmInspectSource::DeckAll;
  UmHud->InspectKey.Reset();
  InspectedCard = FS09CardView();
  InspectedCard.InstanceId = TEXT("grid");
  InspectedHandIndex = -1;
  bInspecting = true;
  RefreshHud();
}

void AS08FlowGameMode::HandleUmLogInspect(const FString& CardId) {
  // 04 §1.7: a log line opens its card - the catalogue card of whichever deck list has it (public, gameDeckLists)
  for (const FS09DeckList& List : DeckLists) {
    const FS09DeckListCard* C = List.Cards.FindByPredicate([&CardId](const FS09DeckListCard& X) { return X.CardId == CardId; });
    if (!C) continue;
    NoteUmInspectSource(static_cast<uint8>(EUmInspectSource::Log));
    InspectCard(UmInspect::DeckCardView(*C));
    InspectedHandIndex = -1;
    DiscardBrowserIndex = -1;
    InspectedSource = 3;
    RefreshHud();
    return;
  }
}

void AS08FlowGameMode::TickUmInspect() {
  if (!UmInspectOnUmg() || !UmHud->bLayout) return;
#if !UE_BUILD_SHIPPING
  TickUmInspectShots();  // VS-4 V4 evidence (opt-in -S08InspectShots)
#endif
  FUmHudRuntime& R = *UmHud;
  UUmScreenInspect* S = R.Inspect.Get();
  S->ApplyCanvas(R.Layout.CanvasSu, R.Layout.bClassS, R.Layout.PxPerSu);
  // AUD-P0-26 / ROAD-02 (Contract 2.3): close INSPECT whenever a higher-priority modal (Reconnect / Aborted / GameOver / Pause) is active
  const UUmScreenRouter* Router = UmHudRoot ? UmHudRoot->GetScreenRouter() : nullptr;
  const FUmModalState ModalState =
      Router ? Router->QueryModalState(Hud.bGameOver, IsResultScreenShown(), Flow.IsValid() && Flow->IsRoomAborted(), UmPauseShown(),
                                       UmEndHoldsRoute())
             : FUmModalState{UmEndOwnsInput(), Hud.bGameOver, IsResultScreenShown(), Flow.IsValid() && Flow->IsRoomAborted(),
                             UmHudRoot && UmHudRoot->IsConfirmOpen(), UmHudRoot ? UmHudRoot->GetConfirmOwnerUiId() : FString(),
                             UmPauseShown(), S->IsOpen(), UmFlowScreensCoverLegacy()};
  const bool bHigherModal = ModalState.IsEndBlockingLowerModals() || ModalState.bPauseShown;
  if (bHigherModal && bInspecting) {
    bInspecting = false;
    R.bInspectDeck = false;
  }
  // the live match only (the result screen takes the picture)
  const bool bWant = bInspecting && Hud.bValid && !bHigherModal;
  if (!bWant) {
    if (S->IsOpen()) S->Close(TEXT("owner"));
    R.InspectKey.Reset();
    return;
  }
  const FString Key = R.bInspectDeck ? FString::Printf(TEXT("deck:%d"), R.bInspectDeckOwn ? 1 : 0)
                                     : FString::Printf(TEXT("card:%s|%s|%d"), *InspectedCard.InstanceId, *InspectedCard.CardId,
                                                       InspectedCard.bHidden ? 1 : 0);
  if (S->IsOpen() && Key == R.InspectKey) return;
  const FUmInspectContext Ctx = UmInspectContextNow();
  EUmInspectSource Source = R.InspectSourceNext.IsSet() ? R.InspectSourceNext.GetValue()
                            : InspectedSource == 0      ? EUmInspectSource::Hand
                            : InspectedSource == 3      ? EUmInspectSource::DeckRow
                                                        : EUmInspectSource::Discard;
  R.InspectSourceNext.Reset();
  FUmInspectModel M = R.bInspectDeck ? UmInspect::FromDeck(R.bInspectDeckOwn, Source, Ctx) : UmInspect::FromCard(InspectedCard, Source, Ctx);
  if (R.bInspectDeck && M.Mode != EUmInspectMode::Deck) {
    bInspecting = false;
    R.bInspectDeck = false;
    return;
  }
  R.InspectKey = Key;
  S->Open(M);
  FS08Trace::Write(UmInspect::OpenLine(M));
}

bool AS08FlowGameMode::UmInspectOwnsInput() {
  if (!UmInspectOnUmg() || !Flow.IsValid() || Flow->GetStage() != ES08Stage::Started) return false;
  // AUD-P0-26 / ROAD-02 (Contract 2.3): yield to higher-priority modals (Reconnect / Aborted / GameOver / Pause)
  UUmScreenInspect* S = UmHud->Inspect.Get();
  const UUmScreenRouter* Router = UmHudRoot ? UmHudRoot->GetScreenRouter() : nullptr;
  const FUmModalState ModalState =
      Router ? Router->QueryModalState(Hud.bGameOver, IsResultScreenShown(), Flow->IsRoomAborted(), UmPauseShown(), UmEndHoldsRoute())
             : FUmModalState{UmEndOwnsInput(), Hud.bGameOver, IsResultScreenShown(), Flow->IsRoomAborted(),
                             UmHudRoot && UmHudRoot->IsConfirmOpen(), UmHudRoot ? UmHudRoot->GetConfirmOwnerUiId() : FString(),
                             UmPauseShown(), S && S->IsOpen(), UmFlowScreensCoverLegacy()};
  const bool bHigherModal = ModalState.IsEndBlockingLowerModals() || ModalState.bPauseShown;
  if (bHigherModal) {
    if (S && S->IsOpen()) S->Close(TEXT("modal-priority"));
    bInspecting = false;
    UmHud->bInspectDeck = false;
    return false;
  }
  APlayerController* PC = GetWorld() ? GetWorld()->GetFirstPlayerController() : nullptr;
  if (!PC) return false;
  if (S->IsOpen()) {
    // 04 §1: the input outside a modal is closed - its keys are the modal's, nothing reaches the board or a command
    for (const FKey& K : {EKeys::Escape, EKeys::I, EKeys::Tab, EKeys::BackSpace}) {
      if (PC->WasInputKeyJustPressed(K)) S->HandleKey(K);
    }
    return true;
  }
  if (IsResultScreenShown() || !Hud.bValid) return false;
  // the slot card (HitTestInvisible: the field click passes through it) - a right click on it opens the inspector
  float MX = 0.0f, MY = 0.0f;
  const UUmHudSourceSlot* Slot = UmHud->Slot.Get();
  if (Slot && PC->WasInputKeyJustPressed(EKeys::RightMouseButton) && PC->GetMousePosition(MX, MY)) {
    const float Px = UmHud->Layout.PxPerSu > 0.0f ? UmHud->Layout.PxPerSu : 1.0f;
    const FBox2D Rect = Slot->CardRectSu();
    if (Rect.bIsValid && Rect.IsInside(FVector2D(MX / Px, MY / Px) - UmHud->OriginSu)) {
      const FUmSlotModel& M = Slot->GetModel();
      FS09CardView Card = M.Card;
      if (!M.bFace) {
        Card = FS09CardView();  // QA-005: a back in the slot opens the hidden card, nothing of its face
        Card.bHidden = true;
        Card.CardId = TEXT("hidden");
      }
      NoteUmInspectSource(static_cast<uint8>(EUmInspectSource::Slot));
      InspectCard(Card);
      InspectedHandIndex = -1;
      DiscardBrowserIndex = -1;
      RefreshHud();
      return true;
    }
  }
  // the key I: the selected card of the hand, else the hovered one (04 §1.7); nothing selected - the key does nothing
  if (PC->WasInputKeyJustPressed(EKeys::I)) {
    const FS09PlayerPanel* Own = Hud.ViewerPanel();
    const UUmHudHand* Hand = UmHud->Hand.Get();
    int32 Index = INDEX_NONE;
    if (Hand) {
      const TArray<FUmHandCardModel>& Cards = Hand->GetModel().Cards;
      Index = Cards.IndexOfByPredicate([](const FUmHandCardModel& C) { return C.bSelected; });
      if (Index == INDEX_NONE) Index = Hand->GetHoverIndex();
    }
    if (Own && Own->Cards.IsValidIndex(Index)) {
      NoteUmInspectSource(static_cast<uint8>(EUmInspectSource::Key));
      InspectCard(Own->Cards[Index]);
      InspectedHandIndex = Index;
      InspectedSource = 0;
      RefreshHud();
    } else {
      FS08Trace::Write(TEXT("INSPECT key-i nothing-selected"));
    }
    return true;
  }
  return false;
}

void AS08FlowGameMode::UmNoteCardFlashes(const TArray<float>& Flashes, int32 Seq) {
  // VS-4 CP-21 (G-CUE): one CUE-006 show per seq on the game clock; a new play cuts the running one (replace)
  if (!UmHud.IsValid() || Flashes.Num() == 0) return;
  FUmHudRuntime& R = *UmHud;
  if (Seq == R.FlashSeq) return;
  const int64 Now = NowMs();
  if (R.FlashDoneMs >= 0) {
    FS08Trace::Write(UmCardWidget::FlashDoneLine(R.FlashSeq, Now, Now - R.FlashStartMs, TEXT("replace")));
  }
  float Ms = 0.0f;
  for (const float F : Flashes) Ms = FMath::Max(Ms, F);
  R.FlashSeq = Seq;
  R.FlashStartMs = Now;
  R.FlashDoneMs = Now + static_cast<int64>(FMath::RoundToInt(Ms));
  FS08Trace::Write(UmCardWidget::FlashCueLine(Seq, Now, S08IconMotion::IsReducedMotion()));
}

void AS08FlowGameMode::TickUmCardFlashCue() {
  if (!UmHud.IsValid() || UmHud->FlashDoneMs < 0) return;
  FUmHudRuntime& R = *UmHud;
  const int64 Now = NowMs();
  if (Now < R.FlashDoneMs) return;
  FS08Trace::Write(UmCardWidget::FlashDoneLine(R.FlashSeq, Now, Now - R.FlashStartMs));
  R.FlashDoneMs = -1;
}
