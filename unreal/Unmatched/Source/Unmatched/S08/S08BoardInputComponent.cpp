// ROAD-01 Stage 3: US08BoardInputComponent implementation.
#include "S08BoardInputComponent.h"

#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "Engine/GameViewportClient.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "Misc/App.h"
#include "Misc/CommandLine.h"
#include "Misc/ConfigCacheIni.h"
#include "S08ArtView.h"
#include "S08BoardActor.h"
#include "S08BoardArt.h"
#include "S08DevExec.h"
#include "S08FighterActor.h"
#include "S08MoveAnim.h"
#include "S08TraceLog.h"
#include "UnrealClient.h"

US08BoardInputComponent::US08BoardInputComponent() {
  PrimaryComponentTick.bCanEverTick = false;
}

void US08BoardInputComponent::EndPlay(const EEndPlayReason::Type EndPlayReason) {
  ResetForMatchExit();
  Super::EndPlay(EndPlayReason);
}

void US08BoardInputComponent::ResetForMatchExit() {
  MoveInput = FS09MoveInput();
  MoveHoverCell = FIntPoint(-1, -1);
  MovePlatesKey = 0;
  TargetPanUU = FVector::ZeroVector;
  CurrentPanUU = FVector::ZeroVector;
  bMiddleDragging = false;
  ShakeElapsedS = 0.0f;
  ShakeDurationS = 0.0f;
  ShakeAmplitudeUU = 0.0f;
}

void US08BoardInputComponent::SetupCameraForBoard(AActor* OwnerActor, UWorld* World, AS08BoardActor* BoardActor,
                                                  const FS08BoardModel& BoardModel,
                                                  TObjectPtr<ACameraActor>& BoardCamera, FVector& OutLocation,
                                                  float& OutHfov, TArray<FString>& TraceLines) {
  if (!World) return;
  const float Hfov = 35.0f;
  const FVector2D BoardHalf = BoardActor ? BoardActor->GetBoardHalfExtentUU() : S08BoardHalfExtentUU(BoardModel);
  const float SinPitch = FMath::Sin(FMath::DegreesToRadians(55.0f));
  const float CosPitch = FMath::Cos(FMath::DegreesToRadians(55.0f));
  const float Fit = S08K1FitDistanceUU(BoardHalf);
  const float K1Mul = BoardActor ? BoardActor->GetK1DistanceMul() : 1.0f;
  const float Distance = S08K1OverviewDistanceUU(Fit, K1Mul);
  const FVector Location(0.0f, Distance * CosPitch, Distance * SinPitch);
  OutLocation = Location;
  OutHfov = Hfov;

  if (BoardModel.bHasTopology) {
    FS08Trace::Write(FString::Printf(TEXT("CAMERA extents source=%s half=%.1fx%.1f dist=%.1f fit=%.1f k1Mul=%.3f"),
                                     BoardActor && BoardActor->IsMapImageActive() ? TEXT("map-image") : TEXT("map-canvas"),
                                     BoardHalf.X, BoardHalf.Y, Distance, Fit, K1Mul));
  }
  // ART-004 T2.2: zoom parameters from one config (defaults <- game ini [Unmatched.Camera] <- -S08Camera*= overrides).
  CameraZoom.Config = FS08CameraZoomConfig();
  CameraZoom.Config.ApplyIni(GGameIni);
  CameraZoom.Config.ApplyCommandLine(FCommandLine::Get());
  CameraZoom.Config.Sanitize();
  CameraZoom.Reset(Distance, Fit);
  TargetPanUU = FVector::ZeroVector;
  CurrentPanUU = FVector::ZeroVector;
  bMiddleDragging = false;
  ShakeElapsedS = 0.0f;
  ShakeDurationS = 0.0f;
  ShakeAmplitudeUU = 0.0f;

  if (!BoardCamera) {
    FActorSpawnParameters Params;
    Params.Owner = OwnerActor;
    BoardCamera = World->SpawnActor<ACameraActor>(ACameraActor::StaticClass(), Location,
                                                  FRotator(-55.0f, -90.0f, 0.0f), Params);
    if (BoardCamera) {
      BoardCamera->GetCameraComponent()->SetFieldOfView(Hfov);
      if (APlayerController* PC = World->GetFirstPlayerController()) {
        PC->SetViewTarget(BoardCamera);
        PC->bShowMouseCursor = true;
      }
    }
  } else {
    BoardCamera->SetActorLocationAndRotation(Location, FRotator(-55.0f, -90.0f, 0.0f));
  }

  const FString Line = FString::Printf(TEXT("CAMERA dist=%.0f loc=(%.0f,%.0f,%.0f) pitch=-55 yaw=-90"),
                                       Distance, Location.X, Location.Y, Location.Z);
  TraceLines.Add(Line);
  FS08Trace::Write(Line);
  FS08Trace::Write(FString::Printf(
      TEXT("CAMERA config overview=%.1f nearest=%.1f farthest=%.1f zoomRange=%.2f-%.2f fit=%.1f k1Mul=%.3f %s"),
      CameraZoom.Overview, CameraZoom.MinDistance(), CameraZoom.MaxDistance(),
      CameraZoom.ZoomOf(CameraZoom.MaxDistance()), CameraZoom.ZoomOf(CameraZoom.MinDistance()), CameraZoom.Fit,
      K1Mul, *CameraZoom.Config.Describe()));
}

void US08BoardInputComponent::UpdateBoardCamera(float DeltaSeconds, const FS08BoardCameraTickContext& Ctx) {
  if (!Ctx.BoardCamera || !CameraZoom.IsReady()) return;
  APlayerController* PC = Ctx.World ? Ctx.World->GetFirstPlayerController() : nullptr;
  // Contract 2.3 (AUD-P1-28): block board camera wheel/Space whenever focus is absent or any modal/overlay is open.
  if (PC && Ctx.bViewportHasFocus && (Ctx.bGameplayCameraOpen || Ctx.ArtView != nullptr)) {
    if (!Ctx.bCursorOverHud) {
      if (PC->WasInputKeyJustPressed(EKeys::MouseScrollUp)) ApplyWheel(+1, ES08InputSource::Os);
      if (PC->WasInputKeyJustPressed(EKeys::MouseScrollDown)) ApplyWheel(-1, ES08InputSource::Os);
    }
    if (PC->WasInputKeyJustPressed(EKeys::SpaceBar) && Ctx.CombatSkipFrame != GFrameCounter) {
      ApplySpace(ES08InputSource::Os);
    }
  }

  const FVector2D BoardHalf =
      (Ctx.BoardModel && Ctx.BoardModel->bHasTopology)
          ? (Ctx.BoardActor ? Ctx.BoardActor->GetBoardHalfExtentUU() : S08BoardHalfExtentUU(*Ctx.BoardModel))
          : FVector2D(480.0f, 340.0f);
  const FVector2D PanLimit(FMath::Max(120.0f, BoardHalf.X * 0.55f), FMath::Max(90.0f, BoardHalf.Y * 0.55f));
  if (PC && Ctx.bViewportHasFocus && Ctx.bGameplayCameraOpen && Ctx.ArtView == nullptr && !Ctx.bBench) {
    // Arrow-key board panning (never collides with Unmatched action hotkeys M/A/S/D/E/R/H).
    const float SafeDt = FMath::Clamp(DeltaSeconds, 0.0f, 0.05f);
    const float ZoomScale = FMath::Clamp(CameraZoom.Current / FMath::Max(CameraZoom.Overview, 1.0f), 0.35f, 1.0f);
    const float PanSpeed = 620.0f * ZoomScale;
    FVector2D ArrowDir = FVector2D::ZeroVector;
    if (PC->IsInputKeyDown(EKeys::Right)) ArrowDir.X += 1.0f;
    if (PC->IsInputKeyDown(EKeys::Left)) ArrowDir.X -= 1.0f;
    if (PC->IsInputKeyDown(EKeys::Down)) ArrowDir.Y += 1.0f;
    if (PC->IsInputKeyDown(EKeys::Up)) ArrowDir.Y -= 1.0f;
    if (!ArrowDir.IsNearlyZero()) {
      ArrowDir.Normalize();
      TargetPanUU.X = FMath::Clamp(TargetPanUU.X + ArrowDir.X * PanSpeed * SafeDt, -PanLimit.X, PanLimit.X);
      TargetPanUU.Y = FMath::Clamp(TargetPanUU.Y + ArrowDir.Y * PanSpeed * SafeDt, -PanLimit.Y, PanLimit.Y);
    }
    // Middle-mouse drag panning (natural board exploration over all 29 4K diorama maps).
    if (PC->IsInputKeyDown(EKeys::MiddleMouseButton) && (!Ctx.bCursorOverHud || bMiddleDragging)) {
      float MX = 0.0f, MY = 0.0f;
      if (PC->GetMousePosition(MX, MY)) {
        const FVector2D MouseNow(MX, MY);
        if (bMiddleDragging) {
          const FVector2D DeltaPx = MouseNow - LastDragMouse;
          const float DragScale = 1.15f * ZoomScale;
          TargetPanUU.X = FMath::Clamp(TargetPanUU.X - DeltaPx.X * DragScale, -PanLimit.X, PanLimit.X);
          TargetPanUU.Y = FMath::Clamp(TargetPanUU.Y - DeltaPx.Y * DragScale, -PanLimit.Y, PanLimit.Y);
        }
        LastDragMouse = MouseNow;
        bMiddleDragging = true;
      }
    } else {
      bMiddleDragging = false;
    }
  } else {
    bMiddleDragging = false;
  }
  const float PanAlpha = 1.0f - FMath::Exp(-12.0f * FMath::Clamp(DeltaSeconds, 0.0f, 0.1f));
  CurrentPanUU = FMath::Lerp(CurrentPanUU, TargetPanUU, PanAlpha);
  if ((CurrentPanUU - TargetPanUU).SizeSquared() < 0.01f) CurrentPanUU = TargetPanUU;

  // Procedural damped camera impact shake (strictly zero in -Bench / ReducedMotion).
  FVector ShakeOffset = FVector::ZeroVector;
  if (ShakeDurationS > 0.0f && ShakeAmplitudeUU > 0.0f) {
    ShakeElapsedS += FMath::Clamp(DeltaSeconds, 0.0f, 0.05f);
    if (ShakeElapsedS >= ShakeDurationS || Ctx.bBench || Ctx.bReducedMotion) {
      ShakeDurationS = 0.0f;
      ShakeAmplitudeUU = 0.0f;
      ShakeElapsedS = 0.0f;
    } else {
      ShakeOffset = EvalCameraShake(ShakeElapsedS, ShakeDurationS, ShakeAmplitudeUU, ShakeDir2D);
    }
  }

  FVector FocusTarget = FVector::ZeroVector;
  if (CameraZoom.WantsFollow() && Ctx.BoardModel && Ctx.Fighters) {
    const FString& FocusId =
        !Ctx.CommandSelectedFighterId.IsEmpty() ? Ctx.CommandSelectedFighterId : Ctx.SelectedFighterId;
    for (const FS08BoardFighter& Entry : *Ctx.Fighters) {
      if (Entry.Id == FocusId && Entry.IsAlive()) {
        FocusTarget = Ctx.BoardModel->CellToWorld(Entry.X, Entry.Y) + FVector(0.0f, 0.0f, 28.0f);
        break;
      }
    }
    if (Ctx.BoardModel->bHasTopology) {
      FocusTarget.X = FMath::Clamp(FocusTarget.X, -BoardHalf.X, BoardHalf.X);
      FocusTarget.Y = FMath::Clamp(FocusTarget.Y, -BoardHalf.Y, BoardHalf.Y);
    }
  }
  CameraZoom.SetFocusTarget(FocusTarget);
  CameraZoom.Tick(DeltaSeconds);
  if (Ctx.ArtView) {
    FVector Location;
    FRotator Rotation;
    Ctx.ArtView->Cam.Pose(CameraZoom.CurrentFocus, CameraZoom.Current, Location, Rotation);
    Ctx.BoardCamera->SetActorLocationAndRotation(Location, Rotation);
  } else {
    const float Pitch = FMath::DegreesToRadians(55.0f);
    Ctx.BoardCamera->SetActorLocationAndRotation(
        CameraZoom.CurrentFocus + CurrentPanUU + ShakeOffset +
            FVector(0.0f, CameraZoom.Current * FMath::Cos(Pitch), CameraZoom.Current * FMath::Sin(Pitch)),
        FRotator(-55.0f, -90.0f, 0.0f));
  }
  if (Ctx.BoardActor) {
    const float Ratio = CameraZoom.Current / CameraZoom.Overview;
    Ctx.BoardActor->SetFighterLabelZoomRatio(
        Ratio, Ratio < 0.4f && (!Ctx.SelectedFighterId.IsEmpty() || !Ctx.CommandSelectedFighterId.IsEmpty()));
  }
}

bool US08BoardInputComponent::PickBoardUnderCursor(APlayerController* PC, AS08BoardActor* BoardActor,
                                                   FIntPoint& OutCell, FString& OutFighterId) const {
  OutCell = FIntPoint(-1, -1);
  OutFighterId.Reset();
  if (!PC || !BoardActor) return false;
  // The fighter actor under the cursor (selection only, MS-R-71 step 2).
  FHitResult Hit;
  if (PC->GetHitResultUnderCursor(ECC_Visibility, false, Hit)) {
    if (const AS08FighterActor* Actor = Cast<AS08FighterActor>(Hit.GetActor())) OutFighterId = Actor->GetFighterId();
  }
  // 04 §6.2: the space is the ray to the board plane - 3D decor of the ENV-MAPS islands and the figures never decide it.
  FVector Origin, Direction;
  if (!PC->DeprojectMousePositionToWorld(Origin, Direction) || FMath::IsNearlyZero(Direction.Z)) {
    return !OutFighterId.IsEmpty();
  }
  const double PlaneZ = 0.0;  // the play plane (04 §6.2; CellToWorld works at z = 0)
  const double T = (PlaneZ - Origin.Z) / Direction.Z;
  if (T <= 0.0) return !OutFighterId.IsEmpty();
  int32 X = -1, Y = -1;
  if (BoardActor->WorldToCell(Origin + Direction * T, X, Y)) OutCell = FIntPoint(X, Y);
  return OutCell.X >= 0 || !OutFighterId.IsEmpty();
}

bool US08BoardInputComponent::ViewportHasFocus(UWorld* World) const {
  UGameViewportClient* ViewportClient = World ? World->GetGameViewport() : nullptr;
  if (!ViewportClient || !ViewportClient->Viewport) return false;
  // -DevExec (tools/dev/DEV-LOOP.md): the driver clicks a background window through synthetic Slate events.
  if (S08DevExec::Active()) return true;
  return FApp::HasFocus() && ViewportClient->Viewport->HasFocus();
}

void US08BoardInputComponent::ApplyWheel(int32 Direction, ES08InputSource Source) {
  if (!CameraZoom.IsReady()) return;
  const TCHAR* Dir = Direction > 0 ? TEXT("in") : TEXT("out");
  const FS08ZoomStep Step = CameraZoom.Wheel(Direction);
  FS08Trace::Write(FString::Printf(TEXT("INPUT wheel dir=%s src=%s"), Dir, S08InputSourceName(Source)));
  FS08Trace::Write(FString::Printf(
      TEXT("CAMERA wheel dir=%s src=%s from=%.1f to=%.1f requested=%.1f zoom=%.2f clamp=%d limit=%s animMs=%.0f follow=%d"),
      Dir, S08InputSourceName(Source), Step.From, Step.To, Step.Requested, CameraZoom.ZoomOf(Step.To),
      Step.bClamped ? 1 : 0, S08ZoomLimitName(Step.Limit), Step.Seconds * 1000.0f,
      CameraZoom.WantsFollow() ? 1 : 0));
  if (Step.bClamped) {
    FS08Trace::Write(FString::Printf(
        TEXT("CAMERA clamp limit=%s src=%s dist=%.1f requested=%.1f zoom=%.2f range=%.2f-%.2f"),
        S08ZoomLimitName(Step.Limit), S08InputSourceName(Source), Step.To, Step.Requested,
        CameraZoom.ZoomOf(Step.To), CameraZoom.ZoomOf(CameraZoom.MaxDistance()),
        CameraZoom.ZoomOf(CameraZoom.MinDistance())));
  }
}

void US08BoardInputComponent::ApplySpace(ES08InputSource Source) {
  if (!CameraZoom.IsReady()) return;
  TargetPanUU = FVector::ZeroVector;
  const FS08ZoomStep Step = CameraZoom.ReturnToOverview();
  FS08Trace::Write(FString::Printf(TEXT("INPUT space src=%s"), S08InputSourceName(Source)));
  FS08Trace::Write(FString::Printf(
      TEXT("CAMERA space src=%s from=%.1f to=%.1f zoom=%.2f animMs=%.0f follow=%d"),
      S08InputSourceName(Source), Step.From, Step.To, CameraZoom.ZoomOf(Step.To), Step.Seconds * 1000.0f,
      CameraZoom.WantsFollow() ? 1 : 0));
}

void US08BoardInputComponent::TriggerImpactShake(float AmplitudeUU, float DurationSeconds,
                                                 const FVector2D& ImpulseDir2D) {
  if (AmplitudeUU <= 0.0f || DurationSeconds <= 0.0f) return;
  const float RemainingAmp =
      (ShakeDurationS > 0.0f && ShakeElapsedS < ShakeDurationS)
          ? ShakeAmplitudeUU * FMath::Exp(-4.5f * (ShakeElapsedS / ShakeDurationS))
          : 0.0f;
  if (AmplitudeUU < RemainingAmp) return;
  ShakeAmplitudeUU = FMath::Clamp(AmplitudeUU, 0.0f, 28.0f);
  ShakeDurationS = FMath::Clamp(DurationSeconds, 0.05f, 0.6f);
  ShakeElapsedS = 0.0f;
  ShakeDir2D = ImpulseDir2D.IsNearlyZero() ? FVector2D(1.0f, 0.0f) : ImpulseDir2D.GetSafeNormal();
}

FVector US08BoardInputComponent::EvalCameraShake(float ElapsedS, float DurationS, float AmplitudeUU,
                                                 const FVector2D& Dir2D) {
  if (ElapsedS < 0.0f || DurationS <= 0.0f || ElapsedS >= DurationS || AmplitudeUU <= 0.0f) {
    return FVector::ZeroVector;
  }
  const float U = ElapsedS / DurationS;
  const float Decay = FMath::Exp(-4.8f * U) * (1.0f - U);
  const float Primary = FMath::Sin(ElapsedS * 44.0f) * AmplitudeUU * Decay;
  const float Cross = FMath::Cos(ElapsedS * 61.0f) * AmplitudeUU * 0.45f * Decay;
  const FVector2D SafeDir = Dir2D.IsNearlyZero() ? FVector2D(1.0f, 0.0f) : Dir2D.GetSafeNormal();
  const FVector2D Perp(-SafeDir.Y, SafeDir.X);
  const FVector2D XY = SafeDir * Primary + Perp * Cross;
  const float Z = FMath::Sin(ElapsedS * 53.0f) * AmplitudeUU * 0.35f * Decay;
  return FVector(XY.X, XY.Y, Z);
}

bool US08BoardInputComponent::TryMoveSkip(UWorld* World, AS08BoardActor* BoardActor, bool bCanSkip,
                                          FKey& OutPressedKey, int32& OutSkippedCount) const {
  OutSkippedCount = 0;
  if (!BoardActor || !BoardActor->AnyFighterMoving() || !bCanSkip) return false;
  const APlayerController* PC = World ? World->GetFirstPlayerController() : nullptr;
  if (!PC) return false;
  const FKey* Pressed =
      S08Motion::MoveSkipKeys().FindByPredicate([PC](const FKey& Key) { return PC->WasInputKeyJustPressed(Key); });
  if (!Pressed) return false;
  OutPressedKey = *Pressed;
  OutSkippedCount = BoardActor->SkipFighterMoves();
  return true;
}
