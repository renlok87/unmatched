// VS-3 HB-24 / HB-25 (S08/UI/UmHudHand.h): UMG HAND build, refresh, click/double-click/inspect handlers, and cursor
// hit-test on the game-mode side.
#include "S08FlowGameMode.h"

#include "S08FlowGameModeUmHudInternal.h"
#include "S08TraceLog.h"
#include "UI/UmGameHud.h"
#include "UI/UmHudHand.h"
#include "UI/UmHudRoot.h"
#include "UI/UmScreenInspect.h"

namespace S08UmHudHand {
/** 2026-10-21 playtest F1: UmHudHand::PressedIndex with the hand's own model and hover (none without the UMG hand). */
int32 HandIndexOf(const FS09PlayerPanel& Own, const UUmHudHand* Hand, const FString& InstanceId, const TCHAR** OutSrc) {
  static const FUmHandModel NoModel;
  return UmHudHand::PressedIndex(Own, Hand ? Hand->GetModel() : NoModel, Hand ? Hand->GetHoverIndex() : INDEX_NONE,
                                 InstanceId, OutSrc);
}
}  // namespace S08UmHudHand

void AS08FlowGameMode::BuildUmHand() {
  UUmGameHud* Game = UmHudRoot ? UmHudRoot->GetGameHud() : nullptr;
  if (!UmHud.IsValid() || !Game) return;
  if (UmHud->Blocks.IsSlate(FName(TEXT("hand")))) {
#if !UE_BUILD_SHIPPING
    ArtHud.PendingTrace.Add(TEXT("HUD-HAND-UMG impl=slate reason=-S08SlateHud=hand"));
#endif
    return;
  }
  UUmHudHand* Hand = CreateWidget<UUmHudHand>(Game, UUmHudHand::WidgetClass());
  if (!Hand || !Game->SetBlock(EUmGameSlot::Hand, Hand)) {
    ArtHud.PendingTrace.Add(TEXT("HUD-HAND-UMG impl=umg created=0 reason=create-failed"));
    return;
  }
  UmHud->Hand = Hand;
  TWeakObjectPtr<AS08FlowGameMode> WeakThis(this);
  Hand->SetInput(
      HudPress,
      [WeakThis](const FS09HudPressOutcome& Outcome, const FString& Id) {
        if (AS08FlowGameMode* Self = WeakThis.Get()) Self->HandleUmHandPress(Outcome, Id);
      },
      [WeakThis](const FString& Id) {
        if (AS08FlowGameMode* Self = WeakThis.Get()) Self->HandleUmHandInspect(Id);
      },
      [WeakThis](const FString& Id) {
        if (AS08FlowGameMode* Self = WeakThis.Get()) Self->HandleUmHandPlay(Id);
      });
  Hand->SetVisibility(ESlateVisibility::Collapsed);  // RefreshUmHand shows it with the live match HUD
  FString Missing;
  ArtHud.PendingTrace.Add(FString::Printf(TEXT("HUD-HAND-UMG impl=umg created=1 source=%s parts=%d missing=%s"),
                                          *Hand->SourceName(), Hand->HasAllParts(&Missing) ? 1 : 0,
                                          Missing.IsEmpty() ? TEXT("-") : *Missing));
}

bool AS08FlowGameMode::UmHandOnUmg() const { return UmHud.IsValid() && UmHud->Hand.IsValid(); }

bool AS08FlowGameMode::RefreshUmHand() {
  if (!UmHandOnUmg()) return false;
  FUmHudRuntime& R = *UmHud;
  const FS09PlayerPanel* Own = Hud.ViewerPanel();
  // the own hero slug: the scan keys heroSlug:cardSlug and the back (kept when the hero leaves the projection)
  if (Own) {
    for (const FS08BoardFighter& F : MatchState.Fighters) {
      if (F.OwnerId != Own->PlayerId || F.HeroSlug.IsEmpty()) continue;
      R.HandHeroSlug = F.HeroSlug;
      if (F.bIsHero) break;
    }
  }
  UmHudHand::FGatherIn In;
  In.Own = Own;
  In.Ui = &CommandUi;
  In.Fighters = &MatchState.Fighters;
  In.ViewerId = ViewerIdNow();
  In.InspectedIndex = bInspecting && InspectedSource == 0 ? InspectedHandIndex : -1;
  In.bLowered = MatchPresentation->HandLower.IsLowered();
  In.bStartHand = Hud.TurnCount <= 1;
  In.HeroSlug = R.HandHeroSlug;
  FUmHandModel Model = UmHudHand::Gather(In);
  // the live match HUD only (the result screen, an aborted room and the lobby have no hand)
  const bool bAborted = Flow.IsValid() && Flow->GetStage() == ES08Stage::Started && Flow->IsRoomAborted();
  Model.bShow = Model.bShow && Hud.bValid && !Hud.bGameOver && !bAborted && Own != nullptr;
  R.Hand->ApplyModel(Model);
  UmNoteCardFlashes(R.Hand->TakePlayedFlashes(), Hud.SequenceNumber);  // VS-4 CP-21: CUE-006 (G-CUE)
  return true;
}

void AS08FlowGameMode::HandleUmHandPress(const FS09HudPressOutcome& Outcome, const FString& InstanceId) {
  TWeakObjectPtr<AS08FlowGameMode> WeakThis(this);
  // DE-014 / UI-INP-011: the old hand.<instance> action - the card by its CURRENT position (a snapshot may have moved it)
  HandleHudPressOutcome(Outcome, TFunction<FS09Reason()>(), [WeakThis, InstanceId]() {
    AS08FlowGameMode* Self = WeakThis.Get();
    const FS09PlayerPanel* Own = Self ? Self->Hud.ViewerPanel() : nullptr;
    if (!Own) return;
    const UUmHudHand* Hand = Self->UmHud.IsValid() ? Self->UmHud->Hand.Get() : nullptr;
    const TCHAR* Src = TEXT("exact");
    const int32 Index = S08UmHudHand::HandIndexOf(*Own, Hand, InstanceId, &Src);
    if (FCString::Strcmp(Src, TEXT("exact")) != 0) {
      // 2026-10-15 playtest (defense window) / RC B1 / 2026-10-21 F1: the pressed widget's id was not in the hand
      TArray<FString> Ids;
      for (const FS09CardView& C : Own->Cards) Ids.Add(C.InstanceId);
      FS08Trace::Write(FString::Printf(TEXT("HUD-HAND press-miss id=%s fallback=%d src=%s hand=%s hover=%d"), *InstanceId,
                                       Index, Src, *FString::Join(Ids, TEXT(",")), Hand ? Hand->GetHoverIndex() : -2));
    }
    if (Index == INDEX_NONE) {
      Self->ShowReason(FS09Reason::Make(TEXT("why.state.changed")), 3.0f);
      // the same model would keep the stale widget: the hand rewires every card from the current hand
      if (Self->UmHud.IsValid() && Self->UmHud->Hand.IsValid()) Self->UmHud->Hand->ResyncCards();
      Self->RefreshHud();  // the hand widget redraws from the current hand
      return;
    }
    Self->HandleHandCardClick(Index, ES09InputSource::Click);
  });
}

void AS08FlowGameMode::HandleUmHandPlay(const FString& PressedId) {
  // UI-INP-003: the double click plays - its first click already selected the card; the scheme and the defense card
  // then go as with Enter (an attack goes on its own once complete, DE-020)
  const FS09PlayerPanel* Own = Hud.ViewerPanel();
  if (!Own) return;
  // 2026-10-21 playtest F1: a stale widget id resolves like a press (the card under the pointer)
  const int32 Index = S08UmHudHand::HandIndexOf(*Own, UmHud.IsValid() ? UmHud->Hand.Get() : nullptr, PressedId, nullptr);
  if (Index == INDEX_NONE) return;
  const FString InstanceId = Own->Cards[Index].InstanceId;
  const bool bScheme = CommandUi.Mode == ES09CommandMode::SchemeChoice;
  const bool bDefense = CommandUi.Mode == ES09CommandMode::CombatDefense;
  if (!bScheme && !bDefense) return;
  const FString& Selected = bScheme ? CommandUi.SchemeCardId : CommandUi.DefenseCardId;
  if (Selected != InstanceId) HandleHandCardClick(Index, ES09InputSource::Click);
  FS08Trace::Write(FString::Printf(TEXT("HUD-HAND play=%s index=%d"), bScheme ? TEXT("scheme") : TEXT("defense"), Index));
  if ((bScheme ? CommandUi.SchemeCardId : CommandUi.DefenseCardId) == InstanceId) ConfirmCombat();
}

void AS08FlowGameMode::HandleUmHandInspect(const FString& PressedId) {
  const FS09PlayerPanel* Own = Hud.ViewerPanel();
  if (!Own) return;
  const int32 Index = S08UmHudHand::HandIndexOf(*Own, UmHud.IsValid() ? UmHud->Hand.Get() : nullptr, PressedId, nullptr);
  if (Index == INDEX_NONE) return;
  // 04 §2.6: the right button opens the inspector on the card (VS-4 H13: the UMG INSPECT)
  NoteUmInspectSource(static_cast<uint8>(EUmInspectSource::Hand));
  InspectCard(Own->Cards[Index]);
  InspectedHandIndex = Index;
  DiscardBrowserIndex = -1;
  InspectedSource = 0;
  RefreshHud();
}

bool AS08FlowGameMode::UmHudCursorOverHand(float X, float Y) const {
  if (!UmHandOnUmg() || !UmHud->bLayout) return false;
  const UUmHudHand* Hand = UmHud->Hand.Get();
  if (!UmGameHudSlots::ShownByProperty(Hand) || Hand->GetRow().CardPos.Num() == 0) return false;
  // the resting row (the raise of a selected card included), not the lowered one: no flicker at its top edge
  const UmHudHand::FRow& Row = Hand->GetRow();
  const float Px = UmHud->Layout.PxPerSu > 0.0f ? UmHud->Layout.PxPerSu : 1.0f;
  const float Top = (Row.CardTopSu - UmHudHand::CaptionSu) * Px;
  return X >= Row.LeftSu * Px && X <= Row.RightSu * Px && Y >= Top;
}
