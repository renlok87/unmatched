// ROAD-01 Stage 3: UActorComponent owning match-scoped presentation state (CombatStage, AbilityStage,
// DeathStage, ResultGate, CardSlot, HandLower, FieldFx, OldPathFade, CombatFx, AbilityFx, DeferredDamage,
// PresentationCatchup, CueDispatcher, and combat result tracking) with a single atomic ResetMatchPresentation().
#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "S08Contracts.h"
#include "S08CueDispatcher.h"
#include "S08FlowController.h"
#include "Fx/S08AbilityFx.h"
#include "Fx/S08CombatFx.h"
#include "Fx/S08FieldFx.h"
#include "Fx/S08LastPathFade.h"
#include "../S09/S09AbilityStage.h"
#include "../S09/S09CardSlot.h"
#include "../S09/S09CombatStage.h"
#include "../S09/S09DeathStage.h"
#include "../S09/S09PresentationCatchup.h"
#include "../S09/S09ResultScreen.h"
#include "S08MatchPresentationComponent.generated.h"

/** Readable post-combat summary (privacy-safe: own committed values and the damage number only). */
struct FS09CombatResult {
  bool bValid = false;
  int32 SequenceNumber = 0;
  int32 Damage = -1;         // net health lost; -1 when the opening snapshot is unavailable
  FString TargetFighterId;   // attacked fighter (own or enemy - public board id)
  bool bViewerWasDefender = false;
  bool bViewerWasAttacker = false;
  int32 OwnCommittedValue = -1;  // attack (attacker) / defense (defender) value
  FString OutcomeLine;           // prebuilt human-readable result
  float ShownAt = -1.0f;
};

/** Damage cue held until a moving target arrives (MS-E-48 cascade). */
struct FS08DeferredDamage {
  FString FighterId;
  int32 Damage = 0;
  int32 Seq = 0;
  int64 DueMs = 0;
};

UCLASS(ClassGroup = (S08))
class UNMATCHED_API US08MatchPresentationComponent : public UActorComponent {
  GENERATED_BODY()

public:
  US08MatchPresentationComponent();

  virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;

  /** AUD-P0-19 / AUD-P1-21 / AUD-ARC-04 / ROAD-01: single atomic reset of all match-scoped
   *  presentation, staging, card-slot, FX, and deferred-damage state (preserving catch-up config). */
  void ResetMatchPresentation();

  /** True while combat staging, ability staging, or opponent scheme slot holds fighter presentation. */
  bool HasAnyFighterHold() const {
    return CombatStage.GetHold().IsSet() || AbilityStage.GetHold().IsSet() || CardSlot.HoldsEffect();
  }

  /** Extracts all deferred damage entries whose DueMs <= NowMs. */
  void TakeDueDeferredDamage(int64 NowMs, TArray<FS08DeferredDamage>& OutDue);

  /** Pulls all deferred damage due times to NowMs (called on move skip). */
  void FlushDeferredDamageNow(int64 NowMs);

  /** True when all staging/deferred/FX/slot queues are clean (helper for lifecycle assertions & tests). */
  bool IsPresentationIdle() const;

  // ---- Combat & ability staging ----
  FS09CombatResult LastCombatResult;
  FS08Snapshot PrevApplied;
  bool bHasPrevApplied = false;
  FString CombatStartTargetId;
  TMap<FString, int32> CombatStartFighterHealth;
  FS08CueDispatcher CueDispatcher;
  FS09CombatStage CombatStage;
  FS09AbilityStage AbilityStage;
  FS09DeathStage DeathStage;
  FS09ResultGate ResultGate;
  FS09PresentationCatchup PresentationCatchup;

  // ---- Card slot & hand lowering (DE-026) ----
  FS09PlayedCardWatch PlayedCards;
  FS09SourceSlot CardSlot;
  FS09HandLower HandLower;
  TArray<FS08Cue> SlotHeldCues;
  TArray<FS08Cue> SlotCarryCues;
  int32 SlotCarrySeq = -1;
  uint32 CardSlotBuiltRevision = MAX_uint32;
  bool bCardSlotHidesChoice = false;
  bool bHandPreviewHidden = false;
  bool bCardSlotQueueOpen = false;
  bool bCardSlotBuiltHolding = false;
  float HandOffsetApplied = 0.0f;

  // ---- Field / combat / ability FX state ----
  FS08FieldFxState FieldFx;
  FS08OldPathFade OldPathFade;
  FS08CombatFxState CombatFx;
  FS08AbilityFxState AbilityFx;

  // ---- Deferred damage & staging HUD bookkeeping ----
  TArray<FS08DeferredDamage> DeferredDamage;
  TMap<FString, bool> BoardAliveById;
  int32 FallSeq = -1;
  bool bCombatDamageShownEarly = false;
  bool bCombatOutcomeShown = false;
  int32 CombatEffectHudKey = -1;
  uint64 CombatSkipFrame = MAX_uint64;
};
