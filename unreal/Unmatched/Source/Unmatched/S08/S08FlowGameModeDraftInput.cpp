// Board cursor picking, fighter selection, maneuver input/draft commands, pending choice presentation, and lobby return.
#include "S08FlowGameMode.h"
#include "S08FlowGameModeInternal.h"
#include "S08BoardActor.h"
#include "S08FighterActor.h"
#include "S08IconMotion.h"
#include "S08DevExec.h"
#include "S08TraceLog.h"
#include "S08WhyText.h"
#include "UI/UmText.h"
#include "Engine/Engine.h"
#include "Engine/GameViewportClient.h"
#include "Engine/World.h"
#include "Framework/Application/SlateApplication.h"
#include "GameFramework/PlayerController.h"
#include "InputCoreTypes.h"
#include "UnrealClient.h"
#include "Widgets/SViewport.h"

// ---- TASK-022 input ------------------------------------------------------

void AS08FlowGameMode::SelectFighter(const FString& FighterId) {
  const FS08BoardFighter* Fighter = nullptr;
  for (const FS08BoardFighter& Entry : MatchState.Fighters) {
    if (Entry.Id == FighterId) Fighter = &Entry;
  }
  if (!Fighter) {
    SelectedFighterId.Reset();
    ReachableCells.Reset();
  } else {
    SelectedFighterId = FighterId;
    ReachableCells = FS08BoardModel::ComputeReachableCells(
        MatchState.BoardModel, MatchState.Fighters, FighterId, FS08BoardModel::FighterMovement(*Fighter));
  }
  if (BoardActor) BoardActor->SetSelectedFighter(SelectedFighterId, ReachableCells);
  RefreshUi();
}

namespace S08GmInternal {
bool PickGameplayCursor(APlayerController& Controller, FHitResult& Hit, FVector2D* Screen) {
  float X = -1.0f;
  float Y = -1.0f;
  if (Controller.GetMousePosition(X, Y)) {
    const FVector2D Point(X, Y);
    if (Screen) *Screen = Point;
    return Controller.GetHitResultAtScreenPosition(Point, ECC_Visibility, false, Hit);
  }
  if (!S08DevExec::Active() || !FSlateApplication::IsInitialized()) return false;

  // Slate can clear the game viewport's cached pointer between synthetic press and release.
  UGameViewportClient* GameViewport = GEngine ? GEngine->GameViewport : nullptr;
  const TSharedPtr<SViewport> Widget = GameViewport ? GameViewport->GetGameViewportWidget() : nullptr;
  if (!Widget.IsValid() || !GameViewport->Viewport) return false;
  const FGeometry& Geometry = Widget->GetTickSpaceGeometry();
  const FVector2D Cursor = FSlateApplication::Get().GetCursorPos();
  const FVector2D Layout = Geometry.GetLocalSize();
  if (Layout.X <= 0.0 || Layout.Y <= 0.0 || !Geometry.IsUnderLocation(Cursor)) return false;

  const FVector2D Local = Geometry.AbsoluteToLocal(Cursor);
  const FIntPoint Pixels = GameViewport->Viewport->GetSizeXY();
  const FVector2D Point(Local.X * Pixels.X / Layout.X, Local.Y * Pixels.Y / Layout.Y);
  if (Screen) *Screen = Point;
  return Controller.GetHitResultAtScreenPosition(Point, ECC_Visibility, false, Hit);
}
}  // namespace S08GmInternal

bool AS08FlowGameMode::TryHandleDioramaHotspotClick(APlayerController* PC) {
  if (!PC || !BoardActor || CursorOverHud() || HasModalInput() || ArtView.IsValid() || Hud.bGameOver) return false;
  if (BoardActor->GetDioramaHotspotCount() <= 0) return false;
  FVector Origin = FVector::ZeroVector;
  FVector Direction = FVector::ZeroVector;
  if (!PC->DeprojectMousePositionToWorld(Origin, Direction) || FMath::IsNearlyZero(Direction.Z)) return false;
  const FS08DioramaClickResult ClickRes = BoardActor->TryClickDioramaHotspotRay(
      Origin, Direction, static_cast<double>(Elapsed), S08IconMotion::IsReducedMotion());
  if (ClickRes.bTriggered) {
    if (!bBench) {
      for (const FS08DioramaSfxEvent& Sfx : ClickRes.SfxEvents) {
        if (Sfx.DelayS <= 0.0f && !Sfx.BankId.IsEmpty()) {
          PlayBankSfx(Sfx.BankId, TEXT("SFX"), TEXT("diorama"), Sfx.GainMul);
        }
      }
    }
    FS08Trace::Write(FString::Printf(
        TEXT("DIORAMA click id=%s tap=%d combo=%d scale=%.2f lights=%d reduced=%d burst=%s"), *ClickRes.HotspotId,
        ClickRes.TapIndex, ClickRes.bCombo ? 1 : 0, ClickRes.BurstScale, ClickRes.LightPulses.Num(),
        ClickRes.bReducedMotion ? 1 : 0, *ClickRes.BurstSystem));
  }
  return ClickRes.bHit;
}

void AS08FlowGameMode::HandleClick() {
  auto* PC = GetWorld() ? GetWorld()->GetFirstPlayerController() : nullptr;
  if (!PC || !BoardActor) return;
  // Art Tuner M1: the free view owns the mouse (ArtViewTick: select / orbit / pan, no gameplay command)
  if (ArtView.IsValid()) return;

  // GD-036: no board input after the terminal state.
  if (Hud.bGameOver) return;

  // ART-004 T2.2: every real click is traced (src=os) with its hit result
  // before the unchanged handlers below act on it.
  if (PC->WasInputKeyJustPressed(EKeys::LeftMouseButton)) TraceOsClick(EKeys::LeftMouseButton);
  if (PC->WasInputKeyJustPressed(EKeys::RightMouseButton)) TraceOsClick(EKeys::RightMouseButton);

  // ---- MS-T-07: move selection (MS-S-01..03 and the draft MS-S-06..08) ----
  // The space is a ray to the board plane (decor and figures never pick it),
  // the click acts on the RELEASE over the same space (MS-R-34) and the
  // priority of MS-R-71 holds - FS09MoveInput decides, this picks and applies.
  // Outside a draft a click never sends a mutation (MS-R-01); the TASK-022
  // two-click quick move stays behind -S08LegacyQuickMove (MS-R-32).
  // MS-T-12: an own pending MOVE / PLACE head (MS-S-12) takes the same
  // release / MS-R-71 path; the other pending types keep the handlers below.
  if ((FS09MoveInput::RoutesMoveSelection(CommandUi.Mode, bLegacyQuickMove) ||
       FS09MoveInput::RoutesPendingBoard(CommandUi)) &&
      Flow.IsValid()) {
    FIntPoint Cell(-1, -1);
    FString HitFighterId;
    if (!ViewportHasFocus()) {
      // MS-E-104: focus lost (Alt+Tab) - the press and the hover drop; a
      // release away from the pressed space cancels in OnPointerReleased.
      if (BoardInput->MoveInput.bPressed || BoardInput->MoveInput.HoverCell.X >= 0) BoardInput->MoveInput.OnFocusLost();
      return;
    }
    const bool bLeftDown = PC->WasInputKeyJustPressed(EKeys::LeftMouseButton);
    const bool bLeftUp = PC->WasInputKeyJustReleased(EKeys::LeftMouseButton);
    const bool bRight = PC->WasInputKeyJustPressed(EKeys::RightMouseButton);
    if (!bLeftDown && !bLeftUp && !bRight) return; // the hover preview needs it from MS-T-09
    PickBoardUnderCursor(PC, Cell, HitFighterId);
    BoardInput->MoveInput.SetHover(Cell);
    // MS-S-05 / MS-S-09: nothing edits the pre-draft or the draft while a
    // command is in flight - but a click made then is answered with the
    // reason instead of vanishing (DE-014, UI-INP-011 p. 3).
    if (CommandUi.bCommandInFlight || Flow->IsManeuverInFlight()) {
      if (bLeftDown) BoardInput->MoveInput.OnPointerPressed(Cell, HitFighterId);
      if (bLeftUp) {
        const bool bStartedOffBoard = !BoardInput->MoveInput.bPressed ||
                                      (BoardInput->MoveInput.PressedCell.X < 0 &&
                                       BoardInput->MoveInput.PressedFighterId.IsEmpty());
        const FS09InputResult Gated =
            BoardInput->MoveInput.OnPointerReleasedGated(Cell, HitFighterId, FS09Reason::Make(TEXT("why.syncing")));
        if (bStartedOffBoard && !Gated.Toast.IsSet() && Cell.X < 0 && HitFighterId.IsEmpty() && !CursorOverHud() &&
            !HasModalInput() && TryHandleDioramaHotspotClick(PC)) {
          return;
        }
        if (Gated.Toast.IsSet()) {
          FS08Trace::Write(FString::Printf(TEXT("INPUT release src=os cell=%s gated=in-flight why=%s"),
                                           Cell.X >= 0 ? *MatchState.BoardModel.CellLabel(Cell.X, Cell.Y) : TEXT("none"),
                                           *Gated.Toast.Key.ToString()));
          NoteTurnBoardInput(Cell, HitFighterId, Gated);
          PlayBoardUiSound(Gated, HitFighterId);
          S08FxBoardInput(Gated, Cell, HitFighterId);  // VS-6: the CUE row of the release (FX-10 refusal)
        }
        ApplyMoveInput(Gated);
      }
      return;
    }
    if (bRight) {
      ApplyMoveInput(BoardInput->MoveInput.OnRightClick(CommandUi, Flow->GetAppliedSnapshot(), MatchState.BoardModel, MatchState.Fighters));
      return;
    }
    if (bLeftDown) BoardInput->MoveInput.OnPointerPressed(Cell, HitFighterId);
    if (bLeftUp) {
      const bool bWasPressed = BoardInput->MoveInput.bPressed;
      const bool bStartedOffBoard = !bWasPressed ||
                                    (BoardInput->MoveInput.PressedCell.X < 0 &&
                                     BoardInput->MoveInput.PressedFighterId.IsEmpty());
      const FS09InputResult Result =
          BoardInput->MoveInput.OnPointerReleased(Cell, HitFighterId, CommandUi, Flow->GetAppliedSnapshot(), MatchState.BoardModel, MatchState.Fighters);
      // 29-Map Interactive Diorama Hotspots: off-board release without a gameplay action triggers diorama props
      // (including during opponent's turn; never resets selection or emits UI-REJECT).
      const bool bGameplayHandled = Result.Toast.IsSet() || Result.bSelectionChanged || Result.bBeginManeuver ||
                                    Result.bConfirmManeuver || Result.bCloseDiscardBrowser || Result.bCloseInspector ||
                                    Result.IllegalCell.X >= 0 || !Result.ToastText.IsEmpty();
      if (bStartedOffBoard && !bGameplayHandled && Cell.X < 0 && HitFighterId.IsEmpty() && !CursorOverHud() &&
          !HasModalInput() && !ArtView.IsValid()) {
        if (TryHandleDioramaHotspotClick(PC)) return;
      }
      if (bWasPressed) {
        FS08Trace::Write(FString::Printf(TEXT("INPUT release src=os cell=%s fighter=%s handled=%d mode=%d"),
                                         Cell.X >= 0 ? *MatchState.BoardModel.CellLabel(Cell.X, Cell.Y) : TEXT("none"),
                                         HitFighterId.IsEmpty() ? TEXT("none") : *HitFighterId,
                                         Result.bHandled ? 1 : 0, static_cast<int32>(CommandUi.Mode)));
        NoteTurnBoardInput(Cell, HitFighterId, Result);
        PlayBoardUiSound(Result, HitFighterId);
        S08FxBoardInput(Result, Cell, HitFighterId);  // VS-6 FX-07 / FX-09 / FX-10: CUE-002 / 003 / 004
      }
      ApplyMoveInput(Result);
    }
    return;
  }
  if (PC->WasInputKeyJustPressed(EKeys::RightMouseButton)) {
    SelectedFighterId.Reset();
    ReachableCells.Reset();
    BoardActor->ClearSelection();
    return;
  }
  // Off-board diorama click support outside RoutesMoveSelection (e.g. opponent turn / combat window / preview).
  if (PC->WasInputKeyJustReleased(EKeys::LeftMouseButton) && ViewportHasFocus() && !CursorOverHud() &&
      !HasModalInput() && !ArtView.IsValid()) {
    FIntPoint OffCell(-1, -1);
    FString OffFighter;
    PickBoardUnderCursor(PC, OffCell, OffFighter);
    if (OffCell.X < 0 && OffFighter.IsEmpty() && TryHandleDioramaHotspotClick(PC)) {
      return;
    }
  }
  if (!PC->WasInputKeyJustPressed(EKeys::LeftMouseButton)) return;

  if (CommandUi.Mode == ES09CommandMode::DiscardDraft) {
    Toast = FString::Printf(TEXT("discard choice open: pick exactly %d cards (1-9 keys)"),
                            CommandUi.PendingDiscard.Count);
    ToastUntil = Elapsed + 3.0f;
    RefreshUi();
    return;
  }
  // ---- GD-034: attack draft clicks pick attacker (own) / target (enemy) ----
  if (CommandUi.Mode == ES09CommandMode::AttackDraft) {
    if (Flow.IsValid() && Flow->IsManeuverInFlight()) return;
    FHitResult Hit;
    if (!S08GmInternal::PickGameplayCursor(*PC, Hit)) return;
    if (AS08FighterActor* FighterActor = Cast<AS08FighterActor>(Hit.GetActor())) {
      const FS08BoardFighter& Fighter = FighterActor->GetFighter();
      FString Reason;
      const bool bOwn = Fighter.OwnerId == CommandUi.ViewerId;
      const bool bPicked = bOwn ? CommandUi.SelectAttacker(Fighter.Id, MatchState.BoardModel, MatchState.Fighters, Reason)
                                : CommandUi.SelectTarget(Fighter.Id, MatchState.BoardModel, MatchState.Fighters, Reason);
      if (bPicked) {
        Toast = FString::Printf(TEXT("attack draft: %s = %s"),
                                bOwn ? TEXT("attacker") : TEXT("target"), *Fighter.Label);
        if (bOwn) {
          // The offer follows links, ranged zones and the fighter's current attack range.
          FString Offer;
          for (const FString& TargetId :
               FS09CommandUi::LegalAttackTargets(MatchState.BoardModel, MatchState.Fighters, Fighter.Id)) {
            const FS08BoardFighter* Target = FindFighter(TargetId);
            if (!Target) continue;
            const bool bZone = FS09CommandUi::IsZoneOnlyTarget(MatchState.BoardModel, Fighter, *Target);
            const bool bAdjacent = MatchState.BoardModel.IsAdjacent(FIntPoint(Fighter.X, Fighter.Y), FIntPoint(Target->X, Target->Y));
            Offer += FString::Printf(TEXT("%s%s@%s(%s)"), Offer.IsEmpty() ? TEXT("") : TEXT(" "),
                                     *TargetId, *MatchState.BoardModel.CellLabel(Target->X, Target->Y),
                                     bAdjacent ? TEXT("adjacent") : bZone ? TEXT("zone") : TEXT("range"));
          }
          FS08Trace::Write(FString::Printf(TEXT("ATTACK draft attacker=%s type=%s at=%s legal=[%s]"),
                                           *Fighter.Id,
                                           FS09CommandUi::IsRangedAttacker(Fighter) ? TEXT("ranged")
                                                                                    : TEXT("melee"),
                                           *MatchState.BoardModel.CellLabel(Fighter.X, Fighter.Y), *Offer));
          Toast += FString::Printf(TEXT(" - targets: %s"), Offer.IsEmpty() ? TEXT("-") : *Offer);
        }
      } else {
        Toast = TEXT("attack pick rejected: ") + Reason;
      }
      ToastUntil = Elapsed + 3.0f;
      RefreshHud();
      if (bPicked && !bOwn) S08FxTargetConfirmed(Fighter.Id);  // VS-6 FX-09: CUE-003 + the pulse on the target
      if (bPicked) AfterAttackPick(ES09InputSource::Click); // DE-020 (SD-56): a complete draft goes at once
    }
    return;
  }
  if (CommandUi.Mode == ES09CommandMode::PendingChoice) {
    // GD-035: board clicks drive the pending draft - fighter picks for
    // MOVE/PLACE/TARGET_FIGHTER, cell picks for MOVE/PLACE/CHOOSE_SPACE.
    // Card/option types are hand-strip/panel driven.
    const FString& PendingType = CommandUi.PendingChoice.Type;
    const bool bTakesFighter = PendingType == TEXT("MOVE") ||
                               PendingType == TEXT("PLACE") ||
                               PendingType == TEXT("TARGET_FIGHTER");
    const bool bTakesCell = PendingType == TEXT("MOVE") || PendingType == TEXT("PLACE") ||
                            PendingType == TEXT("CHOOSE_SPACE");
    if (!bTakesFighter && !bTakesCell) {
      Toast = TEXT("pending choice: use the hand (1-9) and the panel keys");
      ToastUntil = Elapsed + 3.0f;
      RefreshUi();
      return;
    }
    FHitResult Hit;
    if (!S08GmInternal::PickGameplayCursor(*PC, Hit)) return;
    FString Reason;
    auto PickFighter = [&](const FS08BoardFighter& Picked) {
      if (CommandUi.SelectPendingFighter(Picked.Id, EffectiveSnapshot(), MatchState.Fighters, Reason)) {
        CommandUi.PendingCells = CommandUi.ComputePendingCells(EffectiveSnapshot(), MatchState.BoardModel,
                                                               MatchState.Fighters);
        BoardActor->SetSelectedFighter(CommandUi.PendingFighterId, CommandUi.PendingCells);
        Toast = FString::Printf(TEXT("pending: %s selected - click a highlighted space or Enter"), *Picked.Label);
        if (!bTakesCell) Toast = FString::Printf(TEXT("pending target: %s - Enter confirms"), *Picked.Label);
      } else {
        Toast = TEXT("pending pick rejected: ") + Reason;
        // 2026-10-15 playtest (720p, «Мимолётный взгляд»): a click on a fighter outside the choice said nothing on
        // screen (the Slate toast is debug-only) - the UMG toast names what to click
        UmHudToastReason(FS09Reason::Make(bTakesCell && !bTakesFighter ? TEXT("why.space.pick") : TEXT("why.target.pick")), 3.0f);
      }
      ToastUntil = Elapsed + 3.0f;
      RefreshUi();
      RefreshHud();  // 2026-10-15 playtest: the UMG panel's «Подтвердить» follows the pick in this frame
    };
    int32 CellX = -1, CellY = -1;
    bool bCellFromFighter = false;
    if (AS08FighterActor* FighterActor = Cast<AS08FighterActor>(Hit.GetActor())) {
      if (bTakesFighter) {
        PickFighter(FighterActor->GetFighter());
        return;
      }
      // 2026-10-21 playtest F5a («Беспокойные духи»): the figure's click capsule took the click before its space - a
      // choice of spaces (CHOOSE_SPACE) reads a figure as the space it stands on (the spaces of enemies are the point)
      CellX = FighterActor->GetFighter().X;
      CellY = FighterActor->GetFighter().Y;
      bCellFromFighter = true;
    }
    if (!bCellFromFighter && !BoardActor->WorldToCell(Hit.ImpactPoint, CellX, CellY)) return;
    if (!bTakesCell) {
      // 2026-10-21 playtest F5a: a TARGET_FIGHTER click on the plate under a target picks the fighter standing there
      if (const FS08BoardFighter* There = FS08BoardModel::FighterAt(MatchState.Fighters, CellX, CellY, FString())) {
        PickFighter(*There);
        return;
      }
      Toast = TEXT("this choice does not take a cell");
      ToastUntil = Elapsed + 3.0f;
      RefreshUi();
      return;
    }
    if (CommandUi.SelectPendingCell(CellX, CellY, EffectiveSnapshot(), MatchState.BoardModel, MatchState.Fighters,
                                    Reason)) {
      Toast = FString::Printf(TEXT("pending space %s set - Enter confirms"), *MatchState.BoardModel.CellLabel(CellX, CellY));
    } else {
      Toast = TEXT("pending cell rejected: ") + Reason;
      BoardActor->ShowIllegalCell(CellX, CellY);
      UmHudRefuseCell(CellX, CellY);  // VS-4 HB-40: badge-refuse + the why.* of the space as a UMG toast
      FS09Reason Why = CommandUi.PendingCellReason(CellX, CellY, MatchState.BoardModel, MatchState.Fighters);
      if (!Why.IsSet()) {
        // 2026-10-21 playtest F5a: CHOOSE_SPACE has no cell reason of its own - the UMG toast says what to click
        Why = FS09Reason::Make(CommandUi.PendingChoice.Stage == 2 ? TEXT("why.space.pick.adjacent") : TEXT("why.space.pick"));
      }
      UmHudToastReason(Why, 3.0f);
      IllegalUntil = Elapsed + 1.5f;
    }
    ToastUntil = Elapsed + 3.0f;
    RefreshUi();
    // 2026-10-15 playtest: the UMG choice panel kept «Подтвердить» disabled after the pick (refused why.space.pick) until
    // the next snapshot - the panel model is built in RefreshHud
    RefreshHud();
    return;
  }
  if (CommandUi.Mode == ES09CommandMode::CombatDefense ||
      CommandUi.Mode == ES09CommandMode::CombatResolve) {
    // Combat windows are card-driven: board clicks carry no command.
    Toast = TEXT("combat window: use the hand (1-9) and the panel keys");
    ToastUntil = Elapsed + 3.0f;
    RefreshUi();
    return;
  }

  // MS-R-01 / MS-R-32: the TASK-022 quick move below sends beginManeuver from
  // a click - only behind -S08LegacyQuickMove and never from a command mode
  // (the scheme picker falls here: it is driven by the hand and Enter).
  if (!FS09MoveInput::LegacyQuickMoveReachable(CommandUi.Mode, bLegacyQuickMove)) {
    if (CommandUi.Mode == ES09CommandMode::SchemeChoice) {
      Toast = TEXT("scheme choice: pick the card (1-9 or click) and press Enter; G/Esc cancels");
      ToastUntil = Elapsed + 3.0f;
      RefreshUi();
    }
    return;
  }

  FString Reason;
  if (Flow.IsValid() && !Flow->CanIssueGameplayCommand(Reason)) {
    Toast = TEXT("input blocked: ") + Reason;
    ToastUntil = Elapsed + 3.0f;
    RefreshUi();
    return;
  }

  FHitResult Hit;
  if (!S08GmInternal::PickGameplayCursor(*PC, Hit)) return;
  if (AS08FighterActor* FighterActor = Cast<AS08FighterActor>(Hit.GetActor())) {
    const FS08BoardFighter& Fighter = FighterActor->GetFighter();
    if (Fighter.OwnerId != Flow->GetUserId()) {
      Toast = FString::Printf(TEXT("%s is an ENEMY fighter - select one of your own"),
                              *Fighter.Label);
      ToastUntil = Elapsed + 3.0f;
    } else {
      SelectFighter(Fighter.Id);
      Toast = FString::Printf(TEXT("selected %s [%s] - highlighted spaces are legal destinations"),
                              *Fighter.Label, *Fighter.Id);
      ToastUntil = Elapsed + 3.0f;
    }
    RefreshUi();
    return;
  }
  int32 CellX, CellY;
  if (!BoardActor->WorldToCell(Hit.ImpactPoint, CellX, CellY)) {
    // Original maps: only a space circle is a cell (WorldToCell hit radius).
    Toast = MatchState.BoardModel.bHasTopology ? TEXT("click outside every space circle - ignored")
                                    : TEXT("click outside the board - ignored");
    ToastUntil = Elapsed + 3.0f;
    RefreshUi();
    return;
  }
  if (SelectedFighterId.IsEmpty()) {
    Toast = TEXT("select one of your fighters first");
    ToastUntil = Elapsed + 3.0f;
    RefreshUi();
    return;
  }
  const uint64 Key = FS08BoardModel::CellKey(CellX, CellY);
  if (!ReachableCells.Contains(Key)) {
    // Reason for the illegal destination (TASK-022 P2 requirement).
    const FS08Cell* Cell = MatchState.BoardModel.CellAt(CellX, CellY);
    const FS08BoardFighter* Mover = nullptr;
    for (const FS08BoardFighter& Entry : MatchState.Fighters) {
      if (Entry.Id == SelectedFighterId) Mover = &Entry;
    }
    if (Cell && !Cell->IsPassable()) {
      Toast = TEXT("cell is not passable (wall/obstacle/closed door)");
    } else if (FS08BoardModel::FighterAt(MatchState.Fighters, CellX, CellY, FString())) {
      Toast = TEXT("cell is occupied by another living fighter");
    } else if (Mover) {
      Toast = FString::Printf(
          TEXT("space %s exceeds %s movement %d or an enemy blocks the path"),
          *MatchState.BoardModel.CellLabel(CellX, CellY), *Mover->Label, FS08BoardModel::FighterMovement(*Mover));
    } else {
      Toast = TEXT("destination is illegal");
    }
    ToastUntil = Elapsed + 3.0f;
    BoardActor->ShowIllegalCell(CellX, CellY);
    UmHudRefuseCell(CellX, CellY);  // VS-4 HB-40
    IllegalUntil = Elapsed + 1.5f;
    RefreshUi();
    return;
  }
  TryManeuverTo(CellX, CellY);
}

bool AS08FlowGameMode::PickBoardUnderCursor(APlayerController* PC, FIntPoint& OutCell, FString& OutFighterId) const {
  if (!BoardInput) {
    OutCell = FIntPoint(-1, -1);
    OutFighterId.Reset();
    return false;
  }
  return BoardInput->PickBoardUnderCursor(PC, BoardActor, OutCell, OutFighterId);
}

bool AS08FlowGameMode::ViewportHasFocus() const {
  return BoardInput && BoardInput->ViewportHasFocus(GetWorld());
}

FS09InputView AS08FlowGameMode::MoveInputView() const {
  FS09InputView View;
  View.bDiscardBrowserOpen = bDiscardBrowserOpen;
  View.bInspectorOpen = bInspecting;
  if (const FS09PlayerPanel* Own = Hud.ViewerPanel()) {
    View.OwnDeckCount = FS09MoveInput::DeckCountForPrompt(Own->DeckCount, Flow.IsValid() && Flow->GetDecksSeq() > 0);
  }
  return View;
}

void AS08FlowGameMode::ApplyMoveInput(const FS09InputResult& Result) {
  if (!Result.bHandled) return;
  if (Result.bCloseDiscardBrowser) {
    bDiscardBrowserOpen = false;
    DiscardBrowserIndex = -1;
  }
  if (Result.bCloseInspector) {
    bInspecting = false;
    InspectedHandIndex = -1;
  }
  // VS-7 S4 SC-24: Esc with nothing to close opens PAUSE (rollback -S08SlateHud=pause: the old trace line)
  if (Result.bPauseUnavailable && !OpenUmPause(TEXT("esc"))) FS08Trace::Write(TEXT("INPUT esc pause.unavailable (no pause screen yet, MS-E-99)"));
  if (Result.Toast.IsSet()) ShowReason(Result.Toast, Result.ToastSeconds);
  if (BoardInput->MoveInput.bExhaustionOpen && Result.Toast.Key == FName(TEXT("ms.begin.exhaustion"))) {
    // AUD-P1-34: localize prompt buttons via UmText (EN fallback if string table absent in tests).
    const FString BeginLabel = UmText::Has(EUmTable::Ms, TEXT("ms.btn.begin.anyway"))
                                   ? UmText::Get(EUmTable::Ms, TEXT("ms.btn.begin.anyway")).ToString()
                                   : S08WhyText::En(FName(TEXT("ms.btn.begin.anyway")));
    const FString CancelLabel = UmText::Has(EUmTable::Ms, TEXT("ms.btn.cancel"))
                                    ? UmText::Get(EUmTable::Ms, TEXT("ms.btn.cancel")).ToString()
                                    : S08WhyText::En(FName(TEXT("ms.btn.cancel")));
    Toast += FString::Printf(TEXT(" — Enter: %s, Esc: %s"), *BeginLabel, *CancelLabel);
  }
  if (Result.IllegalCell.X >= 0 && BoardActor) {
    BoardActor->ShowIllegalCell(Result.IllegalCell.X, Result.IllegalCell.Y); // CUE-004 (B-13)
    UmHudRefuseCell(Result.IllegalCell.X, Result.IllegalCell.Y);  // VS-4 HB-40: badge-refuse over the space
    IllegalUntil = Elapsed + 1.5f;
  }
  if (Result.bBeginManeuver && Flow.IsValid()) {
    if (Flow->BeginManeuver()) {
      NoteActionChosen(TEXT("maneuver"));  // DE-023 (01 F-12): the slot is marked at the choice
      Toast = TEXT("begin maneuver sent (server draws 1 card)");
      ToastUntil = Elapsed + 3.0f;
    } else {
      ShowReason(FS09Reason::Make(*Flow->GameplayGateKey().ToString()), 3.0f); // MS-E-91
    }
  }
  if (!Result.Toast.IsSet() && !Result.ToastText.IsEmpty()) {
    Toast = Result.ToastText;
    ToastUntil = Elapsed + Result.ToastSeconds;
  }
  if (Result.bConfirmManeuver) SubmitConfirmedManeuver(Result.Command);
  // Until the panel (MS-T-11): what the keys did, in the toast line.
  if (!Result.Toast.IsSet() && Result.ToastText.IsEmpty()) {
    const TArray<FS09BoostCard> Offers = CommandUi.BoostOffers();
    if (BoardInput->MoveInput.bBoostPanelOpen && Offers.IsValidIndex(BoardInput->MoveInput.BoostCursor)) {
      Toast = FString::Printf(TEXT("boost: %s %s (Left/Right, Enter picks, B/Esc closes)"),
                              *Offers[BoardInput->MoveInput.BoostCursor].InstanceId, *Offers[BoardInput->MoveInput.BoostCursor].Label());
      ToastUntil = Elapsed + 4.0f;
    } else if (CommandUi.Mode == ES09CommandMode::None && CommandUi.PreDraft.bSet && Result.bSelectionChanged) {
      Toast = FString::Printf(TEXT("pre-draft: %s -> %s (Enter or M begins the maneuver)"), *CommandUi.PreDraft.FighterId,
                              *MatchState.BoardModel.CellLabel(CommandUi.PreDraft.X, CommandUi.PreDraft.Y));
      ToastUntil = Elapsed + 4.0f;
    }
  }
  if (Result.bSelectionChanged && BoardActor) {
    if (FS09MoveInput::RoutesPendingBoard(CommandUi)) {
      BoardActor->SetSelectedFighter(CommandUi.PendingFighterId, CommandUi.PendingCells); // MS-S-12
    } else {
      BoardActor->SetSelectedFighter(CommandUi.SelectedFighterId, CommandUi.ReachableCells);
    }
  }
  RefreshHud();
}

void AS08FlowGameMode::SubmitConfirmedManeuver(const FS09ManeuverCommand& Command) {
  if (!Flow.IsValid()) return;
  FS08Trace::Write(FString::Printf(TEXT("MANEUVER-CONFIRM moves=%d boost=%s"), Command.Moves.Num(),
                                   Command.BoostCardId.IsEmpty() ? TEXT("none") : TEXT("card")));
  if (S09FirstConfirmSeq < 0) S09FirstConfirmSeq = Flow->GetAppliedSnapshot().SequenceNumber;
  if (Flow->SubmitManeuver(Command.ManeuverId, Command.Moves, Command.BoostCardId)) {
    NextCommandAt = Elapsed + 1.2f;
  } else {
    ShowReason(FS09Reason::Make(*Flow->GameplayGateKey().ToString()), 3.0f); // MS-E-91: the draft stays
  }
}

void AS08FlowGameMode::TryManeuverTo(int32 CellX, int32 CellY) {
  if (!Flow.IsValid()) return;
  const FString PendingId = FS08Contracts::PendingManeuverId(Flow->GetAppliedSnapshot());
  if (PendingId.IsEmpty()) {
    ManeuverTargetX = CellX;       // remembered for the submit leg
    ManeuverTargetY = CellY;
    // P1 regression: a blocked begin (stream not ready/recovery lock) must
    // not leave the await flag armed - the submit leg would never fire.
    bAwaitManeuverFinish = Flow->BeginManeuver();
    if (bAwaitManeuverFinish) NoteActionChosen(TEXT("maneuver"));  // DE-023 (01 F-12)
    if (!bAwaitManeuverFinish) {
      ManeuverTargetX = ManeuverTargetY = -1;
      Toast = TEXT("maneuver blocked - see trace; the state stream is not ready yet");
      ToastUntil = Elapsed + 3.0f;
      RefreshHud();
    }
    return;
  }
  FinishPendingManeuver(CellX, CellY);
}

void AS08FlowGameMode::FinishPendingManeuver(int32 CellX, int32 CellY) {
  if (!Flow.IsValid() || SelectedFighterId.IsEmpty()) return;
  const FString PendingId = FS08Contracts::PendingManeuverId(Flow->GetAppliedSnapshot());
  if (PendingId.IsEmpty()) return;
  const FS08BoardFighter* Mover = nullptr;
  for (const FS08BoardFighter& Entry : MatchState.Fighters) {
    if (Entry.Id == SelectedFighterId) Mover = &Entry;
  }
  if (!Mover) return;
  TArray<FS08ManeuverMove> Moves;
  FS08ManeuverMove Move;
  Move.FighterId = Mover->Id;
  // Each entry is one legal movement step from the previous cell. The path omits the starting cell.
  if (!FS08BoardModel::BuildManeuverPath(MatchState.BoardModel, MatchState.Fighters, Mover->Id, FS08BoardModel::FighterMovement(*Mover),
                                         CellX, CellY, Move.Path) ||
      Move.Path.IsEmpty()) {
    FS08Trace::Write(FString::Printf(TEXT("MANEUVER path to (%d,%d) not buildable"), CellX, CellY));
    return;
  }
  Moves.Add(Move);
  if (!Flow->SubmitManeuver(PendingId, Moves)) {
    bAwaitManeuverFinish = false;
    Toast = TEXT("maneuver not sent - command gate blocked it (see trace)");
    ToastUntil = Elapsed + 3.0f;
    RefreshHud();
  }
}

void AS08FlowGameMode::BeginManeuverCommand() {
  if (!Flow.IsValid()) return;
  FString Reason;
  FS09Reason Key;
  if (!CommandUi.CanBeginManeuver(Flow->GetAppliedSnapshot(), Reason, Key)) {
    // B-03: M inside a draft says how to go on (Enter confirms), not "blocked".
    ShowReason(Key.Key == FName(TEXT("why.draft.open")) ? FS09Reason::Make(TEXT("ms.begin.already")) : Key, 3.0f);
    RefreshHud();
    return;
  }
  if (Flow->BeginManeuver()) {
    NoteActionChosen(TEXT("maneuver"));  // DE-023 (01 F-12): the slot is marked at the choice
    Toast = TEXT("begin maneuver sent (server draws 1 card)");
    ToastUntil = Elapsed + 3.0f;
  } else {
    ShowReason(FS09Reason::Make(*Flow->GameplayGateKey().ToString()), 3.0f); // MS-E-91: why.syncing
  }
  RefreshHud();
}

void AS08FlowGameMode::ShowReason(const FS09Reason& Reason, float Seconds) {
  // A refusal never stays silent: no key (e.g. an open gate) reads as syncing.
  const FS09Reason Shown = Reason.IsSet() ? Reason : FS09Reason::Make(TEXT("why.syncing"));
  Toast = Shown.Text();
  ToastUntil = Elapsed + Seconds;
  // MS-AT-18: the toast by key - the trace proves no grid coordinates leak.
  FS08Trace::Write(FString::Printf(TEXT("TOAST why=%s text=\"%s\""), *Shown.Key.ToString(), *Toast));
  TracedToast = Toast;
  UmHudToastReason(Shown, Seconds);  // VS-4 HB-40: the UMG toast (UUmToastStack)
  RefreshUi();
}

void AS08FlowGameMode::NoteTurnBoardInput(const FIntPoint& Cell, const FString& FighterId,
                                          const FS09InputResult& Result) {
  // DE-015: only a release that answered counts (a plate-only click on a
  // fighter outside the action time is not a turn input).
  if (!TurnInputWatch.IsOpen() || !Result.bHandled) return;
  const FString Id = !FighterId.IsEmpty() ? FighterId
                     : Cell.X >= 0       ? MatchState.BoardModel.CellLabel(Cell.X, Cell.Y)
                                         : FString();
  const FString Line = TurnInputWatch.NoteInput(TEXT("board"), Id, !Result.Toast.IsSet(), Result.Toast, GFrameCounter);
  if (!Line.IsEmpty()) FS08Trace::Write(Line);
}

void AS08FlowGameMode::HandleRejection(const FS08Rejection& Rejection) {
#if !UE_BUILD_SHIPPING
  NoteTourneyRejection(FString::Printf(TEXT("MS_REJECT(%s)"), FS08Rejection::OpName(Rejection.Op)),
                       Rejection.RuleCode + TEXT(": ") + Rejection.Message);
#endif
  // Every argument filled from the draft model (no "?" placeholder).
  const FS09Reason Reason = CommandUi.RejectionReason(Rejection, MatchState.BoardModel, MatchState.Fighters);
  const bool bCell = Rejection.Cell.X >= 0 && Rejection.Cell.Y >= 0;
  CommandUi.LastReason = Reason;
  // 03 MS-R-21: the banner 4 s (or until the next input); the draft itself
  // follows the refetched snapshot (class И keeps it, С rebuilds or closes).
  ShowReason(Reason, 4.0f);
  if (bCell && BoardActor && Reason.Key.ToString().StartsWith(TEXT("why.cell."))) {
    BoardActor->ShowIllegalCell(Rejection.Cell.X, Rejection.Cell.Y);
    UmHudRefuseCell(Rejection.Cell.X, Rejection.Cell.Y);  // VS-4 HB-40
    IllegalUntil = Elapsed + 1.5f;
  }
  RefreshHud();
}

void AS08FlowGameMode::ConfirmDraft() {
  if (!Flow.IsValid()) return;
  if (CommandUi.Mode == ES09CommandMode::ManeuverDraft) {
    FS09ManeuverCommand Command;
    FString Reason;
    if (!CommandUi.ConfirmManeuver(Flow->GetAppliedSnapshot(), MatchState.BoardModel, MatchState.Fighters, Command,
                                   Reason)) {
      if (CommandUi.LastReason.IsSet()) {
        ShowReason(CommandUi.LastReason, 3.0f); // MS-R-16: NeedBoost / Conflict by key
      } else {
        Toast = TEXT("confirm rejected: ") + Reason;
        ToastUntil = Elapsed + 3.0f;
      }
      RefreshHud();
      return;
    }
    SubmitConfirmedManeuver(Command);
    RefreshHud();
    return;
  }
  if (CommandUi.Mode == ES09CommandMode::DiscardDraft) {
    FS09DiscardCommand Command;
    FString Reason;
    if (!CommandUi.ConfirmDiscard(Flow->GetAppliedSnapshot(), Command, Reason)) {
      Toast = TEXT("discard rejected: ") + Reason;
      ToastUntil = Elapsed + 3.0f;
      RefreshHud();
      return;
    }
    FS08Trace::Write(FString::Printf(TEXT("DISCARD-CONFIRM pending=%s count=%d ids=%s"),
                                     *Command.PendingId, Command.CardInstanceIds.Num(),
                                     *FString::Join(Command.CardInstanceIds, TEXT(","))));
    if (Flow->DiscardToLimit(Command.PendingId, Command.CardInstanceIds)) {
      NextCommandAt = Elapsed + 1.2f;
    } else {
      Toast = TEXT("discard not sent - command gate blocked it (see trace)");
    }
    RefreshHud();
    return;
  }
}

void AS08FlowGameMode::CancelDraft() {
  if (CommandUi.Mode == ES09CommandMode::AttackDraft) {
    // Local-only close; nothing was sent to the server.
    CommandUi.CloseAttackAbilityPrompt();
    CommandUi.Mode = ES09CommandMode::None;
    CommandUi.AttackAttackerId.Reset();
    CommandUi.AttackTargetId.Reset();
    CommandUi.AttackCardId.Reset();
    Toast = TEXT("attack draft closed (nothing was sent)");
    ToastUntil = Elapsed + 3.0f;
    FS08Trace::Write(TEXT("ATTACK-DRAFT-CANCEL local"));
    RefreshHud();
    return;
  }
  if (CommandUi.Mode != ES09CommandMode::ManeuverDraft) return;
  CommandUi.CancelDraft();
  if (BoardActor) BoardActor->SetSelectedFighter(FString(), TSet<uint64>());
  Toast = TEXT("draft cleared locally - the server draw stays committed; re-click cells to resume");
  ToastUntil = Elapsed + 4.0f;
  FS08Trace::Write(TEXT("DRAFT-CANCEL local (pending stays, no second begin)"));
  RefreshHud();
}

void AS08FlowGameMode::EndTurnCommand() {
  if (!Flow.IsValid()) return;
  // DE-015 (W-22, SD-44): the END TURN button and the E key give ONE answer -
  // before both actions CUE-004 with why.actions.remaining {n} (server
  // ACTIONS_REMAINING), an open draft / pending choice / combat window / a
  // phase the network guard refuses (an 'Invalid phase' rejection burned 8
  // sends in the S09 11:47 run) by its key - and nothing is sent. After the
  // second action the server ends the turn itself; there is no pass.
  FS09Reason Why = HudBusyReason();
  if (!Why.IsSet()) Why = CommandUi.EndTurnReason(EffectiveSnapshot());
  if (Why.IsSet()) {
    FS08Trace::Write(TEXT("ENDTURN refused why=") + Why.Key.ToString());
    ShowReason(Why, 3.0f); // CUE-004
    RefreshHud();
    return;
  }
  if (Flow->EndTurn()) {
    FS08Trace::Write(TEXT("ENDTURN sent"));
    Toast = TEXT("end turn sent");
    ToastUntil = Elapsed + 3.0f;
  } else {
    ShowReason(FS09Reason::Make(*Flow->GameplayGateKey().ToString()), 3.0f); // the transport gate: why.syncing
  }
  RefreshHud();
}

void AS08FlowGameMode::DeclinePendingChoiceCommand() {
  if (!Flow.IsValid()) return;
  if (CommandUi.Mode != ES09CommandMode::PendingChoice) {
    Toast = TEXT("no optional choice to decline");
    ToastUntil = Elapsed + 3.0f;
    RefreshHud();
    return;
  }
  FS09PendingChoiceCommand Command;
  FString Reason;
  if (!CommandUi.ConfirmPendingChoice(EffectiveSnapshot(), true, Command, Reason)) {
    // Toast is UI-only: without this line a rejected auto-decline is invisible
    // in the published trace (the S09 demo gate then fails on a missing
    // PEND-DECLINE line with no diagnostic).
    FS08Trace::Write(TEXT("PEND-DECLINE rejected: ") + Reason);
    Toast = TEXT("decline rejected: ") + Reason;
    ToastUntil = Elapsed + 3.0f;
    RefreshHud();
    return;
  }
  if (Flow->DeclinePendingEffect(Command.EffectId)) {
    FS08Trace::Write(FString::Printf(TEXT("PEND-DECLINE sent type=%s"),
                                     *CommandUi.PendingChoice.Type));
    AudioOnPendingAnswered(CommandUi.PendingChoice.Id, FString(), false);  // AU-S5
    Toast = FString::Printf(TEXT("%s declined"), *CommandUi.PendingChoice.Type);
  } else {
    Toast = TEXT("decline not sent - command gate blocked it (see trace)");
  }
  ToastUntil = Elapsed + 3.0f;
  RefreshHud();
}

void AS08FlowGameMode::StayPendingInPlaceCommand() {
  // MS-T-12 (ms.btn.stay): the own space as the MOVE target, sent at once.
  if (!Flow.IsValid()) return;
  FS09Reason Why;
  if (!CommandUi.StayPendingInPlace(MatchState.BoardModel, MatchState.Fighters, Why)) {
    ShowReason(Why, 3.0f);
    RefreshHud();
    return;
  }
  FS08Trace::Write(FString::Printf(TEXT("MS-PENDING stay id=%s fighter=%s space=%s"), *CommandUi.PendingChoice.Id,
                                   *CommandUi.PendingFighterId,
                                   *MatchState.BoardModel.CellLabel(CommandUi.PendingCellX, CommandUi.PendingCellY)));
  if (BoardActor) BoardActor->SetSelectedFighter(CommandUi.PendingFighterId, CommandUi.PendingCells);
  ConfirmCombat();
}

// ---- DE-020 (W-11; SD-10, SD-16, SD-19, SD-28, SD-56): serving the deferred choices -------------------------

void AS08FlowGameMode::FeedPendingPresentation(const FS08Snapshot& Snapshot) {
  // (1) SD-10 / SD-16, 01 F-11: the server skipped an effect without legal targets (DE-016, 04 §4.3.1) - every
  // new note is explained: toast why.effect.no.targets + CUE-004, for both seats. Entry / reconnect primes the
  // feed silently (Consume).
  for (const FS09SkippedEffectNote& Note : SkippedEffects.Consume(Snapshot)) {
    const FS09Reason Why = Note.Why();
    FS08Trace::Write(FString::Printf(TEXT("MS-SKIP n=%d seq=%d kind=%s reason=%s own=%d why=%s"), Note.N, Note.Seq,
                                     Note.Kind.IsEmpty() ? TEXT("-") : *Note.Kind,
                                     Note.Reason.IsEmpty() ? TEXT("-") : *Note.Reason,
                                     Note.PlayerId == CommandUi.ViewerId ? 1 : 0, *Why.Key.ToString()));
    ShowReason(Why, 4.0f); // CUE-004
    AudioOnSkippedEffect();  // AU-S5: FX-NO-TARGET
  }
  // (1b) 2026-10-21 playtest F5c: an area effect resolved out of combat (CHOOSE_SPACE stage 2) - the pulse on both
  // spaces, the effect sound and the journal line, for both seats (entry / reconnect primes silently)
  FS09LastEffect Area;
  if (LastEffects.Consume(Snapshot, Area)) {
    if (BoardActor) {
      for (const FIntPoint& C : Area.Cells) BoardActor->PlayConfirmPulse(C.X, C.Y, true);
    }
    if (Area.Kind == TEXT("ZONE_LEAVE_DAMAGE")) {
      PlayBankSfx(TEXT("CMB-LUNGE-ARROW"), TEXT("SFX"), TEXT("zone-leave-damage"));
      OfferVoLine(TEXT("ABILITY"), HeroKeyOfOwner(Area.PlayerId));
    } else {
      PlayBankSfx(TEXT("FX-SPIRITS"), TEXT("SFX"), TEXT("spirits"));
    }
    FS08Trace::Write(FString::Printf(TEXT("MS-AREA n=%d seq=%d kind=%s cells=%d targets=%d damage=%d defeated=%d own=%d"), Area.N,
                                     Area.Seq, Area.Kind.IsEmpty() ? TEXT("-") : *Area.Kind, Area.Cells.Num(), Area.Targets.Num(),
                                     Area.Damage, Area.Defeated.Num(), Area.PlayerId == CommandUi.ViewerId ? 1 : 0));
    UmHudLogEffect(Area);
  }
  // (2) SD-19 / SD-28: one presentation per open of an own head; a compact / toast open pre-selects the variant
  // answered last time where it is still legal (nothing is sent).
  if (CommandUi.Mode == ES09CommandMode::PendingChoice && CommandUi.bHasPendingChoice) {
    if (PendingPresenter.Observe(CommandUi.PendingChoice, Snapshot.TurnCount)) {
      AudioOnPendingOpen(CommandUi.PendingChoice.Id);  // AU-S5: Medusa's gaze head
      FString Line = PendingPresenter.TraceLine() + TEXT(" type=") + CommandUi.PendingChoice.Type;
      if (PendingPresenter.Present != ES09PendingPresent::Modal) {
        if (const FS09PendingVariant* Last = PendingPresenter.Remembered()) {
          FString Applied;
          S09ApplyPendingVariant(CommandUi, *Last, Snapshot, MatchState.BoardModel, MatchState.Fighters, Applied);
          Line += FString::Printf(TEXT(" remembered=%s applied=%s"), *Last->Describe().Replace(TEXT(" "), TEXT(",")),
                                  Applied.IsEmpty() ? TEXT("none") : *Applied.Replace(TEXT(" "), TEXT(",")));
          if (BoardActor && !CommandUi.PendingFighterId.IsEmpty()) {
            BoardActor->SetSelectedFighter(CommandUi.PendingFighterId, CommandUi.PendingCells);
          }
        }
      }
      FS08Trace::Write(Line);
    }
    // D-DE-11: never a silent wait - an own head with nothing to pick is named (after DE-016 the server does not
    // open such heads, so this line is the signal of a server gap).
    if (S09PendingHasNoTargets(CommandUi, Snapshot, MatchState.BoardModel, MatchState.Fighters) &&
        PendingNoTargetsTraceKey != CommandUi.PendingChoice.Id) {
      PendingNoTargetsTraceKey = CommandUi.PendingChoice.Id;
      FS08Trace::Write(FString::Printf(TEXT("MS-REJECT pending.no.targets id=%s type=%s why=why.effect.no.targets"),
                                       *CommandUi.PendingChoice.Id, *CommandUi.PendingChoice.Type));
    }
  } else if (PendingPresenter.IsOpen()) {
    PendingPresenter.Clear();
  }
}

void AS08FlowGameMode::TogglePendingCollapseCommand() {
  if (CommandUi.Mode != ES09CommandMode::PendingChoice || !PendingPresenter.IsOpen()) return;
  const ES09PendingPresent Before = PendingPresenter.Present;
  if (!PendingPresenter.Toggle()) return;
  FS08Trace::Write(FString::Printf(TEXT("MS-PENDING %s id=%s present=%s"),
                                   PendingPresenter.bCollapsed                         ? TEXT("collapse")
                                   : Before == ES09PendingPresent::Toast ? TEXT("details")
                                                                                       : TEXT("expand"),
                                   *PendingPresenter.HeadId, S09PendingPresentName(PendingPresenter.Present)));
  RefreshHud();
}

void AS08FlowGameMode::ReturnToLobbyCommand() {
  if (!Flow.IsValid()) return;
  if (bS09LobbyReturnSent) {
    Toast = TEXT("lobby return already sent");
    ToastUntil = Elapsed + 3.0f;
    return;
  }
  bS09LobbyReturnSent = true;
  // leaveGame on a FINISHED row no longer aborts (saveState marks the Game
  // FINISHED at GAME_OVER); the local stage flips to Lobby on the reply.
  FS08Trace::Write(TEXT("RESULT lobby-return sent (leaveGame)"));
  Flow->LeaveRoom();
  Toast = TEXT("returning to the lobby");
  ToastUntil = Elapsed + 3.0f;
  RefreshHud();
}
