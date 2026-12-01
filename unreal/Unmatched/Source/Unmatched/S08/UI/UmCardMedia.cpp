#include "UmCardMedia.h"

#include "Dom/JsonObject.h"
#include "Dom/JsonValue.h"
#include "Engine/Texture2D.h"
#include "Internationalization/Culture.h"
#include "Internationalization/Internationalization.h"
#include "Misc/FileHelper.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"

DEFINE_LOG_CATEGORY_STATIC(LogUmCardMedia, Log, All);

namespace UmCardMedia {
namespace {
TArray<FUmCardMediaEntry> GRegistry;
TMap<FString, int32> GCardRuIndex;
TMap<FString, int32> GCardEnIndex;
TMap<FString, int32> GBackIndex;
TMap<FString, int32> GPortraitIndex;
TMap<FString, TWeakObjectPtr<UTexture2D>> GTextureCache;
bool GLoaded = false;

void RebuildIndices() {
  GCardRuIndex.Reset();
  GCardEnIndex.Reset();
  GBackIndex.Reset();
  GPortraitIndex.Reset();
  for (int32 I = 0; I < GRegistry.Num(); ++I) {
    const FUmCardMediaEntry& E = GRegistry[I];
    if (E.Kind == TEXT("card")) {
      if (E.Lang == TEXT("ru")) {
        GCardRuIndex.Add(E.Key, I);
      } else if (E.Lang == TEXT("en")) {
        GCardEnIndex.Add(E.Key, I);
      }
    } else if (E.Kind == TEXT("back")) {
      GBackIndex.Add(E.Key, I);
    } else if (E.Kind == TEXT("portrait")) {
      GPortraitIndex.Add(E.Key, I);
    }
  }
}

const FUmCardMediaEntry* LookupIndex(const TMap<FString, int32>& Index, const FString& Key) {
  if (const int32* Pos = Index.Find(Key)) {
    return GRegistry.IsValidIndex(*Pos) ? &GRegistry[*Pos] : nullptr;
  }
  return nullptr;
}

bool ReadPair(const TSharedPtr<FJsonObject>& O, const TCHAR* Field, double& OutA, double& OutB) {
  const TArray<TSharedPtr<FJsonValue>>* Arr = nullptr;
  if (!O->TryGetArrayField(Field, Arr) || !Arr || Arr->Num() != 2) return false;
  return (*Arr)[0]->TryGetNumber(OutA) && (*Arr)[1]->TryGetNumber(OutB);
}

bool IsPowerOfTwo(int32 V) { return V > 0 && (V & (V - 1)) == 0; }

FString Underscored(const FString& Slug) { return Slug.Replace(TEXT("-"), TEXT("_")); }
}  // namespace

FString RegistryPath() { return FPaths::Combine(FPaths::ProjectConfigDir(), ConfigSubdir, FileName); }

bool Parse(const FString& Json, TArray<FUmCardMediaEntry>& Out, TArray<FString>& Errors) {
  Out.Reset();
  TSharedPtr<FJsonObject> Root;
  const TSharedRef<TJsonReader<>> Reader = TJsonReaderFactory<>::Create(Json);
  if (!FJsonSerializer::Deserialize(Reader, Root) || !Root.IsValid()) {
    Errors.Add(TEXT("not a JSON object"));
    return false;
  }
  FString SchemaValue;
  if (!Root->TryGetStringField(TEXT("schema"), SchemaValue) || SchemaValue != Schema) {
    Errors.Add(FString::Printf(TEXT("schema '%s', expected '%s'"), *SchemaValue, Schema));
    return false;
  }
  const TArray<TSharedPtr<FJsonValue>>* Entries = nullptr;
  if (!Root->TryGetArrayField(TEXT("entries"), Entries) || !Entries) {
    Errors.Add(TEXT("no entries array"));
    return false;
  }
  TSet<FString> Seen;
  for (const TSharedPtr<FJsonValue>& V : *Entries) {
    const TSharedPtr<FJsonObject>* OPtr = nullptr;
    if (!V.IsValid() || !V->TryGetObject(OPtr) || !OPtr) {
      Errors.Add(TEXT("entry is not an object"));
      continue;
    }
    const TSharedPtr<FJsonObject>& O = *OPtr;
    FUmCardMediaEntry E;
    O->TryGetStringField(TEXT("key"), E.Key);
    O->TryGetStringField(TEXT("kind"), E.Kind);
    O->TryGetStringField(TEXT("lang"), E.Lang);
    O->TryGetStringField(TEXT("object"), E.ObjectPath);
    O->TryGetStringField(TEXT("sha256"), E.Sha256);
    double Sx = 0, Sy = 0, Px = 0, Py = 0, Ux = 0, Uy = 0;
    const bool bSizes = ReadPair(O, TEXT("src"), Sx, Sy) && ReadPair(O, TEXT("pad"), Px, Py) && ReadPair(O, TEXT("uv"), Ux, Uy);
    E.Src = FIntPoint(FMath::RoundToInt(Sx), FMath::RoundToInt(Sy));
    E.Pad = FIntPoint(FMath::RoundToInt(Px), FMath::RoundToInt(Py));
    E.Uv = FVector2D(Ux, Uy);
    const FString Id = E.Key + (E.Lang.IsEmpty() ? FString() : TEXT(".") + E.Lang);
    if (E.Key.IsEmpty() || !(E.Kind == TEXT("card") || E.Kind == TEXT("back") || E.Kind == TEXT("portrait"))) {
      Errors.Add(FString::Printf(TEXT("%s: key / kind '%s' invalid"), *Id, *E.Kind));
      continue;
    }
    if ((E.Kind == TEXT("card")) != (E.Lang == TEXT("ru") || E.Lang == TEXT("en"))) {
      Errors.Add(FString::Printf(TEXT("%s: lang '%s' (cards ru|en, others none)"), *Id, *E.Lang));
      continue;
    }
    if (!E.ObjectPath.StartsWith(TEXT("/Game/S08/UI/")) || !E.ObjectPath.Contains(TEXT("."))) {
      Errors.Add(FString::Printf(TEXT("%s: object path '%s' is not a cooked /Game/S08/UI object path"), *Id, *E.ObjectPath));
      continue;
    }
    if (!bSizes || E.Src.X <= 0 || E.Src.Y <= 0 || !IsPowerOfTwo(E.Pad.X) || !IsPowerOfTwo(E.Pad.Y) ||
        E.Pad.X < E.Src.X || E.Pad.Y < E.Src.Y ||
        !FMath::IsNearlyEqual(E.Uv.X, static_cast<double>(E.Src.X) / E.Pad.X, 1.0e-5) ||
        !FMath::IsNearlyEqual(E.Uv.Y, static_cast<double>(E.Src.Y) / E.Pad.Y, 1.0e-5)) {
      Errors.Add(FString::Printf(TEXT("%s: src / pad / uv inconsistent"), *Id));
      continue;
    }
    if (E.Kind == TEXT("portrait")) {
      const TArray<TSharedPtr<FJsonValue>>* Disc = nullptr;
      double Cx = 0, Cy = 0, D = 0;
      if (!O->TryGetArrayField(TEXT("disc"), Disc) || !Disc || Disc->Num() != 3 || !(*Disc)[0]->TryGetNumber(Cx) ||
          !(*Disc)[1]->TryGetNumber(Cy) || !(*Disc)[2]->TryGetNumber(D) || D <= 0.0 || D > 1.0 || Cx <= 0.0 ||
          Cx >= 1.0 || Cy <= 0.0 || Cy >= 1.0) {
        Errors.Add(FString::Printf(TEXT("%s: portrait disc [cx, cy, d] missing or out of (0, 1]"), *Id));
        continue;
      }
      E.bHasDisc = true;
      E.Disc = FVector(Cx, Cy, D);
    }
    if (Seen.Contains(Id)) {
      Errors.Add(FString::Printf(TEXT("%s: duplicate"), *Id));
      continue;
    }
    Seen.Add(Id);
    Out.Add(MoveTemp(E));
  }
  if (Errors.Num()) {
    Out.Reset();
    return false;
  }
  return true;
}

const TArray<FUmCardMediaEntry>& Registry() {
  if (GLoaded) return GRegistry;
  GLoaded = true;
  FString Text;
  TArray<FString> Errors;
  if (!FFileHelper::LoadFileToString(Text, *RegistryPath())) {
    UE_LOG(LogUmCardMedia, Warning, TEXT("CARDMEDIA registry missing: %s (card faces / backs / portraits fall back, INT-018)"),
           *RegistryPath());
  } else if (!Parse(Text, GRegistry, Errors)) {
    UE_LOG(LogUmCardMedia, Warning, TEXT("CARDMEDIA registry invalid (%s): %s"), *RegistryPath(),
           *FString::Join(Errors, TEXT("; ")));
  }
  RebuildIndices();
  return GRegistry;
}

void ResetForTest() {
  GRegistry.Reset();
  GCardRuIndex.Reset();
  GCardEnIndex.Reset();
  GBackIndex.Reset();
  GPortraitIndex.Reset();
  GTextureCache.Reset();
  GLoaded = false;
}

const FUmCardMediaEntry* FindCard(const FString& HeroSlug, const FString& CardSlug, const FString& Lang,
                                  bool bAllowFallback) {
  Registry();
  auto Lookup = [&Lang, bAllowFallback](const FString& Key) -> const FUmCardMediaEntry* {
    if (Lang == TEXT("ru")) {
      if (const FUmCardMediaEntry* Hit = LookupIndex(GCardRuIndex, Key)) return Hit;
      return bAllowFallback ? LookupIndex(GCardEnIndex, Key) : nullptr;
    }
    if (Lang == TEXT("en")) {
      return LookupIndex(GCardEnIndex, Key);
    }
    return nullptr;
  };
  if (!HeroSlug.IsEmpty()) {
    if (const FUmCardMediaEntry* Direct = Lookup(HeroSlug + TEXT(":") + CardSlug)) return Direct;
  }
  // TBUG-007: Loki Trick cards in an opponent's hand/discard/pending resolve against Loki's media key.
  if (HeroSlug != TEXT("loki") && CardSlug.StartsWith(TEXT("trick-"))) {
    return Lookup(TEXT("loki:") + CardSlug);
  }
  return nullptr;
}

const FUmCardMediaEntry* FindBack(const FString& HeroSlug) {
  Registry();
  return LookupIndex(GBackIndex, TEXT("back:") + HeroSlug);
}

const FUmCardMediaEntry* FindPortrait(const FString& HeroSlug, const FString& SidekickSlug) {
  Registry();
  auto LookupForHero = [&SidekickSlug](const FString& Slug) -> const FUmCardMediaEntry* {
    const FString Prefix = TEXT("portrait:") + Slug;
    if (SidekickSlug.IsEmpty()) return LookupIndex(GPortraitIndex, Prefix);
    if (const FUmCardMediaEntry* Exact = LookupIndex(GPortraitIndex, Prefix + TEXT(":") + SidekickSlug)) return Exact;
    // Normalize singular/plural sidekick slugs (e.g. shakespeare:actors <-> actor, robin-hood:outlaw <-> outlaws,
    // dracula:sister <-> the-sisters, medusa:harpy <-> harpies).
    if (SidekickSlug.EndsWith(TEXT("s"))) {
      if (const FUmCardMediaEntry* Sing = LookupIndex(GPortraitIndex, Prefix + TEXT(":") + SidekickSlug.LeftChop(1))) return Sing;
    } else {
      if (const FUmCardMediaEntry* Plur = LookupIndex(GPortraitIndex, Prefix + TEXT(":") + SidekickSlug + TEXT("s"))) return Plur;
      if (const FUmCardMediaEntry* ThePlur = LookupIndex(GPortraitIndex, Prefix + TEXT(":the-") + SidekickSlug + TEXT("s"))) return ThePlur;
      if (SidekickSlug.EndsWith(TEXT("y"))) {
        if (const FUmCardMediaEntry* Ies = LookupIndex(GPortraitIndex, Prefix + TEXT(":") + SidekickSlug.LeftChop(1) + TEXT("ies"))) {
          return Ies;
        }
      }
    }
    return nullptr;
  };
  if (const FUmCardMediaEntry* Direct = LookupForHero(HeroSlug)) return Direct;
  // TBUG-008: normalize runtime fighter names of transforming / multi-body heroes to their portrait registry slug.
  if (HeroSlug == TEXT("dr-jekyll") || HeroSlug == TEXT("mr-hyde")) {
    return LookupForHero(TEXT("jekyll-hyde"));
  }
  if (HeroSlug == TEXT("wayward-sister-1") || HeroSlug == TEXT("wayward-sister-2") ||
      HeroSlug == TEXT("wayward-sister-3")) {
    return LookupForHero(TEXT("the-wayward-sisters"));
  }
  return nullptr;
}

FString PreferredLang() {
  const FCultureRef Lang = FInternationalization::Get().GetCurrentLanguage();
  return Lang->GetTwoLetterISOLanguageName() == TEXT("en") ? FString(TEXT("en")) : FString(TEXT("ru"));
}

UTexture2D* LoadTexture(const FUmCardMediaEntry& Entry) {
  if (const TWeakObjectPtr<UTexture2D>* Cached = GTextureCache.Find(Entry.ObjectPath)) {
    if (UTexture2D* Live = Cached->Get()) return Live;
  }
  UTexture2D* T = LoadObject<UTexture2D>(nullptr, *Entry.ObjectPath);
  if (!T) {
    UE_LOG(LogUmCardMedia, Warning, TEXT("CARDMEDIA texture missing key=%s%s path=%s (fallback, INT-018)"), *Entry.Key,
           Entry.Lang.IsEmpty() ? TEXT("") : *(TEXT(".") + Entry.Lang), *Entry.ObjectPath);
  } else {
    GTextureCache.Add(Entry.ObjectPath, T);
  }
  return T;
}

FString CardAssetName(const FString& HeroSlug, const FString& CardSlug, const FString& Lang) {
  return FString::Printf(TEXT("T_Card_%s_%s_%s"), *Underscored(HeroSlug), *Underscored(CardSlug), *Lang.ToUpper());
}

bool ProbeRequested(const TCHAR* CommandLine) { return CommandLine && FParse::Param(CommandLine, ProbeFlagName); }

FString ProbeLine() {
  const TArray<FUmCardMediaEntry>& R = Registry();
  int32 Loaded = 0;
  FString FirstMissing;
  for (const FUmCardMediaEntry& E : R) {
    if (LoadTexture(E)) {
      ++Loaded;
    } else if (FirstMissing.IsEmpty()) {
      FirstMissing = E.ObjectPath;
    }
  }
  return FString::Printf(TEXT("CARDMEDIA probe entries=%d loaded=%d missing=%d%s"), R.Num(), Loaded, R.Num() - Loaded,
                         FirstMissing.IsEmpty() ? TEXT("") : *(TEXT(" first=") + FirstMissing));
}

}  // namespace UmCardMedia
