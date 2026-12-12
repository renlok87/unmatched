#include "S08HeroesV2.h"

#include "S08ArtPreviewMedusa.h"
#include "S08BoardModel.h"
#include "S08Contracts.h"
#include "S08HudTokens.generated.h"
#include "S08IconMotion.h"
#include "S08UserSettings.h"
#include "Animation/AnimSequenceBase.h"
#include "Components/PrimitiveComponent.h"
#include "Dom/JsonObject.h"
#include "Misc/FileHelper.h"
#include "Misc/PackageName.h"
#include "Misc/Paths.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"

DEFINE_LOG_CATEGORY_STATIC(LogS08HeroesV2, Log, All);

namespace S08HeroesV2 {
namespace {
// -1 = read the command line, 0/1 = automation override.
int32 GFlagOverride = -1;
int32 GModularOverride = -1;
}  // namespace

bool FlagEnabled() {
  if (GFlagOverride >= 0) return GFlagOverride == 1;
  // ART-DEFAULT: on unless rolled back; -ArtPreviewHeroesV2 (FlagName) is not read any more (no-op alias).
  return Decide(LegacyRequested(), S08ArtPreviewAllMedusa());
}

bool LegacyRequested() { return FParse::Param(FCommandLine::Get(), LegacyFlagName); }

bool ModularEnabled() {
  if (GModularOverride >= 0) return GModularOverride == 1;
  if (FParse::Param(FCommandLine::Get(), ModularLegacyFlagName)) return false;
  return US08UserSettings::NextLevelModelsNow();
}

void SetFlagOverrideForTest(bool bEnabled) { GFlagOverride = bEnabled ? 1 : 0; }

void ResetFlagOverrideForTest() { GFlagOverride = -1; }

void SetModularOverrideForTest(bool bEnabled) { GModularOverride = bEnabled ? 1 : 0; }

void ResetModularOverrideForTest() { GModularOverride = -1; }

const TCHAR* ClipName(EClip Clip) {
  switch (Clip) {
    case EClip::Idle: return TEXT("Idle");
    case EClip::LungeAttack: return TEXT("LungeAttack");
    case EClip::HitReact: return TEXT("HitReact");
    case EClip::DeathSettle: return TEXT("DeathSettle");
    case EClip::Walk: return TEXT("Walk");
    case EClip::DefenseBlock: return TEXT("DefenseBlock");
    case EClip::Victory: return TEXT("Victory");
    default: return TEXT("None");
  }
}

const TCHAR* EventName(EEvent Event) {
  switch (Event) {
    case EEvent::Spawn: return TEXT("spawn");
    case EEvent::Attack: return TEXT("attack");
    case EEvent::Damaged: return TEXT("damaged");
    case EEvent::Defeated: return TEXT("defeated");
    case EEvent::MoveStart: return TEXT("moveStart");
    case EEvent::MoveEnd: return TEXT("moveEnd");
    case EEvent::Blocked: return TEXT("blocked");
    case EEvent::Victory: return TEXT("victory");
    default: return TEXT("clipFinished");
  }
}

FClipChoice NextClip(EClip Current, EEvent Event) {
  FClipChoice Out;
  if (Current == EClip::DeathSettle) {
    Out.Clip = EClip::DeathSettle;  // the final pose holds; nothing restarts it
    return Out;
  }
  switch (Event) {
    case EEvent::Defeated:
      Out.Clip = EClip::DeathSettle;
      Out.bRestart = true;
      break;
    case EEvent::Damaged:
      Out.Clip = EClip::HitReact;
      Out.bRestart = true;
      break;
    case EEvent::Attack:
      Out.Clip = EClip::LungeAttack;
      Out.bRestart = true;
      break;
    case EEvent::Blocked:
      Out.Clip = EClip::DefenseBlock;
      Out.bRestart = true;
      break;
    case EEvent::Victory:
      Out.Clip = EClip::Victory;
      Out.bRestart = true;
      break;
    case EEvent::MoveStart:
      Out.Clip = EClip::Walk;
      Out.bRestart = Current != EClip::Walk;
      break;
    case EEvent::MoveEnd:
      if (Current == EClip::Walk) {
        Out.Clip = EClip::Idle;
        Out.bRestart = true;
      } else {
        Out.Clip = Current;
      }
      break;
    case EEvent::Spawn:
      // Every board sync re-applies the fighter: only a figure with no clip yet starts Idle; a running
      // LungeAttack / HitReact / Walk / DefenseBlock / Idle is left alone.
      Out.Clip = Current == EClip::None ? EClip::Idle : Current;
      Out.bRestart = Current == EClip::None;
      break;
    case EEvent::ClipFinished:
      // Only a finished one-shot returns to Idle; a stale timer on Idle / Walk / None changes nothing.
      if (Current == EClip::LungeAttack || Current == EClip::HitReact || Current == EClip::DefenseBlock ||
          Current == EClip::Victory) {
        Out.Clip = EClip::Idle;
        Out.bRestart = true;
      } else {
        Out.Clip = Current;
      }
      break;
  }
  return Out;
}

float IdlePhase(const FString& FighterId) {
  uint32 Hash = 2166136261u;
  for (const TCHAR Ch : FighterId) {
    Hash ^= static_cast<uint32>(Ch);
    Hash *= 16777619u;
  }
  return static_cast<float>(Hash % 10000u) / 10000.0f;
}

namespace {
// The shipped figures remain usable when an old installation has no registry, or an edit is invalid.
TArray<FHeroSpec> BuiltinSpecs() {
  return {
      {TEXT("King Arthur"), TEXT("KingArthur"), TEXT("H2LD"), true, 55.0f, 52.0f, 56.0f, 55.0f, 60.06f, 2.5f, 7,
       TEXT("ARTHUR"), TEXT("BLADE"), TEXT("arthur"), TEXT("/Game/PipelineCandidates/KingArthur/HP2/king-arthur-h2-tripo-4f059621-tex8k-pbr-clean.king-arthur-h2-tripo-4f059621-tex8k-pbr-clean")},
      {TEXT("Merlin"), TEXT("Merlin"), TEXT("H2LD"), false, 45.0f, 40.0f, 48.0f, 44.986f, 49.42f, 3.0f, 8,
       TEXT("MERLIN"), TEXT("MAGIC"), TEXT("merlin"), FString()},
      {TEXT("Medusa"), TEXT("Medusa"), TEXT("H2LD"), true, 55.0f, 50.0f, 55.0f, 55.009f, 55.01f, 56.0f / 24.0f, 8,
       TEXT("MEDUSA"), TEXT("ARROW"), TEXT("medusa"), TEXT("/Game/PipelineCandidates/Medusa/HPLD/SM_Medusa_HP_Showcase.SM_Medusa_HP_Showcase")},
      {TEXT("Harpies"), TEXT("Harpy"), TEXT("H3LD"), false, 42.0f, 35.0f, 42.0f, 42.0f, 42.0f, 2.0f, 7,
       TEXT("HARPY"), TEXT("CLAW"), TEXT("harp"), FString()},
      {TEXT("Angel"), TEXT("Angel"), TEXT("H2LD"), true, 55.0f, 52.0f, 56.0f, 55.0f, 55.909f, 2.5f, 7,
       TEXT("ANGEL"), TEXT("BLADE"), TEXT("angel"), FString()},
      {TEXT("Ancient Leshen"), TEXT("AncientLeshen"), TEXT("H2LD"), true, 55.0f, 50.0f, 55.0f, 55.003f, 73.56f, 56.0f / 24.0f, 8,
       TEXT("ANCIENTLESHEN"), TEXT("MAGIC"), TEXT("leshen"), FString()},
      {TEXT("Achilles"), TEXT("Achilles"), TEXT("H2LD"), true, 55.0f, 52.0f, 56.0f, 55.0f, 54.9931f, 2.5f, 7,
       TEXT("ACHILLES"), TEXT("BLADE"), TEXT("achilles"), FString()},
      {TEXT("Beowulf"), TEXT("Beowulf"), TEXT("H2LD"), true, 55.0f, 52.0f, 56.0f, 55.0f, 55.0149f, 2.5f, 7,
       TEXT("BEOWULF"), TEXT("BLADE"), TEXT("beowulf"), FString()},
      {TEXT("Bruce Lee"), TEXT("BruceLee"), TEXT("H2LD"), true, 55.0f, 52.0f, 56.0f, 55.0f, 54.9994f, 2.5f, 7,
       TEXT("BRUCELEE"), TEXT("CLAW"), TEXT("bruce"), TEXT("/Game/PipelineCandidates/BruceLee/HP2/bruce-lee-h2-tripo-14235c8d-tex8k-pbr-clean.bruce-lee-h2-tripo-14235c8d-tex8k-pbr-clean")},
      {TEXT("Dr. Watson"), TEXT("DrWatson"), TEXT("H2LD"), false, 45.0f, 40.0f, 48.0f, 45.0f, 45.0007f, 56.0f / 24.0f, 8,
       TEXT("WATSON"), TEXT("ARROW"), TEXT("watson"), FString()},
  };
}

bool IsPathToken(const FString& Value) {
  if (Value.IsEmpty()) return false;
  for (TCHAR Ch : Value) {
    if (!((Ch >= 'a' && Ch <= 'z') || (Ch >= 'A' && Ch <= 'Z') || (Ch >= '0' && Ch <= '9') || Ch == '_')) {
      return false;
    }
  }
  return true;
}

bool ParseModular(const FJsonObject& ModJson, FModularHeroSpec& Mod, FString& Error) {
  auto CheckObjPath = [&](const FString& Path, const TCHAR* Field) -> bool {
    if (Path.IsEmpty() || Path != Path.TrimStartAndEnd() || !FPackageName::IsValidObjectPath(Path)) {
      Error = FString::Printf(TEXT("modular.%s must be a valid Unreal object path"), Field);
      return false;
    }
    return true;
  };
  if (ModJson.HasField(TEXT("enabled"))) {
    if (!ModJson.HasTypedField<EJson::Boolean>(TEXT("enabled")) ||
        !ModJson.TryGetBoolField(TEXT("enabled"), Mod.bEnabled)) {
      Error = TEXT("modular.enabled must be a boolean");
      return false;
    }
  } else {
    Mod.bEnabled = true;
  }
  if (!ModJson.HasTypedField<EJson::String>(TEXT("bodyMeshPath")) ||
      !ModJson.TryGetStringField(TEXT("bodyMeshPath"), Mod.BodyMeshPath) ||
      !CheckObjPath(Mod.BodyMeshPath, TEXT("bodyMeshPath"))) {
    return false;
  }
  if (ModJson.HasField(TEXT("pedestalMeshPath"))) {
    if (!ModJson.HasTypedField<EJson::String>(TEXT("pedestalMeshPath")) ||
        !ModJson.TryGetStringField(TEXT("pedestalMeshPath"), Mod.PedestalMeshPath) ||
        !CheckObjPath(Mod.PedestalMeshPath, TEXT("pedestalMeshPath"))) {
      return false;
    }
  }
  if (ModJson.HasField(TEXT("defaultSkin"))) {
    if (!ModJson.HasTypedField<EJson::String>(TEXT("defaultSkin")) ||
        !ModJson.TryGetStringField(TEXT("defaultSkin"), Mod.DefaultSkin) || Mod.DefaultSkin.IsEmpty()) {
      Error = TEXT("modular.defaultSkin must be a non-empty string");
      return false;
    }
  }
  double NumVal = 0.0;
  auto OptionalNumber = [&](const TCHAR* Field, double Min, double Max, float& Value) {
    if (!ModJson.HasField(Field)) return true;
    double Number = 0.0;
    if (!ModJson.HasTypedField<EJson::Number>(Field) || !ModJson.TryGetNumberField(Field, Number) ||
        !FMath::IsFinite(Number) || Number < Min || Number > Max) {
      Error = FString::Printf(TEXT("modular.%s must be between %g and %g"), Field, Min, Max);
      return false;
    }
    Value = static_cast<float>(Number);
    return true;
  };
  if (!OptionalNumber(TEXT("forwardYawDeg"), -180.0, 180.0, Mod.ForwardYawDeg) ||
      !OptionalNumber(TEXT("restMaxOffDeg"), 0.0, 45.0, Mod.RestMaxOffDeg) ||
      !OptionalNumber(TEXT("movementLeanScale"), 0.0, 1.0, Mod.MovementLeanScale) ||
      !OptionalNumber(TEXT("keyLightScale"), 1.0, 4.0, Mod.KeyLightScale)) {
    return false;
  }
  if (ModJson.HasField(TEXT("figureTopUU"))) {
    if (!ModJson.HasTypedField<EJson::Number>(TEXT("figureTopUU")) ||
        !ModJson.TryGetNumberField(TEXT("figureTopUU"), NumVal) || !FMath::IsFinite(NumVal) || NumVal <= 0.0) {
      Error = TEXT("modular.figureTopUU must be positive");
      return false;
    }
    Mod.FigureTopUU = static_cast<float>(NumVal);
  }
  if (ModJson.HasField(TEXT("boundsTopUU"))) {
    if (!ModJson.HasTypedField<EJson::Number>(TEXT("boundsTopUU")) ||
        !ModJson.TryGetNumberField(TEXT("boundsTopUU"), NumVal) || !FMath::IsFinite(NumVal) || NumVal <= 0.0) {
      Error = TEXT("modular.boundsTopUU must be positive");
      return false;
    }
    Mod.BoundsTopUU = static_cast<float>(NumVal);
  }
  if (ModJson.HasField(TEXT("lungeContactFrame"))) {
    if (!ModJson.HasTypedField<EJson::Number>(TEXT("lungeContactFrame")) ||
        !ModJson.TryGetNumberField(TEXT("lungeContactFrame"), NumVal) || !FMath::IsFinite(NumVal) || NumVal < 1.0 ||
        NumVal != static_cast<int32>(NumVal)) {
      Error = TEXT("modular.lungeContactFrame must be a positive whole frame");
      return false;
    }
    Mod.LungeContactFrame = static_cast<int32>(NumVal);
  }
  if (const TArray<TSharedPtr<FJsonValue>>* PartsArr = nullptr; ModJson.TryGetArrayField(TEXT("parts"), PartsArr)) {
    for (const TSharedPtr<FJsonValue>& Item : *PartsArr) {
      if (!Item.IsValid() || Item->Type != EJson::Object || !Item->AsObject().IsValid()) {
        Error = TEXT("modular.parts entries must be objects");
        return false;
      }
      const FJsonObject& Obj = *Item->AsObject();
      FModularPartSpec Part;
      if (!Obj.TryGetStringField(TEXT("id"), Part.Id) || Part.Id.IsEmpty() ||
          !Obj.TryGetStringField(TEXT("meshPath"), Part.MeshPath) || !CheckObjPath(Part.MeshPath, TEXT("parts.meshPath"))) {
        if (Error.IsEmpty()) Error = TEXT("modular.parts entries need id and meshPath");
        return false;
      }
      Mod.Parts.Add(MoveTemp(Part));
    }
  }
  if (const TArray<TSharedPtr<FJsonValue>>* PropsArr = nullptr; ModJson.TryGetArrayField(TEXT("props"), PropsArr)) {
    for (const TSharedPtr<FJsonValue>& Item : *PropsArr) {
      if (!Item.IsValid() || Item->Type != EJson::Object || !Item->AsObject().IsValid()) {
        Error = TEXT("modular.props entries must be objects");
        return false;
      }
      const FJsonObject& Obj = *Item->AsObject();
      FModularPropSpec Prop;
      if (!Obj.TryGetStringField(TEXT("id"), Prop.Id) || Prop.Id.IsEmpty() ||
          !Obj.TryGetStringField(TEXT("socketName"), Prop.SocketName) || Prop.SocketName.IsEmpty() ||
          !Obj.TryGetStringField(TEXT("meshPath"), Prop.MeshPath) || !CheckObjPath(Prop.MeshPath, TEXT("props.meshPath"))) {
        if (Error.IsEmpty()) Error = TEXT("modular.props entries need id, meshPath, socketName");
        return false;
      }
      if (Obj.HasField(TEXT("contactArcPath"))) {
        if (!Obj.HasTypedField<EJson::String>(TEXT("contactArcPath")) ||
            !Obj.TryGetStringField(TEXT("contactArcPath"), Prop.ContactArcPath) ||
            !CheckObjPath(Prop.ContactArcPath, TEXT("props.contactArcPath")) ||
            Mod.Props.ContainsByPredicate([](const FModularPropSpec& P) { return !P.ContactArcPath.IsEmpty(); })) {
          if (Error.IsEmpty()) Error = TEXT("modular.props supports one contactArcPath");
          return false;
        }
      }
      Mod.Props.Add(MoveTemp(Prop));
    }
  }
  const TSharedPtr<FJsonObject>* ClipsObj = nullptr;
  if (!ModJson.TryGetObjectField(TEXT("clips"), ClipsObj) || !ClipsObj || !ClipsObj->IsValid()) {
    Error = TEXT("modular.clips must be an object");
    return false;
  }
  for (const EClip C : {EClip::Idle, EClip::Walk, EClip::LungeAttack, EClip::HitReact, EClip::DeathSettle,
                        EClip::DefenseBlock, EClip::Victory}) {
    const TCHAR* Name = ClipName(C);
    if (!(*ClipsObj)->HasField(Name)) continue;
    FString Path;
    if (!(*ClipsObj)->TryGetStringField(Name, Path) || !CheckObjPath(Path, Name)) {
      if (Error.IsEmpty()) Error = FString::Printf(TEXT("modular.clips.%s must be a valid object path"), Name);
      return false;
    }
    Mod.ClipPaths.Add(C, MoveTemp(Path));
  }
  if (!Mod.ClipPaths.Contains(EClip::LungeAttack) &&
      Mod.Props.ContainsByPredicate([](const FModularPropSpec& P) { return !P.ContactArcPath.IsEmpty(); })) {
    Error = TEXT("modular.props.contactArcPath requires LungeAttack");
    return false;
  }
  if (!Mod.ClipPaths.Contains(EClip::Idle)) {
    Error = TEXT("modular.clips must include Idle");
    return false;
  }
  if (const TArray<TSharedPtr<FJsonValue>>* SkinsArr = nullptr; ModJson.TryGetArrayField(TEXT("skins"), SkinsArr)) {
    for (const TSharedPtr<FJsonValue>& Item : *SkinsArr) {
      if (!Item.IsValid() || Item->Type != EJson::Object || !Item->AsObject().IsValid()) {
        Error = TEXT("modular.skins entries must be objects");
        return false;
      }
      const FJsonObject& Obj = *Item->AsObject();
      FModularSkinSpec Skin;
      if (!Obj.TryGetStringField(TEXT("id"), Skin.Id) || Skin.Id.IsEmpty()) {
        Error = TEXT("modular.skins entries need a non-empty id");
        return false;
      }
      Obj.TryGetStringField(TEXT("displayName"), Skin.DisplayName);
      Obj.TryGetStringField(TEXT("labelEn"), Skin.LabelEn);
      Obj.TryGetStringField(TEXT("labelRu"), Skin.LabelRu);
      if (const TArray<TSharedPtr<FJsonValue>>* HiddenParts = nullptr; Obj.TryGetArrayField(TEXT("hiddenParts"), HiddenParts)) {
        for (const TSharedPtr<FJsonValue>& V : *HiddenParts) {
          FString S;
          if (V.IsValid() && V->TryGetString(S) && !S.IsEmpty()) Skin.HiddenParts.Add(MoveTemp(S));
        }
      }
      if (const TArray<TSharedPtr<FJsonValue>>* HiddenProps = nullptr; Obj.TryGetArrayField(TEXT("hiddenProps"), HiddenProps)) {
        for (const TSharedPtr<FJsonValue>& V : *HiddenProps) {
          FString S;
          if (V.IsValid() && V->TryGetString(S) && !S.IsEmpty()) Skin.HiddenProps.Add(MoveTemp(S));
        }
      }
      if (const TSharedPtr<FJsonObject>* MatsObj = nullptr; Obj.TryGetObjectField(TEXT("materials"), MatsObj) && MatsObj && MatsObj->IsValid()) {
        for (const TPair<FString, TSharedPtr<FJsonValue>>& Pair : (*MatsObj)->Values) {
          if (!Pair.Value.IsValid() || Pair.Value->Type != EJson::Array) {
            Error = TEXT("modular.skins.materials values must be string arrays");
            return false;
          }
          TArray<FString> Paths;
          for (const TSharedPtr<FJsonValue>& MV : Pair.Value->AsArray()) {
            FString MP;
            if (!MV.IsValid() || !MV->TryGetString(MP) || !CheckObjPath(MP, TEXT("skins.materials"))) return false;
            Paths.Add(MoveTemp(MP));
          }
          Skin.MaterialOverrides.Add(Pair.Key, MoveTemp(Paths));
        }
      }
      Mod.Skins.Add(MoveTemp(Skin));
    }
  }
  if (!Mod.DefaultSkin.IsEmpty() && !Mod.FindSkin(Mod.DefaultSkin)) {
    Error = TEXT("modular.defaultSkin must match one of modular.skins");
    return false;
  }
  return true;
}

bool ParseFighter(const FJsonObject& Json, FHeroSpec& Spec, FString& Error) {
  const struct {
    const TCHAR* Field;
    FString FHeroSpec::* Member;
    bool bRequired;
  } Strings[] = {
      {TEXT("fighterName"), &FHeroSpec::FighterName, true},
      {TEXT("key"), &FHeroSpec::Key, true},
      {TEXT("stage"), &FHeroSpec::Stage, true},
      {TEXT("audioKey"), &FHeroSpec::AudioKey, true},
      {TEXT("hitType"), &FHeroSpec::HitType, true},
      {TEXT("legacyAudioMatch"), &FHeroSpec::LegacyAudioMatch, false},
      {TEXT("showcaseMeshPath"), &FHeroSpec::ShowcaseMeshPath, false},
      {TEXT("showcaseVideoPath"), &FHeroSpec::ShowcaseVideoPath, false},
      {TEXT("gameplayAlias"), &FHeroSpec::GameplayAlias, false},
      {TEXT("ownerHeroSlug"), &FHeroSpec::OwnerHeroSlug, false},
      {TEXT("rigOwnerKey"), &FHeroSpec::RigOwnerKey, false},
  };
  for (const auto& Item : Strings) {
    if (!Item.bRequired && !Json.HasField(Item.Field)) continue;
    FString& Value = Spec.*Item.Member;
    if (!Json.HasTypedField<EJson::String>(Item.Field) || !Json.TryGetStringField(Item.Field, Value) ||
        Value.IsEmpty() || Value != Value.TrimStartAndEnd()) {
      Error = FString(Item.Field) + TEXT(" must be a non-empty string without surrounding whitespace");
      return false;
    }
  }
  if (!IsPathToken(Spec.Key) || !IsPathToken(Spec.Stage) || !IsPathToken(Spec.AudioKey)) {
    Error = TEXT("key, stage and audioKey may only use ASCII letters, digits and underscores");
    return false;
  }
  if (!Spec.RigOwnerKey.IsEmpty() && !IsPathToken(Spec.RigOwnerKey)) {
    Error = TEXT("rigOwnerKey must be an asset key");
    return false;
  }
  if (Spec.HitType != TEXT("BLADE") && Spec.HitType != TEXT("CLAW") && Spec.HitType != TEXT("ARROW") &&
      Spec.HitType != TEXT("MAGIC") && Spec.HitType != TEXT("BLUNT")) {
    Error = TEXT("unknown hitType");
    return false;
  }
  Spec.AudioKey.ToUpperInline();
  Spec.HitType.ToUpperInline();
  if (!Spec.ShowcaseMeshPath.IsEmpty() && !FPackageName::IsValidObjectPath(Spec.ShowcaseMeshPath)) {
    Error = TEXT("showcaseMeshPath must be an Unreal object path");
    return false;
  }
  if (!Spec.ShowcaseVideoPath.IsEmpty() &&
      (!Spec.ShowcaseVideoPath.StartsWith(TEXT("Movies/")) || !Spec.ShowcaseVideoPath.EndsWith(TEXT(".mp4")) ||
       Spec.ShowcaseVideoPath.Contains(TEXT("..")) || Spec.ShowcaseVideoPath.Contains(TEXT("\\")))) {
    Error = TEXT("showcaseVideoPath must be a Content-relative Movies/*.mp4 path");
    return false;
  }
  if (!Json.HasTypedField<EJson::Boolean>(TEXT("isHero")) || !Json.TryGetBoolField(TEXT("isHero"), Spec.bHero)) {
    Error = TEXT("isHero must be a boolean");
    return false;
  }
  if (Json.HasField(TEXT("idleOnly")) &&
      (!Json.HasTypedField<EJson::Boolean>(TEXT("idleOnly")) || !Json.TryGetBoolField(TEXT("idleOnly"), Spec.bIdleOnly))) {
    Error = TEXT("idleOnly must be a boolean");
    return false;
  }
  const struct {
    const TCHAR* Field;
    float FHeroSpec::* Member;
  } Numbers[] = {
      {TEXT("budgetUU"), &FHeroSpec::BudgetUU},
      {TEXT("budgetMinUU"), &FHeroSpec::BudgetMinUU},
      {TEXT("budgetMaxUU"), &FHeroSpec::BudgetMaxUU},
      {TEXT("figureTopUU"), &FHeroSpec::FigureTopUU},
      {TEXT("boundsTopUU"), &FHeroSpec::BoundsTopUU},
      {TEXT("idleSeconds"), &FHeroSpec::IdleSeconds},
  };
  for (const auto& Item : Numbers) {
    double Value = 0.0;
    if (!Json.HasTypedField<EJson::Number>(Item.Field) || !Json.TryGetNumberField(Item.Field, Value) ||
        !FMath::IsFinite(Value) || Value > TNumericLimits<float>::Max() || static_cast<float>(Value) <= 0.0f) {
      Error = FString(Item.Field) + TEXT(" must be a positive finite number");
      return false;
    }
    Spec.*Item.Member = static_cast<float>(Value);
  }
  if (Spec.BudgetUU < Spec.BudgetMinUU || Spec.BudgetUU > Spec.BudgetMaxUU) {
    Error = TEXT("budgetUU must sit within budgetMinUU and budgetMaxUU");
    return false;
  }
  const struct {
    const TCHAR* Field;
    int32 FHeroSpec::* Member;
  } ClipLengths[] = {
      {TEXT("lungeFrames"), &FHeroSpec::LungeFrames},
      {TEXT("hitFrames"), &FHeroSpec::HitFrames},
      {TEXT("deathFrames"), &FHeroSpec::DeathFrames},
  };
  for (const auto& Item : ClipLengths) {
    if (!Json.HasField(Item.Field)) continue;
    double Value = 0.0;
    if (!Json.HasTypedField<EJson::Number>(Item.Field) || !Json.TryGetNumberField(Item.Field, Value) ||
        !FMath::IsFinite(Value) || Value < 1.0 || Value > MAX_int32 || Value != static_cast<int32>(Value)) {
      Error = FString(Item.Field) + TEXT(" must be a positive whole frame count");
      return false;
    }
    Spec.*Item.Member = static_cast<int32>(Value);
  }
  double Contact = 0.0;
  if (!Json.HasTypedField<EJson::Number>(TEXT("lungeContactFrame")) ||
      !Json.TryGetNumberField(TEXT("lungeContactFrame"), Contact) || !FMath::IsFinite(Contact) ||
      Contact < 1.0 || Contact >= Spec.LungeFrames || Contact != static_cast<int32>(Contact)) {
    Error = TEXT("lungeContactFrame must be a whole frame inside LungeAttack");
    return false;
  }
  Spec.LungeContactFrame = static_cast<int32>(Contact);
  if (Json.HasField(TEXT("modular"))) {
    const TSharedPtr<FJsonObject>* ModObj = nullptr;
    if (!Json.TryGetObjectField(TEXT("modular"), ModObj) || !ModObj || !ModObj->IsValid()) {
      Error = TEXT("modular must be an object");
      return false;
    }
    if (!ParseModular(**ModObj, Spec.Modular, Error)) return false;
  }
  return true;
}
}  // namespace

FString RegistryPath() {
  return FPaths::Combine(FPaths::ProjectConfigDir(), TEXT("Heroes"), TEXT("S08HeroesV2.json"));
}

bool TryParseRegistry(const FString& Text, TArray<FHeroSpec>& Out, FString& OutError) {
  OutError.Reset();
  TSharedPtr<FJsonObject> Root;
  if (!FS08Contracts::TryParseJsonObject(Text, Root, OutError)) return false;
  double Version = 0.0;
  if (!Root->HasTypedField<EJson::Number>(TEXT("schemaVersion")) ||
      !Root->TryGetNumberField(TEXT("schemaVersion"), Version) || Version != 1.0) {
    OutError = TEXT("expected schemaVersion 1");
    return false;
  }
  const TArray<TSharedPtr<FJsonValue>>* Fighters = nullptr;
  if (!Root->TryGetArrayField(TEXT("fighters"), Fighters) || Fighters->IsEmpty()) {
    OutError = TEXT("fighters must be a non-empty array");
    return false;
  }
  TArray<FHeroSpec> Parsed;
  Parsed.Reserve(Fighters->Num());
  TSet<FString> Names, Keys, AudioKeys;
  for (int32 Index = 0; Index < Fighters->Num(); ++Index) {
    const TSharedPtr<FJsonValue>& Value = (*Fighters)[Index];
    FHeroSpec Spec;
    FString Error;
    if (!Value.IsValid() || Value->Type != EJson::Object || !Value->AsObject().IsValid()) {
      Error = TEXT("expected an object");
    } else if (ParseFighter(*Value->AsObject(), Spec, Error)) {
      if (Names.Contains(Spec.FighterName) || Keys.Contains(Spec.Key) || AudioKeys.Contains(Spec.AudioKey)) {
        Error = TEXT("duplicate fighterName, key or audioKey");
      } else if (!Spec.GameplayAlias.IsEmpty() &&
                 (Names.Contains(Spec.GameplayAlias) || Spec.GameplayAlias.Equals(Spec.FighterName, ESearchCase::IgnoreCase))) {
        Error = TEXT("duplicate gameplayAlias or fighterName");
      } else {
        Names.Add(Spec.FighterName);
        if (!Spec.GameplayAlias.IsEmpty()) Names.Add(Spec.GameplayAlias);
        Keys.Add(Spec.Key);
        AudioKeys.Add(Spec.AudioKey);
        Parsed.Add(MoveTemp(Spec));
        continue;
      }
    }
    OutError = FString::Printf(TEXT("fighters[%d]: %s"), Index, *Error);
    return false;
  }
  for (const FHeroSpec& Spec : Parsed) {
    if (!Spec.RigOwnerKey.IsEmpty() && !Keys.Contains(Spec.RigOwnerKey)) {
      OutError = FString::Printf(TEXT("%s references an unknown rigOwnerKey"), *Spec.Key);
      return false;
    }
  }
  Out = MoveTemp(Parsed);
  return true;
}

const TArray<FHeroSpec>& Specs() {
  static const TArray<FHeroSpec> Table = [] {
    const FString Path = RegistryPath();
    FString Text, Error;
    TArray<FHeroSpec> Parsed;
    if (!FFileHelper::LoadFileToString(Text, *Path)) {
      Error = TEXT("file missing or unreadable");
    } else if (TryParseRegistry(Text, Parsed, Error)) {
      UE_LOG(LogS08HeroesV2, Display, TEXT("HERO_REGISTRY source=json count=%d path=%s"), Parsed.Num(), *Path);
      return Parsed;
    }
    UE_LOG(LogS08HeroesV2, Warning, TEXT("HERO_REGISTRY source=builtin path=%s reason=%s"), *Path, *Error);
    return BuiltinSpecs();
  }();
  return Table;
}

const FHeroSpec* Find(bool bArtBoard, bool bHeroesV2, const FString& FighterName, const FString& OwnerHeroSlug) {
  if (!bArtBoard || !bHeroesV2) return nullptr;
  const bool bNumberedSister = FighterName.Len() == 13 && FighterName.StartsWith(TEXT("The Sisters ")) &&
                              FighterName[12] >= TEXT('1') && FighterName[12] <= TEXT('3');
  for (const FHeroSpec& Spec : Specs()) {
    if (!OwnerHeroSlug.IsEmpty() && !Spec.OwnerHeroSlug.IsEmpty() &&
        !OwnerHeroSlug.Equals(Spec.OwnerHeroSlug, ESearchCase::IgnoreCase)) continue;
    if ((bNumberedSister && Spec.FighterName == TEXT("The Sisters")) ||
        FighterName.Equals(Spec.FighterName, ESearchCase::IgnoreCase) ||
        (!Spec.GameplayAlias.IsEmpty() && FighterName.Equals(Spec.GameplayAlias, ESearchCase::IgnoreCase))) return &Spec;
  }
  return nullptr;
}

float FigureScale(const FHeroSpec& Spec) {
  if (Spec.FigureTopUU <= 0.0f) return 1.0f;
  return FMath::Clamp(Spec.BudgetUU / Spec.FigureTopUU, 0.5f, 2.0f);
}

float ModularScale(const FHeroSpec& Spec) {
  const float Top = Spec.Modular.FigureTopUU > 0.0f ? Spec.Modular.FigureTopUU : 180.0f;
  return FMath::Clamp(Spec.BudgetUU / Top, 0.25f, 2.0f);
}

FString ModularClipPath(const FHeroSpec& Spec, EClip Clip) {
  if (const FString* Found = Spec.Modular.ClipPaths.Find(Clip)) return *Found;
  return FString();
}

static FString StageRoot(const FHeroSpec& Spec) {
  return FString::Printf(TEXT("/Game/PipelineCandidates/%s/%s"), *Spec.Key, *Spec.Stage);
}

FString MeshPath(const FHeroSpec& Spec) {
  return FString::Printf(TEXT("%s/Meshes/SK_%s_%s"), *StageRoot(Spec), *Spec.Key, *Spec.Stage);
}

FString PedestalPath(const FHeroSpec& Spec) {
  return FString::Printf(TEXT("%s/Meshes/SM_%s_%s_Base"), *StageRoot(Spec), *Spec.Key, *Spec.Stage);
}

FString BodyMaterialPath(const FHeroSpec& Spec, ES08TeamSlot Look) {
  return FString::Printf(TEXT("%s/Materials/MI_%s_%s_%s"), *StageRoot(Spec), *Spec.Key, *Spec.Stage,
                         S08TeamSlotName(Look));
}

FString PedestalMaterialPath(const FHeroSpec& Spec, ES08TeamSlot Look) {
  return FString::Printf(TEXT("%s/Materials/MI_%s_%s_Base_%s"), *StageRoot(Spec), *Spec.Key, *Spec.Stage,
                         S08TeamSlotName(Look));
}

FString SkeletonPath(const FHeroSpec& Spec) {
  const FString& RigKey = Spec.RigOwnerKey.IsEmpty() ? Spec.Key : Spec.RigOwnerKey;
  return FString::Printf(TEXT("/Game/PipelineCandidates/%s/Rig/SK_%s_Skeleton"), *RigKey, *RigKey);
}

FString ClipPath(const FHeroSpec& Spec, EClip Clip) {
  if (Clip == EClip::None) return FString();
  return FString::Printf(TEXT("/Game/PipelineCandidates/%s/H2Anim/AM_%s_%s"), *Spec.Key, *Spec.Key, ClipName(Clip));
}

float ExpectedClipSeconds(const FHeroSpec& Spec, EClip Clip) {
  switch (Clip) {
    case EClip::Idle: return Spec.IdleSeconds;
    case EClip::LungeAttack: return Spec.LungeFrames / ClipFps;
    case EClip::HitReact: return Spec.HitFrames / ClipFps;
    case EClip::DeathSettle: return Spec.DeathFrames / ClipFps;
    default: return 0.0f;
  }
}

float ProfileContactSeconds(const FHeroSpec& Spec) { return static_cast<float>(Spec.LungeContactFrame) / ClipFps; }

float NotifyContactSeconds(const UAnimSequenceBase* Anim) {
  if (!Anim) return -1.0f;
  const FName Name(ContactNotifyName);
  for (const FAnimNotifyEvent& Event : Anim->Notifies) {
    if (Event.NotifyName == Name) return Event.GetTriggerTime();
  }
  return -1.0f;
}

float ContactSeconds(const FHeroSpec& Spec, const UAnimSequenceBase* LungeAttack) {
  const float FromNotify = NotifyContactSeconds(LungeAttack);
  return FromNotify >= 0.0f ? FromNotify : ProfileContactSeconds(Spec);
}

EDissolveStyle DissolveStyle() {
  return DecideDissolveStyle(FParse::Param(FCommandLine::Get(), DissolveFadeFlagName), S08IconMotion::IsReducedMotion());
}

FString DeathLookField() {
  if (FParse::Param(FCommandLine::Get(), DissolveFadeFlagName)) {
    return FString::Printf(TEXT("death=legacy(-%s)"), DissolveFadeFlagName);
  }
  return S08IconMotion::IsReducedMotion() ? FString(TEXT("death=fade(reduced)")) : FString(TEXT("death=ash"));
}

const TCHAR* DissolveStyleName(EDissolveStyle Style) { return Style == EDissolveStyle::Ash ? TEXT("ash") : TEXT("fade"); }

FString DissolveMaterialPath(const FHeroSpec& Spec, ES08TeamSlot Look) {
  // The tabletop master reads dissolve CPD directly. Its normal team material also plays the Place and death fades.
  if (Spec.Stage == TEXT("TabletopMetal")) return BodyMaterialPath(Spec, Look);
  return FString::Printf(TEXT("/Game/UM/Materials/v2/Dissolve/MI_%s_%s_%s_Dissolve"), *Spec.Key, *Spec.Stage,
                         S08TeamSlotName(Look));
}

float DissolveProgressAt(const FDeathPlan& Plan, float SecondsSinceFall) {
  const float T = SecondsSinceFall - Plan.DissolveStartSeconds();
  if (T <= 0.0f) return 0.0f;
  // A float sum of the stages must not leave the figure at 0.99999 forever: the last microseconds count as gone.
  if (Plan.DissolveSeconds <= 0.0f || T >= Plan.DissolveSeconds - KINDA_SMALL_NUMBER) return 1.0f;
  return FMath::Clamp(T / Plan.DissolveSeconds, 0.0f, 1.0f);
}

float BenchDissolveProgress() {
  const TCHAR* Cmd = FCommandLine::Get();
  float Progress = -1.0f;
  if (!FParse::Param(Cmd, TEXT("Bench")) || !FParse::Value(Cmd, BenchDissolveParamName, Progress)) return -1.0f;
  return Progress < 0.0f ? -1.0f : FMath::Min(Progress, 1.0f);
}

bool ParseBenchClipPoses(const FString& Text, TArray<FBenchClipPoseSpec>& Out, FString& OutError) {
  Out.Reset();
  OutError.Reset();
  const FString Trimmed = Text.TrimStartAndEnd();
  if (Trimmed.IsEmpty()) {
    OutError = TEXT("empty list");
    return false;
  }
  TArray<FString> Blocks;
  Trimmed.ParseIntoArray(Blocks, TEXT(";"), true);
  for (const FString& Block : Blocks) {
    const int32 At = Block.Find(TEXT("@"));
    if (At <= 0 || At == Block.Len() - 1) {
      OutError = FString::Printf(TEXT("'%s' is not <Clip>@<frames>"), *Block);
      Out.Reset();
      return false;
    }
    const FString ClipName = Block.Left(At).TrimStartAndEnd();
    EClip Clip = EClip::None;
    for (const EClip Candidate : {EClip::Idle, EClip::LungeAttack, EClip::HitReact, EClip::DeathSettle,
                                  EClip::Walk, EClip::DefenseBlock, EClip::Victory}) {
      if (ClipName.Equals(S08HeroesV2::ClipName(Candidate), ESearchCase::IgnoreCase)) Clip = Candidate;
    }
    if (Clip == EClip::None) {
      OutError = FString::Printf(TEXT("unknown clip '%s'"), *ClipName);
      Out.Reset();
      return false;
    }
    TArray<FString> Frames;
    Block.Mid(At + 1).ParseIntoArray(Frames, TEXT(","), true);
    if (Frames.Num() == 0) {
      OutError = FString::Printf(TEXT("clip '%s' has no frames"), *ClipName);
      Out.Reset();
      return false;
    }
    for (const FString& Frame : Frames) {
      FBenchClipPoseSpec Spec;
      Spec.Clip = Clip;
      const FString Token = Frame.TrimStartAndEnd();
      bool bOk = false;
      if (Token.StartsWith(TEXT("q"), ESearchCase::IgnoreCase) && Token.Len() > 1) {
        Spec.bQuarter = true;
        Spec.Value = FCString::Atoi(*Token.Mid(1));
        bOk = Token.Mid(1).IsNumeric() && Spec.Value >= 0 && Spec.Value <= 100;
      } else {
        Spec.bQuarter = false;
        Spec.Value = FCString::Atoi(*Token);
        bOk = Token.IsNumeric() && Spec.Value >= 0;
      }
      if (!bOk) {
        OutError = FString::Printf(TEXT("bad frame '%s' of clip '%s'"), *Token, *ClipName);
        Out.Reset();
        return false;
      }
      Out.Add(Spec);
    }
  }
  return Out.Num() > 0;
}

double BenchClipPoseSeconds(const FBenchClipPoseSpec& Spec, double ClipSeconds) {
  const double Len = FMath::Max(0.0, ClipSeconds);
  return FMath::Clamp(Spec.bQuarter ? Len * Spec.Value / 100.0 : Spec.Value / ClipFps, 0.0, Len);
}

int32 HarpyNumber(const FS08BoardFighter& Fighter) {
  int32 Number = 1;
  int32 End = Fighter.Label.Len() - 1;
  while (End >= 0 && !FChar::IsDigit(Fighter.Label[End])) --End;
  if (End >= 0) {
    int32 Start = End;
    while (Start > 0 && FChar::IsDigit(Fighter.Label[Start - 1])) --Start;
    Number = FCString::Atoi(*Fighter.Label.Mid(Start, End - Start + 1));
  }
  const bool bHarpy = Fighter.Label.StartsWith(TEXT("Harpies"), ESearchCase::IgnoreCase) ||
                      Fighter.Label.StartsWith(TEXT("Harpy"), ESearchCase::IgnoreCase);
  return bHarpy ? FMath::Clamp(Number, 1, 3) : FMath::Max(1, Number);
}

FString BaseDigitMaterialPath() { return TEXT("/Game/UM/Materials/v2/M_UM_BaseDigit"); }

FString BaseDigitTextMaterialPath() { return TEXT("/Game/UM/Materials/v2/M_UM_BaseDigitText"); }

FString BaseDigitFontPath() { return TEXT("/Game/UM/Fonts/F_UM_RobotoBoldCondensed_Offline"); }

float BaseDigitTurnDeg() {
  float Turn = BaseDigitSideTurnDeg;
  if (FParse::Value(FCommandLine::Get(), BaseDigitTurnParamName, Turn)) Turn = FMath::Clamp(Turn, -90.0f, 90.0f);
  return Turn;
}

FBaseDigitGeometry BaseDigitReviewGeometry() {
  FBaseDigitGeometry G;
  G.TurnDeg = BaseDigitTurnDeg();
  const TCHAR* Cmd = FCommandLine::Get();
  if (FParse::Value(Cmd, TEXT("S08BaseDigitDisc="), G.DiscOfTopDiameter)) G.DiscOfTopDiameter = FMath::Clamp(G.DiscOfTopDiameter, 0.2f, 0.6f);
  if (FParse::Value(Cmd, TEXT("S08BaseDigitEm="), G.EmOfDisc)) G.EmOfDisc = FMath::Clamp(G.EmOfDisc, 0.5f, 1.2f);
  if (FParse::Value(Cmd, TEXT("S08BaseDigitCentre="), G.CentreOfRadius)) G.CentreOfRadius = FMath::Clamp(G.CentreOfRadius, 0.0f, 0.9f);
  G.CentreOfRadius = FMath::Min(G.CentreOfRadius, 1.0f - G.DiscOfTopDiameter);  // the disc stays inside the top
  return G;
}

FBaseDigitPlacement BaseDigitPlacement(const FVector& PedestalCenter, float TopZ, float TopRadiusUU,
                                       const FVector& CameraPos, double RestYawDeg, const FBaseDigitGeometry& G) {
  FBaseDigitPlacement Out;
  const float R = FMath::Max(0.0f, TopRadiusUU);
  const float TurnDeg = G.TurnDeg;
  Out.DiscDiameterUU = G.DiscOfTopDiameter * 2.0f * R;
  // The camera axis (pedestal -> camera, XY) and the side away from the figure's rest offset.
  FVector Axis(CameraPos.X - PedestalCenter.X, CameraPos.Y - PedestalCenter.Y, 0.0);
  if (!Axis.Normalize()) Axis = FVector(0.0, 1.0, 0.0);
  const double AxisYaw = FMath::RadiansToDegrees(FMath::Atan2(Axis.Y, Axis.X));
  const double Off = FMath::FindDeltaAngleDegrees(AxisYaw, RestYawDeg);
  Out.Side = Off >= 0.0 ? -1 : 1;
  const double PlaceYaw = FMath::DegreesToRadians(AxisYaw + Out.Side * TurnDeg);
  const FVector Dir(FMath::Cos(PlaceYaw), FMath::Sin(PlaceYaw), 0.0);
  const FVector Centre2D(PedestalCenter.X, PedestalCenter.Y, 0.0);
  const FVector OnTop = Centre2D + Dir * (G.CentreOfRadius * R);
  Out.DiscCenter = FVector(OnTop.X, OnTop.Y, TopZ + BaseDigitDiscLiftUU + 0.5f * BaseDigitDiscThicknessUU);
  const float Xy = Out.DiscDiameterUU / 100.0f;  // the engine cylinder: 100 uu across, 100 uu tall
  Out.DiscScale = FVector(Xy, Xy, BaseDigitDiscThicknessUU / 100.0f);
  // The digit: flat (its normal +Z), the glyph top away from the camera so it reads upright from the camera side,
  // centred on the disc, lifted clear of the plate's top (no z-fight).
  const float Em = G.EmOfDisc * Out.DiscDiameterUU;
  Out.TextWorldSizeUU = Em * RobotoCellPerEm;
  Out.CapUU = Em * RobotoDigitPerEm;
  Out.TextRotation = FRotationMatrix::MakeFromXZ(FVector::UpVector, -Axis).Rotator();
  Out.TextLocation = FVector(OnTop.X, OnTop.Y, TopZ + BaseDigitDiscLiftUU + BaseDigitDiscThicknessUU + BaseDigitTextLiftUU);
  return Out;
}

void SetDissolve(UPrimitiveComponent* Body, UPrimitiveComponent* Pedestal, float Progress, EDissolveStyle Style) {
  const float P = FMath::Clamp(Progress, 0.0f, 1.0f);
  if (Body) {
    Body->SetCustomPrimitiveDataFloat(DissolveCpdIndex, P);
    Body->SetCustomPrimitiveDataFloat(DissolveStyleCpdIndex, static_cast<float>(static_cast<uint8>(Style)));
  }
  if (Pedestal) Pedestal->SetCustomPrimitiveDataFloat(PedestalFadeCpdIndex, P);
}

FLinearColor FxFlashColor() {
  // fx.flash #FAF8F2 of S08HudTokens.generated.h (FX-05; converted with FromSRGBColor only, AD-OPEN-39)
  return FLinearColor::FromSRGBColor(S08HudTokens::Color_FxFlash);
}

void SetFxFlash(UPrimitiveComponent* Body, const FLinearColor& Rgb, float A) {
  if (!Body) return;
  // one CPD vector write (slots 5-8): rgb x a - the a slot alone is the intensity the graph multiplies by
  Body->SetCustomPrimitiveDataVector4(FxFlashCpdIndex,
                                      FVector4(Rgb.R * A, Rgb.G * A, Rgb.B * A, A));
}

void SetRim(UPrimitiveComponent* Body, float Intensity, float Width) {
  if (!Body) return;
  Body->SetCustomPrimitiveDataFloat(RimIntensityCpdIndex, FMath::Clamp(Intensity, 0.0f, 1.0f));
  Body->SetCustomPrimitiveDataFloat(RimWidthCpdIndex, FMath::Clamp(Width, 0.0f, 1.0f));
}

float FxFlashValueAt(double T, double Ms) {
  // FX-19 (ВР-20): a = 1 hard for the whole window, 0 from the first tick past it (the "a -> 0 in one frame")
  return T < 0.0 ? 0.0f : (T < FMath::Max(0.001, Ms) ? 1.0f : 0.0f);
}

float RimIntensityAt(double T, double TotalMs, double Peak, double RampInMs, double RampOutMs) {
  if (T < 0.0 || TotalMs <= 0.0) return 0.0f;
  const double In = RampInMs < 0.0 ? TotalMs * 0.2 : FMath::Min(RampInMs, TotalMs);
  const double Out = RampOutMs < 0.0 ? TotalMs * 0.4 : FMath::Min(RampOutMs, TotalMs - In);
  const double HoldEnd = FMath::Max(In, TotalMs - Out);
  if (T >= TotalMs) return 0.0f;
  if (T < In) {
    const double X = In > 0.0 ? T / In : 1.0;                     // FX-06: ease-out 0 -> Peak
    return static_cast<float>(Peak * (1.0 - (1.0 - X) * (1.0 - X)));
  }
  if (T < HoldEnd) return static_cast<float>(Peak);
  const double K = Out > 0.0 ? (T - HoldEnd) / Out : 1.0;
  return static_cast<float>(Peak * (1.0 - K));
}

}  // namespace S08HeroesV2
