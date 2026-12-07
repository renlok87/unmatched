// VS-2 HB-06 (docs/game-design/visual/06-tasks/hud.csv HB-06; 04-hud-spec.md §1.6, §4, §5.1, §5.2 step H2): the game
// mode side of the UMG HUD root - core orchestrator for root lifecycle, layout/FIELD, H2 Slate compatibility adapters,
// per-frame tick dispatch, and shot-line aggregation. Subsystem blocks live in focused sibling TUs sharing
// S08FlowGameModeUmHudInternal.h:
//   - S08FlowGameModeUmHudTop.cpp     TOP + CONN, STATUS, turn banner, HB-50 turn strip (HB-14...HB-16, HB-50)
//   - S08FlowGameModeUmHudPanels.cpp  PANEL-LOC, PANEL-OPP, OPP-HAND (HB-18...HB-21)
//   - S08FlowGameModeUmHudHand.cpp    HAND (HB-24 / HB-25)
//   - S08FlowGameModeUmHudDecks.cpp   DECKS and deck panel (HB-27 / HB-28 / HB-47)
//   - S08FlowGameModeUmHudCombat.cpp  combat edges and centre (HB-30...HB-33)
//   - S08FlowGameModeUmHudPending.cpp PENDING deferred choices and SLOT source card (HB-35 / HB-37)
//   - S08FlowGameModeUmHudFeed.cpp    LOG, TOAST, SUB, hand-limit rule toast, refusal badges (HB-36, HB-39...HB-41)
//   - S08FlowGameModeUmHudActions.cpp ACTIONS bar, key hints, FX-38 hovered space zone badges (HB-43, FX-38)
//   - S08FlowGameModeUmHudInspect.cpp INSPECT card/deck modal and CP-21 card flash cue (H13, SC-21...SC-23, CP-21)
//   - S08FlowGameModeUmHudShots.cpp   opt-in evidence capture (-S08ExitShots, -S08ScreenShots, -S08InspectShots) and
//                                     HUD budget meter (-S08HudPerf)
//   - S08FlowGameModeUmHudGallery.cpp dev UI gallery sheets (-S08IconGallery*)
//   - S08FlowGameModeUmHudVs5.cpp     VS-5 E4 Slate block ownership rules (UmHudOwnsSlateBlock)
#include "S08FlowGameMode.h"

#include "S08ArtLook.h"
#include "S08BoardActor.h"
#include "S08FlowGameModeUmHudInternal.h"
#include "S08TraceLog.h"
#include "S08TurnPortraitWidget.h"
#include "UI/UmCardMedia.h"
#include "UI/UmCursor.h"
#include "UI/UmGameHud.h"
#include "UI/UmHudActions.h"
#include "UI/UmHudCombatCenter.h"
#include "UI/UmHudCombatEdge.h"
#include "UI/UmHudDeckPanel.h"
#include "UI/UmHudHand.h"
#include "UI/UmHudPending.h"
#include "UI/UmHudRoot.h"
#include "UI/UmHudScale.h"
#include "UI/UmHudSourceSlot.h"
#include "UI/UmHudTop.h"
#include "UI/UmScreenInspect.h"
#include "UI/UmScreenRouter.h"
#include "UI/UmZoneBadges.h"
#include "Engine/Engine.h"
#include "Engine/GameViewportClient.h"
#include "Engine/LocalPlayer.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "HAL/PlatformTime.h"
#include "Misc/Parse.h"
#include "SceneView.h"
#include "Widgets/Layout/SScaleBox.h"
#include "Widgets/SBoxPanel.h"

bool AS08FlowGameMode::UmHudBlockOnSlate(const TCHAR* Key) const {
  // without the runtime (before BuildUmHud) everything is the old Slate path
  return !UmHud.IsValid() || UmHud->Blocks.IsSlate(FName(Key));
}

void AS08FlowGameMode::BuildUmHud() {
  if (!UmHud.IsValid()) UmHud = MakeShared<FUmHudRuntime>();
  FUmHudRuntime& R = *UmHud;
  R.Blocks = S08ArtLook::SlateHudBlocks();
  if (!R.ScaleHandle.IsValid()) {
    R.ScaleHandle = UmHudScale::OnUiScaleChanged().AddUObject(this, &AS08FlowGameMode::HandleUmHudScaleChanged);
  }
  TArray<FString> Unknown;
  for (const FName& K : R.Blocks.Unknown) Unknown.Add(K.ToString());
  if (!R.Blocks.UmgRoot()) {
    // ВР-H15: the whole HUD as before the step - no root, no input-mode change, no layout fix
#if !UE_BUILD_SHIPPING
    ArtHud.PendingTrace.Add(FString::Printf(TEXT("HUD-ROOT impl=slate reason=%s"),
                                            S08ArtLook::Enabled() ? TEXT("-S08SlateHud") : TEXT("grey-board")));
#endif
    return;
  }
  UWorld* World = GetWorld();
  UmHudRoot = UUmHudRoot::Create(World, &R.Source);
  if (!UmHudRoot) {
    ArtHud.PendingTrace.Add(TEXT("HUD-ROOT impl=umg created=0 reason=create-failed"));
    BuildTurnPortraitFallback(TEXT("umg-root-failed"));  // VS-3 (VS-2 review): the portraits never vanish
    return;
  }
  // 04 §1: the HUD layer (the Slate HUD canvas is in the same layer until its blocks move in)
  UmHudRoot->AddToViewport(1);
  if (UUmScreenRouter* Router = UmHudRoot->EnsureScreenRouter()) Router->RefreshSlateBlocks();
  UUmGameHud* Game = UmHudRoot->EnsureGameHud();
  // HUD-RULES П7: GameAndUI, the viewport keeps the keyboard (no widget to focus), the cursor stays visible
  if (APlayerController* PC = World ? World->GetFirstPlayerController() : nullptr) {
    FInputModeGameAndUI Mode;
    Mode.SetLockMouseToViewportBehavior(EMouseLockMode::DoNotLock);
    Mode.SetHideCursorDuringCapture(false);
    PC->SetInputMode(Mode);
  }
  FString RootMissing, GameMissing;
  const bool bRootParts = UmHudRoot->HasAllParts(&RootMissing);
  const bool bGameParts = Game && Game->HasAllParts(&GameMissing);
  ArtHud.PendingTrace.Add(FString::Printf(
      TEXT("HUD-ROOT impl=umg created=1 root=%s game=%s parts=%d/%d missing=%s layer=1 input=GameAndUI slate=%s "
           "unknown=%s cache=%d"),
      *R.Source, Game ? (Game->UsesCodeDefaultTree() ? TEXT("code-default") : *Game->GetClass()->GetPathName()) : TEXT("none"),
      bRootParts ? 1 : 0, bGameParts ? 1 : 0,
      (RootMissing + GameMissing).IsEmpty() ? TEXT("-") : *(RootMissing + TEXT(" ") + GameMissing),
      R.Blocks.Blocks.Num() ? *R.Blocks.ImplField() : TEXT("-"), Unknown.Num() ? *FString::Join(Unknown, TEXT(",")) : TEXT("-"),
      UmHudRoot->GetGameCache() ? 1 : 0));  // VS-5 E4: the invalidation box around GAME (rollback -S08HudNoCache)
  // VS-2 HB-12: the software cursors (04 §3.2); -S08SlateHud=cursor keeps the system cursor
  FString CursorSource;
  const bool bCursors = !R.Blocks.IsSlate(FName(TEXT("cursor"))) && UmHudRoot->InstallCursors(&CursorSource);
  ArtHud.PendingTrace.Add(FString::Printf(TEXT("HUD-CURSOR installed=%d impl=%s source=%s"), bCursors ? 1 : 0,
                                          bCursors ? TEXT("software") : TEXT("system"), bCursors ? *CursorSource : TEXT("-")));
  BuildUmTopStrip();  // VS-2 HB-14...HB-16: before the layout (the STATUS slot sizes to its block)
  BuildUmPanels();    // VS-2 HB-18...HB-21
  BuildUmHand();      // VS-3 HB-24 / HB-25
  BuildUmDecks();     // VS-3 HB-27 / HB-28
  BuildUmCombat();    // VS-3 HB-30...HB-33
  BuildUmPending();   // VS-4 HB-35 / HB-37
  BuildUmFeed();      // VS-4 HB-39...HB-41
  BuildUmActions();   // VS-4 HB-43
  BuildUmInspect();   // VS-4 V4 (H13): INSPECT in the root's Modals
  RefreshUmHudLayout();
}

void AS08FlowGameMode::HandleUmHudScaleChanged(const FUmHudScaleState& /*State*/) { RefreshUmHudLayout(); }

void AS08FlowGameMode::HandleUmHudEndPlay() {
  FinishUmHudPerf(TEXT("end-play"));  // VS-3 -S08HudPerf: the summary of a match that did not end
  if (UmHud.IsValid() && UmHud->ScaleHandle.IsValid()) {
    UmHudScale::OnUiScaleChanged().Remove(UmHud->ScaleHandle);
    UmHud->ScaleHandle.Reset();
  }
  if (UmHudRoot) {
    if (UUmScreenRouter* Router = UmHudRoot->GetScreenRouter()) {
      Router->ResetOnLeave(TEXT("end-play"), /*bIncludeReconnect=*/true);
    }
    UmHudRoot->UninstallCursors();  // VS-2 HB-12
    UmHudRoot->RemoveFromParent();
  }
}

void AS08FlowGameMode::UpdateUmHudField(const FVector& CameraLocation, const FRotator& CameraRotation, float HFovDeg) {
  if (!UmHud.IsValid()) UmHud = MakeShared<FUmHudRuntime>();
  UmHud->bCamera = true;
  UmHud->CamLoc = CameraLocation;
  UmHud->CamRot = CameraRotation;
  UmHud->CamFov = HFovDeg;
  RefreshUmHudLayout();
}

void AS08FlowGameMode::RefreshUmHudLayout() {
  if (!UmHud.IsValid() || !GEngine || !GEngine->GameViewport) return;
  FUmHudRuntime& R = *UmHud;
  FVector2D Viewport(0.0, 0.0);
  GEngine->GameViewport->GetViewportSize(Viewport);
  if (Viewport.X <= 0.0 || Viewport.Y <= 0.0) return;
  const FUmHudScaleState& Scale = UmHudScale::Current();
  float PxPerSu = Scale.Window.X > 0 ? Scale.PxPerSu() : HudPixelsPerUnit();
  if (PxPerSu <= 0.0f) PxPerSu = 1.0f;
  FBox2D FieldSu(ForceInit);
  if (R.bCamera) {
    // ВР-H02: every cell of the board, its centre +- its radius on the play plane
    TArray<FVector> Centres;
    for (int32 Y = 0; Y < MatchState.BoardModel.Height; ++Y) {
      for (int32 X = 0; X < MatchState.BoardModel.Width; ++X) {
        if (MatchState.BoardModel.IsBoardSpace(X, Y)) Centres.Add(MatchState.BoardModel.CellToWorld(X, Y));
      }
    }
    const float Radius =
        MatchState.BoardModel.bHasTopology ? MatchState.BoardModel.LayoutFrame.SpaceRadiusUU() : 0.5f * FS08BoardModel::CellSizeUU;
    UmHudField::FView View;
    View.Location = R.CamLoc;
    View.Rotation = R.CamRot;
    View.HFovDeg = R.CamFov;
    View.ViewportPx = Viewport;
    if (const APlayerController* PC = GetWorld() ? GetWorld()->GetFirstPlayerController() : nullptr) {
      if (const ULocalPlayer* Player = PC->GetLocalPlayer()) {
        FSceneViewProjectionData Projection;
        if (Player->GetProjectionData(GEngine->GameViewport->Viewport, Projection)) {
          const FIntRect Rect = Projection.GetConstrainedViewRect();
          View.ViewportPx = FVector2D(Rect.Width(), Rect.Height());
          View.OriginPx = FVector2D(Rect.Min);
        }
      }
    }
    R.FieldPx = UmHudField::CellsEnvelopePx(View, Centres, Radius);
    if (R.FieldPx.bIsValid) FieldSu = FBox2D(R.FieldPx.Min / PxPerSu, R.FieldPx.Max / PxPerSu);
    // VS-4 HB-40: each space's rect (centre +- radius) - the toasts' and the subtitle's obstacles (04 §2.12)
    R.SpaceRectsSu.Reset();
    for (const FVector& C : Centres) {
      const FBox2D B = UmHudField::CellsEnvelopePx(View, {C}, Radius);
      if (B.bIsValid) R.SpaceRectsSu.Add(FBox2D(B.Min / PxPerSu, B.Max / PxPerSu));
    }
  }
  // The HUD canvas is the constrained camera rectangle (the scene's 16:9 area), not the whole window: on 21:9 / 32:9 the
  // blocks stay over the scene instead of drifting onto the pillarbox bars.
  FVector2D CanvasPx = Viewport;
  FVector2D OriginPx = FVector2D::ZeroVector;
  if (const APlayerController* PC = GetWorld() ? GetWorld()->GetFirstPlayerController() : nullptr) {
    if (const ULocalPlayer* Player = PC->GetLocalPlayer()) {
      FSceneViewProjectionData Projection;
      if (Player->GetProjectionData(GEngine->GameViewport->Viewport, Projection)) {
        const FIntRect Rect = Projection.GetConstrainedViewRect();
        if (Rect.Width() > 0 && Rect.Height() > 0) {
          CanvasPx = FVector2D(Rect.Width(), Rect.Height());
          OriginPx = FVector2D(Rect.Min);
        }
      }
    }
  }
  R.OriginSu = OriginPx / PxPerSu;
  {
    const FVector2D FarSu = (Viewport - OriginPx - CanvasPx) / PxPerSu;
    R.InsetSu = FMargin(R.OriginSu.X, R.OriginSu.Y, FMath::Max(0.0, FarSu.X), FMath::Max(0.0, FarSu.Y));
  }
  if (FieldSu.bIsValid) FieldSu = FBox2D(FieldSu.Min - R.OriginSu, FieldSu.Max - R.OriginSu);
  for (FBox2D& B : R.SpaceRectsSu) B = FBox2D(B.Min - R.OriginSu, B.Max - R.OriginSu);
  if (UmHudRoot) {
    UmHudRoot->SetGameInset(R.InsetSu);
  }
  R.Layout = FUmHudLayout::Compute(CanvasPx / PxPerSu, PxPerSu, FieldSu.bIsValid ? &FieldSu : nullptr,
                                   S08ArtLook::HudTable());
  R.Layout.bEnglishChips = UmCardMedia::PreferredLang() == TEXT("en");  // VS-3 HB-27: the chip widths of the language
  R.bLayout = true;
  if (UmHudRoot) {
    if (UUmGameHud* Game = UmHudRoot->GetGameHud()) Game->ApplyLayout(R.Layout, R.Blocks.Blocks, R.Blocks.bAll);
  }
  // VS-2 HB-14...HB-16: class, scale and the STATUS width of the top strip
  FUmTopStripFrame StripFrame;
  StripFrame.bClassS = R.Layout.bClassS;
  StripFrame.PxPerSu = R.Layout.PxPerSu;
  const FBox2D StatusRect = R.Layout.Rect(EUmHudBlock::Status);
  StripFrame.StatusMaxWidthSu = StatusRect.bIsValid ? static_cast<float>(StatusRect.Max.X - StatusRect.Min.X) : 600.0f;
  StripFrame.bTurnStripCompact = R.Layout.bTurnStripCompact;  // HB-50
  StripFrame.bReducedMotion = MoveMotion.bReducedMotion;
  StripFrame.bKeyHints = UmKeyHintsNow() && !S08ArtLook::HudTable();  // HUD "Стол": the letters live on the discs only  // VS-4 HB-43: UI-ACC-017 (04 §2.11) - the STATUS chips with the ACTIONS ones
  R.TopStrip.SetFrame(StripFrame);
  const FBox2D OppHandRect = R.Layout.Rect(EUmHudBlock::OppHand);  // VS-2 HB-18...HB-21
  R.Panels.SetFrame(R.Layout.bClassS, R.Layout.PxPerSu,
                    OppHandRect.bIsValid ? static_cast<float>(OppHandRect.Max.X - OppHandRect.Min.X) : 0.0f);
  R.SlateHandLiftSu = R.Layout.HandVisibleSu + 22.0f + 8.0f;  // VS-3 HB-24 (ВР-VS3-22)
  if (UUmHudHand* Hand = R.Hand.Get()) Hand->SetFrame(FUmHandFrame::FromLayout(R.Layout, CombatSpeedMul()));
  RefreshUmDecks();    // VS-3 HB-27 / HB-28: the chips and the panel take the new rects
  RefreshUmPending();  // VS-4 HB-35: the choice takes the new frame (the slot: its next TickCardSlot)
  RefreshUmActions();  // VS-4 HB-43: the cells take the new rect and class
  const FString Line = R.Layout.TraceLine(FIntPoint(FMath::RoundToInt(Viewport.X), FMath::RoundToInt(Viewport.Y)));
  if (Line != R.LastLayoutLine) {
    R.LastLayoutLine = Line;
    if (FS08Trace::IsOpen()) {
      FS08Trace::Write(Line);
    } else {
      ArtHud.PendingTrace.Add(Line);
    }
  }
}

FMargin AS08FlowGameMode::UmHudInsetSu() const { return UmHud.IsValid() ? UmHud->InsetSu : FMargin(); }

// VS-7 S5: the live layout for the end screens (the GAMEOVER strip x FIELD)
const FUmHudLayout* AS08FlowGameMode::UmHudLayoutNow() const { return UmHud.IsValid() && UmHud->bLayout ? &UmHud->Layout : nullptr; }

TSharedRef<SWidget> AS08FlowGameMode::UmHudWrapEdge(const TSharedRef<SWidget>& Edge, bool bLeft) {
  // combat: the edge card keeps out of FIELD - scaled down to the room between the screen edge and the cells (1 when
  // it fits: 1080p and 720p at 100 %; ~0.8 at 1080p 150 %). The block itself (230 / 150 su cards) is step H9.
  const TWeakObjectPtr<AS08FlowGameMode> WeakThis(this);
  return SNew(SScaleBox)
      .Stretch(EStretch::UserSpecified)
      .UserSpecifiedScale(TAttribute<float>::CreateLambda([WeakThis, Edge, bLeft]() {
        const AS08FlowGameMode* Self = WeakThis.Get();
        if (!Self || !Self->UmHud.IsValid() || !Self->UmHud->bLayout || Self->UmHudBlockOnSlate(TEXT("combat"))) return 1.0f;
        const float Width = static_cast<float>(Edge->GetDesiredSize().X);
        const float Room = Self->UmHud->Layout.EdgeRoomSu(bLeft);
        return Width > 1.0f && Room < Width ? FMath::Max(0.5f, Room / Width) : 1.0f;
      }))[Edge];
}

float AS08FlowGameMode::UmHudHandLowerCap(float OffsetSu) const {
  // VS-3 HB-24 (ВР-VS3-22): the UMG hand goes down by itself; the Slate panel keeps only its lines and sits 8 su over
  // the UMG hand caption
  if (UmHandOnUmg()) return -UmHud->SlateHandLiftSu;
  if (OffsetSu <= 0.0f || UmHudBlockOnSlate(TEXT("hand")) || !HandBox.IsValid()) return OffsetSu;
  // 04 §2.6 (SD-26): the lowered hand keeps 48 su of its row visible. The row of the Slate hand is the strip of text
  // chips (the last child of HandBox) plus the panel padding under it (10 su, BuildHudWidgets).
  FChildren* HandChildren = HandBox->GetChildren();
  if (!HandChildren || HandChildren->Num() == 0) return OffsetSu;
  constexpr float PanelPaddingSu = 10.0f;
  constexpr float VisibleRowSu = 48.0f;
  const float Row = static_cast<float>(HandChildren->GetChildAt(HandChildren->Num() - 1)->GetDesiredSize().Y) + PanelPaddingSu;
  const float Cap = FMath::Max(0.0f, Row - VisibleRowSu);
  if (UmHud.IsValid() && !FMath::IsNearlyEqual(UmHud->HandCapSu, Cap, 0.5f)) {
    UmHud->HandCapSu = Cap;
    FS08Trace::Write(FString::Printf(TEXT("HUD-HAND lowerCap=%.0f row=%.0f visible>=%.0f (04 §2.6)"), Cap, Row, VisibleRowSu));
  }
  return FMath::Min(OffsetSu, Cap);
}

FMargin AS08FlowGameMode::UmHudToastOffset() const {
  // the old place: 150 su over the bottom edge (BuildHudWidgets). VS-4 HB-40: the Slate line shows only on its rollback
  // (-S08SlateHud=toast) and for the non-keyed developer strings under -S09Markers - at the old place, as before H2
  return FMargin(0.0f, -150.0f, 0.0f, -150.0f);
}

void AS08FlowGameMode::UmHudDeckPanelLayering(float DeckAlpha) {
  // VS-3 HB-28 (ВР-VS3-41): the Slate inspector (until H13) opens left of the UMG deck panel while that is drawn
  if (UmHud.IsValid()) {
    FUmHudRuntime& R = *UmHud;
    const UUmHudDeckPanel* Panel = R.DeckBlocks.GetPanel();
    const float Shift = Panel && DeckAlpha > 0.0f && bInspecting && !UmInspectOnUmg() ? Panel->PanelRectSu().GetSize().X + 8.0f : 0.0f;
    const TSharedPtr<SWidget> Side = ArtHud.SidePanel.Pin();
    if (Side.IsValid() && !FMath::IsNearlyEqual(Shift, R.SideShiftSu, 0.5f)) {
      R.SideShiftSu = Shift;
      Side->SetRenderTransform(Shift > 0.0f ? TOptional<FSlateRenderTransform>(FSlateRenderTransform(FVector2f(-Shift, 0.0f)))
                                            : TOptional<FSlateRenderTransform>());
    }
  }
  // ВР-VS2-71 / -72 (VS-2 exit frames): PANEL-OPP and OPP-HAND at the top right, the deck panel and the Slate side panel
  if (UmHud.IsValid() && UmHud->Panels.PanelsOnUmg()) {
    FUmHudRuntime& R = *UmHud;
    const bool bSideOpen = bDiscardBrowserOpen || (bInspecting && !UmInspectOnUmg());  // VS-4 H13: the UMG modal
    // the gate layer (-S09Markers) keeps the side panel and its debug lines as they were
    if (const TSharedPtr<SWidget> Side = S08ArtLook::S08Markers() ? nullptr : ArtHud.SidePanel.Pin()) {
      if (!bSideOpen && Side->GetVisibility() != EVisibility::Collapsed) {
        Side->SetVisibility(EVisibility::Collapsed);
        R.bSideCollapsed = true;
      } else if (bSideOpen && R.bSideCollapsed) {
        Side->SetVisibility(EVisibility::Visible);
        R.bSideCollapsed = false;
      }
    }
    // VS-3 HB-28 (ВР-VS3-42): the UMG deck panel covers no block in class L - PANEL-OPP and OPP-HAND stay; in class S
    // it lies over OPP-HAND (04 §1.6 exception), which fades with it
    const bool bUmDeck = R.DeckBlocks.PanelOnUmg();
    const float Alpha = FMath::Clamp(DeckAlpha, 0.0f, 1.0f);
    // the Slate side panel (inspector, browser) at the top right lies under them - unless it moved left of the deck panel
    const float SideCover = bSideOpen && R.SideShiftSu <= 0.0f ? 1.0f : 0.0f;
    const float KeepOpp = 1.0f - FMath::Max(SideCover, bUmDeck ? 0.0f : Alpha);
    const float KeepHand = 1.0f - FMath::Max(SideCover, bUmDeck ? (R.Layout.bClassS ? Alpha : 0.0f) : Alpha);
    UWidget* Fading[2] = {R.Panels.GetOpp(), R.Panels.GetOppHand()};
    for (int32 I = 0; I < 2; ++I) {
      const float Keep = I == 0 ? KeepOpp : KeepHand;
      if (Fading[I] && !FMath::IsNearlyEqual(Fading[I]->GetRenderOpacity(), Keep, 1.0e-3f)) Fading[I]->SetRenderOpacity(Keep);
    }
  }
  // deckpanel: what lies under the open deck panel at the right edge fades out with it (the side counters already
  // do): the right combat edge - a read-only panel never shows a block through it or under its short bottom edge
  if (UmHud.IsValid() && !UmHudBlockOnSlate(TEXT("deckpanel"))) {
    // VS-3 HB-30: the UMG right edge fades under the open deck panel the same way
    if (UUmHudCombatEdge* Edge = UmHud->Combat.GetEdge(EUmEdgeSide::Opp)) {
      if (!FMath::IsNearlyEqual(Edge->GetRenderOpacity(), 1.0f - DeckAlpha, 1.0e-3f)) Edge->SetRenderOpacity(1.0f - DeckAlpha);
    }
  }
  if (!CombatEdgeRight.IsValid() || UmHudBlockOnSlate(TEXT("deckpanel"))) return;
  CombatEdgeRight->SetRenderOpacity(1.0f - DeckAlpha);
  const EVisibility Want = DeckAlpha > 0.0f ? EVisibility::HitTestInvisible : EVisibility::Visible;
  if (CombatEdgeRight->GetVisibility() != Want) CombatEdgeRight->SetVisibility(Want);
}

void AS08FlowGameMode::TickUmHud() {
  TickUmHudPerf();      // VS-3 HUD budget (-S08HudPerf)
  TickUmExitShots();    // VS-2 / VS-3 exit frames (-S08ExitShots)
  TickUmScreenShots();  // VS-3 SC-01 (-S08ScreenShots)
  // VS-2 HB-12: Hand over an own figure or a lit cell (picked when the pointer moved), the busy loop while in flight
  if (UmHud.IsValid() && UmHudRoot && UmHudRoot->HasCursors()) {
    APlayerController* PC = GetWorld() ? GetWorld()->GetFirstPlayerController() : nullptr;
    float MX = -1.0f, MY = -1.0f;
    if (PC && BoardActor && PC->GetMousePosition(MX, MY) && UmHud->BoardCursor.NeedsPick(FVector2D(MX, MY), GFrameCounter)) {
      FIntPoint Cell(-1, -1);
      FString FighterId;
      PickBoardUnderCursor(PC, Cell, FighterId);
      const FS08BoardFighter* F = MatchState.Fighters.FindByPredicate([&FighterId](const FS08BoardFighter& X) { return X.Id == FighterId; });
      const bool bOwn = F && !F->OwnerId.IsEmpty() && F->OwnerId == ViewerIdNow();
      PC->CurrentMouseCursor =
          UmHud->BoardCursor.Store(FVector2D(MX, MY), GFrameCounter, bOwn, Cell.X >= 0 && BoardActor->IsCellHighlighted(Cell));
    }
    UmHudRoot->TickCursors(HudBusyReason().IsSet() || UmFlowScreensBusy(), FPlatformTime::Seconds());  // VS-7: login
  }
  if (!UmHud.IsValid() || !UmHud->bLayout || !UmHud->Blocks.UmgRoot()) return;
  TickUmInspect();       // VS-4 V4 (H13): INSPECT follows bInspecting / the deck grid
  TickUmCardFlashCue();  // VS-4 CP-21: the done line of the CUE-006 show
  if (UUmHudHand* Hand = UmHud->Hand.Get()) Hand->StepAnimating();  // VS-3 (ВР-VS3-69): the card tweens of the hand
  TickUmTopStrip();   // VS-2 HB-14...HB-16
  TickUmTurnStrip();  // HB-50: the turn stage strip
  TickUmPanels();     // VS-2 HB-18...HB-21
  RefreshUmCombat();  // VS-3 HB-30...HB-33: the staging's clock moves the edges and the centre
  // 2026-10-21 playtest F6: the table decor follows its plates' blocks (no empty frames under the result modal)
  if (UUmGameHud* GameHud = UmHudRoot ? UmHudRoot->GetGameHud() : nullptr) GameHud->SyncTableDecor();
  FUmHudRuntime& R = *UmHud;
  // VS-4 HB-35: what changes the choice between snapshots - the staging ends, the slot's hold, a command in flight, the
  // combat centre it sits under
  if (R.Pending.IsValid()) {
    const UUmHudCombatCenter* Centre = R.Combat.GetCenter();
    const FBox2D CentreRect = Centre && UmGameHudSlots::ShownByProperty(Centre) ? Centre->PanelRectSu() : FBox2D(ForceInit);
    const FString Key = FString::Printf(TEXT("%d|%d|%d|%d|%.0f"), MatchPresentation->CombatStage.IsActive() ? 1 : 0,
                                        MatchPresentation->CardSlot.HoldsEffect() ? 1 : 0,
                                        HudBusyReason().IsSet() ? 1 : 0, static_cast<int32>(CommandUi.Mode),
                                        CentreRect.bIsValid ? CentreRect.Max.Y : -1.0);
    if (Key != R.PendingTickKey) {
      R.PendingTickKey = Key;
      RefreshUmPending();
    }
  }
  // ВР-VS2-73: the Slate command panel (top left until ACTIONS / CENTER, VS-4) starts 8 su under TOP while TOP is shown
  if (const TSharedPtr<SWidget> Cmd = ArtHud.CommandPanel.Pin()) {
    const UUmHudTop* TopW = R.TopStrip.GetTop();
    const float Shift = (TopW && TopW->IsVisible()) ? static_cast<float>(R.Layout.Rect(EUmHudBlock::Top).Max.Y) + 8.0f : 0.0f;
    // VS-4 (ВР-VS4-14): the panel (its remaining buttons) right of a shown UMG source card, never over it - the
    // panel's left is the Slate canvas's 16 su
    const UUmHudSourceSlot* SlotW = R.Slot.Get();
    const FBox2D SlotRect = R.Layout.Rect(EUmHudBlock::SourceSlot);
    float ShiftX = SlotW && SlotW->GetPhase() != EUmSlotPhase::Hidden && SlotRect.bIsValid
                       ? FMath::Max(0.0f, static_cast<float>(SlotRect.Max.X) + 8.0f - 16.0f)
                       : 0.0f;
    float ShiftY = Shift;
    if (R.Layout.bTable && R.Layout.HasRect(EUmHudBlock::Status) && CommandBox.IsValid() && CommandBox->NumSlots() > 0) {
      // HUD "Стол" (03 §3.5) / UIBUG-018: measure fresh desired size after rebuild so «Сбросить черновик» never clips off the right edge.
      const float Scale = R.Layout.PxPerSu > 0.0f ? R.Layout.PxPerSu : 1.0f;
      if (Cmd->GetDesiredSize().X <= 24.0f) Cmd->SlatePrepass(Scale);
      const FVector2D Desired = Cmd->GetDesiredSize();
      const FVector2D Cached = Cmd->GetCachedGeometry().GetLocalSize();
      const FVector2D Want(FMath::Max(Desired.X, Cached.X), FMath::Max(Desired.Y, Cached.Y));
      const FBox2D St = R.Layout.Rect(EUmHudBlock::Status);
      const float MaxRight = static_cast<float>(R.Layout.CanvasSu.X) - R.Layout.MarginSu;
      const float RightEdge = FMath::Min(static_cast<float>(St.Max.X), MaxRight);
      ShiftX = FMath::Max(0.0f, RightEdge - static_cast<float>(Want.X));
      // slice 7: in L the piles stand over the prompt - the buttons go over the top of the column (never over the piles)
      float ColumnTop = static_cast<float>(St.Min.Y);
      if (R.Layout.HasRect(EUmHudBlock::Decks)) ColumnTop = FMath::Min(ColumnTop, static_cast<float>(R.Layout.Rect(EUmHudBlock::Decks).Min.Y));
      if (!R.Layout.bClassS && R.Layout.HasRect(EUmHudBlock::TurnStrip)) {
        ColumnTop = FMath::Min(ColumnTop, static_cast<float>(R.Layout.Rect(EUmHudBlock::TurnStrip).Min.Y));
      }
      ShiftY = FMath::Max(0.0f, ColumnTop - static_cast<float>(Want.Y) - 4.0f);
    }
    if (!FMath::IsNearlyEqual(ShiftY, R.CommandShiftSu, 0.5f) || !FMath::IsNearlyEqual(ShiftX, R.CommandShiftXSu, 0.5f)) {
      R.CommandShiftSu = ShiftY;
      R.CommandShiftXSu = ShiftX;
      Cmd->SetRenderTransform(ShiftY > 0.0f || ShiftX > 0.0f
                                  ? TOptional<FSlateRenderTransform>(FSlateRenderTransform(FVector2f(ShiftX, ShiftY)))
                                  : TOptional<FSlateRenderTransform>());
      FS08Trace::Write(FString::Printf(TEXT("HUD-CMD shift=%.0f top=%d shiftX=%.0f slot=%d"), Shift, Shift > 0.0f ? 1 : 0, ShiftX,
                                       ShiftX > 0.0f ? 1 : 0));
    }
    // ВР-VS2-75: an empty command panel (the opponent's turn without a choice) drew a 20 su navy square at the edge
    const float CmdOpacity = (CommandBox.IsValid() && CommandBox->NumSlots() == 0) ? 0.0f : 1.0f;
    if (!FMath::IsNearlyEqual(Cmd->GetRenderOpacity(), CmdOpacity)) Cmd->SetRenderOpacity(CmdOpacity);
  }
  // VS-3 HB-24 (ВР-VS3-22): with the UMG hand the Slate panel holds only lines - transparent while it has none
  {
    const TSharedPtr<SWidget> HandPanel = ArtHud.HandPanel.Pin();
    const bool bEmpty = UmHandOnUmg() && HandPanel.IsValid() && HandBox.IsValid() && HandBox->NumSlots() == 0 &&
                        HandPanel->GetDesiredSize().Y <= 21.0f;
    if (UmHandOnUmg() && HandPanel.IsValid() && !FMath::IsNearlyEqual(HandPanel->GetRenderOpacity(), bEmpty ? 0.0f : 1.0f)) {
      HandPanel->SetRenderOpacity(bEmpty ? 0.0f : 1.0f);
    }
  }
  // VS-4 HB-39...HB-41: the log, the toast stack and the subtitle (the H2 Slate stack of the toast line and the subtitle
  // box is gone: they show only on their rollback -S08SlateHud=toast | sub, 04 §5.1)
  TickUmFeed();
  // VS-4 HB-43: what changes the row between RefreshHud calls - a command in flight ends, the combat window, the result
  TickUmZoneBadges();  // VS-4 FX-38
  if (R.Actions.IsValid()) {
    const FString Key = FString::Printf(TEXT("%d|%d|%d|%d|%d|%d|%d|%d"), Hud.SequenceNumber, Hud.bViewerTurn ? 1 : 0,
                                        Hud.ActionsRemaining, static_cast<int32>(CommandUi.Mode), HudBusyReason().IsSet() ? 1 : 0,
                                        CommandUi.Combat.bPresent ? 1 : 0, CommandUi.bHasPendingChoice ? 1 : 0,
                                        IsResultScreenShown() ? 1 : 0);
    if (Key != R.ActionsTickKey) {
      R.ActionsTickKey = Key;
      RefreshUmActions();
    }
  }
}

void AS08FlowGameMode::WriteUmHudShotLines() {
  if (!UmHud.IsValid()) return;
  if (UmFlowScreensCoverLegacy()) return;  // VS-7 S3: ROOM's countdown / LOADING cover the GAME screen - its blocks are not on screen
  FUmHudRuntime& R = *UmHud;
  FVector2D Viewport(0.0, 0.0);
  if (GEngine && GEngine->GameViewport) GEngine->GameViewport->GetViewportSize(Viewport);
  const FIntPoint Window(FMath::RoundToInt(Viewport.X), FMath::RoundToInt(Viewport.Y));
  // once per shot frame (04 §4.5): the class, the canvas, FIELD and the overlap of the persistent blocks
  if (R.bLayout) FS08Trace::Write(R.Layout.TraceLine(Window));
  if (!R.Blocks.UmgRoot()) {
    FS08Trace::Write(FString::Printf(TEXT("SHOT widget id=UI-SCR-GAME impl=slate state=%s fighter=none bbox=0,0,%d,%d "
                                          "geom=painted visible=1 twin=0 source=slate"),
                                     Hud.bGameOver ? TEXT("over") : Hud.bViewerTurn ? TEXT("own") : TEXT("opp"), Window.X,
                                     Window.Y));
    return;
  }
  if (UmHudRoot) {
    if (UUmGameHud* Game = UmHudRoot->GetGameHud()) {
      const bool bCombat = CommandUi.Combat.bPresent || MatchPresentation->CombatStage.IsActive();
      const bool bPending = CommandUi.Mode == ES09CommandMode::PendingChoice;
      Game->SetScreenState(Hud.bGameOver ? TEXT("over")
                           : bCombat     ? TEXT("combat")
                           : bPending    ? TEXT("pending")
                           : Hud.bViewerTurn ? TEXT("own")
                                             : TEXT("opp"));
      TArray<FString> Lines;
      Game->CollectShotLines(Lines, Window);
      for (const FString& L : Lines) FS08Trace::Write(L);
    }
  }
  // VS-2 HB-14...HB-16: UI-HUD-TOP, UI-HUD-CONN, UI-HUD-STATUS, UI-HUD-BANNER (the drawn plate / chip / capsule)
  TArray<FString> StripLines;
  R.TopStrip.CollectShotLines(StripLines, [this](UWidget* W) {
    FS08ScreenRect Rect;
    if (W) WidgetViewportRect(W->GetCachedWidget(), Rect);
    return Rect;
  });
  // VS-3 HB-24 / HB-25: UI-HUD-HAND and one HUD-HAND line per card (no key, no name)
  if (const UUmHudHand* Hand = R.Hand.Get()) {
    TArray<FString> HandLines;
    Hand->CollectShotLines(HandLines);
    for (const FString& L : HandLines) FS08Trace::Write(L);
  }
  // VS-3 HB-27 / HB-28: UI-HUD-DECKS and UI-HUD-DECKPANEL (counts only)
  {
    TArray<FString> DeckLines;
    R.DeckBlocks.CollectShotLines(DeckLines);
    for (const FString& L : DeckLines) FS08Trace::Write(L);
  }
  // VS-3 HB-30...HB-33: UI-HUD-COMBAT-EDGE (own, opp) and UI-HUD-COMBAT (no card name, no text)
  {
    TArray<FString> CombatLines;
    R.Combat.CollectShotLines(CombatLines);
    for (const FString& L : CombatLines) FS08Trace::Write(L);
  }
  // VS-4 HB-35 / HB-37: UI-HUD-PENDING and UI-HUD-SLOT (no card name, no text, no card id)
  {
    TArray<FString> PendingLines;
    if (const UUmHudPending* P = R.Pending.Get()) P->CollectShotLines(PendingLines);
    if (const UUmHudSourceSlot* W = R.Slot.Get()) W->CollectShotLines(PendingLines);
    for (const FString& L : PendingLines) FS08Trace::Write(L);
  }
  // VS-4 FX-38: the zone icons of the hovered space (one 'SHOT widget id=zone' line, keys only)
  if (const UUmZoneBadges* Z = R.Zones.Get()) {
    TArray<FString> ZoneLines;
    Z->CollectShotLines(ZoneLines);
    for (const FString& L : ZoneLines) FS08Trace::Write(L);
  }
  // VS-4 V4 (H13): UI-SCR-INSPECT + the CARD-ART lines of its cards (no name, no value, no text)
  if (const UUmScreenInspect* S = R.Inspect.Get()) {
    TArray<FString> InspectLines;
    S->CollectShotLines(InspectLines);
    for (const FString& L : InspectLines) FS08Trace::Write(L);
  }
  // VS-4 HB-43: UI-HUD-ACTIONS (the cell states and reasons, no text)
  if (const UUmHudActions* A = R.Actions.Get()) {
    TArray<FString> ActionLines;
    A->CollectShotLines(ActionLines);
    for (const FString& L : ActionLines) FS08Trace::Write(L);
  }
  // VS-4 HB-39...HB-41: UI-HUD-LOG, UI-HUD-TOAST, UI-HUD-SUB (counts and places only, no text)
  {
    TArray<FString> FeedLines;
    R.Feed.CollectShotLines(FeedLines, R.Layout.PxPerSu);
    for (const FString& L : FeedLines) FS08Trace::Write(L);
  }
  TArray<FString> PanelLines;  // VS-2 HB-18...HB-21: UI-HUD-PANEL-LOC, UI-HUD-PANEL-OPP, UI-HUD-OPP-HAND
  R.Panels.CollectShotLines(PanelLines, [this](UWidget* W) {
    FS08ScreenRect Rect;
    if (W) WidgetViewportRect(W->GetCachedWidget(), Rect);
    return Rect;
  });
  // ВР-VS2-77: a block first shown in this frame has no geometry yet - its line waits for the late block
  R.LateIds.Reset();
  for (const TArray<FString>* Group : {&StripLines, &PanelLines}) {
    for (const FString& L : *Group) {
      FString Id;
      if (L.Contains(TEXT(" geom=unpainted visible=1 ")) && FParse::Value(*L, TEXT("id="), Id) && Id.StartsWith(TEXT("UI-HUD-"))) {
        R.LateIds.Add(Id);
        FS08Trace::Write(FString::Printf(TEXT("SHOT widget-late id=%s reason=first-frame"), *Id));
      } else {
        FS08Trace::Write(L);
      }
    }
  }
#if !UE_BUILD_SHIPPING
  // VS-2 HB-12: the cursor Slate drew for this frame (or the system cursor of the rollback)
  const APlayerController* CursorPC = GetWorld() ? GetWorld()->GetFirstPlayerController() : nullptr;
  FS08Trace::Write(UmHudRoot && UmHudRoot->HasCursors()
                       ? UmHudRoot->CursorShotLine(CursorPC ? CursorPC->CurrentMouseCursor.GetValue() : EMouseCursor::Default)
                       : UmCursor::SystemShotLine(TEXT("-S08SlateHud=cursor")));
#endif
  // VS-2 CP-08: the portrait circles of PANEL-LOC / PANEL-OPP (ВР-CP10; check-trace: scale <= 1.6, no monogram)
  for (const US08TurnPortraitWidget* Portrait : {OwnPortrait.Get(), OpponentPortrait.Get()}) {
    if (Portrait && Portrait->IsVisible()) FS08Trace::Write(Portrait->PortraitShotLine(TEXT("panel")));
  }
}

void AS08FlowGameMode::WriteUmHudLateLines() {
  // ВР-VS2-77: inside 'SHOT late begin/end' of the file - the deferred blocks with the geometry painted this frame
  if (!UmHud.IsValid()) return;
  FUmHudRuntime& R = *UmHud;
  // ВР-VS3-72: what the hand and the combat edges paint in the captured frame (the card art the pixel gates mask; the
  // early block is written at the request, a card can start a flight before the capture)
  {
    const float Px = R.Layout.PxPerSu > 0.0f ? R.Layout.PxPerSu : 1.0f;
    auto Fmt = [Px](const FBox2D& B) {
      return FString::Printf(TEXT("(%.0f,%.0f,%.0f,%.0f)"), B.Min.X * Px, B.Min.Y * Px, B.Max.X * Px, B.Max.Y * Px);
    };
    if (const UUmHudHand* Hand = R.Hand.Get()) {
      TArray<FBox2D> Rects;
      if (UmGameHudSlots::ShownByProperty(Hand)) Hand->PaintedCardRectsSu(Rects);
      TArray<FString> Parts;
      for (const FBox2D& B : Rects) Parts.Add(Fmt(B));
      if (Parts.Num()) FS08Trace::Write(TEXT("HUD-PAINT-LATE id=UI-HUD-HAND rects=") + FString::Join(Parts, TEXT(";")));
    }
    for (const EUmEdgeSide Side : {EUmEdgeSide::Own, EUmEdgeSide::Opp}) {
      const UUmHudCombatEdge* Edge = R.Combat.GetEdge(Side);
      const FBox2D B = Edge && (Edge->IsLeaving() || UmGameHudSlots::ShownByProperty(Edge)) ? Edge->PaintedRectSu() : FBox2D(ForceInit);
      if (B.bIsValid) {
        FS08Trace::Write(FString::Printf(TEXT("HUD-PAINT-LATE id=UI-HUD-COMBAT-EDGE side=%s rects=%s"),
                                         Side == EUmEdgeSide::Own ? TEXT("own") : TEXT("opp"), *Fmt(B)));
      }
    }
  }
  if (R.LateIds.Num() == 0) return;
  TArray<FString> Lines;
  auto RectOf = [this](UWidget* W) {
    FS08ScreenRect Rect;
    if (W) WidgetViewportRect(W->GetCachedWidget(), Rect);
    return Rect;
  };
  R.TopStrip.CollectShotLines(Lines, RectOf);
  R.Panels.CollectShotLines(Lines, RectOf);
  for (const FString& L : Lines) {
    FString Id;
    if (FParse::Value(*L, TEXT("id="), Id) && R.LateIds.Contains(Id)) FS08Trace::Write(L);
  }
  R.LateIds.Reset();
}
