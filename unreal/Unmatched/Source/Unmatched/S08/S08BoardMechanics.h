// Stage C + Stage E: Board Special Mechanics model for all 29 Unmatched maps.
// World-free, deterministic C++ mirror of backend/src/games/board-mechanics.ts
// covering all 6 special-mechanics groups:
//   1. Secret Passages (baskerville-manor, soho, king-solomons-mine)
//   2. Heorot Portable Doors (heorot: 4 entrances, 3 portable tokens, startClosed=0)
//   3. Directional & Special Transitions:
//      - High Ground arrows (hanging-gardens: +1 uncancellable adjacent attack)
//      - One-Way drops (raptor-paddock, kaer-morhen, santas-workshop; combat stays 2-way)
//      - Deck Connectors (naglfar: 4 colored vertical links, adjacent for all purposes)
//      - Conveyor Belt (santas-workshop: 6 conveyor spaces -> empty yellow gift bin)
//   4. Marvel Battlefield Item Tokens (hells-kitchen, helicarrier, navy-pier,
//      sanctum-sanctorum, the-raft)
//   5. Large Fighter 2-Space Occupancy helpers (t-rex-paddock + general Large rules)
//   6. Tales to Amaze Co-op Board State (mcminnville-or 8 Alien Fields 1..8,
//      point-pleasant 4 Mothman Bridges 1..4 with Doom counters & BOOST discard)
//
// Parses cleanly from topology.json `mechanics` block OR top-level graph fields
// (`secretPassages`, `doors`, `highGroundArrows`, `oneWayEdges`, `deckConnectors`,
// `conveyorTrack`, `itemTokens`, `alienFields`, `bridges`, `specialRules`).
#pragma once

#include "CoreMinimal.h"

class FJsonObject;
class FJsonValue;
class FS08BoardModel;

/** Canonical undirected space pair (first <= second ordinally). */
struct UNMATCHED_API FS08SpacePair {
  FString SpaceA;
  FString SpaceB;

  FS08SpacePair() = default;
  FS08SpacePair(const FString& InA, const FString& InB);

  bool Matches(const FString& A, const FString& B) const;
  bool Contains(const FString& SpaceId) const { return SpaceA == SpaceId || SpaceB == SpaceId; }
  FString Other(const FString& SpaceId) const {
    if (SpaceA == SpaceId) return SpaceB;
    if (SpaceB == SpaceId) return SpaceA;
    return FString();
  }
  bool operator==(const FS08SpacePair& OtherPair) const {
    return SpaceA == OtherPair.SpaceA && SpaceB == OtherPair.SpaceB;
  }
};

// ---- Group 2: Heorot Portable Doors -----------------------------------------

struct UNMATCHED_API FS08DoorwayDef {
  FString Id;
  FString Label;
  FString LabelRu;
  FVector2D AnchorPx = FVector2D::ZeroVector;
  TArray<FS08SpacePair> Edges;

  bool CoversEdge(const FString& SpaceA, const FString& SpaceB) const;
};

struct UNMATCHED_API FS08DoorState {
  int32 MaxTokens = 0;      // 3 on Heorot
  int32 HallEntrances = 0;  // 4 on Heorot
  int32 StartClosed = 0;    // 0 on Heorot (all start OPEN)
  TArray<FS08DoorwayDef> Doorways;
  /** Runtime set of currently closed doorway IDs (cardinality <= MaxTokens). */
  TSet<FString> ClosedDoorwayIds;
  /** Placement order of closed doors (oldest first). */
  TArray<FString> ClosedOrder;

  bool IsConfigured() const { return Doorways.Num() > 0 || MaxTokens > 0; }
  int32 AvailableTokens() const { return FMath::Max(0, MaxTokens - ClosedDoorwayIds.Num()); }
  bool HasDoorway(const FString& DoorwayId) const;
  bool IsDoorClosed(const FString& DoorwayId) const { return ClosedDoorwayIds.Contains(DoorwayId); }

  /** Opens a closed doorway, returning its portable token to the pool (costs 1 movement in Maneuver). */
  bool OpenDoor(const FString& DoorwayId);

  /** Closes an open doorway (0 movement cost). If all tokens are already placed on other doorways,
   *  MoveFromDoorwayId may name a currently closed doorway whose token is relocated here. */
  bool CloseDoor(const FString& DoorwayId, const FString& MoveFromDoorwayId = FString());

  /** Returns the doorway ID whose threshold crosses (SpaceA, SpaceB), or empty if none. */
  FString FindDoorwayForEdge(const FString& SpaceA, const FString& SpaceB) const;

  /** True iff (SpaceA, SpaceB) crosses a currently CLOSED doorway (blocks move, adjacency, LoS, attacks). */
  bool IsEdgeBlockedByDoor(const FString& SpaceA, const FString& SpaceB) const;

  /** Adjacency check with doors applied (closed doors sever adjacency for melee/ranged/effects). */
  bool AreSpacesAdjacent(const FString& SpaceA, const FString& SpaceB, bool bBaseLinked = true) const;

  /** Movement check across an edge (closed doors block movement until opened). */
  bool CanMoveAcrossEdge(const FString& SpaceA, const FString& SpaceB, bool bBaseLinked = true) const;

  /** Movement point cost to open a closed doorway (1 if closed, 0 if already open). */
  int32 OpenDoorMoveCost(const FString& DoorwayId) const { return IsDoorClosed(DoorwayId) ? 1 : 0; }

  /** Movement point cost to close an open doorway (always 0 per Heorot rules). */
  static constexpr int32 CloseDoorMoveCost() { return 0; }

  /** Resets runtime door state back to StartClosed (0 = all open). */
  void ResetToStart();
};

// ---- Group 3: Directional & Special Transitions -----------------------------

struct UNMATCHED_API FS08HighGroundArrow {
  FString FromSpace;
  FString ToSpace;
  int32 Bonus = 1;
};

struct UNMATCHED_API FS08OneWayEdge {
  FString FromSpace;
  FString ToSpace;
  FString Label;
};

struct UNMATCHED_API FS08DeckConnector {
  FString Id;
  FString Symbol;
  FString ColorName;
  FString ColorHex;
  FString UpperSpace;
  FString LowerSpace;
  bool bAdjacentForAllPurposes = true;

  bool Matches(const FString& A, const FString& B) const {
    return (UpperSpace == A && LowerSpace == B) || (UpperSpace == B && LowerSpace == A);
  }
};

struct UNMATCHED_API FS08ConveyorStep {
  int32 Index = 0;
  FString SpaceId;
  FString NextSpaceId;  // next conveyor space id, or "gift-bin-yellow" / empty for catapult
  FString Direction;
};

struct UNMATCHED_API FS08ConveyorShiftEntry {
  FString FighterId;
  FString FromSpace;
  FString ToSpace;
  bool bCatapultedToGiftBin = false;
};

// ---- Group 4: Marvel Battlefield Item Tokens --------------------------------

struct UNMATCHED_API FS08ItemTokenSlot {
  int32 SlotIndex = 0;
  FString SpaceId;
  FString Kind;      // "combat" | "scheme"
  FString Icon;
  FString ColorHex;
  FVector2D AnchorPx = FVector2D::ZeroVector;
  bool bAvailable = true;
  FString HeldByFighterId;
};

// ---- Group 5: Large Fighter 2-Space Helpers ---------------------------------

struct UNMATCHED_API FS08FighterFootprint {
  FString PrimarySpace;
  FString SecondarySpace;  // empty for standard 1-space fighters

  FS08FighterFootprint() = default;
  explicit FS08FighterFootprint(const FString& InPrimary, const FString& InSecondary = FString())
      : PrimarySpace(InPrimary), SecondarySpace(InSecondary) {}

  bool IsValid() const { return !PrimarySpace.IsEmpty(); }
  bool IsLarge() const { return !PrimarySpace.IsEmpty() && !SecondarySpace.IsEmpty() && SecondarySpace != PrimarySpace; }
  bool OccupiesSpace(const FString& SpaceId) const {
    return !SpaceId.IsEmpty() && (PrimarySpace == SpaceId || (!SecondarySpace.IsEmpty() && SecondarySpace == SpaceId));
  }
  TArray<FString> Spaces() const;
};

struct UNMATCHED_API FS08LargeFighterRules {
  int32 SpacesOccupied = 2;
  int32 MeleeReachSpaces = 2;
  bool bIgnoresOneWayPaths = true;
  bool bCannotUseSecretPassages = true;
};

// ---- Group 6: Tales to Amaze Co-op Board State ------------------------------

struct UNMATCHED_API FS08AlienFieldState {
  int32 Id = 0;  // 1..8 on mcminnville-or
  FString Label;
  FString Region;
  TArray<FString> PerimeterSpaces;
  FVector2D CenterPx = FVector2D::ZeroVector;
  int32 AlienTokens = 0;
  int32 MaxAlienTokens = 8;

  bool BordersSpace(const FString& SpaceId) const { return !SpaceId.IsEmpty() && PerimeterSpaces.Contains(SpaceId); }
};

struct UNMATCHED_API FS08BridgeState {
  int32 Id = 0;  // 1..4 on point-pleasant
  FString Label;
  FString Location;
  FString SpaceA;
  FString SpaceB;
  FVector2D AnchorPx = FVector2D::ZeroVector;
  FString TokenType;  // "Covered Bridge" | "Drawbridge" | "Suspension Bridge" | "Truss Bridge"
  int32 DoomCounters = 0;
  int32 MaxDoomCounters = 8;
  bool bDestroyed = false;

  bool ConnectsSpaces(const FString& A, const FString& B) const {
    return (SpaceA == A && SpaceB == B) || (SpaceA == B && SpaceB == A);
  }
  bool BordersSpace(const FString& SpaceId) const {
    return !SpaceId.IsEmpty() && (SpaceA == SpaceId || SpaceB == SpaceId);
  }
};

struct UNMATCHED_API FS08BridgeDiscardResult {
  bool bValid = false;
  int32 BridgeId = 0;
  int32 DoomRemoved = 0;
  int32 RemainingDoom = 0;
  bool bBridgeEffectActivated = false;
};

// ---- Aggregate Board Special Mechanics State --------------------------------

struct UNMATCHED_API FS08BoardMechanics {
  FString MapKey;
  FString TrayPreset;  // optional metadata: "T2" | "T2-LG"
  FString BoardSizeClass;  // optional metadata: "std" | "2p" | "lg"

  // Group 1: Secret Passages (baskerville-manor, soho, king-solomons-mine)
  TArray<FString> SecretPassageSpaces;
  TArray<FS08SpacePair> SecretPassagePairs;
  bool bSecretPassagesAllowLarge = false;

  // Group 2: Heorot Doors (heorot)
  FS08DoorState DoorState;

  // Group 3a: Hanging Gardens High Ground
  TArray<FS08HighGroundArrow> HighGroundArrows;
  bool bHighGroundCancelableByFeint = false;

  // Group 3b: One-Way Drops (raptor-paddock, kaer-morhen, santas-workshop)
  TArray<FS08OneWayEdge> OneWayEdges;
  bool bLargeFightersIgnoreOneWay = true;

  // Group 3c: Naglfar Deck Connectors
  TArray<FS08DeckConnector> DeckConnectors;

  // Group 3d: Santa's Workshop Conveyor Belt
  TArray<FS08ConveyorStep> ConveyorTrack;
  FString ConveyorCatapultSpace;
  FString ConveyorLaunchZone;  // "yellow"
  TArray<FString> GiftBinSpaces;
  bool bConveyorAffectsLargeFighters = false;

  // Group 4: Marvel Battlefield Item Tokens
  TArray<FS08ItemTokenSlot> ItemTokenSlots;

  // Group 5: Large Fighter rules
  bool bHasLargeFighterRules = false;
  FS08LargeFighterRules LargeFighterRules;

  // Group 6: Tales to Amaze Co-op (mcminnville-or, point-pleasant)
  bool bCoopModeActive = false;
  int32 ThreatTrack = 0;
  int32 MaxThreatTrack = 10;
  TArray<FS08AlienFieldState> AlienFields;
  TArray<FS08BridgeState> Bridges;

  void Reset();

  /** True if any special mechanics group is populated on this board. */
  bool HasAnyMechanics() const;
  bool HasDirectedMovementRestrictions() const { return OneWayEdges.Num() > 0; }

  /** Decodes special mechanics from a boardState, topology.json, graph.json, or mechanics JSON object.
   *  Supports BOTH nested `mechanics` / `special` / `features.mechanics` objects AND top-level fields. */
  bool DecodeFromJson(const TSharedPtr<FJsonObject>& RootObject);
  bool DecodeFromJsonText(const FString& JsonText, FString* OutError = nullptr);

  // ---- Group 1: Secret Passages ----
  /** True iff a fighter may move from SpaceA to SpaceB via a secret passage (1 movement).
   *  Always false for Large fighters; secret passages do NOT make spaces adjacent for combat/effects. */
  bool CanUseSecretPassage(const FString& SpaceA, const FString& SpaceB, bool bIsLargeFighter = false) const;
  TArray<FString> GetSecretPassageDestinations(const FString& FromSpace, bool bIsLargeFighter = false) const;

  // ---- Group 3a: High Ground ----
  /** Returns +1 (or arrow's bonus) when AttackerSpace -> DefenderSpace matches a High Ground arrow
   *  for an adjacent attack. Uncancellable by Feint (IsHighGroundBonusCancelable() == false). */
  int32 GetHighGroundAttackBonus(const FString& AttackerSpace, const FString& DefenderSpace,
                                 bool bIsAdjacentAttack = true) const;
  bool IsHighGroundBonusCancelable() const { return bHighGroundCancelableByFeint; }

  // ---- Group 3b: One-Way Edges ----
  /** True iff movement From -> To is allowed with respect to one-way drop restrictions.
   *  Combat/adjacency stay bidirectional; Large fighters ignore one-way drops when bLargeFightersIgnoreOneWay. */
  bool CanTraverseDirectedEdge(const FString& FromSpace, const FString& ToSpace, bool bIsLargeFighter = false) const;
  bool IsOneWayRestrictedReverse(const FString& FromSpace, const FString& ToSpace) const;

  // ---- Group 3c: Deck Connectors ----
  bool IsDeckConnectorEdge(const FString& SpaceA, const FString& SpaceB) const;
  TArray<FString> GetDeckConnectorPeers(const FString& SpaceId) const;

  // ---- Group 3d: Conveyor Belt ----
  bool IsOnConveyor(const FString& SpaceId) const;
  /** Computes destination space for a fighter on SpaceId when the conveyor shifts 1 step toward the
   *  yellow gift bin. Large fighters are immune (returns SpaceId). Blocked next space stays in place. */
  FString ComputeConveyorDestination(const FString& SpaceId, const TSet<FString>& OccupiedSpaces,
                                     bool bIsLargeFighter = false,
                                     const TArray<FString>* OverrideGiftBinSpaces = nullptr) const;
  /** Simultaneous end-of-turn shift for all fighters currently on the conveyor track (back-to-front). */
  TArray<FS08ConveyorShiftEntry> ResolveConveyorTurnEnd(
      const TArray<TPair<FString, TPair<FString, bool>>>& FightersOnBoard,
      const TArray<FString>* OverrideGiftBinSpaces = nullptr) const;

  // ---- Group 4: Marvel Battlefield Item Tokens ----
  const FS08ItemTokenSlot* FindAvailableItemAtSpace(const FString& SpaceId) const;
  bool PickupItemAtSpace(const FString& SpaceId, const FString& FighterId, FS08ItemTokenSlot* OutPicked = nullptr);
  bool ConsumeItemSlot(int32 SlotIndex);
  bool ConsumeItemAtSpace(const FString& SpaceId);
  int32 CountAvailableItems() const;
  void ResetItemTokens();

  // ---- Group 5: Large Fighter 2-Space Helpers ----
  /** True iff TargetSpace is adjacent to either PrimarySpace or SecondarySpace of Footprint
   *  (respecting closed doors & intact co-op bridges, excluding secret-passage-only links). */
  bool IsSpaceAdjacentToFootprint(const FS08BoardModel& Board, const FS08FighterFootprint& Footprint,
                                  const FString& TargetSpace) const;
  /** True iff TargetSpace is within Large fighter melee reach (default 2 spaces, over intervening fighters). */
  bool IsWithinLargeMeleeReach(const FS08BoardModel& Board, const FS08FighterFootprint& Footprint,
                               const FString& TargetSpace, int32 MaxReach = 2) const;
  /** True iff a Large fighter can legally occupy the pair (SpaceA, SpaceB): both passable spaces on Board,
   *  connected by a valid non-blocked adjacency edge, and neither occupied by another fighter. */
  bool CanOccupyPair(const FS08BoardModel& Board, const FString& SpaceA, const FString& SpaceB,
                     const TSet<FString>& OccupiedByOtherFighters) const;
  /** Union of all zones belonging to any space occupied by Footprint. */
  TArray<FString> FootprintZones(const FS08BoardModel& Board, const FS08FighterFootprint& Footprint) const;

  // ---- Group 6a: McMinnville OR Alien Fields ----
  FS08AlienFieldState* FindAlienField(int32 FieldId);
  const FS08AlienFieldState* FindAlienField(int32 FieldId) const;
  TArray<int32> GetAlienFieldsBorderingSpace(const FString& SpaceId) const;
  /** Places Count alien tokens into FieldId; if field is full, overflows into ThreatTrack. */
  bool PlaceAlienInField(int32 FieldId, int32 Count = 1, bool* bOutAdvancedThreat = nullptr);
  /** Removes Count alien tokens from FieldId if FighterSpaceId borders FieldId. */
  bool RemoveAlienFromField(int32 FieldId, const FString& FighterSpaceId, int32 Count = 1);
  int32 TotalAliensOnBoard() const;

  // ---- Group 6b: Point Pleasant Mothman Bridges ----
  FS08BridgeState* FindBridge(int32 BridgeId);
  const FS08BridgeState* FindBridge(int32 BridgeId) const;
  bool IsBridgeDestroyed(int32 BridgeId) const;
  /** Adds Doom counters to BridgeId; destroys the bridge when Doom reaches MaxDoomCounters. */
  int32 AddDoomToBridge(int32 BridgeId, int32 Amount = 1, bool* bOutBridgeDestroyed = nullptr);
  /** Discard action bordering BridgeId: removes up to CardBoostValue Doom AND optionally activates bridge effect. */
  FS08BridgeDiscardResult ApplyBridgeDiscard(int32 BridgeId, const FString& FighterSpaceId, int32 CardBoostValue,
                                             bool bActivateBridgeEffect = false);
  bool IsBridgeConnectionIntact(const FString& SpaceA, const FString& SpaceB) const;
  TArray<FString> GetIntactBridgePeers(const FString& SpaceId) const;
};
