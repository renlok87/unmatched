// ROAD-01 Stage 3: authoritative match state store consolidating BoardModel, Fighters,
// ShownFighters (HUD hold projection), SlotHeldFighters (pre-scheme slot hold), and AppliedCount.
// Pure world-free struct with deterministic projection helpers.
#pragma once

#include "CoreMinimal.h"
#include "S09CombatStage.h"
#include "../S08/S08BoardModel.h"
#include "../S08/S08Contracts.h"

struct UNMATCHED_API FS09MatchState {
  FS08BoardModel BoardModel;
  TArray<FS08BoardFighter> Fighters;
  TArray<FS08BoardFighter> ShownFighters;
  TArray<FS08BoardFighter> SlotHeldFighters;
  int32 AppliedCount = 0;

  void ResetBoardAndFighters() {
    Fighters.Reset();
    BoardModel = FS08BoardModel();
  }

  void ResetProjections() {
    ShownFighters.Reset();
    SlotHeldFighters.Reset();
  }

  void ResetAll() {
    ResetBoardAndFighters();
    ResetProjections();
    AppliedCount = 0;
  }

  /** Decodes authoritative board topology/grid and fighters from a snapshot. */
  void DecodeFromSnapshot(const FS08Snapshot& Snapshot, bool bIncrementApplied = true) {
    BoardModel.Decode(Snapshot.BoardState);
    FS08BoardModel::DecodeFighters(Snapshot.Fighters, Fighters);
    if (bIncrementApplied) ++AppliedCount;
  }

  const FS08BoardFighter* FindFighter(const FString& FighterId) const {
    if (FighterId.IsEmpty()) return nullptr;
    return Fighters.FindByPredicate([&FighterId](const FS08BoardFighter& F) { return F.Id == FighterId; });
  }

  /** Active HUD fighter projection: ShownFighters while any staging/slot hold is active, else authoritative Fighters. */
  const TArray<FS08BoardFighter>& ActiveHudFighters(bool bAnyHoldActive) const {
    return bAnyHoldActive ? ShownFighters : Fighters;
  }

  const FS08BoardFighter* FindShownFighter(const FString& FighterId, bool bAnyHoldActive) const {
    if (FighterId.IsEmpty()) return nullptr;
    return ActiveHudFighters(bAnyHoldActive).FindByPredicate(
        [&FighterId](const FS08BoardFighter& F) { return F.Id == FighterId; });
  }

  /** Applies the pre-scheme fighter hold (position, health, defeated, effects) onto InOutView. */
  void ApplySlotHold(TArray<FS08BoardFighter>& InOutView, bool bSlotHoldsEffect) const {
    if (!bSlotHoldsEffect || SlotHeldFighters.Num() == 0) return;
    for (FS08BoardFighter& Fighter : InOutView) {
      const FS08BoardFighter* Before = SlotHeldFighters.FindByPredicate(
          [&Fighter](const FS08BoardFighter& Entry) { return Entry.Id == Fighter.Id; });
      if (!Before) continue;
      Fighter.X = Before->X;
      Fighter.Y = Before->Y;
      Fighter.Health = Before->Health;
      Fighter.bDefeated = Before->bDefeated;
      Fighter.Effects = Before->Effects;
    }
  }

  /** Re-derives ShownFighters (HUD view) and optionally OutBoardView (3D board view) from authoritative Fighters
   *  with combat, ability, and card-slot presentation holds applied. */
  void RebuildProjections(const FS09CombatHold& CombatHold, const FS09CombatHold& AbilityHold,
                          bool bSlotHoldsEffect, TArray<FS08BoardFighter>* OutBoardView = nullptr) {
    ShownFighters = Fighters;
    CombatHold.Apply(ShownFighters, /*bBoardView=*/false);
    AbilityHold.Apply(ShownFighters, /*bBoardView=*/false);
    ApplySlotHold(ShownFighters, bSlotHoldsEffect);
    if (OutBoardView) {
      *OutBoardView = Fighters;
      CombatHold.Apply(*OutBoardView, /*bBoardView=*/true);
      AbilityHold.Apply(*OutBoardView, /*bBoardView=*/true);
      ApplySlotHold(*OutBoardView, bSlotHoldsEffect);
    }
  }
};
