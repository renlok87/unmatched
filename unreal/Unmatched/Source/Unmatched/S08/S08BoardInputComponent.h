// ROAD-01 Stage 3: UActorComponent owning board camera zoom/pan rig, cursor raypick,
// MoveInput / move-plate hover tracking, UpdateBoardCamera, and TryMoveSkip.
#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "InputCoreTypes.h"
#include "S08ArtHud.h"
#include "S08BoardModel.h"
#include "../S09/S09MoveInput.h"
#include "S08BoardInputComponent.generated.h"

class AActor;
class ACameraActor;
class APlayerController;
class AS08BoardActor;
class UWorld;
struct FS08ArtViewSession;

struct FS08BoardCameraTickContext {
  UWorld* World = nullptr;
  ACameraActor* BoardCamera = nullptr;
  AS08BoardActor* BoardActor = nullptr;
  const FS08BoardModel* BoardModel = nullptr;
  const TArray<FS08BoardFighter>* Fighters = nullptr;
  const FS08ArtViewSession* ArtView = nullptr;
  FString SelectedFighterId;
  FString CommandSelectedFighterId;
  bool bGameplayCameraOpen = false;
  bool bViewportHasFocus = false;
  bool bCursorOverHud = false;
  bool bBench = false;
  bool bReducedMotion = false;
  uint64 CombatSkipFrame = MAX_uint64;
};

UCLASS(ClassGroup = (S08))
class UNMATCHED_API US08BoardInputComponent : public UActorComponent {
  GENERATED_BODY()

public:
  US08BoardInputComponent();

  virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;

  void ResetForMatchExit();

  /** Fits the K1 overview camera to BoardModel/BoardActor, configuring CameraZoom and spawning/moving BoardCamera. */
  void SetupCameraForBoard(AActor* OwnerActor, UWorld* World, AS08BoardActor* BoardActor,
                           const FS08BoardModel& BoardModel, TObjectPtr<ACameraActor>& BoardCamera,
                           FVector& OutLocation, float& OutHfov, TArray<FString>& TraceLines);

  /** Per-frame camera zoom/follow/ArtView tick with Contract 2.3 modal/focus gating. */
  void UpdateBoardCamera(float DeltaSeconds, const FS08BoardCameraTickContext& Ctx);

  /** Raycasts cursor to the board play plane (z=0) and fighter actor hit; false off the board. */
  bool PickBoardUnderCursor(APlayerController* PC, AS08BoardActor* BoardActor, FIntPoint& OutCell,
                            FString& OutFighterId) const;

  /** True when the game viewport has OS foreground focus (or -DevExec synthetic input is active). */
  bool ViewportHasFocus(UWorld* World) const;

  /** Applies wheel zoom step and emits INPUT/CAMERA trace lines. */
  void ApplyWheel(int32 Direction, ES08InputSource Source);

  /** Applies Space return-to-overview and emits INPUT/CAMERA trace lines. */
  void ApplySpace(ES08InputSource Source);

  /** Triggers a brief damped camera impact shake (suppressed in -Bench / ReducedMotion). */
  void TriggerImpactShake(float AmplitudeUU, float DurationSeconds, const FVector2D& ImpulseDir2D = FVector2D(1.0f, 0.0f));

  /** Pure damped harmonic shake evaluator (exposed for automation tests). */
  static FVector EvalCameraShake(float ElapsedS, float DurationS, float AmplitudeUU, const FVector2D& Dir2D);

  /** Current smooth board pan offset in world XY (uu); zero at rest / after Space. */
  FVector GetPanOffsetUU() const { return CurrentPanUU; }

  /** Checks S08Motion::MoveSkipKeys() and jumps moving figures to final pose; returns true when skipped. */
  bool TryMoveSkip(UWorld* World, AS08BoardActor* BoardActor, bool bCanSkip, FKey& OutPressedKey,
                   int32& OutSkippedCount) const;

  // ---- Owned camera zoom & board move-selection input state ----
  FS08CameraZoom CameraZoom;
  FS09MoveInput MoveInput;
  FIntPoint MoveHoverCell = FIntPoint(-1, -1);
  uint32 MovePlatesKey = 0;

 private:
  FVector TargetPanUU = FVector::ZeroVector;
  FVector CurrentPanUU = FVector::ZeroVector;
  bool bMiddleDragging = false;
  FVector2D LastDragMouse = FVector2D::ZeroVector;
  float ShakeElapsedS = 0.0f;
  float ShakeDurationS = 0.0f;
  float ShakeAmplitudeUU = 0.0f;
  FVector2D ShakeDir2D = FVector2D(1.0f, 0.0f);
};
