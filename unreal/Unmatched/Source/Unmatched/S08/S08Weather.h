// 29-Map Dynamic Weather System (docs/art-pipeline/WEATHER-SYSTEM-PLAN.md §3, §5).
//
// Data: <ProjectConfigDir>/ArtBoards/S08WeatherProfiles.json (staged via Unmatched.Build.cs),
// diagnostic override -ArtWeatherProfiles=<path>, schema "unmatched.weather-profiles/1".
//
// Pure world-free layer (FS08WeatherProfiles, S08Weather::ResolveMatchWeather, FS08WeatherController,
// ComputeThunderDelayMs, FormatTraceLine) is separated from the UE runtime (FS08WeatherRuntime) so every rule
// (29-map loading, deterministic multiplayer GameId seed, bReducedMotion flash==0, indoor_windowed/underground
// canopy=0 + LPF, thunder delay bounds, Final Stand +20% boost) is 100% unit-testable without spawning a world
// (S08WeatherTests.cpp, Unmatched.S08.Weather.*).
#pragma once

#include "CoreMinimal.h"
#include "Math/RandomStream.h"
#include "UObject/ObjectPtr.h"

class AActor;
class UMaterialInstanceDynamic;
class UNiagaraComponent;
class UNiagaraSystem;
class USceneComponent;
struct FS08ConceptPasteRuntime;
struct FS08ConceptPasteSpec;
struct FS08LightProfile;

namespace S08WeatherSpec {
inline const TCHAR* const Schema = TEXT("unmatched.weather-profiles/1");
inline const TCHAR* const ConfigRelPath = TEXT("ArtBoards/S08WeatherProfiles.json");
inline const TCHAR* const PathOverrideParam = TEXT("ArtWeatherProfiles=");
inline const TCHAR* const CliWeatherParam = TEXT("S08Weather=");
inline const TCHAR* const DefaultLightningArcSystem = TEXT("/Game/EnvKit/FX/Weather/NS_Weather_LightningArc");

constexpr float DefaultBlendSeconds = 4.0f;
constexpr float FinalStandBlendSeconds = 6.0f;
constexpr float FinalStandIntensityBoost = 0.20f;
constexpr float MinLightningIntervalS = 12.0f;
constexpr float MaxFlashDurationS = 0.18f;
constexpr float MaxFlashPeak = 0.35f;
constexpr float IndoorFlashScale = 0.45f;
constexpr float MaxSkyPulseMul = 1.50f;
constexpr float MaxCanopyAlphaRain = 0.22f;
constexpr float MaxCanopyAlphaSnow = 0.30f;
constexpr float MaxCanopyAlphaHard = 0.30f;
constexpr float PerimeterDensityShare = 0.75f;
constexpr float CanopyDensityShare = 0.25f;
constexpr float MinFogStartDistanceUU = 2400.0f;
constexpr float MaxWindOffsetPx = 4.0f;
constexpr float MaxMistOpacity = 0.40f;
constexpr float ThunderMinDistKm = 0.15f;
constexpr float ThunderMaxDistKm = 0.95f;
constexpr float ThunderMsPerKm = 2900.0f;
constexpr float ThunderCloseThresholdKm = 0.45f;
constexpr float ThunderIndoorLpfHz = 900.0f;
constexpr float DefaultSemiOpenLpfHz = 4500.0f;
constexpr float DefaultIndoorLpfHz = 1350.0f;
constexpr float DefaultUndergroundLpfHz = 1100.0f;
constexpr float SubtitleThrottleSeconds = 20.0f;
constexpr int32 BenchSimTicks = 96;
constexpr float BenchSimDeltaS = 1.0f / 30.0f;
constexpr float LightningArcDurationS = 0.45f;
constexpr float MaxMistOpacityWeather = 0.36f;
constexpr float MaxMistOpacityUnderground = 0.26f;
constexpr float MaxMistAddUnderground = 0.12f;
constexpr float MaxMoodTintLumOutdoor = 0.30f;
constexpr float MaxMoodTintLumUnderground = 0.14f;
constexpr float MaxMoodTintChannelOutdoor = 0.40f;
constexpr float MaxMoodTintChannelUnderground = 0.18f;
constexpr float ClearBreezeIntensityScale = 0.55f;
}  // namespace S08WeatherSpec

enum class ES08WeatherEnclosure : uint8 {
  Outdoor,
  SemiOpen,
  IndoorWindowed,
  Underground,
};

UNMATCHED_API const TCHAR* S08WeatherEnclosureName(ES08WeatherEnclosure Enclosure);
UNMATCHED_API bool S08WeatherEnclosureFromName(const FString& Name, ES08WeatherEnclosure& Out);

enum class ES08WeatherVfxZone : uint8 {
  Perimeter,
  PerimeterAndCanopy,
  Canopy,
  WaterOnly,
  WindowSlots,
  Lightning,
};

UNMATCHED_API const TCHAR* S08WeatherVfxZoneName(ES08WeatherVfxZone Zone);
UNMATCHED_API bool S08WeatherVfxZoneFromName(const FString& Name, ES08WeatherVfxZone& Out);

struct UNMATCHED_API FS08WeatherVfxLayer {
  FString System;
  FString ReducedMotionFallbackSystem;
  ES08WeatherVfxZone Zone = ES08WeatherVfxZone::Perimeter;
  float CanopyAlphaMax = 0.20f;
  float CanopyRateRatio = S08WeatherSpec::CanopyDensityShare;
  float SpawnRate = 0.0f;     // <= 0 -> use system default rate
  float SpawnRateMul = 1.0f;  // multiplier on top of SpawnRate / system default
  float Alpha = 1.0f;
  float Scale = 1.0f;
  FLinearColor Color = FLinearColor(1.0f, 1.0f, 1.0f, 1.0f);
  bool bHasColor = false;
  FVector WindVec = FVector::ZeroVector;
  bool bHasWindVec = false;
  float ReducedMotionMul = 0.35f;
  bool bUndergroundSafe = false;
  bool bIndoorWindowSafe = false;
};

struct UNMATCHED_API FS08WeatherConceptPasteSpec {
  FLinearColor Tint = FLinearColor(1.0f, 1.0f, 1.0f, 1.0f);
  float Wetness = 0.0f;
  float WindMul = 1.0f;
  float MistAdd = 0.0f;
  float MistPanMul = 1.0f;
  bool bHasMistColor = false;
  FLinearColor MistColor = FLinearColor(0.75f, 0.80f, 0.88f, 1.0f);
};

struct UNMATCHED_API FS08WeatherLightingSpec {
  float DirIntensityMul = 1.0f;
  FLinearColor DirTint = FLinearColor(1.0f, 1.0f, 1.0f, 1.0f);
  float SkyIntensityMul = 1.0f;
  FLinearColor SkyTint = FLinearColor(1.0f, 1.0f, 1.0f, 1.0f);
  float FogDensityMul = 1.0f;
  float FogDensityAdd = 0.0f;
  bool bHasFogColor = false;
  FLinearColor FogColor = FLinearColor(0.18f, 0.22f, 0.28f, 1.0f);
  float FogStartDistanceUU = S08WeatherSpec::MinFogStartDistanceUU;
  float LanternFlickerMul = 1.0f;
  float MapNightEvAdd = 0.0f;
  float MapNightTintBlend = 1.0f;
  FLinearColor MapTint = FLinearColor(1.0f, 1.0f, 1.0f, 1.0f);
};

struct UNMATCHED_API FS08WeatherLightningSpec {
  bool bEnabled = false;
  bool bAllowAudioThunder = false;
  float MinIntervalS = 14.0f;
  float MaxIntervalS = 32.0f;
  float FlashPeak = 0.30f;
  float FlashDurationS = 0.16f;
  float SkyPulseMul = 1.35f;
  FString ArcSystem = S08WeatherSpec::DefaultLightningArcSystem;
  bool bHasArcColor = false;
  FLinearColor ArcColor = FLinearColor(0.75f, 0.88f, 1.0f, 1.0f);
  float ArcChance = 0.5f;
  float DistKmMin = S08WeatherSpec::ThunderMinDistKm;
  float DistKmMax = S08WeatherSpec::ThunderMaxDistKm;
  float CloseThresholdKm = S08WeatherSpec::ThunderCloseThresholdKm;
};

struct UNMATCHED_API FS08WeatherAudioSpot {
  FString BankId;
  float MinS = 20.0f;
  float MaxS = 45.0f;
  float GainMul = 0.6f;
};

struct UNMATCHED_API FS08WeatherAudioSpec {
  TArray<FString> Beds;
  TArray<FString> IndoorBeds;
  TArray<FString> UndergroundBeds;
  TArray<FS08WeatherAudioSpot> Spots;
  FString ThunderClose = TEXT("WTH-THUNDER-CLOSE");
  FString ThunderDist = TEXT("WTH-THUNDER-DIST");
  float BaseAmbDuckDb = 0.0f;
};

struct UNMATCHED_API FS08WeatherPresetSpec {
  FString Id;
  FString LabelRu;
  FString LabelEn;
  FString SubtitleRu;
  FString SubtitleEn;
  float BlendS = S08WeatherSpec::DefaultBlendSeconds;
  bool bIsPrecipitation = false;
  TArray<FS08WeatherVfxLayer> Vfx;
  FS08WeatherConceptPasteSpec ConceptPaste;
  FS08WeatherLightingSpec Lighting;
  FS08WeatherLightningSpec Lightning;
  FS08WeatherAudioSpec Audio;
};

struct UNMATCHED_API FS08WeatherAudioOverride {
  bool bHasBeds = false;
  TArray<FString> Beds;
  bool bHasSpots = false;
  TArray<FS08WeatherAudioSpot> Spots;
  FString ThunderClose;
  FString ThunderDist;
};

struct UNMATCHED_API FS08WeatherWaterBound {
  FString Id;
  FVector Center = FVector::ZeroVector;
  FVector2D Extent = FVector2D(60.0, 35.0);
};

struct UNMATCHED_API FS08WeatherWindowSlot {
  FString Id;
  FVector Loc = FVector::ZeroVector;
  float YawDeg = 0.0f;
  float Scale = 1.0f;
  FVector2D HalfExtents = FVector2D(80.0, 40.0);
};

struct UNMATCHED_API FS08WeatherMapSpec {
  FString Slug;
  FString ProfileId;
  FString Mode = TEXT("paste");
  FVector2D FrameHalf = FVector2D(469.7, 312.7);
  ES08WeatherEnclosure Enclosure = ES08WeatherEnclosure::Outdoor;
  float ConceptTintScale = 1.0f;
  float LightningFlashScale = 1.0f;
  bool bAllowBoardCanopy = true;
  bool bAllowPrecipitation = true;
  bool bAllowLightningFlash = true;
  FString DefaultPreset = TEXT("clear");
  TArray<FString> Allowed;
  TArray<float> Weights;
  bool bLpfEnabled = false;
  float LpfCutoffHz = 0.0f;
  FString AnomalyVariant;
  bool bHasWater = false;
  TArray<FVector> WaterPoints;
  TArray<FS08WeatherWaterBound> WaterBounds;
  TArray<FS08WeatherWindowSlot> WindowSlots;
  bool bHasPrecipEdges = false;
  TArray<FString> PrecipEdges;
  bool bHasCanopyMaxX = false;
  float CanopyMaxX = 0.0f;
  bool bHasCanopyBox = false;
  FVector2D CanopyCenter = FVector2D::ZeroVector;
  FVector2D CanopyHalf = FVector2D::ZeroVector;
  bool bHasWindDirOverride = false;
  FVector WindDirOverride = FVector::OneVector;
  FString WindDebrisSystem;
  bool bSuppressBaseThunder = true;
  bool bHasDebrisColor = false;
  FLinearColor DebrisColor = FLinearColor::White;
  TMap<FString, FS08WeatherAudioOverride> AudioOverrides;
};

struct UNMATCHED_API FS08WeatherProfiles {
  FString Schema;
  FString SourcePath;
  TMap<FString, FS08WeatherPresetSpec> Presets;
  TMap<FString, FS08WeatherPresetSpec> Anomalies;
  TMap<FString, FS08WeatherMapSpec> Maps;

  bool LoadFromString(const FString& JsonText, TArray<FString>& OutErrors);
  bool LoadFile(const FString& FilePath, TArray<FString>& OutErrors);
  const FS08WeatherMapSpec* FindMap(const FString& MapSlugOrProfile) const;
  const FS08WeatherPresetSpec* FindPreset(const FString& PresetId) const;
  /** Returns the preset merged with any anomaly sub-variant, per-map audio override, and enclosure/readability guards. */
  FS08WeatherPresetSpec ResolveEffectivePreset(const FString& MapSlug, const FString& PresetId) const;
};

struct UNMATCHED_API FS08WeatherMatchDecision {
  FString MapSlug;
  FString PresetId = TEXT("clear");
  bool bDisabled = false;
  float IntensityScale = 1.0f;
  FString Source = TEXT("default");
  uint32 Seed = 0;
};

struct UNMATCHED_API FS08WeatherThunderEvent {
  FString BankId;
  int32 DelayMs = 0;
  float DistKm = 0.5f;
  bool bMuffled = false;
  float LpfCutoffHz = 0.0f;
  bool bSpawnArc = false;
  FString ArcSystem;
  bool bHasArcColor = false;
  FLinearColor ArcColor = FLinearColor(0.75f, 0.88f, 1.0f, 1.0f);
  int32 ArcCornerIndex = 0;
  bool bEmitSubtitle = false;
};

struct UNMATCHED_API FS08WeatherSpotEvent {
  FString BankId;
  float GainMul = 0.6f;
  bool bMuffled = false;
  float LpfCutoffHz = 0.0f;
};

struct UNMATCHED_API FS08WeatherFrameState {
  FString MapSlug;
  FString PresetId = TEXT("clear");
  ES08WeatherEnclosure Enclosure = ES08WeatherEnclosure::Outdoor;
  bool bActive = false;
  bool bReducedMotion = false;
  bool bFrozen = false;
  bool bAllowCanopyPrecipitation = false;
  bool bWindowSlotsOnly = false;
  bool bUnderground = false;
  bool bMuffled = false;
  float LpfCutoffHz = 0.0f;
  float EffectiveIntensity = 0.0f;
  float BlendAlpha = 1.0f;
  // ConceptPaste Graph 5 + Anim modulation
  FLinearColor WeatherTint = FLinearColor(1.0f, 1.0f, 1.0f, 1.0f);
  float WeatherFlash = 0.0f;
  float WeatherWetness = 0.0f;
  float WindMul = 1.0f;
  float MistAdd = 0.0f;
  float MistPanMul = 1.0f;
  bool bHasMistColor = false;
  bool bSuppressSurroundMistTint = false;
  FLinearColor MistColor = FLinearColor(0.75f, 0.80f, 0.88f, 1.0f);
  // Lighting / Fog / MapPlane modulation (Exposure volume is NEVER touched)
  float DirIntensityMul = 1.0f;
  FLinearColor DirTint = FLinearColor(1.0f, 1.0f, 1.0f, 1.0f);
  float SkyIntensityMul = 1.0f;
  FLinearColor SkyTint = FLinearColor(1.0f, 1.0f, 1.0f, 1.0f);
  float FogDensityMul = 1.0f;
  float FogDensityAdd = 0.0f;
  bool bHasFogColor = false;
  FLinearColor FogColor = FLinearColor(0.18f, 0.22f, 0.28f, 1.0f);
  float FogStartDistanceUU = S08WeatherSpec::MinFogStartDistanceUU;
  float LanternFlickerMul = 1.0f;
  float MapNightEvAdd = 0.0f;
  FLinearColor MapTint = FLinearColor(1.0f, 1.0f, 1.0f, 1.0f);
  // Audio
  TArray<FString> AudioBeds;
  float AudioIntensity = 0.0f;
  float BaseAmbDuckLinear = 1.0f;
  TArray<FS08WeatherThunderEvent> ThunderEvents;
  TArray<FS08WeatherSpotEvent> SpotEvents;
  // Accessibility subtitle event (throttled >= 20 s; empty when nothing new)
  FString SubtitleEventPreset;
  bool bSubtitleThunder = false;
};

struct UNMATCHED_API FS08WeatherLiveStats {
  FString MapSlug;
  FString PresetId = TEXT("clear");
  FString Source = TEXT("default");
  ES08WeatherEnclosure Enclosure = ES08WeatherEnclosure::Outdoor;
  bool bConfigured = false;
  bool bActive = false;
  bool bDisabled = false;
  bool bReducedMotion = false;
  bool bFrozen = false;
  bool bFinalStand = false;
  bool bAllowBoardCanopy = true;
  bool bLpfEnabled = false;
  float LpfCutoffHz = 0.0f;
  float EffectiveIntensity = 0.0f;
  float BlendAlpha = 1.0f;
  float WeatherFlash = 0.0f;
  float LanternFlickerMul = 1.0f;
  int32 EmitterCount = 0;
  int32 CanopyEmitterCount = 0;
  int32 LiveParticleCount = 0;
  int32 ActiveArcCount = 0;
  int32 ThunderTriggerCount = 0;
  int32 SpotTriggerCount = 0;
  FString LastThunderBank;
  int32 LastThunderDelayMs = 0;
  FString LastSpotBank;
  TArray<FString> AudioBeds;
  TArray<FString> AllowedPresets;
};

namespace S08Weather {
/** Default Config/ArtBoards/S08WeatherProfiles.json path. */
UNMATCHED_API FString DefaultPath();
/** Resolves S08WeatherProfiles.json path, honoring -ArtWeatherProfiles=<path>. */
UNMATCHED_API FString ResolvePath(bool& bOutOverride, const TCHAR* CommandLine = nullptr);
/** Reads -S08Weather=<preset|auto|clear|off|default> from CommandLine (empty when absent). */
UNMATCHED_API FString CliOverrideFromCommandLine(const TCHAR* CommandLine = nullptr);
/** Deterministic multiplayer match weather resolution via FCrc::StrCrc32(*(GameId + "|" + MapSlug)). */
UNMATCHED_API FS08WeatherMatchDecision ResolveMatchWeather(const FS08WeatherProfiles& Profiles, const FString& MapSlug,
                                                           const FString& GameId, const FString& UserWeatherMode,
                                                           const FString& CliOverride);
/** Physical thunder delay calculator: Round(Clamp(DistKm, 0.15, 0.95) * 2900) ms. */
UNMATCHED_API int32 ComputeThunderDelayMs(float DistKm);
/** True only for outdoor / semi_open; indoor_windowed and underground strictly forbid board-canopy precipitation. */
UNMATCHED_API bool IsCanopyPrecipitationAllowed(ES08WeatherEnclosure Enclosure);
/** Effective LPF frequency for a map (0 = unfiltered outdoor). */
UNMATCHED_API float EffectiveLpfHz(const FS08WeatherMapSpec& Map);
/** True when LPF muffling is active for the enclosure. */
UNMATCHED_API bool IsMuffledEnclosure(ES08WeatherEnclosure Enclosure, float LpfCutoffHz);
/** Effective LPF frequency for thunder claps (stricter <= 900 Hz indoors/underground). */
UNMATCHED_API float EffectiveThunderLpfHz(const FS08WeatherMapSpec& Map);
/** True when a VFX layer represents atmospheric rain/snow precipitation (blocked underground and over indoor canopy). */
UNMATCHED_API bool IsPrecipitationSystem(const FString& SystemPath);
/** Effective User.Color.A when applying alpha to a Niagara system: avoids squaring alpha if User.Alpha is exposed. */
UNMATCHED_API float EffectiveNiagaraColorAlpha(float BaseColorAlpha, float LayerAlpha, bool bSystemHasUserAlpha);
/** BUG-LIVE-09: true when UpdateEmitterParams can skip ApplyWeatherNiagaraParams (intensity/RM/wind delta < Tolerance). */
UNMATCHED_API bool ShouldSkipEmitterParamUpdate(bool bCacheValid, float PrevIntensity, bool bPrevReducedMotion,
                                                const FVector& PrevWind, float NewIntensity, bool bNewReducedMotion,
                                                const FVector& NewWind, float Tolerance = 1e-3f);
/** Board NightEV compensation that prevents directional dimming from over-darkening M_MapBoard while guaranteeing 0 highlight clip. */
UNMATCHED_API float ComputeBoardNightEvDelta(float PresetMapNightEvAdd, float DirIntensityMul, bool bActive);
/** Converts decibels (<= 0) to linear gain. */
UNMATCHED_API float DbToLinear(float Db);
/** Luminance-preserving multiplicative mist/fog tint so white-ish tint vectors [~1,1,1] never wash dark surrounds white. */
UNMATCHED_API FLinearColor ApplyMoodTint(const FLinearColor& BaseColor, const FLinearColor& Tint, float Blend,
                                         float MinLum, float MaxLum, float MaxChannel, float LumLiftWeight = 0.48f);
/** Enclosure-guarded ConceptPaste mist opacity (indoor_windowed adds 0; underground caps add <= 0.08; total <= 0.30). */
UNMATCHED_API float EffectiveMistOpacity(float BaseOpacity, float MistAdd, ES08WeatherEnclosure Enclosure);
/** Localized UI-ACC-016 sound-description subtitle for a weather preset transition (empty for clear). */
UNMATCHED_API FString SubtitleForPreset(const FString& PresetId, bool bRu);
/** Localized UI-ACC-016 sound-description subtitle for thunder. */
UNMATCHED_API FString SubtitleForThunder(bool bRu);
/** Formats the canonical trace line: ARTPREVIEW weather map=... preset=... enclosure=... lpf=... reduced=... */
UNMATCHED_API FString FormatTraceLine(const FString& MapSlug, const FString& PresetId, ES08WeatherEnclosure Enclosure,
                                      float LpfHz, bool bReducedMotion, float Intensity, bool bFrozen,
                                      const FString& Source);
}  // namespace S08Weather

/** Pure world-free weather state machine: smooth preset blending, deterministic lightning/thunder scheduling,
 *  photosensitivity guardrails, enclosure enforcement, Final Stand boost, and subtitle throttling. */
class UNMATCHED_API FS08WeatherController {
public:
  void Configure(const FS08WeatherProfiles& Profiles, const FString& MapSlug, uint32 Seed);
  void Reset();

  void SetTargetPreset(const FS08WeatherProfiles& Profiles, const FString& PresetId,
                       float BlendSeconds = S08WeatherSpec::DefaultBlendSeconds, float IntensityScale = 1.0f,
                       bool bInstant = false);
  void SetFinalStand(bool bEnabled, float CustomBlendSeconds = -1.0f);
  /** < 0 = automatic lightning scheduler; >= 0 = test flash override (still strictly 0 under reducedMotion/frozen/underground). */
  void SetForcedFlash(float FlashLevel);
  /** Immediately triggers a lightning+delayed-thunder event respecting all guardrails (bReducedMotion/bFrozen/underground flash==0). */
  bool ForceTriggerThunder(double NowS, FS08WeatherFrameState& OutState, bool bReducedMotion, bool bFrozen);
  bool ForceTriggerThunder(double NowS, FS08WeatherFrameState& OutState);
  /** Immediately triggers the next weather audio spot with enclosure LPF (bFrozen strictly suppresses). */
  bool ForceTriggerSpot(double NowS, FS08WeatherFrameState& OutState, bool bFrozen, bool bAllowFallback = true);
  bool ForceTriggerSpot(double NowS, FS08WeatherFrameState& OutState);
  /** Queues a forced thunder / spot to execute cleanly inside the next Tick(). */
  void QueueForcedThunder();
  void QueueForcedSpot();
  void Tick(float DeltaSeconds, double NowS, bool bReducedMotion, bool bFrozen, FS08WeatherFrameState& OutState);

  bool CanEmitSubtitle(double NowS) const;
  void NoteSubtitleEmitted(double NowS);

  const FString& GetMapSlug() const { return MapSpec.Slug; }
  const FS08WeatherMapSpec& GetMapSpec() const { return MapSpec; }
  TArray<FString> GetAllowedPresetsForActiveMap() const;
  const FString& GetFromPresetId() const { return FromPreset.Id; }
  const FS08WeatherPresetSpec& GetFromPreset() const { return FromPreset; }
  const FString& GetTargetPresetId() const { return TargetPreset.Id; }
  const FS08WeatherPresetSpec& GetTargetPreset() const { return TargetPreset; }
  ES08WeatherEnclosure GetEnclosure() const { return MapSpec.Enclosure; }
  float GetEffectiveLpfHz() const { return S08Weather::EffectiveLpfHz(MapSpec); }
  bool IsFinalStand() const { return bFinalStand; }
  float GetFinalStandBlend() const { return FinalStandAlpha; }
  float GetIntensityScale() const { return TargetIntensityScale; }
  bool IsConfigured() const { return bConfigured; }

private:
  bool bConfigured = false;
  FS08WeatherMapSpec MapSpec;
  FS08WeatherPresetSpec FromPreset;
  FS08WeatherPresetSpec TargetPreset;
  float FromIntensityScale = 0.0f;
  float TargetIntensityScale = 1.0f;
  float BlendDurationS = S08WeatherSpec::DefaultBlendSeconds;
  float BlendElapsedS = S08WeatherSpec::DefaultBlendSeconds;
  bool bFinalStand = false;
  float FinalStandAlpha = 0.0f;
  float FinalStandBlendS = S08WeatherSpec::FinalStandBlendSeconds;
  float ForcedFlash = -1.0f;
  bool bLastReducedMotion = false;
  bool bLastFrozen = false;
  bool bPendingForcedThunder = false;
  bool bPendingForcedSpot = false;
  int32 NextForcedSpotIndex = 0;
  FRandomStream Rng;
  double NextLightningAtS = -1.0;
  TArray<double> NextSpotAtS;
  double ActiveFlashStartS = -1.0;
  float ActiveFlashDurationS = 0.16f;
  float ActiveFlashPeak = 0.0f;
  float ActiveSkyPulseMul = 1.0f;
  double LastSubtitleAtS = -1.0e9;
  FString LastNotifiedPreset;
};

/** Live UE runtime owned by AS08BoardActor: loads S08WeatherProfiles.json, spawns/manages CPU Niagara emitters
 *  scaled to ActiveProfile.FrameHalf, and modulates ArtLights, MapPlaneMaterial, and ConceptRuntime.SheetMid/SeaMid. */
struct UNMATCHED_API FS08WeatherRuntime {
  struct FSpawnedEmitter {
    TWeakObjectPtr<UNiagaraComponent> Component;
    FString SystemPath;
    ES08WeatherVfxZone Role = ES08WeatherVfxZone::Perimeter;
    bool bIsCanopy = false;
    bool bIsRain = false;
    float BaseSpawnRate = 30.0f;
    float BaseAlpha = 1.0f;
    float AlphaCap = 1.0f;
    float BaseScale = 1.0f;
    FLinearColor Color = FLinearColor::White;
    bool bHasColor = false;
    FVector WindVec = FVector::ZeroVector;
    bool bHasWindVec = false;
    float ReducedMotionMul = 0.35f;
    // BUG-LIVE-09: cached at emitter spawn time & per-emitter dirty state for UpdateEmitterParams.
    bool bHasUserAlpha = false;
    bool bHasAppliedParams = false;
    float LastAppliedIntensity = -1.0f;
    bool bLastAppliedReducedMotion = false;
    FVector LastAppliedWind = FVector::ZeroVector;
  };

  struct FActiveArc {
    TWeakObjectPtr<UNiagaraComponent> Component;
    float AgeS = 0.0f;
    float DurationS = S08WeatherSpec::LightningArcDurationS;
  };

  struct FBaseRenderSnapshot {
    bool bLightsCaptured = false;
    float DirIntensity = 0.0f;
    FLinearColor DirColor = FLinearColor::White;
    float SkyIntensity = 0.0f;
    FLinearColor SkyColor = FLinearColor::White;
    bool bHasFog = false;
    float FogDensity = 0.0f;
    FLinearColor FogColor = FLinearColor::Black;
    float FogStartDistance = S08WeatherSpec::MinFogStartDistanceUU;
    bool bMapGradeCaptured = false;
    float MapNightEV = 0.0f;
    FLinearColor MapNightTint = FLinearColor::White;
    FLinearColor MapMaskInverseTint = FLinearColor::White;
    float MapMaskSaturation = 1.0f;
  };

  FS08WeatherProfiles Profiles;
  bool bProfilesLoaded = false;
  bool bProfilesOverride = false;
  FString ProfilesStatus = TEXT("unloaded");
  FS08WeatherController Controller;
  FS08WeatherFrameState LastState;
  FBaseRenderSnapshot BaseSnapshot;
  FVector2D EffectiveFrameHalf = FVector2D(469.7, 312.7);
  FString ActiveSource = TEXT("default");
  FString SpawnedVisualKey;
  uint32 LastSeed = 0;
  FString LastGameId;
  bool bLiveTuneOverride = false;
  TOptional<bool> LiveTuneReducedMotion;
  bool bBenchMode = false;
  bool bLastFrozen = false;
  bool bRenderDirty = false;
  bool bWeatherDisabled = false;
  int32 ThunderTriggerCount = 0;
  int32 SpotTriggerCount = 0;
  FString LastThunderBank;
  int32 LastThunderDelayMs = 0;
  FString LastSpotBank;
  // BUG-LIVE-09: runtime-level dirty cache & telemetry counters for UpdateEmitterParams.
  bool bEmitterParamsCacheValid = false;
  float LastEmitterParamsIntensity = -1.0f;
  bool bLastEmitterParamsReducedMotion = false;
  int32 EmitterParamUpdatesApplied = 0;
  int32 EmitterParamUpdatesSkipped = 0;
  int32 EmitterRebuildCount = 0;

  bool EnsureProfilesLoaded(const FString& PathOverride = FString());
  void CaptureLightBase(const TArray<TObjectPtr<AActor>>& ArtLights);
  void CaptureMapGradeBase(UMaterialInstanceDynamic* MapPlaneMaterial, const FS08LightProfile* LightProfile);
  void ConfigureForBoard(const FString& MapSlugOrProfile, const FVector2D& FrameHalf, const FString& GameId,
                         const FString& UserWeatherMode, const FString& CliOverride, bool bInBench, bool bReducedMotion,
                         bool bFrozen);
  bool SetLiveTuneWeather(const FString& PresetOrMode, float IntensityScale, float ForcedFlash,
                          int32 ReducedMotionOverride, int32 FinalStandOverride, bool bInstant);
  bool SetSwitcherWeather(const FString& PresetOrMode, float BlendSeconds = 1.5f, float IntensityScale = -1.0f,
                          int32 ReducedMotionOverride = -1, int32 FinalStandOverride = -1, bool bInstant = false,
                          float FinalStandBlendSeconds = -1.0f);
  bool CyclePreset(int32 Delta, float BlendSeconds = 1.5f);
  bool QueueForcedThunder();
  bool QueueForcedSpot();
  void SetFinalStand(bool bEnabled, float CustomBlendSeconds = -1.0f);
  void ApplyUserMode(const FString& GameId, const FString& UserWeatherMode, const FString& CliOverride, bool bInBench);
  void Tick(AActor& Owner, USceneComponent* Root, const TArray<TObjectPtr<AActor>>& ArtLights,
            UMaterialInstanceDynamic* MapPlaneMaterial, const FS08ConceptPasteRuntime& ConceptRuntime,
            const FS08ConceptPasteSpec& ConceptSpec, bool bLightsOff, float DeltaSeconds, double NowS,
            bool bReducedMotion, bool bFrozen, FS08WeatherFrameState& OutState);
  void ClearEmitters();
  void Clear();

  TArray<FString> GetAllowedPresetsForActiveMap() const;
  FS08WeatherLiveStats GetLiveStats() const;
  int32 ActiveEmitterCount() const;
  int32 ActiveCanopyEmitterCount() const;
  int32 ActiveLiveParticleCount() const;
  FString SummaryString() const;

private:
  TArray<FSpawnedEmitter> Emitters;
  TArray<FActiveArc> ActiveArcs;

  void RebuildEmitters(AActor& Owner, USceneComponent* Root, const FS08WeatherPresetSpec& VisualPreset,
                       bool bReducedMotion, bool bFrozen);
  void SpawnEmitterInstance(AActor& Owner, USceneComponent* Root, const FS08WeatherVfxLayer& Layer,
                            const FString& Tag, const FVector& Loc, float YawDeg, float RateScale,
                            float AlphaOverride, bool bIsCanopy, bool bReducedMotion, bool bFrozen, int32 SeedOffset,
                            float ExplicitSphereRadius = 0.0f, const FVector& ExplicitBoxExtent = FVector::ZeroVector);
  void SpawnLightningArc(AActor& Owner, USceneComponent* Root, const FString& SystemPath, int32 CornerIndex,
                         bool bHasColor, const FLinearColor& Color, bool bFrozen);
  void ApplyRenderModulation(const TArray<TObjectPtr<AActor>>& ArtLights, UMaterialInstanceDynamic* MapPlaneMaterial,
                             const FS08ConceptPasteRuntime& ConceptRuntime, const FS08ConceptPasteSpec& ConceptSpec,
                             bool bLightsOff, const FS08WeatherFrameState& State);
  void UpdateEmitterParams(const FS08WeatherFrameState& State);
};
