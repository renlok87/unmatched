// VS-4 HB-43 (S08/UI/UmHudActions.h) and FX-38 (S08/UI/UmZoneBadges.h): ACTIONS action bar, UI-ACC-017 key hints, and
// hovered board space zone badges on the game-mode side.
#include "S08FlowGameMode.h"

#include "S08BoardActor.h"
#include "S08Contracts.h"
#include "S08FlowGameModeUmHudInternal.h"
#include "S08TraceLog.h"
#include "S08UserSettings.h"
#include "UI/UmButton.h"
#include "UI/UmGameHud.h"
#include "UI/UmHudActions.h"
#include "UI/UmHudRoot.h"
#include "UI/UmScreenRouter.h"
#include "UI/UmZoneBadges.h"
#include "Engine/Engine.h"
#include "Engine/GameViewportClient.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "Input/Events.h"
#include "InputCoreTypes.h"

// ------------------------------------------------------------------------------------------------ VS-4 HB-43 ACTIONS

void AS08FlowGameMode::BuildUmActions() {
  UUmGameHud* Game = UmHudRoot ? UmHudRoot->GetGameHud() : nullptr;
  if (!UmHud.IsValid() || !Game) return;
  FUmHudRuntime& R = *UmHud;
  if (R.Blocks.IsSlate(FName(TEXT("actions")))) {
#if !UE_BUILD_SHIPPING
    ArtHud.PendingTrace.Add(TEXT("HUD-ACTIONS impl=slate reason=-S08SlateHud=actions"));
#endif
    return;
  }
  UUmHudActions* W = CreateWidget<UUmHudActions>(GetWorld(), UUmHudActions::WidgetClass());
  if (!W || !Game->SetBlock(EUmGameSlot::Actions, W)) {
    ArtHud.PendingTrace.Add(TEXT("HUD-ACTIONS impl=umg created=0"));
    return;
  }
  R.Actions = W;
  TWeakObjectPtr<AS08FlowGameMode> WeakThis(this);
  W->SetInput(HudPress, [WeakThis](const FS09HudPressOutcome& Outcome, EUmActionKey Key) {
    AS08FlowGameMode* Self = WeakThis.Get();
    if (!Self) return;
    // DE-014 / UI-INP-011: the answer in the frame of the release - the key's command (DE-015), or CUE-004 with the
    // cell's why.* (a disabled cell is Refused by UUmButton itself)
    Self->HandleHudPressOutcome(Outcome, TFunction<FS09Reason()>(), [WeakThis, Key]() {
      if (AS08FlowGameMode* S = WeakThis.Get()) S->PressUmActionKey(static_cast<int32>(Key));
    });
  });
  FString Missing;
  const bool bParts = W->HasAllParts(&Missing);
  ArtHud.PendingTrace.Add(FString::Printf(TEXT("HUD-ACTIONS impl=umg created=1 source=%s parts=%d missing=%s"), *W->SourceName(),
                                          bParts ? 1 : 0, Missing.IsEmpty() ? TEXT("-") : *Missing));
}

bool AS08FlowGameMode::UmActionsOnUmg() const { return UmHud.IsValid() && UmHud->Actions.IsValid(); }

bool AS08FlowGameMode::UmKeyHintsNow() {
  const bool bShown = US08UserSettings::KeyHintsNow();
  if (UmHud.IsValid()) {
    FUmHudRuntime& R = *UmHud;
    const FString Mode = US08UserSettings::KeyHintsModeNow();
    if (R.KeyHintsShown != (bShown ? 1 : 0) || R.KeyHintsMode != Mode) {
      R.KeyHintsShown = bShown ? 1 : 0;
      R.KeyHintsMode = Mode;
      const US08UserSettings* Settings = US08UserSettings::Get();
      const FString Line = FString::Printf(TEXT("HUD-KEYHINTS mode=%s shown=%d completedMatches=%d"), *Mode, bShown ? 1 : 0,
                                           Settings ? Settings->CompletedMatches : 0);
      if (FS08Trace::IsOpen()) {
        FS08Trace::Write(Line);
      } else {
        ArtHud.PendingTrace.Add(Line);
      }
    }
  }
  return bShown;
}

void AS08FlowGameMode::RefreshUmActions() {
  if (!UmHud.IsValid() || !UmHud->bLayout) return;
  FUmHudRuntime& R = *UmHud;
  UUmHudActions* W = R.Actions.Get();
  if (!W) return;
  FUmActionsFrame F;
  F.bClassS = R.Layout.bClassS;
  F.PxPerSu = R.Layout.PxPerSu;
  F.RectSu = R.Layout.Rect(EUmHudBlock::Actions);
  F.CanvasSu = R.Layout.CanvasSu;
  F.MarginSu = R.Layout.MarginSu;
  W->SetFrame(F);
  FUmActionsInput In;
  const bool bStarted = Flow.IsValid() && Flow->GetStage() == ES08Stage::Started;
  const bool bAborted = bStarted && Flow->IsRoomAborted();
  In.bShow = bStarted && Hud.bValid && !Hud.bGameOver && !bAborted && !IsResultScreenShown();
  In.bViewerTurn = Hud.bViewerTurn;
  In.ActionsRemaining = Hud.ActionsRemaining;
  In.Mode = CommandUi.Mode;
  if (bStarted) {
    const FS08Snapshot& Snap = EffectiveSnapshot();
    In.bManeuverPending = !FS08Contracts::PendingManeuverId(Snap).IsEmpty();
    In.Busy = HudBusyReason();
    FString Reason;
    FS09Reason Key;
    if (!CommandUi.CanBeginManeuver(Snap, Reason, Key)) In.BeginRefusal = Key;
    In.EndTurn = In.Busy.IsSet() ? In.Busy : CommandUi.EndTurnReason(Snap);
    In.bNoScheme = Hud.bViewerTurn && CommandUi.CountPlayableSchemes(Snap, MatchState.Fighters) <= 0;
  }
  In.bCombat = CommandUi.Combat.bPresent;
  In.bKeyHints = UmKeyHintsNow();
  W->ApplyModel(UmHudActions::Decide(In));
}

void AS08FlowGameMode::PressUmActionKey(int32 Key) {
  // DE-015: the cell and its key give one answer - the same commands as M / A / G / E in HandleHudKeys
  switch (Key) {
    case 0:
      BeginManeuverCommand();
      return;
    case 1:
      if (CommandUi.Mode == ES09CommandMode::AttackDraft) {
        CancelDraft();  // A toggles the local draft closed
      } else {
        BeginAttackDraft();
      }
      return;
    case 2:
      // ВР-VS4-41 (HB-42 ВР-VS2-HB42-05 delta): the attack draft is local - СХЕМА switches the mode (nothing was sent)
      if (CommandUi.Mode == ES09CommandMode::AttackDraft) {
        CommandUi.Mode = ES09CommandMode::None;
        CommandUi.AttackAttackerId.Reset();
        CommandUi.AttackTargetId.Reset();
        CommandUi.AttackCardId.Reset();
        FS08Trace::Write(TEXT("ATTACK-DRAFT-CANCEL local why=scheme"));
      }
      PlaySchemeCommand();
      return;
    case 3:
      EndTurnCommand();
      return;
    default:
      return;
  }
}

bool AS08FlowGameMode::PressUmEndTurnForFlag() {
  // Run B G-LIVE (DE-014) on the UMG cell: a press and a release through UUmButton's own handlers (-> the arbiter ->
  // HandleHudPressOutcome), at the centre of its painted geometry
  UUmHudActions* W = UmHud.IsValid() ? UmHud->Actions.Get() : nullptr;
  UUmButton* B = W ? W->EndTurn.Get() : nullptr;
  if (!B) return false;
  FGeometry Geometry = B->GetCachedGeometry();
  const bool bPainted = Geometry.GetLocalSize().X > 0.0f && Geometry.GetLocalSize().Y > 0.0f;
  if (!bPainted) Geometry = FGeometry::MakeRoot(FVector2D(86.0, 72.0), FSlateLayoutTransform());
  const FVector2D At = Geometry.LocalToAbsolute(Geometry.GetLocalSize() * 0.5f);
  const FPointerEvent Down(0, At, At, TSet<FKey>{EKeys::LeftMouseButton}, EKeys::LeftMouseButton, 0.0f, FModifierKeysState());
  const FPointerEvent Up(0, At, At, TSet<FKey>(), EKeys::LeftMouseButton, 0.0f, FModifierKeysState());
  FS08Trace::Write(FString::Printf(TEXT("INPUT hudpress src=flag id=hud.end.turn impl=umg at=(%.0f,%.0f) geom=%s"), At.X, At.Y,
                                   bPainted ? TEXT("painted") : TEXT("synthetic")));
  B->NativeOnMouseButtonDown(Geometry, Down);
  B->NativeOnMouseButtonUp(Geometry, Up);
  return true;
}

// ------------------------------------------------------------------------------------------------ VS-4 FX-38 zone icons

void AS08FlowGameMode::TickUmZoneBadges() {
  if (!UmHud.IsValid() || !UmHud->Blocks.UmgRoot() || UmHud->Blocks.IsSlate(FName(TEXT("zone")))) return;
  FUmHudRuntime& R = *UmHud;
  APlayerController* PC = GetWorld() ? GetWorld()->GetFirstPlayerController() : nullptr;
  if (!PC || !BoardActor || !BoardActor->IsArtActive()) return;
  if (!R.Zones.IsValid()) {
    UUmZoneBadges* W = CreateWidget<UUmZoneBadges>(GetWorld(), UUmZoneBadges::StaticClass());
    if (!W) return;
    W->AddToViewport(-1);  // board surface layer: strictly under HudCanvas (fighter plates / damage) and UMG HUD root
    R.Zones = W;
#if !UE_BUILD_SHIPPING
    FS08Trace::Write(TEXT("HUD-ZONES created=1 layer=-1 rollback=-S08SlateHud=zone"));
#endif
  }
  UUmZoneBadges* W = R.Zones.Get();
  FUmZoneBadgeInput In;
  float MX = -1.0f, MY = -1.0f;
  const bool bMouse = PC->GetMousePosition(MX, MY);
  // hidden: no live board, the result, a combat on screen, a modal over the field, the pointer over a HUD block
  // AUD-P1-32 / ROAD-02 (Contract 2.3): delegate modal gate through UUmScreenRouter::HasModalInput
  const UUmScreenRouter* Router = UmHudRoot ? UmHudRoot->GetScreenRouter() : nullptr;
  const bool bModalBlocks =
      Router ? UUmScreenRouter::HasModalInput(Router->QueryModalState(
                   Hud.bGameOver, IsResultScreenShown(), Flow.IsValid() && Flow->IsRoomAborted(), UmPauseShown(), UmEndHoldsRoute()))
             : (IsResultScreenShown() || Hud.bGameOver || (Flow.IsValid() && Flow->IsRoomAborted()) || UmEndOwnsInput() ||
                UmPauseShown() || UmInspectShown() || UmFlowScreensCoverLegacy());
  const bool bBlocked = !Hud.bValid || bModalBlocks || CommandUi.Combat.bPresent || MatchPresentation->CombatStage.IsActive() ||
                        bInspecting || DeckPanel.IsOpen() || !ArtHud.HoveredFighterId.IsEmpty() || !bMouse || CursorOverHud();
  if (!bBlocked) {
    // the pick only when the pointer moved or every few frames (a still pointer over a moving camera)
    const FVector2D Mouse(MX, MY);
    if (!Mouse.Equals(R.ZoneMouse, 0.5) || GFrameCounter >= R.ZonePickFrame + FUmBoardCursor::RepickFrames) {
      R.ZoneMouse = Mouse;
      R.ZonePickFrame = GFrameCounter;
      FString FighterId;
      R.ZoneCell = FIntPoint(-1, -1);
      PickBoardUnderCursor(PC, R.ZoneCell, FighterId);
    }
    const FS08Cell* Cell = R.ZoneCell.X >= 0 ? MatchState.BoardModel.CellAt(R.ZoneCell.X, R.ZoneCell.Y) : nullptr;
    FVector2D Centre;
    const FVector World = Cell ? MatchState.BoardModel.CellToWorld(R.ZoneCell.X, R.ZoneCell.Y) : FVector::ZeroVector;
    if (Cell && MatchState.BoardModel.IsBoardSpace(R.ZoneCell.X, R.ZoneCell.Y) && ProjectToViewport(World, Centre)) {
      const float RadiusUU =
          MatchState.BoardModel.bHasTopology ? MatchState.BoardModel.LayoutFrame.SpaceRadiusUU() : 0.5f * FS08BoardModel::CellSizeUU;
      FVector2D Ex, Ey;
      float RadiusPx = 0.0f;
      if (ProjectToViewport(World + FVector(RadiusUU, 0.0f, 0.0f), Ex)) RadiusPx = FMath::Max(RadiusPx, static_cast<float>((Ex - Centre).Size()));
      if (ProjectToViewport(World + FVector(0.0f, RadiusUU, 0.0f), Ey)) RadiusPx = FMath::Max(RadiusPx, static_cast<float>((Ey - Centre).Size()));
      In.bShow = RadiusPx > 0.0f;
      In.SpaceId = Cell->SpaceId.IsEmpty() ? MatchState.BoardModel.CellLabel(R.ZoneCell.X, R.ZoneCell.Y) : Cell->SpaceId;
      for (const FString& Z : Cell->Zones) In.Keys.Add(FName(*Z.ToLower()));
      In.CentrePx = Centre;
      In.RadiusPx = RadiusPx;
      In.AnchorPx = RadiusUU > 0.0f ? RadiusPx * UmZoneBadges::AnchorUU / RadiusUU : RadiusPx;
      for (const TPair<FString, FS08ScreenRect>& F : FigureScreenRects()) In.Avoid.Add(F.Value);
      for (const FS08ArtHudRuntime::FTagSlot& T : ArtHud.Tags) {
        if (!T.FighterId.IsEmpty() && !T.Planned.IsEmpty()) In.Avoid.Add(T.Planned);
      }
    }
  }
  FVector2D Viewport(1920.0, 1080.0);
  if (GEngine && GEngine->GameViewport) GEngine->GameViewport->GetViewportSize(Viewport);
  In.ViewportPx = Viewport;
  In.DiscColor = [this](FName Key, FColor& Out) { return BoardActor && BoardActor->GetZoneIconSrgb(Key, Out); };
  W->SetPxPerUnit(HudPixelsPerUnit());
  const FString Before = W->GetSpaceId();
  W->ApplyInput(In);
  if (W->GetSpaceId() != Before) {
    TArray<FString> Lines;
    W->CollectShotLines(Lines);
    for (const FString& L : Lines) FS08Trace::Write(TEXT("HUD-ZONE ") + L.Mid(5));  // 'HUD-ZONE widget id=zone ...' on a change
  }
}
