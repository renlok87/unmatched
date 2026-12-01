// Internal helpers and constants shared exclusively across the AS08FlowGameMode
// translation units (not part of the public class surface or UHT reflection).
#pragma once

#include "CoreMinimal.h"
#include "S08ArtHud.h"

class APlayerController;
class FJsonObject;
struct FHitResult;
struct FS08Snapshot;

namespace S08GmInternal {

// ART-004 T1.1 (stage 3) opt-in live K2 measurements: per-client frame timing
// (-S08Perf), the camera-settled gate and the Head-socket projection at shot
// time. Kept out of the UCLASS header so the generated reflection code stays
// identical to the builds diagnosed in v3-live-hookup-diagnosis-2026-09-28.md.
struct FS08ArtProbeState {
  bool bPerfInit = false;
  bool bPerf = false;
  bool bPerfConfigLogged = false;
  bool bPerfSummaryLogged = false;
  bool bCameraSettledLogged = false;
  float WindowStart = 0.0f;
  TArray<float> WindowFrameMs, WindowGpuMs, WindowGameMs, WindowRenderMs;
  TArray<float> RunFrameMs, RunGpuMs, RunGameMs, RunRenderMs;
  TArray<float> StartedFrameMs, StartedGpuMs, StartedGameMs, StartedRenderMs;
  // W4-C: frames with the art HUD plate on screen (UMG vs Slate delta GT);
  // alternate mode splits them by the visible implementation [0]=umg [1]=slate.
  TArray<float> ArtHudFrameMs, ArtHudGpuMs, ArtHudGameMs, ArtHudRenderMs;
  TArray<float> AltFrameMs[2], AltGpuMs[2], AltGameMs[2], AltRenderMs[2];
  // Steady frames of the CURRENT alternate period (paired per-period A/B).
  TArray<float> PeriodGameMs, PeriodGpuMs;
};

inline constexpr float PerfWarmupSeconds = 5.0f;
inline constexpr float PerfWindowSeconds = 5.0f;

// Single process-wide probe state instance (defined in S08FlowGameMode.cpp).
FS08ArtProbeState& ArtProbe();

float PerfPercentile(TArray<float> Values, float Fraction);
float PerfMean(const TArray<float>& Values);
FString PerfStats(const TArray<float>& FrameMs, const TArray<float>& GpuMs,
                  const TArray<float>& GameMs, const TArray<float>& RenderMs);
void WritePerfConfig();

// Defined in S08FlowGameModeDraftInput.cpp (used by HandleClick and TraceOsClick).
bool PickGameplayCursor(APlayerController& Controller, FHitResult& Hit, FVector2D* Screen = nullptr);

// A captured gameState(gameId) response {"raw": <body object or string>}.
// Defined in S08FlowGameModeProbe.cpp (shared with W4-A -Bench in S08FlowGameModeBench.cpp).
bool LoadGameStateFixture(const FString& File, FS08Snapshot& Out, TSharedPtr<FJsonObject>* OutRoot = nullptr);

// Gap between two screen rectangles (0 when they touch or overlap).
inline float RectGap(const FS08ScreenRect& A, const FS08ScreenRect& B) {
  const float Dx = FMath::Max(0.0f, FMath::Max(A.X0 - B.X1, B.X0 - A.X1));
  const float Dy = FMath::Max(0.0f, FMath::Max(A.Y0 - B.Y1, B.Y0 - A.Y1));
  return FMath::Sqrt(Dx * Dx + Dy * Dy);
}

}  // namespace S08GmInternal

namespace S08GmMarkers {

// HUD state markers (P1 acceptance): solid color bars rendered ONLY inside
// the draft panels. The pixel gates in tools/s09 match these exact colors,
// so a board-only capture or a swapped maneuver/discard image fails. The
// colors are deliberately absent from the 3D board palette. Constructed from
// FColor (sRGB bytes): SColorBlock renders linear values and the back buffer
// converts back to sRGB, so the SHOT pixels land on these exact bytes.
inline constexpr FLinearColor ManeuverMarker(FColor(255, 0, 255, 255));          // #FF00FF
inline constexpr FLinearColor DiscardMarker(FColor(0, 255, 255, 255));           // #00FFFF
inline constexpr FLinearColor AttackMarker(FColor(255, 128, 0, 255));            // #FF8000
inline constexpr FLinearColor DefenseMarker(FColor(255, 64, 64, 255));           // #FF4040
inline constexpr FLinearColor ResolveMarker(FColor(64, 255, 64, 255));           // #40FF40
inline constexpr FLinearColor BoostMarker(FColor(255, 255, 64, 255));            // #FFFF40
inline constexpr FLinearColor ResultMarker(FColor(64, 255, 128, 255));           // #40FF80
// GD-033: revealed attack/defense value text (#7CFC00) - distinct from every
// state marker so the pixel gates can demand it in the revealed resolve shot
// and forbid it in the pre-reveal privacy shot.
inline constexpr FLinearColor RevealText(FColor(124, 252, 0, 255));              // #7CFC00
inline constexpr FLinearColor PendingMarker(FColor(64, 128, 255, 255));          // #4080FF
// GD-036: the user-facing Lobby entry panel marker (#40C8FF) - gates the
// lobby-return shot on the CLEAN panel, not on leftover duel artifacts.
inline constexpr FLinearColor LobbyPanelMarker(FColor(64, 200, 255, 255));       // #40C8FF
// GD-035 P3: the owner pending panel's post-reveal combat line (#8040FF) and
// the pending-blocked resolve line (#FF40B0) - distinct from every state
// marker above so pixel gates can demand them exactly where the flag-driven
// render allows them and forbid them everywhere else (pre-reveal privacy).
inline constexpr FLinearColor RevealLineMarker(FColor(128, 64, 255, 255));       // #8040FF
inline constexpr FLinearColor ResolveBlockedMarker(FColor(255, 64, 176, 255));   // #FF40B0
// S09 UX: the explicit scheme-picker panel (#A020FF) - each RGB channel is
// >= 32 away from every marker above (pixel gates use +/-16 tolerance).
inline constexpr FLinearColor SchemeMarker(FColor(160, 32, 255, 255));           // #A020FF
// S10/GD-040: the live-room ABORTED interruption screen (#FF6414) - distinct
// from the #FFD700 result screen so an interrupted match can never be gated
// (or mistaken) for a victory; every channel stays > 16 from all markers
// above (closest is the #FF8000 attack marker: dG=28, dB=20).
inline constexpr FLinearColor InterruptMarker(FColor(255, 100, 20, 255));        // #FF6414

}  // namespace S08GmMarkers
