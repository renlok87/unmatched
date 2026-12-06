// In-Game Live Weather Switcher Bar (SS08WeatherSwitcherBar), Console Commands (s08.Weather / s08.WeatherBar),
// and Automated Live-Match Full-Parameter Weather Sweep (FS08WeatherPlaytestSweep).
//
// Pure world-free step builder & telemetry JSON serializer (S08WeatherSwitcher::*) are always compiled so
// automation tests (S08WeatherTests.cpp) verify outdoor/semi_open/indoor_windowed/underground step lists and
// telemetry serialization without spawning a world. Interactive Slate UI, console commands, and live sweep
// runtime are gated behind !UE_BUILD_SHIPPING.
#pragma once

#include "CoreMinimal.h"
#include "S08Weather.h"

#if !UE_BUILD_SHIPPING
#include "Widgets/SCompoundWidget.h"
#endif

enum class ES08WeatherSweepAction : uint8 {
  DefaultResolved,
  Preset,
  FinalStand,
  ForceThunder,
  ForceSpot,
  ReducedMotion,
  ModeOff,
  RestoreAuto,
};

UNMATCHED_API const TCHAR* S08WeatherSweepActionName(ES08WeatherSweepAction Action);

struct UNMATCHED_API FS08WeatherSweepStep {
  int32 Index = 0;
  ES08WeatherSweepAction Action = ES08WeatherSweepAction::Preset;
  FString Label;
  FString PresetId;
  bool bFinalStand = false;
  bool bReducedMotion = false;
  bool bTriggerThunder = false;
  bool bTriggerSpot = false;
  bool bModeOff = false;
  bool bRestoreAuto = false;
};

struct UNMATCHED_API FS08WeatherSweepRecord {
  int32 Index = 0;
  FString Label;
  FString Action;
  FString Preset;
  FString Source;
  FString Enclosure;
  float Intensity = 0.0f;
  float BlendAlpha = 1.0f;
  int32 Emitters = 0;
  int32 LiveParticles = 0;
  int32 CanopyEmitters = 0;
  float Flash = 0.0f;
  float PeakFlash = 0.0f;
  float EndFlash = 0.0f;
  float LanternFlickerMul = 1.0f;
  bool bLpfEnabled = false;
  float LpfHz = 0.0f;
  int32 WeatherBedsPlaying = 0;
  TArray<FString> WeatherBedIds;
  bool bReducedMotion = false;
  bool bFinalStand = false;
  bool bThunderTriggered = false;
  FString ThunderBank;
  int32 ThunderDelayMs = 0;
  bool bThunderSubtitleEmitted = false;
  bool bSpotTriggered = false;
  FString SpotBank;
  float Fps = 0.0f;
  float FrameMs = 0.0f;
  FString MatchStage;
  int32 TurnNumber = 0;
  bool bInCombat = false;
  FString Screenshot;
  bool bScreenshotSaved = false;
};

struct UNMATCHED_API FS08WeatherSweepReport {
  FString MapSlug;
  FString Enclosure;
  FString GameId;
  float StepSeconds = 2.6f;
  int32 TotalSteps = 0;
  bool bCompleted = false;
  float StartedAtS = 0.0f;
  float FinishedAtS = 0.0f;
  TArray<FString> AllowedPresets;
  TArray<FS08WeatherSweepRecord> Steps;
};

struct UNMATCHED_API FS08WeatherBarDockRect {
  float Left = 290.0f;
  float Top = 12.0f;
  float MaxWidth = 1250.0f;
  float MaxHeight = 56.0f;

  float Right() const { return Left + MaxWidth; }
  float Bottom() const { return Top + MaxHeight; }
};

namespace S08WeatherSwitcher {
inline const TCHAR* const TelemetrySchema = TEXT("unmatched.weather-sweep-telemetry/1");
inline const TCHAR* const SwitcherParam = TEXT("S08WeatherSwitcher");
inline const TCHAR* const SweepDirParam = TEXT("S08WeatherSweepDir=");
inline const TCHAR* const SweepStepParam = TEXT("S08WeatherSweepStepS=");
inline const TCHAR* const SweepExitParam = TEXT("S08WeatherSweepExit");
constexpr float DefaultSweepStepSeconds = 2.6f;

/** BUG-LIVE-08: computes the zero-overlap top-strip dock rect (x=290..1540, y=12..68 at 1920x1080; height <= 56 px)
 *  strictly between UI-HUD-TOP (x<=276) and UI-HUD-PANEL-OPP (x>=1556) and above UI-HUD-PENDING/SLOT (y>=80). */
UNMATCHED_API FS08WeatherBarDockRect ComputeBarDockRect(float ViewportWidth = 1920.0f, float ViewportHeight = 1080.0f);

UNMATCHED_API bool BarFlagFromCommandLine(const TCHAR* CommandLine = nullptr);
UNMATCHED_API FString SweepDirFromCommandLine(const TCHAR* CommandLine = nullptr);
UNMATCHED_API float SweepStepSecondsFromCommandLine(const TCHAR* CommandLine = nullptr);
UNMATCHED_API bool SweepExitOnDoneFromCommandLine(const TCHAR* CommandLine = nullptr);

/** Picks the most visually intense allowed weather preset for Final Stand / fallback checks. */
UNMATCHED_API FString SelectMostIntensePreset(const FS08WeatherMapSpec& Map);
/** Picks the best thunder-capable allowed preset on this map (or falls back to most intense). */
UNMATCHED_API FString SelectThunderPreset(const FS08WeatherProfiles& Profiles, const FS08WeatherMapSpec& Map);
/** Picks the best audio.spots-capable allowed preset on this map (or falls back to most intense). */
UNMATCHED_API FString SelectSpotPreset(const FS08WeatherProfiles& Profiles, const FS08WeatherMapSpec& Map);
/** Builds the complete ordered live-match sweep step list for a map:
 *  default -> all Allowed[] (plus clear) -> FinalStand -> ForceThunder -> ForceSpot -> ReducedMotion -> off -> auto. */
UNMATCHED_API TArray<FS08WeatherSweepStep> BuildSweepSteps(const FS08WeatherProfiles& Profiles, const FString& MapSlug);
/** Serializes the full weather sweep report into weather-sweep-telemetry.json format. */
UNMATCHED_API FString SerializeSweepTelemetryJson(const FS08WeatherSweepReport& Report);
/** Formats the canonical WEATHER-SWEEP step=... trace line. */
UNMATCHED_API FString FormatSweepStepTraceLine(const FS08WeatherSweepRecord& Record, int32 TotalSteps);
}  // namespace S08WeatherSwitcher

#if !UE_BUILD_SHIPPING

class SBorder;
class SHorizontalBox;
class STextBlock;

struct FS08WeatherSwitcherBarSnapshot {
  FS08WeatherLiveStats Stats;
  int32 WeatherBedsPlaying = 0;
  float Fps = 0.0f;
  bool bSweepRunning = false;
  int32 SweepStepIndex = 0;
  int32 SweepTotalSteps = 0;
  FString SweepStepLabel;
  FString LastActionNote;
};

struct FS08WeatherSwitcherBarCallbacks {
  TFunction<void(int32)> OnCyclePreset;
  TFunction<void(const FString&)> OnSelectPreset;
  TFunction<void()> OnToggleReducedMotion;
  TFunction<void()> OnToggleFinalStand;
  TFunction<void()> OnForceThunder;
  TFunction<void()> OnForceSpot;
  TFunction<void()> OnToggleSweep;
  TFunction<void()> OnClose;
};

/** Compact translucent dark-glass top-strip HUD bar (x=290..1540, y=12..68, <=56px) toggled via F8 / s08.WeatherBar. */
class UNMATCHED_API SS08WeatherSwitcherBar : public SCompoundWidget {
public:
  SLATE_BEGIN_ARGS(SS08WeatherSwitcherBar) {}
  SLATE_END_ARGS()

  void Construct(const FArguments& InArgs, FS08WeatherSwitcherBarCallbacks InCallbacks,
                 const FS08WeatherBarDockRect& InDockRect = S08WeatherSwitcher::ComputeBarDockRect());
  void UpdateSnapshot(const FS08WeatherSwitcherBarSnapshot& InSnapshot);
  bool ContainsViewportPoint(float ViewportX, float ViewportY) const;

private:
  void RebuildPresetRow();
  TSharedRef<SWidget> MakeChipButton(const FString& Label, const FString& ToolTip, TFunction<FLinearColor()> BgColorFn,
                                     TFunction<FLinearColor()> TextColorFn, TFunction<void()> OnClick);

  FS08WeatherSwitcherBarCallbacks Callbacks;
  FS08WeatherSwitcherBarSnapshot Snapshot;
  FString BuiltMapSignature;
  TSharedPtr<SBorder> PanelFrame;
  TSharedPtr<STextBlock> StatusText;
  TSharedPtr<STextBlock> SweepBadgeText;
  TSharedPtr<STextBlock> NoteText;
  TSharedPtr<SHorizontalBox> PresetRow;
};

/** Automated full-parameter weather sweep running cleanly inside a live playable match. */
struct FS08WeatherPlaytestSweep {
  bool bArmedFromCli = false;
  bool bExitOnDone = false;
  bool bRunning = false;
  bool bCompleted = false;
  FString OutputDir;
  float StepSeconds = S08WeatherSwitcher::DefaultSweepStepSeconds;

  float ReadyAtElapsed = -1.0f;
  int32 CurrentIndex = -1;
  float StepElapsed = 0.0f;
  bool bStepActionTriggered = false;
  int32 TicksSinceTrigger = 0;
  bool bStepShotRequested = false;
  float StepShotRequestedAt = -1.0f;
  FString StepShotFile;
  FString StepShotAbsPath;

  int32 StepStartThunderCount = 0;
  int32 StepStartSpotCount = 0;
  float StepPeakFlash = 0.0f;
  bool bStepThunderSubtitle = false;
  double StepFrameMsSum = 0.0;
  int32 StepFrameCount = 0;
  // BUG-LIVE-09: throttle expensive particle counting in TickWeatherSwitcher to 10 Hz.
  float TelemetryRefreshAccum = 0.0f;
  FS08WeatherLiveStats CachedLiveStats;

  TArray<FS08WeatherSweepStep> Steps;
  FS08WeatherSweepReport Report;

  void ResetRunState();
};

/** GameMode-owned session holding the Slate bar, viewport overlay, live sweep, and smoothed FPS readout. */
struct FS08WeatherSwitcherSession {
  bool bBarVisible = false;
  bool bBarAttached = false;
  float UiRefreshAccum = 0.0f;
  float SmoothedFps = 60.0f;
  FString LastActionNote;
  TSharedPtr<SWidget> OverlayRoot;
  TSharedPtr<SS08WeatherSwitcherBar> BarWidget;
  FS08WeatherPlaytestSweep Sweep;
};

#endif  // !UE_BUILD_SHIPPING
