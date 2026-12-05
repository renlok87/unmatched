#include "S08BoardMechanics.h"

#include "Dom/JsonObject.h"
#include "Dom/JsonValue.h"
#include "S08BoardModel.h"
#include "S08Contracts.h"

namespace {

bool ReadVec2Field(const TSharedPtr<FJsonObject>& Obj, const TCHAR* Field, FVector2D& OutVec) {
  if (!Obj.IsValid() || !Obj->HasField(Field)) return false;
  const TSharedPtr<FJsonObject>* SubObj = nullptr;
  if (Obj->TryGetObjectField(Field, SubObj) && SubObj && SubObj->IsValid()) {
    double X = 0.0, Y = 0.0;
    if ((*SubObj)->TryGetNumberField(TEXT("x"), X) && (*SubObj)->TryGetNumberField(TEXT("y"), Y) &&
        FMath::IsFinite(X) && FMath::IsFinite(Y)) {
      OutVec = FVector2D(X, Y);
      return true;
    }
    return false;
  }
  const TArray<TSharedPtr<FJsonValue>>* Arr = nullptr;
  if (Obj->TryGetArrayField(Field, Arr) && Arr && Arr->Num() >= 2) {
    double X = 0.0, Y = 0.0;
    if ((*Arr)[0].IsValid() && (*Arr)[1].IsValid() && (*Arr)[0]->TryGetNumber(X) && (*Arr)[1]->TryGetNumber(Y) &&
        FMath::IsFinite(X) && FMath::IsFinite(Y)) {
      OutVec = FVector2D(X, Y);
      return true;
    }
  }
  return false;
}

bool ReadStrictBoolField(const TSharedPtr<FJsonObject>& Obj, const TCHAR* Field, bool& OutValue) {
  if (!Obj.IsValid() || !Obj->HasField(Field)) return false;
  const TSharedPtr<FJsonValue> Val = Obj->TryGetField(Field);
  if (!Val.IsValid() || Val->Type != EJson::Boolean) return false;
  OutValue = Val->AsBool();
  return true;
}

bool ReadIntField(const TSharedPtr<FJsonObject>& Obj, const TCHAR* Field, int32& OutValue) {
  if (!Obj.IsValid() || !Obj->HasField(Field)) return false;
  bool bPresent = false;
  return FS08Contracts::ReadIntLike(Obj.ToSharedRef(), Field, OutValue, bPresent) && bPresent;
}

bool ReadSpacePairFromValue(const TSharedPtr<FJsonValue>& Val, FString& OutA, FString& OutB) {
  if (!Val.IsValid()) return false;
  const TArray<TSharedPtr<FJsonValue>>* Arr = nullptr;
  if (Val->TryGetArray(Arr) && Arr && Arr->Num() == 2) {
    if ((*Arr)[0].IsValid() && (*Arr)[1].IsValid() && (*Arr)[0]->TryGetString(OutA) && (*Arr)[1]->TryGetString(OutB)) {
      OutA = OutA.TrimStartAndEnd();
      OutB = OutB.TrimStartAndEnd();
      return !OutA.IsEmpty() && !OutB.IsEmpty() && OutA != OutB;
    }
    return false;
  }
  const TSharedPtr<FJsonObject>* Obj = nullptr;
  if (Val->TryGetObject(Obj) && Obj && Obj->IsValid()) {
    const TSharedPtr<FJsonObject>& O = *Obj;
    if ((O->TryGetStringField(TEXT("from"), OutA) && O->TryGetStringField(TEXT("to"), OutB)) ||
        (O->TryGetStringField(TEXT("spaceA"), OutA) && O->TryGetStringField(TEXT("spaceB"), OutB)) ||
        (O->TryGetStringField(TEXT("a"), OutA) && O->TryGetStringField(TEXT("b"), OutB))) {
      OutA = OutA.TrimStartAndEnd();
      OutB = OutB.TrimStartAndEnd();
      return !OutA.IsEmpty() && !OutB.IsEmpty() && OutA != OutB;
    }
  }
  return false;
}

void AddSecretPassageClique(const TArray<FString>& Spaces, TArray<FString>& OutSpaces,
                            TArray<FS08SpacePair>& OutPairs) {
  for (const FString& S : Spaces) {
    if (!S.IsEmpty()) OutSpaces.AddUnique(S);
  }
  for (int32 I = 0; I < Spaces.Num(); ++I) {
    for (int32 J = I + 1; J < Spaces.Num(); ++J) {
      if (Spaces[I].IsEmpty() || Spaces[J].IsEmpty() || Spaces[I] == Spaces[J]) continue;
      OutPairs.AddUnique(FS08SpacePair(Spaces[I], Spaces[J]));
    }
  }
}

void ParseSecretPassagesValue(const TSharedPtr<FJsonValue>& Val, FS08BoardMechanics& Out) {
  if (!Val.IsValid()) return;
  const TArray<TSharedPtr<FJsonValue>>* Arr = nullptr;
  if (Val->TryGetArray(Arr) && Arr) {
    TArray<FString> FlatSpaces;
    for (const TSharedPtr<FJsonValue>& Item : *Arr) {
      if (!Item.IsValid()) continue;
      FString SingleSpace;
      if (Item->TryGetString(SingleSpace)) {
        SingleSpace = SingleSpace.TrimStartAndEnd();
        if (!SingleSpace.IsEmpty()) FlatSpaces.AddUnique(SingleSpace);
        continue;
      }
      FString A, B;
      if (ReadSpacePairFromValue(Item, A, B)) {
        Out.SecretPassageSpaces.AddUnique(A);
        Out.SecretPassageSpaces.AddUnique(B);
        Out.SecretPassagePairs.AddUnique(FS08SpacePair(A, B));
        continue;
      }
      const TSharedPtr<FJsonObject>* GroupObj = nullptr;
      if (Item->TryGetObject(GroupObj) && GroupObj && GroupObj->IsValid()) {
        TArray<FString> GroupSpaces;
        if ((*GroupObj)->TryGetStringArrayField(TEXT("spaces"), GroupSpaces)) {
          AddSecretPassageClique(GroupSpaces, Out.SecretPassageSpaces, Out.SecretPassagePairs);
        }
      }
    }
    if (FlatSpaces.Num() >= 2) {
      AddSecretPassageClique(FlatSpaces, Out.SecretPassageSpaces, Out.SecretPassagePairs);
    }
    return;
  }

  const TSharedPtr<FJsonObject>* Obj = nullptr;
  if (Val->TryGetObject(Obj) && Obj && Obj->IsValid()) {
    ReadStrictBoolField(*Obj, TEXT("largeFightersAllowed"), Out.bSecretPassagesAllowLarge);
    if ((*Obj)->HasField(TEXT("spaces"))) {
      TArray<FString> Spaces;
      if ((*Obj)->TryGetStringArrayField(TEXT("spaces"), Spaces)) {
        // If explicit pairs are also provided, only record the space list here; otherwise form the clique.
        if ((*Obj)->HasField(TEXT("pairs"))) {
          for (const FString& S : Spaces) {
            if (!S.IsEmpty()) Out.SecretPassageSpaces.AddUnique(S);
          }
        } else {
          AddSecretPassageClique(Spaces, Out.SecretPassageSpaces, Out.SecretPassagePairs);
        }
      }
    }
    if ((*Obj)->HasField(TEXT("pairs"))) {
      ParseSecretPassagesValue((*Obj)->TryGetField(TEXT("pairs")), Out);
    }
    const TArray<TSharedPtr<FJsonValue>>* Groups = nullptr;
    if ((*Obj)->TryGetArrayField(TEXT("groups"), Groups) && Groups) {
      for (const TSharedPtr<FJsonValue>& GroupVal : *Groups) {
        ParseSecretPassagesValue(GroupVal, Out);
      }
    }
  }
}

bool IsHeorotDoorsObject(const TSharedPtr<FJsonObject>& Obj) {
  if (!Obj.IsValid()) return false;
  return Obj->HasField(TEXT("doorways")) || Obj->HasField(TEXT("doorEdges")) ||
         Obj->HasField(TEXT("hallEntrances")) || Obj->HasField(TEXT("tokens")) ||
         Obj->HasField(TEXT("maxTokens")) || Obj->HasField(TEXT("startClosed")) ||
         Obj->HasField(TEXT("closedDoorways")) || Obj->HasField(TEXT("closedDoorIds"));
}

void ParseDoorsObject(const TSharedPtr<FJsonObject>& Obj, FS08DoorState& Out) {
  if (!IsHeorotDoorsObject(Obj)) return;
  ReadIntField(Obj, TEXT("tokens"), Out.MaxTokens);
  ReadIntField(Obj, TEXT("maxTokens"), Out.MaxTokens);
  ReadIntField(Obj, TEXT("hallEntrances"), Out.HallEntrances);
  ReadIntField(Obj, TEXT("startClosed"), Out.StartClosed);

  const TArray<TSharedPtr<FJsonValue>>* DoorwaysArr = nullptr;
  if (Obj->TryGetArrayField(TEXT("doorways"), DoorwaysArr) && DoorwaysArr) {
    Out.Doorways.Reset();
    for (int32 I = 0; I < DoorwaysArr->Num(); ++I) {
      const TSharedPtr<FJsonObject>* DwObj = nullptr;
      if (!(*DoorwaysArr)[I].IsValid() || !(*DoorwaysArr)[I]->TryGetObject(DwObj) || !DwObj || !DwObj->IsValid()) {
        continue;
      }
      FS08DoorwayDef Def;
      (*DwObj)->TryGetStringField(TEXT("id"), Def.Id);
      if (Def.Id.IsEmpty()) Def.Id = FString::Printf(TEXT("door-%d"), I + 1);
      (*DwObj)->TryGetStringField(TEXT("label"), Def.Label);
      (*DwObj)->TryGetStringField(TEXT("labelRu"), Def.LabelRu);
      ReadVec2Field(*DwObj, TEXT("anchorPx"), Def.AnchorPx);
      const TArray<TSharedPtr<FJsonValue>>* EdgeArr = nullptr;
      if ((*DwObj)->TryGetArrayField(TEXT("edges"), EdgeArr) && EdgeArr) {
        for (const TSharedPtr<FJsonValue>& EdgeVal : *EdgeArr) {
          FString A, B;
          if (ReadSpacePairFromValue(EdgeVal, A, B)) {
            Def.Edges.AddUnique(FS08SpacePair(A, B));
          }
        }
      }
      Out.Doorways.Add(MoveTemp(Def));
      bool bClosed = false;
      if (ReadStrictBoolField(*DwObj, TEXT("isClosed"), bClosed) && bClosed) {
        Out.ClosedDoorwayIds.Add(Out.Doorways.Last().Id);
        Out.ClosedOrder.AddUnique(Out.Doorways.Last().Id);
      }
    }
  } else {
    // Fallback when only flat `doorEdges` are supplied without doorway groupings.
    const TArray<TSharedPtr<FJsonValue>>* FlatEdges = nullptr;
    if (Obj->TryGetArrayField(TEXT("doorEdges"), FlatEdges) && FlatEdges && Out.Doorways.IsEmpty()) {
      for (int32 I = 0; I < FlatEdges->Num(); ++I) {
        FString A, B;
        if (!ReadSpacePairFromValue((*FlatEdges)[I], A, B)) continue;
        FS08DoorwayDef Def;
        Def.Id = FString::Printf(TEXT("door-edge-%d"), I + 1);
        Def.Edges.Add(FS08SpacePair(A, B));
        Out.Doorways.Add(MoveTemp(Def));
      }
    }
  }

  if (Out.HallEntrances <= 0 && Out.Doorways.Num() > 0) Out.HallEntrances = Out.Doorways.Num();

  TArray<FString> ClosedIds;
  if (Obj->TryGetStringArrayField(TEXT("closedDoorways"), ClosedIds) ||
      Obj->TryGetStringArrayField(TEXT("closedDoorIds"), ClosedIds)) {
    Out.ClosedDoorwayIds.Reset();
    Out.ClosedOrder.Reset();
    for (const FString& Id : ClosedIds) {
      if (Out.HasDoorway(Id) && !Out.ClosedDoorwayIds.Contains(Id)) {
        Out.ClosedDoorwayIds.Add(Id);
        Out.ClosedOrder.Add(Id);
      }
    }
  }
}

void ParseHighGroundValue(const TSharedPtr<FJsonValue>& Val, FS08BoardMechanics& Out) {
  if (!Val.IsValid()) return;
  const TArray<TSharedPtr<FJsonValue>>* Arr = nullptr;
  int32 DefaultBonus = 1;
  const TSharedPtr<FJsonObject>* Wrapper = nullptr;
  if (Val->TryGetObject(Wrapper) && Wrapper && Wrapper->IsValid()) {
    ReadIntField(*Wrapper, TEXT("attackBonus"), DefaultBonus);
    ReadIntField(*Wrapper, TEXT("bonus"), DefaultBonus);
    ReadStrictBoolField(*Wrapper, TEXT("cancelableByFeint"), Out.bHighGroundCancelableByFeint);
    (*Wrapper)->TryGetArrayField(TEXT("arrows"), Arr);
    if (!Arr) (*Wrapper)->TryGetArrayField(TEXT("highGroundArrows"), Arr);
  } else {
    Val->TryGetArray(Arr);
  }
  if (!Arr) return;
  Out.HighGroundArrows.Reset();
  for (const TSharedPtr<FJsonValue>& Item : *Arr) {
    if (!Item.IsValid()) continue;
    FS08HighGroundArrow Arrow;
    Arrow.Bonus = DefaultBonus;
    const TSharedPtr<FJsonObject>* Obj = nullptr;
    if (Item->TryGetObject(Obj) && Obj && Obj->IsValid()) {
      (*Obj)->TryGetStringField(TEXT("from"), Arrow.FromSpace);
      (*Obj)->TryGetStringField(TEXT("to"), Arrow.ToSpace);
      ReadIntField(*Obj, TEXT("bonus"), Arrow.Bonus);
    } else {
      ReadSpacePairFromValue(Item, Arrow.FromSpace, Arrow.ToSpace);
    }
    Arrow.FromSpace = Arrow.FromSpace.TrimStartAndEnd();
    Arrow.ToSpace = Arrow.ToSpace.TrimStartAndEnd();
    if (!Arrow.FromSpace.IsEmpty() && !Arrow.ToSpace.IsEmpty() && Arrow.FromSpace != Arrow.ToSpace) {
      Out.HighGroundArrows.Add(MoveTemp(Arrow));
    }
  }
}

void ParseOneWayValue(const TSharedPtr<FJsonValue>& Val, FS08BoardMechanics& Out) {
  if (!Val.IsValid()) return;
  const TArray<TSharedPtr<FJsonValue>>* Arr = nullptr;
  const TSharedPtr<FJsonObject>* Wrapper = nullptr;
  if (Val->TryGetObject(Wrapper) && Wrapper && Wrapper->IsValid()) {
    ReadStrictBoolField(*Wrapper, TEXT("largeFightersIgnore"), Out.bLargeFightersIgnoreOneWay);
    (*Wrapper)->TryGetArrayField(TEXT("edges"), Arr);
    if (!Arr) (*Wrapper)->TryGetArrayField(TEXT("oneWayEdges"), Arr);
  } else {
    Val->TryGetArray(Arr);
  }
  if (!Arr) return;
  Out.OneWayEdges.Reset();
  for (const TSharedPtr<FJsonValue>& Item : *Arr) {
    if (!Item.IsValid()) continue;
    FS08OneWayEdge Edge;
    const TSharedPtr<FJsonObject>* Obj = nullptr;
    if (Item->TryGetObject(Obj) && Obj && Obj->IsValid()) {
      (*Obj)->TryGetStringField(TEXT("from"), Edge.FromSpace);
      (*Obj)->TryGetStringField(TEXT("to"), Edge.ToSpace);
      (*Obj)->TryGetStringField(TEXT("label"), Edge.Label);
    } else {
      ReadSpacePairFromValue(Item, Edge.FromSpace, Edge.ToSpace);
    }
    Edge.FromSpace = Edge.FromSpace.TrimStartAndEnd();
    Edge.ToSpace = Edge.ToSpace.TrimStartAndEnd();
    if (!Edge.FromSpace.IsEmpty() && !Edge.ToSpace.IsEmpty() && Edge.FromSpace != Edge.ToSpace) {
      Out.OneWayEdges.Add(MoveTemp(Edge));
    }
  }
}

void ParseDeckConnectorsValue(const TSharedPtr<FJsonValue>& Val, FS08BoardMechanics& Out) {
  if (!Val.IsValid()) return;
  const TArray<TSharedPtr<FJsonValue>>* Arr = nullptr;
  if (!Val->TryGetArray(Arr) || !Arr) return;
  Out.DeckConnectors.Reset();
  for (int32 I = 0; I < Arr->Num(); ++I) {
    const TSharedPtr<FJsonValue>& Item = (*Arr)[I];
    if (!Item.IsValid()) continue;
    FS08DeckConnector Conn;
    const TSharedPtr<FJsonObject>* Obj = nullptr;
    if (Item->TryGetObject(Obj) && Obj && Obj->IsValid()) {
      (*Obj)->TryGetStringField(TEXT("id"), Conn.Id);
      (*Obj)->TryGetStringField(TEXT("symbol"), Conn.Symbol);
      (*Obj)->TryGetStringField(TEXT("colorName"), Conn.ColorName);
      (*Obj)->TryGetStringField(TEXT("colorHex"), Conn.ColorHex);
      (*Obj)->TryGetStringField(TEXT("upperSpace"), Conn.UpperSpace);
      (*Obj)->TryGetStringField(TEXT("lowerSpace"), Conn.LowerSpace);
      if (Conn.UpperSpace.IsEmpty() || Conn.LowerSpace.IsEmpty()) {
        ReadSpacePairFromValue((*Obj)->TryGetField(TEXT("edge")), Conn.UpperSpace, Conn.LowerSpace);
      }
      ReadStrictBoolField(*Obj, TEXT("adjacentForAllPurposes"), Conn.bAdjacentForAllPurposes);
    } else {
      ReadSpacePairFromValue(Item, Conn.UpperSpace, Conn.LowerSpace);
    }
    if (Conn.Id.IsEmpty()) Conn.Id = FString::Printf(TEXT("deck-%d"), I + 1);
    Conn.UpperSpace = Conn.UpperSpace.TrimStartAndEnd();
    Conn.LowerSpace = Conn.LowerSpace.TrimStartAndEnd();
    if (!Conn.UpperSpace.IsEmpty() && !Conn.LowerSpace.IsEmpty() && Conn.UpperSpace != Conn.LowerSpace) {
      Out.DeckConnectors.Add(MoveTemp(Conn));
    }
  }
}

void ParseConveyorValue(const TSharedPtr<FJsonValue>& Val, FS08BoardMechanics& Out) {
  if (!Val.IsValid()) return;
  const TArray<TSharedPtr<FJsonValue>>* Arr = nullptr;
  const TSharedPtr<FJsonObject>* Wrapper = nullptr;
  if (Val->TryGetObject(Wrapper) && Wrapper && Wrapper->IsValid()) {
    (*Wrapper)->TryGetStringField(TEXT("catapultSpace"), Out.ConveyorCatapultSpace);
    (*Wrapper)->TryGetStringField(TEXT("launchZone"), Out.ConveyorLaunchZone);
    ReadStrictBoolField(*Wrapper, TEXT("largeFightersAffected"), Out.bConveyorAffectsLargeFighters);
    TArray<FString> Bins;
    if ((*Wrapper)->TryGetStringArrayField(TEXT("giftBinSpaces"), Bins)) {
      Out.GiftBinSpaces = MoveTemp(Bins);
    }
    (*Wrapper)->TryGetArrayField(TEXT("track"), Arr);
    if (!Arr) (*Wrapper)->TryGetArrayField(TEXT("conveyorTrack"), Arr);
    if (!Arr) (*Wrapper)->TryGetArrayField(TEXT("spaces"), Arr);
  } else {
    Val->TryGetArray(Arr);
  }
  if (!Arr) return;

  TArray<FS08ConveyorStep> Steps;
  for (int32 I = 0; I < Arr->Num(); ++I) {
    const TSharedPtr<FJsonValue>& Item = (*Arr)[I];
    if (!Item.IsValid()) continue;
    FS08ConveyorStep Step;
    Step.Index = I + 1;
    FString Str;
    const TSharedPtr<FJsonObject>* Obj = nullptr;
    if (Item->TryGetString(Str)) {
      Step.SpaceId = Str.TrimStartAndEnd();
    } else if (Item->TryGetObject(Obj) && Obj && Obj->IsValid()) {
      ReadIntField(*Obj, TEXT("index"), Step.Index);
      if (!(*Obj)->TryGetStringField(TEXT("spaceId"), Step.SpaceId)) {
        (*Obj)->TryGetStringField(TEXT("space"), Step.SpaceId);
      }
      (*Obj)->TryGetStringField(TEXT("next"), Step.NextSpaceId);
      (*Obj)->TryGetStringField(TEXT("direction"), Step.Direction);
      Step.SpaceId = Step.SpaceId.TrimStartAndEnd();
      Step.NextSpaceId = Step.NextSpaceId.TrimStartAndEnd();
    }
    if (!Step.SpaceId.IsEmpty()) Steps.Add(MoveTemp(Step));
  }

  if (Steps.Num() > 0) {
    Steps.StableSort([](const FS08ConveyorStep& A, const FS08ConveyorStep& B) { return A.Index < B.Index; });
    for (int32 I = 0; I < Steps.Num(); ++I) {
      if (Steps[I].NextSpaceId.IsEmpty() && I + 1 < Steps.Num()) {
        Steps[I].NextSpaceId = Steps[I + 1].SpaceId;
      }
    }
    Out.ConveyorTrack = MoveTemp(Steps);
    if (Out.ConveyorCatapultSpace.IsEmpty()) {
      Out.ConveyorCatapultSpace = Out.ConveyorTrack.Last().SpaceId;
    }
    if (Out.ConveyorLaunchZone.IsEmpty()) {
      Out.ConveyorLaunchZone = TEXT("yellow");
    }
  }
}

void ParseItemTokensValue(const TSharedPtr<FJsonValue>& Val, FS08BoardMechanics& Out) {
  if (!Val.IsValid()) return;
  const TArray<TSharedPtr<FJsonValue>>* Arr = nullptr;
  const TSharedPtr<FJsonObject>* Wrapper = nullptr;
  if (Val->TryGetObject(Wrapper) && Wrapper && Wrapper->IsValid()) {
    (*Wrapper)->TryGetArrayField(TEXT("slots"), Arr);
    if (!Arr) (*Wrapper)->TryGetArrayField(TEXT("tokens"), Arr);
    if (!Arr) (*Wrapper)->TryGetArrayField(TEXT("items"), Arr);
  } else {
    Val->TryGetArray(Arr);
  }
  if (!Arr) return;
  Out.ItemTokenSlots.Reset();
  for (int32 I = 0; I < Arr->Num(); ++I) {
    const TSharedPtr<FJsonObject>* Obj = nullptr;
    if (!(*Arr)[I].IsValid() || !(*Arr)[I]->TryGetObject(Obj) || !Obj || !Obj->IsValid()) continue;
    FS08ItemTokenSlot Slot;
    Slot.SlotIndex = I;
    ReadIntField(*Obj, TEXT("slotIndex"), Slot.SlotIndex);
    if (!(*Obj)->TryGetStringField(TEXT("spaceId"), Slot.SpaceId)) {
      (*Obj)->TryGetStringField(TEXT("space"), Slot.SpaceId);
    }
    Slot.SpaceId = Slot.SpaceId.TrimStartAndEnd();
    (*Obj)->TryGetStringField(TEXT("kind"), Slot.Kind);
    (*Obj)->TryGetStringField(TEXT("icon"), Slot.Icon);
    (*Obj)->TryGetStringField(TEXT("color"), Slot.ColorHex);
    ReadVec2Field(*Obj, TEXT("anchor"), Slot.AnchorPx);
    ReadVec2Field(*Obj, TEXT("anchorPx"), Slot.AnchorPx);
    ReadStrictBoolField(*Obj, TEXT("available"), Slot.bAvailable);
    ReadStrictBoolField(*Obj, TEXT("bAvailable"), Slot.bAvailable);
    if (!(*Obj)->TryGetStringField(TEXT("heldByFighterId"), Slot.HeldByFighterId)) {
      (*Obj)->TryGetStringField(TEXT("pickedUpByFighterId"), Slot.HeldByFighterId);
    }
    if (!Slot.SpaceId.IsEmpty()) {
      Out.ItemTokenSlots.Add(MoveTemp(Slot));
    }
  }
}

void ParseAlienFieldsValue(const TSharedPtr<FJsonValue>& Val, FS08BoardMechanics& Out) {
  if (!Val.IsValid()) return;
  const TArray<TSharedPtr<FJsonValue>>* Arr = nullptr;
  int32 DefaultMax = 8;
  const TSharedPtr<FJsonObject>* Wrapper = nullptr;
  if (Val->TryGetObject(Wrapper) && Wrapper && Wrapper->IsValid()) {
    ReadIntField(*Wrapper, TEXT("maxAliensPerField"), DefaultMax);
    ReadIntField(*Wrapper, TEXT("threatTrack"), Out.ThreatTrack);
    ReadIntField(*Wrapper, TEXT("maxThreatTrack"), Out.MaxThreatTrack);
    (*Wrapper)->TryGetArrayField(TEXT("fields"), Arr);
    if (!Arr) (*Wrapper)->TryGetArrayField(TEXT("alienFields"), Arr);
  } else {
    Val->TryGetArray(Arr);
  }
  if (!Arr) return;
  Out.AlienFields.Reset();
  for (int32 I = 0; I < Arr->Num(); ++I) {
    const TSharedPtr<FJsonObject>* Obj = nullptr;
    if (!(*Arr)[I].IsValid() || !(*Arr)[I]->TryGetObject(Obj) || !Obj || !Obj->IsValid()) continue;
    FS08AlienFieldState Field;
    Field.Id = I + 1;
    Field.MaxAlienTokens = DefaultMax;
    ReadIntField(*Obj, TEXT("id"), Field.Id);
    (*Obj)->TryGetStringField(TEXT("label"), Field.Label);
    (*Obj)->TryGetStringField(TEXT("region"), Field.Region);
    (*Obj)->TryGetStringArrayField(TEXT("perimeterSpaces"), Field.PerimeterSpaces);
    ReadVec2Field(*Obj, TEXT("centerPx"), Field.CenterPx);
    ReadIntField(*Obj, TEXT("aliens"), Field.AlienTokens);
    ReadIntField(*Obj, TEXT("alienTokens"), Field.AlienTokens);
    ReadIntField(*Obj, TEXT("maxAliens"), Field.MaxAlienTokens);
    ReadIntField(*Obj, TEXT("maxAlienTokens"), Field.MaxAlienTokens);
    Out.AlienFields.Add(MoveTemp(Field));
  }
}

void ParseBridgesValue(const TSharedPtr<FJsonValue>& Val, FS08BoardMechanics& Out) {
  if (!Val.IsValid()) return;
  const TArray<TSharedPtr<FJsonValue>>* Arr = nullptr;
  int32 DefaultMaxDoom = 8;
  const TSharedPtr<FJsonObject>* Wrapper = nullptr;
  if (Val->TryGetObject(Wrapper) && Wrapper && Wrapper->IsValid()) {
    ReadIntField(*Wrapper, TEXT("maxDoomTokensPerBridge"), DefaultMaxDoom);
    ReadIntField(*Wrapper, TEXT("maxDoom"), DefaultMaxDoom);
    ReadIntField(*Wrapper, TEXT("threatTrack"), Out.ThreatTrack);
    ReadStrictBoolField(*Wrapper, TEXT("coopMode"), Out.bCoopModeActive);
    (*Wrapper)->TryGetArrayField(TEXT("bridges"), Arr);
  } else {
    Val->TryGetArray(Arr);
  }
  if (!Arr) return;
  Out.Bridges.Reset();
  for (int32 I = 0; I < Arr->Num(); ++I) {
    const TSharedPtr<FJsonObject>* Obj = nullptr;
    if (!(*Arr)[I].IsValid() || !(*Arr)[I]->TryGetObject(Obj) || !Obj || !Obj->IsValid()) continue;
    FS08BridgeState Br;
    Br.Id = I + 1;
    Br.MaxDoomCounters = DefaultMaxDoom;
    ReadIntField(*Obj, TEXT("id"), Br.Id);
    (*Obj)->TryGetStringField(TEXT("label"), Br.Label);
    (*Obj)->TryGetStringField(TEXT("location"), Br.Location);
    (*Obj)->TryGetStringField(TEXT("tokenType"), Br.TokenType);
    if (!ReadSpacePairFromValue((*Obj)->TryGetField(TEXT("between")), Br.SpaceA, Br.SpaceB)) {
      (*Obj)->TryGetStringField(TEXT("spaceA"), Br.SpaceA);
      (*Obj)->TryGetStringField(TEXT("spaceB"), Br.SpaceB);
    }
    ReadVec2Field(*Obj, TEXT("anchorPx"), Br.AnchorPx);
    ReadIntField(*Obj, TEXT("doom"), Br.DoomCounters);
    ReadIntField(*Obj, TEXT("doomCounters"), Br.DoomCounters);
    ReadIntField(*Obj, TEXT("maxDoom"), Br.MaxDoomCounters);
    ReadIntField(*Obj, TEXT("maxDoomCounters"), Br.MaxDoomCounters);
    ReadStrictBoolField(*Obj, TEXT("destroyed"), Br.bDestroyed);
    ReadStrictBoolField(*Obj, TEXT("isDestroyed"), Br.bDestroyed);
    if (!Br.SpaceA.IsEmpty() && !Br.SpaceB.IsEmpty()) {
      Out.Bridges.Add(MoveTemp(Br));
    }
  }
}

void ParseSpecialRulesObject(const TSharedPtr<FJsonObject>& Rules, FS08BoardMechanics& Out) {
  if (!Rules.IsValid()) return;
  const TSharedPtr<FJsonObject>* Sub = nullptr;
  if (Rules->TryGetObjectField(TEXT("secretPassages"), Sub) && Sub && Sub->IsValid()) {
    ParseSecretPassagesValue(MakeShared<FJsonValueObject>(Sub->ToSharedRef()), Out);
  }
  if (Rules->TryGetObjectField(TEXT("highGround"), Sub) && Sub && Sub->IsValid()) {
    ReadStrictBoolField(*Sub, TEXT("cancelableByFeint"), Out.bHighGroundCancelableByFeint);
  }
  if (Rules->TryGetObjectField(TEXT("oneWayPaths"), Sub) && Sub && Sub->IsValid()) {
    ReadStrictBoolField(*Sub, TEXT("largeFightersIgnore"), Out.bLargeFightersIgnoreOneWay);
  }
  if (Rules->TryGetObjectField(TEXT("conveyorBelt"), Sub) && Sub && Sub->IsValid()) {
    (*Sub)->TryGetStringField(TEXT("catapultSpace"), Out.ConveyorCatapultSpace);
    (*Sub)->TryGetStringField(TEXT("launchZone"), Out.ConveyorLaunchZone);
    ReadStrictBoolField(*Sub, TEXT("largeFightersAffected"), Out.bConveyorAffectsLargeFighters);
    TArray<FString> Bins;
    if ((*Sub)->TryGetStringArrayField(TEXT("giftBinSpaces"), Bins)) Out.GiftBinSpaces = MoveTemp(Bins);
    if (Out.ConveyorTrack.IsEmpty() && (*Sub)->HasField(TEXT("spaces"))) {
      ParseConveyorValue((*Sub)->TryGetField(TEXT("spaces")), Out);
    }
  }
  if (Rules->TryGetObjectField(TEXT("largeFighter"), Sub) && Sub && Sub->IsValid()) {
    Out.bHasLargeFighterRules = true;
    ReadIntField(*Sub, TEXT("spacesOccupied"), Out.LargeFighterRules.SpacesOccupied);
    ReadIntField(*Sub, TEXT("meleeReachSpaces"), Out.LargeFighterRules.MeleeReachSpaces);
    ReadStrictBoolField(*Sub, TEXT("ignoresOneWayPaths"), Out.LargeFighterRules.bIgnoresOneWayPaths);
    ReadStrictBoolField(*Sub, TEXT("cannotUseSecretPassages"), Out.LargeFighterRules.bCannotUseSecretPassages);
  }
  if (Rules->TryGetObjectField(TEXT("coopMode"), Sub) && Sub && Sub->IsValid()) {
    (*Sub)->TryGetStringField(TEXT("boardSizeClass"), Out.BoardSizeClass);
    ReadStrictBoolField(*Sub, TEXT("active"), Out.bCoopModeActive);
  }
  if (Rules->TryGetObjectField(TEXT("alienFields"), Sub) && Sub && Sub->IsValid()) {
    int32 MaxAliens = 8;
    if (ReadIntField(*Sub, TEXT("maxAliensPerField"), MaxAliens)) {
      for (FS08AlienFieldState& F : Out.AlienFields) F.MaxAlienTokens = MaxAliens;
    }
  }
  if (Rules->TryGetObjectField(TEXT("mothmanBridges"), Sub) && Sub && Sub->IsValid()) {
    int32 MaxDoom = 8;
    if (ReadIntField(*Sub, TEXT("maxDoomTokensPerBridge"), MaxDoom)) {
      for (FS08BridgeState& Br : Out.Bridges) Br.MaxDoomCounters = MaxDoom;
    }
  }
}

void DecodeSection(const TSharedPtr<FJsonObject>& Obj, FS08BoardMechanics& Out) {
  if (!Obj.IsValid()) return;
  FString Str;
  if (Obj->TryGetStringField(TEXT("map"), Str) && !Str.IsEmpty()) Out.MapKey = Str.ToLower();
  if (Obj->TryGetStringField(TEXT("trayPreset"), Str) && !Str.IsEmpty()) Out.TrayPreset = Str;
  if (Obj->TryGetStringField(TEXT("boardSize"), Str) && !Str.IsEmpty()) {
    Out.BoardSizeClass = Str;
  } else {
    const TSharedPtr<FJsonObject>* SizeObj = nullptr;
    if (Obj->TryGetObjectField(TEXT("boardSize"), SizeObj) && SizeObj && SizeObj->IsValid()) {
      if ((*SizeObj)->TryGetStringField(TEXT("sizeClass"), Str) && !Str.IsEmpty()) Out.BoardSizeClass = Str;
    }
  }
  if (Obj->TryGetStringField(TEXT("boardSizeClass"), Str) && !Str.IsEmpty()) Out.BoardSizeClass = Str;
  ReadStrictBoolField(Obj, TEXT("isCoop"), Out.bCoopModeActive);
  ReadStrictBoolField(Obj, TEXT("coopMode"), Out.bCoopModeActive);
  ReadIntField(Obj, TEXT("threatTrack"), Out.ThreatTrack);
  ReadIntField(Obj, TEXT("maxThreatTrack"), Out.MaxThreatTrack);

  if (Obj->HasField(TEXT("secretPassages"))) {
    ParseSecretPassagesValue(Obj->TryGetField(TEXT("secretPassages")), Out);
  }
  const TSharedPtr<FJsonObject>* DoorsObj = nullptr;
  if (Obj->HasTypedField<EJson::Object>(TEXT("doors")) && Obj->TryGetObjectField(TEXT("doors"), DoorsObj) &&
      DoorsObj && DoorsObj->IsValid()) {
    ParseDoorsObject(*DoorsObj, Out.DoorState);
  }
  if (Obj->HasField(TEXT("highGroundArrows"))) {
    ParseHighGroundValue(Obj->TryGetField(TEXT("highGroundArrows")), Out);
  } else if (Obj->HasField(TEXT("highGround"))) {
    ParseHighGroundValue(Obj->TryGetField(TEXT("highGround")), Out);
  }
  const TSharedPtr<FJsonObject>* SubRules = nullptr;
  if (Obj->TryGetObjectField(TEXT("highGroundRules"), SubRules) && SubRules && SubRules->IsValid()) {
    ReadStrictBoolField(*SubRules, TEXT("cancelableByFeint"), Out.bHighGroundCancelableByFeint);
  }
  if (Obj->HasField(TEXT("oneWayEdges"))) {
    ParseOneWayValue(Obj->TryGetField(TEXT("oneWayEdges")), Out);
  } else if (Obj->HasField(TEXT("oneWayPaths"))) {
    ParseOneWayValue(Obj->TryGetField(TEXT("oneWayPaths")), Out);
  }
  if (Obj->TryGetObjectField(TEXT("oneWayRules"), SubRules) && SubRules && SubRules->IsValid()) {
    ReadStrictBoolField(*SubRules, TEXT("largeFightersIgnore"), Out.bLargeFightersIgnoreOneWay);
  }
  if (Obj->HasField(TEXT("deckConnectors"))) {
    ParseDeckConnectorsValue(Obj->TryGetField(TEXT("deckConnectors")), Out);
  }
  if (Obj->HasField(TEXT("conveyorTrack"))) {
    ParseConveyorValue(Obj->TryGetField(TEXT("conveyorTrack")), Out);
  } else if (Obj->HasField(TEXT("conveyorBelt"))) {
    ParseConveyorValue(Obj->TryGetField(TEXT("conveyorBelt")), Out);
  } else if (Obj->HasField(TEXT("conveyor"))) {
    ParseConveyorValue(Obj->TryGetField(TEXT("conveyor")), Out);
  }
  if (Obj->TryGetObjectField(TEXT("conveyorRules"), SubRules) && SubRules && SubRules->IsValid()) {
    (*SubRules)->TryGetStringField(TEXT("catapultSpace"), Out.ConveyorCatapultSpace);
    (*SubRules)->TryGetStringField(TEXT("launchZone"), Out.ConveyorLaunchZone);
    ReadStrictBoolField(*SubRules, TEXT("largeFightersAffected"), Out.bConveyorAffectsLargeFighters);
    TArray<FString> Bins;
    if ((*SubRules)->TryGetStringArrayField(TEXT("giftBinSpaces"), Bins)) Out.GiftBinSpaces = MoveTemp(Bins);
  }
  if (Obj->HasField(TEXT("itemTokens"))) {
    ParseItemTokensValue(Obj->TryGetField(TEXT("itemTokens")), Out);
  } else if (Obj->HasField(TEXT("battlefieldItems"))) {
    ParseItemTokensValue(Obj->TryGetField(TEXT("battlefieldItems")), Out);
  }
  const TSharedPtr<FJsonObject>* LfObj = nullptr;
  if ((Obj->TryGetObjectField(TEXT("largeFighterSupport"), LfObj) ||
       Obj->TryGetObjectField(TEXT("largeFighter"), LfObj)) &&
      LfObj && LfObj->IsValid()) {
    Out.bHasLargeFighterRules = true;
    ReadIntField(*LfObj, TEXT("spacesOccupied"), Out.LargeFighterRules.SpacesOccupied);
    ReadIntField(*LfObj, TEXT("meleeReachSpaces"), Out.LargeFighterRules.MeleeReachSpaces);
    ReadStrictBoolField(*LfObj, TEXT("ignoresOneWayPaths"), Out.LargeFighterRules.bIgnoresOneWayPaths);
    ReadStrictBoolField(*LfObj, TEXT("cannotUseSecretPassages"), Out.LargeFighterRules.bCannotUseSecretPassages);
  }
  if (Obj->HasField(TEXT("alienFields"))) {
    ParseAlienFieldsValue(Obj->TryGetField(TEXT("alienFields")), Out);
  }
  if (Obj->HasField(TEXT("bridges"))) {
    ParseBridgesValue(Obj->TryGetField(TEXT("bridges")), Out);
  } else if (Obj->HasField(TEXT("mothmanBridges"))) {
    ParseBridgesValue(Obj->TryGetField(TEXT("mothmanBridges")), Out);
  }
  if (Obj->TryGetObjectField(TEXT("bridgeRules"), SubRules) && SubRules && SubRules->IsValid()) {
    int32 MaxDoom = 8;
    if (ReadIntField(*SubRules, TEXT("maxDoomTokensPerBridge"), MaxDoom)) {
      for (FS08BridgeState& Br : Out.Bridges) Br.MaxDoomCounters = MaxDoom;
    }
    TArray<FString> Types;
    if ((*SubRules)->TryGetStringArrayField(TEXT("bridgeTokenTypes"), Types)) {
      for (int32 I = 0; I < Out.Bridges.Num() && I < Types.Num(); ++I) {
        if (Out.Bridges[I].TokenType.IsEmpty()) Out.Bridges[I].TokenType = Types[I];
      }
    }
  }
  if (Obj->TryGetObjectField(TEXT("coopConfig"), SubRules) && SubRules && SubRules->IsValid()) {
    ReadIntField(*SubRules, TEXT("threatTrackMax"), Out.MaxThreatTrack);
  }
  const TSharedPtr<FJsonObject>* RulesObj = nullptr;
  if (Obj->TryGetObjectField(TEXT("specialRules"), RulesObj) && RulesObj && RulesObj->IsValid()) {
    ParseSpecialRulesObject(*RulesObj, Out);
  }
}

/** Overlay backend runtime `boardState.mechanicsState` onto already-decoded static mechanics config. */
void ApplyRuntimeStateOverlay(const TSharedPtr<FJsonObject>& StateObj, FS08BoardMechanics& Out) {
  if (!StateObj.IsValid()) return;
  const TSharedPtr<FJsonObject>* DoorsRt = nullptr;
  if (StateObj->HasTypedField<EJson::Object>(TEXT("doors")) && StateObj->TryGetObjectField(TEXT("doors"), DoorsRt) &&
      DoorsRt && DoorsRt->IsValid()) {
    const TSharedPtr<FJsonObject>* ClosedMap = nullptr;
    if ((*DoorsRt)->TryGetObjectField(TEXT("closedDoorways"), ClosedMap) && ClosedMap && ClosedMap->IsValid()) {
      Out.DoorState.ClosedDoorwayIds.Reset();
      Out.DoorState.ClosedOrder.Reset();
      for (const TPair<FString, TSharedPtr<FJsonValue>>& Kv : (*ClosedMap)->Values) {
        bool bClosed = false;
        if (Kv.Value.IsValid() && Kv.Value->TryGetBool(bClosed) && bClosed) {
          Out.DoorState.ClosedDoorwayIds.Add(Kv.Key);
          Out.DoorState.ClosedOrder.Add(Kv.Key);
        }
      }
    }
  }
  const TArray<TSharedPtr<FJsonValue>>* ItemsArr = nullptr;
  if (StateObj->TryGetArrayField(TEXT("itemTokens"), ItemsArr) && ItemsArr) {
    for (const TSharedPtr<FJsonValue>& Iv : *ItemsArr) {
      const TSharedPtr<FJsonObject>* Io = nullptr;
      if (!Iv.IsValid() || !Iv->TryGetObject(Io) || !Io || !Io->IsValid()) continue;
      int32 SlotIdx = INDEX_NONE;
      ReadIntField(*Io, TEXT("slotIndex"), SlotIdx);
      FS08ItemTokenSlot* Target = nullptr;
      for (FS08ItemTokenSlot& Slot : Out.ItemTokenSlots) {
        if (Slot.SlotIndex == SlotIdx) {
          Target = &Slot;
          break;
        }
      }
      if (!Target) continue;
      ReadStrictBoolField(*Io, TEXT("available"), Target->bAvailable);
      if (!(*Io)->TryGetStringField(TEXT("pickedUpByFighterId"), Target->HeldByFighterId)) {
        (*Io)->TryGetStringField(TEXT("heldByFighterId"), Target->HeldByFighterId);
      }
      bool bConsumed = false;
      if (ReadStrictBoolField(*Io, TEXT("consumed"), bConsumed) && bConsumed) {
        Target->bAvailable = false;
        Target->HeldByFighterId.Reset();
      }
    }
  }
  const TArray<TSharedPtr<FJsonValue>>* FieldsArr = nullptr;
  if (StateObj->TryGetArrayField(TEXT("alienFields"), FieldsArr) && FieldsArr) {
    for (const TSharedPtr<FJsonValue>& Fv : *FieldsArr) {
      const TSharedPtr<FJsonObject>* Fo = nullptr;
      if (!Fv.IsValid() || !Fv->TryGetObject(Fo) || !Fo || !Fo->IsValid()) continue;
      int32 FieldId = 0;
      if (!ReadIntField(*Fo, TEXT("id"), FieldId)) continue;
      if (FS08AlienFieldState* Field = Out.FindAlienField(FieldId)) {
        ReadIntField(*Fo, TEXT("aliens"), Field->AlienTokens);
      }
    }
  }
  const TArray<TSharedPtr<FJsonValue>>* BridgesArr = nullptr;
  if (StateObj->TryGetArrayField(TEXT("bridges"), BridgesArr) && BridgesArr) {
    for (const TSharedPtr<FJsonValue>& Bv : *BridgesArr) {
      const TSharedPtr<FJsonObject>* Bo = nullptr;
      if (!Bv.IsValid() || !Bv->TryGetObject(Bo) || !Bo || !Bo->IsValid()) continue;
      int32 BridgeId = 0;
      if (!ReadIntField(*Bo, TEXT("id"), BridgeId)) continue;
      if (FS08BridgeState* Br = Out.FindBridge(BridgeId)) {
        (*Bo)->TryGetStringField(TEXT("tokenType"), Br->TokenType);
        ReadIntField(*Bo, TEXT("doom"), Br->DoomCounters);
        ReadStrictBoolField(*Bo, TEXT("destroyed"), Br->bDestroyed);
      }
    }
  }
  const TSharedPtr<FJsonObject>* CoopRt = nullptr;
  if (StateObj->TryGetObjectField(TEXT("coop"), CoopRt) && CoopRt && CoopRt->IsValid()) {
    ReadIntField(*CoopRt, TEXT("threat"), Out.ThreatTrack);
    ReadIntField(*CoopRt, TEXT("threatMax"), Out.MaxThreatTrack);
    ReadStrictBoolField(*CoopRt, TEXT("active"), Out.bCoopModeActive);
  }
}

bool IsBoardEdgeAdjacent(const FS08BoardModel& Board, const FS08BoardMechanics& Mech, const FString& SpaceA,
                         const FString& SpaceB) {
  if (SpaceA.IsEmpty() || SpaceB.IsEmpty() || SpaceA == SpaceB) return false;
  if (Mech.DoorState.IsEdgeBlockedByDoor(SpaceA, SpaceB)) return false;
  if (Mech.IsDeckConnectorEdge(SpaceA, SpaceB)) return true;
  if (Mech.bCoopModeActive && Mech.IsBridgeConnectionIntact(SpaceA, SpaceB)) return true;
  const FS08Cell* CellA = Board.FindSpace(SpaceA);
  const FS08Cell* CellB = Board.FindSpace(SpaceB);
  if (!CellA || !CellB) return false;
  return Board.IsAdjacent(FIntPoint(CellA->X, CellA->Y), FIntPoint(CellB->X, CellB->Y));
}

}  // namespace

// ---- FS08SpacePair ----------------------------------------------------------

FS08SpacePair::FS08SpacePair(const FString& InA, const FString& InB) {
  if (InA.Compare(InB, ESearchCase::CaseSensitive) <= 0) {
    SpaceA = InA;
    SpaceB = InB;
  } else {
    SpaceA = InB;
    SpaceB = InA;
  }
}

bool FS08SpacePair::Matches(const FString& A, const FString& B) const {
  return (SpaceA == A && SpaceB == B) || (SpaceA == B && SpaceB == A);
}

// ---- FS08DoorwayDef & FS08DoorState -----------------------------------------

bool FS08DoorwayDef::CoversEdge(const FString& SpaceA, const FString& SpaceB) const {
  for (const FS08SpacePair& Pair : Edges) {
    if (Pair.Matches(SpaceA, SpaceB)) return true;
  }
  return false;
}

bool FS08DoorState::HasDoorway(const FString& DoorwayId) const {
  return Doorways.ContainsByPredicate([&DoorwayId](const FS08DoorwayDef& D) { return D.Id == DoorwayId; });
}

bool FS08DoorState::OpenDoor(const FString& DoorwayId) {
  if (!ClosedDoorwayIds.Contains(DoorwayId)) return false;
  ClosedDoorwayIds.Remove(DoorwayId);
  ClosedOrder.Remove(DoorwayId);
  return true;
}

bool FS08DoorState::CloseDoor(const FString& DoorwayId, const FString& MoveFromDoorwayId) {
  if (MaxTokens <= 0 || !HasDoorway(DoorwayId) || ClosedDoorwayIds.Contains(DoorwayId)) return false;
  if (AvailableTokens() > 0) {
    ClosedDoorwayIds.Add(DoorwayId);
    ClosedOrder.Add(DoorwayId);
    return true;
  }
  // Pool is empty: official Heorot rule allows relocating an existing placed door token.
  if (!MoveFromDoorwayId.IsEmpty() && MoveFromDoorwayId != DoorwayId && ClosedDoorwayIds.Contains(MoveFromDoorwayId)) {
    ClosedDoorwayIds.Remove(MoveFromDoorwayId);
    ClosedOrder.Remove(MoveFromDoorwayId);
    ClosedDoorwayIds.Add(DoorwayId);
    ClosedOrder.Add(DoorwayId);
    return true;
  }
  return false;
}

FString FS08DoorState::FindDoorwayForEdge(const FString& SpaceA, const FString& SpaceB) const {
  for (const FS08DoorwayDef& D : Doorways) {
    if (D.CoversEdge(SpaceA, SpaceB)) return D.Id;
  }
  return FString();
}

bool FS08DoorState::IsEdgeBlockedByDoor(const FString& SpaceA, const FString& SpaceB) const {
  if (ClosedDoorwayIds.IsEmpty()) return false;
  for (const FS08DoorwayDef& D : Doorways) {
    if (ClosedDoorwayIds.Contains(D.Id) && D.CoversEdge(SpaceA, SpaceB)) return true;
  }
  return false;
}

bool FS08DoorState::AreSpacesAdjacent(const FString& SpaceA, const FString& SpaceB, bool bBaseLinked) const {
  if (!bBaseLinked || SpaceA.IsEmpty() || SpaceB.IsEmpty() || SpaceA == SpaceB) return false;
  return !IsEdgeBlockedByDoor(SpaceA, SpaceB);
}

bool FS08DoorState::CanMoveAcrossEdge(const FString& SpaceA, const FString& SpaceB, bool bBaseLinked) const {
  if (!bBaseLinked || SpaceA.IsEmpty() || SpaceB.IsEmpty() || SpaceA == SpaceB) return false;
  return !IsEdgeBlockedByDoor(SpaceA, SpaceB);
}

void FS08DoorState::ResetToStart() {
  ClosedDoorwayIds.Reset();
  ClosedOrder.Reset();
  for (int32 I = 0; I < StartClosed && I < Doorways.Num() && I < MaxTokens; ++I) {
    ClosedDoorwayIds.Add(Doorways[I].Id);
    ClosedOrder.Add(Doorways[I].Id);
  }
}

// ---- FS08FighterFootprint ---------------------------------------------------

TArray<FString> FS08FighterFootprint::Spaces() const {
  TArray<FString> Out;
  if (!PrimarySpace.IsEmpty()) Out.Add(PrimarySpace);
  if (!SecondarySpace.IsEmpty() && SecondarySpace != PrimarySpace) Out.Add(SecondarySpace);
  return Out;
}

// ---- FS08BoardMechanics -----------------------------------------------------

void FS08BoardMechanics::Reset() {
  *this = FS08BoardMechanics();
}

bool FS08BoardMechanics::HasAnyMechanics() const {
  return SecretPassagePairs.Num() > 0 || DoorState.IsConfigured() || HighGroundArrows.Num() > 0 ||
         OneWayEdges.Num() > 0 || DeckConnectors.Num() > 0 || ConveyorTrack.Num() > 0 ||
         ItemTokenSlots.Num() > 0 || bHasLargeFighterRules || AlienFields.Num() > 0 || Bridges.Num() > 0;
}

bool FS08BoardMechanics::DecodeFromJson(const TSharedPtr<FJsonObject>& RootObject) {
  Reset();
  if (!RootObject.IsValid()) return false;

  // 1. Top-level fields (graph.json / topology.json fallback format).
  DecodeSection(RootObject, *this);

  // 2. Nested `features` -> `features.mechanics` (seeded Board row format).
  const TSharedPtr<FJsonObject>* FeaturesObj = nullptr;
  if (RootObject->TryGetObjectField(TEXT("features"), FeaturesObj) && FeaturesObj && FeaturesObj->IsValid()) {
    DecodeSection(*FeaturesObj, *this);
    const TSharedPtr<FJsonObject>* FeatMech = nullptr;
    if ((*FeaturesObj)->TryGetObjectField(TEXT("mechanics"), FeatMech) && FeatMech && FeatMech->IsValid()) {
      DecodeSection(*FeatMech, *this);
    }
  }

  // 3. Nested `special` or `mechanics` object (canonical topology.json / boardState format).
  const TSharedPtr<FJsonObject>* SpecialObj = nullptr;
  if (RootObject->TryGetObjectField(TEXT("special"), SpecialObj) && SpecialObj && SpecialObj->IsValid()) {
    DecodeSection(*SpecialObj, *this);
  }
  const TSharedPtr<FJsonObject>* MechObj = nullptr;
  if (RootObject->TryGetObjectField(TEXT("mechanics"), MechObj) && MechObj && MechObj->IsValid()) {
    DecodeSection(*MechObj, *this);
  }

  // 4. Live runtime overlay (`boardState.mechanicsState` from backend board-mechanics.ts).
  const TSharedPtr<FJsonObject>* MechStateObj = nullptr;
  if (RootObject->TryGetObjectField(TEXT("mechanicsState"), MechStateObj) && MechStateObj &&
      MechStateObj->IsValid()) {
    ApplyRuntimeStateOverlay(*MechStateObj, *this);
  }

  // Populate GiftBinSpaces automatically from `spaces[]` or `cells[]` in the same JSON when ConveyorLaunchZone is set.
  if (ConveyorTrack.Num() > 0 && GiftBinSpaces.IsEmpty() && !ConveyorLaunchZone.IsEmpty()) {
    const TArray<TSharedPtr<FJsonValue>>* SpacesArr = nullptr;
    if (RootObject->TryGetArrayField(TEXT("spaces"), SpacesArr) && SpacesArr) {
      for (const TSharedPtr<FJsonValue>& Sv : *SpacesArr) {
        const TSharedPtr<FJsonObject>* So = nullptr;
        if (!Sv.IsValid() || !Sv->TryGetObject(So) || !So || !So->IsValid()) continue;
        FString SpaceId;
        TArray<FString> Zones;
        if ((*So)->TryGetStringField(TEXT("id"), SpaceId) && (*So)->TryGetStringArrayField(TEXT("zones"), Zones) &&
            Zones.Contains(ConveyorLaunchZone) && !IsOnConveyor(SpaceId)) {
          GiftBinSpaces.AddUnique(SpaceId);
        }
      }
    }
  }

  return true;
}

bool FS08BoardMechanics::DecodeFromJsonText(const FString& JsonText, FString* OutError) {
  TSharedPtr<FJsonObject> Obj;
  FString Problem;
  if (!FS08Contracts::TryParseJsonObject(JsonText, Obj, Problem) || !Obj.IsValid()) {
    if (OutError) *OutError = Problem;
    return false;
  }
  return DecodeFromJson(Obj);
}

// ---- Group 1: Secret Passages -----------------------------------------------

bool FS08BoardMechanics::CanUseSecretPassage(const FString& SpaceA, const FString& SpaceB,
                                             bool bIsLargeFighter) const {
  if (SpaceA.IsEmpty() || SpaceB.IsEmpty() || SpaceA == SpaceB) return false;
  if (bIsLargeFighter && !bSecretPassagesAllowLarge) return false;
  for (const FS08SpacePair& Pair : SecretPassagePairs) {
    if (Pair.Matches(SpaceA, SpaceB)) return true;
  }
  return false;
}

TArray<FString> FS08BoardMechanics::GetSecretPassageDestinations(const FString& FromSpace,
                                                                 bool bIsLargeFighter) const {
  TArray<FString> Out;
  if (FromSpace.IsEmpty() || (bIsLargeFighter && !bSecretPassagesAllowLarge)) return Out;
  for (const FS08SpacePair& Pair : SecretPassagePairs) {
    const FString Dest = Pair.Other(FromSpace);
    if (!Dest.IsEmpty()) Out.AddUnique(Dest);
  }
  return Out;
}

// ---- Group 3a: High Ground --------------------------------------------------

int32 FS08BoardMechanics::GetHighGroundAttackBonus(const FString& AttackerSpace, const FString& DefenderSpace,
                                                   bool bIsAdjacentAttack) const {
  if (!bIsAdjacentAttack || AttackerSpace.IsEmpty() || DefenderSpace.IsEmpty() || AttackerSpace == DefenderSpace) {
    return 0;
  }
  for (const FS08HighGroundArrow& Arrow : HighGroundArrows) {
    if (Arrow.FromSpace == AttackerSpace && Arrow.ToSpace == DefenderSpace) {
      return Arrow.Bonus;
    }
  }
  return 0;
}

// ---- Group 3b: One-Way Edges ------------------------------------------------

bool FS08BoardMechanics::IsOneWayRestrictedReverse(const FString& FromSpace, const FString& ToSpace) const {
  if (FromSpace.IsEmpty() || ToSpace.IsEmpty() || FromSpace == ToSpace) return false;
  bool bHasReverseArrow = false;
  for (const FS08OneWayEdge& Edge : OneWayEdges) {
    if (Edge.FromSpace == FromSpace && Edge.ToSpace == ToSpace) {
      return false;  // explicitly allowed in forward arrow direction
    }
    if (Edge.FromSpace == ToSpace && Edge.ToSpace == FromSpace) {
      bHasReverseArrow = true;
    }
  }
  return bHasReverseArrow;
}

bool FS08BoardMechanics::CanTraverseDirectedEdge(const FString& FromSpace, const FString& ToSpace,
                                                 bool bIsLargeFighter) const {
  if (FromSpace.IsEmpty() || ToSpace.IsEmpty() || FromSpace == ToSpace) return false;
  if (IsOneWayRestrictedReverse(FromSpace, ToSpace)) {
    return bIsLargeFighter && bLargeFightersIgnoreOneWay;
  }
  return true;
}

// ---- Group 3c: Deck Connectors ----------------------------------------------

bool FS08BoardMechanics::IsDeckConnectorEdge(const FString& SpaceA, const FString& SpaceB) const {
  for (const FS08DeckConnector& Conn : DeckConnectors) {
    if (Conn.Matches(SpaceA, SpaceB)) return true;
  }
  return false;
}

TArray<FString> FS08BoardMechanics::GetDeckConnectorPeers(const FString& SpaceId) const {
  TArray<FString> Out;
  for (const FS08DeckConnector& Conn : DeckConnectors) {
    if (Conn.UpperSpace == SpaceId) Out.AddUnique(Conn.LowerSpace);
    else if (Conn.LowerSpace == SpaceId) Out.AddUnique(Conn.UpperSpace);
  }
  return Out;
}

// ---- Group 3d: Conveyor Belt ------------------------------------------------

bool FS08BoardMechanics::IsOnConveyor(const FString& SpaceId) const {
  return !SpaceId.IsEmpty() &&
         ConveyorTrack.ContainsByPredicate([&SpaceId](const FS08ConveyorStep& S) { return S.SpaceId == SpaceId; });
}

FString FS08BoardMechanics::ComputeConveyorDestination(const FString& SpaceId, const TSet<FString>& OccupiedSpaces,
                                                       bool bIsLargeFighter,
                                                       const TArray<FString>* OverrideGiftBinSpaces) const {
  if (SpaceId.IsEmpty()) return SpaceId;
  if (bIsLargeFighter && !bConveyorAffectsLargeFighters) return SpaceId;

  const int32 StepIdx = ConveyorTrack.IndexOfByPredicate(
      [&SpaceId](const FS08ConveyorStep& Step) { return Step.SpaceId == SpaceId; });
  if (StepIdx == INDEX_NONE) return SpaceId;

  const FS08ConveyorStep& Step = ConveyorTrack[StepIdx];
  const bool bIsCatapult =
      SpaceId == ConveyorCatapultSpace || StepIdx == ConveyorTrack.Num() - 1 ||
      Step.NextSpaceId.IsEmpty() || Step.NextSpaceId.StartsWith(TEXT("gift-bin")) ||
      Step.Direction.Contains(TEXT("catapult"));

  if (bIsCatapult) {
    const TArray<FString>& Bins = OverrideGiftBinSpaces ? *OverrideGiftBinSpaces : GiftBinSpaces;
    for (const FString& Bin : Bins) {
      if (!Bin.IsEmpty() && !OccupiedSpaces.Contains(Bin)) {
        return Bin;
      }
    }
    return SpaceId;
  }

  if (!Step.NextSpaceId.IsEmpty() && !OccupiedSpaces.Contains(Step.NextSpaceId)) {
    return Step.NextSpaceId;
  }
  return SpaceId;
}

TArray<FS08ConveyorShiftEntry> FS08BoardMechanics::ResolveConveyorTurnEnd(
    const TArray<TPair<FString, TPair<FString, bool>>>& FightersOnBoard,
    const TArray<FString>* OverrideGiftBinSpaces) const {
  TArray<FS08ConveyorShiftEntry> Shifts;
  if (ConveyorTrack.IsEmpty()) return Shifts;

  TSet<FString> Occupied;
  TMap<FString, TPair<FString, bool>> FighterBySpace;  // SpaceId -> (FighterId, bIsLarge)
  for (const auto& Entry : FightersOnBoard) {
    const FString& FighterId = Entry.Key;
    const FString& Space = Entry.Value.Key;
    const bool bLarge = Entry.Value.Value;
    if (Space.IsEmpty()) continue;
    Occupied.Add(Space);
    FighterBySpace.Add(Space, TPair<FString, bool>(FighterId, bLarge));
  }

  // Process back-to-front (from catapult SW34 down to entry SW16) so fighters advance simultaneously without
  // falsely blocking a trailing fighter whose target space just became free.
  for (int32 I = ConveyorTrack.Num() - 1; I >= 0; --I) {
    const FString& Space = ConveyorTrack[I].SpaceId;
    const TPair<FString, bool>* Found = FighterBySpace.Find(Space);
    if (!Found) continue;
    const FString& FighterId = Found->Key;
    const bool bIsLarge = Found->Value;
    const FString Dest = ComputeConveyorDestination(Space, Occupied, bIsLarge, OverrideGiftBinSpaces);
    if (Dest != Space) {
      Occupied.Remove(Space);
      Occupied.Add(Dest);
      FS08ConveyorShiftEntry Shift;
      Shift.FighterId = FighterId;
      Shift.FromSpace = Space;
      Shift.ToSpace = Dest;
      Shift.bCatapultedToGiftBin = !IsOnConveyor(Dest);
      Shifts.Add(MoveTemp(Shift));
    }
  }
  return Shifts;
}

// ---- Group 4: Marvel Battlefield Item Tokens --------------------------------

const FS08ItemTokenSlot* FS08BoardMechanics::FindAvailableItemAtSpace(const FString& SpaceId) const {
  if (SpaceId.IsEmpty()) return nullptr;
  return ItemTokenSlots.FindByPredicate(
      [&SpaceId](const FS08ItemTokenSlot& Slot) { return Slot.bAvailable && Slot.SpaceId == SpaceId; });
}

bool FS08BoardMechanics::PickupItemAtSpace(const FString& SpaceId, const FString& FighterId,
                                           FS08ItemTokenSlot* OutPicked) {
  if (SpaceId.IsEmpty() || FighterId.IsEmpty()) return false;
  for (FS08ItemTokenSlot& Slot : ItemTokenSlots) {
    if (Slot.bAvailable && Slot.SpaceId == SpaceId) {
      Slot.bAvailable = false;
      Slot.HeldByFighterId = FighterId;
      if (OutPicked) *OutPicked = Slot;
      return true;
    }
  }
  return false;
}

bool FS08BoardMechanics::ConsumeItemSlot(int32 SlotIndex) {
  for (FS08ItemTokenSlot& Slot : ItemTokenSlots) {
    if (Slot.SlotIndex == SlotIndex) {
      if (!Slot.bAvailable && Slot.HeldByFighterId.IsEmpty()) return false;  // already consumed
      Slot.bAvailable = false;
      Slot.HeldByFighterId.Reset();
      return true;
    }
  }
  return false;
}

bool FS08BoardMechanics::ConsumeItemAtSpace(const FString& SpaceId) {
  if (SpaceId.IsEmpty()) return false;
  for (FS08ItemTokenSlot& Slot : ItemTokenSlots) {
    if (Slot.SpaceId == SpaceId && (Slot.bAvailable || !Slot.HeldByFighterId.IsEmpty())) {
      Slot.bAvailable = false;
      Slot.HeldByFighterId.Reset();
      return true;
    }
  }
  return false;
}

int32 FS08BoardMechanics::CountAvailableItems() const {
  int32 Count = 0;
  for (const FS08ItemTokenSlot& Slot : ItemTokenSlots) {
    if (Slot.bAvailable) ++Count;
  }
  return Count;
}

void FS08BoardMechanics::ResetItemTokens() {
  for (FS08ItemTokenSlot& Slot : ItemTokenSlots) {
    Slot.bAvailable = true;
    Slot.HeldByFighterId.Reset();
  }
}

// ---- Group 5: Large Fighter 2-Space Helpers ---------------------------------

bool FS08BoardMechanics::IsSpaceAdjacentToFootprint(const FS08BoardModel& Board,
                                                    const FS08FighterFootprint& Footprint,
                                                    const FString& TargetSpace) const {
  if (!Footprint.IsValid() || TargetSpace.IsEmpty() || Footprint.OccupiesSpace(TargetSpace)) return false;
  for (const FString& OwnSpace : Footprint.Spaces()) {
    if (IsBoardEdgeAdjacent(Board, *this, OwnSpace, TargetSpace)) return true;
  }
  return false;
}

bool FS08BoardMechanics::IsWithinLargeMeleeReach(const FS08BoardModel& Board, const FS08FighterFootprint& Footprint,
                                                 const FString& TargetSpace, int32 MaxReach) const {
  if (!Footprint.IsValid() || TargetSpace.IsEmpty() || MaxReach < 1 || Footprint.OccupiesSpace(TargetSpace)) {
    return false;
  }
  const FS08Cell* TargetCell = Board.FindSpace(TargetSpace);
  if (!TargetCell || !TargetCell->IsPassable()) return false;

  // Multi-source BFS from all spaces in Footprint over unblocked adjacency edges (doors block, fighters do not).
  TMap<FString, int32> Dist;
  TArray<FString> Queue;
  for (const FString& OwnSpace : Footprint.Spaces()) {
    if (!Board.FindSpace(OwnSpace)) continue;
    Dist.Add(OwnSpace, 0);
    Queue.Add(OwnSpace);
  }
  for (int32 Head = 0; Head < Queue.Num(); ++Head) {
    const FString CurrId = Queue[Head];
    const int32 D = Dist.FindChecked(CurrId);
    if (D >= MaxReach) continue;
    const FS08Cell* CurrCell = Board.FindSpace(CurrId);
    if (!CurrCell) continue;

    TArray<FString> AdjIds;
    for (const FIntPoint& NPt : Board.Neighbours(FIntPoint(CurrCell->X, CurrCell->Y))) {
      const FS08Cell* NCell = Board.CellAt(NPt.X, NPt.Y);
      if (NCell && NCell->IsPassable() && !NCell->SpaceId.IsEmpty()) AdjIds.AddUnique(NCell->SpaceId);
    }
    for (const FString& Peer : GetDeckConnectorPeers(CurrId)) AdjIds.AddUnique(Peer);
    if (bCoopModeActive) {
      for (const FString& Peer : GetIntactBridgePeers(CurrId)) AdjIds.AddUnique(Peer);
    }

    for (const FString& NextId : AdjIds) {
      if (DoorState.IsEdgeBlockedByDoor(CurrId, NextId)) continue;
      if (Dist.Contains(NextId)) continue;
      if (NextId == TargetSpace) return true;
      Dist.Add(NextId, D + 1);
      Queue.Add(NextId);
    }
  }
  return false;
}

bool FS08BoardMechanics::CanOccupyPair(const FS08BoardModel& Board, const FString& SpaceA, const FString& SpaceB,
                                       const TSet<FString>& OccupiedByOtherFighters) const {
  if (SpaceA.IsEmpty() || SpaceB.IsEmpty() || SpaceA == SpaceB) return false;
  if (OccupiedByOtherFighters.Contains(SpaceA) || OccupiedByOtherFighters.Contains(SpaceB)) return false;
  const FS08Cell* CellA = Board.FindSpace(SpaceA);
  const FS08Cell* CellB = Board.FindSpace(SpaceB);
  if (!CellA || !CellB || !CellA->IsPassable() || !CellB->IsPassable()) return false;
  return IsBoardEdgeAdjacent(Board, *this, SpaceA, SpaceB);
}

TArray<FString> FS08BoardMechanics::FootprintZones(const FS08BoardModel& Board,
                                                   const FS08FighterFootprint& Footprint) const {
  TArray<FString> Out;
  for (const FString& Space : Footprint.Spaces()) {
    if (const FS08Cell* Cell = Board.FindSpace(Space)) {
      for (const FString& Zone : Cell->Zones) {
        Out.AddUnique(Zone);
      }
    }
  }
  Out.Sort();
  return Out;
}

// ---- Group 6a: McMinnville OR Alien Fields ----------------------------------

FS08AlienFieldState* FS08BoardMechanics::FindAlienField(int32 FieldId) {
  return AlienFields.FindByPredicate([FieldId](const FS08AlienFieldState& F) { return F.Id == FieldId; });
}

const FS08AlienFieldState* FS08BoardMechanics::FindAlienField(int32 FieldId) const {
  return AlienFields.FindByPredicate([FieldId](const FS08AlienFieldState& F) { return F.Id == FieldId; });
}

TArray<int32> FS08BoardMechanics::GetAlienFieldsBorderingSpace(const FString& SpaceId) const {
  TArray<int32> Out;
  for (const FS08AlienFieldState& Field : AlienFields) {
    if (Field.BordersSpace(SpaceId)) Out.Add(Field.Id);
  }
  Out.Sort();
  return Out;
}

bool FS08BoardMechanics::PlaceAlienInField(int32 FieldId, int32 Count, bool* bOutAdvancedThreat) {
  if (bOutAdvancedThreat) *bOutAdvancedThreat = false;
  if (Count <= 0) return false;
  FS08AlienFieldState* Field = FindAlienField(FieldId);
  if (!Field) return false;
  for (int32 I = 0; I < Count; ++I) {
    if (Field->AlienTokens < Field->MaxAlienTokens) {
      ++Field->AlienTokens;
    } else {
      ThreatTrack = FMath::Min(MaxThreatTrack, ThreatTrack + 1);
      if (bOutAdvancedThreat) *bOutAdvancedThreat = true;
    }
  }
  return true;
}

bool FS08BoardMechanics::RemoveAlienFromField(int32 FieldId, const FString& FighterSpaceId, int32 Count) {
  if (Count <= 0) return false;
  FS08AlienFieldState* Field = FindAlienField(FieldId);
  if (!Field || !Field->BordersSpace(FighterSpaceId) || Field->AlienTokens < Count) return false;
  Field->AlienTokens -= Count;
  return true;
}

int32 FS08BoardMechanics::TotalAliensOnBoard() const {
  int32 Total = 0;
  for (const FS08AlienFieldState& Field : AlienFields) Total += Field.AlienTokens;
  return Total;
}

// ---- Group 6b: Point Pleasant Mothman Bridges -------------------------------

FS08BridgeState* FS08BoardMechanics::FindBridge(int32 BridgeId) {
  return Bridges.FindByPredicate([BridgeId](const FS08BridgeState& B) { return B.Id == BridgeId; });
}

const FS08BridgeState* FS08BoardMechanics::FindBridge(int32 BridgeId) const {
  return Bridges.FindByPredicate([BridgeId](const FS08BridgeState& B) { return B.Id == BridgeId; });
}

bool FS08BoardMechanics::IsBridgeDestroyed(int32 BridgeId) const {
  const FS08BridgeState* Br = FindBridge(BridgeId);
  return Br && Br->bDestroyed;
}

int32 FS08BoardMechanics::AddDoomToBridge(int32 BridgeId, int32 Amount, bool* bOutBridgeDestroyed) {
  if (bOutBridgeDestroyed) *bOutBridgeDestroyed = false;
  if (Amount <= 0) return 0;
  FS08BridgeState* Br = FindBridge(BridgeId);
  if (!Br || Br->bDestroyed) return 0;
  Br->DoomCounters = FMath::Min(Br->MaxDoomCounters, Br->DoomCounters + Amount);
  if (Br->DoomCounters >= Br->MaxDoomCounters) {
    Br->bDestroyed = true;
    ThreatTrack = FMath::Min(MaxThreatTrack, ThreatTrack + 1);
    if (bOutBridgeDestroyed) *bOutBridgeDestroyed = true;
  }
  return Br->DoomCounters;
}

FS08BridgeDiscardResult FS08BoardMechanics::ApplyBridgeDiscard(int32 BridgeId, const FString& FighterSpaceId,
                                                               int32 CardBoostValue, bool bActivateBridgeEffect) {
  FS08BridgeDiscardResult Result;
  Result.BridgeId = BridgeId;
  if (CardBoostValue < 0) return Result;
  FS08BridgeState* Br = FindBridge(BridgeId);
  if (!Br || Br->bDestroyed || !Br->BordersSpace(FighterSpaceId)) return Result;
  const int32 Removed = FMath::Min(Br->DoomCounters, CardBoostValue);
  Br->DoomCounters -= Removed;
  Result.bValid = true;
  Result.DoomRemoved = Removed;
  Result.RemainingDoom = Br->DoomCounters;
  Result.bBridgeEffectActivated = bActivateBridgeEffect;
  return Result;
}

bool FS08BoardMechanics::IsBridgeConnectionIntact(const FString& SpaceA, const FString& SpaceB) const {
  if (!bCoopModeActive || SpaceA.IsEmpty() || SpaceB.IsEmpty() || SpaceA == SpaceB) return false;
  for (const FS08BridgeState& Br : Bridges) {
    if (!Br.bDestroyed && Br.ConnectsSpaces(SpaceA, SpaceB)) return true;
  }
  return false;
}

TArray<FString> FS08BoardMechanics::GetIntactBridgePeers(const FString& SpaceId) const {
  TArray<FString> Out;
  if (!bCoopModeActive || SpaceId.IsEmpty()) return Out;
  for (const FS08BridgeState& Br : Bridges) {
    if (Br.bDestroyed) continue;
    if (Br.SpaceA == SpaceId) Out.AddUnique(Br.SpaceB);
    else if (Br.SpaceB == SpaceId) Out.AddUnique(Br.SpaceA);
  }
  return Out;
}
