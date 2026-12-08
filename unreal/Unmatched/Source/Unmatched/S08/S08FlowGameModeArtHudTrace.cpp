// ART-004 viewport projection, hover/zoom input helpers, emulated input plan, and late SHOT trace diagnostics.
#include "S08FlowGameMode.h"
#include "S08FlowGameModeInternal.h"
#include "S08BoardActor.h"
#include "S08FighterActor.h"
#include "S08IconMotion.h"
#include "S08ArtHudStyle.h"
#include "S08ArtHudViews.h"
#include "S08ArtHudWidgets.h"
#include "S08Team.h"
#include "S08TraceLog.h"
#include "Engine/Engine.h"
#include "Engine/GameViewportClient.h"
#include "Engine/World.h"
#include "Framework/Application/SlateApplication.h"
#include "GameFramework/PlayerController.h"
#include "InputCoreTypes.h"
#include "Layout/Visibility.h"
#include "Widgets/Layout/SConstraintCanvas.h"

namespace S08GmArtHudTrace {
// W4-C: the view the viewer sees (alternate mode: the active pair member).
int32 ShownViewIndex(const FS08ArtHudRuntime& ArtHud, int32 Num) {
  const bool bAlternate = static_cast<ES08ArtHudImpl>(ArtHud.Impl) == ES08ArtHudImpl::Alternate;
  return bAlternate ? FMath::Clamp(ArtHud.ActiveView, 0, FMath::Max(0, Num - 1)) : 0;
}
}  // namespace S08GmArtHudTrace

float AS08FlowGameMode::HudPixelsPerUnit() const {
  if (!HudCanvas.IsValid() || !GEngine || !GEngine->GameViewport) return 0.0f;
  FVector2D ViewportPx(0.0, 0.0);
  GEngine->GameViewport->GetViewportSize(ViewportPx);
  const FVector2D Local = HudCanvas->GetPaintSpaceGeometry().GetLocalSize();
  if (ViewportPx.X <= 0.0 || Local.X <= 0.0) return 0.0f;
  return static_cast<float>(ViewportPx.X / Local.X);
}

bool AS08FlowGameMode::WidgetViewportRect(const TSharedPtr<SWidget>& Widget, FS08ScreenRect& OutRect) const {
  OutRect = FS08ScreenRect();
  if (!Widget.IsValid() || !HudCanvas.IsValid() || !GEngine || !GEngine->GameViewport) return false;
  if (Widget->GetVisibility() == EVisibility::Collapsed) return false;
  FVector2D ViewportPx(0.0, 0.0);
  GEngine->GameViewport->GetViewportSize(ViewportPx);
  const FGeometry& CanvasGeo = HudCanvas->GetPaintSpaceGeometry();
  const FVector2D CanvasAbs = CanvasGeo.GetAbsoluteSize();
  if (CanvasAbs.X <= 0.0 || ViewportPx.X <= 0.0) return false;
  const double PxPerAbs = ViewportPx.X / CanvasAbs.X;
  const FGeometry& Geo = Widget->GetPaintSpaceGeometry();
  const FVector2D Pos = (Geo.GetAbsolutePosition() - CanvasGeo.GetAbsolutePosition()) * PxPerAbs;
  const FVector2D Size = Geo.GetAbsoluteSize() * PxPerAbs;
  OutRect = FS08ScreenRect(static_cast<float>(Pos.X), static_cast<float>(Pos.Y),
                           static_cast<float>(Pos.X + Size.X), static_cast<float>(Pos.Y + Size.Y));
  return true;
}

bool AS08FlowGameMode::ProjectToViewport(const FVector& World, FVector2D& OutScreen) const {
  const APlayerController* PC = GetWorld() ? GetWorld()->GetFirstPlayerController() : nullptr;
  // HUD widgets span the whole viewport. Player-relative projection removes the constrained camera rectangle's
  // origin, shifting every world-anchored widget into the letterbox/pillarbox on non-16:9 windows.
  return PC && PC->ProjectWorldLocationToScreen(World, OutScreen, /*bPlayerViewportRelative=*/false);
}

bool AS08FlowGameMode::FigureScreenRect(const FString& FighterId, FS08ScreenRect& OutRect) const {
  const FS08BoardFighter* Fighter = FindFighter(FighterId);
  if (!Fighter || !Fighter->IsAlive() || !BoardActor) return false;
  const AS08FighterActor* Actor = BoardActor->FindFighterActor(FighterId);
  const float Height = Actor ? Actor->GetFigureHeightUU() : 60.0f;
  // W5b-R D-3: an art figure's box includes its team ring (outer edge = the rim, 5c-B1: 28.5 uu hero / 22.23 sidekick; r3 28 / 21.84), so the plate,
  // the icon and the tags keep off the rings (T5.2: the Medusa plate touched Arthur's ring on Cobble).
  const float Radius = (Actor && Actor->HasArtFigure())
      ? (Fighter->bIsHero ? S08TeamRingSpec::HeroRectRadiusUU : S08TeamRingSpec::SidekickRectRadiusUU)
      : 30.0f;
  // MS-T-16 (run D G-LIVE): a figure in flight carries its plate, tags and icon - the box follows the actor, not the
  // snapshot cell it is travelling to (the actor sits on CellToWorld of its cell whenever it is not moving).
  const FVector Base = (Actor && Actor->IsMoving()) ? Actor->GetActorLocation()
                                                    : MatchState.BoardModel.CellToWorld(Fighter->X, Fighter->Y);
  TArray<FVector2D> Points;
  for (const float Z : {0.0f, Height}) {
    for (const float Dx : {-Radius, Radius}) {
      for (const float Dy : {-Radius, Radius}) {
        FVector2D Screen;
        if (!ProjectToViewport(Base + FVector(Dx, Dy, Z), Screen)) return false;
        Points.Add(Screen);
      }
    }
  }
  OutRect = FS08ScreenRect::FromPoints(Points);
  return true;
}

void AS08FlowGameMode::CurrentSelection(FString& OutFighterId, TSet<uint64>& OutLegalCells) const {
  OutFighterId.Reset();
  OutLegalCells.Reset();
  if (CommandUi.Mode == ES09CommandMode::PendingChoice &&
      (!CommandUi.PendingFighterId.IsEmpty() || CommandUi.PendingCells.Num() > 0)) {
    OutFighterId = CommandUi.PendingFighterId;
    OutLegalCells = CommandUi.PendingCells;
  } else if ((CommandUi.Mode == ES09CommandMode::ManeuverDraft || CommandUi.Mode == ES09CommandMode::None) &&
             !CommandUi.SelectedFighterId.IsEmpty()) {
    OutFighterId = CommandUi.SelectedFighterId;
    OutLegalCells = CommandUi.ReachableCells;
  } else if (!SelectedFighterId.IsEmpty()) {
    OutFighterId = SelectedFighterId;
    OutLegalCells = ReachableCells;
  }
}

TArray<FS08CellQuad> AS08FlowGameMode::ProjectCells(const TArray<FIntPoint>& Cells) const {
  TArray<FS08CellQuad> Out;
  const float Half = FS08BoardModel::CellSizeUU * 0.5f;
  for (const FIntPoint& Cell : Cells) {
    const FVector C = MatchState.BoardModel.CellToWorld(Cell.X, Cell.Y);
    FS08CellQuad Quad;
    Quad.Cell = Cell;
    bool bOk = true;
    for (const FVector2D& Corner : {FVector2D(-Half, -Half), FVector2D(Half, -Half), FVector2D(Half, Half),
                                    FVector2D(-Half, Half)}) {
      FVector2D Screen;
      if (!ProjectToViewport(C + FVector(Corner.X, Corner.Y, 0.0f), Screen)) {
        bOk = false;
        break;
      }
      Quad.Screen.Add(Screen);
    }
    if (bOk) Out.Add(MoveTemp(Quad));
  }
  return Out;
}

FString AS08FlowGameMode::PlateFighterIdNow() const {
  FString Selected;
  TSet<uint64> Legal;
  CurrentSelection(Selected, Legal);
  if (!Selected.IsEmpty()) return Selected;
  return ArtHud.HoveredFighterId;
}

void AS08FlowGameMode::ApplyWheel(int32 Direction, ES08InputSource Source) {
  if (BoardInput) BoardInput->ApplyWheel(Direction, Source);
}

void AS08FlowGameMode::ApplySpace(ES08InputSource Source) {
  if (BoardInput) BoardInput->ApplySpace(Source);
}

void AS08FlowGameMode::TraceOsClick(const FKey& Button) {
  APlayerController* PC = GetWorld() ? GetWorld()->GetFirstPlayerController() : nullptr;
  if (!PC || !BoardActor) return;
  FVector2D Screen(-1.0, -1.0);
  FHitResult Hit;
  const bool bHit = S08GmInternal::PickGameplayCursor(*PC, Hit, &Screen);
  const AS08FighterActor* FighterActor = bHit ? Cast<AS08FighterActor>(Hit.GetActor()) : nullptr;
  int32 CellX = -1, CellY = -1;
  const bool bCell = bHit && !FighterActor && BoardActor->WorldToCell(Hit.ImpactPoint, CellX, CellY);
  FS08Trace::Write(FString::Printf(
      TEXT("INPUT click button=%s src=os screen=(%.0f,%.0f) mouse=%d hit=%d actor=%s comp=%s fighter=%s cell=(%d,%d) mode=%d dispatch=1"),
      Button == EKeys::LeftMouseButton ? TEXT("left") : TEXT("right"), Screen.X, Screen.Y, Screen.X >= 0.0 ? 1 : 0,
      bHit ? 1 : 0, Hit.GetActor() ? *Hit.GetActor()->GetName() : TEXT("none"),
      Hit.GetComponent() ? *Hit.GetComponent()->GetName() : TEXT("none"),
      FighterActor ? *FighterActor->GetFighterId() : TEXT("none"), bCell ? CellX : -1, bCell ? CellY : -1,
      static_cast<int32>(CommandUi.Mode)));
}

void AS08FlowGameMode::UpdateHover() {
  APlayerController* PC = GetWorld() ? GetWorld()->GetFirstPlayerController() : nullptr;
  if (!PC || !BoardActor || !BoardActor->IsArtActive()) return;
  float X = 0.0f, Y = 0.0f;
  if (!PC->GetMousePosition(X, Y)) return;
  // Offscreen evidence clients never move the OS cursor: only a cursor that
  // actually moved counts as hover, so K1/K2 frames stay deterministic.
  if (ArtHud.FirstMouse.X < 0.0) ArtHud.FirstMouse = FVector2D(X, Y);
  if (!ArtHud.bMouseMoved && !FVector2D(X, Y).Equals(ArtHud.FirstMouse, 0.5)) ArtHud.bMouseMoved = true;
  if (!ArtHud.bMouseMoved) return;
  FHitResult Hit;
  FString Id;
  if (PC->GetHitResultAtScreenPosition(FVector2D(X, Y), ECC_Visibility, false, Hit)) {
    if (const AS08FighterActor* Actor = Cast<AS08FighterActor>(Hit.GetActor())) Id = Actor->GetFighterId();
  }
  if (Id != ArtHud.HoveredFighterId) {
    const FString Prev = ArtHud.HoveredFighterId;
    ArtHud.HoveredFighterId = Id;
    FS08Trace::Write(FString::Printf(TEXT("INPUT hover src=os screen=(%.0f,%.0f) fighter=%s"), X, Y,
                                     Id.IsEmpty() ? TEXT("none") : *Id));
    S08FxHoverChanged(Id, Prev);  // Z-2 FX-06: the CUE-001 rim follows the hovered figure
  }
  // Track the board space under the cursor for live maneuver path preview & hover plate accents.
  if (BoardInput && !bBenchMoveDraft) {
    FIntPoint NextHoverCell(-1, -1);
    if (!CursorOverHud() && !HasModalInput() && !ArtView.IsValid() && !Hud.bGameOver) {
      FVector RayOrigin = FVector::ZeroVector;
      FVector RayDir = FVector::ZeroVector;
      if (PC->DeprojectScreenPositionToWorld(X, Y, RayOrigin, RayDir) && !FMath::IsNearlyZero(RayDir.Z)) {
        const double T = -RayOrigin.Z / RayDir.Z;
        if (T > 0.0) {
          int32 CX = -1, CY = -1;
          if (BoardActor->WorldToCell(RayOrigin + RayDir * T, CX, CY)) {
            NextHoverCell = FIntPoint(CX, CY);
          }
        }
      }
    }
    BoardInput->MoveHoverCell = NextHoverCell;
  }
  // 29-Map Interactive Diorama Hotspots: lightweight off-board hover cue (+8% light pulse on entry, throttled).
  if (Id.IsEmpty() && !CursorOverHud() && !HasModalInput() && !ArtView.IsValid() && !Hud.bGameOver &&
      BoardActor->GetDioramaHotspotCount() > 0) {
    FVector Origin = FVector::ZeroVector;
    FVector Direction = FVector::ZeroVector;
    if (PC->DeprojectScreenPositionToWorld(X, Y, Origin, Direction) && !FMath::IsNearlyZero(Direction.Z)) {
      BoardActor->UpdateDioramaHoverRay(Origin, Direction, static_cast<double>(Elapsed),
                                        S08IconMotion::IsReducedMotion());
    } else {
      BoardActor->ClearDioramaHover();
    }
  } else {
    BoardActor->ClearDioramaHover();
  }
}

TMap<FString, FS08ScreenRect> AS08FlowGameMode::FigureScreenRects() const {
  TMap<FString, FS08ScreenRect> Out;
  for (const FS08BoardFighter& F : MatchState.Fighters) {
    FS08ScreenRect R;
    if (F.IsAlive() && FigureScreenRect(F.Id, R)) Out.Add(F.Id, R);
  }
  return Out;
}

void AS08FlowGameMode::HandleEndFrame() {
  FlushPendingHits();  // AU-S4: the hits of this frame, after every presentation of the tick
  if (ArtHud.LateShots.Num() == 0) return;
  const TArray<FS08ArtHudRuntime::FLateShot> Shots = MoveTemp(ArtHud.LateShots);
  ArtHud.LateShots.Reset();
  for (const FS08ArtHudRuntime::FLateShot& Shot : Shots) WriteArtHudLateLines(Shot.File, Shot.RequestFrame);
}

void AS08FlowGameMode::WriteArtHudLateLines(const FString& File, uint64 RequestFrame) {
  const unsigned long long Frame = static_cast<unsigned long long>(GFrameCounter);
  const FString FrameField = FString::Printf(TEXT("frame=%llu"), Frame);
  FS08Trace::Write(FString::Printf(TEXT("SHOT late begin file=%s frame=%llu requestFrame=%llu"), *File, Frame,
                                   static_cast<unsigned long long>(RequestFrame)));
  if (BoardActor && BoardActor->IsArtActive()) {
    auto Painted = [this](const TSharedPtr<SWidget>& Widget, const FS08ScreenRect& Planned, FS08ScreenRect& Out) {
      return Widget.IsValid() && Widget->GetVisibility().IsVisible() && WidgetViewportRect(Widget, Out) &&
             !Out.IsEmpty() && (Planned.IsEmpty() || (FMath::Abs(Out.X0 - Planned.X0) <= 1.5f &&
                                                      FMath::Abs(Out.Y0 - Planned.Y0) <= 1.5f));
    };
    // combat icon: a line only when the icon is REALLY on screen at the end of this frame
    if (ArtHud.IconViews.Num() > 0) {
      const TSharedPtr<SWidget> Root = ArtHud.IconViews[S08GmArtHudTrace::ShownViewIndex(ArtHud, ArtHud.IconViews.Num())]->GetRoot();
      FS08ScreenRect Rect;
      const bool bVisible = ArtHud.bIconVisible && Root->GetVisibility().IsVisible();
      if (bVisible) {
        const bool bPainted = Painted(Root, ArtHud.IconPlanned, Rect);
        FS08Trace::Write(FString::Printf(
            TEXT("SHOT icon fighter=%s bbox=%s size=%d src=%s planned=%s geom=%s visible=1 anchor=%s fallback=%d overlapPx2=%.0f texture=%s %s"),
            *ArtHud.IconFighterId, *S08ArtHud::FormatRect(bPainted ? Rect : ArtHud.IconPlanned), ArtHud.IconSize,
            *ArtHud.IconSource, *S08ArtHud::FormatRect(ArtHud.IconPlanned), bPainted ? TEXT("painted") : TEXT("planned"),
            *ArtHud.IconAnchor, ArtHud.bIconFallback ? 1 : 0, ArtHud.IconOverlap, *ArtHud.IconTexturePath, *FrameField));
      } else {
        FS08Trace::Write(FString::Printf(TEXT("SHOT iconstate visible=0 lastFighter=%s %s"),
                                         ArtHud.IconFighterId.IsEmpty() ? TEXT("none") : *ArtHud.IconFighterId,
                                         *FrameField));
      }
    }
    WriteArtHudWidgetLines(FString(), /*bLate=*/true);
    WriteUmHudLateLines();  // VS-2 ВР-VS2-77: blocks first shown in the shot frame, painted geometry
    // screen tags
    for (const FS08ArtHudRuntime::FTagSlot& T : ArtHud.Tags) {
      if (!T.Widget || T.FighterId.IsEmpty()) continue;
      TArray<FS08WidgetPart> Parts;
      T.Widget->CollectParts(Parts);
      const TSharedPtr<SWidget> Root = T.Widget->GetCachedWidget();
      FS08ScreenRect RootRect;
      const bool bRootPainted = T.bShown && Painted(Root, T.Planned, RootRect);
      const ES08TagMode Mode = static_cast<ES08TagMode>(T.Mode);
      for (const FS08WidgetPart& Part : Parts) {
        FS08ScreenRect Rect;
        const bool bVisible = T.bShown && Part.Widget.IsValid() && Part.Widget->GetVisibility().IsVisible() &&
                              Root.IsValid() && Root->GetVisibility().IsVisible();
        const bool bPainted = bVisible && bRootPainted && WidgetViewportRect(Part.Widget, Rect) && !Rect.IsEmpty();
        FString Extra = FString::Printf(
            TEXT("mode=%s look=%s shape=%s placement=%s ring=%d order=%d bound=%d softPx2=%.0f planned=%s %s"),
            S08TagModeName(Mode), T.TeamSlot ? TEXT("P2") : TEXT("P1"), T.TeamSlot ? TEXT("hex") : TEXT("circle"),
            *T.Candidate, T.Ring, T.Order, T.bBound ? 1 : 0, T.SoftArea, *S08ArtHud::FormatRect(T.Planned),
            *FrameField);
        if (Part.Id == S08ArtHudIds::TagName) Extra += FString::Printf(TEXT(" font=%d"), T.Widget->NameFontSize());
        if (Part.Id == S08ArtHudIds::TagHp) Extra += FString::Printf(TEXT(" font=%d"), T.Widget->HpFontSize());
        FS08Trace::Write(S08ArtHud::FormatWidgetLineEx(Part.Id, TEXT("umg"), S08TagModeName(Mode), T.FighterId, Rect,
                                                       bPainted, bVisible, US08ArtTagWidget::WidgetBlueprintPath, Extra));
      }
    }
    // damage number
    if (ArtHud.DamageWidget && ArtHud.bDamageVisible) {
      TArray<FS08WidgetPart> Parts;
      ArtHud.DamageWidget->CollectParts(Parts);
      const TSharedPtr<SWidget> Root = ArtHud.DamageWidget->GetCachedWidget();
      FS08ScreenRect RootRect;
      const bool bRootPainted = Painted(Root, ArtHud.DamagePlanned, RootRect);
      for (const FS08WidgetPart& Part : Parts) {
        FS08ScreenRect Rect;
        const bool bVisible = Part.Widget.IsValid() && Part.Widget->GetVisibility().IsVisible() && Root.IsValid() &&
                              Root->GetVisibility().IsVisible();
        const bool bPainted = bVisible && bRootPainted && WidgetViewportRect(Part.Widget, Rect) && !Rect.IsEmpty();
        FString Extra = FString::Printf(TEXT("amount=%d seq=%d placement=%s stableFrames=%d planned=%s %s"),
                                        ArtHud.DamageAmount, ArtHud.DamageSeq, *ArtHud.DamageCandidate.Replace(TEXT(" "), TEXT("_")),
                                        ArtHud.DamageStableFrames, *S08ArtHud::FormatRect(ArtHud.DamagePlanned),
                                        *FrameField);
        if (Part.Id == S08ArtHudIds::DamageText) Extra += FString::Printf(TEXT(" font=%d"), ArtHud.DamageWidget->FontSize());
        FS08Trace::Write(S08ArtHud::FormatWidgetLineEx(Part.Id, TEXT("umg"), TEXT("damage"), ArtHud.DamageFighterId, Rect,
                                                       bPainted, bVisible, US08ArtDamageWidget::WidgetBlueprintPath, Extra));
      }
      if (bRootPainted) {
        // qa010 / t52 vocabulary: the painted box of the number
        FS08Trace::Write(FString::Printf(TEXT("SHOT damage fighter=%s bbox=%s %s"), *ArtHud.DamageFighterId,
                                         *S08ArtHud::FormatRect(RootRect), *FrameField));
      }
    }
    // HUD panels (K3 rule D-10)
    const TCHAR* PanelIds[] = {TEXT("hud.command"), TEXT("hud.side"), TEXT("hud.hand")};
    const TWeakPtr<SWidget> PanelWidgets[] = {ArtHud.CommandPanel, ArtHud.SidePanel, ArtHud.HandPanel};
    for (int32 I = 0; I < 3; ++I) {
      const TSharedPtr<SWidget> Panel = PanelWidgets[I].Pin();
      FS08ScreenRect Rect;
      const bool bVisible = Panel.IsValid() && Panel->GetVisibility().IsVisible();
      const bool bPainted = bVisible && WidgetViewportRect(Panel, Rect) && !Rect.IsEmpty();
      FS08Trace::Write(FString::Printf(TEXT("SHOT panel id=%s bbox=%s geom=%s visible=%d %s"), PanelIds[I],
                                       *S08ArtHud::FormatRect(bPainted ? Rect : FS08ScreenRect()),
                                       bPainted ? TEXT("painted") : TEXT("unpainted"), bVisible ? 1 : 0, *FrameField));
    }
    // world labels (grey path / -S08LegacyRender): what is really visible now
    for (const FS08BoardFighter& F : MatchState.Fighters) {
      const AS08FighterActor* Actor = BoardActor->FindFighterActor(F.Id);
      FBox Box;
      if (!Actor || !F.IsAlive() || !Actor->GetVisibleLabelBox(Box)) continue;
      TArray<FVector2D> Corners;
      for (int32 C = 0; C < 8; ++C) {
        FVector2D S;
        const FVector P((C & 1) ? Box.Max.X : Box.Min.X, (C & 2) ? Box.Max.Y : Box.Min.Y,
                        (C & 4) ? Box.Max.Z : Box.Min.Z);
        if (ProjectToViewport(P, S)) Corners.Add(S);
      }
      if (Corners.Num() != 8) continue;
      const ES08FighterLabelMode Mode = Actor->GetLabelMode();
      FS08Trace::Write(FString::Printf(TEXT("SHOT label fighter=%s mode=%s bbox=%s %s"), *F.Id,
                                       Mode == ES08FighterLabelMode::Compact ? TEXT("compact")
                                       : Mode == ES08FighterLabelMode::Hidden ? TEXT("hidden") : TEXT("full"),
                                       *S08ArtHud::FormatRect(FS08ScreenRect::FromPoints(Corners)), *FrameField));
    }
  }
  FS08Trace::Write(FString::Printf(TEXT("SHOT late end file=%s frame=%llu"), *File, Frame));
}

void AS08FlowGameMode::RunArtPreviewInputPlan() {
  if (ArtHud.Plan.Num() == 0 || ArtHud.bPlanDone || ArtHud.PlanStartAt < 0.0f) return;
  if (!BoardInput->CameraZoom.IsReady() || Elapsed < ArtHud.PlanStartAt || Elapsed < ArtHud.PlanNextAt) return;
  // Never before this client's evidence shot: the K2 frame stays the flag
  // selection + focus zoom frame of T1.1.
  if (ArtPreviewShotAfter >= 0.0f && !AutoShotPath.IsEmpty() && !bShotTaken) return;
  const ES08InputStep Step = ArtHud.Plan[ArtHud.PlanIndex++];
  FS08Trace::Write(FString::Printf(TEXT("INPUT step src=flag index=%d/%d step=%s"), ArtHud.PlanIndex,
                                   ArtHud.Plan.Num(), S08InputStepName(Step)));
  EmulateInputStep(Step);
  ArtHud.PlanNextAt = Elapsed + ArtHud.PlanStepSeconds;
  if (ArtHud.PlanIndex >= ArtHud.Plan.Num()) {
    ArtHud.bPlanDone = true;
    FS08Trace::Write(FString::Printf(TEXT("INPUT plan done src=flag steps=%d zoom=%.2f dist=%.1f"),
                                     ArtHud.Plan.Num(), BoardInput->CameraZoom.ZoomOf(BoardInput->CameraZoom.Target), BoardInput->CameraZoom.Target));
  }
}

void AS08FlowGameMode::EmulateInputStep(ES08InputStep Step) {
  APlayerController* PC = GetWorld() ? GetWorld()->GetFirstPlayerController() : nullptr;
  if (!PC || !BoardActor || !Flow.IsValid()) return;
  switch (Step) {
    case ES08InputStep::WheelIn: ApplyWheel(+1, ES08InputSource::Flag); return;
    case ES08InputStep::WheelOut: ApplyWheel(-1, ES08InputSource::Flag); return;
    case ES08InputStep::Space: ApplySpace(ES08InputSource::Flag); return;
    case ES08InputStep::EndTurnKey: {
      // Run B G-LIVE (DE-015): the path of the E key in HandleHudKeys - the move input first, then EndTurnCommand,
      // which answers a reason by key (TOAST why= / ENDTURN refused) or sends endTurn.
      FS08Trace::Write(TEXT("INPUT key=E src=flag"));
      if (CommandUi.bCommandInFlight || Flow->IsManeuverInFlight()) {
        ShowReason(FS09Reason::Make(TEXT("why.syncing")), 3.0f);
        return;
      }
      const FS09InputResult Result =
          BoardInput->MoveInput.OnKey(ES09MoveKey::E, CommandUi, EffectiveSnapshot(), MatchState.BoardModel, MatchState.Fighters, MoveInputView());
      if (Result.bHandled) {
        ApplyMoveInput(Result);
      } else {
        EndTurnCommand();
      }
      return;
    }
    case ES08InputStep::HudEndTurn: {
      if (PressUmEndTurnForFlag()) return;  // VS-4 HB-43: the UMG cell (the Slate element on -S08SlateHud=actions)
      // Run B G-LIVE (DE-014): a press and a release on the live END TURN element through its own Slate handlers
      // (SS09HudPress -> arbiter -> HandleHudPressOutcome), at the centre of its painted geometry.
      const FName Id(TEXT("hud.end.turn"));
      const TSharedPtr<SS09HudPress> Element = HudPressWidgets.Contains(Id) ? HudPressWidgets[Id].Pin() : nullptr;
      if (!Element.IsValid()) {
        FS08Trace::Write(TEXT("INPUT hudpress src=flag id=hud.end.turn skipped=no-element"));
        return;
      }
      FGeometry Geometry = Element->GetCachedGeometry();
      const bool bPainted = Geometry.GetLocalSize().X > 0.0f && Geometry.GetLocalSize().Y > 0.0f;
      if (!bPainted) Geometry = FGeometry::MakeRoot(FVector2D(160.0, 40.0), FSlateLayoutTransform());
      const FVector2D At = Geometry.LocalToAbsolute(Geometry.GetLocalSize() * 0.5f);
      const FPointerEvent Down(0, At, At, TSet<FKey>{EKeys::LeftMouseButton}, EKeys::LeftMouseButton, 0.0f,
                               FModifierKeysState());
      const FPointerEvent Up(0, At, At, TSet<FKey>(), EKeys::LeftMouseButton, 0.0f, FModifierKeysState());
      FS08Trace::Write(FString::Printf(TEXT("INPUT hudpress src=flag id=hud.end.turn at=(%.0f,%.0f) geom=%s"), At.X,
                                       At.Y, bPainted ? TEXT("painted") : TEXT("synthetic")));
      Element->OnMouseButtonDown(Geometry, Down);
      Element->OnMouseButtonUp(Geometry, Up);
      return;
    }
    default: break;
  }
  // Clicks: a screen point from the same projection the SHOT lines use, then
  // the visibility hit test GetHitResultUnderCursor performs for a real
  // click. Local effects only (own-fighter selection); cells are dry-run.
  const FS08BoardFighter* Hero = nullptr;
  for (const FS08BoardFighter& F : MatchState.Fighters) {
    if (F.OwnerId == Flow->GetUserId() && F.bIsHero && F.IsAlive()) Hero = &F;
  }
  FVector World = FVector::ZeroVector;
  FString Expect = TEXT("none");
  if (Step == ES08InputStep::ClickCell) {
    FString SelectedId;
    TSet<uint64> Legal;
    CurrentSelection(SelectedId, Legal);
    FIntPoint Own(-1, -1);
    if (const FS08BoardFighter* Selected = FindFighter(SelectedId)) Own = FIntPoint(Selected->X, Selected->Y);
    const TArray<FIntPoint> Destinations = S08ArtHud::DestinationCells(Legal, Own);
    if (Destinations.Num() == 0) {
      FS08Trace::Write(TEXT("INPUT click button=left src=flag step=clickcell skipped=no-destination"));
      return;
    }
    // The destination nearest to the screen centre (it is on screen at K2).
    FVector2D Best(0, 0);
    float BestD = MAX_flt;
    FVector2D ViewportPx(0.0, 0.0);
    GEngine->GameViewport->GetViewportSize(ViewportPx);
    for (const FIntPoint& Cell : Destinations) {
      FVector2D S;
      const FVector W = MatchState.BoardModel.CellToWorld(Cell.X, Cell.Y);
      if (!ProjectToViewport(W, S)) continue;
      const float D = static_cast<float>(FVector2D::Distance(S, ViewportPx * 0.5));
      if (D < BestD) {
        BestD = D;
        World = W;
        Expect = FString::Printf(TEXT("cell(%d,%d)"), Cell.X, Cell.Y);
      }
    }
  } else if (Hero) {
    const AS08FighterActor* Actor = BoardActor->FindFighterActor(Hero->Id);
    const float Height = Actor ? Actor->GetFigureHeightUU() : 60.0f;
    World = MatchState.BoardModel.CellToWorld(Hero->X, Hero->Y) +
            FVector(0.0f, 0.0f, Step == ES08InputStep::ClickHero ? Height * 0.5f : Height + 35.0f);
    Expect = Step == ES08InputStep::ClickHero ? Hero->Id : FString::Printf(TEXT("not:%s"), *Hero->Id);
  } else {
    FS08Trace::Write(FString::Printf(TEXT("INPUT click button=left src=flag step=%s skipped=no-own-hero"),
                                     S08InputStepName(Step)));
    return;
  }
  FVector2D Screen;
  if (!ProjectToViewport(World, Screen)) {
    FS08Trace::Write(FString::Printf(TEXT("INPUT click button=left src=flag step=%s skipped=not-projected"),
                                     S08InputStepName(Step)));
    return;
  }
  FHitResult Hit;
  const bool bHit = PC->GetHitResultAtScreenPosition(Screen, ECC_Visibility, false, Hit);
  const AS08FighterActor* FighterActor = bHit ? Cast<AS08FighterActor>(Hit.GetActor()) : nullptr;
  int32 CellX = -1, CellY = -1;
  const bool bCell = bHit && !FighterActor && BoardActor->WorldToCell(Hit.ImpactPoint, CellX, CellY);
  FString SelectedId;
  TSet<uint64> Legal;
  CurrentSelection(SelectedId, Legal);
  const bool bReachable = bCell && Legal.Contains(FS08BoardModel::CellKey(CellX, CellY));
  const FString HitFighter = FighterActor ? FighterActor->GetFighterId() : FString(TEXT("none"));
  bool bMatch = false;
  if (Step == ES08InputStep::ClickHero) bMatch = Hero && HitFighter == Hero->Id;
  else if (Step == ES08InputStep::ClickAbove) bMatch = Hero && HitFighter != Hero->Id;
  else bMatch = bCell && Expect == FString::Printf(TEXT("cell(%d,%d)"), CellX, CellY);
  bool bSelected = false;
  if (FighterActor && FighterActor->GetFighter().OwnerId == Flow->GetUserId() &&
      CommandUi.Mode == ES09CommandMode::None) {
    SelectFighter(FighterActor->GetFighterId());  // local selection, no server command
    bSelected = true;
  }
  FS08Trace::Write(FString::Printf(
      TEXT("INPUT click button=left src=flag step=%s screen=(%.0f,%.0f) hit=%d actor=%s comp=%s fighter=%s cell=(%d,%d) reachable=%d expect=%s match=%d dispatch=0 selected=%d"),
      S08InputStepName(Step), Screen.X, Screen.Y, bHit ? 1 : 0,
      Hit.GetActor() ? *Hit.GetActor()->GetName() : TEXT("none"),
      Hit.GetComponent() ? *Hit.GetComponent()->GetName() : TEXT("none"), *HitFighter,
      bCell ? CellX : -1, bCell ? CellY : -1, bReachable ? 1 : 0, *Expect, bMatch ? 1 : 0, bSelected ? 1 : 0));
}

void AS08FlowGameMode::WriteArtHudShotLines() {
  if (!BoardActor || !BoardActor->IsArtActive()) return;
  FString SelectedId;
  TSet<uint64> Legal;
  CurrentSelection(SelectedId, Legal);
  FIntPoint OwnCell(-1, -1);
  if (const FS08BoardFighter* Selected = FindFighter(SelectedId)) OwnCell = FIntPoint(Selected->X, Selected->Y);
  const TArray<FIntPoint> Destinations = S08ArtHud::DestinationCells(Legal, OwnCell);
  if (!SelectedId.IsEmpty() || ArtHud.bPlateVisible) {
    FS08Trace::Write(FString::Printf(
        TEXT("SHOT selection fighter=%s ownCell=(%d,%d) legal=%d destinations=%d ownCellExcluded=%d plateFighter=%s"),
        SelectedId.IsEmpty() ? TEXT("none") : *SelectedId, OwnCell.X, OwnCell.Y, Legal.Num(), Destinations.Num(),
        Legal.Contains(FS08BoardModel::CellKey(OwnCell.X, OwnCell.Y)) ? 1 : 0,
        ArtHud.bPlateVisible ? *ArtHud.PlateFighterId : TEXT("none")));
    FS08Trace::Write(FString::Printf(TEXT("SHOT reachable fighter=%s n=%d cells=%s"),
                                     SelectedId.IsEmpty() ? TEXT("none") : *SelectedId, Destinations.Num(),
                                     *S08ArtHud::FormatCells(Destinations)));
  }
  if (ArtHud.bPlateVisible) {
    // Painted geometry of the last frame; a plate that has not been painted
    // at its current place yet is written as a zero box (qa010: trace error,
    // never a pass).
    FS08ScreenRect Painted;
    const bool bPainted = ArtHud.PlateStableFrames >= 2 &&
                          WidgetViewportRect(TSharedPtr<SWidget>(ArtHud.PlateViews[S08GmArtHudTrace::ShownViewIndex(ArtHud, ArtHud.PlateViews.Num())]->GetRoot()), Painted) &&
                          !Painted.IsEmpty();
    const FS08ScreenRect Used = bPainted ? Painted : FS08ScreenRect();
    const int32 Overlap = S08ArtHud::CountOverlaps(Used, ProjectCells(Destinations), S08ArtHud::OverlapEpsilonPx2);
    FS08Trace::Write(FString::Printf(
        TEXT("SHOT plate fighter=%s bbox=%s overlapReachable=%d placement=%s gap=%.0f anchor=%s planned=%s geom=%s stableFrames=%d"),
        *ArtHud.PlateFighterId, *S08ArtHud::FormatRect(Used), Overlap, *ArtHud.PlateCandidate,
        S08GmInternal::RectGap(ArtHud.PlatePlanned, ArtHud.PlateAnchor), *S08ArtHud::FormatRect(ArtHud.PlateAnchor),
        *S08ArtHud::FormatRect(ArtHud.PlatePlanned), bPainted ? TEXT("painted") : TEXT("unpainted"),
        ArtHud.PlateStableFrames));
  }
  // W5b-R: each fighter's on-screen box (FigureScreenRect: base to figure top, with the team ring) - the "figure"
  // obstacle of the plate / icon / tag / damage rules and of the qa010 checks.
  for (const FS08BoardFighter& F : MatchState.Fighters) {
    FS08ScreenRect R;
    if (!F.IsAlive() || !FigureScreenRect(F.Id, R)) continue;
    const AS08FighterActor* Actor = BoardActor->FindFighterActor(F.Id);
    const ES08TeamSlot Team = BoardActor->TeamOfFighter(F);
    FS08Trace::Write(FString::Printf(
        TEXT("SHOT figure fighter=%s bbox=%s ringR=%.2f art=%d blockout=%d team=%s look=%s ring=%d"), *F.Id,
        *S08ArtHud::FormatRect(R),
        (Actor && Actor->HasArtFigure()) ? (F.bIsHero ? S08TeamRingSpec::HeroRectRadiusUU
                                                      : S08TeamRingSpec::SidekickRectRadiusUU) : 30.0f,
        Actor && Actor->HasArtFigure() ? 1 : 0, Actor && Actor->IsBlockout() ? 1 : 0, S08TeamSlotName(Team),
        Actor ? S08TeamSlotName(Actor->GetLook()) : TEXT("-"), Actor && Actor->HasTeamRing() ? 1 : 0));
  }
}

void AS08FlowGameMode::WriteArtHudWidgetLines(const FString& Prefix, bool bLate) {
  // W4-C trace gate (engine gate memo, HUD row "gates by SHOT widget traces"):
  // the painted viewport-pixel bbox of every part of every view, one line per
  // part. Format (docs/art-pipeline/qa010/README.md):
  //   SHOT widget id=<ui-id> impl=<umg|slate> state=<own|enemy|combat|flag>
  //     fighter=<id> bbox=(x0,y0,x1,y1) geom=<painted|unpainted> visible=0|1 twin=0|1 source=<...>
  // twin=1 is the compare-mode Slate twin (render opacity 0, same slot
  // geometry): "bbox UMG = Slate +-1 px" compares the two on the SAME frame.
  // A part is "painted" once its view has kept its place for 2 frames.
  // VC C4 (ВР-VC-19): StableFrames >= 0 adds "stable=<n>" to the late line - a plate placed less than 2 frames ago
  // is not laid out in the captured frame yet, and G-WIDGET counts it as settling, not as a failure.
  auto Emit = [this, &Prefix, bLate](const FS08WidgetPart& Part, const TCHAR* Impl, const TCHAR* State,
                                     const FString& Fighter, bool bStable, bool bTwin, const FString& Source,
                                     int32 StableFrames) {
    FS08ScreenRect Rect;
    if (!bLate) {
      const bool bPainted = bStable && WidgetViewportRect(Part.Widget, Rect) && !Rect.IsEmpty();
      FS08Trace::Write(Prefix + S08ArtHud::FormatWidgetLine(Part.Id, Impl, State, Fighter, Rect, bPainted, bTwin, Source));
      return;
    }
    // W5b-R end of the requesting frame: the widget's ACTUAL visibility and painted geometry.
    const bool bVisible = Part.Widget.IsValid() && Part.Widget->GetVisibility().IsVisible() && !bTwin;
    const bool bPainted = bVisible && bStable && WidgetViewportRect(Part.Widget, Rect) && !Rect.IsEmpty();
    FS08Trace::Write(Prefix + S08ArtHud::FormatWidgetLineEx(
        Part.Id, Impl, State, Fighter, Rect, bPainted, bVisible, Source,
        FString::Printf(TEXT("frame=%llu"), static_cast<unsigned long long>(GFrameCounter)) +
            (StableFrames >= 0 ? FString::Printf(TEXT(" stable=%d"), StableFrames) : FString())));
  };
  const bool bAlternate = static_cast<ES08ArtHudImpl>(ArtHud.Impl) == ES08ArtHudImpl::Alternate;
  if (ArtHud.bPlateVisible) {
    const FS08BoardFighter* Fighter = FindFighter(ArtHud.PlateFighterId);
    const bool bOwn = Fighter && Flow.IsValid() && Fighter->OwnerId == Flow->GetUserId();
    for (int32 Index = 0; Index < ArtHud.PlateViews.Num(); ++Index) {
      const TSharedPtr<IS08ArtPlateView>& View = ArtHud.PlateViews[Index];
      if (!ArtHud.IsViewShown(Index, bAlternate)) continue;  // collapsed: no painted geometry
      TArray<FS08WidgetPart> Parts;
      View->CollectParts(Parts);
      for (const FS08WidgetPart& Part : Parts) {
        Emit(Part, View->ImplName(), bOwn ? TEXT("own") : TEXT("enemy"), ArtHud.PlateFighterId,
             ArtHud.PlateStableFrames >= 2, View->bTwin, View->Source(), ArtHud.PlateStableFrames);
      }
    }
  }
  if (ArtHud.bIconVisible) {
    for (int32 Index = 0; Index < ArtHud.IconViews.Num(); ++Index) {
      const TSharedPtr<IS08ArtIconView>& View = ArtHud.IconViews[Index];
      if (!ArtHud.IsViewShown(Index, bAlternate)) continue;
      TArray<FS08WidgetPart> Parts;
      View->CollectParts(Parts);
      for (const FS08WidgetPart& Part : Parts) {
        Emit(Part, View->ImplName(), ArtHud.IconSource.IsEmpty() ? TEXT("none") : *ArtHud.IconSource,
             ArtHud.IconFighterId, true, View->bTwin, View->Source(), -1);
      }
    }
  }
}
