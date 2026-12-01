// ROAD-01 Stage 3: US08MatchPresentationComponent implementation.
#include "S08MatchPresentationComponent.h"

US08MatchPresentationComponent::US08MatchPresentationComponent() {
  PrimaryComponentTick.bCanEverTick = false;
}

void US08MatchPresentationComponent::EndPlay(const EEndPlayReason::Type EndPlayReason) {
  ResetMatchPresentation();
  Super::EndPlay(EndPlayReason);
}

void US08MatchPresentationComponent::ResetMatchPresentation() {
  LastCombatResult = FS09CombatResult();
  PrevApplied = FS08Snapshot();
  bHasPrevApplied = false;
  CombatStartTargetId.Reset();
  CombatStartFighterHealth.Reset();
  CombatStage = FS09CombatStage();
  AbilityStage = FS09AbilityStage();
  CueDispatcher = FS08CueDispatcher();
  DeathStage = FS09DeathStage();
  ResultGate.Reset();
  PlayedCards.Reset();
  CardSlot.Reset();
  HandLower.Reset();
  SlotHeldCues.Reset();
  SlotCarryCues.Reset();
  SlotCarrySeq = -1;
  CardSlotBuiltRevision = MAX_uint32;
  bCardSlotHidesChoice = false;
  bHandPreviewHidden = false;
  bCardSlotQueueOpen = false;
  bCardSlotBuiltHolding = false;
  HandOffsetApplied = 0.0f;
  DeferredDamage.Reset();
  FieldFx.Reset();
  OldPathFade.Reset();
  CombatFx.Reset();
  AbilityFx.Reset();
  BoardAliveById.Reset();
  FallSeq = -1;
  bCombatDamageShownEarly = false;
  bCombatOutcomeShown = false;
  CombatEffectHudKey = -1;
  CombatSkipFrame = MAX_uint64;
  {
    const FS09CatchupConfig KeptCatchupCfg = PresentationCatchup.GetConfig();
    PresentationCatchup = FS09PresentationCatchup();
    PresentationCatchup.Configure(KeptCatchupCfg);
  }
}

void US08MatchPresentationComponent::TakeDueDeferredDamage(int64 NowMs, TArray<FS08DeferredDamage>& OutDue) {
  if (DeferredDamage.Num() == 0) return;
  for (int32 I = 0; I < DeferredDamage.Num();) {
    if (DeferredDamage[I].DueMs <= NowMs) {
      OutDue.Add(DeferredDamage[I]);
      DeferredDamage.RemoveAt(I);
    } else {
      ++I;
    }
  }
}

void US08MatchPresentationComponent::FlushDeferredDamageNow(int64 NowMs) {
  for (FS08DeferredDamage& D : DeferredDamage) {
    D.DueMs = FMath::Min(D.DueMs, NowMs);
  }
}

bool US08MatchPresentationComponent::IsPresentationIdle() const {
  return !CombatStage.IsActive() && !AbilityStage.IsActive() && !CardSlot.HoldsEffect() &&
         !CardSlot.IsVisible() && !HandLower.IsLowered() && !LastCombatResult.bValid && !bHasPrevApplied &&
         DeferredDamage.Num() == 0 && SlotHeldCues.Num() == 0 && SlotCarryCues.Num() == 0 &&
         BoardAliveById.Num() == 0 && FieldFx.Moves.Num() == 0 && FieldFx.Chevrons.Num() == 0 &&
         FieldFx.DustDone.Num() == 0 && CombatFx.Stars.Num() == 0 && CombatFx.Heals.Num() == 0 &&
         AbilityFx.Embers.Num() == 0 && AbilityFx.WasDissolving.Num() == 0;
}
