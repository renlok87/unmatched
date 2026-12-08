// VS-4 HB-39...HB-41 and HB-36 trigger (S08/UI/UmHudFeedBlocks.h): LOG, TOAST stack, SUB subtitle capsule, hand-limit
// sticky rule toast, and refusal badges on the game-mode side.
#include "S08FlowGameMode.h"

#include "S08ArtLook.h"
#include "S08BoardActor.h"
#include "S08FlowGameModeUmHudInternal.h"
#include "S08Team.h"
#include "S08TraceLog.h"
#include "UI/UmCardMedia.h"
#include "UI/UmGameHud.h"
#include "UI/UmHudBanner.h"
#include "UI/UmHudCombatCenter.h"
#include "UI/UmHudFeedBlocks.h"
#include "UI/UmHudHand.h"
#include "UI/UmHudPending.h"
#include "UI/UmHudRoot.h"
#include "UI/UmHudSourceSlot.h"
#include "UI/UmHudStatusLine.h"
#include "UI/UmHudTop.h"
#include "UI/UmHudTurnStrip.h"
#include "UI/UmScreenRouter.h"
#include "UI/UmText.h"
#include "UI/UmWorldLayer.h"
#include "../S09/S09HudPress.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "InputCoreTypes.h"

void AS08FlowGameMode::BuildUmFeed() {
  UUmGameHud* Game = UmHudRoot ? UmHudRoot->GetGameHud() : nullptr;
  if (!UmHud.IsValid() || !Game) return;
  TWeakObjectPtr<AS08FlowGameMode> WeakThis(this);
  FUmFeedBlocks::FCallbacks C;
  // a sticky toast's cross answers in the frame of its release (UI-INP-011); the hand-limit rule closes through its
  // owner (FS09HandLimitHint: close=click in the trace), any other sticky toast leaves
  C.OnToastClose = [WeakThis](const FS09HudPressOutcome& O, FName Key) {
    AS08FlowGameMode* Self = WeakThis.Get();
    if (!Self) return;
    Self->HandleHudPressOutcome(O, TFunction<FS09Reason()>(), [WeakThis, Key]() {
      AS08FlowGameMode* S = WeakThis.Get();
      if (!S) return;
      if (Key == FName(TEXT("ms.hint.hand.limit"))) {
        S->DismissHandLimitHint();
      } else if (S->UmHud.IsValid()) {
        S->UmHud->Feed.DismissToast(Key, static_cast<double>(S->NowMs()));
      }
    });
  };
  C.OnLogInspect = [WeakThis](const FString& CardId) {
    if (AS08FlowGameMode* Self = WeakThis.Get()) Self->HandleUmLogInspect(CardId);  // VS-4 H13: either deck list
  };
  ArtHud.PendingTrace.Append(UmHud->Feed.Build(*Game, UmHud->Blocks, HudPress, MoveTemp(C)));
}

void AS08FlowGameMode::TickUmFeed() {
  if (!UmHud.IsValid() || !UmHud->bLayout) return;
  FUmHudRuntime& R = *UmHud;
  const double Now = static_cast<double>(NowMs());
  const bool bAborted = Flow.IsValid() && Flow->GetStage() == ES08Stage::Started && Flow->IsRoomAborted();
  const float PxPerSu = R.Layout.PxPerSu > 0.0f ? R.Layout.PxPerSu : 1.0f;
  // a new match (the rematch «Сыграть ещё», a new room): delegate through UUmScreenRouter::ResetOnNewMatch
  if (Flow.IsValid() && !Flow->GetRoom().GameId.IsEmpty() && Flow->GetRoom().GameId != R.FeedGameId) {
    const FString NewGameId = Flow->GetRoom().GameId;
    if (UUmScreenRouter* Router = UmHudRoot ? UmHudRoot->GetScreenRouter() : nullptr; Router && Flow->GetStage() == ES08Stage::Started) {
      Router->ResetOnNewMatch(NewGameId);
    }
    if (R.FeedGameId != NewGameId) {
      if (!R.FeedGameId.IsEmpty()) {
        if (UUmHudLog* L = R.Feed.GetLog()) L->Clear();
        R.SeqTurns.Reset();
        FS08Trace::Write(FString::Printf(TEXT("HUD-LOG clear game=%s"), *NewGameId));
      }
      R.FeedGameId = NewGameId;
    }
  }
  // the turn of each applied seq (the log's «Х{n}»: the turn the event happened in)
  if (Hud.bValid && (R.SeqTurns.Num() == 0 || R.SeqTurns.Last().Seq != Hud.SequenceNumber)) {
    FUmHudRuntime::FSeqTurn T;
    T.Seq = Hud.SequenceNumber;
    T.Turn = Hud.TurnCount;
    const FS09PlayerPanel* TurnPanel = Hud.bViewerTurn ? Hud.ViewerPanel() : Hud.OpponentPanel();
    T.Player = TurnPanel ? TurnPanel->PlayerId : FString();
    R.SeqTurns.Add(T);
    if (R.SeqTurns.Num() > 256) R.SeqTurns.RemoveAt(0, R.SeqTurns.Num() - 256);
  }
  // «Позиции обновлены (пропущено {n})» (04 §1.9, §2.12): the stream came back after a loss; n = the seqs the
  // snapshot jumped over
  const bool bStarted = Flow.IsValid() && Flow->GetStage() == ES08Stage::Started;
  const bool bRecovering = bStarted && (Flow->IsAwaitingStateRecovery() || !Flow->IsStreamReady());
  if (bStarted && !bRecovering && Hud.bValid) R.bStreamSeenReady = true;
  if (bRecovering && R.bStreamSeenReady && !R.bReconnecting) {
    R.bReconnecting = true;
    R.ReconnectSeq = Hud.SequenceNumber;
  } else if (!bRecovering && R.bReconnecting) {
    R.bReconnecting = false;
    const int32 Missed = FMath::Max(0, Hud.SequenceNumber - R.ReconnectSeq);
    // VS-4 HB-49: leaving the room while recovering (abort, result) is not a reconnect - no toast (it stuck in the lobby)
    const bool bDue = UmHudFeed::ReconnectedToastDue(bStarted, Hud.bValid, bAborted);
    if (R.Feed.ToastOnUmg() && bDue) {
      FUmToastSpec Spec;
      Spec.Kind = EUmToastKind::Info;
      FFormatNamedArguments Args;
      Args.Add(TEXT("n"), FText::FromString(FString::FromInt(Missed)));
      Spec.Text = UmText::Format(EUmTable::Hud, TEXT("hud.toast.reconnected"), Args);
      Spec.Key = FName(TEXT("hud.toast.reconnected"));
      Spec.HoldSec = 3.0f;
      UUmToastStack* Stack = R.Feed.GetToasts();
      const bool bFreshToast = !Stack || !Stack->Has(Spec.Key);
      R.Feed.PushToast(Spec, Now);
      if (bFreshToast) PlayScreenSound(FName(TEXT("UI-TOAST")));
    }
    FS08Trace::Write(FString::Printf(TEXT("TOAST hud=hud.toast.reconnected missed=%d seqBefore=%d seq=%d shown=%d"), Missed,
                                     R.ReconnectSeq, Hud.SequenceNumber, bDue ? 1 : 0));
  }
  // class S: the open list closes on a click outside it (not on «Журнал» itself - its press toggles) or Esc
  if (R.Feed.IsLogOpen()) {
    APlayerController* PC = GetWorld() ? GetWorld()->GetFirstPlayerController() : nullptr;
    float MX = -1.0f, MY = -1.0f;
    const bool bMouse = PC && PC->GetMousePosition(MX, MY);
    const FVector2D P = FVector2D(MX / PxPerSu, MY / PxPerSu) - R.OriginSu;
    const bool bClick = PC && (PC->WasInputKeyJustPressed(EKeys::LeftMouseButton) || PC->WasInputKeyJustPressed(EKeys::RightMouseButton));
    const bool bInside = bMouse && (R.Feed.LogListRectSu().IsInside(P) || R.Layout.Rect(EUmHudBlock::Top).IsInside(P));
    if ((bClick && !bInside) || (PC && PC->WasInputKeyJustPressed(EKeys::Escape))) {
      R.Feed.SetLogOpen(false);
      FS08Trace::Write(TEXT("HUD-LOG list close=input"));
    }
  }
  // ---- the input of the placement ----
  FUmFeedInput In;
  In.Layout = &R.Layout;
  In.bLive = Hud.bValid && !Hud.bGameOver && !bAborted && !IsResultScreenShown();
  In.NowMs = Now;
  In.bReduced = MoveMotion.bReducedMotion;
  In.bCombat = CommandUi.Combat.bPresent || MatchPresentation->CombatStage.IsActive();
  const UUmHudBanner* Banner = R.TopStrip.GetBanner();
  In.bBannerShown = Banner && Banner->GetAlpha() > 0.0f;
  const UUmHudStatusLine* Status = R.TopStrip.GetStatus();
  if (Status && Status->IsShown() && R.Layout.HasRect(EUmHudBlock::Status) && !R.Layout.bTable) {
    In.StatusBottomSu = static_cast<float>(R.Layout.Rect(EUmHudBlock::Status).Min.Y) + static_cast<float>(Status->GetBodySizeSu().Y);
  } else if (Status && Status->IsShown() && R.Layout.bTable) {
    In.Blocks.Add(R.Layout.Rect(EUmHudBlock::Status));  // HUD "Стол": the prompt in the decision column is a block
  }
  for (const TPair<FString, FS08ScreenRect>& F : FigureScreenRects()) In.Figures.Add(S08UmHudInternal::PxToSu(F.Value, PxPerSu));
  for (const FS08ArtHudRuntime::FTagSlot& Tag : ArtHud.Tags) {
    if (Tag.bShown && !Tag.Planned.IsEmpty()) In.Figures.Add(S08UmHudInternal::PxToSu(Tag.Planned, PxPerSu));
  }
  if (ArtHud.bPlateVisible && !ArtHud.PlatePlanned.IsEmpty()) In.Figures.Add(S08UmHudInternal::PxToSu(ArtHud.PlatePlanned, PxPerSu));
  In.Spaces = R.SpaceRectsSu;
  // every drawn HUD block (04 §2.12): the persistent ones at their rects, the others as drawn now
  auto Shown = [](const UWidget* W) { return UmGameHudSlots::ShownByProperty(W); };
  if (Shown(R.TopStrip.GetTop())) In.Blocks.Add(R.Layout.Rect(EUmHudBlock::Top));
  if (In.StatusBottomSu > 0.0f) {
    const FBox2D& St = R.Layout.Rect(EUmHudBlock::Status);
    const float W = static_cast<float>(Status->GetBodySizeSu().X);
    const float X = static_cast<float>(St.GetCenter().X) - 0.5f * W;
    In.Blocks.Add(FBox2D(FVector2D(X, St.Min.Y), FVector2D(X + W, In.StatusBottomSu)));
  }
  if (Shown(R.Panels.GetLoc())) In.Blocks.Add(R.Layout.Rect(EUmHudBlock::PanelLoc));
  if (Shown(R.Panels.GetOpp())) In.Blocks.Add(R.Layout.Rect(EUmHudBlock::PanelOpp));
  if (Shown(R.Panels.GetOppHand())) In.Blocks.Add(R.Layout.Rect(EUmHudBlock::OppHand));
  if (R.Layout.HasRect(EUmHudBlock::Decks)) In.Blocks.Add(R.Layout.Rect(EUmHudBlock::Decks));
  if (R.Layout.HasRect(EUmHudBlock::Actions)) In.Blocks.Add(R.Layout.Rect(EUmHudBlock::Actions));
  if (const UUmHudTurnStrip* Strip = R.TopStrip.GetTurnStrip()) {  // HB-50: the plate as drawn (it hugs its nodes)
    if (Shown(Strip) && R.Layout.HasRect(EUmHudBlock::TurnStrip)) In.Blocks.Add(R.Layout.Rect(EUmHudBlock::TurnStrip));
  }
  if (const UUmHudLog* LogW = R.Feed.GetLog()) {
    if (!R.Layout.bClassS && Shown(LogW)) In.Blocks.Add(R.Layout.Rect(EUmHudBlock::Log));
  }
  if (const UUmHudSourceSlot* SlotW = R.Slot.Get()) {
    if (SlotW->GetPhase() != EUmSlotPhase::Hidden) In.Blocks.Add(SlotW->DrawnRectSu());
  }
  if (const UUmHudPending* P = R.Pending.Get()) {
    if (Shown(P) && P->GetModel().View != EUmPendingView::Toast) In.Blocks.Add(P->PanelRectSu());
    if (P->GetModel().View == EUmPendingView::Toast) {
      const FUmPendingPlan& Plan = P->GetPlan();
      const float H = Plan.Panel.bIsValid ? FMath::Max(48.0f, static_cast<float>(Plan.Panel.GetSize().Y)) : 48.0f;
      In.PendingToastSu = FVector2D(UmHudPending::ToastWidthSu(R.Layout.bClassS, R.Layout.bTall), H);
    }
  }
  if (const UUmHudCombatCenter* Centre = R.Combat.GetCenter()) {
    if (Shown(Centre)) In.Blocks.Add(Centre->PanelRectSu());
  }
  for (const EUmEdgeSide Side : {EUmEdgeSide::Own, EUmEdgeSide::Opp}) {
    const UUmHudCombatEdge* E = R.Combat.GetEdge(Side);
    if (!Shown(E)) continue;
    In.Blocks.Add(UmGameHudSlots::SlotRect(R.Layout, Side == EUmEdgeSide::Own ? EUmGameSlot::CombatEdgeL : EUmGameSlot::CombatEdgeR));
  }
  // the Slate panels that still draw (the command panel's buttons until ACTIONS, the hand panel's lines, the side panel)
  for (const TWeakPtr<SWidget>& Weak : {ArtHud.CommandPanel, ArtHud.HandPanel, ArtHud.SidePanel}) {
    const TSharedPtr<SWidget> W = Weak.Pin();
    FS08ScreenRect Px;
    if (W.IsValid() && W->GetVisibility().IsVisible() && W->GetRenderOpacity() > 0.0f && WidgetViewportRect(W, Px) && !Px.IsEmpty()) {
      In.Blocks.Add(S08UmHudInternal::PxToSu(Px, PxPerSu));
    }
  }
  // the hand: the cards as drawn now (the lowering included, not the hover preview), the caption plate
  if (const UUmHudHand* Hand = R.Hand.Get()) {
    const UmHudHand::FRow& Row = Hand->GetRow();
    if (Shown(Hand) && Row.CardPos.Num() > 0) {
      const float Lower = Hand->GetLowerNowSu();
      FBox2D Cards(ForceInit);
      for (const FVector2D& Pos : Row.CardPos) {
        Cards += FBox2D(FVector2D(Pos.X, Pos.Y + Lower),
                        FVector2D(Pos.X + Row.CardSize.X, FMath::Min(R.Layout.CanvasSu.Y, Pos.Y + Lower + Row.CardSize.Y)));
      }
      if (Cards.bIsValid) {
        In.Blocks.Add(Cards);
        In.CardsTopSu = static_cast<float>(Cards.Min.Y);
      }
      if (Hand->IsCaptionShown()) In.CaptionSu = Hand->CaptionRectSu();
      In.bHandLowered = Lower > 0.5f;
    }
  }
  for (const FString& Line : R.Feed.Refresh(In)) FS08Trace::Write(Line);
  // VS-5 E4 (VS-4 «Открыто» п. 5): the same blocks are the world tags' and the plate's obstacles (px)
  UmHudBlocksPx.Reset();
  for (const FBox2D& B : In.Blocks) {
    UmHudBlocksPx.Add(FS08ScreenRect(static_cast<float>(B.Min.X) * PxPerSu, static_cast<float>(B.Min.Y) * PxPerSu,
                                     static_cast<float>(B.Max.X) * PxPerSu, static_cast<float>(B.Max.Y) * PxPerSu));
  }
  // HB-36: the pending trigger toast follows the stack's placement
  const FBox2D PendingRect = R.Feed.PendingToastRect();
  if (PendingRect.bIsValid != R.PendingToastRect.bIsValid || (PendingRect.bIsValid && !(PendingRect == R.PendingToastRect))) {
    R.PendingToastRect = PendingRect;
    RefreshUmPending();
  }
}

void AS08FlowGameMode::UmHudLogCombat(const FString& AttackerId, const FString& AttackerOwnerId, const FString& TargetId,
                                      int32 Damage, int32 Seq, const FString& AttackCardName, const FString& AttackCardId,
                                      int32 AttackVal, int32 DefenseVal) {
  // 2026-10-15 playtest: the journal listed only moves - the bot's two attacks left no line at all
  if (!UmHud.IsValid() || !UmHud->Feed.LogOnUmg() || Damage < 0) return;
  FUmHudRuntime& R = *UmHud;
  const bool bRu = UmCardMedia::PreferredLang() != TEXT("en");
  auto Name = [this](const FString& Id) -> FString {
    const FS08BoardFighter* F = FindFighter(Id);
    return F ? UmWorldLayer::DisplayName(*F).ToString() : Id;
  };
  FUmLogEntry E;
  E.Seq = Seq;
  E.CardId = AttackCardId;
  for (int32 I = R.SeqTurns.Num() - 1; I >= 0 && E.Turn == 0; --I) {
    if (R.SeqTurns[I].Seq <= Seq && R.SeqTurns[I].Player == AttackerOwnerId) E.Turn = R.SeqTurns[I].Turn;
  }
  for (int32 I = R.SeqTurns.Num() - 1; I >= 0 && E.Turn == 0; --I) {
    if (R.SeqTurns[I].Seq <= Seq) E.Turn = R.SeqTurns[I].Turn;
  }
  // the stripe: the attacker's team as the board draws it (as the moves' rows)
  if (const FS08BoardFighter* Attacker = FindFighter(AttackerId)) {
    if (BoardActor) {
      E.TeamSlot = S08TeamLook(BoardActor->TeamOfFighter(*Attacker), Attacker->OwnerId == ViewerIdNow(),
                               BoardActor->GetTeamColorMode()) == ES08TeamSlot::P2 ? 1 : 0;
    }
  }
  const FString AttackerShown = Name(AttackerId);
  const FString TargetShown = Name(TargetId);
  // BUG-LIVE-06: non-empty tiered combat lines without hanging leading arrow and with protected damage digits
  UmHudLog::DescribeCombat(AttackerShown, TargetShown, Damage, E.Text, E.Full, E.Shorter);
  // Enrich tooltip (E.Full) & primary text with localized card title + combat score when revealed.
  const FString CleanCard = UmText::SanitizeDisplayGlyphs(AttackCardName, bRu).TrimStartAndEnd();
  const bool bHasScore = AttackVal >= 0 && DefenseVal >= 0;
  if (!CleanCard.IsEmpty() || bHasScore) {
    const FString ScoreStr = bHasScore ? FString::Printf(TEXT("%d:%d"), AttackVal, DefenseVal) : FString();
    const FString OutcomeStr =
        Damage > 0 ? (bRu ? FString::Printf(TEXT("урон %d"), Damage) : FString::Printf(TEXT("%d dmg"), Damage))
                   : FString(bRu ? TEXT("БЛОК") : TEXT("BLOCKED"));
    FString Detail;
    if (!CleanCard.IsEmpty() && !ScoreStr.IsEmpty()) {
      Detail = FString::Printf(TEXT("«%s» (%s)"), *CleanCard, *ScoreStr);
    } else if (!CleanCard.IsEmpty()) {
      Detail = FString::Printf(TEXT("«%s»"), *CleanCard);
    } else {
      Detail = FString::Printf(TEXT("(%s)"), *ScoreStr);
    }
    const FString RichFull = FString::Printf(TEXT("%s \x2192 %s · %s · %s"), *AttackerShown, *TargetShown, *Detail, *OutcomeStr);
    E.Full = FText::FromString(RichFull);
    if (!ScoreStr.IsEmpty()) {
      const FString RichLine = FString::Printf(TEXT("%s \x2192 %s (%s): %s"), *AttackerShown, *TargetShown, *ScoreStr, *OutcomeStr);
      // Prepend the base text as first shorter fallback so narrow rows gracefully step down.
      E.Shorter.Insert(E.Text, 0);
      E.Text = FText::FromString(RichLine);
    }
  }
  R.Feed.PushLog(E, static_cast<double>(NowMs()));
  FS08Trace::Write(FString::Printf(TEXT("HUD-LOG add seq=%d turn=%d team=%d kind=combat damage=%d card=%d total=%d"), E.Seq, E.Turn,
                                   E.TeamSlot, Damage, E.CardId.IsEmpty() ? 0 : 1, R.Feed.GetLog() ? R.Feed.GetLog()->Num() : 0));
}

void AS08FlowGameMode::UmHudLogEffect(const FS09LastEffect& Area) {
  if (!UmHud.IsValid() || !UmHud->Feed.LogOnUmg()) return;
  FUmHudRuntime& R = *UmHud;
  const bool bRu = UmCardMedia::PreferredLang() != TEXT("en");
  // the source card: the catalog card whose id prefixes the effect id («<catalog id>-<field>-<i>-p<n>», UmHudPending)
  FString CardName, CardId;
  int32 BestLen = 0;
  for (const FS09DeckList& List : DeckLists) {
    for (const FS09DeckListCard& C : List.Cards) {
      if (C.CardId.Len() > BestLen && Area.SourceRef.StartsWith(C.CardId + TEXT("-"))) {
        BestLen = C.CardId.Len();
        CardId = C.CardId;
        CardName = bRu && !C.NameRu.IsEmpty() ? C.NameRu : C.Name;
      }
    }
  }
  if (Area.Kind == TEXT("ZONE_LEAVE_DAMAGE")) {
    CardName = bRu ? TEXT("Атака при отходе") : TEXT("Attack of Opportunity");
  } else if (CardName.IsEmpty()) {
    CardName = UmText::Get(EUmTable::Hud, TEXT("hud.log.area.effect")).ToString();
  }
  auto Name = [this](const FString& Id) -> FString {
    const FS08BoardFighter* F = FindFighter(Id);
    return F ? UmWorldLayer::DisplayName(*F).ToString() : Id;
  };
  TArray<FString> Hit;
  for (const FString& Id : Area.Targets) Hit.Add(Name(Id));
  FUmLogEntry E;
  E.Seq = Area.Seq;
  for (int32 I = R.SeqTurns.Num() - 1; I >= 0 && E.Turn == 0; --I) {
    if (R.SeqTurns[I].Seq <= Area.Seq && R.SeqTurns[I].Player == Area.PlayerId) E.Turn = R.SeqTurns[I].Turn;
  }
  for (int32 I = R.SeqTurns.Num() - 1; I >= 0 && E.Turn == 0; --I) {
    if (R.SeqTurns[I].Seq <= Area.Seq) E.Turn = R.SeqTurns[I].Turn;
  }
  // the stripe: the owner's team as the board draws it
  const FS08BoardFighter* AreaOwner = MatchState.Fighters.FindByPredicate([&Area](const FS08BoardFighter& F) { return F.OwnerId == Area.PlayerId; });
  if (AreaOwner && BoardActor) {
    const ES08TeamSlot Look =
        S08TeamLook(BoardActor->TeamOfFighter(*AreaOwner), AreaOwner->OwnerId == ViewerIdNow(), BoardActor->GetTeamColorMode());
    E.TeamSlot = Look == ES08TeamSlot::P2 ? 1 : 0;
  }
  FFormatNamedArguments Args;
  Args.Add(TEXT("card"), FText::FromString(UmText::SanitizeDisplayGlyphs(CardName, bRu)));
  Args.Add(TEXT("targets"), FText::FromString(FString::Join(Hit, TEXT(", "))));
  Args.Add(TEXT("damage"), Area.Damage);
  E.Text = E.Full = UmText::Format(EUmTable::Hud, Hit.Num() > 0 ? TEXT("hud.log.area") : TEXT("hud.log.area.none"), Args);
  E.CardId = CardId;
  R.Feed.PushLog(E, static_cast<double>(NowMs()));
  FS08Trace::Write(FString::Printf(TEXT("HUD-LOG add seq=%d turn=%d team=%d kind=area cells=%d targets=%d damage=%d card=%d total=%d"),
                                   E.Seq, E.Turn, E.TeamSlot, Area.Cells.Num(), Area.Targets.Num(), Area.Damage, CardId.IsEmpty() ? 0 : 1,
                                   R.Feed.GetLog() ? R.Feed.GetLog()->Num() : 0));
  RefreshHud();
}

void AS08FlowGameMode::UmHudLogTrail(const FS09LastMovement& Trail, const FString& CardName, const TArray<FString>& YourFighters) {
  if (!UmHud.IsValid() || !UmHud->Feed.LogOnUmg()) return;
  FUmHudRuntime& R = *UmHud;
  const bool bRu = UmCardMedia::PreferredLang() != TEXT("en");
  // a card of the public piles (or deck catalog) by its name: the UI language's title and its id (the click opens the inspector)
  auto FindCard = [this](const FString& Name, FString& OutRu, FString& OutEn, FString& OutId) -> bool {
    if (Name.IsEmpty()) return false;
    for (const FS09PlayerPanel* Panel : {Hud.ViewerPanel(), Hud.OpponentPanel()}) {
      if (!Panel) continue;
      for (const FS09CardView& C : Panel->Discard) {
        if (!C.bHidden && (C.Name.Equals(Name, ESearchCase::IgnoreCase) || C.NameRu.Equals(Name, ESearchCase::IgnoreCase))) {
          OutRu = C.NameRu;
          OutEn = C.Name;
          OutId = C.CardId;
          return true;
        }
      }
    }
    for (const FS09DeckList& List : DeckLists) {
      for (const FS09DeckListCard& C : List.Cards) {
        if (C.Name.Equals(Name, ESearchCase::IgnoreCase) || C.NameRu.Equals(Name, ESearchCase::IgnoreCase)) {
          OutRu = C.NameRu;
          OutEn = C.Name;
          OutId = C.CardId;
          return true;
        }
      }
    }
    return false;
  };
  auto ResolveTitle = [bRu, &FindCard](const FString& Fallback, FString& OutCardId) -> FString {
    FString Ru, En, Id;
    if (FindCard(Fallback, Ru, En, Id)) {
      OutCardId = Id;
      return bRu && !Ru.IsEmpty() ? Ru : (!En.IsEmpty() ? En : Fallback);
    }
    return Fallback;
  };
  FUmLogEntry E;
  E.Seq = Trail.Seq;
  // «Х{n}»: the turn of the acting player at the event's seq (a turn-ending snapshot may already name the next turn)
  for (int32 I = R.SeqTurns.Num() - 1; I >= 0 && E.Turn == 0; --I) {
    if (R.SeqTurns[I].Seq <= Trail.Seq && R.SeqTurns[I].Player == Trail.PlayerId) E.Turn = R.SeqTurns[I].Turn;
  }
  for (int32 I = R.SeqTurns.Num() - 1; I >= 0 && E.Turn == 0; --I) {
    if (R.SeqTurns[I].Seq <= Trail.Seq) E.Turn = R.SeqTurns[I].Turn;
  }
  // the stripe: the acting player's team as the board draws it (absolute or -S08TeamColorMode relative)
  const FString ViewerId = ViewerIdNow();
  const FS08BoardFighter* Mover = Trail.Moves.Num() > 0 ? FindFighter(Trail.Moves[0].FighterId) : nullptr;
  if (!Mover) Mover = MatchState.Fighters.FindByPredicate([&Trail](const FS08BoardFighter& F) { return F.OwnerId == Trail.PlayerId; });
  if (Mover && BoardActor) {
    E.TeamSlot =
        S08TeamLook(BoardActor->TeamOfFighter(*Mover), Mover->OwnerId == ViewerId, BoardActor->GetTeamColorMode()) == ES08TeamSlot::P2 ? 1 : 0;
  }
  const bool bEffect = Trail.Source == TEXT("EFFECT");
  FString FoundCardId;
  FS09LastMovement Shown = Trail;
  if (Trail.bBoost) {
    FString BoostCardId;
    Shown.BoostName = UmText::SanitizeDisplayGlyphs(ResolveTitle(Trail.BoostName, BoostCardId), bRu);
    if (!bEffect && FoundCardId.IsEmpty()) FoundCardId = BoostCardId;
  }
  const FString ShownCard =
      UmText::SanitizeDisplayGlyphs(bEffect ? ResolveTitle(CardName, FoundCardId) : CardName, bRu);
  if (!FoundCardId.IsEmpty()) E.CardId = FoundCardId;
  // 2026-10-21 recheck (v-36: «Крылатое буйство» x3 without the step): a step of a per-fighter effect that left its
  // fighter in place has no move in the trail - the fighter of the resolved choice (seen in pendingEffects) is shown
  // as a move with an empty path («Гарпия 1 — на месте»); the next step of the same play (the previous row, seq - 1)
  // drops the card the row above names
  bool bStepOfPrevious = false;
  if (bEffect) {
    if (Shown.Moves.Num() == 0) {
      const FString StayId = EffectSources.FighterOf(Trail.SourceRef);
      if (const FS08BoardFighter* Stay = StayId.IsEmpty() ? nullptr : FindFighter(StayId)) {
        FS09LastMovement::FMove M;
        M.FighterId = Stay->Id;
        M.From = FIntPoint(Stay->X, Stay->Y);
        Shown.Moves.Add(M);
      }
    }
    E.Group = UmHudLog::EffectGroup(Trail.SourceRef);
    const UUmHudLog* Log = R.Feed.GetLog();
    const FUmLogEntry* Prev = Log ? Log->LastEntry() : nullptr;
    bStepOfPrevious = Prev && !E.Group.IsEmpty() && Prev->Group == E.Group && Prev->Seq == Trail.Seq - 1;
  }
  UmHudLog::DescribeTrail(
      Shown, ShownCard, YourFighters, [this](const FString& Id) { return UmWorldLayer::DisplayNameOf(PlayerHeroName(Id)); },
      [this](const FString& Id) -> FString {
        const FS08BoardFighter* F = FindFighter(Id);
        return F ? UmWorldLayer::DisplayName(*F).ToString() : Id;
      },
      [this](const FIntPoint& Cell) { return MatchState.BoardModel.CellLabel(Cell.X, Cell.Y); }, E.Text, E.Full, &E.Shorter,
      bStepOfPrevious);
  R.Feed.PushLog(E, static_cast<double>(NowMs()));
  FS08Trace::Write(FString::Printf(TEXT("HUD-LOG add seq=%d turn=%d team=%d card=%d step=%d moves=%d total=%d"), E.Seq, E.Turn,
                                   E.TeamSlot, E.CardId.IsEmpty() ? 0 : 1, bStepOfPrevious ? 1 : 0, Shown.Moves.Num(),
                                   R.Feed.GetLog() ? R.Feed.GetLog()->Num() : 0));
}

void AS08FlowGameMode::UmHudToastReason(const FS09Reason& Reason, float Seconds) {
  if (!UmHud.IsValid() || !UmHud->Feed.ToastOnUmg() || !Reason.IsSet()) return;
  FUmToastSpec Spec;
  Spec.Kind = UmHudFeed::KindOfKey(Reason.Key);
  Spec.Text = UmHudFeed::ReasonText(Reason);
  Spec.HoldSec = Seconds;
  Spec.Key = Reason.Key;
  UmHud->KeyedToastEn = Reason.Text();
  UUmToastStack* Stack = UmHud->Feed.GetToasts();
  const bool bFreshToast = !Stack || !Stack->Has(Spec.Key);
  UmHud->Feed.PushToast(Spec, static_cast<double>(NowMs()));
  // 08-screen-audio-hooks SC-41 / 03-sound-registry: refusal toasts sound UI-REJECT via CUE-004; hints & server notices play UI-TOAST.
  if (bFreshToast && Spec.Kind != EUmToastKind::Error) PlayScreenSound(FName(TEXT("UI-TOAST")));
}

FString AS08FlowGameMode::UmHudSlateToast(const FString& Shown) const {
  if (UmHudBlockOnSlate(TEXT("toast")) || !UmHud->Feed.ToastOnUmg()) return Shown;  // the rollback: the old line
  // the default view: the keyed toasts are UMG; the non-keyed developer strings stay in the gate layer only (ВР-VS4-26)
  if (!S08ArtLook::S08Markers() || Shown == UmHud->KeyedToastEn) return FString();
  return Shown;
}

bool AS08FlowGameMode::UmHudShowSubtitle(const FString& SpeakerName, const FString& Line, int64 DurationMs) {
  if (!UmHud.IsValid() || !UmHud->Feed.SubOnUmg()) return false;
  FUmSubtitleModel M;
  M.Speaker = UmHudSubtitle::SpeakerText(UmText::SanitizeDisplayGlyphs(SpeakerName));
  M.Line = FText::FromString(UmText::SanitizeDisplayGlyphs(Line));
  M.StartMs = static_cast<double>(NowMs());
  M.DurationMs = static_cast<double>(DurationMs);
  UmHud->Feed.ShowSubtitle(M);
  FS08Trace::Write(FString::Printf(TEXT("HUD-SUB show speaker=%d ms=%lld"), SpeakerName.IsEmpty() ? 0 : 1, static_cast<long long>(DurationMs)));
  return true;
}

void AS08FlowGameMode::UmHudHideSubtitle() {
  if (UmHud.IsValid()) UmHud->Feed.HideSubtitle();
}

bool AS08FlowGameMode::UmHudSyncHandLimit() {
  if (!UmHud.IsValid() || !UmHud->Feed.ToastOnUmg()) return false;
  const FName Key(TEXT("ms.hint.hand.limit"));
  UUmToastStack* T = UmHud->Feed.GetToasts();
  const double Now = static_cast<double>(NowMs());
  if (HandLimitHint.IsVisible() && T && !T->Has(Key)) {
    // DE-024: the rule toast, held until its cross, the end of the turn or GAME_OVER (FS09HandLimitHint)
    FUmToastSpec Spec;
    Spec.Kind = EUmToastKind::Warning;
    FFormatNamedArguments Args;
    Args.Add(TEXT("n"), FText::FromString(FString::FromInt(HandLimitHint.ShownLimit())));
    Spec.Text = UmText::Format(EUmTable::Ms, Key.ToString(), Args);
    Spec.Key = Key;
    Spec.bSticky = true;
    UmHud->Feed.PushToast(Spec, Now);
    PlayScreenSound(FName(TEXT("UI-TOAST")));
  } else if (!HandLimitHint.IsVisible() && T && T->Has(Key)) {
    UmHud->Feed.DismissToast(Key, Now);
  }
  return true;
}

void AS08FlowGameMode::UmHudRefuseCell(int32 CellX, int32 CellY) {
  if (!UmHud.IsValid() || !UmHud->Feed.ToastOnUmg() || !UmHud->bLayout) return;
  FVector2D Screen(0.0, 0.0);
  if (!ProjectToViewport(MatchState.BoardModel.CellToWorld(CellX, CellY), Screen)) return;
  const float Px = UmHud->Layout.PxPerSu > 0.0f ? UmHud->Layout.PxPerSu : 1.0f;
  // V-08: the badge over the refused space (350 ms, a transient mark that may cover the field); VS-6 FX-10: sized by
  // the space on screen - clamp(0.3 x its diameter, 24, 32) px (S08FieldFx::RefuseBadgePx), a repeat < 300 ms keeps it
  FVector2D Edge(0.0, 0.0);
  const bool bEdge = ProjectToViewport(MatchState.BoardModel.CellToWorld(CellX, CellY) + FVector(41.0f, 0.0f, 0.0f), Edge);
  const float BadgePx = S08FieldFx::RefuseBadgePx(bEdge ? 2.0f * static_cast<float>((Edge - Screen).Size()) : 100.0f);
  const bool bShown = UmHud->Feed.ShowBadge(Screen / Px - UmHud->OriginSu, static_cast<double>(NowMs()), BadgePx / Px);
  FS08Trace::Write(FString::Printf(TEXT("HUD-REFUSE at=cell cell=%s px=%.0f restart=%d"), *MatchState.BoardModel.CellLabel(CellX, CellY),
                                   BadgePx, bShown ? 1 : 0));
}

void AS08FlowGameMode::UmHudRefusePress(FName PressedId) {
  if (!UmHud.IsValid() || !UmHud->Feed.ToastOnUmg() || !UmHud->bLayout) return;
  const float Px = UmHud->Layout.PxPerSu > 0.0f ? UmHud->Layout.PxPerSu : 1.0f;
  // next to the refused button: its top-right corner (a Slate button of the command panel), else the pointer over the
  // UMG element (+16, -16 su)
  FVector2D Centre(0.0, 0.0);
  FS08ScreenRect Rect;
  const TWeakPtr<SS09HudPress>* Weak = PressedId.IsNone() ? nullptr : HudPressWidgets.Find(PressedId);
  const TSharedPtr<SS09HudPress> Press = Weak ? Weak->Pin() : nullptr;
  if (Press.IsValid() && WidgetViewportRect(StaticCastSharedPtr<SWidget>(Press), Rect) && !Rect.IsEmpty()) {
    Centre = FVector2D(Rect.X1, Rect.Y0) / Px - UmHud->OriginSu;
  } else {
    APlayerController* PC = GetWorld() ? GetWorld()->GetFirstPlayerController() : nullptr;
    float MX = 0.0f, MY = 0.0f;
    if (!PC || !PC->GetMousePosition(MX, MY)) return;
    Centre = FVector2D(MX, MY) / Px - UmHud->OriginSu + FVector2D(16.0, -16.0);
  }
  UmHud->Feed.ShowBadge(Centre, static_cast<double>(NowMs()));
  FS08Trace::Write(FString::Printf(TEXT("HUD-REFUSE at=press id=%s"), PressedId.IsNone() ? TEXT("-") : *PressedId.ToString()));
}

bool AS08FlowGameMode::UmHudCursorOverFeed(float X, float Y) const {
  if (!UmHud.IsValid() || !UmHud->bLayout) return false;
  const float Px = UmHud->Layout.PxPerSu > 0.0f ? UmHud->Layout.PxPerSu : 1.0f;
  return UmHud->Feed.CoversPoint(FVector2D(X / Px, Y / Px) - UmHud->OriginSu);
}
