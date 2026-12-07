// VS-4 HB-35 / HB-37 (S08/UI/UmHudPending.h, S08/UI/UmHudSourceSlot.h): deferred choices (PENDING) and source card
// slot (SLOT) on the game-mode side.
#include "S08FlowGameMode.h"

#include "S08ArtLook.h"
#include "S08BoardActor.h"
#include "S08FlowGameModeUmHudInternal.h"
#include "S08TraceLog.h"
#include "UI/UmCardMedia.h"
#include "UI/UmCardWidget.h"
#include "UI/UmGameHud.h"
#include "UI/UmHudCombatCenter.h"
#include "UI/UmHudHand.h"
#include "UI/UmHudPending.h"
#include "UI/UmHudRoot.h"
#include "UI/UmHudSourceSlot.h"
#include "UI/UmHudStatusLine.h"
#include "UI/UmHudTheme.h"
#include "UI/UmScreenInspect.h"
#include "UI/UmText.h"
#include "UI/UmWorldLayer.h"

void AS08FlowGameMode::BuildUmPending() {
  UUmGameHud* Game = UmHudRoot ? UmHudRoot->GetGameHud() : nullptr;
  if (!UmHud.IsValid() || !Game) return;
  FUmHudRuntime& R = *UmHud;
  TWeakObjectPtr<AS08FlowGameMode> WeakThis(this);
  // every press answers in the frame of its release (UI-INP-011), then the game mode acts
  auto Answer = [WeakThis](const FS09HudPressOutcome& Outcome, TFunction<void(AS08FlowGameMode&)> Act) {
    if (AS08FlowGameMode* Self = WeakThis.Get()) {
      Self->HandleHudPressOutcome(Outcome, TFunction<FS09Reason()>(), [WeakThis, Act]() {
        if (AS08FlowGameMode* S = WeakThis.Get()) Act(*S);
      });
    }
  };
  if (R.Blocks.IsSlate(FName(TEXT("pending")))) {
#if !UE_BUILD_SHIPPING
    ArtHud.PendingTrace.Add(TEXT("HUD-PENDING-UMG impl=slate reason=-S08SlateHud=pending"));
#endif
  } else {
    UUmHudPending* P = CreateWidget<UUmHudPending>(Game, UUmHudPending::WidgetClass());
    if (!P || !Game->SetBlock(EUmGameSlot::Pending, P)) {
      ArtHud.PendingTrace.Add(TEXT("HUD-PENDING-UMG impl=umg created=0 reason=create-failed"));
    } else {
      R.Pending = P;
      UUmHudPending::FCallbacks C;
      // «Подтвердить» / «Атаковать с BOOST»: the same command as Enter (the hand-limit discard: its draft)
      C.OnConfirm = [Answer](const FS09HudPressOutcome& O) {
        Answer(O, [](AS08FlowGameMode& S) {
          if (S.CanChooseAliceStartStance() && !S.bAliceStanceCollapsed) {
            S.ConfirmAliceStartStance();
          } else if (S.CommandUi.Mode == ES09CommandMode::DiscardDraft) {
            S.ConfirmDraft();
          } else {
            S.ConfirmCombat();
          }
        });
      };
      C.OnSecondary = [Answer](const FS09HudPressOutcome& O) { Answer(O, [](AS08FlowGameMode& S) { S.AttackWithoutAbilityBoostCommand(); }); };
      C.OnStay = [Answer](const FS09HudPressOutcome& O) { Answer(O, [](AS08FlowGameMode& S) { S.StayPendingInPlaceCommand(); }); };
      C.OnDecline = [Answer](const FS09HudPressOutcome& O) { Answer(O, [](AS08FlowGameMode& S) { S.DeclinePendingChoiceCommand(); }); };
      C.OnBack = [Answer](const FS09HudPressOutcome& O) { Answer(O, [](AS08FlowGameMode& S) { S.UmPendingEscape(); }); };
      C.OnToggle = [Answer](const FS09HudPressOutcome& O) {
        Answer(O, [](AS08FlowGameMode& S) {
          if (S.CanChooseAliceStartStance()) {
            S.bAliceStanceCollapsed = !S.bAliceStanceCollapsed;
            S.RefreshHud();
            return;
          }
          S.TogglePendingCollapseCommand();
        });
      };
      C.OnOption = [Answer](const FS09HudPressOutcome& O, int32 Index) {
        Answer(O, [Index](AS08FlowGameMode& S) {
          if (S.CanChooseAliceStartStance() && !S.bAliceStanceCollapsed) {
            if (Index == 0 || Index == 1) {
              S.AliceStanceOptionIndex = Index;
              FS08Trace::Write(FString::Printf(TEXT("HUD-PENDING alice-stance option=%d"), Index));
              S.RefreshHud();
            }
            return;
          }
          FString Reason;
          if (S.CommandUi.IsPendingMovePlace() && S.CommandUi.PendingChoice.bRestoreFullHealth) {
            TArray<FString> Legal;
            S.CommandUi.PendingLegalFighters(S.MatchState.Fighters, Legal);
            if (Legal.Num() > 1 && Legal.IsValidIndex(Index) && S.CommandUi.PendingFighterId.IsEmpty() &&
                S.CommandUi.SelectPendingFighter(Legal[Index], S.EffectiveSnapshot(), S.MatchState.Fighters, Reason)) {
              S.CommandUi.PendingCells = S.CommandUi.ComputePendingCells(S.EffectiveSnapshot(), S.MatchState.BoardModel, S.MatchState.Fighters);
              if (S.BoardActor) S.BoardActor->SetSelectedFighter(Legal[Index], S.CommandUi.PendingCells);
              FS08Trace::Write(FString::Printf(TEXT("HUD-PENDING revive fighter=%s"), *Legal[Index]));
              S.RefreshHud();
            }
            return;
          }
          const bool bOk = S.CommandUi.SelectPendingOption(Index, Reason);
          FS08Trace::Write(FString::Printf(TEXT("HUD-PENDING option=%d ok=%d"), Index, bOk ? 1 : 0));
          if (!bOk) {
            FFormatNamedArguments ToastArgs;
            ToastArgs.Add(TEXT("reason"), FText::FromString(Reason));
            S.Toast = UmText::Format(EUmTable::Hud, TEXT("hud.toast.option_rejected"), ToastArgs).ToString();
            S.ToastUntil = S.Elapsed + 3.0f;
          }
          S.RefreshHud();
        });
      };
      C.OnCard = [Answer](const FS09HudPressOutcome& O, const FString& InstanceId) {
        Answer(O, [InstanceId](AS08FlowGameMode& S) {
          // UIBUG-003: view-only opponent hand inspection never triggers a pick error toast on click.
          if (S.CommandUi.Mode == ES09CommandMode::PendingChoice &&
              S.CommandUi.PendingChoice.CardChoice == TEXT("INSPECT_OPPONENT_HAND")) {
            return;
          }
          FString Reason;
          const bool bOk = S.CommandUi.TogglePendingCard(InstanceId, S.EffectiveSnapshot(), Reason);
          FS08Trace::Write(FString::Printf(TEXT("HUD-PENDING card toggle ok=%d picked=%d"), bOk ? 1 : 0, S.CommandUi.PendingCardIds.Num()));
          if (!bOk) {
            FFormatNamedArguments ToastArgs;
            ToastArgs.Add(TEXT("reason"), FText::FromString(Reason));
            S.Toast = UmText::Format(EUmTable::Hud, TEXT("hud.toast.pick_rejected"), ToastArgs).ToString();
            S.ToastUntil = S.Elapsed + 3.0f;
          }
          S.RefreshHud();
        });
      };
      C.OnStep = [Answer](const FS09HudPressOutcome& O, int32 Delta) {
        Answer(O, [Delta](AS08FlowGameMode& S) {
          const FS08PendingEffect& Head = S.CommandUi.PendingChoice;
          if (Head.Type != TEXT("CHOOSE_ONE") || Head.Mode != TEXT("NUMBER") || Head.Options.IsEmpty()) return;
          const int32 Value = FMath::Clamp(FMath::Max(0, S.CommandUi.PendingOptionIndex) + Delta, 0, Head.Options.Num() - 1);
          FString Reason;
          if (S.CommandUi.SelectPendingOption(Value, Reason)) {
            FS08Trace::Write(FString::Printf(TEXT("HUD-PENDING number selected=%d"), Value));
            S.RefreshHud();
          }
        });
      };
      C.OnInspect = [WeakThis](const FS09CardView& Card) {
        AS08FlowGameMode* Self = WeakThis.Get();
        if (!Self || Card.bHidden) return;
        Self->NoteUmInspectSource(static_cast<uint8>(EUmInspectSource::Pending));
        Self->InspectCard(Card);
        Self->InspectedHandIndex = -1;
        Self->DiscardBrowserIndex = -1;
        Self->RefreshHud();
      };
      P->SetInput(HudPress, MoveTemp(C));
      FString Missing;
      ArtHud.PendingTrace.Add(FString::Printf(TEXT("HUD-PENDING-UMG impl=umg created=1 source=%s parts=%d missing=%s"),
                                              *P->WidgetSourceName(), P->HasAllParts(&Missing) ? 1 : 0,
                                              Missing.IsEmpty() ? TEXT("-") : *Missing));
    }
  }
  if (R.Blocks.IsSlate(FName(TEXT("slot")))) {
#if !UE_BUILD_SHIPPING
    ArtHud.PendingTrace.Add(TEXT("HUD-SLOT-UMG impl=slate reason=-S08SlateHud=slot"));
#endif
    return;
  }
  UUmHudSourceSlot* W = CreateWidget<UUmHudSourceSlot>(Game, UUmHudSourceSlot::WidgetClass());
  if (!W || !Game->SetBlock(EUmGameSlot::SourceSlot, W)) {
    ArtHud.PendingTrace.Add(TEXT("HUD-SLOT-UMG impl=umg created=0 reason=create-failed"));
    return;
  }
  R.Slot = W;
  FString Missing;
  ArtHud.PendingTrace.Add(FString::Printf(TEXT("HUD-SLOT-UMG impl=umg created=1 source=%s parts=%d missing=%s"), *W->SourceName(),
                                          W->HasAllParts(&Missing) ? 1 : 0, Missing.IsEmpty() ? TEXT("-") : *Missing));
}

bool AS08FlowGameMode::UmPendingOwnsCommandPanel() const {
  return UmHud.IsValid() && UmHud->Pending.IsValid() && !S08ArtLook::S08Markers();
}

bool AS08FlowGameMode::UmSlotOnUmg() const { return UmHud.IsValid() && UmHud->Slot.IsValid(); }

FString AS08FlowGameMode::UmPendingSourceName() const {
  if (!UmHud.IsValid() || !CommandUi.bHasPendingChoice || UmHud->PendingHeadId != CommandUi.PendingChoice.Id) return FString();
  return UmHud->PendingTitle;
}

bool AS08FlowGameMode::UmPendingEscape() {
  // UIBUG-010: Esc clears selected option or collapses Alice start-of-game stance modal.
  if (CanChooseAliceStartStance() && !bAliceStanceCollapsed) {
    if (AliceStanceOptionIndex >= 0) {
      AliceStanceOptionIndex = -1;
      PlayScreenSound(FName(TEXT("UI-BTN-BACK")));
      RefreshHud();
      return true;
    }
    bAliceStanceCollapsed = true;
    RefreshHud();
    return true;
  }
  // 04 §2.8 / HB-35 p. 4: Esc - «Назад» when the open own choice has one, why.choice.required (CUE-004) when it is
  // mandatory; an optional choice without a step back keeps the old Esc (the selection clears)
  if (!UmHud.IsValid() || !UmHud->Pending.IsValid() || CommandUi.Mode != ES09CommandMode::PendingChoice ||
      !CommandUi.bHasPendingChoice) {
    return false;
  }
  const UUmHudPending* P = UmHud->Pending.Get();
  if (P->GetModel().bBack) {
    if (CommandUi.IsPendingMovePlace() && CommandUi.PendingChoice.bRestoreFullHealth) {
      CommandUi.PendingFighterId.Reset();
      CommandUi.bPendingCellSet = false;
      CommandUi.PendingCells.Reset();
      if (BoardActor) BoardActor->SetSelectedFighter(FString(), CommandUi.PendingCells);
    } else {
      CommandUi.PendingOptionIndex = -1;
    }
    FS08Trace::Write(FString::Printf(TEXT("HUD-PENDING back id=%s"), *CommandUi.PendingChoice.Id));
    PlayScreenSound(FName(TEXT("UI-BTN-BACK")));
    RefreshHud();
    return true;
  }
  if (!CommandUi.PendingChoice.bOptional) {
    FS08Trace::Write(FString::Printf(TEXT("HUD-PENDING esc refused id=%s why=why.choice.required"), *CommandUi.PendingChoice.Id));
    ShowReason(FS09Reason::Make(TEXT("why.choice.required")), 3.0f);
    return true;
  }
  return false;
}

void AS08FlowGameMode::RefreshUmPending() {
  if (!UmHud.IsValid() || !UmHud->bLayout) return;
  FUmHudRuntime& R = *UmHud;
  UUmHudPending* P = R.Pending.Get();
  if (!P) return;
  // 2026-10-15 playtest (GD-035 / GD-047): a choice of mine that opens while the card inspector covers the screen (the
  // start-of-turn ability) stayed hidden under it - a new own head closes the inspector once; reopening it is the
  // player's call
  {
    // also the defense window and the hand-limit discard: every window that waits on me
    FString Head;
    if (CommandUi.Mode == ES09CommandMode::PendingChoice && CommandUi.bHasPendingChoice) {
      Head = CommandUi.PendingChoice.Id;
    } else if (CommandUi.Mode == ES09CommandMode::CombatDefense) {
      Head = TEXT("defense:") + CommandUi.Combat.AttackerId + TEXT(">") + CommandUi.Combat.TargetFighterId;
    } else if (CommandUi.Mode == ES09CommandMode::DiscardDraft) {
      Head = FString::Printf(TEXT("discard:%d"), Hud.SequenceNumber);
    }
    if (!Head.IsEmpty() && Head != R.InspectSeenHead) {
      R.InspectSeenHead = Head;
      if (UUmScreenInspect* S = R.Inspect.Get()) {
        if (S->IsOpen()) S->Close(TEXT("choice"));
      }
    }
  }
  UmHudPending::FUmPendingInput In;
  const bool bAborted = Flow.IsValid() && Flow->GetStage() == ES08Stage::Started && Flow->IsRoomAborted();
  In.bLive = Flow.IsValid() && Hud.bValid && !Hud.bGameOver && !bAborted && !IsResultScreenShown();
  In.ViewerId = ViewerIdNow();
  In.Ui = &CommandUi;
  In.Presenter = &PendingPresenter;
  In.bCombatStaging = MatchPresentation->CombatStage.IsActive();
  In.bHeldBySlot = MatchPresentation->CardSlot.HoldsEffect() &&
                   (CommandUi.Mode == ES09CommandMode::PendingChoice || CommandUi.Mode == ES09CommandMode::DiscardDraft);
  const UUmHudStatusLine* Status = R.TopStrip.GetStatus();
  In.bStatusSaysOpp = Status && Status->IsShown() && !UmHudBlockOnSlate(TEXT("status"));
  In.BusyWhy = HudBusyReason();
  In.bRu = UmCardMedia::PreferredLang() != TEXT("en");
  if (CommandUi.Mode == ES09CommandMode::PendingChoice && CommandUi.Combat.bPresent && CommandUi.Combat.bHasTimeoutAt) {
    // past the deadline the server applies the default any moment - no «осталось 0 с» standing on the panel
    const int32 Left = FMath::CeilToInt(CommandUi.Combat.SecondsUntilDeadline());
    In.DeadlineSec = Left > 0 ? Left : -1;
  }
  // the source card: the catalog cards of both deck lists (gameDeckLists, public), the own hand and both piles
  for (const FS09DeckList& List : DeckLists) {
    for (const FS09DeckListCard& Card : List.Cards) {
      FS09CardView V;
      V.CardId = Card.CardId;
      V.Name = Card.Name;
      V.NameRu = Card.NameRu;
      V.CardType = Card.CardType;
      V.Text = Card.Text;
      V.TextRu = Card.TextRu;
      V.BannerName = Card.BannerName;
      In.Known.Add(V);
    }
  }
  for (const FS09PlayerPanel* Panel : {Hud.ViewerPanel(), Hud.OpponentPanel()}) {
    if (!Panel) continue;
    In.HeroNames.Add(Panel->PlayerId, PlayerHeroName(Panel->PlayerId));
    In.Known.Append(Panel->Cards);
    In.Known.Append(Panel->Discard);
  }
  const FS08PendingEffect* Head = CommandUi.Mode == ES09CommandMode::PendingChoice && CommandUi.bHasPendingChoice
                                      ? &CommandUi.PendingChoice
                                      : (CommandUi.PendingQueue.Num() > 0 ? &CommandUi.PendingQueue[0] : nullptr);
  if (Head) {
    for (const FS09PlayerPanel* Panel : {Hud.ViewerPanel(), Hud.OpponentPanel()}) {
      if (Panel && Panel->PlayerId == Head->PlayerId) In.OwnerDiscard = Panel->Discard;
    }
  }
  if (Head && !Head->CardOwnerId.IsEmpty()) {
    In.OwnHeroSlug = S08UmHudInternal::DeckHeroSlug(MatchState.Fighters, Head->CardOwnerId);
  } else if (const FS09PlayerPanel* Own = Hud.ViewerPanel()) {
    In.OwnHeroSlug = S08UmHudInternal::DeckHeroSlug(MatchState.Fighters, Own->PlayerId);
  }
  if (CommandUi.Mode == ES09CommandMode::PendingChoice && Flow.IsValid()) {
    const FS08Snapshot& Snap = EffectiveSnapshot();
    const FS09PendingMovePrompt Move = CommandUi.DescribePendingMovePlace(MatchState.BoardModel, MatchState.Fighters);
    if (Move.bValid) {
      In.MovePrompt = Move.Prompt;
      In.bCanStay = Move.bCanStay;
    }
    if (CommandUi.IsPendingMovePlace() && CommandUi.PendingChoice.bRestoreFullHealth) {
      TArray<FString> Legal;
      CommandUi.PendingLegalFighters(MatchState.Fighters, Legal);
      for (const FString& Id : Legal) {
        const FS08BoardFighter* Fighter = FindFighter(Id);
        In.ReviveLabels.Add(Fighter ? UmWorldLayer::DisplayName(*Fighter).ToString() : Id);
      }
    }
    TArray<FString> Pool;
    int32 Need = 0;
    if (CommandUi.PendingCardPickPlan(Snap, Pool, Need)) In.PickNeed = Need;
    CommandUi.PendingRevealedCards(In.Revealed);
    // the toast's «В прошлый раз: {choice}»: the fighter, else the space, else the option - as the UI names them
    if (const FS09PendingVariant* Last = PendingPresenter.Remembered()) {
      if (!Last->FighterId.IsEmpty()) {
        if (const FS08BoardFighter* F = FindFighter(Last->FighterId)) In.RememberedChoice = UmWorldLayer::DisplayName(*F).ToString();
      }
      if (In.RememberedChoice.IsEmpty() && Last->bHasCell) In.RememberedChoice = MatchState.BoardModel.CellLabel(Last->CellX, Last->CellY);
      if (In.RememberedChoice.IsEmpty() && Last->OptionIndex >= 0) {
        for (const FS08PendingOption& O : CommandUi.PendingChoice.Options) {
          if (O.Index == Last->OptionIndex) In.RememberedChoice = UmHudPending::ChoiceLabel(CommandUi.PendingChoice, O, In.bRu);
        }
      }
    }
  }
  In.bAliceStanceChoice = CanChooseAliceStartStance();
  In.bAliceStanceCollapsed = bAliceStanceCollapsed;
  In.AliceStanceSelected = AliceStanceOptionIndex;
  const FUmPendingModel M = UmHudPending::Gather(In);
  R.PendingHeadId = M.HeadId;
  R.PendingTitle = M.Title;
  // ---- the frame: CENTER, under a shown STATUS and a shown combat centre (ВР-VS4-06) ----
  FUmPendingFrame F;
  F.bClassS = R.Layout.bClassS;
  F.PxPerSu = R.Layout.PxPerSu;
  F.CanvasSu = R.Layout.CanvasSu;
  const FBox2D Center = R.Layout.Rect(EUmHudBlock::Center);
  float Top = Center.bIsValid ? static_cast<float>(Center.Min.Y) : (F.bClassS ? 64.0f : 80.0f);
  if (Status && Status->IsShown() && !R.Layout.bTable) {
    // HUD v2: + the 8 su the choice plate's marble rim grows outward (UUmHudPending), so the two frames never touch
    const float RimGap = UUmHudTheme::Get().HasTextureSkin(TEXT("hud.status.banner")) ? 16.0f : 8.0f;
    Top = FMath::Max(Top, static_cast<float>(R.Layout.Rect(EUmHudBlock::Status).Min.Y) + static_cast<float>(Status->GetBodySizeSu().Y) + RimGap);
  }
  if (const UUmHudCombatCenter* Centre = R.Combat.GetCenter()) {
    if (UmGameHudSlots::ShownByProperty(Centre) && M.View != EUmPendingView::Modal) {
      const FBox2D CR = Centre->PanelRectSu();
      if (CR.bIsValid) Top = FMath::Max(Top, static_cast<float>(CR.Max.Y) + 8.0f);
    }
  }
  F.TopSu = Top;
  F.ModalWidthSu = F.bClassS ? 560.0f : 640.0f;
  F.ModalCapSu = F.bClassS ? 360.0f : (R.Layout.bTall ? 420.0f : 380.0f);
  const FBox2D SlotRect = R.Layout.Rect(EUmHudBlock::SourceSlot);
  F.BandLeftSu = SlotRect.bIsValid ? static_cast<float>(SlotRect.Max.X) + 8.0f : 0.0f;
  float Right = static_cast<float>(R.Layout.CanvasSu.X);
  for (const EUmHudBlock B : {EUmHudBlock::PanelOpp, EUmHudBlock::OppHand}) {
    if (R.Layout.HasRect(B)) Right = FMath::Min(Right, static_cast<float>(R.Layout.Rect(B).Min.X));
  }
  F.BandRightSu = Right - 8.0f;
  if (M.View == EUmPendingView::Toast && R.Feed.ToastOnUmg()) {
    // VS-4 HB-36 (ВР-VS4-27): a member of the toast stack - the stack's chain places it (TickUmFeed), it waits hidden
    // until it has a place
    F.ToastSu = R.Feed.PendingToastRect();
    F.bToastWaits = !F.ToastSu.bIsValid;
  } else if (M.View == EUmPendingView::Toast) {
    // ВР-H06: over the hand caption, or the top strip when it would cross a figure (the stack rule of the toasts)
    const float PxPerSu = HudPixelsPerUnit() > 0.0f ? HudPixelsPerUnit() : R.Layout.PxPerSu;
    TArray<FBox2D> Avoid;
    for (const TPair<FString, FS08ScreenRect>& Fig : FigureScreenRects()) Avoid.Add(S08UmHudInternal::PxToSu(Fig.Value, PxPerSu));
    bool bTop = false;
    const FBox2D Caption = R.Layout.Rect(EUmHudBlock::HandCaption);
    F.ToastSu = R.Layout.StackRect(EUmHudBlock::Toast, UmHudPending::ToastWidthSu(F.bClassS, R.Layout.bTall), UmHudPending::ToastHSu,
                                   0.0f, 0.0f, Avoid, bTop, Caption.bIsValid ? static_cast<float>(Caption.Min.Y) : -1.0f);
  }
  P->SetFrame(F);
  P->ApplyModel(M);
  const FString Line = P->TakeChangeLine();
  if (!Line.IsEmpty() && FS08Trace::IsOpen()) FS08Trace::Write(FString::Printf(TEXT("%s seq=%d"), *Line, Hud.SequenceNumber));
}

void AS08FlowGameMode::TickUmSourceSlot() {
  if (!UmSlotOnUmg() || !UmHud->bLayout) return;
  FUmHudRuntime& R = *UmHud;
  UUmHudSourceSlot* W = R.Slot.Get();
  FUmSlotFrame Frame;
  Frame.bClassS = R.Layout.bClassS;
  Frame.PxPerSu = R.Layout.PxPerSu;
  Frame.CardSu = R.Layout.Rect(EUmHudBlock::SourceSlot);
  const FBox2D SlotRect = UmGameHudSlots::SlotRect(R.Layout, EUmGameSlot::SourceSlot);
  Frame.OriginSu = SlotRect.bIsValid ? FVector2D(SlotRect.Min) : FVector2D(Frame.CardSu.Min);
  W->SetFrame(Frame);
  const int64 Now = NowMs();
  const FS09SlotCard& C = MatchPresentation->CardSlot.GetCard();
  FUmSlotModel M;
  M.bShow = MatchPresentation->CardSlot.IsVisible() && Hud.bValid && !IsResultScreenShown();
  M.Revision = MatchPresentation->CardSlot.GetRevision();
  M.Seq = C.Seq;
  M.Phase = UmHudSourceSlot::PhaseOf(MatchPresentation->CardSlot.GetState());
  M.Card = C.Card;
  M.bFace = !C.Card.bHidden && !C.Card.Name.IsEmpty();
  M.HeroSlug = S08UmHudInternal::DeckHeroSlug(MatchState.Fighters, C.OwnerId);
  M.Ribbon = C.Ribbon;
  M.bOpponent = C.bOpponent;
  M.OwnerName = UmWorldLayer::DisplayNameOf(PlayerHeroName(C.OwnerId));
  M.Boost = C.Ribbon == ES09SlotRibbon::Boosted && C.Card.bHasBoostValue ? C.Card.BoostValue : UmCardWidget::NoBoostChip;
  M.FlyT = MatchPresentation->CardSlot.FlyT(Now);
  if (MatchPresentation->CardSlot.HoldsEffect() && MatchPresentation->CardSlot.GetState() == ES09SlotState::Hold) {
    const double Left = static_cast<double>(MatchPresentation->CardSlot.ReleaseAtMs() - Now);
    M.HoldFrac = FMath::Clamp(1.0f - static_cast<float>(Left / FS09SourceSlot::OppSchemeHoldMs), 0.0f, 1.0f);
  }
  // a new card: where it flies from (ВР-VS4-12) - the own card from where the hand drew it (the hand drops its own
  // flight), the opponent's from OPP-HAND
  if (M.bShow && M.Revision != R.SlotRevision) {
    R.SlotRevision = M.Revision;
    FVector2D From = FVector2D::ZeroVector;
    bool bHanded = false;
    if (C.bOpponent) {
      const FBox2D Opp = R.Layout.Rect(EUmHudBlock::OppHand);
      if (Opp.bIsValid) From = Opp.GetCenter();
    } else {
      FBox2D Handed(ForceInit);
      UUmHudHand* Hand = R.Hand.Get();
      if (Hand && Hand->HandOffCard(C.Card.InstanceId, Handed)) {
        From = Handed.GetCenter();
        bHanded = true;
      } else if (R.Layout.HasRect(EUmHudBlock::Hand)) {
        From = R.Layout.Rect(EUmHudBlock::Hand).GetCenter();
      }
    }
    R.SlotFlyFrom = From;
    FS08Trace::Write(FString::Printf(TEXT("HUD-SLOT-UMG card seq=%d ribbon=%s owner=%s face=%d from=(%.0f,%.0f) handoff=%d"), C.Seq,
                                     S09SlotRibbonName(C.Ribbon), C.bOpponent ? TEXT("opp") : TEXT("own"), M.bFace ? 1 : 0, From.X,
                                     From.Y, bHanded ? 1 : 0));
  }
  M.FlyFromSu = R.SlotFlyFrom;
  M.SpeedMul = CombatSpeedMul();  // VS-4 CP-21: the played flash x UI-ACC-013
  W->ApplyModel(M);
  UmNoteCardFlashes(W->TakePlayedFlashes(), C.Seq);
  const FString Line = W->TakeChangeLine();
  if (!Line.IsEmpty()) FS08Trace::Write(Line);
}

// ---- UIBUG-010: Alice start-of-game stance choice & Heorot portable doors ----

bool AS08FlowGameMode::CanChooseAliceStartStance() const {
  if (!Flow.IsValid() || Flow->GetStage() != ES08Stage::Started || !Hud.bValid || Hud.bGameOver ||
      Flow->IsRoomAborted() || IsResultScreenShown()) {
    return false;
  }
  if (!Hud.bViewerTurn || Hud.TurnCount > 2 || Hud.ActionsRemaining < 2) return false;
  if (CommandUi.Mode != ES09CommandMode::None || CommandUi.bHasPendingChoice || CommandUi.Combat.bPresent) {
    return false;
  }
  if (!FS08Contracts::PendingManeuverId(EffectiveSnapshot()).IsEmpty()) return false;
  const FString ViewerId = ViewerIdNow();
  if (ViewerId.IsEmpty()) return false;
  bool bIsAlice = false;
  for (const FS08BoardFighter& F : MatchState.Fighters) {
    if (F.OwnerId == ViewerId && F.bIsHero && F.IsAlive() &&
        (F.HeroSlug.Equals(TEXT("alice"), ESearchCase::IgnoreCase) ||
         F.Name.Equals(TEXT("Alice"), ESearchCase::IgnoreCase))) {
      bIsAlice = true;
      break;
    }
  }
  if (!bIsAlice) return false;
  return FS08Contracts::HeroStanceForPlayer(EffectiveSnapshot(), ViewerId).IsEmpty();
}

bool AS08FlowGameMode::ConfirmAliceStartStance() {
  if (!CanChooseAliceStartStance() || !Flow.IsValid()) return false;
  if (AliceStanceOptionIndex != 0 && AliceStanceOptionIndex != 1) return false;
  const FString StanceId = AliceStanceOptionIndex == 1 ? TEXT("small") : TEXT("big");
  if (!Flow->SetStance(StanceId)) return false;
  FS08Trace::Write(FString::Printf(TEXT("HUD-STANCE set=%s"), *StanceId));
  AliceStanceOptionIndex = -1;
  bAliceStanceCollapsed = false;
  RefreshHud();
  return true;
}

TArray<AS08FlowGameMode::FHeorotDoorOption> AS08FlowGameMode::AvailableHeorotDoorActions() const {
  TArray<FHeorotDoorOption> Out;
  if (!Flow.IsValid() || Flow->GetStage() != ES08Stage::Started || !Hud.bValid || Hud.bGameOver ||
      Flow->IsRoomAborted() || IsResultScreenShown()) {
    return Out;
  }
  if (!Hud.bViewerTurn || CommandUi.bHasPendingChoice || CommandUi.Combat.bPresent) return Out;
  if (CommandUi.Mode != ES09CommandMode::None && CommandUi.Mode != ES09CommandMode::ManeuverDraft) return Out;
  const FS08DoorState& Doors = MatchState.BoardModel.Mechanics.DoorState;
  if (!Doors.IsConfigured() || Doors.Doorways.IsEmpty()) return Out;
  const FString ViewerId = ViewerIdNow();
  if (ViewerId.IsEmpty()) return Out;
  const bool bRu = UmCardMedia::PreferredLang() != TEXT("en");

  for (const FS08DoorwayDef& Dw : Doors.Doorways) {
    const FS08BoardFighter* AdjFighter = nullptr;
    for (const FS08BoardFighter& F : MatchState.Fighters) {
      if (F.OwnerId != ViewerId || !F.IsAlive()) continue;
      const FS08Cell* Cell = MatchState.BoardModel.CellAt(F.X, F.Y);
      if (!Cell || Cell->SpaceId.IsEmpty()) continue;
      for (const FS08SpacePair& Edge : Dw.Edges) {
        if (Edge.Contains(Cell->SpaceId)) {
          AdjFighter = &F;
          break;
        }
      }
      if (AdjFighter) break;
    }
    if (!AdjFighter) continue;
    FHeorotDoorOption Opt;
    Opt.DoorwayId = Dw.Id;
    Opt.bClosed = Doors.IsDoorClosed(Dw.Id);
    Opt.ActorX = AdjFighter->X;
    Opt.ActorY = AdjFighter->Y;
    const FString BaseLabel = bRu && !Dw.LabelRu.IsEmpty() ? Dw.LabelRu
                              : !Dw.Label.IsEmpty()         ? Dw.Label
                                                            : Dw.Id;
    if (Opt.bClosed) {
      Opt.Label = bRu ? FString::Printf(TEXT("Открыть дверь: %s"), *BaseLabel)
                      : FString::Printf(TEXT("Open door: %s"), *BaseLabel);
    } else {
      if (Doors.AvailableTokens() <= 0 && Doors.ClosedOrder.Num() > 0) {
        Opt.RelocateFromId = Doors.ClosedOrder[0];
      }
      Opt.Label = bRu ? FString::Printf(TEXT("Закрыть дверь: %s (%d)"), *BaseLabel, Doors.AvailableTokens())
                      : FString::Printf(TEXT("Close door: %s (%d)"), *BaseLabel, Doors.AvailableTokens());
    }
    Out.Add(MoveTemp(Opt));
  }
  return Out;
}

bool AS08FlowGameMode::ToggleHeorotDoorCommand(const FHeorotDoorOption& Option) {
  if (!Flow.IsValid() || Option.DoorwayId.IsEmpty() || Option.ActorX < 0 || Option.ActorY < 0) return false;
  if (!Flow->ToggleDoor(Option.ActorX, Option.ActorY, Option.DoorwayId, Option.RelocateFromId)) return false;
  FS08Trace::Write(FString::Printf(TEXT("HUD-DOOR toggle id=%s closed=%d pos=(%d,%d) relocate=%s"),
                                   *Option.DoorwayId, Option.bClosed ? 1 : 0, Option.ActorX, Option.ActorY,
                                   Option.RelocateFromId.IsEmpty() ? TEXT("-") : *Option.RelocateFromId));
  RefreshHud();
  return true;
}
