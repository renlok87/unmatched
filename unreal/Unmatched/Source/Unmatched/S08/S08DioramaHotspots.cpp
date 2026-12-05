// 29-Map Interactive Diorama Hotspots implementation — see S08DioramaHotspots.h.
#include "S08DioramaHotspots.h"

#include "Components/SceneComponent.h"
#include "Dom/JsonObject.h"
#include "Dom/JsonValue.h"
#include "GameFramework/Actor.h"
#include "HAL/PlatformProperties.h"
#include "Misc/CommandLine.h"
#include "Misc/Crc.h"
#include "Misc/FileHelper.h"
#include "Misc/PackageName.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "NiagaraComponent.h"
#include "NiagaraParameterStore.h"
#include "NiagaraSystem.h"
#include "NiagaraTypes.h"
#include "S08Contracts.h"
#include "S08TraceLog.h"
#include "UObject/UObjectGlobals.h"

namespace S08DioramaHotspotsPrivate {

bool ReadFiniteNumber(const TSharedPtr<FJsonValue>& V, double& Out) {
  if (!V.IsValid() || V->Type != EJson::Number) return false;
  Out = V->AsNumber();
  return FMath::IsFinite(Out);
}

bool ReadOptionalNumber(const TSharedPtr<FJsonObject>& Obj, const TCHAR* Field, float& Out, float MinVal,
                        float MaxVal, TArray<FString>& Errors, const FString& Ctx) {
  if (!Obj->HasField(Field)) return true;
  const TSharedPtr<FJsonValue> V = Obj->TryGetField(Field);
  if (!V.IsValid() || V->Type == EJson::Null) return true;
  double N = 0.0;
  if (!ReadFiniteNumber(V, N) || N < MinVal || N > MaxVal) {
    Errors.Add(FString::Printf(TEXT("%s.%s must be a number in [%g, %g]"), *Ctx, Field, MinVal, MaxVal));
    return false;
  }
  Out = static_cast<float>(N);
  return true;
}

bool ReadVec2(const TSharedPtr<FJsonObject>& Obj, const TCHAR* Field, FVector2D& Out) {
  const TArray<TSharedPtr<FJsonValue>>* Arr = nullptr;
  if (!Obj->TryGetArrayField(Field, Arr) || !Arr || Arr->Num() != 2) return false;
  double X = 0.0, Y = 0.0;
  if (!ReadFiniteNumber((*Arr)[0], X) || !ReadFiniteNumber((*Arr)[1], Y)) return false;
  Out = FVector2D(X, Y);
  return true;
}

bool ReadVec3(const TSharedPtr<FJsonObject>& Obj, const TCHAR* Field, FVector& Out) {
  const TArray<TSharedPtr<FJsonValue>>* Arr = nullptr;
  if (!Obj->TryGetArrayField(Field, Arr) || !Arr || Arr->Num() != 3) return false;
  double X = 0.0, Y = 0.0, Z = 0.0;
  if (!ReadFiniteNumber((*Arr)[0], X) || !ReadFiniteNumber((*Arr)[1], Y) || !ReadFiniteNumber((*Arr)[2], Z)) {
    return false;
  }
  Out = FVector(X, Y, Z);
  return true;
}

bool ReadColor(const TSharedPtr<FJsonObject>& Obj, const TCHAR* Field, FLinearColor& Out) {
  const TArray<TSharedPtr<FJsonValue>>* Arr = nullptr;
  if (!Obj->TryGetArrayField(Field, Arr) || !Arr || (Arr->Num() != 3 && Arr->Num() != 4)) return false;
  double C[4] = {1.0, 1.0, 1.0, 1.0};
  for (int32 I = 0; I < Arr->Num(); ++I) {
    if (!ReadFiniteNumber((*Arr)[I], C[I])) return false;
  }
  Out = FLinearColor(static_cast<float>(C[0]), static_cast<float>(C[1]), static_cast<float>(C[2]),
                     static_cast<float>(C[3]));
  return true;
}

void ReadStringArray(const TSharedPtr<FJsonObject>& Obj, const TCHAR* Field, TArray<FString>& Out) {
  Out.Reset();
  const TArray<TSharedPtr<FJsonValue>>* Arr = nullptr;
  if (!Obj->TryGetArrayField(Field, Arr) || !Arr) return;
  for (const TSharedPtr<FJsonValue>& V : *Arr) {
    if (V.IsValid() && V->Type == EJson::String) {
      const FString S = V->AsString().TrimStartAndEnd();
      if (!S.IsEmpty()) Out.AddUnique(S);
    }
  }
}

bool IsAssetPath(const FString& Path) {
  if (!(Path.StartsWith(TEXT("/Game/")) || Path.StartsWith(TEXT("/Engine/")) || Path.StartsWith(TEXT("/Niagara/")))) {
    return false;
  }
  if (Path.Contains(TEXT("//")) || Path.EndsWith(TEXT("/"))) return false;
  int32 Dots = 0;
  for (const TCHAR C : Path) {
    if (C == TEXT('.')) {
      ++Dots;
      continue;
    }
    if (!(FChar::IsAlnum(C) || C == TEXT('_') || C == TEXT('/') || C == TEXT('-'))) return false;
  }
  return Dots == 0 || (Dots == 1 && !Path.EndsWith(TEXT(".")));
}

FString PackageOf(const FString& Path) {
  int32 Dot = INDEX_NONE;
  return Path.FindChar(TEXT('.'), Dot) ? Path.Left(Dot) : Path;
}

FString ObjectPathOf(const FString& Path) {
  int32 Dot = INDEX_NONE;
  return Path.FindChar(TEXT('.'), Dot) ? Path : Path + TEXT(".") + FPackageName::GetShortName(Path);
}

FString NormalizeAlphaNumLower(const FString& Input) {
  FString Out;
  Out.Reserve(Input.Len());
  for (const TCHAR C : Input) {
    if (FChar::IsAlnum(C)) Out.AppendChar(FChar::ToLower(C));
  }
  return Out;
}

FString SafeCompName(const FString& Id) {
  FString Out;
  Out.Reserve(Id.Len());
  for (const TCHAR C : Id) {
    Out.AppendChar(FChar::IsAlnum(C) ? C : TEXT('_'));
  }
  return Out.IsEmpty() ? FString(TEXT("Hotspot")) : Out;
}

/** Applies User.Color / User.Scale only when exposed on System; returns whether User.Scale was applied. */
bool ApplyBurstUserParams(UNiagaraComponent& Comp, const UNiagaraSystem& System, const FLinearColor& Color,
                          float Scale) {
  bool bAppliedScale = false;
  const FNiagaraUserRedirectionParameterStore& Exposed = System.GetExposedParameters();
  static const FName ColorName(TEXT("User.Color"));
  static const FName ScaleName(TEXT("User.Scale"));
  for (const FNiagaraVariableWithOffset& V : Exposed.ReadParameterVariables()) {
    const FName Name = V.GetName();
    const FNiagaraTypeDefinition& Type = V.GetType();
    if (Name == ColorName) {
      if (Type == FNiagaraTypeDefinition::GetColorDef()) {
        Comp.SetVariableLinearColor(ColorName, Color);
      } else if (Type == FNiagaraTypeDefinition::GetVec4Def()) {
        Comp.SetVariableVec4(ColorName, FVector4(Color.R, Color.G, Color.B, Color.A));
      } else if (Type == FNiagaraTypeDefinition::GetVec3Def()) {
        Comp.SetVariableVec3(ColorName, FVector(Color.R, Color.G, Color.B));
      }
    } else if (Name == ScaleName) {
      if (Type == FNiagaraTypeDefinition::GetFloatDef()) {
        Comp.SetVariableFloat(ScaleName, Scale);
        bAppliedScale = true;
      } else if (Type == FNiagaraTypeDefinition::GetVec3Def()) {
        Comp.SetVariableVec3(ScaleName, FVector(Scale));
        bAppliedScale = true;
      }
    }
  }
  return bAppliedScale;
}

}  // namespace S08DioramaHotspotsPrivate

// ---------------------------------------------------------------------------
// FS08DioramaHotspotSet parsing & lookup
// ---------------------------------------------------------------------------

bool FS08DioramaHotspotSet::LoadFromString(const FString& JsonText, TArray<FString>& OutErrors) {
  using namespace S08DioramaHotspotsPrivate;
  *this = FS08DioramaHotspotSet();
  const int32 ErrorsBefore = OutErrors.Num();
  TSharedPtr<FJsonObject> Root;
  FString Problem;
  if (!FS08Contracts::TryParseJsonObject(JsonText, Root, Problem) || !Root.IsValid()) {
    OutErrors.Add(TEXT("invalid JSON: ") + Problem);
    return false;
  }
  if (!Root->TryGetStringField(TEXT("schema"), Schema) || Schema != S08DioramaHotspotsSpec::Schema) {
    OutErrors.Add(FString::Printf(TEXT("schema must be '%s' (got '%s')"), S08DioramaHotspotsSpec::Schema, *Schema));
    return false;
  }
  if (!Root->TryGetStringField(TEXT("map"), MapSlug) || MapSlug.TrimStartAndEnd().IsEmpty()) {
    OutErrors.Add(TEXT("missing 'map' slug"));
    return false;
  }
  MapSlug = MapSlug.TrimStartAndEnd().ToLower();
  Root->TryGetStringField(TEXT("profileId"), ProfileId);
  Root->TryGetStringField(TEXT("mapKey"), MapKey);
  Root->TryGetStringField(TEXT("musicKey"), MusicKey);
  if (Root->HasField(TEXT("frameHalf"))) {
    FVector2D ParsedHalf = FVector2D::ZeroVector;
    if (!ReadVec2(Root, TEXT("frameHalf"), ParsedHalf) || ParsedHalf.X <= 0.0 || ParsedHalf.Y <= 0.0) {
      OutErrors.Add(TEXT("frameHalf must be [halfX, halfY] > 0"));
    } else {
      FrameHalf = ParsedHalf;
    }
  }
  const TArray<TSharedPtr<FJsonValue>>* Arr = nullptr;
  if (!Root->TryGetArrayField(TEXT("hotspots"), Arr) || !Arr) {
    OutErrors.Add(TEXT("missing 'hotspots' array"));
    return false;
  }
  if (Arr->Num() == 0 || Arr->Num() > S08DioramaHotspotsSpec::MaxHotspotsPerMap) {
    OutErrors.Add(FString::Printf(TEXT("hotspots count %d out of range 1..%d"), Arr->Num(),
                                  S08DioramaHotspotsSpec::MaxHotspotsPerMap));
    return false;
  }
  TSet<FString> SeenIds;
  for (int32 I = 0; I < Arr->Num(); ++I) {
    const FString Ctx = FString::Printf(TEXT("hotspots[%d]"), I);
    const TSharedPtr<FJsonObject>* ObjPtr = nullptr;
    if (!(*Arr)[I].IsValid() || !(*Arr)[I]->TryGetObject(ObjPtr) || !ObjPtr || !ObjPtr->IsValid()) {
      OutErrors.Add(Ctx + TEXT(" must be an object"));
      continue;
    }
    const TSharedPtr<FJsonObject>& Obj = *ObjPtr;
    FS08DioramaHotspotSpec H;
    if (!Obj->TryGetStringField(TEXT("id"), H.Id) || H.Id.TrimStartAndEnd().IsEmpty()) {
      OutErrors.Add(Ctx + TEXT(".id missing"));
      continue;
    }
    H.Id = H.Id.TrimStartAndEnd();
    if (SeenIds.Contains(H.Id)) {
      OutErrors.Add(FString::Printf(TEXT("%s duplicate id '%s'"), *Ctx, *H.Id));
      continue;
    }
    SeenIds.Add(H.Id);
    Obj->TryGetStringField(TEXT("labelRu"), H.LabelRu);
    Obj->TryGetStringField(TEXT("labelEn"), H.LabelEn);
    Obj->TryGetStringField(TEXT("objectDesc"), H.ObjectDesc);
    if (!ReadVec3(Obj, TEXT("loc"), H.Loc)) {
      OutErrors.Add(Ctx + TEXT(".loc must be [x, y, z]"));
      continue;
    }
    double Radius = 0.0;
    if (!ReadFiniteNumber(Obj->TryGetField(TEXT("radiusUU")), Radius) || Radius <= 0.0 || Radius > 400.0) {
      OutErrors.Add(Ctx + TEXT(".radiusUU must be in (0, 400]"));
      continue;
    }
    H.RadiusUU = static_cast<float>(Radius);
    ReadOptionalNumber(Obj, TEXT("tapDebounceS"), H.TapDebounceS, 0.0f, 30.0f, OutErrors, Ctx);
    ReadOptionalNumber(Obj, TEXT("comboCooldownS"), H.ComboCooldownS, 0.0f, 60.0f, OutErrors, Ctx);
    if (!Obj->TryGetStringField(TEXT("burstSystem"), H.BurstSystem) || !IsAssetPath(H.BurstSystem)) {
      OutErrors.Add(FString::Printf(TEXT("%s.burstSystem '%s' invalid asset path"), *Ctx, *H.BurstSystem));
      continue;
    }
    ReadOptionalNumber(Obj, TEXT("burstScale"), H.BurstScale, 0.05f, 10.0f, OutErrors, Ctx);
    if (Obj->HasField(TEXT("burstColor"))) {
      if (!ReadColor(Obj, TEXT("burstColor"), H.BurstColor)) {
        OutErrors.Add(Ctx + TEXT(".burstColor must be [r,g,b] or [r,g,b,a]"));
      }
    }
    ReadOptionalNumber(Obj, TEXT("burstDurationS"), H.BurstDurationS, 0.2f, 15.0f, OutErrors, Ctx);
    Obj->TryGetStringField(TEXT("sfxBankId"), H.SfxBankId);
    ReadOptionalNumber(Obj, TEXT("sfxGainMul"), H.SfxGainMul, 0.0f, 2.0f, OutErrors, Ctx);
    ReadStringArray(Obj, TEXT("pulseLightIds"), H.PulseLightIds);
    // Graceful support for legacy single-string pulseLightId if present.
    FString LegacyLight;
    if (H.PulseLightIds.IsEmpty() && Obj->TryGetStringField(TEXT("pulseLightId"), LegacyLight) &&
        !LegacyLight.TrimStartAndEnd().IsEmpty()) {
      H.PulseLightIds.Add(LegacyLight.TrimStartAndEnd());
    }
    Obj->TryGetBoolField(TEXT("comboAllLights"), H.bComboAllLights);
    Obj->TryGetBoolField(TEXT("combatReactive"), H.bCombatReactive);
    if (Obj->HasField(TEXT("screenUV"))) ReadVec2(Obj, TEXT("screenUV"), H.ScreenUV);

    const TSharedPtr<FJsonObject>* ComboObj = nullptr;
    if (Obj->TryGetObjectField(TEXT("combo"), ComboObj) && ComboObj && ComboObj->IsValid()) {
      const TSharedPtr<FJsonObject>& C = *ComboObj;
      const FString ComboCtx = Ctx + TEXT(".combo");
      float TapsF = static_cast<float>(H.Combo.Taps);
      if (ReadOptionalNumber(C, TEXT("taps"), TapsF, 2.0f, 10.0f, OutErrors, ComboCtx)) {
        H.Combo.Taps = FMath::RoundToInt(TapsF);
      }
      ReadOptionalNumber(C, TEXT("windowS"), H.Combo.WindowS, 0.5f, 60.0f, OutErrors, ComboCtx);
      if (C->TryGetStringField(TEXT("burstSystem"), H.Combo.BurstSystem) && !H.Combo.BurstSystem.IsEmpty() &&
          !IsAssetPath(H.Combo.BurstSystem)) {
        OutErrors.Add(FString::Printf(TEXT("%s.burstSystem '%s' invalid asset path"), *ComboCtx,
                                      *H.Combo.BurstSystem));
      }
      ReadOptionalNumber(C, TEXT("burstScale"), H.Combo.BurstScale, 0.05f, 10.0f, OutErrors, ComboCtx);
      C->TryGetStringField(TEXT("sfxBankId"), H.Combo.SfxBankId);
      C->TryGetStringField(TEXT("secondarySfxBankId"), H.Combo.SecondarySfxBankId);
      float DelayMsF = 0.0f;
      if (ReadOptionalNumber(C, TEXT("secondaryDelayMs"), DelayMsF, 0.0f, 10000.0f, OutErrors, ComboCtx)) {
        H.Combo.SecondaryDelayMs = FMath::RoundToInt(DelayMsF);
      }
      C->TryGetStringField(TEXT("chainHotspotId"), H.Combo.ChainHotspotId);
      ReadStringArray(C, TEXT("pulseLightIds"), H.Combo.PulseLightIds);
      C->TryGetStringField(TEXT("noteRu"), H.Combo.NoteRu);
    }
    Hotspots.Add(MoveTemp(H));
  }
  return OutErrors.Num() == ErrorsBefore && Hotspots.Num() > 0;
}

bool FS08DioramaHotspotSet::LoadFile(const FString& FilePath, TArray<FString>& OutErrors) {
  FString Text;
  if (!FFileHelper::LoadFileToString(Text, *FilePath)) {
    OutErrors.Add(FString::Printf(TEXT("failed to read %s"), *FilePath));
    return false;
  }
  const bool bOk = LoadFromString(Text, OutErrors);
  if (bOk) SourcePath = FilePath;
  return bOk;
}

const FS08DioramaHotspotSpec* FS08DioramaHotspotSet::FindById(const FString& Id) const {
  const int32 Idx = IndexOfId(Id);
  return Idx != INDEX_NONE ? &Hotspots[Idx] : nullptr;
}

int32 FS08DioramaHotspotSet::IndexOfId(const FString& Id) const {
  for (int32 I = 0; I < Hotspots.Num(); ++I) {
    if (Hotspots[I].Id == Id) return I;
  }
  return INDEX_NONE;
}

// ---------------------------------------------------------------------------
// Pure S08DioramaHotspots namespace helpers
// ---------------------------------------------------------------------------

namespace S08DioramaHotspots {

FString SlugOf(const FString& Input) {
  if (Input.IsEmpty()) return FString();
  // Match canonical CUIDs first (exact / substring).
  struct FCuidRow {
    const TCHAR* Cuid;
    const TCHAR* Slug;
  };
  static const FCuidRow CuidTable[] = {
      {TEXT("c121b47f8d6eb28daccb76d05"), TEXT("marmoreal")},
      {TEXT("c7fa64a26c29a0835f2383e63"), TEXT("sarpedon")},
      {TEXT("c925f5c36344a7239262d4c44"), TEXT("baskerville-manor")},
      {TEXT("cmq7d5h3r0003wios7qxr84z5"), TEXT("baskerville-manor")},
      {TEXT("c21e8cafc978d16d3f55accd4"), TEXT("sherwood-forest")},
      {TEXT("cmq7d5h5p000qwiosr53zch30"), TEXT("sherwood-forest")},
      {TEXT("cc92745cc858c94223a24c9be"), TEXT("soho")},
      {TEXT("cmq7d5h4u000gwiosdpgrc1dk"), TEXT("soho")},
      {TEXT("c35694c90dad4a499f4bfa0bd"), TEXT("azuchi-castle")},
      {TEXT("c30f1a914a8bd6df3a8f3d780"), TEXT("venice")},
      {TEXT("c4afddd6965bc7dae56265d0b"), TEXT("globe-theatre")},
      {TEXT("c1cd2a658e5097ee3f0775de4"), TEXT("yukon")},
      {TEXT("c2ed90f6e580748190b8cc8c9"), TEXT("yukon-1900")},
      {TEXT("cc955ce4da46ae88f3039fbf2"), TEXT("heorot")},
      {TEXT("c71a64d31063a846ab0b4e4a7"), TEXT("hanging-gardens")},
      {TEXT("cdbb1c285d98a45bf18b1ae53"), TEXT("king-solomons-mine")},
      {TEXT("c9c017740c89004fde863e5a0"), TEXT("raptor-paddock")},
      {TEXT("c08f2d63bf8cee05f2fa22fed"), TEXT("t-rex-paddock")},
      {TEXT("cf2494bfb947a045ba63da0fb"), TEXT("hells-kitchen")},
      {TEXT("c6a9f821ebd88d63ba48511b4"), TEXT("helicarrier")},
      {TEXT("cccb4750967948a67d0844af4"), TEXT("navy-pier")},
      {TEXT("c5f355ec51a65c6c012e8daee"), TEXT("sanctum-sanctorum")},
      {TEXT("c4e1586a7f743bbaa9b917586"), TEXT("the-raft")},
      {TEXT("c58b0368b09b9e53427c6b709"), TEXT("kaer-morhen")},
      {TEXT("c917ff772c37a085a5235d04a"), TEXT("fayrlund-forest")},
      {TEXT("c8c3eb8fb826f1c042ce76a22"), TEXT("streets-of-novigrad")},
      {TEXT("cea338b5e92a4fa19aed7d846"), TEXT("naglfar")},
      {TEXT("cad1925510ba0beb4756ec753"), TEXT("sunnydale-high")},
      {TEXT("c1926fd99bb119fadc0db4fe1"), TEXT("the-bronze")},
      {TEXT("cd8d9dcf2c7165fa066ea4cc9"), TEXT("santas-workshop")},
      {TEXT("cb5918857c5d81b6533a7651a"), TEXT("mcminnville-or")},
      {TEXT("c5456e3876d2148c836d1fc1a"), TEXT("point-pleasant")},
  };
  for (const FCuidRow& Row : CuidTable) {
    if (Input.Contains(Row.Cuid, ESearchCase::IgnoreCase)) return Row.Slug;
  }
  const FString Norm = S08DioramaHotspotsPrivate::NormalizeAlphaNumLower(Input);
  // Check yukon1900 / klondike BEFORE yukon!
  struct FSlugRow {
    const TCHAR* Token;
    const TCHAR* Slug;
  };
  static const FSlugRow TokenTable[] = {
      {TEXT("marmoreal"), TEXT("marmoreal")},
      {TEXT("sarpedon"), TEXT("sarpedon")},
      {TEXT("baskerville"), TEXT("baskerville-manor")},
      {TEXT("sherwood"), TEXT("sherwood-forest")},
      {TEXT("soho"), TEXT("soho")},
      {TEXT("azuchi"), TEXT("azuchi-castle")},
      {TEXT("venice"), TEXT("venice")},
      {TEXT("globetheatre"), TEXT("globe-theatre")},
      {TEXT("yukon1900"), TEXT("yukon-1900")},
      {TEXT("klondike"), TEXT("yukon-1900")},
      {TEXT("yukon"), TEXT("yukon")},
      {TEXT("heorot"), TEXT("heorot")},
      {TEXT("hanginggardens"), TEXT("hanging-gardens")},
      {TEXT("kingsolomon"), TEXT("king-solomons-mine")},
      {TEXT("solomonsmine"), TEXT("king-solomons-mine")},
      {TEXT("raptorpaddock"), TEXT("raptor-paddock")},
      {TEXT("trexpaddock"), TEXT("t-rex-paddock")},
      {TEXT("hellskitchen"), TEXT("hells-kitchen")},
      {TEXT("helicarrier"), TEXT("helicarrier")},
      {TEXT("navypier"), TEXT("navy-pier")},
      {TEXT("sanctumsanctorum"), TEXT("sanctum-sanctorum")},
      {TEXT("theraft"), TEXT("the-raft")},
      {TEXT("kaermorhen"), TEXT("kaer-morhen")},
      {TEXT("fayrlund"), TEXT("fayrlund-forest")},
      {TEXT("novigrad"), TEXT("streets-of-novigrad")},
      {TEXT("naglfar"), TEXT("naglfar")},
      {TEXT("sunnydale"), TEXT("sunnydale-high")},
      {TEXT("thebronze"), TEXT("the-bronze")},
      {TEXT("santasworkshop"), TEXT("santas-workshop")},
      {TEXT("mcminnville"), TEXT("mcminnville-or")},
      {TEXT("pointpleasant"), TEXT("point-pleasant")},
  };
  for (const FSlugRow& Row : TokenTable) {
    if (Norm.Contains(Row.Token, ESearchCase::CaseSensitive)) return Row.Slug;
  }
  return FString();
}

FString ResolveDir(bool& bOutOverride) {
  bOutOverride = false;
  FString Override;
  if (FParse::Value(FCommandLine::Get(), S08DioramaHotspotsSpec::DirOverrideParam, Override)) {
    Override = Override.TrimStartAndEnd().TrimQuotes();
    if (!Override.IsEmpty()) {
      FPaths::NormalizeDirectoryName(Override);
      if (FPaths::IsRelative(Override)) Override = FPaths::ConvertRelativePathToFull(Override);
      bOutOverride = true;
      return Override;
    }
  }
  return FPaths::Combine(FPaths::ProjectConfigDir(), S08DioramaHotspotsSpec::ConfigSubdir);
}

FString FileFor(const FString& Dir, const FString& Slug) {
  return FPaths::Combine(Dir, Slug + S08DioramaHotspotsSpec::FileSuffix);
}

bool IsInsideFrameGuard(const FVector2D& HitXY, const FVector2D& FrameHalf, float MarginUU) {
  if (FrameHalf.X <= 0.0 || FrameHalf.Y <= 0.0) return false;
  return FMath::Abs(HitXY.X) <= FrameHalf.X + MarginUU && FMath::Abs(HitXY.Y) <= FrameHalf.Y + MarginUU;
}

int32 HitTest(const FS08DioramaHotspotSet& Set, const FVector2D& HitXY, const FVector2D& EffectiveFrameHalf,
              bool* bOutBlockedByFrame) {
  if (bOutBlockedByFrame) *bOutBlockedByFrame = false;
  const FVector2D Frame =
      (EffectiveFrameHalf.X > 0.0 && EffectiveFrameHalf.Y > 0.0) ? EffectiveFrameHalf : Set.FrameHalf;
  if (IsInsideFrameGuard(HitXY, Frame)) {
    if (bOutBlockedByFrame) *bOutBlockedByFrame = true;
    return INDEX_NONE;
  }
  int32 BestIdx = INDEX_NONE;
  double BestDistSq = TNumericLimits<double>::Max();
  for (int32 I = 0; I < Set.Hotspots.Num(); ++I) {
    const FS08DioramaHotspotSpec& H = Set.Hotspots[I];
    const double Dx = HitXY.X - H.Loc.X;
    const double Dy = HitXY.Y - H.Loc.Y;
    const double DistSq = Dx * Dx + Dy * Dy;
    const double RadSq = static_cast<double>(H.RadiusUU) * static_cast<double>(H.RadiusUU);
    if (DistSq <= RadSq && DistSq < BestDistSq) {
      BestDistSq = DistSq;
      BestIdx = I;
    }
  }
  return BestIdx;
}

int32 HitTestRay(const FS08DioramaHotspotSet& Set, const FVector& RayOrigin, const FVector& RayDir,
                 const FVector2D& EffectiveFrameHalf, bool* bOutBlockedByFrame) {
  if (bOutBlockedByFrame) *bOutBlockedByFrame = false;
  if (FMath::IsNearlyZero(RayDir.Z)) return INDEX_NONE;
  const double T0 = -RayOrigin.Z / RayDir.Z;
  if (T0 <= 0.0) return INDEX_NONE;
  const FVector HitZ0 = RayOrigin + RayDir * T0;
  const FVector2D Frame =
      (EffectiveFrameHalf.X > 0.0 && EffectiveFrameHalf.Y > 0.0) ? EffectiveFrameHalf : Set.FrameHalf;
  if (IsInsideFrameGuard(FVector2D(HitZ0.X, HitZ0.Y), Frame)) {
    if (bOutBlockedByFrame) *bOutBlockedByFrame = true;
    return INDEX_NONE;
  }
  int32 BestIdx = INDEX_NONE;
  double BestDistSq = TNumericLimits<double>::Max();
  for (int32 I = 0; I < Set.Hotspots.Num(); ++I) {
    const FS08DioramaHotspotSpec& H = Set.Hotspots[I];
    const double Th = (H.Loc.Z - RayOrigin.Z) / RayDir.Z;
    if (Th <= 0.0) continue;
    const FVector HitH = RayOrigin + RayDir * Th;
    const double Dx = HitH.X - H.Loc.X;
    const double Dy = HitH.Y - H.Loc.Y;
    const double DistSq = Dx * Dx + Dy * Dy;
    const double RadSq = static_cast<double>(H.RadiusUU) * static_cast<double>(H.RadiusUU);
    if (DistSq <= RadSq && DistSq < BestDistSq) {
      BestDistSq = DistSq;
      BestIdx = I;
    }
  }
  return BestIdx;
}

namespace {
FS08DioramaClickResult EvaluateClickResolved(const FS08DioramaHotspotSet& Set, TArray<FS08DioramaHotspotState>& States,
                                             int32 Idx, bool bBlockedByFrame, double NowS, int32 ActiveBursts,
                                             bool bReducedMotion) {
  FS08DioramaClickResult Res;
  Res.bReducedMotion = bReducedMotion;
  if (States.Num() != Set.Hotspots.Num()) States.SetNum(Set.Hotspots.Num());
  if (bBlockedByFrame) {
    Res.bBlockedByFrame = true;
    return Res;
  }
  if (Idx == INDEX_NONE) return Res;

  const FS08DioramaHotspotSpec& H = Set.Hotspots[Idx];
  FS08DioramaHotspotState& St = States[Idx];
  Res.bHit = true;
  Res.HotspotId = H.Id;

  // Post-combo cooldown check.
  if (NowS < St.CooldownUntilS) {
    Res.bBlockedByCooldown = true;
    return Res;
  }
  // Per-tap debounce check.
  if ((NowS - St.LastTapTimeS) < static_cast<double>(H.TapDebounceS)) {
    Res.bBlockedByCooldown = true;
    return Res;
  }
  // Global concurrent burst cap.
  if (ActiveBursts >= S08DioramaHotspotsSpec::MaxConcurrentBursts) {
    Res.bBlockedByConcurrency = true;
    return Res;
  }

  const int32 NeededTaps = FMath::Max(2, H.Combo.Taps);
  const double WindowS = FMath::Max(0.1, static_cast<double>(H.Combo.WindowS));
  if (St.TapCount <= 0 || (NowS - St.ComboWindowStartS) > WindowS) {
    St.TapCount = 1;
    St.ComboWindowStartS = NowS;
  } else {
    ++St.TapCount;
  }
  St.LastTapTimeS = NowS;

  Res.bTriggered = true;
  Res.BurstLoc = H.Loc;
  Res.BurstColor = H.BurstColor;
  Res.BurstDurationS = H.BurstDurationS;

  if (bReducedMotion) {
    // Reduced motion: gentle 0.5x burst + SFX, ZERO light flashes, ZERO chain flashes.
    Res.TapIndex = St.TapCount;
    if (St.TapCount >= NeededTaps) {
      St.TapCount = 0;
      St.CooldownUntilS = NowS + static_cast<double>(H.ComboCooldownS);
    }
    Res.BurstSystem = H.BurstSystem;
    Res.BurstScale = S08DioramaHotspotsSpec::ReducedMotionScaleMul * H.BurstScale;
    if (!H.SfxBankId.IsEmpty()) {
      Res.SfxEvents.Add({H.SfxBankId, H.SfxGainMul, 0.0f});
    }
    return Res;
  }

  const bool bCombo = St.TapCount >= NeededTaps;
  if (bCombo) {
    St.TapCount = 0;
    St.CooldownUntilS = NowS + static_cast<double>(H.ComboCooldownS);
    Res.bCombo = true;
    Res.TapIndex = NeededTaps;
    Res.BurstSystem = !H.Combo.BurstSystem.IsEmpty() ? H.Combo.BurstSystem : H.BurstSystem;
    Res.BurstScale =
        H.Combo.BurstScale > 0.0f ? H.Combo.BurstScale : S08DioramaHotspotsSpec::DefaultComboScale * H.BurstScale;
    const FString& PrimarySfx = !H.Combo.SfxBankId.IsEmpty() ? H.Combo.SfxBankId : H.SfxBankId;
    if (!PrimarySfx.IsEmpty()) {
      Res.SfxEvents.Add({PrimarySfx, H.SfxGainMul, 0.0f});
    }
    if (!H.Combo.SecondarySfxBankId.IsEmpty()) {
      const float DelayS = FMath::Max(0, H.Combo.SecondaryDelayMs) / 1000.0f;
      Res.SfxEvents.Add({H.Combo.SecondarySfxBankId, H.SfxGainMul, DelayS});
    }
    const TArray<FString>& Lights = H.Combo.PulseLightIds.Num() > 0 ? H.Combo.PulseLightIds : H.PulseLightIds;
    for (const FString& LightId : Lights) {
      Res.LightPulses.Add({LightId, S08DioramaHotspotsSpec::ComboLightBoostMul,
                           S08DioramaHotspotsSpec::LightPulseDurationS, false});
    }
    if (!H.Combo.ChainHotspotId.IsEmpty() && H.Combo.ChainHotspotId != H.Id &&
        Set.FindById(H.Combo.ChainHotspotId) != nullptr) {
      Res.ChainHotspotId = H.Combo.ChainHotspotId;
      Res.ChainDelayS = S08DioramaHotspotsSpec::ChainDelayS;
    }
  } else {
    Res.TapIndex = St.TapCount;
    const float Escalation =
        (St.TapCount == 1) ? S08DioramaHotspotsSpec::Tap1ScaleMul : S08DioramaHotspotsSpec::Tap2ScaleMul;
    Res.BurstSystem = H.BurstSystem;
    Res.BurstScale = Escalation * H.BurstScale;
    if (!H.SfxBankId.IsEmpty()) {
      Res.SfxEvents.Add({H.SfxBankId, H.SfxGainMul, 0.0f});
    }
    for (const FString& LightId : H.PulseLightIds) {
      Res.LightPulses.Add({LightId, S08DioramaHotspotsSpec::TapLightBoostMul,
                           S08DioramaHotspotsSpec::LightPulseDurationS, false});
    }
  }
  return Res;
}
}  // namespace

FS08DioramaClickResult EvaluateClick(const FS08DioramaHotspotSet& Set, TArray<FS08DioramaHotspotState>& States,
                                     const FVector2D& HitXY, const FVector2D& EffectiveFrameHalf, double NowS,
                                     int32 ActiveBursts, bool bReducedMotion) {
  bool bBlockedByFrame = false;
  const int32 Idx = HitTest(Set, HitXY, EffectiveFrameHalf, &bBlockedByFrame);
  return EvaluateClickResolved(Set, States, Idx, bBlockedByFrame, NowS, ActiveBursts, bReducedMotion);
}

FS08DioramaClickResult EvaluateClickRay(const FS08DioramaHotspotSet& Set, TArray<FS08DioramaHotspotState>& States,
                                        const FVector& RayOrigin, const FVector& RayDir,
                                        const FVector2D& EffectiveFrameHalf, double NowS, int32 ActiveBursts,
                                        bool bReducedMotion) {
  bool bBlockedByFrame = false;
  const int32 Idx = HitTestRay(Set, RayOrigin, RayDir, EffectiveFrameHalf, &bBlockedByFrame);
  return EvaluateClickResolved(Set, States, Idx, bBlockedByFrame, NowS, ActiveBursts, bReducedMotion);
}

bool EvaluateChainTarget(const FS08DioramaHotspotSet& Set, const FString& ChainHotspotId, bool bReducedMotion,
                         FS08DioramaClickResult& OutResult) {
  OutResult = FS08DioramaClickResult();
  const FS08DioramaHotspotSpec* Target = Set.FindById(ChainHotspotId);
  if (!Target) return false;
  OutResult.bHit = true;
  OutResult.bTriggered = true;
  OutResult.bReducedMotion = bReducedMotion;
  OutResult.HotspotId = Target->Id;
  OutResult.BurstSystem = Target->BurstSystem;
  OutResult.BurstLoc = Target->Loc;
  OutResult.BurstColor = Target->BurstColor;
  OutResult.BurstScale =
      bReducedMotion ? S08DioramaHotspotsSpec::ReducedMotionScaleMul * Target->BurstScale : Target->BurstScale;
  OutResult.BurstDurationS = Target->BurstDurationS;
  if (!Target->SfxBankId.IsEmpty()) {
    OutResult.SfxEvents.Add({Target->SfxBankId, Target->SfxGainMul, 0.0f});
  }
  if (!bReducedMotion) {
    for (const FString& LightId : Target->PulseLightIds) {
      OutResult.LightPulses.Add({LightId, S08DioramaHotspotsSpec::TapLightBoostMul,
                                 S08DioramaHotspotsSpec::LightPulseDurationS, false});
    }
  }
  return true;
}

int32 EvaluateCombatImpact(const FS08DioramaHotspotSet& Set, const FVector& ImpactWorldLoc, int32 Damage,
                           bool bLethal, bool bReducedMotion, TArray<FS08DioramaCombatReaction>& OutReactions) {
  OutReactions.Reset();
  if (bReducedMotion) return 0;
  if (!bLethal && Damage < 3) return 0;

  struct FCandidate {
    int32 Index;
    double DistSq;
  };
  TArray<FCandidate> Candidates;
  for (int32 I = 0; I < Set.Hotspots.Num(); ++I) {
    const FS08DioramaHotspotSpec& H = Set.Hotspots[I];
    if (!H.bCombatReactive) continue;
    const double Dx = H.Loc.X - ImpactWorldLoc.X;
    const double Dy = H.Loc.Y - ImpactWorldLoc.Y;
    Candidates.Add({I, Dx * Dx + Dy * Dy});
  }
  if (Candidates.IsEmpty()) return 0;
  Candidates.Sort([](const FCandidate& A, const FCandidate& B) {
    return FMath::IsNearlyEqual(A.DistSq, B.DistSq) ? (A.Index < B.Index) : (A.DistSq < B.DistSq);
  });

  const int32 MaxCount = bLethal ? FMath::Min(2, Candidates.Num()) : 1;
  for (int32 K = 0; K < MaxCount; ++K) {
    const FS08DioramaHotspotSpec& H = Set.Hotspots[Candidates[K].Index];
    FS08DioramaCombatReaction R;
    R.HotspotId = H.Id;
    R.BurstSystem = H.BurstSystem;
    R.BurstLoc = H.Loc;
    R.BurstColor = H.BurstColor;
    R.BurstScale = (bLethal ? S08DioramaHotspotsSpec::LethalHitScaleMul : S08DioramaHotspotsSpec::HeavyHitScaleMul) *
                   H.BurstScale;
    R.BurstDurationS = H.BurstDurationS;
    R.SfxBankId = H.SfxBankId;
    R.SfxGainMul = bLethal ? S08DioramaHotspotsSpec::LethalHitSfxGainMul : S08DioramaHotspotsSpec::HeavyHitSfxGainMul;
    R.DelayS = bLethal ? S08DioramaHotspotsSpec::LethalCombatDelayS : 0.0f;
    const float BoostMul =
        bLethal ? S08DioramaHotspotsSpec::CombatLethalLightBoostMul : S08DioramaHotspotsSpec::CombatHeavyLightBoostMul;
    for (const FString& LightId : H.PulseLightIds) {
      R.LightPulses.Add({LightId, BoostMul, S08DioramaHotspotsSpec::LightPulseDurationS, false});
    }
    OutReactions.Add(MoveTemp(R));
  }
  return OutReactions.Num();
}

}  // namespace S08DioramaHotspots

// ---------------------------------------------------------------------------
// FS08DioramaHotspotsRuntime (UE actor/Niagara integration)
// ---------------------------------------------------------------------------

bool FS08DioramaHotspotsRuntime::LoadForMap(const FString& SlugOrProfile, const FVector2D& ProfileFrameHalf,
                                            const FString& DirOverride) {
  const FString Slug = S08DioramaHotspots::SlugOf(SlugOrProfile);
  if (Slug.IsEmpty()) {
    Clear();
    return false;
  }
  if (LoadedSlug == Slug && Status == TEXT("ok")) {
    if (ProfileFrameHalf.X > 0.0 && ProfileFrameHalf.Y > 0.0) EffectiveFrameHalf = ProfileFrameHalf;
    return true;
  }
  Clear();
  bool bOverride = false;
  const FString Dir = !DirOverride.IsEmpty() ? DirOverride : S08DioramaHotspots::ResolveDir(bOverride);
  const FString FilePath = S08DioramaHotspots::FileFor(Dir, Slug);
  if (!FPaths::FileExists(FilePath)) {
    LoadedSlug = Slug;
    Status = TEXT("absent");
    FS08Trace::Write(FString::Printf(TEXT("DIORAMA hotspots map=%s status=absent path=%s"), *Slug, *FilePath));
    return false;
  }
  TArray<FString> Errors;
  if (!Set.LoadFile(FilePath, Errors)) {
    LoadedSlug = Slug;
    Status = TEXT("invalid");
    FS08Trace::Write(FString::Printf(TEXT("DIORAMA hotspots map=%s status=invalid errors=%d first=%s"), *Slug,
                                     Errors.Num(), Errors.Num() ? *Errors[0] : TEXT("-")));
    return false;
  }
  LoadedSlug = Slug;
  Status = TEXT("ok");
  EffectiveFrameHalf =
      (ProfileFrameHalf.X > 0.0 && ProfileFrameHalf.Y > 0.0) ? ProfileFrameHalf : Set.FrameHalf;
  States.SetNum(Set.Hotspots.Num());
  FS08Trace::Write(FString::Printf(
      TEXT("DIORAMA hotspots map=%s status=ok count=%d frameHalf=%.1fx%.1f source=%s"), *Slug, Set.Hotspots.Num(),
      EffectiveFrameHalf.X, EffectiveFrameHalf.Y,
      (!DirOverride.IsEmpty() || bOverride) ? TEXT("override") : TEXT("pak")));
  return true;
}

void FS08DioramaHotspotsRuntime::ClearActiveBursts() {
  for (FActiveBurst& B : ActiveBursts) {
    if (UNiagaraComponent* C = B.Component.Get()) {
      C->DeactivateImmediate();
      C->DestroyComponent();
    }
  }
  ActiveBursts.Reset();
  PendingActions.Reset();
}

void FS08DioramaHotspotsRuntime::Clear() {
  ClearActiveBursts();
  Set = FS08DioramaHotspotSet();
  States.Reset();
  LoadedSlug.Reset();
  Status = TEXT("off");
  EffectiveFrameHalf = FVector2D::ZeroVector;
  HoveredHotspotId.Reset();
  LastHoverPulseS = -1.0e9;
}

int32 FS08DioramaHotspotsRuntime::ActiveBurstCount() const {
  int32 Count = 0;
  for (const FActiveBurst& B : ActiveBursts) {
    if (B.Component.IsValid()) ++Count;
  }
  return Count;
}

UNiagaraComponent* FS08DioramaHotspotsRuntime::SpawnBurst(AActor& Owner, USceneComponent* Root,
                                                          const FString& HotspotId, const FString& SystemPath,
                                                          const FVector& Loc, float Scale, const FLinearColor& Color,
                                                          float DurationS, bool bBenchFrozen, int32 SeedOffset) {
  using namespace S08DioramaHotspotsPrivate;
  if (SystemPath.IsEmpty()) return nullptr;
  const FString Pkg = PackageOf(SystemPath);
  const bool bMayExist = FPlatformProperties::RequiresCookedData() || FPackageName::DoesPackageExist(Pkg);
  UNiagaraSystem* System =
      bMayExist ? LoadObject<UNiagaraSystem>(nullptr, *ObjectPathOf(SystemPath), nullptr, LOAD_NoWarn) : nullptr;
  if (!System) {
    FS08Trace::Write(
        FString::Printf(TEXT("DIORAMA burst missing id=%s system=%s"), *HotspotId, *SystemPath));
    return nullptr;
  }
  USceneComponent* Attach = Root ? Root : Owner.GetRootComponent();
  const FName CompName = MakeUniqueObjectName(&Owner, UNiagaraComponent::StaticClass(),
                                              FName(*(TEXT("DioramaBurst_") + SafeCompName(HotspotId))));
  UNiagaraComponent* Comp = NewObject<UNiagaraComponent>(&Owner, CompName);
  Comp->SetAutoActivate(false);
  Comp->SetAsset(System);
  if (Attach) Comp->SetupAttachment(Attach);
  Comp->SetRelativeLocation(Loc);
  Comp->SetCollisionEnabled(ECollisionEnabled::NoCollision);
  Comp->SetCanEverAffectNavigation(false);
  Comp->SetCastShadow(false);
  Comp->SetAllowScalability(false);
  if (SeedOffset != 0) Comp->SetRandomSeedOffset(SeedOffset);
  const bool bUsedUserScale = ApplyBurstUserParams(*Comp, *System, Color, Scale);
  Comp->SetRelativeScale3D(bUsedUserScale ? FVector::OneVector : FVector(Scale));
  Comp->RegisterComponent();
  Comp->Activate(true);
  if (bBenchFrozen) {
    Comp->AdvanceSimulation(S08DioramaHotspotsSpec::BenchSimTicks, S08DioramaHotspotsSpec::BenchSimDeltaS);
    // PSO safety (S08EnvLayout.cpp:1471-1480): freeze strictly via CustomTimeDilation(0), NEVER SetPaused(true).
    Comp->SetCustomTimeDilation(0.0f);
  }
  FActiveBurst Entry;
  Entry.Component = Comp;
  Entry.HotspotId = HotspotId;
  Entry.AgeS = 0.0f;
  Entry.DurationS = FMath::Max(0.2f, DurationS);
  Entry.bDeactivated = false;
  Entry.bFrozenBench = bBenchFrozen;
  ActiveBursts.Add(Entry);
  return Comp;
}

FS08DioramaClickResult FS08DioramaHotspotsRuntime::TryClick(AActor& Owner, USceneComponent* Root,
                                                            const FVector& WorldHitAtZ0, double NowS,
                                                            bool bReducedMotion, FLightPulseFn LightPulseFn) {
  if (Status != TEXT("ok") || Set.Hotspots.IsEmpty()) return FS08DioramaClickResult();
  const FVector2D HitXY(WorldHitAtZ0.X, WorldHitAtZ0.Y);
  const FS08DioramaClickResult Res = S08DioramaHotspots::EvaluateClick(
      Set, States, HitXY, EffectiveFrameHalf, NowS, ActiveBurstCount(), bReducedMotion);
  if (!Res.bTriggered) return Res;

  SpawnBurst(Owner, Root, Res.HotspotId, Res.BurstSystem, Res.BurstLoc, Res.BurstScale, Res.BurstColor,
             Res.BurstDurationS, /*bBenchFrozen=*/false, /*SeedOffset=*/0);
  for (const FS08DioramaLightPulseEvent& P : Res.LightPulses) {
    LightPulseFn(P.LightId, P.BoostMul, P.DurationS, P.bStaticBenchPeak);
  }
  // Schedule delayed secondary SFX into PendingActions (immediate DelayS <= 0 SFX are played by the caller).
  for (const FS08DioramaSfxEvent& S : Res.SfxEvents) {
    if (S.DelayS > 0.0f && !S.BankId.IsEmpty()) {
      FPendingAction Act;
      Act.Kind = EPendingKind::Sfx;
      Act.DueTimeS = NowS + static_cast<double>(S.DelayS);
      Act.Sfx = S;
      Act.Sfx.DelayS = 0.0f;
      PendingActions.Add(MoveTemp(Act));
    }
  }
  if (!Res.ChainHotspotId.IsEmpty()) {
    FPendingAction Chain;
    Chain.Kind = EPendingKind::Chain;
    Chain.DueTimeS = NowS + static_cast<double>(Res.ChainDelayS > 0.0f ? Res.ChainDelayS : S08DioramaHotspotsSpec::ChainDelayS);
    Chain.ChainHotspotId = Res.ChainHotspotId;
    PendingActions.Add(MoveTemp(Chain));
  }
  return Res;
}

FS08DioramaClickResult FS08DioramaHotspotsRuntime::TryClickRay(AActor& Owner, USceneComponent* Root,
                                                               const FVector& RayOrigin, const FVector& RayDir,
                                                               double NowS, bool bReducedMotion,
                                                               FLightPulseFn LightPulseFn) {
  if (Status != TEXT("ok") || Set.Hotspots.IsEmpty()) return FS08DioramaClickResult();
  const FS08DioramaClickResult Res = S08DioramaHotspots::EvaluateClickRay(
      Set, States, RayOrigin, RayDir, EffectiveFrameHalf, NowS, ActiveBurstCount(), bReducedMotion);
  if (!Res.bTriggered) return Res;

  SpawnBurst(Owner, Root, Res.HotspotId, Res.BurstSystem, Res.BurstLoc, Res.BurstScale, Res.BurstColor,
             Res.BurstDurationS, /*bBenchFrozen=*/false, /*SeedOffset=*/0);
  for (const FS08DioramaLightPulseEvent& P : Res.LightPulses) {
    LightPulseFn(P.LightId, P.BoostMul, P.DurationS, P.bStaticBenchPeak);
  }
  for (const FS08DioramaSfxEvent& S : Res.SfxEvents) {
    if (S.DelayS > 0.0f && !S.BankId.IsEmpty()) {
      FPendingAction Act;
      Act.Kind = EPendingKind::Sfx;
      Act.DueTimeS = NowS + static_cast<double>(S.DelayS);
      Act.Sfx = S;
      Act.Sfx.DelayS = 0.0f;
      PendingActions.Add(MoveTemp(Act));
    }
  }
  if (!Res.ChainHotspotId.IsEmpty()) {
    FPendingAction Chain;
    Chain.Kind = EPendingKind::Chain;
    Chain.DueTimeS =
        NowS + static_cast<double>(Res.ChainDelayS > 0.0f ? Res.ChainDelayS : S08DioramaHotspotsSpec::ChainDelayS);
    Chain.ChainHotspotId = Res.ChainHotspotId;
    PendingActions.Add(MoveTemp(Chain));
  }
  return Res;
}

bool FS08DioramaHotspotsRuntime::UpdateHover(const FVector& WorldHitAtZ0, double NowS, bool bReducedMotion,
                                             FLightPulseFn LightPulseFn, FString* OutHoveredId) {
  if (Status != TEXT("ok") || Set.Hotspots.IsEmpty()) {
    HoveredHotspotId.Reset();
    if (OutHoveredId) OutHoveredId->Reset();
    return false;
  }
  const int32 Idx = S08DioramaHotspots::HitTest(Set, FVector2D(WorldHitAtZ0.X, WorldHitAtZ0.Y), EffectiveFrameHalf);
  const FString NewId = Idx != INDEX_NONE ? Set.Hotspots[Idx].Id : FString();
  if (OutHoveredId) *OutHoveredId = NewId;
  if (NewId == HoveredHotspotId) return !NewId.IsEmpty();
  HoveredHotspotId = NewId;
  if (Idx != INDEX_NONE && !bReducedMotion &&
      (NowS - LastHoverPulseS) >= static_cast<double>(S08DioramaHotspotsSpec::HoverThrottleS)) {
    LastHoverPulseS = NowS;
    for (const FString& LightId : Set.Hotspots[Idx].PulseLightIds) {
      LightPulseFn(LightId, S08DioramaHotspotsSpec::HoverLightBoostMul, S08DioramaHotspotsSpec::HoverPulseDurationS,
                   false);
    }
  }
  return !NewId.IsEmpty();
}

bool FS08DioramaHotspotsRuntime::UpdateHoverRay(const FVector& RayOrigin, const FVector& RayDir, double NowS,
                                                bool bReducedMotion, FLightPulseFn LightPulseFn,
                                                FString* OutHoveredId) {
  if (Status != TEXT("ok") || Set.Hotspots.IsEmpty()) {
    HoveredHotspotId.Reset();
    if (OutHoveredId) OutHoveredId->Reset();
    return false;
  }
  const int32 Idx = S08DioramaHotspots::HitTestRay(Set, RayOrigin, RayDir, EffectiveFrameHalf);
  const FString NewId = Idx != INDEX_NONE ? Set.Hotspots[Idx].Id : FString();
  if (OutHoveredId) *OutHoveredId = NewId;
  if (NewId == HoveredHotspotId) return !NewId.IsEmpty();
  HoveredHotspotId = NewId;
  if (Idx != INDEX_NONE && !bReducedMotion &&
      (NowS - LastHoverPulseS) >= static_cast<double>(S08DioramaHotspotsSpec::HoverThrottleS)) {
    LastHoverPulseS = NowS;
    for (const FString& LightId : Set.Hotspots[Idx].PulseLightIds) {
      LightPulseFn(LightId, S08DioramaHotspotsSpec::HoverLightBoostMul, S08DioramaHotspotsSpec::HoverPulseDurationS,
                   false);
    }
  }
  return !NewId.IsEmpty();
}

void FS08DioramaHotspotsRuntime::ClearHover() { HoveredHotspotId.Reset(); }

void FS08DioramaHotspotsRuntime::NotifyCombatImpact(AActor& Owner, USceneComponent* Root, const FVector& ImpactWorldLoc,
                                                    int32 Damage, bool bLethal, double NowS, bool bReducedMotion,
                                                    FLightPulseFn LightPulseFn,
                                                    TArray<FS08DioramaSfxEvent>& OutImmediateSfx) {
  if (Status != TEXT("ok") || Set.Hotspots.IsEmpty()) return;
  TArray<FS08DioramaCombatReaction> Reactions;
  if (S08DioramaHotspots::EvaluateCombatImpact(Set, ImpactWorldLoc, Damage, bLethal, bReducedMotion, Reactions) <= 0) {
    return;
  }
  for (const FS08DioramaCombatReaction& R : Reactions) {
    if (R.DelayS > 0.0f) {
      FPendingAction Act;
      Act.Kind = EPendingKind::CombatReaction;
      Act.DueTimeS = NowS + static_cast<double>(R.DelayS);
      Act.Combat = R;
      Act.Combat.DelayS = 0.0f;
      PendingActions.Add(MoveTemp(Act));
    } else {
      if (ActiveBurstCount() < S08DioramaHotspotsSpec::MaxConcurrentBursts) {
        SpawnBurst(Owner, Root, R.HotspotId, R.BurstSystem, R.BurstLoc, R.BurstScale, R.BurstColor, R.BurstDurationS,
                   /*bBenchFrozen=*/false, /*SeedOffset=*/0);
      }
      for (const FS08DioramaLightPulseEvent& P : R.LightPulses) {
        LightPulseFn(P.LightId, P.BoostMul, P.DurationS, false);
      }
      if (!R.SfxBankId.IsEmpty()) {
        OutImmediateSfx.Add({R.SfxBankId, R.SfxGainMul, 0.0f});
      }
    }
  }
}

int32 FS08DioramaHotspotsRuntime::TriggerBenchHotspots(AActor& Owner, USceneComponent* Root, const FString& Filter,
                                                       FLightPulseFn LightPulseFn) {
  ClearActiveBursts();
  if (Status != TEXT("ok") || Set.Hotspots.IsEmpty()) {
    const FString Line = FString::Printf(TEXT("DIORAMA bench-hotspot map=%s spawned=0 ids=-"),
                                         LoadedSlug.IsEmpty() ? TEXT("-") : *LoadedSlug);
    FS08Trace::Write(Line);
    UE_LOG(LogTemp, Display, TEXT("%s"), *Line);
    return 0;
  }
  const FString Trimmed = Filter.TrimStartAndEnd();
  const bool bComboMode = Trimmed.Equals(TEXT("combo"), ESearchCase::IgnoreCase);
  const bool bAll = bComboMode || Trimmed.Equals(TEXT("all"), ESearchCase::IgnoreCase);
  TArray<FString> WantedIds;
  if (!bAll) Trimmed.ParseIntoArray(WantedIds, TEXT(","), true);

  TArray<FString> SpawnedIds;
  for (const FS08DioramaHotspotSpec& H : Set.Hotspots) {
    if (SpawnedIds.Num() >= S08DioramaHotspotsSpec::MaxConcurrentBursts) break;
    if (!bAll && !WantedIds.Contains(H.Id)) continue;
    const FString BurstSys =
        (bComboMode && !H.Combo.BurstSystem.IsEmpty()) ? H.Combo.BurstSystem : H.BurstSystem;
    const float BurstScale =
        bComboMode ? (H.Combo.BurstScale > 0.0f ? H.Combo.BurstScale
                                                : S08DioramaHotspotsSpec::DefaultComboScale * H.BurstScale)
                   : H.BurstScale;
    const int32 Seed = static_cast<int32>(FCrc::StrCrc32(*(bComboMode ? (H.Id + TEXT("_combo")) : H.Id)));
    SpawnBurst(Owner, Root, H.Id, BurstSys, H.Loc, BurstScale, H.BurstColor, H.BurstDurationS,
               /*bBenchFrozen=*/true, Seed);
    const TArray<FString>& Lights =
        (bComboMode && H.Combo.PulseLightIds.Num() > 0) ? H.Combo.PulseLightIds : H.PulseLightIds;
    const float BoostMul = bComboMode ? S08DioramaHotspotsSpec::ComboLightBoostMul
                                      : S08DioramaHotspotsSpec::BenchLightBoostMul;
    for (const FString& LightId : Lights) {
      LightPulseFn(LightId, BoostMul, S08DioramaHotspotsSpec::LightPulseDurationS, /*bStaticBenchPeak=*/true);
    }
    SpawnedIds.Add(H.Id);
  }
  const FString Line = FString::Printf(
      TEXT("DIORAMA bench-hotspot map=%s mode=%s spawned=%d ids=%s"), LoadedSlug.IsEmpty() ? TEXT("-") : *LoadedSlug,
      bComboMode ? TEXT("combo") : TEXT("primary"), SpawnedIds.Num(),
      SpawnedIds.Num() ? *FString::Join(SpawnedIds, TEXT(",")) : TEXT("-"));
  FS08Trace::Write(Line);
  UE_LOG(LogTemp, Display, TEXT("%s"), *Line);
  return SpawnedIds.Num();
}

void FS08DioramaHotspotsRuntime::Tick(AActor& Owner, USceneComponent* Root, float DeltaSeconds, double NowS,
                                      bool bReducedMotion, FLightPulseFn LightPulseFn,
                                      TArray<FS08DioramaSfxEvent>& OutDueSfx) {
  // 1) Advance & clean up live Niagara bursts (frozen -Bench bursts stay frozen until cleared).
  for (int32 I = ActiveBursts.Num() - 1; I >= 0; --I) {
    FActiveBurst& B = ActiveBursts[I];
    UNiagaraComponent* C = B.Component.Get();
    if (!C) {
      ActiveBursts.RemoveAtSwap(I);
      continue;
    }
    if (B.bFrozenBench) continue;
    B.AgeS += DeltaSeconds;
    if (!B.bDeactivated && B.AgeS >= S08DioramaHotspotsSpec::LoopDeactivateS) {
      C->Deactivate();
      B.bDeactivated = true;
    }
    if (B.AgeS >= B.DurationS) {
      C->DeactivateImmediate();
      C->DestroyComponent();
      ActiveBursts.RemoveAtSwap(I);
    }
  }
  // 2) Fire due delayed actions (secondary combo SFX, chain hotspot reactions, lethal combat reactions).
  for (int32 I = 0; I < PendingActions.Num();) {
    if (PendingActions[I].DueTimeS > NowS) {
      ++I;
      continue;
    }
    const FPendingAction Act = PendingActions[I];
    PendingActions.RemoveAt(I);
    switch (Act.Kind) {
      case EPendingKind::Sfx:
        if (!Act.Sfx.BankId.IsEmpty()) OutDueSfx.Add(Act.Sfx);
        break;
      case EPendingKind::Chain: {
        FS08DioramaClickResult ChainRes;
        if (S08DioramaHotspots::EvaluateChainTarget(Set, Act.ChainHotspotId, bReducedMotion, ChainRes)) {
          if (ActiveBurstCount() < S08DioramaHotspotsSpec::MaxConcurrentBursts) {
            SpawnBurst(Owner, Root, ChainRes.HotspotId, ChainRes.BurstSystem, ChainRes.BurstLoc, ChainRes.BurstScale,
                       ChainRes.BurstColor, ChainRes.BurstDurationS, /*bBenchFrozen=*/false, /*SeedOffset=*/0);
          }
          for (const FS08DioramaLightPulseEvent& P : ChainRes.LightPulses) {
            LightPulseFn(P.LightId, P.BoostMul, P.DurationS, false);
          }
          for (const FS08DioramaSfxEvent& S : ChainRes.SfxEvents) {
            if (!S.BankId.IsEmpty()) OutDueSfx.Add(S);
          }
        }
        break;
      }
      case EPendingKind::CombatReaction: {
        if (bReducedMotion) break;
        const FS08DioramaCombatReaction& R = Act.Combat;
        if (ActiveBurstCount() < S08DioramaHotspotsSpec::MaxConcurrentBursts) {
          SpawnBurst(Owner, Root, R.HotspotId, R.BurstSystem, R.BurstLoc, R.BurstScale, R.BurstColor, R.BurstDurationS,
                     /*bBenchFrozen=*/false, /*SeedOffset=*/0);
        }
        for (const FS08DioramaLightPulseEvent& P : R.LightPulses) {
          LightPulseFn(P.LightId, P.BoostMul, P.DurationS, false);
        }
        if (!R.SfxBankId.IsEmpty()) {
          OutDueSfx.Add({R.SfxBankId, R.SfxGainMul, 0.0f});
        }
        break;
      }
    }
  }
}
