#include "S08AudioCues.h"

#include "../S09/S09OpponentView.h"
#include "S08FlowController.h"
#include "S08AudioBank.h"
#include "S08BoardModel.h"
#include "Dom/JsonObject.h"
#include "Math/RandomStream.h"
#include "Misc/PackageName.h"

bool S08AudioCues::HasHuntsmanPair(const TArray<FS08BoardFighter>& Fighters, const FString& OwnerId) {
  if (OwnerId.IsEmpty()) return false;
  bool bRed = false;
  bool bHuntsman = false;
  for (const FS08BoardFighter& Fighter : Fighters) {
    if (Fighter.OwnerId != OwnerId || !Fighter.IsAlive() || Fighter.bDefeated) continue;
    const FString Key = S08AudioBank::CharacterKey(Fighter.Name.IsEmpty() ? Fighter.Label : Fighter.Name);
    bRed |= Fighter.bIsHero && Key == TEXT("LITTLERED");
    bHuntsman |= Fighter.bIsSidekick && Key == TEXT("HUNTSMAN");
  }
  return bRed && bHuntsman;
}

bool S08AudioCues::CallsHuntsman(const FString& LineId) {
  // Death reactions also mention him but never invite a response.
  return LineId == TEXT("LITTLERED-MATCH-START-01") || LineId == TEXT("LITTLERED-TURN-START-03");
}

bool S08AudioCues::IsMedusaGazeHead(const FString& HeadId) {
  return HeadId.StartsWith(TEXT("ability-medusa-target"), ESearchCase::IgnoreCase);
}

int32 S08AudioCues::HeroSelectVoiceDelayMs(const FString& Key) {
  if (Key.IsEmpty() || !S08AudioBank::Find(TEXT("VO-") + Key + TEXT("-SELECT"))) return INDEX_NONE;
  const bool bLongSelectionSting = Key == TEXT("LOKI") || Key == TEXT("CHUPACABRA") ||
                                   Key == TEXT("ANNIECHRISTMAS") || Key == TEXT("DRJILLTRENT") ||
                                   Key == TEXT("BLACKBEARD") || Key == TEXT("PANDORA") ||
                                   Key == TEXT("NIKOLATESLA") || Key == TEXT("GOLDENBAT") ||
                                   Key == TEXT("BRUCELEE") || Key == TEXT("SHERLOCKHOLMES") ||
                                   Key == TEXT("SINBAD") || Key == TEXT("MUHAMMADALI") ||
                                   Key == TEXT("ACHILLES") || Key == TEXT("BEOWULF") ||
                                   Key == TEXT("LITTLERED") || Key == TEXT("ROBINHOOD") ||
                                   Key == TEXT("BLOODYMARY") || Key == TEXT("ALICE") ||
                                   Key == TEXT("BIGFOOT") || Key == TEXT("ANCIENTLESHEN") ||
                                   Key == TEXT("ANGEL");
  if (bLongSelectionSting) return 2260;  // These selection stings run for 2160 ms.
  const bool bStandardSelectionSting = Key == TEXT("ARTHUR") || Key == TEXT("MEDUSA") ||
                                       Key == TEXT("ODANOBUNAGA") || Key == TEXT("TOMOEGOZEN") ||
                                       Key == TEXT("HAMLET") || Key == TEXT("TITANIA") ||
                                       Key == TEXT("DRACULA") || Key == TEXT("INVISIBLEMAN") ||
                                       Key == TEXT("WILLIAMSHAKESPEARE") || Key == TEXT("WAYWARDSISTER") ||
                                       Key == TEXT("HARRYHOUDINI") || Key == TEXT("THEGENIE") ||
                                       Key == TEXT("SUNWUKONG") || Key == TEXT("DRJEKYLL") ||
                                       Key == TEXT("YENNENGA");
  if (bStandardSelectionSting) return 2000;  // These selection stings run for 1500-2000 ms.
  if (S08AudioBank::Find(TEXT("STG-SELECT-") + Key)) return 2000;  // Any other hero sting uses the standard 2 s gap.
  return 150;  // Voiced hero without personal sting yet.
}

bool S08AudioCues::UseMatchupIntro(const FString& GameId) {
  return !GameId.IsEmpty() && FRandomStream(static_cast<int32>(GetTypeHash(GameId))).GetFraction() < 0.5f;
}

FString S08AudioCues::ConfirmedExpansionVoice(const TSharedPtr<FJsonValue>& Metadata, int32 Sequence) {
  const TSharedPtr<FJsonObject>* Object = nullptr;
  const TSharedPtr<FJsonObject>* Ability = nullptr;
  if (!Metadata || !Metadata->TryGetObject(Object) || !Object->IsValid() ||
      !(*Object)->TryGetObjectField(TEXT("lastExpansionAbility"), Ability) || !Ability->IsValid()) {
    return FString();
  }
  int32 ConfirmedSequence = 0;
  bool bPresent = false;
  if (!FS08Contracts::ReadIntLike(Ability->ToSharedRef(), TEXT("sequenceNumber"), ConfirmedSequence, bPresent) ||
      !bPresent || ConfirmedSequence != Sequence) {
    return FString();
  }
  FString HeroSlug;
  (*Ability)->TryGetStringField(TEXT("heroSlug"), HeroSlug);
  if (HeroSlug == TEXT("blackbeard")) return TEXT("BLACKBEARD");
  if (HeroSlug == TEXT("pandora")) return TEXT("PANDORA");
  return FString();
}

bool S08AudioCues::HasVoBankAsset(const FString& SpeakerKey, const FString& Event, int32 HarpyIndex) {
  if (SpeakerKey.IsEmpty() || Event.IsEmpty()) return false;
  const FString BankId = SpeakerKey == TEXT("HARPY")
                             ? FString::Printf(TEXT("VO-HARPY-%s-H%d"), *Event, FMath::Clamp(HarpyIndex, 1, 3))
                             : FString::Printf(TEXT("VO-%s-%s"), *SpeakerKey, *Event);
  const TArray<FString>* Variants = S08AudioBank::Find(BankId);
  if (!Variants || !Variants->Num()) return false;
  return Variants->ContainsByPredicate([](const FString& Path) {
    const FString Package = FPackageName::ObjectPathToPackageName(Path);
    return !Package.IsEmpty() && FPackageName::DoesPackageExist(Package);
  });
}

TArray<FString> S08AudioCues::PushedFighters(const FS09LastMovement& Trail,
                                             TFunctionRef<FString(const FString&)> OwnerOf) {
  TArray<FString> Out;
  if (!Trail.bValid || Trail.Source != TEXT("EFFECT") || Trail.PlayerId.IsEmpty()) return Out;
  for (const FS09LastMovement::FMove& Move : Trail.Moves) {
    const FString Owner = OwnerOf(Move.FighterId);
    if (!Owner.IsEmpty() && Owner != Trail.PlayerId) Out.AddUnique(Move.FighterId);
  }
  return Out;
}

TArray<int32> S08AudioCues::SetupDelays(int32 Figures, int32 FirstMs) {
  TArray<int32> Out;
  for (int32 I = 0; I < FMath::Min(Figures, 6); ++I) Out.Add(FirstMs + I * 140);
  return Out;
}

TArray<FString> S08AudioCues::RoomSounds(const FS08RoomState& Before, const FS08RoomState& After,
                                         const FString& Viewer) {
  TArray<FString> Out;
  if (After.GameId.IsEmpty()) return Out;
  auto Find = [](const FS08RoomState& Room, const FString& Id) {
    return Room.Players.FindByPredicate([&Id](const FS08RoomPlayer& P) { return P.UserId == Id; });
  };
  if (Before.GameId != After.GameId) {
    if (!Find(After, Viewer)) return Out;
    Out.Add(After.IsHost(Viewer) && After.Players.Num() <= 1 ? TEXT("UI-ROOM-CREATE") : TEXT("UI-ROOM-JOIN"));
    return Out;
  }
  for (const FS08RoomPlayer& P : After.Players) {
    const FS08RoomPlayer* Was = Find(Before, P.UserId);
    if (!Was && P.UserId != Viewer) Out.Add(TEXT("UI-ROOM-JOIN"));
    if (Was && !Was->bIsReady && P.bIsReady) Out.Add(TEXT("UI-ROOM-READY"));
  }
  for (const FS08RoomPlayer& P : Before.Players) {
    if (!Find(After, P.UserId) && P.UserId != Viewer) Out.Add(TEXT("UI-ROOM-LEAVE"));
  }
  return Out;
}

FString FS08DeadlineBeeper::Feed(const FString& DeadlineKey, double SecondsLeft) {
  if (DeadlineKey != Key) {
    Key = DeadlineKey;
    bWarned = false;
    LastTick = 0;
  }
  if (SecondsLeft <= 0.0) return FString();
  const int32 Whole = FMath::CeilToInt(SecondsLeft);
  if (Whole <= 5 && (LastTick == 0 || Whole < LastTick)) {
    LastTick = Whole;
    bWarned = true;  // the ticks carry the last seconds; a late join never warns after them
    return TEXT("UI-TIMER-TICK");
  }
  if (!bWarned && SecondsLeft <= 10.0) {
    bWarned = true;
    return TEXT("UI-TIMER-WARN");
  }
  return FString();
}

void FS08DeadlineBeeper::Reset() {
  Key.Reset();
  bWarned = false;
  LastTick = 0;
}
