// 29-Map Dynamic Weather System implementation — see S08Weather.h.
#include "S08Weather.h"

#include "Components/DirectionalLightComponent.h"
#include "Components/ExponentialHeightFogComponent.h"
#include "Components/SceneComponent.h"
#include "Components/SkyLightComponent.h"
#include "Dom/JsonObject.h"
#include "Dom/JsonValue.h"
#include "Engine/DirectionalLight.h"
#include "Engine/ExponentialHeightFog.h"
#include "Engine/SkyLight.h"
#include "GameFramework/Actor.h"
#include "HAL/PlatformProperties.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Misc/CommandLine.h"
#include "Misc/Crc.h"
#include "Misc/FileHelper.h"
#include "Misc/PackageName.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "NiagaraComponent.h"
#include "NiagaraEmitterInstance.h"
#include "NiagaraParameterStore.h"
#include "NiagaraSystem.h"
#include "NiagaraSystemInstance.h"
#include "NiagaraSystemInstanceController.h"
#include "NiagaraTypes.h"
#include "S08BoardArt.h"
#include "S08ConceptPaste.h"
#include "S08Contracts.h"
#include "S08DioramaHotspots.h"
#include "S08TraceLog.h"
#include "UObject/UObjectGlobals.h"

namespace S08WeatherPrivate {

bool ReadFinite(const TSharedPtr<FJsonValue>& V, double& Out) {
  if (!V.IsValid() || V->Type != EJson::Number) return false;
  Out = V->AsNumber();
  return FMath::IsFinite(Out);
}

bool ReadOptFloat(const TSharedPtr<FJsonObject>& Obj, const TCHAR* Field, float& Out, float MinV, float MaxV,
                  TArray<FString>& Errors, const FString& Ctx) {
  if (!Obj.IsValid() || !Obj->HasField(Field)) return true;
  const TSharedPtr<FJsonValue> V = Obj->TryGetField(Field);
  if (!V.IsValid() || V->Type == EJson::Null) return true;
  double N = 0.0;
  if (!ReadFinite(V, N) || N < MinV || N > MaxV) {
    Errors.Add(FString::Printf(TEXT("%s.%s must be in [%g, %g]"), *Ctx, Field, MinV, MaxV));
    return false;
  }
  Out = static_cast<float>(N);
  return true;
}

bool ReadOptBool(const TSharedPtr<FJsonObject>& Obj, const TCHAR* Field, bool& Out, TArray<FString>& Errors,
                 const FString& Ctx) {
  if (!Obj.IsValid() || !Obj->HasField(Field)) return true;
  const TSharedPtr<FJsonValue> V = Obj->TryGetField(Field);
  if (!V.IsValid() || V->Type != EJson::Boolean) {
    Errors.Add(FString::Printf(TEXT("%s.%s must be a boolean"), *Ctx, Field));
    return false;
  }
  Out = V->AsBool();
  return true;
}

bool ParseHexColor(const FString& HexText, FLinearColor& Out) {
  FString H = HexText.TrimStartAndEnd();
  if (!H.RemoveFromStart(TEXT("#")) || (H.Len() != 6 && H.Len() != 8)) return false;
  for (const TCHAR C : H) {
    if (!FChar::IsHexDigit(C)) return false;
  }
  const FColor Srgb = FColor::FromHex(H);
  Out = FLinearColor::FromSRGBColor(Srgb);
  Out.A = H.Len() == 8 ? (static_cast<float>(Srgb.A) / 255.0f) : 1.0f;
  return true;
}

bool ReadOptColor(const TSharedPtr<FJsonObject>& Obj, const TCHAR* Field, FLinearColor& Out, bool* bOutPresent = nullptr) {
  if (bOutPresent) *bOutPresent = false;
  if (!Obj.IsValid() || !Obj->HasField(Field)) return true;
  const TSharedPtr<FJsonValue> V = Obj->TryGetField(Field);
  if (!V.IsValid() || V->Type == EJson::Null) return true;
  if (V->Type == EJson::String) {
    if (!ParseHexColor(V->AsString(), Out)) return false;
    if (bOutPresent) *bOutPresent = true;
    return true;
  }
  const TArray<TSharedPtr<FJsonValue>>* Arr = nullptr;
  if (!Obj->TryGetArrayField(Field, Arr) || !Arr || (Arr->Num() != 3 && Arr->Num() != 4)) return false;
  double C[4] = {1.0, 1.0, 1.0, 1.0};
  for (int32 I = 0; I < Arr->Num(); ++I) {
    if (!ReadFinite((*Arr)[I], C[I])) return false;
  }
  Out = FLinearColor(static_cast<float>(C[0]), static_cast<float>(C[1]), static_cast<float>(C[2]),
                     static_cast<float>(C[3]));
  if (bOutPresent) *bOutPresent = true;
  return true;
}

bool ReadOptVec3(const TSharedPtr<FJsonObject>& Obj, const TCHAR* Field, FVector& Out, bool* bOutPresent = nullptr) {
  if (bOutPresent) *bOutPresent = false;
  if (!Obj.IsValid() || !Obj->HasField(Field)) return true;
  const TArray<TSharedPtr<FJsonValue>>* Arr = nullptr;
  if (!Obj->TryGetArrayField(Field, Arr) || !Arr || Arr->Num() != 3) return false;
  double X = 0.0, Y = 0.0, Z = 0.0;
  if (!ReadFinite((*Arr)[0], X) || !ReadFinite((*Arr)[1], Y) || !ReadFinite((*Arr)[2], Z)) return false;
  Out = FVector(X, Y, Z);
  if (bOutPresent) *bOutPresent = true;
  return true;
}

bool ReadOptVec2(const TSharedPtr<FJsonObject>& Obj, const TCHAR* Field, FVector2D& Out, bool* bOutPresent = nullptr) {
  if (bOutPresent) *bOutPresent = false;
  if (!Obj.IsValid() || !Obj->HasField(Field)) return true;
  const TArray<TSharedPtr<FJsonValue>>* Arr = nullptr;
  if (!Obj->TryGetArrayField(Field, Arr) || !Arr || Arr->Num() < 2) return false;
  double X = 0.0, Y = 0.0;
  if (!ReadFinite((*Arr)[0], X) || !ReadFinite((*Arr)[1], Y)) return false;
  Out = FVector2D(X, Y);
  if (bOutPresent) *bOutPresent = true;
  return true;
}

FString NormalizeEdgeName(const FString& Raw) {
  const FString E = Raw.TrimStartAndEnd().ToLower();
  if (E == TEXT("n") || E == TEXT("north")) return TEXT("north");
  if (E == TEXT("s") || E == TEXT("south")) return TEXT("south");
  if (E == TEXT("e") || E == TEXT("east")) return TEXT("east");
  if (E == TEXT("w") || E == TEXT("west")) return TEXT("west");
  return FString();
}

void ReadStringArray(const TSharedPtr<FJsonObject>& Obj, const TCHAR* Field, TArray<FString>& Out) {
  Out.Reset();
  if (!Obj.IsValid()) return;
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
  return true;
}

FString PackageOf(const FString& Path) {
  int32 Dot = INDEX_NONE;
  return Path.FindChar(TEXT('.'), Dot) ? Path.Left(Dot) : Path;
}

FString ObjectPathOf(const FString& Path) {
  int32 Dot = INDEX_NONE;
  return Path.FindChar(TEXT('.'), Dot) ? Path : Path + TEXT(".") + FPackageName::GetShortName(Path);
}

FString SafeCompName(const FString& Id) {
  FString Out;
  Out.Reserve(Id.Len());
  for (const TCHAR C : Id) {
    Out.AppendChar(FChar::IsAlnum(C) ? C : TEXT('_'));
  }
  return Out.IsEmpty() ? FString(TEXT("Weather")) : Out;
}

bool IsRainSystem(const FString& SystemPath) {
  return SystemPath.Contains(TEXT("Rain"), ESearchCase::IgnoreCase);
}

bool IsSnowSystem(const FString& SystemPath) {
  return SystemPath.Contains(TEXT("Snow"), ESearchCase::IgnoreCase) ||
         SystemPath.Contains(TEXT("Blizzard"), ESearchCase::IgnoreCase);
}

bool IsFogSystem(const FString& SystemPath) {
  return SystemPath.Contains(TEXT("Fog"), ESearchCase::IgnoreCase) ||
         SystemPath.Contains(TEXT("Mist"), ESearchCase::IgnoreCase) ||
         SystemPath.Contains(TEXT("AuroraVeil"), ESearchCase::IgnoreCase);
}

bool IsWindDebrisSystem(const FString& SystemPath) {
  return SystemPath.Contains(TEXT("WindDebris"), ESearchCase::IgnoreCase) ||
         SystemPath.Contains(TEXT("WindWisps"), ESearchCase::IgnoreCase);
}

float DefaultSpawnRateForSystem(const FString& SystemPath) {
  // Matches Round-2 authored rates in tools/art/diorama/ue_build_weather_vfx.py (FACE_CAMERA + widened sprites).
  if (SystemPath.Contains(TEXT("RainHeavy"), ESearchCase::IgnoreCase)) return 240.0f;
  if (SystemPath.Contains(TEXT("RainLight"), ESearchCase::IgnoreCase)) return 125.0f;
  if (SystemPath.Contains(TEXT("RainRipples"), ESearchCase::IgnoreCase)) return 48.0f;
  if (SystemPath.Contains(TEXT("Blizzard"), ESearchCase::IgnoreCase)) return 145.0f;
  if (SystemPath.Contains(TEXT("SnowGentle"), ESearchCase::IgnoreCase)) return 52.0f;
  if (SystemPath.Contains(TEXT("FogDrifts"), ESearchCase::IgnoreCase)) return 12.0f;
  if (SystemPath.Contains(TEXT("AuroraVeil"), ESearchCase::IgnoreCase)) return 9.5f;
  if (SystemPath.Contains(TEXT("WindWisps"), ESearchCase::IgnoreCase)) return 26.0f;
  if (SystemPath.Contains(TEXT("WindDebris"), ESearchCase::IgnoreCase)) return 22.0f;
  if (SystemPath.Contains(TEXT("IonCrackles"), ESearchCase::IgnoreCase)) return 28.0f;
  if (SystemPath.Contains(TEXT("IonArc"), ESearchCase::IgnoreCase) ||
      SystemPath.Contains(TEXT("LightningArc"), ESearchCase::IgnoreCase)) {
    return 26.0f;
  }
  return 22.0f;
}

float DefaultZForSystem(const FString& SystemPath) {
  if (SystemPath.Contains(TEXT("RainRipples"), ESearchCase::IgnoreCase)) return 6.0f;
  if (IsFogSystem(SystemPath)) return 72.0f;
  if (IsWindDebrisSystem(SystemPath) || SystemPath.Contains(TEXT("IonCrackles"), ESearchCase::IgnoreCase) ||
      SystemPath.Contains(TEXT("ArcaneSparks"), ESearchCase::IgnoreCase)) {
    return 100.0f;
  }
  if (SystemPath.Contains(TEXT("Rain"), ESearchCase::IgnoreCase) ||
      SystemPath.Contains(TEXT("Snow"), ESearchCase::IgnoreCase) ||
      SystemPath.Contains(TEXT("Blizzard"), ESearchCase::IgnoreCase)) {
    return 265.0f;
  }
  return 95.0f;
}

int32 LiveParticlesOfComponent(const UNiagaraComponent& Comp) {
  int32 Count = 0;
  FNiagaraSystemInstanceControllerConstPtr Ctrl = Comp.GetSystemInstanceController();
  if (!Ctrl.IsValid()) return 0;
  if (const FNiagaraSystemInstance* Instance = Ctrl->GetSystemInstance_Unsafe()) {
    for (const FNiagaraEmitterInstanceRef& Emitter : Instance->GetEmitters()) {
      Count += Emitter->GetNumParticles();
    }
  }
  return Count;
}

FLinearColor LerpColor(const FLinearColor& A, const FLinearColor& B, float T) {
  return FLinearColor(FMath::Lerp(A.R, B.R, T), FMath::Lerp(A.G, B.G, T), FMath::Lerp(A.B, B.B, T),
                      FMath::Lerp(A.A, B.A, T));
}

void ReadSpotsArray(const TSharedPtr<FJsonObject>& Obj, const TCHAR* Field, TArray<FS08WeatherAudioSpot>& Out) {
  Out.Reset();
  if (!Obj.IsValid()) return;
  const TArray<TSharedPtr<FJsonValue>>* Arr = nullptr;
  if (!Obj->TryGetArrayField(Field, Arr) || !Arr) return;
  for (const TSharedPtr<FJsonValue>& V : *Arr) {
    if (!V.IsValid()) continue;
    if (V->Type == EJson::String) {
      const FString S = V->AsString().TrimStartAndEnd();
      if (!S.IsEmpty()) {
        FS08WeatherAudioSpot Spot;
        Spot.BankId = S;
        Out.Add(MoveTemp(Spot));
      }
    } else if (V->Type == EJson::Object) {
      const TSharedPtr<FJsonObject> SObj = V->AsObject();
      FS08WeatherAudioSpot Spot;
      if (SObj->TryGetStringField(TEXT("bankId"), Spot.BankId) && !Spot.BankId.TrimStartAndEnd().IsEmpty()) {
        Spot.BankId = Spot.BankId.TrimStartAndEnd();
        double D = 0.0;
        if (SObj->TryGetNumberField(TEXT("minS"), D) && FMath::IsFinite(D)) Spot.MinS = static_cast<float>(D);
        if (SObj->TryGetNumberField(TEXT("maxS"), D) && FMath::IsFinite(D)) Spot.MaxS = static_cast<float>(D);
        if (SObj->TryGetNumberField(TEXT("gainMul"), D) && FMath::IsFinite(D)) Spot.GainMul = static_cast<float>(D);
        Out.Add(MoveTemp(Spot));
      }
    }
  }
}

float YawFromFacing(const FString& Facing) {
  const FString F = Facing.TrimStartAndEnd().ToUpper();
  if (F == TEXT("N")) return 0.0f;
  if (F == TEXT("E")) return 90.0f;
  if (F == TEXT("S")) return 180.0f;
  if (F == TEXT("W")) return -90.0f;
  return 0.0f;
}

bool ParsePresetFields(const TSharedPtr<FJsonObject>& Obj, const FString& Ctx, FS08WeatherPresetSpec& Out,
                       TArray<FString>& OutErrors) {
  if (!Obj.IsValid()) return false;
  const int32 ErrorsBefore = OutErrors.Num();
  Obj->TryGetStringField(TEXT("labelRu"), Out.LabelRu);
  Obj->TryGetStringField(TEXT("labelEn"), Out.LabelEn);
  Obj->TryGetStringField(TEXT("subtitleRu"), Out.SubtitleRu);
  Obj->TryGetStringField(TEXT("subtitleEn"), Out.SubtitleEn);
  ReadOptFloat(Obj, TEXT("blendS"), Out.BlendS, 0.1f, 30.0f, OutErrors, Ctx);
  ReadOptBool(Obj, TEXT("isPrecipitation"), Out.bIsPrecipitation, OutErrors, Ctx);

  const TArray<TSharedPtr<FJsonValue>>* VfxArr = nullptr;
  if (Obj->TryGetArrayField(TEXT("vfx"), VfxArr) && VfxArr) {
    Out.Vfx.Reset();
    for (int32 I = 0; I < VfxArr->Num(); ++I) {
      const FString LayerCtx = FString::Printf(TEXT("%s.vfx[%d]"), *Ctx, I);
      const TSharedPtr<FJsonObject>* LayerObj = nullptr;
      if (!(*VfxArr)[I].IsValid() || !(*VfxArr)[I]->TryGetObject(LayerObj) || !LayerObj || !LayerObj->IsValid()) {
        OutErrors.Add(LayerCtx + TEXT(" must be an object"));
        continue;
      }
      const TSharedPtr<FJsonObject>& L = *LayerObj;
      FS08WeatherVfxLayer Layer;
      if (!L->TryGetStringField(TEXT("system"), Layer.System) || !IsAssetPath(Layer.System)) {
        OutErrors.Add(FString::Printf(TEXT("%s.system '%s' invalid asset path"), *LayerCtx, *Layer.System));
        continue;
      }
      FString FallbackSys;
      if (L->TryGetStringField(TEXT("reducedMotionFallbackSystem"), FallbackSys) &&
          !FallbackSys.TrimStartAndEnd().IsEmpty()) {
        if (IsAssetPath(FallbackSys.TrimStartAndEnd())) Layer.ReducedMotionFallbackSystem = FallbackSys.TrimStartAndEnd();
        else OutErrors.Add(FString::Printf(TEXT("%s.reducedMotionFallbackSystem '%s' invalid"), *LayerCtx, *FallbackSys));
      }
      FString ZoneStr;
      if (L->TryGetStringField(TEXT("zone"), ZoneStr) && !ZoneStr.IsEmpty()) {
        if (!S08WeatherVfxZoneFromName(ZoneStr, Layer.Zone)) {
          OutErrors.Add(FString::Printf(TEXT("%s.zone '%s' unknown"), *LayerCtx, *ZoneStr));
        }
      }
      ReadOptFloat(L, TEXT("canopyAlphaMax"), Layer.CanopyAlphaMax, 0.0f, 1.0f, OutErrors, LayerCtx);
      Layer.CanopyAlphaMax = FMath::Min(Layer.CanopyAlphaMax, S08WeatherSpec::MaxCanopyAlphaHard);
      ReadOptFloat(L, TEXT("canopyRateRatio"), Layer.CanopyRateRatio, 0.0f, 1.0f, OutErrors, LayerCtx);
      ReadOptFloat(L, TEXT("canopySpawnShare"), Layer.CanopyRateRatio, 0.0f, 1.0f, OutErrors, LayerCtx);
      ReadOptFloat(L, TEXT("spawnRate"), Layer.SpawnRate, 0.0f, 500.0f, OutErrors, LayerCtx);
      ReadOptFloat(L, TEXT("spawnRateMul"), Layer.SpawnRateMul, 0.0f, 4.0f, OutErrors, LayerCtx);
      ReadOptFloat(L, TEXT("alpha"), Layer.Alpha, 0.0f, 1.0f, OutErrors, LayerCtx);
      ReadOptFloat(L, TEXT("perimeterAlpha"), Layer.Alpha, 0.0f, 1.0f, OutErrors, LayerCtx);
      ReadOptFloat(L, TEXT("scale"), Layer.Scale, 0.05f, 10.0f, OutErrors, LayerCtx);
      ReadOptFloat(L, TEXT("reducedMotionMul"), Layer.ReducedMotionMul, 0.0f, 1.0f, OutErrors, LayerCtx);
      ReadOptFloat(L, TEXT("reducedMotionSpawnMul"), Layer.ReducedMotionMul, 0.0f, 1.0f, OutErrors, LayerCtx);
      ReadOptBool(L, TEXT("undergroundSafe"), Layer.bUndergroundSafe, OutErrors, LayerCtx);
      ReadOptBool(L, TEXT("bUndergroundSafe"), Layer.bUndergroundSafe, OutErrors, LayerCtx);
      ReadOptBool(L, TEXT("indoorWindowSafe"), Layer.bIndoorWindowSafe, OutErrors, LayerCtx);
      ReadOptBool(L, TEXT("bIndoorWindowSafe"), Layer.bIndoorWindowSafe, OutErrors, LayerCtx);
      if (L->HasField(TEXT("color")) && !ReadOptColor(L, TEXT("color"), Layer.Color, &Layer.bHasColor)) {
        OutErrors.Add(LayerCtx + TEXT(".color must be [r,g,b(,a)] or #RRGGBB"));
      }
      if (L->HasField(TEXT("windVec")) && !ReadOptVec3(L, TEXT("windVec"), Layer.WindVec, &Layer.bHasWindVec)) {
        OutErrors.Add(LayerCtx + TEXT(".windVec must be [x,y,z]"));
      }
      Out.Vfx.Add(MoveTemp(Layer));
    }
  }

  const TSharedPtr<FJsonObject>* CpObj = nullptr;
  if (Obj->TryGetObjectField(TEXT("conceptPaste"), CpObj) && CpObj && CpObj->IsValid()) {
    const FString CpCtx = Ctx + TEXT(".conceptPaste");
    const TSharedPtr<FJsonObject>& C = *CpObj;
    if (C->HasField(TEXT("tint")) && !ReadOptColor(C, TEXT("tint"), Out.ConceptPaste.Tint)) {
      OutErrors.Add(CpCtx + TEXT(".tint must be [r,g,b] or #RRGGBB"));
    }
    ReadOptFloat(C, TEXT("wetness"), Out.ConceptPaste.Wetness, 0.0f, 1.0f, OutErrors, CpCtx);
    ReadOptFloat(C, TEXT("windMul"), Out.ConceptPaste.WindMul, 0.0f, 4.0f, OutErrors, CpCtx);
    ReadOptFloat(C, TEXT("mistAdd"), Out.ConceptPaste.MistAdd, 0.0f, S08WeatherSpec::MaxMistOpacity, OutErrors, CpCtx);
    ReadOptFloat(C, TEXT("mistPanMul"), Out.ConceptPaste.MistPanMul, 0.0f, 4.0f, OutErrors, CpCtx);
    if (C->HasField(TEXT("mistColor")) &&
        !ReadOptColor(C, TEXT("mistColor"), Out.ConceptPaste.MistColor, &Out.ConceptPaste.bHasMistColor)) {
      OutErrors.Add(CpCtx + TEXT(".mistColor must be [r,g,b] or #RRGGBB"));
    }
    if (C->HasField(TEXT("mistTint")) &&
        !ReadOptColor(C, TEXT("mistTint"), Out.ConceptPaste.MistColor, &Out.ConceptPaste.bHasMistColor)) {
      OutErrors.Add(CpCtx + TEXT(".mistTint must be [r,g,b] or #RRGGBB"));
    }
  }

  const TSharedPtr<FJsonObject>* LightObj = nullptr;
  if (Obj->TryGetObjectField(TEXT("lighting"), LightObj) && LightObj && LightObj->IsValid()) {
    const FString LCtx = Ctx + TEXT(".lighting");
    const TSharedPtr<FJsonObject>& L = *LightObj;
    ReadOptFloat(L, TEXT("dirIntensityMul"), Out.Lighting.DirIntensityMul, 0.3f, 1.5f, OutErrors, LCtx);
    if (L->HasField(TEXT("dirTint")) && !ReadOptColor(L, TEXT("dirTint"), Out.Lighting.DirTint)) {
      OutErrors.Add(LCtx + TEXT(".dirTint must be [r,g,b] or #RRGGBB"));
    }
    ReadOptFloat(L, TEXT("skyIntensityMul"), Out.Lighting.SkyIntensityMul, 0.3f, 1.6f, OutErrors, LCtx);
    if (L->HasField(TEXT("skyTint")) && !ReadOptColor(L, TEXT("skyTint"), Out.Lighting.SkyTint)) {
      OutErrors.Add(LCtx + TEXT(".skyTint must be [r,g,b] or #RRGGBB"));
    }
    ReadOptFloat(L, TEXT("fogDensityMul"), Out.Lighting.FogDensityMul, 0.0f, 5.0f, OutErrors, LCtx);
    ReadOptFloat(L, TEXT("fogDensityAdd"), Out.Lighting.FogDensityAdd, 0.0f, 0.05f, OutErrors, LCtx);
    if (L->HasField(TEXT("fogColor")) &&
        !ReadOptColor(L, TEXT("fogColor"), Out.Lighting.FogColor, &Out.Lighting.bHasFogColor)) {
      OutErrors.Add(LCtx + TEXT(".fogColor must be [r,g,b] or #RRGGBB"));
    }
    if (L->HasField(TEXT("fogTint")) &&
        !ReadOptColor(L, TEXT("fogTint"), Out.Lighting.FogColor, &Out.Lighting.bHasFogColor)) {
      OutErrors.Add(LCtx + TEXT(".fogTint must be [r,g,b] or #RRGGBB"));
    }
    ReadOptFloat(L, TEXT("fogStartDistanceUU"), Out.Lighting.FogStartDistanceUU, 0.0f, 20000.0f, OutErrors, LCtx);
    ReadOptFloat(L, TEXT("fogStartDistanceMinUU"), Out.Lighting.FogStartDistanceUU, 0.0f, 20000.0f, OutErrors, LCtx);
    Out.Lighting.FogStartDistanceUU = FMath::Max(Out.Lighting.FogStartDistanceUU, S08WeatherSpec::MinFogStartDistanceUU);
    ReadOptFloat(L, TEXT("lanternFlickerMul"), Out.Lighting.LanternFlickerMul, 0.5f, 2.5f, OutErrors, LCtx);
    ReadOptFloat(L, TEXT("mapNightEvAdd"), Out.Lighting.MapNightEvAdd, -0.20f, 0.35f, OutErrors, LCtx);
    ReadOptFloat(L, TEXT("mapNightEVDelta"), Out.Lighting.MapNightEvAdd, -0.20f, 0.35f, OutErrors, LCtx);
    ReadOptFloat(L, TEXT("mapNightTintBlend"), Out.Lighting.MapNightTintBlend, 0.0f, 1.0f, OutErrors, LCtx);
    if (L->HasField(TEXT("mapTint")) && !ReadOptColor(L, TEXT("mapTint"), Out.Lighting.MapTint)) {
      OutErrors.Add(LCtx + TEXT(".mapTint must be [r,g,b] or #RRGGBB"));
    }
    if (L->HasField(TEXT("mapNightTint")) && !ReadOptColor(L, TEXT("mapNightTint"), Out.Lighting.MapTint)) {
      OutErrors.Add(LCtx + TEXT(".mapNightTint must be [r,g,b] or #RRGGBB"));
    }
  }

  const TSharedPtr<FJsonObject>* BoltObj = nullptr;
  if (Obj->TryGetObjectField(TEXT("lightning"), BoltObj) && BoltObj && BoltObj->IsValid()) {
    const FString BCtx = Ctx + TEXT(".lightning");
    const TSharedPtr<FJsonObject>& B = *BoltObj;
    ReadOptBool(B, TEXT("enabled"), Out.Lightning.bEnabled, OutErrors, BCtx);
    ReadOptFloat(B, TEXT("minIntervalS"), Out.Lightning.MinIntervalS, S08WeatherSpec::MinLightningIntervalS, 300.0f,
                 OutErrors, BCtx);
    ReadOptFloat(B, TEXT("maxIntervalS"), Out.Lightning.MaxIntervalS, S08WeatherSpec::MinLightningIntervalS, 600.0f,
                 OutErrors, BCtx);
    Out.Lightning.MaxIntervalS = FMath::Max(Out.Lightning.MaxIntervalS, Out.Lightning.MinIntervalS);
    ReadOptFloat(B, TEXT("flashPeak"), Out.Lightning.FlashPeak, 0.0f, S08WeatherSpec::MaxFlashPeak, OutErrors, BCtx);
    ReadOptFloat(B, TEXT("flashDurationS"), Out.Lightning.FlashDurationS, 0.0f, S08WeatherSpec::MaxFlashDurationS,
                 OutErrors, BCtx);
    ReadOptFloat(B, TEXT("skyPulseMul"), Out.Lightning.SkyPulseMul, 1.0f, S08WeatherSpec::MaxSkyPulseMul, OutErrors,
                 BCtx);
    ReadOptFloat(B, TEXT("arcChance"), Out.Lightning.ArcChance, 0.0f, 1.0f, OutErrors, BCtx);
    ReadOptFloat(B, TEXT("closeThresholdKm"), Out.Lightning.CloseThresholdKm, 0.1f, 2.0f, OutErrors, BCtx);
    const TArray<TSharedPtr<FJsonValue>>* DistArr = nullptr;
    if (B->TryGetArrayField(TEXT("distKmRange"), DistArr) && DistArr && DistArr->Num() == 2) {
      double Lo = 0.15, Hi = 0.95;
      if (ReadFinite((*DistArr)[0], Lo) && ReadFinite((*DistArr)[1], Hi) && Lo > 0.0 && Hi >= Lo) {
        Out.Lightning.DistKmMin = static_cast<float>(Lo);
        Out.Lightning.DistKmMax = static_cast<float>(Hi);
      }
    }
    if (B->HasField(TEXT("arcColor")) &&
        !ReadOptColor(B, TEXT("arcColor"), Out.Lightning.ArcColor, &Out.Lightning.bHasArcColor)) {
      OutErrors.Add(BCtx + TEXT(".arcColor must be [r,g,b(,a)] or #RRGGBB"));
    }
    FString Arc;
    if (B->TryGetStringField(TEXT("arcSystem"), Arc)) {
      const FString Trimmed = Arc.TrimStartAndEnd();
      if (Trimmed.IsEmpty()) {
        Out.Lightning.ArcSystem.Reset();
      } else if (IsAssetPath(Trimmed)) {
        Out.Lightning.ArcSystem = Trimmed;
      } else {
        OutErrors.Add(FString::Printf(TEXT("%s.arcSystem '%s' invalid asset path"), *BCtx, *Arc));
      }
    }
  }

  // Fallback arcColor from any Lightning VFX layer if lightning.arcColor was not explicitly specified.
  if (!Out.Lightning.bHasArcColor) {
    for (const FS08WeatherVfxLayer& L : Out.Vfx) {
      if (L.Zone == ES08WeatherVfxZone::Lightning && L.bHasColor) {
        Out.Lightning.ArcColor = L.Color;
        Out.Lightning.bHasArcColor = true;
        break;
      }
    }
  }

  const TSharedPtr<FJsonObject>* AudObj = nullptr;
  if (Obj->TryGetObjectField(TEXT("audio"), AudObj) && AudObj && AudObj->IsValid()) {
    const FString ACtx = Ctx + TEXT(".audio");
    const TSharedPtr<FJsonObject>& A = *AudObj;
    if (A->HasField(TEXT("beds"))) ReadStringArray(A, TEXT("beds"), Out.Audio.Beds);
    if (A->HasField(TEXT("indoorBeds"))) ReadStringArray(A, TEXT("indoorBeds"), Out.Audio.IndoorBeds);
    if (A->HasField(TEXT("undergroundBeds"))) ReadStringArray(A, TEXT("undergroundBeds"), Out.Audio.UndergroundBeds);
    if (A->HasField(TEXT("spots"))) ReadSpotsArray(A, TEXT("spots"), Out.Audio.Spots);
    FString S;
    if (A->TryGetStringField(TEXT("thunderClose"), S)) {
      Out.Audio.ThunderClose = S.TrimStartAndEnd();
    }
    if (A->TryGetStringField(TEXT("thunderDist"), S)) {
      Out.Audio.ThunderDist = S.TrimStartAndEnd();
    }
    ReadOptFloat(A, TEXT("baseAmbDuckDb"), Out.Audio.BaseAmbDuckDb, -12.0f, 0.0f, OutErrors, ACtx);
  }
  Out.Lightning.bAllowAudioThunder =
      Out.Lightning.bEnabled && (!Out.Audio.ThunderClose.IsEmpty() || !Out.Audio.ThunderDist.IsEmpty());

  return OutErrors.Num() == ErrorsBefore;
}

bool SystemHasUserAlpha(const UNiagaraSystem& System) {
  static const FName NameAlpha(TEXT("User.Alpha"));
  const FNiagaraUserRedirectionParameterStore& Exposed = System.GetExposedParameters();
  for (const FNiagaraVariableWithOffset& V : Exposed.ReadParameterVariables()) {
    if (V.GetName() == NameAlpha && V.GetType() == FNiagaraTypeDefinition::GetFloatDef()) {
      return true;
    }
  }
  return false;
}

/** Applies exposed User.* Niagara parameters safely, matching exact parameter type definitions.
 *  Applies alpha in ONE place only (never squares alpha when both User.Alpha and User.Color are exposed). */
void ApplyWeatherNiagaraParams(UNiagaraComponent& Comp, const UNiagaraSystem& System, float SpawnRate, float Alpha,
                               float Scale, bool bHasColor, const FLinearColor& Color, bool bHasWindVec,
                               const FVector& WindVec, float SphereRadiusOverride = 0.0f,
                               const FVector& BoxExtentOverride = FVector::ZeroVector,
                               TOptional<bool> CachedHasUserAlpha = TOptional<bool>()) {
  const FNiagaraUserRedirectionParameterStore& Exposed = System.GetExposedParameters();
  static const FName NameSpawnRate(TEXT("User.SpawnRate"));
  static const FName NameAlpha(TEXT("User.Alpha"));
  static const FName NameScale(TEXT("User.Scale"));
  static const FName NameColor(TEXT("User.Color"));
  static const FName NameGravity(TEXT("User.Gravity"));
  static const FName NameWindVec(TEXT("User.WindVec"));
  static const FName NameVelocity(TEXT("User.Velocity"));
  static const FName NameSphereRadius(TEXT("User.Sphere Radius"));
  static const FName NameBoxExtent(TEXT("User.BoxExtent"));
  static const FName NameBoxSize(TEXT("User.BoxSize"));

  const bool bHasUserAlpha = CachedHasUserAlpha.IsSet() ? CachedHasUserAlpha.GetValue() : SystemHasUserAlpha(System);

  bool bAppliedScale = false;
  const bool bApplyWind = bHasWindVec && !WindVec.IsNearlyZero(1e-3);
  const bool bApplyBox = BoxExtentOverride.X > 1.0 && BoxExtentOverride.Y > 1.0;
  for (const FNiagaraVariableWithOffset& V : Exposed.ReadParameterVariables()) {
    const FName Name = V.GetName();
    const FNiagaraTypeDefinition& Type = V.GetType();
    if (Name == NameSpawnRate) {
      if (Type == FNiagaraTypeDefinition::GetFloatDef()) {
        Comp.SetVariableFloat(NameSpawnRate, FMath::Max(0.0f, SpawnRate));
      } else if (Type == FNiagaraTypeDefinition::GetIntDef()) {
        Comp.SetVariableInt(NameSpawnRate, FMath::Max(0, FMath::RoundToInt(SpawnRate)));
      }
    } else if (Name == NameAlpha) {
      if (Type == FNiagaraTypeDefinition::GetFloatDef()) {
        Comp.SetVariableFloat(NameAlpha, FMath::Clamp(Alpha, 0.0f, 1.0f));
      }
    } else if (Name == NameScale) {
      if (Type == FNiagaraTypeDefinition::GetFloatDef()) {
        Comp.SetVariableFloat(NameScale, FMath::Max(0.05f, Scale));
        bAppliedScale = true;
      } else if (Type == FNiagaraTypeDefinition::GetVec3Def()) {
        Comp.SetVariableVec3(NameScale, FVector(FMath::Max(0.05f, Scale)));
        bAppliedScale = true;
      }
    } else if (Name == NameColor && bHasColor) {
      FLinearColor EffectiveColor = Color;
      EffectiveColor.A = S08Weather::EffectiveNiagaraColorAlpha(Color.A, Alpha, bHasUserAlpha);
      if (Type == FNiagaraTypeDefinition::GetColorDef()) {
        Comp.SetVariableLinearColor(NameColor, EffectiveColor);
      } else if (Type == FNiagaraTypeDefinition::GetVec4Def()) {
        Comp.SetVariableVec4(NameColor, FVector4(EffectiveColor.R, EffectiveColor.G, EffectiveColor.B, EffectiveColor.A));
      } else if (Type == FNiagaraTypeDefinition::GetVec3Def()) {
        Comp.SetVariableVec3(NameColor, FVector(EffectiveColor.R, EffectiveColor.G, EffectiveColor.B));
      }
    } else if ((Name == NameGravity || Name == NameWindVec || Name == NameVelocity) && bApplyWind) {
      if (Type == FNiagaraTypeDefinition::GetVec3Def() || Type == FNiagaraTypeDefinition::GetPositionDef()) {
        Comp.SetVariableVec3(Name, WindVec);
      }
    } else if (Name == NameBoxExtent && bApplyBox) {
      if (Type == FNiagaraTypeDefinition::GetVec3Def()) {
        Comp.SetVariableVec3(NameBoxExtent, BoxExtentOverride);
      }
    } else if (Name == NameBoxSize && bApplyBox) {
      if (Type == FNiagaraTypeDefinition::GetVec3Def()) {
        Comp.SetVariableVec3(NameBoxSize, BoxExtentOverride * 2.0);
      }
    } else if (Name == NameSphereRadius && SphereRadiusOverride > 1.0f) {
      if (Type == FNiagaraTypeDefinition::GetFloatDef()) {
        Comp.SetVariableFloat(NameSphereRadius, SphereRadiusOverride);
      }
    }
  }
  if (!bAppliedScale && !FMath::IsNearlyEqual(Scale, 1.0f)) {
    Comp.SetRelativeScale3D(FVector(FMath::Max(0.05f, Scale)));
  }
}

}  // namespace S08WeatherPrivate

// ---------------------------------------------------------------------------
// Enum conversions
// ---------------------------------------------------------------------------

const TCHAR* S08WeatherEnclosureName(ES08WeatherEnclosure Enclosure) {
  switch (Enclosure) {
    case ES08WeatherEnclosure::SemiOpen: return TEXT("semi_open");
    case ES08WeatherEnclosure::IndoorWindowed: return TEXT("indoor_windowed");
    case ES08WeatherEnclosure::Underground: return TEXT("underground");
    default: return TEXT("outdoor");
  }
}

bool S08WeatherEnclosureFromName(const FString& Name, ES08WeatherEnclosure& Out) {
  const FString N = Name.TrimStartAndEnd().ToLower();
  if (N == TEXT("outdoor")) { Out = ES08WeatherEnclosure::Outdoor; return true; }
  if (N == TEXT("semi_open")) { Out = ES08WeatherEnclosure::SemiOpen; return true; }
  if (N == TEXT("indoor_windowed")) { Out = ES08WeatherEnclosure::IndoorWindowed; return true; }
  if (N == TEXT("underground")) { Out = ES08WeatherEnclosure::Underground; return true; }
  return false;
}

const TCHAR* S08WeatherVfxZoneName(ES08WeatherVfxZone Zone) {
  switch (Zone) {
    case ES08WeatherVfxZone::PerimeterAndCanopy: return TEXT("perimeter_and_canopy");
    case ES08WeatherVfxZone::Canopy: return TEXT("canopy");
    case ES08WeatherVfxZone::WaterOnly: return TEXT("water_only");
    case ES08WeatherVfxZone::WindowSlots: return TEXT("window_slots");
    case ES08WeatherVfxZone::Lightning: return TEXT("lightning");
    default: return TEXT("perimeter");
  }
}

bool S08WeatherVfxZoneFromName(const FString& Name, ES08WeatherVfxZone& Out) {
  const FString N = Name.TrimStartAndEnd().ToLower();
  if (N == TEXT("perimeter") || N == TEXT("perimeter_only")) { Out = ES08WeatherVfxZone::Perimeter; return true; }
  if (N == TEXT("perimeter_and_canopy")) { Out = ES08WeatherVfxZone::PerimeterAndCanopy; return true; }
  if (N == TEXT("canopy")) { Out = ES08WeatherVfxZone::Canopy; return true; }
  if (N == TEXT("water_only")) { Out = ES08WeatherVfxZone::WaterOnly; return true; }
  if (N == TEXT("window_slots")) { Out = ES08WeatherVfxZone::WindowSlots; return true; }
  if (N == TEXT("lightning") || N == TEXT("lightning_perimeter")) { Out = ES08WeatherVfxZone::Lightning; return true; }
  return false;
}

// ---------------------------------------------------------------------------
// FS08WeatherProfiles JSON loading & lookup
// ---------------------------------------------------------------------------

bool FS08WeatherProfiles::LoadFromString(const FString& JsonText, TArray<FString>& OutErrors) {
  using namespace S08WeatherPrivate;
  *this = FS08WeatherProfiles();
  const int32 ErrorsBefore = OutErrors.Num();
  TSharedPtr<FJsonObject> Root;
  FString Problem;
  if (!FS08Contracts::TryParseJsonObject(JsonText, Root, Problem) || !Root.IsValid()) {
    OutErrors.Add(TEXT("invalid JSON: ") + Problem);
    return false;
  }
  if (!Root->TryGetStringField(TEXT("schema"), Schema) || Schema != S08WeatherSpec::Schema) {
    OutErrors.Add(FString::Printf(TEXT("schema must be '%s' (got '%s')"), S08WeatherSpec::Schema, *Schema));
    return false;
  }

  // 1) presets
  const TSharedPtr<FJsonObject>* PresetsObj = nullptr;
  if (!Root->TryGetObjectField(TEXT("presets"), PresetsObj) || !PresetsObj || !PresetsObj->IsValid() ||
      (*PresetsObj)->Values.IsEmpty()) {
    OutErrors.Add(TEXT("missing or empty 'presets' object"));
    return false;
  }
  for (const TPair<FString, TSharedPtr<FJsonValue>>& Pair : (*PresetsObj)->Values) {
    const FString Id = Pair.Key.TrimStartAndEnd().ToLower();
    const TSharedPtr<FJsonObject>* PObj = nullptr;
    if (!Pair.Value.IsValid() || !Pair.Value->TryGetObject(PObj) || !PObj || !PObj->IsValid()) {
      OutErrors.Add(FString::Printf(TEXT("presets.%s must be an object"), *Id));
      continue;
    }
    FS08WeatherPresetSpec Spec;
    Spec.Id = Id;
    ParsePresetFields(*PObj, TEXT("presets.") + Id, Spec, OutErrors);
    Presets.Add(Id, MoveTemp(Spec));
  }
  if (!Presets.Contains(TEXT("clear"))) {
    OutErrors.Add(TEXT("presets must include 'clear'"));
  }

  // 2) optional anomalies sub-variants
  const TSharedPtr<FJsonObject>* AnomObj = nullptr;
  if (Root->TryGetObjectField(TEXT("anomalies"), AnomObj) && AnomObj && AnomObj->IsValid()) {
    for (const TPair<FString, TSharedPtr<FJsonValue>>& Pair : (*AnomObj)->Values) {
      const FString Id = Pair.Key.TrimStartAndEnd().ToLower();
      const TSharedPtr<FJsonObject>* AObj = nullptr;
      if (!Pair.Value.IsValid() || !Pair.Value->TryGetObject(AObj) || !AObj || !AObj->IsValid()) {
        OutErrors.Add(FString::Printf(TEXT("anomalies.%s must be an object"), *Id));
        continue;
      }
      FS08WeatherPresetSpec Spec;
      if (const FS08WeatherPresetSpec* BaseAnom = Presets.Find(TEXT("anomaly"))) {
        Spec = *BaseAnom;
      }
      Spec.Id = Id;
      ParsePresetFields(*AObj, TEXT("anomalies.") + Id, Spec, OutErrors);
      Anomalies.Add(Id, MoveTemp(Spec));
    }
  }

  // 3) maps
  const TSharedPtr<FJsonObject>* MapsObj = nullptr;
  if (!Root->TryGetObjectField(TEXT("maps"), MapsObj) || !MapsObj || !MapsObj->IsValid() ||
      (*MapsObj)->Values.IsEmpty()) {
    OutErrors.Add(TEXT("missing or empty 'maps' object"));
    return false;
  }
  for (const TPair<FString, TSharedPtr<FJsonValue>>& Pair : (*MapsObj)->Values) {
    const FString Slug = Pair.Key.TrimStartAndEnd().ToLower();
    const FString Ctx = TEXT("maps.") + Slug;
    const TSharedPtr<FJsonObject>* MObj = nullptr;
    if (!Pair.Value.IsValid() || !Pair.Value->TryGetObject(MObj) || !MObj || !MObj->IsValid()) {
      OutErrors.Add(Ctx + TEXT(" must be an object"));
      continue;
    }
    const TSharedPtr<FJsonObject>& M = *MObj;
    FS08WeatherMapSpec Map;
    Map.Slug = Slug;
    M->TryGetStringField(TEXT("profileId"), Map.ProfileId);
    M->TryGetStringField(TEXT("mode"), Map.Mode);
    const TArray<TSharedPtr<FJsonValue>>* FhArr = nullptr;
    if (M->TryGetArrayField(TEXT("frameHalf"), FhArr) && FhArr && FhArr->Num() == 2) {
      double Fx = 469.7, Fy = 312.7;
      if (ReadFinite((*FhArr)[0], Fx) && ReadFinite((*FhArr)[1], Fy) && Fx > 0.0 && Fy > 0.0) {
        Map.FrameHalf = FVector2D(Fx, Fy);
      }
    }
    FString EncStr;
    if (!M->TryGetStringField(TEXT("enclosure"), EncStr) || !S08WeatherEnclosureFromName(EncStr, Map.Enclosure)) {
      OutErrors.Add(FString::Printf(TEXT("%s.enclosure '%s' invalid"), *Ctx, *EncStr));
    }
    Map.bAllowBoardCanopy = S08Weather::IsCanopyPrecipitationAllowed(Map.Enclosure);
    Map.bAllowPrecipitation = Map.Enclosure != ES08WeatherEnclosure::Underground;
    Map.bAllowLightningFlash = Map.Enclosure != ES08WeatherEnclosure::Underground;
    Map.ConceptTintScale = Map.Enclosure == ES08WeatherEnclosure::SemiOpen ? 0.75f
                         : Map.Enclosure == ES08WeatherEnclosure::IndoorWindowed ? 0.55f
                         : Map.Enclosure == ES08WeatherEnclosure::Underground ? 0.65f
                                                                              : 1.0f;
    Map.LightningFlashScale = Map.Enclosure == ES08WeatherEnclosure::SemiOpen ? 0.80f
                            : Map.Enclosure == ES08WeatherEnclosure::IndoorWindowed ? S08WeatherSpec::IndoorFlashScale
                            : Map.Enclosure == ES08WeatherEnclosure::Underground ? 0.0f
                                                                                 : 1.0f;
    ReadOptBool(M, TEXT("allowBoardCanopy"), Map.bAllowBoardCanopy, OutErrors, Ctx);
    ReadOptBool(M, TEXT("allowPrecipitation"), Map.bAllowPrecipitation, OutErrors, Ctx);
    ReadOptBool(M, TEXT("allowLightningFlash"), Map.bAllowLightningFlash, OutErrors, Ctx);
    ReadOptFloat(M, TEXT("conceptTintScale"), Map.ConceptTintScale, 0.0f, 1.5f, OutErrors, Ctx);
    ReadOptFloat(M, TEXT("lightningFlashScale"), Map.LightningFlashScale, 0.0f, 1.0f, OutErrors, Ctx);
    ReadOptBool(M, TEXT("lpfEnabled"), Map.bLpfEnabled, OutErrors, Ctx);
    if (M->HasField(TEXT("debrisColor"))) {
      ReadOptColor(M, TEXT("debrisColor"), Map.DebrisColor, &Map.bHasDebrisColor);
    }
    if (!M->TryGetStringField(TEXT("defaultPreset"), Map.DefaultPreset)) {
      OutErrors.Add(Ctx + TEXT(".defaultPreset missing"));
    } else {
      Map.DefaultPreset = Map.DefaultPreset.TrimStartAndEnd().ToLower();
      if (!Presets.Contains(Map.DefaultPreset)) {
        OutErrors.Add(FString::Printf(TEXT("%s.defaultPreset '%s' not in presets"), *Ctx, *Map.DefaultPreset));
      }
    }
    ReadStringArray(M, TEXT("allowed"), Map.Allowed);
    for (FString& P : Map.Allowed) {
      P = P.ToLower();
      if (!Presets.Contains(P)) {
        OutErrors.Add(FString::Printf(TEXT("%s.allowed contains unknown preset '%s'"), *Ctx, *P));
      }
    }
    if (Map.Allowed.IsEmpty()) {
      OutErrors.Add(Ctx + TEXT(".allowed must not be empty"));
    }
    const TArray<TSharedPtr<FJsonValue>>* WeightsArr = nullptr;
    if (M->TryGetArrayField(TEXT("weights"), WeightsArr) && WeightsArr) {
      double Sum = 0.0;
      for (const TSharedPtr<FJsonValue>& V : *WeightsArr) {
        double W = 0.0;
        if (!ReadFinite(V, W) || W < 0.0) {
          OutErrors.Add(Ctx + TEXT(".weights must contain non-negative numbers"));
          break;
        }
        Map.Weights.Add(static_cast<float>(W));
        Sum += W;
      }
      if (Map.Weights.Num() != Map.Allowed.Num()) {
        OutErrors.Add(FString::Printf(TEXT("%s.weights length %d != allowed length %d"), *Ctx, Map.Weights.Num(),
                                      Map.Allowed.Num()));
      } else if (Sum <= 0.001) {
        OutErrors.Add(Ctx + TEXT(".weights sum must be > 0"));
      }
    }
    ReadOptFloat(M, TEXT("lpfCutoffHz"), Map.LpfCutoffHz, 0.0f, 20000.0f, OutErrors, Ctx);
    M->TryGetStringField(TEXT("anomalyVariant"), Map.AnomalyVariant);
    Map.AnomalyVariant = Map.AnomalyVariant.TrimStartAndEnd().ToLower();
    ReadOptBool(M, TEXT("hasWater"), Map.bHasWater, OutErrors, Ctx);

    // Optional waterBounds: array of [x,y] or [x,y,z] or {id, loc/center:[x,y(,z)], extent:[ex,ey(,ez)]}
    const TArray<TSharedPtr<FJsonValue>>* WaterArr = nullptr;
    if (M->TryGetArrayField(TEXT("waterBounds"), WaterArr) && WaterArr) {
      for (int32 WIdx = 0; WIdx < WaterArr->Num(); ++WIdx) {
        const TSharedPtr<FJsonValue>& Entry = (*WaterArr)[WIdx];
        if (!Entry.IsValid()) continue;
        FS08WeatherWaterBound Bound;
        Bound.Id = FString::Printf(TEXT("water-%d"), WIdx);
        bool bGotCenter = false;
        if (Entry->Type == EJson::Array) {
          const TArray<TSharedPtr<FJsonValue>>& Pts = Entry->AsArray();
          double X = 0.0, Y = 0.0, Z = -2.0;
          if (Pts.Num() >= 2 && ReadFinite(Pts[0], X) && ReadFinite(Pts[1], Y)) {
            if (Pts.Num() >= 3) ReadFinite(Pts[2], Z);
            Bound.Center = FVector(X, Y, Z);
            bGotCenter = true;
          }
        } else if (Entry->Type == EJson::Object) {
          const TSharedPtr<FJsonObject> WObj = Entry->AsObject();
          WObj->TryGetStringField(TEXT("id"), Bound.Id);
          FVector Pt(0.0, 0.0, -2.0);
          bool bOk = false;
          if (ReadOptVec3(WObj, TEXT("loc"), Pt, &bOk) && bOk) {
            Bound.Center = Pt;
            bGotCenter = true;
          } else if (ReadOptVec3(WObj, TEXT("center"), Pt, &bOk) && bOk) {
            Bound.Center = Pt;
            bGotCenter = true;
          } else {
            FVector2D Pt2 = FVector2D::ZeroVector;
            if (ReadOptVec2(WObj, TEXT("center"), Pt2, &bOk) && bOk) {
              Bound.Center = FVector(Pt2.X, Pt2.Y, -2.0);
              bGotCenter = true;
            } else {
              double X = 0.0, Y = 0.0;
              if (WObj->TryGetNumberField(TEXT("x"), X) && WObj->TryGetNumberField(TEXT("y"), Y)) {
                Bound.Center = FVector(X, Y, -2.0);
                bGotCenter = true;
              }
            }
          }
          FVector2D Ext(60.0, 35.0);
          bool bGotExt = false;
          if ((ReadOptVec2(WObj, TEXT("extent"), Ext, &bGotExt) && bGotExt) ||
              (ReadOptVec2(WObj, TEXT("halfExtents"), Ext, &bGotExt) && bGotExt)) {
            Bound.Extent = FVector2D(FMath::Abs(Ext.X), FMath::Abs(Ext.Y));
          }
        }
        if (bGotCenter) {
          Map.WaterPoints.Add(Bound.Center);
          Map.WaterBounds.Add(MoveTemp(Bound));
        }
      }
    }

    // Optional windowSlots (for indoor_windowed maps)
    const TArray<TSharedPtr<FJsonValue>>* WinArr = nullptr;
    if (M->TryGetArrayField(TEXT("windowSlots"), WinArr) && WinArr) {
      for (int32 I = 0; I < WinArr->Num(); ++I) {
        const TSharedPtr<FJsonValue>& Entry = (*WinArr)[I];
        if (!Entry.IsValid()) continue;
        FS08WeatherWindowSlot Slot;
        Slot.Id = FString::Printf(TEXT("win-%d"), I);
        if (Entry->Type == EJson::Array) {
          const TArray<TSharedPtr<FJsonValue>>& Pts = Entry->AsArray();
          double X = 0.0, Y = 0.0, Z = 80.0;
          if (Pts.Num() >= 2 && ReadFinite(Pts[0], X) && ReadFinite(Pts[1], Y)) {
            if (Pts.Num() >= 3) ReadFinite(Pts[2], Z);
            Slot.Loc = FVector(X, Y, Z);
            Map.WindowSlots.Add(MoveTemp(Slot));
          }
        } else if (Entry->Type == EJson::Object) {
          const TSharedPtr<FJsonObject> SObj = Entry->AsObject();
          SObj->TryGetStringField(TEXT("id"), Slot.Id);
          bool bGotLoc = false;
          if (!ReadOptVec3(SObj, TEXT("loc"), Slot.Loc, &bGotLoc) || !bGotLoc) {
            ReadOptVec3(SObj, TEXT("pos"), Slot.Loc, &bGotLoc);
          }
          if (!bGotLoc) {
            double X = 0.0, Y = 0.0, Z = 80.0;
            if (SObj->TryGetNumberField(TEXT("x"), X) && SObj->TryGetNumberField(TEXT("y"), Y)) {
              SObj->TryGetNumberField(TEXT("z"), Z);
              Slot.Loc = FVector(X, Y, Z);
              bGotLoc = true;
            }
          }
          FVector2D Ext = Slot.HalfExtents;
          bool bGotExt = false;
          if ((ReadOptVec2(SObj, TEXT("extent"), Ext, &bGotExt) && bGotExt) ||
              (ReadOptVec2(SObj, TEXT("halfExtents"), Ext, &bGotExt) && bGotExt)) {
            Slot.HalfExtents = FVector2D(FMath::Max(12.0, FMath::Abs(Ext.X)), FMath::Max(12.0, FMath::Abs(Ext.Y)));
          }
          ReadOptFloat(SObj, TEXT("yaw"), Slot.YawDeg, -360.0f, 360.0f, OutErrors, Ctx + TEXT(".windowSlots"));
          FString Facing;
          if (SObj->TryGetStringField(TEXT("facing"), Facing) && !Facing.IsEmpty()) {
            Slot.YawDeg = YawFromFacing(Facing);
          }
          ReadOptFloat(SObj, TEXT("scale"), Slot.Scale, 0.1f, 5.0f, OutErrors, Ctx + TEXT(".windowSlots"));
          if (bGotLoc) Map.WindowSlots.Add(MoveTemp(Slot));
        }
      }
    }

    // Optional spatial & biome overrides (precipEdges, canopyMaxX, canopyCenter/canopyHalf, windDirOverride, windDebrisSystem, suppressBaseThunder).
    if (M->HasField(TEXT("precipEdges")) || M->HasField(TEXT("perimeterEdges"))) {
      const TCHAR* EdgeKey = M->HasField(TEXT("precipEdges")) ? TEXT("precipEdges") : TEXT("perimeterEdges");
      const TArray<TSharedPtr<FJsonValue>>* EdgeArr = nullptr;
      if (M->TryGetArrayField(EdgeKey, EdgeArr) && EdgeArr) {
        Map.bHasPrecipEdges = true;
        for (const TSharedPtr<FJsonValue>& EV : *EdgeArr) {
          if (EV.IsValid() && EV->Type == EJson::String) {
            const FString Norm = NormalizeEdgeName(EV->AsString());
            if (!Norm.IsEmpty()) {
              Map.PrecipEdges.AddUnique(Norm);
            } else {
              OutErrors.Add(FString::Printf(TEXT("%s.%s unknown edge '%s'"), *Ctx, EdgeKey, *EV->AsString()));
            }
          }
        }
      }
    }
    if (M->HasField(TEXT("canopyMaxX"))) {
      if (ReadOptFloat(M, TEXT("canopyMaxX"), Map.CanopyMaxX, -2000.0f, 2000.0f, OutErrors, Ctx)) {
        Map.bHasCanopyMaxX = true;
      }
    }
    {
      bool bGotCenter = false, bGotHalf = false;
      FVector2D C = FVector2D::ZeroVector, H = FVector2D::ZeroVector;
      if (M->HasField(TEXT("canopyCenter")) && !ReadOptVec2(M, TEXT("canopyCenter"), C, &bGotCenter)) {
        OutErrors.Add(Ctx + TEXT(".canopyCenter must be [x,y]"));
      }
      if (M->HasField(TEXT("canopyHalf")) && !ReadOptVec2(M, TEXT("canopyHalf"), H, &bGotHalf)) {
        OutErrors.Add(Ctx + TEXT(".canopyHalf must be [hx,hy]"));
      }
      if (bGotHalf && H.X > 10.0 && H.Y > 10.0) {
        Map.bHasCanopyBox = true;
        Map.CanopyCenter = bGotCenter ? C : FVector2D::ZeroVector;
        Map.CanopyHalf = FVector2D(FMath::Abs(H.X), FMath::Abs(H.Y));
      }
    }
    if (M->HasField(TEXT("windDirOverride"))) {
      if (!ReadOptVec3(M, TEXT("windDirOverride"), Map.WindDirOverride, &Map.bHasWindDirOverride)) {
        OutErrors.Add(Ctx + TEXT(".windDirOverride must be [sx,sy,sz]"));
      }
    }
    FString WindSys;
    if (M->TryGetStringField(TEXT("windDebrisSystem"), WindSys) && !WindSys.TrimStartAndEnd().IsEmpty()) {
      const FString Trimmed = WindSys.TrimStartAndEnd();
      if (IsAssetPath(Trimmed)) {
        Map.WindDebrisSystem = Trimmed;
      } else {
        OutErrors.Add(FString::Printf(TEXT("%s.windDebrisSystem '%s' invalid asset path"), *Ctx, *WindSys));
      }
    }
    ReadOptBool(M, TEXT("suppressBaseThunder"), Map.bSuppressBaseThunder, OutErrors, Ctx);

    // Optional per-map audio overrides keyed by preset ID (supports both {beds,spots,thunderClose,thunderDist} object and array)
    const TSharedPtr<FJsonObject>* BedOvrObj = nullptr;
    if ((M->TryGetObjectField(TEXT("audioOverrides"), BedOvrObj) ||
         M->TryGetObjectField(TEXT("bedOverrides"), BedOvrObj)) &&
        BedOvrObj && BedOvrObj->IsValid()) {
      for (const TPair<FString, TSharedPtr<FJsonValue>>& BP : (*BedOvrObj)->Values) {
        FS08WeatherAudioOverride Ovr;
        if (BP.Value.IsValid() && BP.Value->Type == EJson::Object) {
          const TSharedPtr<FJsonObject> AObj = BP.Value->AsObject();
          if (AObj->HasField(TEXT("beds"))) {
            ReadStringArray(AObj, TEXT("beds"), Ovr.Beds);
            Ovr.bHasBeds = true;
          }
          if (AObj->HasField(TEXT("spots"))) {
            ReadSpotsArray(AObj, TEXT("spots"), Ovr.Spots);
            Ovr.bHasSpots = true;
          }
          AObj->TryGetStringField(TEXT("thunderClose"), Ovr.ThunderClose);
          AObj->TryGetStringField(TEXT("thunderDist"), Ovr.ThunderDist);
          Ovr.ThunderClose = Ovr.ThunderClose.TrimStartAndEnd();
          Ovr.ThunderDist = Ovr.ThunderDist.TrimStartAndEnd();
        } else if (BP.Value.IsValid() && BP.Value->Type == EJson::Array) {
          for (const TSharedPtr<FJsonValue>& Item : BP.Value->AsArray()) {
            if (Item.IsValid() && Item->Type == EJson::String) {
              const FString S = Item->AsString().TrimStartAndEnd();
              if (!S.IsEmpty()) Ovr.Beds.AddUnique(S);
            }
          }
          Ovr.bHasBeds = !Ovr.Beds.IsEmpty();
        } else if (BP.Value.IsValid() && BP.Value->Type == EJson::String) {
          const FString S = BP.Value->AsString().TrimStartAndEnd();
          if (!S.IsEmpty()) {
            Ovr.Beds.Add(S);
            Ovr.bHasBeds = true;
          }
        }
        if (Ovr.bHasBeds || Ovr.bHasSpots || !Ovr.ThunderClose.IsEmpty() || !Ovr.ThunderDist.IsEmpty()) {
          Map.AudioOverrides.Add(BP.Key.TrimStartAndEnd().ToLower(), MoveTemp(Ovr));
        }
      }
    }

    Maps.Add(Slug, MoveTemp(Map));
  }

  return OutErrors.Num() == ErrorsBefore && Maps.Num() > 0;
}

bool FS08WeatherProfiles::LoadFile(const FString& FilePath, TArray<FString>& OutErrors) {
  FString Text;
  if (!FFileHelper::LoadFileToString(Text, *FilePath)) {
    OutErrors.Add(FString::Printf(TEXT("failed to read %s"), *FilePath));
    return false;
  }
  const bool bOk = LoadFromString(Text, OutErrors);
  if (bOk) SourcePath = FilePath;
  return bOk;
}

const FS08WeatherMapSpec* FS08WeatherProfiles::FindMap(const FString& MapSlugOrProfile) const {
  if (MapSlugOrProfile.IsEmpty()) return nullptr;
  const FString Lower = MapSlugOrProfile.TrimStartAndEnd().ToLower();
  if (const FS08WeatherMapSpec* Exact = Maps.Find(Lower)) return Exact;
  for (const TPair<FString, FS08WeatherMapSpec>& Pair : Maps) {
    if (!Pair.Value.ProfileId.IsEmpty() && Pair.Value.ProfileId.Equals(Lower, ESearchCase::IgnoreCase)) {
      return &Pair.Value;
    }
  }
  const FString Canonical = S08DioramaHotspots::SlugOf(MapSlugOrProfile);
  if (!Canonical.IsEmpty()) {
    if (const FS08WeatherMapSpec* BySlug = Maps.Find(Canonical)) return BySlug;
  }
  return nullptr;
}

const FS08WeatherPresetSpec* FS08WeatherProfiles::FindPreset(const FString& PresetId) const {
  if (PresetId.IsEmpty()) return nullptr;
  return Presets.Find(PresetId.TrimStartAndEnd().ToLower());
}

FS08WeatherPresetSpec FS08WeatherProfiles::ResolveEffectivePreset(const FString& MapSlug,
                                                                  const FString& PresetId) const {
  const FString LowerPreset = PresetId.TrimStartAndEnd().ToLower();
  const FS08WeatherMapSpec* Map = FindMap(MapSlug);
  FS08WeatherPresetSpec Out;
  if (const FS08WeatherPresetSpec* Base = FindPreset(LowerPreset)) {
    Out = *Base;
  } else if (const FS08WeatherPresetSpec* Clear = FindPreset(TEXT("clear"))) {
    Out = *Clear;
  } else {
    Out.Id = TEXT("clear");
  }

  // Merge signature anomaly sub-variant when preset == "anomaly" and map names an anomalyVariant.
  if (LowerPreset == TEXT("anomaly") && Map && !Map->AnomalyVariant.IsEmpty()) {
    if (const FS08WeatherPresetSpec* Anom = Anomalies.Find(Map->AnomalyVariant)) {
      Out = *Anom;
      Out.Id = TEXT("anomaly");
    }
  }

  // Enforce hard guardrails & enclosure rules.
  Out.Lightning.MinIntervalS = FMath::Max(Out.Lightning.MinIntervalS, S08WeatherSpec::MinLightningIntervalS);
  Out.Lightning.MaxIntervalS = FMath::Max(Out.Lightning.MaxIntervalS, Out.Lightning.MinIntervalS);
  Out.Lightning.FlashPeak = FMath::Clamp(Out.Lightning.FlashPeak, 0.0f, S08WeatherSpec::MaxFlashPeak);
  Out.Lightning.FlashDurationS =
      Out.Lightning.bEnabled ? FMath::Clamp(Out.Lightning.FlashDurationS, 0.04f, S08WeatherSpec::MaxFlashDurationS)
                             : 0.0f;
  Out.Lightning.SkyPulseMul = FMath::Clamp(Out.Lightning.SkyPulseMul, 1.0f, S08WeatherSpec::MaxSkyPulseMul);
  Out.Lighting.FogStartDistanceUU =
      FMath::Max(Out.Lighting.FogStartDistanceUU, S08WeatherSpec::MinFogStartDistanceUU);
  Out.ConceptPaste.MistAdd = FMath::Clamp(Out.ConceptPaste.MistAdd, 0.0f, S08WeatherSpec::MaxMistOpacity);

  if (Map) {
    // Apply per-map biome wind debris system override & debrisColor tint to WindDebris / WindWisps layers.
    for (FS08WeatherVfxLayer& L : Out.Vfx) {
      if (!Map->WindDebrisSystem.IsEmpty() && L.System.Contains(TEXT("WindDebris"), ESearchCase::IgnoreCase)) {
        L.System = Map->WindDebrisSystem;
      }
      if (LowerPreset != TEXT("anomaly") && Map->bHasDebrisColor && S08WeatherPrivate::IsWindDebrisSystem(L.System)) {
        L.Color = Map->DebrisColor;
        L.bHasColor = true;
      }
      if (Map->bHasWindDirOverride && L.bHasWindVec) {
        L.WindVec = FVector(L.WindVec.X * Map->WindDirOverride.X, L.WindVec.Y * Map->WindDirOverride.Y,
                            L.WindVec.Z * Map->WindDirOverride.Z);
      }
      // P1-2: Fallback flag so indoor_windowed anomalies (arcane_maelstrom / hellmouth_crimson) retain exterior
      // window-slot spark/spore layers even if an override profile omits explicit indoorWindowSafe.
      if (LowerPreset == TEXT("anomaly") && !L.bIndoorWindowSafe &&
          (L.System.Contains(TEXT("ArcaneSparks"), ESearchCase::IgnoreCase) ||
           L.System.Contains(TEXT("AlienSpores"), ESearchCase::IgnoreCase))) {
        L.bIndoorWindowSafe = true;
      }
    }
    // Per-map audio overrides win; otherwise fall back to enclosure-specific bed arrays.
    if (const FS08WeatherAudioOverride* Ovr = Map->AudioOverrides.Find(LowerPreset)) {
      if (Ovr->bHasBeds) Out.Audio.Beds = Ovr->Beds;
      if (Ovr->bHasSpots) Out.Audio.Spots = Ovr->Spots;
      if (!Ovr->ThunderClose.IsEmpty()) Out.Audio.ThunderClose = Ovr->ThunderClose;
      if (!Ovr->ThunderDist.IsEmpty()) Out.Audio.ThunderDist = Ovr->ThunderDist;
    } else if (Map->Enclosure == ES08WeatherEnclosure::IndoorWindowed && !Out.Audio.IndoorBeds.IsEmpty()) {
      Out.Audio.Beds = Out.Audio.IndoorBeds;
    } else if (Map->Enclosure == ES08WeatherEnclosure::Underground && !Out.Audio.UndergroundBeds.IsEmpty()) {
      Out.Audio.Beds = Out.Audio.UndergroundBeds;
    }

    // Decouple audio thunder eligibility from visual lightning flash BEFORE underground suppresses visual flash (P0-2).
    Out.Lightning.bAllowAudioThunder =
        Out.Lightning.bEnabled && (!Out.Audio.ThunderClose.IsEmpty() || !Out.Audio.ThunderDist.IsEmpty());

    if (Map->Enclosure == ES08WeatherEnclosure::Underground || !Map->bAllowLightningFlash) {
      // Underground maps: STRICTLY zero visual lightning flashes & arcs; audible muffled distant thunder remains allowed!
      Out.Lightning.bEnabled = false;
      Out.Lightning.FlashPeak = 0.0f;
      Out.Lightning.SkyPulseMul = 1.0f;
      Out.Lightning.ArcChance = 0.0f;
      Out.Lightning.ArcSystem.Reset();
    }
    if (Map->Enclosure == ES08WeatherEnclosure::Underground || !Map->bAllowPrecipitation) {
      // Underground: allow ONLY bUndergroundSafe mist/dust layers (strictly zero rain/snow/wind/water/flash).
      Out.Vfx.RemoveAll([](const FS08WeatherVfxLayer& L) { return !L.bUndergroundSafe; });
    } else if (Map->Enclosure == ES08WeatherEnclosure::IndoorWindowed) {
      // Indoor windowed: dampened exterior flash reflection; precipitation & indoorWindowSafe anomaly accents routed
      // strictly to window slots; ZERO FogDrifts, WindDebris/WindWisps, WaterOnly, or board canopy indoors!
      Out.Lightning.FlashPeak *= FMath::Clamp(Map->LightningFlashScale, 0.0f, 1.0f);
      Out.Vfx.RemoveAll([](const FS08WeatherVfxLayer& L) {
        if (L.bIndoorWindowSafe) return false;
        return L.Zone == ES08WeatherVfxZone::Canopy || L.Zone == ES08WeatherVfxZone::Lightning ||
               L.Zone == ES08WeatherVfxZone::WaterOnly || S08WeatherPrivate::IsFogSystem(L.System) ||
               S08WeatherPrivate::IsWindDebrisSystem(L.System);
      });
    } else if (!Map->bAllowBoardCanopy) {
      // Semi-open maps with covered central hall (e.g. Heorot): strip canopy-only layers; perimeter snow stays outdoors.
      Out.Lightning.FlashPeak *= FMath::Clamp(Map->LightningFlashScale, 0.0f, 1.0f);
      Out.Vfx.RemoveAll([](const FS08WeatherVfxLayer& L) { return L.Zone == ES08WeatherVfxZone::Canopy; });
    } else {
      Out.Lightning.FlashPeak *= FMath::Clamp(Map->LightningFlashScale, 0.0f, 1.0f);
    }
  }
  return Out;
}

// ---------------------------------------------------------------------------
// S08Weather pure helpers
// ---------------------------------------------------------------------------

namespace S08Weather {

FString DefaultPath() { return FPaths::Combine(FPaths::ProjectConfigDir(), S08WeatherSpec::ConfigRelPath); }

FString ResolvePath(bool& bOutOverride, const TCHAR* CommandLine) {
  bOutOverride = false;
  const TCHAR* Cmd = CommandLine ? CommandLine : FCommandLine::Get();
  FString Override;
  if (Cmd && FParse::Value(Cmd, S08WeatherSpec::PathOverrideParam, Override)) {
    Override = Override.TrimStartAndEnd().TrimQuotes();
    if (!Override.IsEmpty()) {
      FPaths::NormalizeFilename(Override);
      if (FPaths::IsRelative(Override)) Override = FPaths::ConvertRelativePathToFull(Override);
      bOutOverride = true;
      return Override;
    }
  }
  return DefaultPath();
}

FString CliOverrideFromCommandLine(const TCHAR* CommandLine) {
  const TCHAR* Cmd = CommandLine ? CommandLine : FCommandLine::Get();
  FString Val;
  if (Cmd && FParse::Value(Cmd, S08WeatherSpec::CliWeatherParam, Val)) {
    return Val.TrimStartAndEnd().TrimQuotes().ToLower();
  }
  return FString();
}

int32 ComputeThunderDelayMs(float DistKm) {
  const float Clamped = FMath::Clamp(DistKm, S08WeatherSpec::ThunderMinDistKm, S08WeatherSpec::ThunderMaxDistKm);
  return FMath::RoundToInt(Clamped * S08WeatherSpec::ThunderMsPerKm);
}

bool IsCanopyPrecipitationAllowed(ES08WeatherEnclosure Enclosure) {
  return Enclosure == ES08WeatherEnclosure::Outdoor || Enclosure == ES08WeatherEnclosure::SemiOpen;
}

float EffectiveLpfHz(const FS08WeatherMapSpec& Map) {
  if (Map.Enclosure == ES08WeatherEnclosure::Outdoor) return 0.0f;
  if (Map.LpfCutoffHz > 50.0f) return Map.LpfCutoffHz;
  switch (Map.Enclosure) {
    case ES08WeatherEnclosure::SemiOpen: return S08WeatherSpec::DefaultSemiOpenLpfHz;
    case ES08WeatherEnclosure::IndoorWindowed: return S08WeatherSpec::DefaultIndoorLpfHz;
    case ES08WeatherEnclosure::Underground: return S08WeatherSpec::DefaultUndergroundLpfHz;
    default: return 0.0f;
  }
}

bool IsMuffledEnclosure(ES08WeatherEnclosure Enclosure, float LpfCutoffHz) {
  return Enclosure != ES08WeatherEnclosure::Outdoor && LpfCutoffHz > 50.0f && LpfCutoffHz < 19500.0f;
}

float EffectiveThunderLpfHz(const FS08WeatherMapSpec& Map) {
  const float Base = EffectiveLpfHz(Map);
  if (Map.Enclosure == ES08WeatherEnclosure::IndoorWindowed || Map.Enclosure == ES08WeatherEnclosure::Underground) {
    return Base > 50.0f ? FMath::Min(Base, S08WeatherSpec::ThunderIndoorLpfHz) : S08WeatherSpec::ThunderIndoorLpfHz;
  }
  return Base;
}

bool IsPrecipitationSystem(const FString& SystemPath) {
  return S08WeatherPrivate::IsRainSystem(SystemPath) || S08WeatherPrivate::IsSnowSystem(SystemPath);
}

float EffectiveNiagaraColorAlpha(float BaseColorAlpha, float LayerAlpha, bool bSystemHasUserAlpha) {
  // Apply alpha in ONE place only: if the Niagara system exposes User.Alpha, keep User.Color.A un-multiplied so
  // particle opacity is never squared (e.g. canopy 0.18 * 0.18 = 0.032).
  return bSystemHasUserAlpha ? FMath::Clamp(BaseColorAlpha, 0.0f, 1.0f)
                             : FMath::Clamp(BaseColorAlpha * LayerAlpha, 0.0f, 1.0f);
}

bool ShouldSkipEmitterParamUpdate(bool bCacheValid, float PrevIntensity, bool bPrevReducedMotion,
                                  const FVector& PrevWind, float NewIntensity, bool bNewReducedMotion,
                                  const FVector& NewWind, float Tolerance) {
  if (!bCacheValid) return false;
  if (bPrevReducedMotion != bNewReducedMotion) return false;
  if (!FMath::IsNearlyEqual(PrevIntensity, NewIntensity, Tolerance)) return false;
  if (!PrevWind.Equals(NewWind, static_cast<double>(Tolerance))) return false;
  return true;
}

float ComputeBoardNightEvDelta(float PresetMapNightEvAdd, float DirIntensityMul, bool bActive) {
  if (!bActive) return 0.0f;
  const float DirEvDrop = DirIntensityMul < 0.999f ? FMath::Log2(FMath::Max(0.5f, DirIntensityMul)) : 0.0f;
  // Recover ~70% of directional dimming on lit M_MapBoard while guaranteeing net board EV <= +0.02 (0 highlight clip).
  const float RawComp = -DirEvDrop * 0.70f;
  const float MaxSafeAdd = FMath::Max(0.0f, -DirEvDrop + 0.02f);
  return FMath::Clamp(PresetMapNightEvAdd + RawComp, -0.06f, FMath::Min(0.28f, MaxSafeAdd));
}

float DbToLinear(float Db) {
  return Db >= 0.0f ? 1.0f : FMath::Pow(10.0f, Db / 20.0f);
}

FLinearColor ApplyMoodTint(const FLinearColor& BaseColor, const FLinearColor& Tint, float Blend, float MinLum,
                           float MaxLum, float MaxChannel, float LumLiftWeight) {
  const float BaseLum = FMath::Clamp(BaseColor.GetLuminance(), MinLum, MaxLum);
  const float TintLum = FMath::Max(0.05f, Tint.GetLuminance());
  // Lift mist luminance gently partway toward MaxLum so heavy_fog / wild_hunt_aurora / ufo_ion_storm / mothman_crimson
  // visibly color the surround mist while keeping dark night maps (overcast_breeze / light_rain) un-washed.
  const float LiftW = FMath::Clamp(LumLiftWeight, 0.0f, 1.0f);
  const float TargetLum = FMath::Clamp(FMath::Lerp(BaseLum, FMath::Min(TintLum, MaxLum), LiftW), MinLum, MaxLum);
  const FLinearColor Chroma(Tint.R / TintLum, Tint.G / TintLum, Tint.B / TintLum, 1.0f);
  const FLinearColor Tinted(Chroma.R * TargetLum, Chroma.G * TargetLum, Chroma.B * TargetLum, 1.0f);
  const float W = FMath::Clamp(Blend, 0.0f, 1.0f);
  return FLinearColor(FMath::Clamp(FMath::Lerp(BaseColor.R, Tinted.R, W), 0.0f, MaxChannel),
                      FMath::Clamp(FMath::Lerp(BaseColor.G, Tinted.G, W), 0.0f, MaxChannel),
                      FMath::Clamp(FMath::Lerp(BaseColor.B, Tinted.B, W), 0.0f, MaxChannel), 1.0f);
}

float EffectiveMistOpacity(float BaseOpacity, float MistAdd, ES08WeatherEnclosure Enclosure) {
  const float SafeBase = FMath::Clamp(BaseOpacity, 0.0f, S08WeatherSpec::MaxMistOpacity);
  const float PosAdd = FMath::Max(0.0f, MistAdd);
  if (Enclosure == ES08WeatherEnclosure::IndoorWindowed) {
    // Indoor rooms never fill with exterior fog/mist.
    return FMath::Clamp(SafeBase, 0.0f, S08WeatherSpec::MaxMistOpacityWeather);
  }
  if (Enclosure == ES08WeatherEnclosure::Underground) {
    const float CappedAdd = FMath::Min(PosAdd, S08WeatherSpec::MaxMistAddUnderground);
    return FMath::Clamp(SafeBase + CappedAdd, 0.0f, S08WeatherSpec::MaxMistOpacityUnderground);
  }
  return FMath::Clamp(SafeBase + PosAdd, 0.0f, S08WeatherSpec::MaxMistOpacityWeather);
}

FS08WeatherMatchDecision ResolveMatchWeather(const FS08WeatherProfiles& Profiles, const FString& MapSlug,
                                             const FString& GameId, const FString& UserWeatherMode,
                                             const FString& CliOverride) {
  FS08WeatherMatchDecision Out;
  const FS08WeatherMapSpec* Map = Profiles.FindMap(MapSlug);
  const FString CanonicalSlug = Map ? Map->Slug : S08DioramaHotspots::SlugOf(MapSlug);
  Out.MapSlug = !CanonicalSlug.IsEmpty() ? CanonicalSlug : MapSlug.TrimStartAndEnd().ToLower();
  Out.Seed = FCrc::StrCrc32(*(GameId + TEXT("|") + Out.MapSlug));

  const FString Cli = CliOverride.TrimStartAndEnd().ToLower();
  const FString Mode = UserWeatherMode.TrimStartAndEnd().ToLower();

  // 1) Explicit CLI override wins over user setting.
  if (!Cli.IsEmpty() && Cli != TEXT("auto")) {
    if (Cli == TEXT("off")) {
      Out.PresetId = TEXT("clear");
      Out.bDisabled = true;
      Out.IntensityScale = 0.0f;
      Out.Source = TEXT("cli");
      return Out;
    }
    if (Cli == TEXT("clear")) {
      Out.PresetId = TEXT("clear");
      Out.bDisabled = false;
      Out.IntensityScale = 1.0f;
      Out.Source = TEXT("cli");
      return Out;
    }
    if (Cli == TEXT("default")) {
      Out.PresetId = Map && !Map->DefaultPreset.IsEmpty() ? Map->DefaultPreset : TEXT("clear");
      Out.Source = TEXT("cli");
      return Out;
    }
    if (Profiles.FindPreset(Cli) != nullptr) {
      Out.PresetId = Cli;
      Out.Source = TEXT("cli");
      return Out;
    }
  }

  // 2) User mode (unless CLI explicitly forced 'auto').
  //    'off'   = 100% weather VFX, lighting shifts, and weather audio disabled (IntensityScale = 0).
  //    'clear' = fair/calm weather only (no rain, snow, blizzard, heavy fog, storms, or anomalies; outdoor/semi_open
  //              maps that allow overcast_breeze keep a gentle ambient breeze at ClearBreezeIntensityScale = 0.55).
  if (Cli != TEXT("auto")) {
    if (Mode == TEXT("off")) {
      Out.PresetId = TEXT("clear");
      Out.bDisabled = true;
      Out.IntensityScale = 0.0f;
      Out.Source = TEXT("mode-off");
      return Out;
    }
    if (Mode == TEXT("clear")) {
      const bool bGentleBreezeAllowed =
          Map &&
          (Map->Enclosure == ES08WeatherEnclosure::Outdoor || Map->Enclosure == ES08WeatherEnclosure::SemiOpen) &&
          Map->Allowed.Contains(TEXT("overcast_breeze")) && Profiles.FindPreset(TEXT("overcast_breeze")) != nullptr;
      Out.PresetId = bGentleBreezeAllowed ? TEXT("overcast_breeze") : TEXT("clear");
      Out.IntensityScale = bGentleBreezeAllowed ? S08WeatherSpec::ClearBreezeIntensityScale : 1.0f;
      Out.bDisabled = false;
      Out.Source = TEXT("mode-clear");
      return Out;
    }
  }

  // 3) Auto mode: deterministic per GameId + MapSlug, or map default when no GameId.
  if (!Map) {
    Out.PresetId = TEXT("clear");
    Out.Source = TEXT("unknown-map");
    return Out;
  }
  if (GameId.TrimStartAndEnd().IsEmpty() || Map->Allowed.IsEmpty()) {
    Out.PresetId = !Map->DefaultPreset.IsEmpty() ? Map->DefaultPreset : TEXT("clear");
    Out.Source = TEXT("default");
    return Out;
  }

  FRandomStream Rng(static_cast<int32>(Out.Seed));
  double TotalWeight = 0.0;
  const bool bUseWeights = Map->Weights.Num() == Map->Allowed.Num();
  if (bUseWeights) {
    for (float W : Map->Weights) TotalWeight += FMath::Max(0.0f, W);
  }
  if (bUseWeights && TotalWeight > 0.001) {
    const double Pick = static_cast<double>(Rng.FRand()) * TotalWeight;
    double Acc = 0.0;
    Out.PresetId = Map->Allowed.Last();
    for (int32 I = 0; I < Map->Allowed.Num(); ++I) {
      Acc += FMath::Max(0.0f, Map->Weights[I]);
      if (Pick <= Acc) {
        Out.PresetId = Map->Allowed[I];
        break;
      }
    }
  } else {
    const int32 Idx = Rng.RandRange(0, Map->Allowed.Num() - 1);
    Out.PresetId = Map->Allowed[Idx];
  }
  Out.Source = TEXT("auto-seed");
  return Out;
}

FString SubtitleForPreset(const FString& PresetId, bool bRu) {
  const FString P = PresetId.TrimStartAndEnd().ToLower();
  if (P == TEXT("light_rain")) return bRu ? TEXT("[Начинается дождь]") : TEXT("[Rain begins]");
  if (P == TEXT("thunderstorm")) return bRu ? TEXT("[Надвигается гроза]") : TEXT("[Thunderstorm rolls in]");
  if (P == TEXT("snowfall")) return bRu ? TEXT("[Начинается снегопад]") : TEXT("[Snow begins to fall]");
  if (P == TEXT("blizzard")) return bRu ? TEXT("[Поднимается метель]") : TEXT("[Blizzard rises]");
  if (P == TEXT("heavy_fog")) return bRu ? TEXT("[Сгущается туман]") : TEXT("[Dense fog settles]");
  if (P == TEXT("overcast_breeze")) return bRu ? TEXT("[Поднимается ветер]") : TEXT("[A breeze picks up]");
  if (P == TEXT("anomaly")) return bRu ? TEXT("[Сгущается аномалия]") : TEXT("[An anomaly gathers]");
  return FString();
}

FString SubtitleForThunder(bool bRu) { return bRu ? TEXT("[Раскат грома]") : TEXT("[Thunder rumbles]"); }

FString FormatTraceLine(const FString& MapSlug, const FString& PresetId, ES08WeatherEnclosure Enclosure, float LpfHz,
                        bool bReducedMotion, float Intensity, bool bFrozen, const FString& Source) {
  return FString::Printf(
      TEXT("ARTPREVIEW weather map=%s preset=%s enclosure=%s lpf=%.0f reduced=%d intensity=%.2f frozen=%d source=%s"),
      MapSlug.IsEmpty() ? TEXT("-") : *MapSlug, PresetId.IsEmpty() ? TEXT("clear") : *PresetId,
      S08WeatherEnclosureName(Enclosure), LpfHz, bReducedMotion ? 1 : 0, Intensity, bFrozen ? 1 : 0,
      Source.IsEmpty() ? TEXT("-") : *Source);
}

}  // namespace S08Weather

// ---------------------------------------------------------------------------
// FS08WeatherController (pure world-free state machine)
// ---------------------------------------------------------------------------

void FS08WeatherController::Reset() {
  bConfigured = false;
  MapSpec = FS08WeatherMapSpec();
  FromPreset = FS08WeatherPresetSpec();
  TargetPreset = FS08WeatherPresetSpec();
  FromPreset.Id = TEXT("clear");
  TargetPreset.Id = TEXT("clear");
  FromIntensityScale = 0.0f;
  TargetIntensityScale = 1.0f;
  BlendDurationS = S08WeatherSpec::DefaultBlendSeconds;
  BlendElapsedS = S08WeatherSpec::DefaultBlendSeconds;
  bFinalStand = false;
  FinalStandAlpha = 0.0f;
  FinalStandBlendS = S08WeatherSpec::FinalStandBlendSeconds;
  ForcedFlash = -1.0f;
  bLastReducedMotion = false;
  bLastFrozen = false;
  bPendingForcedThunder = false;
  bPendingForcedSpot = false;
  NextForcedSpotIndex = 0;
  NextLightningAtS = -1.0;
  NextSpotAtS.Reset();
  ActiveFlashStartS = -1.0;
  ActiveFlashDurationS = 0.16f;
  ActiveFlashPeak = 0.0f;
  ActiveSkyPulseMul = 1.0f;
  LastSubtitleAtS = -1.0e9;
  LastNotifiedPreset.Reset();
}

void FS08WeatherController::Configure(const FS08WeatherProfiles& Profiles, const FString& MapSlug, uint32 Seed) {
  Reset();
  if (const FS08WeatherMapSpec* Found = Profiles.FindMap(MapSlug)) {
    MapSpec = *Found;
  } else {
    MapSpec.Slug = S08DioramaHotspots::SlugOf(MapSlug);
    if (MapSpec.Slug.IsEmpty()) MapSpec.Slug = MapSlug.TrimStartAndEnd().ToLower();
    MapSpec.Enclosure = ES08WeatherEnclosure::Outdoor;
  }
  FromPreset = Profiles.ResolveEffectivePreset(MapSpec.Slug, TEXT("clear"));
  TargetPreset = FromPreset;
  Rng.Initialize(static_cast<int32>(Seed ^ 0x575448u));
  bConfigured = true;
}

void FS08WeatherController::SetTargetPreset(const FS08WeatherProfiles& Profiles, const FString& PresetId,
                                            float BlendSeconds, float IntensityScale, bool bInstant) {
  const FString NextId = PresetId.TrimStartAndEnd().ToLower();
  const FS08WeatherPresetSpec Resolved = Profiles.ResolveEffectivePreset(MapSpec.Slug, NextId);
  const float ClampedScale = FMath::Clamp(IntensityScale, 0.0f, 1.5f);
  if (bInstant || BlendSeconds <= KINDA_SMALL_NUMBER) {
    FromPreset = Resolved;
    TargetPreset = Resolved;
    FromIntensityScale = ClampedScale;
    TargetIntensityScale = ClampedScale;
    BlendDurationS = S08WeatherSpec::DefaultBlendSeconds;
    BlendElapsedS = BlendDurationS;
  } else {
    FromPreset = TargetPreset;
    FromIntensityScale = TargetIntensityScale;
    TargetPreset = Resolved;
    TargetIntensityScale = ClampedScale;
    BlendDurationS = FMath::Max(0.1f, BlendSeconds);
    BlendElapsedS = 0.0f;
  }
  // Reset lightning & spot schedules cleanly when changing preset.
  NextLightningAtS = -1.0;
  NextSpotAtS.Reset();
  ActiveFlashStartS = -1.0;
  ActiveFlashPeak = 0.0f;
}

void FS08WeatherController::SetFinalStand(bool bEnabled, float CustomBlendSeconds) {
  bFinalStand = bEnabled;
  FinalStandBlendS = CustomBlendSeconds > KINDA_SMALL_NUMBER ? FMath::Clamp(CustomBlendSeconds, 0.1f, 30.0f)
                                                             : S08WeatherSpec::FinalStandBlendSeconds;
}

void FS08WeatherController::SetForcedFlash(float FlashLevel) {
  ForcedFlash = FlashLevel < 0.0f ? -1.0f : FMath::Clamp(FlashLevel, 0.0f, S08WeatherSpec::MaxFlashPeak);
}

void FS08WeatherController::QueueForcedThunder() {
  if (bConfigured) bPendingForcedThunder = true;
}

void FS08WeatherController::QueueForcedSpot() {
  if (bConfigured) bPendingForcedSpot = true;
}

TArray<FString> FS08WeatherController::GetAllowedPresetsForActiveMap() const {
  return bConfigured ? MapSpec.Allowed : TArray<FString>();
}

bool FS08WeatherController::ForceTriggerThunder(double NowS, FS08WeatherFrameState& OutState) {
  return ForceTriggerThunder(NowS, OutState, bLastReducedMotion || OutState.bReducedMotion,
                             bLastFrozen || OutState.bFrozen);
}

bool FS08WeatherController::ForceTriggerThunder(double NowS, FS08WeatherFrameState& OutState, bool bReducedMotion,
                                                bool bFrozen) {
  if (!bConfigured || bFrozen) {
    OutState.WeatherFlash = 0.0f;
    return false;
  }

  FS08WeatherLightningSpec Bolt = TargetPreset.Lightning;
  FString ThunderClose = TargetPreset.Audio.ThunderClose;
  FString ThunderDist = TargetPreset.Audio.ThunderDist;
  const bool bNativeThunder = Bolt.bEnabled || Bolt.bAllowAudioThunder;
  if (!bNativeThunder) {
    Bolt.bEnabled = MapSpec.Enclosure != ES08WeatherEnclosure::Underground && MapSpec.bAllowLightningFlash;
    Bolt.bAllowAudioThunder = true;
    Bolt.FlashPeak = FMath::Clamp(0.28f * FMath::Clamp(MapSpec.LightningFlashScale, 0.0f, 1.0f), 0.0f,
                                  S08WeatherSpec::MaxFlashPeak);
    Bolt.FlashDurationS = 0.16f;
    Bolt.SkyPulseMul = 1.35f;
    Bolt.ArcSystem = S08WeatherSpec::DefaultLightningArcSystem;
    Bolt.ArcChance = 1.0f;
    Bolt.DistKmMin = S08WeatherSpec::ThunderMinDistKm;
    Bolt.DistKmMax = 0.75f;
    Bolt.CloseThresholdKm = S08WeatherSpec::ThunderCloseThresholdKm;
  }
  if (ThunderClose.IsEmpty()) ThunderClose = TEXT("WTH-THUNDER-CLOSE");
  if (ThunderDist.IsEmpty()) ThunderDist = TEXT("WTH-THUNDER-DIST");

  const bool bVisualFlashAllowed =
      !bReducedMotion && !bFrozen && MapSpec.Enclosure != ES08WeatherEnclosure::Underground &&
      MapSpec.bAllowLightningFlash && Bolt.bEnabled;

  if (bVisualFlashAllowed) {
    const float PeakCap = MapSpec.Enclosure == ES08WeatherEnclosure::IndoorWindowed
                              ? (S08WeatherSpec::MaxFlashPeak * S08WeatherSpec::IndoorFlashScale)
                              : S08WeatherSpec::MaxFlashPeak;
    ActiveFlashDurationS = FMath::Clamp(Bolt.FlashDurationS > 0.0f ? Bolt.FlashDurationS : 0.16f, 0.06f,
                                        S08WeatherSpec::MaxFlashDurationS);
    const float RawPeak =
        Bolt.FlashPeak > 0.0f ? Bolt.FlashPeak : (0.28f * FMath::Clamp(MapSpec.LightningFlashScale, 0.0f, 1.0f));
    ActiveFlashPeak = FMath::Clamp(RawPeak, 0.0f, PeakCap);
    ActiveSkyPulseMul = FMath::Clamp(Bolt.SkyPulseMul, 1.0f, S08WeatherSpec::MaxSkyPulseMul);
    // Start at the peak of the envelope (u = 0.25) so the strike frame itself shows the flash and decays smoothly.
    ActiveFlashStartS = NowS - 0.25 * static_cast<double>(ActiveFlashDurationS);
    OutState.WeatherFlash = FMath::Max(OutState.WeatherFlash, ActiveFlashPeak);
    OutState.SkyIntensityMul *= ActiveSkyPulseMul;
  } else {
    ActiveFlashStartS = -1.0;
    ActiveFlashPeak = 0.0f;
    OutState.WeatherFlash = 0.0f;
  }

  const float DistMin = FMath::Max(S08WeatherSpec::ThunderMinDistKm, Bolt.DistKmMin);
  const float DistMax = FMath::Min(S08WeatherSpec::ThunderMaxDistKm, FMath::Max(DistMin, Bolt.DistKmMax));
  const float DistKm = Rng.FRandRange(DistMin, DistMax);
  FS08WeatherThunderEvent Ev;
  Ev.DistKm = DistKm;
  Ev.DelayMs = S08Weather::ComputeThunderDelayMs(DistKm);
  const bool bForceDistant = MapSpec.Enclosure == ES08WeatherEnclosure::Underground;
  Ev.BankId = (!bForceDistant && DistKm < Bolt.CloseThresholdKm) ? ThunderClose : ThunderDist;
  if (Ev.BankId.IsEmpty()) {
    Ev.BankId = !ThunderDist.IsEmpty() ? ThunderDist : ThunderClose;
  }
  Ev.LpfCutoffHz = S08Weather::EffectiveThunderLpfHz(MapSpec);
  Ev.bMuffled = S08Weather::IsMuffledEnclosure(MapSpec.Enclosure, Ev.LpfCutoffHz);
  Ev.bSpawnArc = bVisualFlashAllowed && S08Weather::IsCanopyPrecipitationAllowed(MapSpec.Enclosure) &&
                 !Bolt.ArcSystem.IsEmpty();
  Ev.ArcSystem = Bolt.ArcSystem;
  Ev.bHasArcColor = Bolt.bHasArcColor;
  Ev.ArcColor = Bolt.ArcColor;
  Ev.ArcCornerIndex = Rng.RandRange(0, 3);
  Ev.bEmitSubtitle = true;
  NoteSubtitleEmitted(NowS + static_cast<double>(Ev.DelayMs) * 0.001);
  NextLightningAtS = NowS + FMath::Max(S08WeatherSpec::MinLightningIntervalS, Bolt.MinIntervalS);
  OutState.ThunderEvents.Add(MoveTemp(Ev));
  return true;
}

bool FS08WeatherController::ForceTriggerSpot(double NowS, FS08WeatherFrameState& OutState) {
  return ForceTriggerSpot(NowS, OutState, bLastFrozen || OutState.bFrozen, /*bAllowFallback=*/true);
}

bool FS08WeatherController::ForceTriggerSpot(double NowS, FS08WeatherFrameState& OutState, bool bFrozen,
                                             bool bAllowFallback) {
  if (!bConfigured || bFrozen) return false;

  const TArray<FS08WeatherAudioSpot>* SourceSpots = nullptr;
  if (!TargetPreset.Audio.Spots.IsEmpty()) {
    SourceSpots = &TargetPreset.Audio.Spots;
  } else {
    for (const TPair<FString, FS08WeatherAudioOverride>& Pair : MapSpec.AudioOverrides) {
      if (Pair.Value.bHasSpots && !Pair.Value.Spots.IsEmpty()) {
        SourceSpots = &Pair.Value.Spots;
        break;
      }
    }
  }

  FString BankId;
  float BaseGain = 0.65f;
  if (SourceSpots && !SourceSpots->IsEmpty()) {
    const int32 Idx = NextForcedSpotIndex++ % SourceSpots->Num();
    BankId = (*SourceSpots)[Idx].BankId;
    BaseGain = (*SourceSpots)[Idx].GainMul;
    if (NextSpotAtS.IsValidIndex(Idx)) {
      const float MinS = FMath::Max(2.0f, (*SourceSpots)[Idx].MinS);
      const float MaxS = FMath::Max(MinS, (*SourceSpots)[Idx].MaxS);
      NextSpotAtS[Idx] = NowS + static_cast<double>(Rng.FRandRange(MinS, MaxS));
    }
  } else if (bAllowFallback) {
    BankId = TEXT("WTH-BLIZZARD-GUST");
    BaseGain = 0.55f;
  } else {
    return false;
  }

  if (BankId.IsEmpty()) return false;
  const float LpfHz = S08Weather::EffectiveLpfHz(MapSpec);
  const float IntensityGain = FMath::Clamp(FMath::Max(OutState.EffectiveIntensity, TargetIntensityScale), 0.35f, 1.25f);
  FS08WeatherSpotEvent Ev;
  Ev.BankId = BankId;
  Ev.GainMul = FMath::Clamp(BaseGain, 0.05f, 1.5f) * IntensityGain;
  Ev.LpfCutoffHz = LpfHz;
  Ev.bMuffled = S08Weather::IsMuffledEnclosure(MapSpec.Enclosure, LpfHz);
  OutState.SpotEvents.Add(MoveTemp(Ev));
  return true;
}

bool FS08WeatherController::CanEmitSubtitle(double NowS) const {
  return (NowS - LastSubtitleAtS) >= static_cast<double>(S08WeatherSpec::SubtitleThrottleSeconds);
}

void FS08WeatherController::NoteSubtitleEmitted(double NowS) { LastSubtitleAtS = NowS; }

void FS08WeatherController::Tick(float DeltaSeconds, double NowS, bool bReducedMotion, bool bFrozen,
                                 FS08WeatherFrameState& OutState) {
  using namespace S08WeatherPrivate;
  OutState = FS08WeatherFrameState();
  OutState.MapSlug = MapSpec.Slug;
  OutState.PresetId = TargetPreset.Id.IsEmpty() ? TEXT("clear") : TargetPreset.Id;
  OutState.Enclosure = MapSpec.Enclosure;
  OutState.bReducedMotion = bReducedMotion;
  OutState.bFrozen = bFrozen;
  bLastReducedMotion = bReducedMotion;
  bLastFrozen = bFrozen;
  OutState.bAllowCanopyPrecipitation =
      S08Weather::IsCanopyPrecipitationAllowed(MapSpec.Enclosure) && MapSpec.bAllowBoardCanopy;
  OutState.bWindowSlotsOnly = MapSpec.Enclosure == ES08WeatherEnclosure::IndoorWindowed;
  OutState.bUnderground = MapSpec.Enclosure == ES08WeatherEnclosure::Underground;
  OutState.LpfCutoffHz = S08Weather::EffectiveLpfHz(MapSpec);
  OutState.bMuffled = S08Weather::IsMuffledEnclosure(MapSpec.Enclosure, OutState.LpfCutoffHz);

  const float Dt = FMath::Max(0.0f, DeltaSeconds);
  if (BlendElapsedS < BlendDurationS) {
    BlendElapsedS = FMath::Min(BlendDurationS, BlendElapsedS + Dt);
  }
  const float RawT = BlendDurationS > KINDA_SMALL_NUMBER ? FMath::Clamp(BlendElapsedS / BlendDurationS, 0.0f, 1.0f) : 1.0f;
  const float T = RawT * RawT * (3.0f - 2.0f * RawT);  // smoothstep
  OutState.BlendAlpha = T;

  // Final Stand smooth ramp (+20% intensity over FinalStandBlendS, default 6.0 s).
  const float FinalTarget = bFinalStand ? 1.0f : 0.0f;
  const float FinalStep = Dt / FMath::Max(0.1f, FinalStandBlendS);
  if (FinalStandAlpha < FinalTarget) {
    FinalStandAlpha = FMath::Min(FinalTarget, FinalStandAlpha + FinalStep);
  } else if (FinalStandAlpha > FinalTarget) {
    FinalStandAlpha = FMath::Max(FinalTarget, FinalStandAlpha - FinalStep);
  }
  const float FinalBoostMul = 1.0f + S08WeatherSpec::FinalStandIntensityBoost * FinalStandAlpha;
  const float FinalIntervalScale = FMath::Lerp(1.0f, 0.75f, FinalStandAlpha);

  const float BaseIntensity = FMath::Lerp(FromIntensityScale, TargetIntensityScale, T);
  const bool bTargetIsClear = TargetPreset.Id.IsEmpty() || TargetPreset.Id == TEXT("clear");
  const bool bFromIsClear = FromPreset.Id.IsEmpty() || FromPreset.Id == TEXT("clear");
  const float ActiveWeight = FMath::Lerp(bFromIsClear ? 0.0f : 1.0f, bTargetIsClear ? 0.0f : 1.0f, T);
  OutState.EffectiveIntensity = FMath::Clamp(BaseIntensity * ActiveWeight * FinalBoostMul, 0.0f, 1.5f);
  OutState.bActive = OutState.EffectiveIntensity > KINDA_SMALL_NUMBER && (!bTargetIsClear || !bFromIsClear);

  // Interpolate ConceptPaste & lighting parameters (identity at clear/intensity 0).
  const float GradeWeight = FMath::Clamp(BaseIntensity * FinalBoostMul, 0.0f, 1.25f);
  const FS08WeatherConceptPasteSpec& CpA = FromPreset.ConceptPaste;
  const FS08WeatherConceptPasteSpec& CpB = TargetPreset.ConceptPaste;
  const FLinearColor RawTint = LerpColor(CpA.Tint, CpB.Tint, T);
  const float TintWeight = FMath::Clamp(GradeWeight, 0.0f, 1.12f);
  OutState.WeatherTint = FLinearColor(
      FMath::Clamp(FMath::Lerp(1.0f, RawTint.R, TintWeight), 0.45f, 1.25f),
      FMath::Clamp(FMath::Lerp(1.0f, RawTint.G, TintWeight), 0.45f, 1.25f),
      FMath::Clamp(FMath::Lerp(1.0f, RawTint.B, TintWeight), 0.45f, 1.25f), 1.0f);
  // Strict indoor isolation: indoor_windowed and underground rooms NEVER get exterior rain wetness or indoor mist!
  const bool bNoWetness = MapSpec.Enclosure == ES08WeatherEnclosure::IndoorWindowed ||
                          MapSpec.Enclosure == ES08WeatherEnclosure::Underground;
  OutState.WeatherWetness =
      bNoWetness ? 0.0f : FMath::Clamp(FMath::Lerp(CpA.Wetness, CpB.Wetness, T) * GradeWeight, 0.0f, 1.0f);
  OutState.WindMul = FMath::Lerp(1.0f, FMath::Lerp(CpA.WindMul, CpB.WindMul, T), FMath::Clamp(GradeWeight, 0.0f, 1.25f));
  const bool bNoSurroundMist =
      (MapSpec.Enclosure == ES08WeatherEnclosure::IndoorWindowed) ||
      (MapSpec.Enclosure == ES08WeatherEnclosure::SemiOpen && MapSpec.bHasPrecipEdges && MapSpec.PrecipEdges.IsEmpty());
  OutState.bSuppressSurroundMistTint = bNoSurroundMist;
  OutState.MistAdd = bNoSurroundMist
                         ? 0.0f
                         : FMath::Clamp(FMath::Lerp(CpA.MistAdd, CpB.MistAdd, T) * GradeWeight, 0.0f,
                                        S08WeatherSpec::MaxMistOpacity);
  OutState.MistPanMul = FMath::Lerp(CpA.MistPanMul, CpB.MistPanMul, T);
  OutState.bHasMistColor = CpA.bHasMistColor || CpB.bHasMistColor;
  OutState.MistColor = LerpColor(CpA.bHasMistColor ? CpA.MistColor : CpB.MistColor,
                                 CpB.bHasMistColor ? CpB.MistColor : CpA.MistColor, T);

  const FS08WeatherLightingSpec& LA = FromPreset.Lighting;
  const FS08WeatherLightingSpec& LB = TargetPreset.Lighting;
  const float LightBlendW = FMath::Clamp(GradeWeight, 0.0f, 1.0f);
  const float EncTintMul = FMath::Clamp(MapSpec.ConceptTintScale, 0.0f, 1.0f);
  OutState.WeatherTint = LerpColor(FLinearColor::White, OutState.WeatherTint, EncTintMul);
  OutState.WeatherTint.A = 1.0f;
  OutState.DirIntensityMul = FMath::Lerp(1.0f, FMath::Lerp(LA.DirIntensityMul, LB.DirIntensityMul, T), LightBlendW);
  OutState.DirTint = LerpColor(FLinearColor::White, LerpColor(LA.DirTint, LB.DirTint, T), LightBlendW * EncTintMul);
  OutState.SkyIntensityMul = FMath::Lerp(1.0f, FMath::Lerp(LA.SkyIntensityMul, LB.SkyIntensityMul, T), LightBlendW);
  OutState.SkyTint = LerpColor(FLinearColor::White, LerpColor(LA.SkyTint, LB.SkyTint, T), LightBlendW * EncTintMul);
  OutState.FogDensityMul = FMath::Lerp(1.0f, FMath::Lerp(LA.FogDensityMul, LB.FogDensityMul, T), FMath::Clamp(GradeWeight, 0.0f, 1.25f));
  OutState.FogDensityAdd = FMath::Lerp(LA.FogDensityAdd, LB.FogDensityAdd, T) * GradeWeight;
  OutState.bHasFogColor = LA.bHasFogColor || LB.bHasFogColor;
  OutState.FogColor = LerpColor(LA.bHasFogColor ? LA.FogColor : LB.FogColor,
                                LB.bHasFogColor ? LB.FogColor : LA.FogColor, T);
  OutState.FogStartDistanceUU =
      FMath::Max(FMath::Lerp(LA.FogStartDistanceUU, LB.FogStartDistanceUU, T), S08WeatherSpec::MinFogStartDistanceUU);
  // P1-1 WCAG 2.3.1: Reduced Motion & Frozen strictly lock LanternFlickerMul to 1.0 (never synthesize 4.2+ Hz flicker!).
  OutState.LanternFlickerMul =
      (bReducedMotion || bFrozen)
          ? 1.0f
          : FMath::Lerp(1.0f, FMath::Lerp(LA.LanternFlickerMul, LB.LanternFlickerMul, T),
                        FMath::Clamp(GradeWeight, 0.0f, 1.25f));
  OutState.MapNightEvAdd = FMath::Clamp(FMath::Lerp(LA.MapNightEvAdd, LB.MapNightEvAdd, T) * LightBlendW, -0.12f, 0.25f);
  const float MapTintW = FMath::Clamp(FMath::Lerp(LA.MapNightTintBlend, LB.MapNightTintBlend, T), 0.0f, 0.12f);
  OutState.MapTint = LerpColor(FLinearColor::White, LerpColor(LA.MapTint, LB.MapTint, T), LightBlendW * EncTintMul * MapTintW);

  // Audio state: support smooth exit-to-clear crossfade by keeping FromPreset.Audio.Beds while EffectiveIntensity ramps -> 0,
  // and allow Final Stand unclamped AudioIntensity up to 1.25 (genuine +2 dB climax swell).
  const bool bFadingOutToClear = bTargetIsClear && !bFromIsClear && OutState.bActive && !FromPreset.Audio.Beds.IsEmpty();
  if (OutState.bActive && (!TargetPreset.Audio.Beds.IsEmpty() || bFadingOutToClear)) {
    const FS08WeatherAudioSpec& ActiveAudio = !TargetPreset.Audio.Beds.IsEmpty() ? TargetPreset.Audio : FromPreset.Audio;
    OutState.AudioBeds = ActiveAudio.Beds;
    OutState.AudioIntensity = FMath::Clamp(OutState.EffectiveIntensity, 0.0f, 1.25f);
    const float DuckDb = ActiveAudio.BaseAmbDuckDb < -0.01f ? ActiveAudio.BaseAmbDuckDb : -4.0f;
    OutState.BaseAmbDuckLinear = S08Weather::DbToLinear(DuckDb);
  } else {
    OutState.AudioIntensity = 0.0f;
    OutState.BaseAmbDuckLinear = 1.0f;
  }

  // P0-1: Deterministic per-spot audio scheduler (WTH-BLIZZARD-GUST, DIO-ICE-CRACK, DIO-ELECTRIC-ZAP, etc.).
  if (OutState.bActive && !bFrozen && !bTargetIsClear && !TargetPreset.Audio.Spots.IsEmpty()) {
    const int32 NumSpots = TargetPreset.Audio.Spots.Num();
    if (NextSpotAtS.Num() != NumSpots) {
      NextSpotAtS.SetNum(NumSpots);
      for (int32 I = 0; I < NumSpots; ++I) {
        const float MinS = FMath::Max(2.0f, TargetPreset.Audio.Spots[I].MinS);
        const float MaxS = FMath::Max(MinS, TargetPreset.Audio.Spots[I].MaxS);
        NextSpotAtS[I] = NowS + static_cast<double>(Rng.FRandRange(MinS * 0.45f, MaxS * 0.75f) * FinalIntervalScale);
      }
    }
    for (int32 I = 0; I < NumSpots; ++I) {
      if (NowS >= NextSpotAtS[I]) {
        const FS08WeatherAudioSpot& Spot = TargetPreset.Audio.Spots[I];
        const float MinS = FMath::Max(2.0f, Spot.MinS);
        const float MaxS = FMath::Max(MinS, Spot.MaxS);
        NextSpotAtS[I] = NowS + static_cast<double>(Rng.FRandRange(MinS, MaxS) * FinalIntervalScale);
        if (!Spot.BankId.IsEmpty()) {
          FS08WeatherSpotEvent Ev;
          Ev.BankId = Spot.BankId;
          Ev.GainMul = FMath::Clamp(Spot.GainMul, 0.05f, 1.5f) * FMath::Clamp(OutState.EffectiveIntensity, 0.25f, 1.25f);
          Ev.LpfCutoffHz = OutState.LpfCutoffHz;
          Ev.bMuffled = OutState.bMuffled;
          OutState.SpotEvents.Add(MoveTemp(Ev));
        }
      }
    }
  } else {
    NextSpotAtS.Reset();
  }

  // P0-2 / P1-1: Decouple visual lightning flash (STRICTLY 0 under bReducedMotion, bFrozen, or underground)
  // from audible thunder (still plays muffled/distant underground & under bReducedMotion!).
  const bool bVisualFlashAllowed =
      OutState.bActive && !bReducedMotion && !bFrozen && MapSpec.Enclosure != ES08WeatherEnclosure::Underground &&
      MapSpec.bAllowLightningFlash;
  const bool bThunderAudioAllowed =
      OutState.bActive && !bFrozen && !bTargetIsClear &&
      (TargetPreset.Lightning.bEnabled || TargetPreset.Lightning.bAllowAudioThunder);

  if (!bVisualFlashAllowed) {
    OutState.WeatherFlash = 0.0f;
    ActiveFlashStartS = -1.0;
    ActiveFlashPeak = 0.0f;
  }

  if (bVisualFlashAllowed && ForcedFlash >= 0.0f) {
    const float Peak = FMath::Clamp(ForcedFlash, 0.0f, S08WeatherSpec::MaxFlashPeak) *
                       (MapSpec.Enclosure == ES08WeatherEnclosure::IndoorWindowed ? S08WeatherSpec::IndoorFlashScale : 1.0f);
    OutState.WeatherFlash = Peak;
    const float Norm = S08WeatherSpec::MaxFlashPeak > 0.0f ? FMath::Clamp(Peak / S08WeatherSpec::MaxFlashPeak, 0.0f, 1.0f) : 0.0f;
    OutState.SkyIntensityMul *= FMath::Lerp(1.0f, TargetPreset.Lightning.SkyPulseMul, Norm);
  } else if (bThunderAudioAllowed && ForcedFlash < 0.0f) {
    const FS08WeatherLightningSpec& Bolt = TargetPreset.Lightning;
    // Keep visual flash interval >= MinLightningIntervalS (12.0s photosensitivity guardrail) even under Final Stand.
    const float MinInt = FMath::Max(S08WeatherSpec::MinLightningIntervalS, Bolt.MinIntervalS * FinalIntervalScale);
    const float MaxInt = FMath::Max(MinInt, Bolt.MaxIntervalS * FinalIntervalScale);
    if (NextLightningAtS < 0.0) {
      NextLightningAtS = NowS + static_cast<double>(Rng.FRandRange(MinInt, MaxInt));
    }
    if (NowS >= NextLightningAtS) {
      NextLightningAtS = NowS + static_cast<double>(Rng.FRandRange(MinInt, MaxInt));
      if (bVisualFlashAllowed && Bolt.bEnabled) {
        ActiveFlashStartS = NowS;
        ActiveFlashDurationS = FMath::Clamp(Bolt.FlashDurationS, 0.04f, S08WeatherSpec::MaxFlashDurationS);
        ActiveFlashPeak = FMath::Clamp(Bolt.FlashPeak, 0.0f, S08WeatherSpec::MaxFlashPeak);
        ActiveSkyPulseMul = FMath::Clamp(Bolt.SkyPulseMul, 1.0f, S08WeatherSpec::MaxSkyPulseMul);
      }

      const float DistKm = Rng.FRandRange(FMath::Max(S08WeatherSpec::ThunderMinDistKm, Bolt.DistKmMin),
                                          FMath::Min(S08WeatherSpec::ThunderMaxDistKm, FMath::Max(Bolt.DistKmMin, Bolt.DistKmMax)));
      FS08WeatherThunderEvent Ev;
      Ev.DistKm = DistKm;
      Ev.DelayMs = S08Weather::ComputeThunderDelayMs(DistKm);
      const bool bForceDistant = MapSpec.Enclosure == ES08WeatherEnclosure::Underground;
      Ev.BankId = (!bForceDistant && DistKm < Bolt.CloseThresholdKm) ? TargetPreset.Audio.ThunderClose
                                                                     : TargetPreset.Audio.ThunderDist;
      if (Ev.BankId.IsEmpty()) {
        Ev.BankId = !TargetPreset.Audio.ThunderDist.IsEmpty() ? TargetPreset.Audio.ThunderDist : TargetPreset.Audio.ThunderClose;
      }
      Ev.LpfCutoffHz = S08Weather::EffectiveThunderLpfHz(MapSpec);
      Ev.bMuffled = S08Weather::IsMuffledEnclosure(MapSpec.Enclosure, Ev.LpfCutoffHz);
      Ev.bSpawnArc = bVisualFlashAllowed && Bolt.bEnabled && S08Weather::IsCanopyPrecipitationAllowed(MapSpec.Enclosure) &&
                     !Bolt.ArcSystem.IsEmpty() && Rng.FRand() <= Bolt.ArcChance;
      Ev.ArcSystem = Bolt.ArcSystem;
      Ev.bHasArcColor = Bolt.bHasArcColor;
      Ev.ArcColor = Bolt.ArcColor;
      Ev.ArcCornerIndex = Rng.RandRange(0, 3);
      // P1-4: Defer thunder accessibility subtitle until the delayed thunder actually plays (not on flash frame!).
      const double ThunderPlayAtS = NowS + static_cast<double>(Ev.DelayMs) * 0.001;
      if (CanEmitSubtitle(ThunderPlayAtS)) {
        Ev.bEmitSubtitle = true;
        NoteSubtitleEmitted(ThunderPlayAtS);
      }
      OutState.ThunderEvents.Add(MoveTemp(Ev));
    }
  }

  // Evaluate active lightning flash decay envelope across all presets (including forced thunder on non-storm presets).
  if (bVisualFlashAllowed && ForcedFlash < 0.0f && ActiveFlashStartS >= 0.0) {
    const double ElapsedFlash = NowS - ActiveFlashStartS;
    if (ElapsedFlash >= 0.0 && ElapsedFlash <= static_cast<double>(ActiveFlashDurationS)) {
      const float U = static_cast<float>(ElapsedFlash / FMath::Max(0.001, static_cast<double>(ActiveFlashDurationS)));
      const float Env = U < 0.25f ? (U / 0.25f) : FMath::Square(1.0f - (U - 0.25f) / 0.75f);
      OutState.WeatherFlash = FMath::Clamp(ActiveFlashPeak * Env, 0.0f, S08WeatherSpec::MaxFlashPeak);
      OutState.SkyIntensityMul *= FMath::Lerp(1.0f, ActiveSkyPulseMul, Env);
    } else if (ElapsedFlash > static_cast<double>(ActiveFlashDurationS)) {
      ActiveFlashStartS = -1.0;
      OutState.WeatherFlash = 0.0f;
    }
  }

  // Consume any queued switcher/test forced triggers cleanly through the real controller state machine.
  if (bPendingForcedThunder) {
    bPendingForcedThunder = false;
    ForceTriggerThunder(NowS, OutState, bReducedMotion, bFrozen);
  }
  if (bPendingForcedSpot) {
    bPendingForcedSpot = false;
    ForceTriggerSpot(NowS, OutState, bFrozen, /*bAllowFallback=*/true);
  }

  // Preset transition accessibility subtitle (throttled >= 20 s).
  if (OutState.bActive && !bTargetIsClear && TargetPreset.Id != LastNotifiedPreset) {
    LastNotifiedPreset = TargetPreset.Id;
    if (CanEmitSubtitle(NowS)) {
      OutState.SubtitleEventPreset = TargetPreset.Id;
      NoteSubtitleEmitted(NowS);
    }
  } else if (bTargetIsClear) {
    LastNotifiedPreset = TEXT("clear");
  }
}

// ---------------------------------------------------------------------------
// FS08WeatherRuntime (UE Niagara + Lighting + MapPlane + ConceptPaste adapter)
// ---------------------------------------------------------------------------

bool FS08WeatherRuntime::EnsureProfilesLoaded(const FString& PathOverride) {
  if (bProfilesLoaded && PathOverride.IsEmpty()) return true;
  bool bOvr = false;
  const FString Path = !PathOverride.IsEmpty() ? PathOverride : S08Weather::ResolvePath(bOvr);
  bProfilesOverride = !PathOverride.IsEmpty() || bOvr;
  if (!FPaths::FileExists(Path)) {
    bProfilesLoaded = false;
    ProfilesStatus = TEXT("absent");
    FS08Trace::Write(FString::Printf(TEXT("ARTPREVIEW weather profiles status=absent path=%s"), *Path));
    return false;
  }
  TArray<FString> Errors;
  if (!Profiles.LoadFile(Path, Errors)) {
    bProfilesLoaded = false;
    ProfilesStatus = TEXT("invalid");
    FS08Trace::Write(FString::Printf(TEXT("ARTPREVIEW weather profiles status=invalid errors=%d first=%s"), Errors.Num(),
                                     Errors.Num() ? *Errors[0] : TEXT("-")));
    return false;
  }
  bProfilesLoaded = true;
  ProfilesStatus = TEXT("ok");
  FS08Trace::Write(FString::Printf(TEXT("ARTPREVIEW weather profiles status=ok presets=%d anomalies=%d maps=%d source=%s"),
                                   Profiles.Presets.Num(), Profiles.Anomalies.Num(), Profiles.Maps.Num(),
                                   bProfilesOverride ? TEXT("override") : TEXT("pak")));
  return true;
}

void FS08WeatherRuntime::CaptureLightBase(const TArray<TObjectPtr<AActor>>& ArtLights) {
  BaseSnapshot.bLightsCaptured = false;
  BaseSnapshot.bHasFog = false;
  for (AActor* Actor : ArtLights) {
    if (!Actor) continue;
    if (ADirectionalLight* Dir = Cast<ADirectionalLight>(Actor)) {
      if (UDirectionalLightComponent* C = Cast<UDirectionalLightComponent>(Dir->GetLightComponent())) {
        BaseSnapshot.DirIntensity = C->Intensity;
        BaseSnapshot.DirColor = C->GetLightColor();
        BaseSnapshot.bLightsCaptured = true;
      }
    } else if (ASkyLight* Sky = Cast<ASkyLight>(Actor)) {
      if (USkyLightComponent* C = Sky->GetLightComponent()) {
        BaseSnapshot.SkyIntensity = C->Intensity;
        BaseSnapshot.SkyColor = C->GetLightColor();
        BaseSnapshot.bLightsCaptured = true;
      }
    } else if (AExponentialHeightFog* Fog = Cast<AExponentialHeightFog>(Actor)) {
      if (UExponentialHeightFogComponent* C = Fog->GetComponent()) {
        BaseSnapshot.bHasFog = true;
        BaseSnapshot.FogDensity = C->FogDensity;
        BaseSnapshot.FogColor = C->FogInscatteringLuminance;
        BaseSnapshot.FogStartDistance = C->StartDistance;
      }
    }
  }
}

void FS08WeatherRuntime::CaptureMapGradeBase(UMaterialInstanceDynamic* MapPlaneMaterial,
                                             const FS08LightProfile* LightProfile) {
  BaseSnapshot.bMapGradeCaptured = false;
  if (!MapPlaneMaterial) return;
  float Ev = 0.0f;
  FLinearColor NightTint = FLinearColor::White;
  FLinearColor MaskInvTint = FLinearColor::White;
  float MaskSat = 1.0f;
  MapPlaneMaterial->GetScalarParameterValue(FHashedMaterialParameterInfo(S08MapSurfaceSpec::ParamNightEV), Ev);
  MapPlaneMaterial->GetVectorParameterValue(FHashedMaterialParameterInfo(S08MapSurfaceSpec::ParamNightTint), NightTint);
  MapPlaneMaterial->GetVectorParameterValue(FHashedMaterialParameterInfo(S08MapSurfaceSpec::ParamMaskInverseTint),
                                            MaskInvTint);
  MapPlaneMaterial->GetScalarParameterValue(FHashedMaterialParameterInfo(S08MapSurfaceSpec::ParamMaskSaturation), MaskSat);
  if (LightProfile && LightProfile->MapGrade.bSet) {
    Ev = LightProfile->MapGrade.NightEV;
    if (LightProfile->MapGrade.bHasTint) NightTint = LightProfile->MapGrade.NightTint;
    MaskInvTint = LightProfile->MapGrade.MaskInverseTint;
    MaskSat = LightProfile->MapGrade.MaskSaturation;
  }
  BaseSnapshot.MapNightEV = Ev;
  BaseSnapshot.MapNightTint = NightTint;
  BaseSnapshot.MapMaskInverseTint = MaskInvTint;
  BaseSnapshot.MapMaskSaturation = MaskSat;
  BaseSnapshot.bMapGradeCaptured = true;
}

void FS08WeatherRuntime::ConfigureForBoard(const FString& MapSlugOrProfile, const FVector2D& FrameHalf,
                                           const FString& GameId, const FString& UserWeatherMode,
                                           const FString& CliOverride, bool bInBench, bool bReducedMotion,
                                           bool bFrozen) {
  bBenchMode = bInBench;
  bLastFrozen = bFrozen;
  if (FrameHalf.X > 0.0 && FrameHalf.Y > 0.0) EffectiveFrameHalf = FrameHalf;
  if (!EnsureProfilesLoaded()) {
    ClearEmitters();
    Controller.Reset();
    return;
  }

  // In -Bench without an explicit -S08Weather= flag or LiveTune override, keep weather strictly 'clear' so existing
  // -Bench visual regression baselines stay bit-for-bit identical!
  FString EffectiveCli = CliOverride;
  FString DecisionSourceOverride;
  if (bInBench && EffectiveCli.IsEmpty() && !bLiveTuneOverride) {
    EffectiveCli = TEXT("clear");
    DecisionSourceOverride = TEXT("bench-clear");
  }

  const FS08WeatherMatchDecision Decision =
      S08Weather::ResolveMatchWeather(Profiles, MapSlugOrProfile, GameId, UserWeatherMode, EffectiveCli);
  ActiveSource = !DecisionSourceOverride.IsEmpty() ? DecisionSourceOverride : Decision.Source;

  // P1-9: Re-seed controller whenever map, GameId, or deterministic seed changes (prevents stale menu-handover seed & FinalStand).
  const bool bSameSession = Controller.IsConfigured() && Controller.GetMapSlug() == Decision.MapSlug &&
                            LastSeed == Decision.Seed && LastGameId == GameId;
  if (!bSameSession) {
    ClearEmitters();
    Controller.Configure(Profiles, Decision.MapSlug, Decision.Seed);
    LastSeed = Decision.Seed;
    LastGameId = GameId;
  }
  if (!bLiveTuneOverride) {
    bWeatherDisabled = Decision.bDisabled;
    Controller.SetTargetPreset(Profiles, Decision.PresetId, S08WeatherSpec::DefaultBlendSeconds,
                               Decision.bDisabled ? 0.0f : Decision.IntensityScale, /*bInstant=*/true);
  }
  SpawnedVisualKey.Reset();
  bRenderDirty = true;

  FS08Trace::Write(S08Weather::FormatTraceLine(
      Controller.GetMapSlug(), Controller.GetTargetPresetId(), Controller.GetEnclosure(), Controller.GetEffectiveLpfHz(),
      LiveTuneReducedMotion.Get(bReducedMotion), Controller.GetIntensityScale(), bFrozen, ActiveSource));
}

bool FS08WeatherRuntime::SetLiveTuneWeather(const FString& PresetOrMode, float IntensityScale, float ForcedFlash,
                                            int32 ReducedMotionOverride, int32 FinalStandOverride, bool bInstant) {
  if (!EnsureProfilesLoaded() || !Controller.IsConfigured()) return false;
  bLiveTuneOverride = true;
  ActiveSource = TEXT("livetune");

  if (ReducedMotionOverride >= 0) {
    LiveTuneReducedMotion = (ReducedMotionOverride != 0);
  }
  if (FinalStandOverride >= 0) {
    Controller.SetFinalStand(FinalStandOverride != 0);
  }
  if (ForcedFlash >= 0.0f) {
    Controller.SetForcedFlash(ForcedFlash);
  } else {
    Controller.SetForcedFlash(-1.0f);
  }

  FString Target = PresetOrMode.TrimStartAndEnd().ToLower();
  float TargetIntensity = IntensityScale >= 0.0f ? IntensityScale : 1.0f;
  bWeatherDisabled = (Target == TEXT("off"));
  if (Target == TEXT("off")) {
    Target = TEXT("clear");
    TargetIntensity = 0.0f;
  } else if (Target == TEXT("default") || Target == TEXT("auto")) {
    const FS08WeatherMapSpec& Map = Controller.GetMapSpec();
    Target = !Map.DefaultPreset.IsEmpty() ? Map.DefaultPreset : TEXT("clear");
  } else if (Target.IsEmpty()) {
    Target = Controller.GetTargetPresetId();
  }
  if (Profiles.FindPreset(Target) == nullptr) {
    return false;
  }
  Controller.SetTargetPreset(Profiles, Target, bInstant ? 0.0f : S08WeatherSpec::DefaultBlendSeconds, TargetIntensity,
                             bInstant);
  SpawnedVisualKey.Reset();
  bRenderDirty = true;

  FS08Trace::Write(S08Weather::FormatTraceLine(
      Controller.GetMapSlug(), Controller.GetTargetPresetId(), Controller.GetEnclosure(), Controller.GetEffectiveLpfHz(),
      LiveTuneReducedMotion.Get(false), Controller.GetIntensityScale(), bLastFrozen, ActiveSource));
  return true;
}

bool FS08WeatherRuntime::SetSwitcherWeather(const FString& PresetOrMode, float BlendSeconds, float IntensityScale,
                                            int32 ReducedMotionOverride, int32 FinalStandOverride, bool bInstant,
                                            float FinalStandBlendSeconds) {
  if (!EnsureProfilesLoaded() || !Controller.IsConfigured()) return false;

  if (ReducedMotionOverride >= 0) {
    LiveTuneReducedMotion = (ReducedMotionOverride != 0);
  }
  if (FinalStandOverride >= 0) {
    Controller.SetFinalStand(FinalStandOverride != 0, FinalStandBlendSeconds);
  }

  const FString Raw = PresetOrMode.TrimStartAndEnd().ToLower();
  const float EffectiveBlend = bInstant ? 0.0f : FMath::Max(0.1f, BlendSeconds);
  if (Raw == TEXT("auto")) {
    bLiveTuneOverride = false;
    if (ReducedMotionOverride < 0) LiveTuneReducedMotion.Reset();
    const FS08WeatherMatchDecision Decision =
        S08Weather::ResolveMatchWeather(Profiles, Controller.GetMapSlug(), LastGameId, TEXT("auto"), TEXT("auto"));
    bWeatherDisabled = Decision.bDisabled;
    ActiveSource = Decision.Source;
    Controller.SetTargetPreset(Profiles, Decision.PresetId, EffectiveBlend,
                               Decision.bDisabled ? 0.0f : Decision.IntensityScale, bInstant);
    bRenderDirty = true;
    FS08Trace::Write(S08Weather::FormatTraceLine(
        Controller.GetMapSlug(), Controller.GetTargetPresetId(), Controller.GetEnclosure(),
        Controller.GetEffectiveLpfHz(), LiveTuneReducedMotion.Get(LastState.bReducedMotion),
        Controller.GetIntensityScale(), bLastFrozen, ActiveSource));
    return true;
  }

  bLiveTuneOverride = true;
  ActiveSource = Raw == TEXT("off") ? TEXT("switcher-off") : TEXT("switcher");
  FString Target = Raw;
  float TargetIntensity = IntensityScale >= 0.0f ? IntensityScale : 1.0f;
  if (Raw == TEXT("off")) {
    bWeatherDisabled = true;
    Target = TEXT("clear");
    TargetIntensity = 0.0f;
  } else if (Raw == TEXT("default")) {
    bWeatherDisabled = false;
    const FS08WeatherMapSpec& Map = Controller.GetMapSpec();
    Target = !Map.DefaultPreset.IsEmpty() ? Map.DefaultPreset : TEXT("clear");
  } else if (Raw.IsEmpty()) {
    Target = Controller.GetTargetPresetId();
    if (bWeatherDisabled) TargetIntensity = 0.0f;
  } else {
    bWeatherDisabled = false;
  }

  if (Profiles.FindPreset(Target) == nullptr) {
    return false;
  }
  const FString PrevTarget = Controller.GetTargetPresetId();
  const bool bKeepForSmoothFadeOut = !bInstant && (Target == TEXT("clear") || Raw == TEXT("off"));
  Controller.SetTargetPreset(Profiles, Target, EffectiveBlend, TargetIntensity, bInstant);
  if (!bKeepForSmoothFadeOut && (bInstant || Target != PrevTarget)) {
    SpawnedVisualKey.Reset();
  }
  bRenderDirty = true;
  FS08Trace::Write(S08Weather::FormatTraceLine(
      Controller.GetMapSlug(), Controller.GetTargetPresetId(), Controller.GetEnclosure(), Controller.GetEffectiveLpfHz(),
      LiveTuneReducedMotion.Get(LastState.bReducedMotion), Controller.GetIntensityScale(), bLastFrozen, ActiveSource));
  return true;
}

bool FS08WeatherRuntime::CyclePreset(int32 Delta, float BlendSeconds) {
  if (!EnsureProfilesLoaded() || !Controller.IsConfigured()) return false;
  TArray<FString> Ring = GetAllowedPresetsForActiveMap();
  if (!Ring.Contains(TEXT("clear"))) Ring.Add(TEXT("clear"));
  Ring.Add(TEXT("off"));
  if (Ring.IsEmpty()) return false;

  const FString Current = bWeatherDisabled ? FString(TEXT("off")) : Controller.GetTargetPresetId();
  int32 Idx = Ring.IndexOfByKey(Current);
  if (Idx == INDEX_NONE) Idx = 0;
  const int32 Step = Delta >= 0 ? 1 : -1;
  const int32 NextIdx = (Idx + Step + Ring.Num()) % Ring.Num();
  return SetSwitcherWeather(Ring[NextIdx], BlendSeconds);
}

bool FS08WeatherRuntime::QueueForcedThunder() {
  if (!Controller.IsConfigured() || bLastFrozen) return false;
  Controller.QueueForcedThunder();
  return true;
}

bool FS08WeatherRuntime::QueueForcedSpot() {
  if (!Controller.IsConfigured() || bLastFrozen) return false;
  Controller.QueueForcedSpot();
  return true;
}

void FS08WeatherRuntime::SetFinalStand(bool bEnabled, float CustomBlendSeconds) {
  if (Controller.IsConfigured()) Controller.SetFinalStand(bEnabled, CustomBlendSeconds);
}

void FS08WeatherRuntime::ApplyUserMode(const FString& GameId, const FString& UserWeatherMode,
                                       const FString& CliOverride, bool bInBench) {
  if (!bProfilesLoaded || !Controller.IsConfigured() || bLiveTuneOverride) return;
  FString EffectiveCli = CliOverride;
  if (bInBench && EffectiveCli.IsEmpty()) EffectiveCli = TEXT("clear");
  const FS08WeatherMatchDecision Decision =
      S08Weather::ResolveMatchWeather(Profiles, Controller.GetMapSlug(), GameId, UserWeatherMode, EffectiveCli);
  bWeatherDisabled = Decision.bDisabled;
  ActiveSource = Decision.Source;
  Controller.SetTargetPreset(Profiles, Decision.PresetId, S08WeatherSpec::DefaultBlendSeconds,
                             Decision.bDisabled ? 0.0f : Decision.IntensityScale, /*bInstant=*/false);
  // P1-2: Do NOT wipe SpawnedVisualKey unconditionally here so transitioning to 'clear'/'off' smoothly fades existing
  // emitters over DefaultBlendSeconds instead of popping them out on Frame 1.
  bRenderDirty = true;
}

void FS08WeatherRuntime::ClearEmitters() {
  for (FSpawnedEmitter& E : Emitters) {
    if (UNiagaraComponent* C = E.Component.Get()) {
      C->DeactivateImmediate();
      C->DestroyComponent();
    }
  }
  Emitters.Reset();
  for (FActiveArc& A : ActiveArcs) {
    if (UNiagaraComponent* C = A.Component.Get()) {
      C->DeactivateImmediate();
      C->DestroyComponent();
    }
  }
  ActiveArcs.Reset();
  SpawnedVisualKey.Reset();
  bEmitterParamsCacheValid = false;
  LastEmitterParamsIntensity = -1.0f;
  bLastEmitterParamsReducedMotion = false;
}

void FS08WeatherRuntime::Clear() {
  ClearEmitters();
  Controller.Reset();
  LastState = FS08WeatherFrameState();
  BaseSnapshot = FBaseRenderSnapshot();
  LastSeed = 0;
  LastGameId.Reset();
  bLiveTuneOverride = false;
  LiveTuneReducedMotion.Reset();
  bRenderDirty = false;
  bWeatherDisabled = false;
  ThunderTriggerCount = 0;
  SpotTriggerCount = 0;
  LastThunderBank.Reset();
  LastThunderDelayMs = 0;
  LastSpotBank.Reset();
  EmitterParamUpdatesApplied = 0;
  EmitterParamUpdatesSkipped = 0;
  EmitterRebuildCount = 0;
}

TArray<FString> FS08WeatherRuntime::GetAllowedPresetsForActiveMap() const {
  return Controller.GetAllowedPresetsForActiveMap();
}

FS08WeatherLiveStats FS08WeatherRuntime::GetLiveStats() const {
  FS08WeatherLiveStats Stats;
  Stats.bConfigured = Controller.IsConfigured();
  Stats.MapSlug = Controller.IsConfigured() ? Controller.GetMapSlug() : LastState.MapSlug;
  Stats.PresetId = bWeatherDisabled ? FString(TEXT("off"))
                                    : (Controller.IsConfigured() ? Controller.GetTargetPresetId() : LastState.PresetId);
  Stats.Source = ActiveSource;
  Stats.Enclosure = Controller.IsConfigured() ? Controller.GetEnclosure() : LastState.Enclosure;
  Stats.bActive = LastState.bActive;
  Stats.bDisabled = bWeatherDisabled;
  Stats.bReducedMotion = LiveTuneReducedMotion.Get(LastState.bReducedMotion);
  Stats.bFrozen = bLastFrozen || LastState.bFrozen;
  Stats.bFinalStand = Controller.IsConfigured() && Controller.IsFinalStand();
  Stats.bAllowBoardCanopy = Controller.IsConfigured() && Controller.GetMapSpec().bAllowBoardCanopy &&
                            S08Weather::IsCanopyPrecipitationAllowed(Stats.Enclosure);
  Stats.LpfCutoffHz = Controller.IsConfigured() ? Controller.GetEffectiveLpfHz() : LastState.LpfCutoffHz;
  Stats.bLpfEnabled = S08Weather::IsMuffledEnclosure(Stats.Enclosure, Stats.LpfCutoffHz);
  Stats.EffectiveIntensity = LastState.EffectiveIntensity;
  Stats.BlendAlpha = LastState.BlendAlpha;
  Stats.WeatherFlash = LastState.WeatherFlash;
  Stats.LanternFlickerMul = LastState.LanternFlickerMul;
  Stats.EmitterCount = ActiveEmitterCount();
  Stats.CanopyEmitterCount = ActiveCanopyEmitterCount();
  Stats.LiveParticleCount = ActiveLiveParticleCount();
  Stats.ActiveArcCount = ActiveArcs.Num();
  Stats.ThunderTriggerCount = ThunderTriggerCount;
  Stats.SpotTriggerCount = SpotTriggerCount;
  Stats.LastThunderBank = LastThunderBank;
  Stats.LastThunderDelayMs = LastThunderDelayMs;
  Stats.LastSpotBank = LastSpotBank;
  Stats.AudioBeds = LastState.AudioBeds;
  Stats.AllowedPresets = GetAllowedPresetsForActiveMap();
  return Stats;
}

int32 FS08WeatherRuntime::ActiveEmitterCount() const {
  int32 N = 0;
  for (const FSpawnedEmitter& E : Emitters) {
    if (E.Component.IsValid()) ++N;
  }
  return N;
}

int32 FS08WeatherRuntime::ActiveCanopyEmitterCount() const {
  int32 N = 0;
  for (const FSpawnedEmitter& E : Emitters) {
    if (E.bIsCanopy && E.Component.IsValid()) ++N;
  }
  return N;
}

int32 FS08WeatherRuntime::ActiveLiveParticleCount() const {
  int32 Total = 0;
  for (const FSpawnedEmitter& E : Emitters) {
    if (const UNiagaraComponent* C = E.Component.Get()) {
      Total += S08WeatherPrivate::LiveParticlesOfComponent(*C);
    }
  }
  for (const FActiveArc& A : ActiveArcs) {
    if (const UNiagaraComponent* C = A.Component.Get()) {
      Total += S08WeatherPrivate::LiveParticlesOfComponent(*C);
    }
  }
  return Total;
}

FString FS08WeatherRuntime::SummaryString() const {
  return S08Weather::FormatTraceLine(LastState.MapSlug, LastState.PresetId, LastState.Enclosure, LastState.LpfCutoffHz,
                                     LastState.bReducedMotion, LastState.EffectiveIntensity, LastState.bFrozen,
                                     ActiveSource);
}

void FS08WeatherRuntime::SpawnEmitterInstance(AActor& Owner, USceneComponent* Root, const FS08WeatherVfxLayer& Layer,
                                              const FString& Tag, const FVector& Loc, float YawDeg, float RateScale,
                                              float AlphaOverride, bool bIsCanopy, bool bReducedMotion, bool bFrozen,
                                              int32 SeedOffset, float ExplicitSphereRadius,
                                              const FVector& ExplicitBoxExtent) {
  using namespace S08WeatherPrivate;
  const FString EffectiveSystemPath =
      (bReducedMotion && !Layer.ReducedMotionFallbackSystem.IsEmpty()) ? Layer.ReducedMotionFallbackSystem : Layer.System;
  if (EffectiveSystemPath.IsEmpty()) return;
  const FString Pkg = PackageOf(EffectiveSystemPath);
  const bool bMayExist = FPlatformProperties::RequiresCookedData() || FPackageName::DoesPackageExist(Pkg);
  UNiagaraSystem* System =
      bMayExist ? LoadObject<UNiagaraSystem>(nullptr, *ObjectPathOf(EffectiveSystemPath), nullptr, LOAD_NoWarn) : nullptr;
  if (!System) {
    FS08Trace::Write(FString::Printf(TEXT("ARTPREVIEW weather vfx missing tag=%s system=%s"), *Tag, *EffectiveSystemPath));
    return;
  }
  USceneComponent* Attach = Root ? Root : Owner.GetRootComponent();
  const FName CompName = MakeUniqueObjectName(&Owner, UNiagaraComponent::StaticClass(),
                                              FName(*(TEXT("WeatherFx_") + SafeCompName(Tag))));
  UNiagaraComponent* Comp = NewObject<UNiagaraComponent>(&Owner, CompName);
  Comp->SetAutoActivate(false);
  Comp->SetAsset(System);
  if (Attach) Comp->SetupAttachment(Attach);
  Comp->SetRelativeLocation(Loc);
  Comp->SetRelativeRotation(FRotator(0.0f, YawDeg, 0.0f));
  Comp->SetCollisionEnabled(ECollisionEnabled::NoCollision);
  Comp->SetCanEverAffectNavigation(false);
  Comp->SetCastShadow(false);
  // Critical: bypass NET_UM_Board MaxSystemInstances=6 scalability culling so weather emitters stay active alongside EnvLayout FX!
  Comp->SetAllowScalability(false);
  Comp->SetRandomSeedOffset(SeedOffset);

  const bool bIsRain = IsRainSystem(EffectiveSystemPath);
  const bool bIsSnow = IsSnowSystem(EffectiveSystemPath);
  const bool bIsPrecip = bIsRain || bIsSnow;
  const float SystemDefaultRate =
      Layer.SpawnRate > 0.0f ? Layer.SpawnRate : DefaultSpawnRateForSystem(EffectiveSystemPath);
  const float BaseRate = FMath::Max(1.0f, SystemDefaultRate * Layer.SpawnRateMul * RateScale);
  const float AlphaCap =
      bIsCanopy ? FMath::Min(Layer.CanopyAlphaMax,
                             bIsRain ? S08WeatherSpec::MaxCanopyAlphaRain : S08WeatherSpec::MaxCanopyAlphaSnow)
                : 1.0f;
  const float EffectiveAlpha = FMath::Clamp(FMath::Min(AlphaOverride, AlphaCap), 0.0f, 1.0f);
  const float EffectiveRate = bReducedMotion ? BaseRate * FMath::Clamp(Layer.ReducedMotionMul, 0.0f, 1.0f) : BaseRate;
  const FVector EffectiveWind = bReducedMotion ? (Layer.WindVec * 0.45f) : Layer.WindVec;
  // Slightly brighter perimeter rain/snow streaks improve readability at K1 while keeping canopy strictly alpha-capped.
  const float ColorBoost = (!bIsCanopy && bIsPrecip) ? 1.25f : 1.0f;
  const FLinearColor EffectiveColor(Layer.Color.R * ColorBoost, Layer.Color.G * ColorBoost, Layer.Color.B * ColorBoost,
                                    Layer.Color.A);

  const float FallbackRadius = bIsCanopy ? FMath::Clamp(static_cast<float>(EffectiveFrameHalf.X * 0.65), 200.0f, 270.0f)
                               : Tag.StartsWith(TEXT("win_"))   ? 42.0f
                               : Tag.StartsWith(TEXT("water_")) ? 45.0f
                               : bIsPrecip                      ? 165.0f
                               : IsFogSystem(EffectiveSystemPath) ? 60.0f
                                                                  : 82.0f;
  const float SphereRadius = ExplicitSphereRadius > 1.0f ? ExplicitSphereRadius : FallbackRadius;

  // BUG-LIVE-09: cache bHasUserAlpha once at emitter spawn time instead of scanning parameter store every tick.
  const bool bCachedUserAlpha = SystemHasUserAlpha(*System);
  // Bind User.* parameters BEFORE RegisterComponent() (exact S08EnvLayout pattern) so initial tick uses overrides.
  ApplyWeatherNiagaraParams(*Comp, *System, EffectiveRate, EffectiveAlpha, Layer.Scale, Layer.bHasColor, EffectiveColor,
                            Layer.bHasWindVec, EffectiveWind, SphereRadius, ExplicitBoxExtent,
                            TOptional<bool>(bCachedUserAlpha));
  Comp->RegisterComponent();
  Comp->Activate(true);
  Comp->AdvanceSimulation(S08WeatherSpec::BenchSimTicks, S08WeatherSpec::BenchSimDeltaS);

  if (bFrozen) {
    // Use time dilation 0 (NOT SetPaused) so late PSO-precached scene proxies still receive render data (S08EnvLayout P7c).
    Comp->SetCustomTimeDilation(0.0f);
  }

  FSpawnedEmitter Entry;
  Entry.Component = Comp;
  Entry.SystemPath = EffectiveSystemPath;
  Entry.Role = Layer.Zone;
  Entry.bIsCanopy = bIsCanopy;
  Entry.bIsRain = bIsRain;
  Entry.BaseSpawnRate = BaseRate;
  Entry.BaseAlpha = Layer.Alpha;
  Entry.AlphaCap = AlphaCap;
  Entry.BaseScale = Layer.Scale;
  Entry.Color = EffectiveColor;
  Entry.bHasColor = Layer.bHasColor;
  Entry.WindVec = Layer.WindVec;
  Entry.bHasWindVec = Layer.bHasWindVec;
  Entry.ReducedMotionMul = Layer.ReducedMotionMul;
  Entry.bHasUserAlpha = bCachedUserAlpha;
  Emitters.Add(MoveTemp(Entry));
}

void FS08WeatherRuntime::SpawnLightningArc(AActor& Owner, USceneComponent* Root, const FString& SystemPath,
                                           int32 CornerIndex, bool bHasColor, const FLinearColor& Color, bool bFrozen) {
  using namespace S08WeatherPrivate;
  if (SystemPath.IsEmpty() || bFrozen) return;
  const FString Pkg = PackageOf(SystemPath);
  const bool bMayExist = FPlatformProperties::RequiresCookedData() || FPackageName::DoesPackageExist(Pkg);
  UNiagaraSystem* System =
      bMayExist ? LoadObject<UNiagaraSystem>(nullptr, *ObjectPathOf(SystemPath), nullptr, LOAD_NoWarn) : nullptr;
  if (!System) return;
  const float Signs[4][2] = {{-1.0f, -1.0f}, {1.0f, -1.0f}, {-1.0f, 1.0f}, {1.0f, 1.0f}};
  const int32 Idx = FMath::Clamp(CornerIndex, 0, 3);
  const FVector Loc(Signs[Idx][0] * (EffectiveFrameHalf.X + 100.0), Signs[Idx][1] * (EffectiveFrameHalf.Y + 80.0),
                    130.0);
  USceneComponent* Attach = Root ? Root : Owner.GetRootComponent();
  const FName CompName = MakeUniqueObjectName(&Owner, UNiagaraComponent::StaticClass(), TEXT("WeatherLightningArc"));
  UNiagaraComponent* Comp = NewObject<UNiagaraComponent>(&Owner, CompName);
  Comp->SetAutoActivate(false);
  Comp->SetAsset(System);
  if (Attach) Comp->SetupAttachment(Attach);
  Comp->SetRelativeLocation(Loc);
  Comp->SetCollisionEnabled(ECollisionEnabled::NoCollision);
  Comp->SetCanEverAffectNavigation(false);
  Comp->SetCastShadow(false);
  Comp->SetAllowScalability(false);
  Comp->SetRandomSeedOffset(static_cast<int32>(FCrc::StrCrc32(*Controller.GetMapSlug()) + CornerIndex * 97));
  const FLinearColor ArcTint = bHasColor ? Color : FLinearColor(0.75f, 0.88f, 1.0f, 1.0f);
  ApplyWeatherNiagaraParams(*Comp, *System, 22.0f, 0.95f, 1.0f, true, ArcTint, false, FVector::ZeroVector);
  Comp->RegisterComponent();
  Comp->Activate(true);

  FActiveArc Arc;
  Arc.Component = Comp;
  Arc.AgeS = 0.0f;
  Arc.DurationS = S08WeatherSpec::LightningArcDurationS;
  ActiveArcs.Add(MoveTemp(Arc));
}

void FS08WeatherRuntime::RebuildEmitters(AActor& Owner, USceneComponent* Root, const FS08WeatherPresetSpec& VisualPreset,
                                         bool bReducedMotion, bool bFrozen) {
  using namespace S08WeatherPrivate;
  ClearEmitters();
  if (!Controller.IsConfigured()) return;
  const FS08WeatherPresetSpec& Preset = VisualPreset;
  const FS08WeatherMapSpec& Map = Controller.GetMapSpec();
  if (Preset.Id.IsEmpty() || Preset.Id == TEXT("clear")) {
    return;
  }
  ++EmitterRebuildCount;

  const float FrameScaleX = FMath::Clamp(static_cast<float>(EffectiveFrameHalf.X / 469.7), 0.75f, 1.6f);
  const float FrameScaleY = FMath::Clamp(static_cast<float>(EffectiveFrameHalf.Y / 312.7), 0.75f, 1.6f);
  const float FramePerimScale = 0.5f * (FrameScaleX + FrameScaleY);
  const bool bWideMap = EffectiveFrameHalf.X > 500.0;
  const bool bCanopyAllowed = S08Weather::IsCanopyPrecipitationAllowed(Map.Enclosure) && Map.bAllowBoardCanopy;
  const int32 BaseSeed = static_cast<int32>(FCrc::StrCrc32(*(Map.Slug + TEXT("|") + Preset.Id)));

  for (int32 LayerIdx = 0; LayerIdx < Preset.Vfx.Num(); ++LayerIdx) {
    const FS08WeatherVfxLayer& Layer = Preset.Vfx[LayerIdx];
    const bool bIsPrecip = S08Weather::IsPrecipitationSystem(Layer.System);
    const bool bIsFog = IsFogSystem(Layer.System);
    const bool bIsWind = IsWindDebrisSystem(Layer.System);
    if (Layer.Zone == ES08WeatherVfxZone::Lightning) continue;  // one-shots triggered by ThunderEvents
    // Strict underground isolation: ONLY bUndergroundSafe mist/dust layers allowed underground.
    if (Map.Enclosure == ES08WeatherEnclosure::Underground && !Layer.bUndergroundSafe) continue;

    // Water ripples: tightly fit & tile within each waterBounds.extent at Z=+6 (never hardcoded 110uu sphere!).
    if (Layer.Zone == ES08WeatherVfxZone::WaterOnly) {
      if (!Map.bHasWater || Map.Enclosure == ES08WeatherEnclosure::IndoorWindowed ||
          Map.Enclosure == ES08WeatherEnclosure::Underground) {
        continue;
      }
      if (!Map.WaterBounds.IsEmpty()) {
        struct FWaterTile {
          FVector Loc;
          float Radius = 30.0f;
          FVector BoxExtent = FVector::ZeroVector;
          FString Name;
        };
        TArray<FWaterTile> Tiles;
        const int32 MaxZones = FMath::Min(6, Map.WaterBounds.Num());
        for (int32 W = 0; W < MaxZones; ++W) {
          const FS08WeatherWaterBound& B = Map.WaterBounds[W];
          const float Ex = FMath::Max(12.0f, static_cast<float>(B.Extent.X));
          const float Ey = FMath::Max(12.0f, static_cast<float>(B.Extent.Y));
          const float MinExt = FMath::Min(Ex, Ey);
          const float MaxExt = FMath::Max(Ex, Ey);
          const float TileRadius = FMath::Clamp(MinExt * 0.72f, 14.0f, 85.0f);
          const int32 NumTiles =
              (MaxExt > MinExt * 1.55f)
                  ? FMath::Clamp(FMath::RoundToInt(MaxExt / FMath::Max(MinExt * 1.15f, 22.0f)), 1, 4)
                  : 1;
          const bool bMajorX = Ex >= Ey;
          const float Span = FMath::Max(0.0f, MaxExt - TileRadius);
          for (int32 TIdx = 0; TIdx < NumTiles; ++TIdx) {
            const float Frac = NumTiles > 1 ? ((static_cast<float>(TIdx) / static_cast<float>(NumTiles - 1)) * 2.0f - 1.0f) : 0.0f;
            FVector Pt = B.Center;
            if (bMajorX) Pt.X += Frac * Span;
            else Pt.Y += Frac * Span;
            Pt.Z = 6.0;
            FWaterTile Tile;
            Tile.Loc = Pt;
            Tile.Radius = TileRadius;
            Tile.BoxExtent = FVector(bMajorX ? FMath::Max(TileRadius, Ex / NumTiles) : Ex,
                                     bMajorX ? Ey : FMath::Max(TileRadius, Ey / NumTiles), 0.5f);
            Tile.Name = FString::Printf(TEXT("water_%d_%d_%d"), LayerIdx, W, TIdx);
            Tiles.Add(MoveTemp(Tile));
          }
        }
        const int32 TileCount = FMath::Max(1, Tiles.Num());
        const float PerTileRateScale = FMath::Clamp(1.35f / static_cast<float>(TileCount), 0.20f, 0.75f);
        for (int32 T = 0; T < Tiles.Num(); ++T) {
          SpawnEmitterInstance(Owner, Root, Layer, Tiles[T].Name, Tiles[T].Loc, 0.0f, PerTileRateScale, Layer.Alpha,
                               /*bIsCanopy=*/false, bReducedMotion, bFrozen, BaseSeed + LayerIdx * 31 + T * 13,
                               Tiles[T].Radius, Tiles[T].BoxExtent);
        }
      } else {
        const FVector WaterLocs[2] = {FVector(0.0, EffectiveFrameHalf.Y + 95.0, 6.0),
                                      FVector(0.0, -(EffectiveFrameHalf.Y + 95.0), 6.0)};
        for (int32 W = 0; W < 2; ++W) {
          SpawnEmitterInstance(Owner, Root, Layer, FString::Printf(TEXT("water_%d_%d"), LayerIdx, W), WaterLocs[W],
                               0.0f, 0.5f, Layer.Alpha, /*bIsCanopy=*/false, bReducedMotion, bFrozen,
                               BaseSeed + LayerIdx * 31 + W * 13, 55.0f);
        }
      }
      continue;
    }

    // Strict indoor_windowed isolation: ZERO FogDrifts / WindDebris / WindWisps indoors; precipitation and
    // indoorWindowSafe anomaly accents (ArcaneSparks / AlienSpores) spawn STRICTLY at validated windowSlots!
    if (Map.Enclosure == ES08WeatherEnclosure::IndoorWindowed) {
      if (!Layer.bIndoorWindowSafe &&
          (bIsFog || bIsWind || (!bIsPrecip && Layer.Zone != ES08WeatherVfxZone::WindowSlots))) {
        continue;
      }
      if (Map.WindowSlots.IsEmpty()) continue;
      struct FWinTile {
        FVector Loc;
        float YawDeg = 0.0f;
        float Radius = 36.0f;
        float Scale = 1.0f;
        FString Name;
      };
      TArray<FWinTile> WinTiles;
      const int32 SlotCount = FMath::Min(6, Map.WindowSlots.Num());
      for (int32 S = 0; S < SlotCount; ++S) {
        const FS08WeatherWindowSlot& Slot = Map.WindowSlots[S];
        const float Ex = FMath::Max(16.0f, static_cast<float>(Slot.HalfExtents.X));
        const float Ey = FMath::Max(16.0f, static_cast<float>(Slot.HalfExtents.Y));
        const float MinExt = FMath::Min(Ex, Ey);
        const float MaxExt = FMath::Max(Ex, Ey);
        const float TileRadius = FMath::Clamp(MinExt * 0.72f, 20.0f, 55.0f);
        const int32 NumTiles =
            (MaxExt > MinExt * 1.65f)
                ? FMath::Clamp(FMath::RoundToInt(MaxExt / FMath::Max(MinExt * 1.25f, 28.0f)), 1, 3)
                : 1;
        const bool bMajorX = Ex >= Ey;
        const float Span = FMath::Max(0.0f, MaxExt - TileRadius);
        const bool bSouthWindow = Slot.Loc.Y > EffectiveFrameHalf.Y - 25.0;
        const bool bNorthWindow = Slot.Loc.Y < -EffectiveFrameHalf.Y + 25.0;
        const float SlotZ = bNorthWindow
                                ? FMath::Clamp(TileRadius + 24.0f, 56.0f, 82.0f)
                                : FMath::Clamp(FMath::Max(static_cast<float>(Slot.Loc.Z), TileRadius + 28.0f), 64.0f, 100.0f);
        // K1 camera at (0, +1557, +2224) projects Z height northward by u*(1557-Y): compensate south exterior windows
        // so precipitation spawns strictly outside the south glass/alley and NEVER bleeds north over indoor floors!
        const double SouthK1OffsetY = bSouthWindow ? (static_cast<double>(SlotZ) / 2224.0) * (1557.0 - Slot.Loc.Y) : 0.0;
        for (int32 TIdx = 0; TIdx < NumTiles; ++TIdx) {
          const float Frac = NumTiles > 1 ? ((static_cast<float>(TIdx) / static_cast<float>(NumTiles - 1)) * 2.0f - 1.0f) : 0.0f;
          FVector Pt(Slot.Loc.X, Slot.Loc.Y + SouthK1OffsetY, SlotZ);
          if (bMajorX) Pt.X += Frac * Span;
          else Pt.Y += Frac * Span;
          FWinTile Tile;
          Tile.Loc = Pt;
          Tile.YawDeg = Slot.YawDeg;
          Tile.Radius = TileRadius;
          Tile.Scale = Slot.Scale;
          Tile.Name = FString::Printf(TEXT("win_%d_%s_%d"), LayerIdx, *Slot.Id, TIdx);
          WinTiles.Add(MoveTemp(Tile));
        }
      }
      const int32 TotalWinTiles = FMath::Max(1, WinTiles.Num());
      // Soft floor (0.24) prevents wide tiled south alleys (e.g. the-bronze 9 tiles) from clumping into harsh tufts.
      const float PerWinRateScale = FMath::Clamp(1.6f / static_cast<float>(TotalWinTiles), 0.24f, 1.0f);
      for (int32 W = 0; W < WinTiles.Num(); ++W) {
        FS08WeatherVfxLayer SlotLayer = Layer;
        SlotLayer.Scale *= WinTiles[W].Scale;
        SpawnEmitterInstance(Owner, Root, SlotLayer, WinTiles[W].Name, WinTiles[W].Loc, WinTiles[W].YawDeg,
                             PerWinRateScale, Layer.Alpha, /*bIsCanopy=*/false, bReducedMotion, bFrozen,
                             BaseSeed + LayerIdx * 41 + W * 17, WinTiles[W].Radius);
      }
      continue;
    }

    // WindowSlots zone on non-indoor maps is skipped.
    if (Layer.Zone == ES08WeatherVfxZone::WindowSlots) continue;

    // Perimeter Ring inside K1 camera frustum with full corner coverage (6 emitters standard, 8 on wide T2-LG maps),
    // raised Z so ZERO particles spawn below ConceptPaste Z=-3, honoring precipEdges / canopyBox / canopyMaxX!
    const float BaseZ = DefaultZForSystem(Layer.System);
    const bool bYardOnly = Map.bHasPrecipEdges && Map.PrecipEdges.IsEmpty() && Map.bHasCanopyBox;

    if (Layer.Zone == ES08WeatherVfxZone::Perimeter || Layer.Zone == ES08WeatherVfxZone::PerimeterAndCanopy) {
      if (bYardOnly) {
        // e.g. globe-theatre: 0 emitters over roofed wooden galleries; non-canopy fog/wind spawns inside open central yard!
        if (Layer.Zone == ES08WeatherVfxZone::Perimeter) {
          const float YardRadius = FMath::Clamp(
              FMath::Min(static_cast<float>(Map.CanopyHalf.X), static_cast<float>(Map.CanopyHalf.Y)) * 0.75f, 45.0f, 140.0f);
          const float YardZ = bIsFog ? FMath::Max(68.0f, YardRadius + 8.0f) : FMath::Max(BaseZ, YardRadius + 12.0f);
          SpawnEmitterInstance(Owner, Root, Layer, FString::Printf(TEXT("yard_%d"), LayerIdx),
                               FVector(Map.CanopyCenter.X, Map.CanopyCenter.Y, YardZ), 0.0f, 1.0f, Layer.Alpha,
                               /*bIsCanopy=*/false, bReducedMotion, bFrozen, BaseSeed + LayerIdx * 59 + 3, YardRadius);
        }
      } else {
        const float PerimZ = bIsPrecip ? 265.0f : BaseZ;
        const bool bIsAurora = Layer.System.Contains(TEXT("AuroraVeil"), ESearchCase::IgnoreCase);
        // FogDrifts uses NonUniformScale=[1,1,0.14] in Niagara (only +-20 uu Z scatter), so wide XY radius stays strictly > Z=0.
        // P2-3: Push AuroraVeil +40 uu outward with tighter radius so polar aurora frames Naglfar without blooming onto board spaces.
        const float PerimRadius = bIsPrecip   ? FMath::Clamp(155.0f * FramePerimScale, 140.0f, 195.0f)
                                  : bIsAurora ? FMath::Clamp(95.0f * FramePerimScale, 85.0f, 115.0f)
                                  : bIsFog    ? FMath::Clamp(125.0f * FramePerimScale, 110.0f, 155.0f)
                                              : FMath::Clamp(82.0f * FramePerimScale, 74.0f, 92.0f);
        const double AuroraOut = bIsAurora ? 40.0 : 0.0;
        const double NorthY = -(EffectiveFrameHalf.Y + (bIsPrecip ? 75.0 : 62.0) + AuroraOut);
        // Push south precip slightly outward when board canopy is disallowed (e.g. Heorot indoor hall) so courtyard snow stays outside.
        const double SouthY = +(EffectiveFrameHalf.Y + (bIsPrecip ? (bCanopyAllowed ? 85.0 : 140.0) : 95.0) + AuroraOut);
        const double WestX = -(EffectiveFrameHalf.X + 100.0 + AuroraOut);
        const double EastX = +(EffectiveFrameHalf.X + 100.0 + AuroraOut);

        struct FPerimSlot {
          FString Name;
          FVector Loc;
        };
        TArray<FPerimSlot> Slots;
        if (Map.bHasPrecipEdges) {
          const bool bN = Map.PrecipEdges.Contains(TEXT("north"));
          const bool bS = Map.PrecipEdges.Contains(TEXT("south"));
          const bool bW = Map.PrecipEdges.Contains(TEXT("west"));
          const bool bE = Map.PrecipEdges.Contains(TEXT("east"));
          const double ClampedMidX =
              Map.bHasCanopyMaxX ? (0.5 * (-EffectiveFrameHalf.X + FMath::Min(static_cast<double>(Map.CanopyMaxX) - 55.0,
                                                                              EffectiveFrameHalf.X)))
                                 : 0.0;
          if (bN) Slots.Add({TEXT("N"), FVector(ClampedMidX, NorthY, PerimZ)});
          if (bS) Slots.Add({TEXT("S"), FVector(ClampedMidX, SouthY, PerimZ)});
          if (bW) {
            Slots.Add({TEXT("W"), FVector(WestX, 0.0, PerimZ)});
            Slots.Add({TEXT("WN"), FVector(WestX, -0.55 * EffectiveFrameHalf.Y, PerimZ)});
          }
          if (bE) {
            Slots.Add({TEXT("E"), FVector(EastX, 0.0, PerimZ)});
            Slots.Add({TEXT("EN"), FVector(EastX, -0.55 * EffectiveFrameHalf.Y, PerimZ)});
          }
          if (bN && bW) Slots.Add({TEXT("NW"), FVector(-0.60 * EffectiveFrameHalf.X, NorthY, PerimZ)});
          if (bN && bE) Slots.Add({TEXT("NE"), FVector(+0.60 * EffectiveFrameHalf.X, NorthY, PerimZ)});
          if (bS && bW) Slots.Add({TEXT("SW"), FVector(-0.60 * EffectiveFrameHalf.X, SouthY, PerimZ)});
          if (bS && bE) Slots.Add({TEXT("SE"), FVector(+0.60 * EffectiveFrameHalf.X, SouthY, PerimZ)});
        } else if (bWideMap) {
          // T2-LG wide co-op maps (mcminnville-or, point-pleasant): 8 perimeter emitters covering long N/S + all 4 corners!
          Slots.Add({TEXT("NW"), FVector(-0.82 * EffectiveFrameHalf.X, NorthY, PerimZ)});
          Slots.Add({TEXT("N"), FVector(0.0, NorthY, PerimZ)});
          Slots.Add({TEXT("NE"), FVector(+0.82 * EffectiveFrameHalf.X, NorthY, PerimZ)});
          Slots.Add({TEXT("SW"), FVector(-0.82 * EffectiveFrameHalf.X, SouthY, PerimZ)});
          Slots.Add({TEXT("S"), FVector(0.0, SouthY, PerimZ)});
          Slots.Add({TEXT("SE"), FVector(+0.82 * EffectiveFrameHalf.X, SouthY, PerimZ)});
          Slots.Add({TEXT("W"), FVector(WestX, 0.0, PerimZ)});
          Slots.Add({TEXT("E"), FVector(EastX, 0.0, PerimZ)});
        } else {
          // Standard 6-emitter ring covering N/S spans + all 4 corners + W/E sides cleanly.
          Slots.Add({TEXT("NW"), FVector(-0.55 * EffectiveFrameHalf.X, NorthY, PerimZ)});
          Slots.Add({TEXT("NE"), FVector(+0.55 * EffectiveFrameHalf.X, NorthY, PerimZ)});
          Slots.Add({TEXT("SW"), FVector(-0.55 * EffectiveFrameHalf.X, SouthY, PerimZ)});
          Slots.Add({TEXT("SE"), FVector(+0.55 * EffectiveFrameHalf.X, SouthY, PerimZ)});
          Slots.Add({TEXT("W"), FVector(WestX, 0.0, PerimZ)});
          Slots.Add({TEXT("E"), FVector(EastX, 0.0, PerimZ)});
        }

        if (!Slots.IsEmpty()) {
          const float PerimTotalShare =
              (Layer.Zone == ES08WeatherVfxZone::PerimeterAndCanopy && bCanopyAllowed)
                  ? S08WeatherSpec::PerimeterDensityShare
                  : 1.0f;
          const float TotalBudgetMul = bWideMap ? 2.25f : 1.85f;
          const float EdgeShare = (PerimTotalShare * FramePerimScale * TotalBudgetMul) / static_cast<float>(Slots.Num());
          for (int32 E = 0; E < Slots.Num(); ++E) {
            FS08WeatherVfxLayer EdgeLayer = Layer;
            if (bWideMap) EdgeLayer.Scale *= FMath::Clamp(FramePerimScale, 1.0f, 1.25f);
            SpawnEmitterInstance(Owner, Root, EdgeLayer, FString::Printf(TEXT("perim_%d_%s"), LayerIdx, *Slots[E].Name),
                                 Slots[E].Loc, 0.0f, EdgeShare, Layer.Alpha, /*bIsCanopy=*/false, bReducedMotion,
                                 bFrozen, BaseSeed + LayerIdx * 53 + E * 19, PerimRadius);
          }
        }
      }
    }

    // Sparse Canopy (<= 25% density, alpha <= 0.22 rain / <= 0.30 snow) ONLY when outdoor/semi_open AND bAllowBoardCanopy!
    if ((Layer.Zone == ES08WeatherVfxZone::PerimeterAndCanopy || Layer.Zone == ES08WeatherVfxZone::Canopy) &&
        bCanopyAllowed) {
      const float CanopyRatio = FMath::Clamp(Layer.CanopyRateRatio, 0.0f, S08WeatherSpec::CanopyDensityShare);
      if (CanopyRatio > KINDA_SMALL_NUMBER) {
        FVector2D Center = Map.bHasCanopyBox ? Map.CanopyCenter : FVector2D::ZeroVector;
        FVector2D Half = Map.bHasCanopyBox
                             ? Map.CanopyHalf
                             : FVector2D(EffectiveFrameHalf.X * 0.72, EffectiveFrameHalf.Y * 0.72);
        if (Map.bHasCanopyMaxX) {
          const double MaxX = FMath::Min(Center.X + Half.X, static_cast<double>(Map.CanopyMaxX));
          const double MinX = FMath::Min(Center.X - Half.X, MaxX - 40.0);
          Center.X = 0.5 * (MinX + MaxX);
          Half.X = FMath::Max(20.0, 0.5 * (MaxX - MinX));
        }
        const float CanopyRadius =
            FMath::Clamp(FMath::Min(static_cast<float>(Half.X), static_cast<float>(Half.Y)) * 0.88f, 60.0f, 270.0f);
        const float CanopyZ = bIsPrecip ? FMath::Max(275.0f, CanopyRadius + 30.0f) : FMath::Max(BaseZ, CanopyRadius + 15.0f);
        SpawnEmitterInstance(Owner, Root, Layer, FString::Printf(TEXT("canopy_%d"), LayerIdx),
                             FVector(Center.X, Center.Y, CanopyZ), 0.0f, CanopyRatio * FramePerimScale,
                             FMath::Min(Layer.Alpha, Layer.CanopyAlphaMax), /*bIsCanopy=*/true, bReducedMotion, bFrozen,
                             BaseSeed + LayerIdx * 71 + 7, CanopyRadius);
      }
    }
  }
}

void FS08WeatherRuntime::UpdateEmitterParams(const FS08WeatherFrameState& State) {
  using namespace S08WeatherPrivate;
  const float Intensity = FMath::Clamp(State.EffectiveIntensity, 0.0f, 1.35f);
  // BUG-LIVE-09: skip per-frame Niagara parameter store updates when EffectiveIntensity & ReducedMotion are steady (<1e-3).
  if (S08Weather::ShouldSkipEmitterParamUpdate(bEmitterParamsCacheValid, LastEmitterParamsIntensity,
                                               bLastEmitterParamsReducedMotion, FVector::ZeroVector, Intensity,
                                               State.bReducedMotion, FVector::ZeroVector)) {
    ++EmitterParamUpdatesSkipped;
    return;
  }
  for (FSpawnedEmitter& E : Emitters) {
    UNiagaraComponent* Comp = E.Component.Get();
    if (!Comp) continue;
    const UNiagaraSystem* System = Comp->GetAsset();
    if (!System) continue;
    const float ReducedMul = State.bReducedMotion ? FMath::Clamp(E.ReducedMotionMul, 0.0f, 1.0f) : 1.0f;
    const float Rate = E.BaseSpawnRate * Intensity * ReducedMul;
    // P1-5: Final Stand allows up to +15% bolder perimeter presence while canopy strictly obeys E.AlphaCap.
    const float AlphaIntensity = FMath::Clamp(Intensity, 0.0f, 1.15f);
    const float Alpha = FMath::Clamp(FMath::Min(E.BaseAlpha * AlphaIntensity, E.AlphaCap), 0.0f, 1.0f);
    const float WindScale = FMath::Lerp(0.85f, 1.35f, FMath::Clamp(Intensity / 1.20f, 0.0f, 1.0f));
    const FVector Wind = State.bReducedMotion ? (E.WindVec * 0.45f) : (E.WindVec * WindScale);
    if (S08Weather::ShouldSkipEmitterParamUpdate(E.bHasAppliedParams, E.LastAppliedIntensity,
                                                 E.bLastAppliedReducedMotion, E.LastAppliedWind, Intensity,
                                                 State.bReducedMotion, Wind)) {
      continue;
    }
    ApplyWeatherNiagaraParams(*Comp, *System, Rate, Alpha, E.BaseScale, E.bHasColor, E.Color, E.bHasWindVec, Wind, 0.0f,
                              FVector::ZeroVector, TOptional<bool>(E.bHasUserAlpha));
    E.bHasAppliedParams = true;
    E.LastAppliedIntensity = Intensity;
    E.bLastAppliedReducedMotion = State.bReducedMotion;
    E.LastAppliedWind = Wind;
  }
  bEmitterParamsCacheValid = true;
  LastEmitterParamsIntensity = Intensity;
  bLastEmitterParamsReducedMotion = State.bReducedMotion;
  ++EmitterParamUpdatesApplied;
}

void FS08WeatherRuntime::ApplyRenderModulation(const TArray<TObjectPtr<AActor>>& ArtLights,
                                               UMaterialInstanceDynamic* MapPlaneMaterial,
                                               const FS08ConceptPasteRuntime& ConceptRuntime,
                                               const FS08ConceptPasteSpec& ConceptSpec, bool bLightsOff,
                                               const FS08WeatherFrameState& State) {
  // Never mutate scene lights/materials on an untouched clear -Bench frame (bit-identical baseline guarantee).
  const bool bIdentity = !State.bActive && State.WeatherFlash <= KINDA_SMALL_NUMBER &&
                         FMath::IsNearlyEqual(State.DirIntensityMul, 1.0f, 1e-4f) &&
                         FMath::IsNearlyEqual(State.SkyIntensityMul, 1.0f, 1e-4f) &&
                         FMath::IsNearlyEqual(State.WeatherWetness, 0.0f, 1e-4f);
  if (bIdentity && !bRenderDirty) return;
  bRenderDirty = !bIdentity;

  const bool bSuppressMistTint =
      State.Enclosure == ES08WeatherEnclosure::IndoorWindowed || State.bSuppressSurroundMistTint;
  const bool bHeavyMistPreset = State.PresetId == TEXT("heavy_fog") || State.PresetId == TEXT("blizzard") ||
                                State.PresetId == TEXT("anomaly");
  const float OutdoorMistLiftW =
      bHeavyMistPreset ? 0.48f : FMath::Lerp(0.16f, 0.48f, FMath::Clamp((State.MistAdd - 0.08f) / 0.10f, 0.0f, 1.0f));

  // 1) ArtLights: DirectionalLight, SkyLight, and visible ExponentialHeightFog.
  //    CRITICAL: APostProcessVolume (fixed AEM_Histogram exposure) is NEVER modified!
  if (!bLightsOff && BaseSnapshot.bLightsCaptured) {
    for (AActor* Actor : ArtLights) {
      if (!Actor) continue;
      if (ADirectionalLight* Dir = Cast<ADirectionalLight>(Actor)) {
        if (UDirectionalLightComponent* C = Cast<UDirectionalLightComponent>(Dir->GetLightComponent())) {
          C->SetIntensity(BaseSnapshot.DirIntensity * State.DirIntensityMul);
          C->SetLightColor(BaseSnapshot.DirColor * State.DirTint);
        }
      } else if (ASkyLight* Sky = Cast<ASkyLight>(Actor)) {
        if (USkyLightComponent* C = Sky->GetLightComponent()) {
          C->SetIntensity(BaseSnapshot.SkyIntensity * State.SkyIntensityMul);
          C->SetLightColor(BaseSnapshot.SkyColor * State.SkyTint);
        }
      } else if (AExponentialHeightFog* Fog = Cast<AExponentialHeightFog>(Actor)) {
        if (UExponentialHeightFogComponent* C = Fog->GetComponent()) {
          if (BaseSnapshot.bHasFog && C->IsVisible()) {
            C->SetFogDensity(FMath::Clamp(BaseSnapshot.FogDensity * State.FogDensityMul + State.FogDensityAdd, 0.0f,
                                          0.08f));
            C->SetStartDistance(
                FMath::Max(BaseSnapshot.FogStartDistance, FMath::Max(State.FogStartDistanceUU, S08WeatherSpec::MinFogStartDistanceUU)));
            if (State.bActive && State.bHasFogColor && !bSuppressMistTint) {
              const bool bUg = State.Enclosure == ES08WeatherEnclosure::Underground;
              const float MaxFogLum =
                  bUg ? S08WeatherSpec::MaxMoodTintLumUnderground : S08WeatherSpec::MaxMoodTintLumOutdoor;
              const float MaxFogChan =
                  bUg ? S08WeatherSpec::MaxMoodTintChannelUnderground : S08WeatherSpec::MaxMoodTintChannelOutdoor;
              const float ColorMix = FMath::Clamp(State.EffectiveIntensity * 0.65f, 0.0f, 0.75f);
              const float FogLiftW = bUg ? 0.34f : OutdoorMistLiftW;
              C->SetFogInscatteringColor(S08Weather::ApplyMoodTint(BaseSnapshot.FogColor, State.FogColor, ColorMix,
                                                                   0.015f, MaxFogLum, MaxFogChan, FogLiftW));
            } else {
              C->SetFogInscatteringColor(BaseSnapshot.FogColor);
            }
          }
        }
      }
    }
  }

  // 2) MapPlaneMaterial (M_MapBoard): NightEV compensation so lit board NEVER darkens 2x more than unlit surround!
  if (MapPlaneMaterial && BaseSnapshot.bMapGradeCaptured) {
    const float TotalBoardEvAdd =
        S08Weather::ComputeBoardNightEvDelta(State.MapNightEvAdd, State.DirIntensityMul, State.bActive);
    MapPlaneMaterial->SetScalarParameterValue(FName(S08MapSurfaceSpec::ParamNightEV),
                                              BaseSnapshot.MapNightEV + TotalBoardEvAdd);
    MapPlaneMaterial->SetVectorParameterValue(FName(S08MapSurfaceSpec::ParamNightTint),
                                              BaseSnapshot.MapNightTint * State.MapTint);
    const FLinearColor InvWeather(
        FMath::Clamp(1.0f / FMath::Max(0.5f, State.MapTint.R), 0.75f, 1.35f),
        FMath::Clamp(1.0f / FMath::Max(0.5f, State.MapTint.G), 0.75f, 1.35f),
        FMath::Clamp(1.0f / FMath::Max(0.5f, State.MapTint.B), 0.75f, 1.35f), 1.0f);
    MapPlaneMaterial->SetVectorParameterValue(FName(S08MapSurfaceSpec::ParamMaskInverseTint),
                                              BaseSnapshot.MapMaskInverseTint * InvWeather);
  }

  // 3) ConceptPaste Graph 5 (SheetMid + optional SeaMid for lit3d sky cylinder / paste sea layer).
  const bool bNoWetness =
      State.Enclosure == ES08WeatherEnclosure::IndoorWindowed || State.Enclosure == ES08WeatherEnclosure::Underground;
  const float EffectiveWetness = bNoWetness ? 0.0f : State.WeatherWetness;
  if (UMaterialInstanceDynamic* SheetMid = ConceptRuntime.SheetMid.Get()) {
    SheetMid->SetVectorParameterValue(FName(S08ConceptPasteSpec::ParamWeatherTint), State.WeatherTint);
    SheetMid->SetScalarParameterValue(FName(S08ConceptPasteSpec::ParamWeatherFlash), State.WeatherFlash);
    SheetMid->SetScalarParameterValue(FName(S08ConceptPasteSpec::ParamWeatherWetness), EffectiveWetness);

    if (ConceptRuntime.bUseAnim && ConceptSpec.Anim.bSet) {
      // Dynamic WindParams boost within hard limit ampPx * (1 + gustAmp) <= 4.0 C0 px (0 when frozen/reduced).
      if (ConceptSpec.Anim.Wind.bSet) {
        const float GustAmp = ConceptSpec.Anim.Wind.GustAmp;
        const float MaxAmp = S08WeatherSpec::MaxWindOffsetPx / FMath::Max(1.0f, 1.0f + GustAmp);
        const float EffectiveAmp =
            (State.bFrozen || State.bReducedMotion)
                ? 0.0f
                : FMath::Clamp(ConceptSpec.Anim.Wind.AmpPx * State.WindMul, 0.0f, MaxAmp);
        SheetMid->SetVectorParameterValue(
            FName(S08ConceptPasteSpec::ParamWindParams),
            FLinearColor(EffectiveAmp, ConceptSpec.Anim.Wind.Hz, ConceptSpec.Anim.Wind.GustHz, GustAmp));
      }
      // Dynamic MistParams & luminance-preserving MistColor (P1-3: skip indoor_windowed & yard-only roofed surrounds,
      // and use gentle lift on mild presets so dark night surrounds never wash chalky gray!).
      const float BaseOpacity = ConceptSpec.Anim.Mist.bSet ? ConceptSpec.Anim.Mist.Opacity : 0.0f;
      const float NewOpacity =
          (State.bActive && !bSuppressMistTint)
              ? S08Weather::EffectiveMistOpacity(BaseOpacity, State.MistAdd, State.Enclosure)
              : BaseOpacity;
      FVector2D Pan = ConceptSpec.Anim.Mist.bSet ? (ConceptSpec.Anim.Mist.PanPxPerS * State.MistPanMul)
                                                 : FVector2D(8.0 * State.MistPanMul, 2.0 * State.MistPanMul);
      if (Pan.Size() > 30.0) Pan = Pan.GetSafeNormal() * 30.0;
      const float NoisePx = ConceptSpec.Anim.Mist.bSet ? ConceptSpec.Anim.Mist.NoisePx : 220.0f;
      SheetMid->SetVectorParameterValue(
          FName(S08ConceptPasteSpec::ParamMistParams),
          FLinearColor(NewOpacity, static_cast<float>(Pan.X), static_cast<float>(Pan.Y), NoisePx));
      if (State.bHasMistColor) {
        const bool bUg = State.Enclosure == ES08WeatherEnclosure::Underground;
        const FLinearColor DarkFallback =
            bUg ? FLinearColor(0.055f, 0.065f, 0.078f, 1.0f) : FLinearColor(0.095f, 0.115f, 0.14f, 1.0f);
        const FLinearColor BaseMistColor =
            ConceptSpec.Anim.Mist.bSet ? FLinearColor::FromSRGBColor(ConceptSpec.Anim.Mist.Color) : DarkFallback;
        const float MistLiftW = bUg ? 0.34f : OutdoorMistLiftW;
        const FLinearColor FinalMist =
            (State.bActive && !bSuppressMistTint)
                ? S08Weather::ApplyMoodTint(
                      BaseMistColor, State.MistColor, FMath::Clamp(State.EffectiveIntensity * 0.78f, 0.0f, 0.90f),
                      0.015f,
                      bUg ? S08WeatherSpec::MaxMoodTintLumUnderground : S08WeatherSpec::MaxMoodTintLumOutdoor,
                      bUg ? S08WeatherSpec::MaxMoodTintChannelUnderground : S08WeatherSpec::MaxMoodTintChannelOutdoor,
                      MistLiftW)
                : BaseMistColor;
        SheetMid->SetVectorParameterValue(FName(S08ConceptPasteSpec::ParamMistColor),
                                          FLinearColor(FinalMist.R, FinalMist.G, FinalMist.B, 0.0f));
      }
    }
  }
  if (UMaterialInstanceDynamic* SeaMid = ConceptRuntime.SeaMid.Get()) {
    SeaMid->SetVectorParameterValue(FName(S08ConceptPasteSpec::ParamWeatherTint), State.WeatherTint);
    SeaMid->SetScalarParameterValue(FName(S08ConceptPasteSpec::ParamWeatherFlash), State.WeatherFlash);
    SeaMid->SetScalarParameterValue(FName(S08ConceptPasteSpec::ParamWeatherWetness), EffectiveWetness);
  }
}

void FS08WeatherRuntime::Tick(AActor& Owner, USceneComponent* Root, const TArray<TObjectPtr<AActor>>& ArtLights,
                              UMaterialInstanceDynamic* MapPlaneMaterial, const FS08ConceptPasteRuntime& ConceptRuntime,
                              const FS08ConceptPasteSpec& ConceptSpec, bool bLightsOff, float DeltaSeconds, double NowS,
                              bool bReducedMotion, bool bFrozen, FS08WeatherFrameState& OutState) {
  OutState = FS08WeatherFrameState();
  if (!Controller.IsConfigured()) return;

  const bool bEffReduced = LiveTuneReducedMotion.Get(bReducedMotion);
  bLastFrozen = bFrozen;
  Controller.Tick(DeltaSeconds, NowS, bEffReduced, bFrozen, OutState);
  LastState = OutState;
  for (const FS08WeatherThunderEvent& Ev : OutState.ThunderEvents) {
    ++ThunderTriggerCount;
    LastThunderBank = Ev.BankId;
    LastThunderDelayMs = Ev.DelayMs;
  }
  for (const FS08WeatherSpotEvent& Ev : OutState.SpotEvents) {
    ++SpotTriggerCount;
    LastSpotBank = Ev.BankId;
  }

  // P1-2: Keep FromPreset emitters alive while smoothly fading out to 'clear'/'off' until EffectiveIntensity reaches 0.
  const bool bFadingOutToClear =
      OutState.bActive && (OutState.PresetId.IsEmpty() || OutState.PresetId == TEXT("clear")) &&
      !Controller.GetFromPresetId().IsEmpty() && Controller.GetFromPresetId() != TEXT("clear");
  const FS08WeatherPresetSpec& VisualPreset = bFadingOutToClear ? Controller.GetFromPreset() : Controller.GetTargetPreset();
  const FString VisualPresetId = VisualPreset.Id.IsEmpty() ? TEXT("clear") : VisualPreset.Id;

  // Rebuild Niagara pool only when visual preset/map/reduced/frozen/frame signature changes.
  const FString Key = FString::Printf(TEXT("%s|%s|%d|%d|%.1fx%.1f|%d"), *OutState.MapSlug, *VisualPresetId,
                                      bEffReduced ? 1 : 0, bFrozen ? 1 : 0, EffectiveFrameHalf.X, EffectiveFrameHalf.Y,
                                      OutState.bActive ? 1 : 0);
  if (Key != SpawnedVisualKey) {
    if (OutState.bActive) {
      RebuildEmitters(Owner, Root, VisualPreset, bEffReduced, bFrozen);
      // BUG-LIVE-09: RebuildEmitters calls ClearEmitters() which wipes SpawnedVisualKey; restore Key right after
      // so steady-state active weather frames NEVER destroy/respawn Niagara emitters & 96-tick prewarm every frame!
      SpawnedVisualKey = Key;
      UpdateEmitterParams(OutState);
    } else {
      ClearEmitters();
      SpawnedVisualKey = Key;
    }
  } else if (OutState.bActive) {
    UpdateEmitterParams(OutState);
  }

  // Spawn any perimeter lightning arc one-shots and retire finished ones.
  for (const FS08WeatherThunderEvent& Ev : OutState.ThunderEvents) {
    if (Ev.bSpawnArc && !bEffReduced && !bFrozen) {
      SpawnLightningArc(Owner, Root, Ev.ArcSystem, Ev.ArcCornerIndex, Ev.bHasArcColor, Ev.ArcColor, bFrozen);
    }
  }
  for (int32 I = ActiveArcs.Num() - 1; I >= 0; --I) {
    ActiveArcs[I].AgeS += FMath::Max(0.0f, DeltaSeconds);
    if (ActiveArcs[I].AgeS >= ActiveArcs[I].DurationS || !ActiveArcs[I].Component.IsValid()) {
      if (UNiagaraComponent* C = ActiveArcs[I].Component.Get()) {
        C->DeactivateImmediate();
        C->DestroyComponent();
      }
      ActiveArcs.RemoveAtSwap(I);
    }
  }

  ApplyRenderModulation(ArtLights, MapPlaneMaterial, ConceptRuntime, ConceptSpec, bLightsOff, OutState);
}
