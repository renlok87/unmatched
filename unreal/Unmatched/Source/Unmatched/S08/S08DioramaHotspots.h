// 29-Map Interactive Diorama Hotspots (docs/art-pipeline/map-vfx-interactivity-29/DESIGN-BIBLE.md §3).
//
// Data: <ProjectConfigDir>/ArtBoards/DioramaHotspots/<slug>.hotspots.json (staged via Unmatched.Build.cs),
// diagnostic override -ArtDioramaHotspots=<dir>, schema "unmatched.diorama-hotspots/1".
//
// Pure world-free logic (HitTest, IsInsideFrameGuard, EvaluateClick, EvaluateCombatImpact, EvaluateChainTarget,
// SlugOf, LoadFromString) is separated from the UE runtime (FS08DioramaHotspotsRuntime) so core mechanics are
// 100% unit-testable without spawning actors or Niagara components (S08DioramaHotspotsTests.cpp).
#pragma once

#include "CoreMinimal.h"
#include "UObject/ObjectPtr.h"

class AActor;
class UNiagaraComponent;
class UNiagaraSystem;
class USceneComponent;

namespace S08DioramaHotspotsSpec {
inline const TCHAR* const Schema = TEXT("unmatched.diorama-hotspots/1");
inline const TCHAR* const ConfigSubdir = TEXT("ArtBoards/DioramaHotspots");
inline const TCHAR* const FileSuffix = TEXT(".hotspots.json");
inline const TCHAR* const DirOverrideParam = TEXT("ArtDioramaHotspots=");
constexpr int32 MaxHotspotsPerMap = 16;
constexpr int32 MaxConcurrentBursts = 4;
constexpr float FrameGuardMarginUU = 8.0f;
constexpr float DefaultTapDebounceS = 0.45f;
constexpr float DefaultComboCooldownS = 4.5f;
constexpr int32 DefaultComboTaps = 3;
constexpr float DefaultComboWindowS = 10.0f;
constexpr float DefaultBurstDurationS = 1.6f;
constexpr float DefaultSfxGainMul = 0.62f;
constexpr float LoopDeactivateS = 0.55f;
constexpr float Tap1ScaleMul = 0.85f;
constexpr float Tap2ScaleMul = 1.05f;
constexpr float DefaultComboScale = 1.45f;
constexpr float ReducedMotionScaleMul = 0.50f;
constexpr float ChainDelayS = 0.26f;
constexpr float LethalCombatDelayS = 0.35f;
constexpr float HeavyHitScaleMul = 0.70f;
constexpr float HeavyHitSfxGainMul = 0.35f;
constexpr float LethalHitScaleMul = 1.10f;
constexpr float LethalHitSfxGainMul = 0.45f;
constexpr float TapLightBoostMul = 1.35f;
constexpr float ComboLightBoostMul = 1.55f;
constexpr float HoverLightBoostMul = 1.08f;
constexpr float CombatHeavyLightBoostMul = 1.25f;
constexpr float CombatLethalLightBoostMul = 1.45f;
constexpr float LightPulseDurationS = 0.65f;
constexpr float HoverPulseDurationS = 0.35f;
constexpr float HoverThrottleS = 0.35f;
constexpr float BenchLightBoostMul = 1.35f;
constexpr int32 BenchSimTicks = 11;
constexpr float BenchSimDeltaS = 1.0f / 30.0f;
}  // namespace S08DioramaHotspotsSpec

struct UNMATCHED_API FS08DioramaComboSpec {
  int32 Taps = S08DioramaHotspotsSpec::DefaultComboTaps;
  float WindowS = S08DioramaHotspotsSpec::DefaultComboWindowS;
  FString BurstSystem;
  float BurstScale = S08DioramaHotspotsSpec::DefaultComboScale;
  FString SfxBankId;
  FString SecondarySfxBankId;
  int32 SecondaryDelayMs = 0;
  FString ChainHotspotId;
  TArray<FString> PulseLightIds;
  FString NoteRu;
};

struct UNMATCHED_API FS08DioramaHotspotSpec {
  FString Id;
  FString LabelRu;
  FString LabelEn;
  FString ObjectDesc;
  FVector Loc = FVector::ZeroVector;
  float RadiusUU = 65.0f;
  float TapDebounceS = S08DioramaHotspotsSpec::DefaultTapDebounceS;
  float ComboCooldownS = S08DioramaHotspotsSpec::DefaultComboCooldownS;
  FString BurstSystem;
  float BurstScale = 1.0f;
  FLinearColor BurstColor = FLinearColor(1.0f, 1.0f, 1.0f, 1.0f);
  float BurstDurationS = S08DioramaHotspotsSpec::DefaultBurstDurationS;
  FString SfxBankId;
  float SfxGainMul = S08DioramaHotspotsSpec::DefaultSfxGainMul;
  TArray<FString> PulseLightIds;
  bool bComboAllLights = false;
  bool bCombatReactive = false;
  FVector2D ScreenUV = FVector2D::ZeroVector;
  FS08DioramaComboSpec Combo;
};

struct UNMATCHED_API FS08DioramaHotspotSet {
  FString Schema;
  FString MapSlug;
  FString ProfileId;
  FString MapKey;
  FString MusicKey;
  FVector2D FrameHalf = FVector2D::ZeroVector;
  TArray<FS08DioramaHotspotSpec> Hotspots;
  FString SourcePath;

  bool LoadFromString(const FString& JsonText, TArray<FString>& OutErrors);
  bool LoadFile(const FString& FilePath, TArray<FString>& OutErrors);
  const FS08DioramaHotspotSpec* FindById(const FString& Id) const;
  int32 IndexOfId(const FString& Id) const;
};

struct UNMATCHED_API FS08DioramaHotspotState {
  double LastTapTimeS = -1.0e9;
  double ComboWindowStartS = -1.0e9;
  double CooldownUntilS = -1.0e9;
  int32 TapCount = 0;
};

struct UNMATCHED_API FS08DioramaSfxEvent {
  FString BankId;
  float GainMul = S08DioramaHotspotsSpec::DefaultSfxGainMul;
  float DelayS = 0.0f;
};

struct UNMATCHED_API FS08DioramaLightPulseEvent {
  FString LightId;
  float BoostMul = S08DioramaHotspotsSpec::TapLightBoostMul;
  float DurationS = S08DioramaHotspotsSpec::LightPulseDurationS;
  bool bStaticBenchPeak = false;
};

struct UNMATCHED_API FS08DioramaClickResult {
  bool bHit = false;
  bool bTriggered = false;
  bool bBlockedByFrame = false;
  bool bBlockedByCooldown = false;
  bool bBlockedByConcurrency = false;
  bool bCombo = false;
  bool bReducedMotion = false;
  int32 TapIndex = 0;
  FString HotspotId;
  FString BurstSystem;
  FVector BurstLoc = FVector::ZeroVector;
  FLinearColor BurstColor = FLinearColor::White;
  float BurstScale = 1.0f;
  float BurstDurationS = S08DioramaHotspotsSpec::DefaultBurstDurationS;
  TArray<FS08DioramaSfxEvent> SfxEvents;
  TArray<FS08DioramaLightPulseEvent> LightPulses;
  FString ChainHotspotId;
  float ChainDelayS = 0.0f;
};

struct UNMATCHED_API FS08DioramaCombatReaction {
  FString HotspotId;
  FString BurstSystem;
  FVector BurstLoc = FVector::ZeroVector;
  FLinearColor BurstColor = FLinearColor::White;
  float BurstScale = 1.0f;
  float BurstDurationS = S08DioramaHotspotsSpec::DefaultBurstDurationS;
  FString SfxBankId;
  float SfxGainMul = S08DioramaHotspotsSpec::HeavyHitSfxGainMul;
  float DelayS = 0.0f;
  TArray<FS08DioramaLightPulseEvent> LightPulses;
};

namespace S08DioramaHotspots {
/** Resolves canonical slug (<slug> of <slug>.hotspots.json) from slug, profile id, mapImage.name, MapKey or CUID. */
UNMATCHED_API FString SlugOf(const FString& MapNameOrProfileOrBoardId);
/** Default Config/ArtBoards/DioramaHotspots folder, or -ArtDioramaHotspots=<dir> override. */
UNMATCHED_API FString ResolveDir(bool& bOutOverride);
UNMATCHED_API FString FileFor(const FString& Dir, const FString& Slug);
/** Hard frame exclusion guard: true when HitXY lies inside |X| <= FrameHalf.X + Margin && |Y| <= FrameHalf.Y + Margin. */
UNMATCHED_API bool IsInsideFrameGuard(const FVector2D& HitXY, const FVector2D& FrameHalf,
                                      float MarginUU = S08DioramaHotspotsSpec::FrameGuardMarginUU);
/** Nearest hotspot hit outside the frame guard, or INDEX_NONE. */
UNMATCHED_API int32 HitTest(const FS08DioramaHotspotSet& Set, const FVector2D& HitXY,
                            const FVector2D& EffectiveFrameHalf, bool* bOutBlockedByFrame = nullptr);
/** 3D camera raycast hit test: enforces hard Z=0 frame guard first, then intersects each hotspot's own Z=Loc.Z plane
 *  so elevated landmarks (e.g. Z=35..130 UU at -55 deg camera pitch) hit dead-center with zero parallax offset. */
UNMATCHED_API int32 HitTestRay(const FS08DioramaHotspotSet& Set, const FVector& RayOrigin, const FVector& RayDir,
                               const FVector2D& EffectiveFrameHalf, bool* bOutBlockedByFrame = nullptr);
/** Pure two-stage Hearthstone click & 3-tap combo evaluator. */
UNMATCHED_API FS08DioramaClickResult EvaluateClick(const FS08DioramaHotspotSet& Set,
                                                   TArray<FS08DioramaHotspotState>& States,
                                                   const FVector2D& HitXY, const FVector2D& EffectiveFrameHalf,
                                                   double NowS, int32 ActiveBursts, bool bReducedMotion);
/** Pure two-stage Hearthstone click & 3-tap combo evaluator using 3D camera ray (eliminates Z-parallax misses). */
UNMATCHED_API FS08DioramaClickResult EvaluateClickRay(const FS08DioramaHotspotSet& Set,
                                                      TArray<FS08DioramaHotspotState>& States,
                                                      const FVector& RayOrigin, const FVector& RayDir,
                                                      const FVector2D& EffectiveFrameHalf, double NowS,
                                                      int32 ActiveBursts, bool bReducedMotion);
/** Pure chain-reaction payload for a linked hotspot triggered by Combo.ChainHotspotId. */
UNMATCHED_API bool EvaluateChainTarget(const FS08DioramaHotspotSet& Set, const FString& ChainHotspotId,
                                       bool bReducedMotion, FS08DioramaClickResult& OutResult);
/** Pure combat-reactivity evaluator (Damage >= 3 or bLethal; suppressed under reducedMotion). */
UNMATCHED_API int32 EvaluateCombatImpact(const FS08DioramaHotspotSet& Set, const FVector& ImpactWorldLoc,
                                         int32 Damage, bool bLethal, bool bReducedMotion,
                                         TArray<FS08DioramaCombatReaction>& OutReactions);
}  // namespace S08DioramaHotspots

/** Live UE runtime owned by AS08BoardActor: loaded hotspot set, Niagara bursts, delayed chains/SFX/lethal reactions. */
struct UNMATCHED_API FS08DioramaHotspotsRuntime {
  using FLightPulseFn = TFunctionRef<void(const FString& /*LightId*/, float /*BoostMul*/, float /*DurationS*/,
                                          bool /*bStaticBenchPeak*/)>;

  FS08DioramaHotspotSet Set;
  TArray<FS08DioramaHotspotState> States;
  FString LoadedSlug;
  FString Status = TEXT("off");
  FVector2D EffectiveFrameHalf = FVector2D::ZeroVector;
  FString HoveredHotspotId;
  double LastHoverPulseS = -1.0e9;

  bool LoadForMap(const FString& SlugOrProfile, const FVector2D& ProfileFrameHalf,
                  const FString& DirOverride = FString());
  void Clear();
  void ClearActiveBursts();

  int32 HotspotCount() const { return Set.Hotspots.Num(); }
  int32 ActiveBurstCount() const;

  FS08DioramaClickResult TryClick(AActor& Owner, USceneComponent* Root, const FVector& WorldHitAtZ0, double NowS,
                                  bool bReducedMotion, FLightPulseFn LightPulseFn);
  FS08DioramaClickResult TryClickRay(AActor& Owner, USceneComponent* Root, const FVector& RayOrigin,
                                     const FVector& RayDir, double NowS, bool bReducedMotion,
                                     FLightPulseFn LightPulseFn);
  bool UpdateHover(const FVector& WorldHitAtZ0, double NowS, bool bReducedMotion, FLightPulseFn LightPulseFn,
                   FString* OutHoveredId = nullptr);
  bool UpdateHoverRay(const FVector& RayOrigin, const FVector& RayDir, double NowS, bool bReducedMotion,
                      FLightPulseFn LightPulseFn, FString* OutHoveredId = nullptr);
  void ClearHover();
  void NotifyCombatImpact(AActor& Owner, USceneComponent* Root, const FVector& ImpactWorldLoc, int32 Damage,
                          bool bLethal, double NowS, bool bReducedMotion, FLightPulseFn LightPulseFn,
                          TArray<FS08DioramaSfxEvent>& OutImmediateSfx);
  int32 TriggerBenchHotspots(AActor& Owner, USceneComponent* Root, const FString& Filter, FLightPulseFn LightPulseFn);
  void Tick(AActor& Owner, USceneComponent* Root, float DeltaSeconds, double NowS, bool bReducedMotion,
            FLightPulseFn LightPulseFn, TArray<FS08DioramaSfxEvent>& OutDueSfx);

private:
  struct FActiveBurst {
    TWeakObjectPtr<UNiagaraComponent> Component;
    FString HotspotId;
    float AgeS = 0.0f;
    float DurationS = S08DioramaHotspotsSpec::DefaultBurstDurationS;
    bool bDeactivated = false;
    bool bFrozenBench = false;
  };
  enum class EPendingKind : uint8 { Sfx, Chain, CombatReaction };
  struct FPendingAction {
    EPendingKind Kind = EPendingKind::Sfx;
    double DueTimeS = 0.0;
    FS08DioramaSfxEvent Sfx;
    FString ChainHotspotId;
    FS08DioramaCombatReaction Combat;
  };

  TArray<FActiveBurst> ActiveBursts;
  TArray<FPendingAction> PendingActions;

  UNiagaraComponent* SpawnBurst(AActor& Owner, USceneComponent* Root, const FString& HotspotId,
                                const FString& SystemPath, const FVector& Loc, float Scale,
                                const FLinearColor& Color, float DurationS, bool bBenchFrozen,
                                int32 SeedOffset);
};
