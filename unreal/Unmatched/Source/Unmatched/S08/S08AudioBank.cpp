// AU-S4: the game's sound bank - see S08AudioBank.h.
#include "S08AudioBank.h"
#include "S08BoardModel.h"
#include "S08HeroesV2.h"

namespace {
struct FBankRow {
  const TCHAR* Id;
  const TCHAR* Paths;
};

#define S08_AUDIO_BANK(Id, Paths) {Id, Paths},
const FBankRow GBankRows[] = {
#include "S08AudioBankData.inl"
#include "S08StageMagicAudioBankData.inl"
#include "S08DioramaAudioBankData.inl"
#include "S08WeatherAudioBankData.inl"
#include "S08LittleRedAudioBankData.inl"
#include "S08BruceLeeAudioBankData.inl"
};
#undef S08_AUDIO_BANK

struct FVoLineRow {
  const TCHAR* Id;
  const TCHAR* Fighter;
  const TCHAR* Event;
  const TCHAR* En;
  const TCHAR* Ru;
  const TCHAR* Path;
};

#define S08_VO_LINE(Id, Fighter, Event, En, Ru, Path) {Id, Fighter, Event, En, Ru, Path},
const FVoLineRow GVoLineRows[] = {
#include "S08VoLinesData.inl"
};
#undef S08_VO_LINE

const TMap<FString, TArray<FString>>& Bank() {
  static const TMap<FString, TArray<FString>> Map = [] {
    TMap<FString, TArray<FString>> Out;
    Out.Reserve(UE_ARRAY_COUNT(GBankRows));
    for (const FBankRow& Row : GBankRows) {
      TArray<FString> Paths;
      FString(Row.Paths).ParseIntoArray(Paths, TEXT("|"));
      Out.Add(Row.Id, MoveTemp(Paths));
    }
    return Out;
  }();
  return Map;
}
}  // namespace

const TArray<FString>* S08AudioBank::Find(const FString& Id) { return Bank().Find(Id); }

FString S08AudioBank::ModularAudioKey(const FString& AssetPath) {
  static const FString Root(TEXT("/Game/Experiments/"));
  if (!AssetPath.StartsWith(Root)) return {};
  const int32 End = AssetPath.Find(TEXT("Modular/Audio/"), ESearchCase::IgnoreCase, ESearchDir::FromStart, Root.Len());
  if (End <= Root.Len()) return {};
  const FString Key = AssetPath.Mid(Root.Len(), End - Root.Len());
  return Key.Contains(TEXT("/")) ? FString() : Key.ToUpper();
}

const TArray<FString>* S08AudioBank::ModularSounds(const FString& CharacterKey) {
  // Index soft paths only. A fighter outside this match should not load its waves.
  static const TMap<FString, TArray<FString>> ByFighter = [] {
    TMap<FString, TArray<FString>> Result;
    for (const auto& Row : Bank()) {
      for (const FString& Path : Row.Value) {
        const FString Key = ModularAudioKey(Path);
        if (!Key.IsEmpty()) Result.FindOrAdd(Key).AddUnique(Path);
      }
    }
    return Result;
  }();
  return ByFighter.Find(CharacterKey);
}

int32 S08AudioBank::Num() { return Bank().Num(); }

const TArray<FS08VoLine>& S08AudioBank::VoLines() {
  static const TArray<FS08VoLine> Lines = [] {
    TArray<FS08VoLine> Out;
    Out.Reserve(UE_ARRAY_COUNT(GVoLineRows));
    for (const FVoLineRow& Row : GVoLineRows) {
      Out.Add({Row.Id, Row.Fighter, Row.Event, Row.En, Row.Ru, Row.Path});
    }
    return Out;
  }();
  return Lines;
}

const FS08VoLine* S08AudioBank::FindVoLine(const FString& LineId) {
  return VoLines().FindByPredicate([&LineId](const FS08VoLine& L) { return L.Id == LineId; });
}

const FS08VoLine* S08AudioBank::FindVoLineByPath(const FString& SoftPath) {
  return VoLines().FindByPredicate([&SoftPath](const FS08VoLine& L) { return L.Path == SoftPath; });
}

FString S08AudioBank::CharacterKey(const FString& Name) {
  if (const S08HeroesV2::FHeroSpec* Spec = S08HeroesV2::Find(true, true, Name)) return Spec->AudioKey;
  for (const S08HeroesV2::FHeroSpec& Spec : S08HeroesV2::Specs()) {
    if (!Spec.LegacyAudioMatch.IsEmpty() && Name.Contains(Spec.LegacyAudioMatch, ESearchCase::IgnoreCase)) {
      return Spec.AudioKey;
    }
  }
  return FString();
}

bool S08AudioBank::IsWaywardSister(const FString& Key) {
  return Key == TEXT("WAYWARDSISTER") || Key == TEXT("WAYWARDSISTER2") || Key == TEXT("WAYWARDSISTER3");
}

TArray<FString> S08AudioBank::LivingSisterVoices(const TArray<FS08BoardFighter>& Fighters, const FString& OwnerId,
                                               const FString& Event) {
  TArray<FString> Keys;
  for (const FS08BoardFighter& Fighter : Fighters) {
    if (Fighter.OwnerId != OwnerId || !Fighter.IsAliveBlocker()) continue;
    const FString Key = CharacterKey(Fighter.Name.IsEmpty() ? Fighter.Label : Fighter.Name);
    if (IsWaywardSister(Key) && (Event.IsEmpty() || Find(TEXT("VO-") + Key + TEXT("-") + Event))) {
      Keys.AddUnique(Key);
    }
  }
  return Keys;
}

FString S08AudioBank::HitType(const FString& Key) {
  for (const S08HeroesV2::FHeroSpec& Spec : S08HeroesV2::Specs()) {
    if (Key == Spec.AudioKey) return Spec.HitType;
  }
  return TEXT("BLUNT");
}

FString S08AudioBank::FighterBank(EFighterSound Cue, const FString& Key) {
  const TCHAR* Prefix = nullptr;
  switch (Cue) {
    case EFighterSound::Lunge: Prefix = TEXT("CMB-LUNGE-"); break;
    case EFighterSound::Hit: Prefix = TEXT("CMB-HIT-"); break;
    case EFighterSound::Block: Prefix = TEXT("CMB-BLOCK-"); break;
    case EFighterSound::Death: Prefix = TEXT("DTH-"); break;
    case EFighterSound::Step: Prefix = TEXT("BRD-STEP-"); break;
    default: return FString();
  }
  // Prefer the fighter's own bag for this event only. A custom block must
  // not change the physical hit type or the attack sounds of the opponent.
  const FString Custom = Prefix + Key;
  if (!Key.IsEmpty() && Find(Custom)) return Custom;
  if (Cue == EFighterSound::Death) return TEXT("DTH-TEMPLATE");
  if (Cue == EFighterSound::Step) return TEXT("BRD-STEP");
  if (Cue == EFighterSound::Block) return TEXT("CMB-BLOCK-SHIELD");
  return Prefix + HitType(Key);
}

FString FS08SoundBag::Pick(const FString& Key, const TArray<FString>& Variants, FRandomStream& Rng) {
  const int32 N = Variants.Num();
  if (N == 0) return FString();
  if (N == 1) return Variants[0];
  FBag& Bag = Bags.FindOrAdd(Key);
  if (Bag.Size != N || Bag.Next >= Bag.Order.Num()) {
    const int32 Last = Bag.Size == N ? Bag.Last : INDEX_NONE;
    Bag.Size = N;
    Bag.Order.SetNum(N);
    for (int32 I = 0; I < N; ++I) Bag.Order[I] = I;
    for (int32 I = N - 1; I > 0; --I) Bag.Order.Swap(I, Rng.RandRange(0, I));
    if (Bag.Order[0] == Last) Bag.Order.Swap(0, Rng.RandRange(1, N - 1));  // no repeat across the reshuffle
    Bag.Next = 0;
  }
  Bag.Last = Bag.Order[Bag.Next++];
  return Variants[Bag.Last];
}
