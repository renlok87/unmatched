// MS-T-08: the move plates of the game mode (docs/game-design/move-selection 04 §6.1, §6.4) - the board's view provider
// (the CommandUi draft as plates), the tick that re-draws them after a draft operation, and the -BenchMoveDraft scene.
#include "S08FlowGameMode.h"

#include "S08BoardActor.h"
#include "S08MoveHighlight.h"
#include "S08TraceLog.h"
#include "../S09/S09MoveDraftView.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"

bool AS08FlowGameMode::BuildMoveDraftViewFor(const FString& FighterId, const TSet<uint64>& Reachable,
                                             FS08MoveDraftView& OutView) {
  const bool bDraft = CommandUi.Mode == ES09CommandMode::ManeuverDraft;
  // MS-S-02 / MS-S-03: the inspection of an own fighter and the pre-draft target before the draw
  const bool bInspect = CommandUi.Mode == ES09CommandMode::None &&
                        ((!CommandUi.SelectedFighterId.IsEmpty() && FighterId == CommandUi.SelectedFighterId) ||
                         CommandUi.PreDraft.bSet);
  // MS-S-12: a pending MOVE / PLACE head of this viewer (V-11 / V-12)
  const bool bPending = CommandUi.Mode == ES09CommandMode::PendingChoice && CommandUi.bHasPendingChoice &&
                        (CommandUi.PendingChoice.Type == TEXT("MOVE") || CommandUi.PendingChoice.Type == TEXT("PLACE") ||
                         CommandUi.PendingChoice.Type == TEXT("TARGET_FIGHTER") ||
                         CommandUi.PendingChoice.Type == TEXT("CHOOSE_SPACE"));  // 2026-10-15: target / space rings
  // MS-T-17: the last move V-14 / V-15 joins every view while MS-P-03 holds it
  const FS08MoveDraftInput::FLastMove Last = LastMovePlateInput();
  // Tactical hover: when hovering a living enemy outside active maneuver/pending draft, show their attack threat range.
  TArray<FIntPoint> EnemyThreat;
  if (!bBench && !bDraft && !bPending && !ArtHud.HoveredFighterId.IsEmpty()) {
    const FString ViewerId = ViewerIdNow();
    if (const FS08BoardFighter* Hovered = FindFighter(ArtHud.HoveredFighterId)) {
      if (Hovered->IsAlive() && !ViewerId.IsEmpty() && Hovered->OwnerId != ViewerId) {
        EnemyThreat = S08MoveHighlight::ComputeThreatSpaces(MatchState.BoardModel, *Hovered);
      }
    }
  }
  if (!bDraft && !bInspect && !bPending) {
    if (!Last.IsSet() && EnemyThreat.Num() == 0) return false;
    // MS-S-00 (observation) or a plain selection: the last move plus the reachable set as ViewFromReachable draws it
    FS08MoveDraftInput Input;
    Input.ViewerId = CommandUi.ViewerId;
    if (!FighterId.IsEmpty()) {
      Input.SelectedFighterId = FighterId;
      for (const FS08BoardFighter& F : MatchState.Fighters) {
        if (F.Id == FighterId) Input.SelectedStart = FIntPoint(F.X, F.Y);
      }
      for (const uint64 Key : Reachable) {
        Input.BaseTier.Add(FIntPoint(static_cast<int32>(Key >> 32), static_cast<int32>(Key & 0xFFFFFFFF)));
      }
    }
    Input.ThreatSpaces = MoveTemp(EnemyThreat);
    Input.LastMove = Last;
    Input.Hover = BoardInput->MoveHoverCell;
    Input.bLeaderPips = BoardActor && BoardActor->DrawsLeaderPips();
    Input.Source = bBenchMoveDraft ? TEXT("bench") : (Input.ThreatSpaces.Num() > 0 && !Last.IsSet() ? TEXT("threat") : TEXT("last"));
    OutView = S08MoveHighlight::BuildDraftView(MatchState.BoardModel, MatchState.Fighters, Input);
    return true;
  }
  FS08MoveDraftInput Input = S09MoveDraftView::BuildInput(CommandUi, MatchState.BoardModel, MatchState.Fighters);
  if (bPending && CommandUi.PendingChoice.Type == TEXT("TARGET_FIGHTER")) {
    FS08Trace::Write(FString::Printf(TEXT("MS-HL target view candidates=%d cells=%d picked=%s"), Input.CandidateFighterIds.Num(),
                                     Input.PendingCells.Num(), CommandUi.PendingFighterId.IsEmpty() ? TEXT("-") : *CommandUi.PendingFighterId));
  }
  if (EnemyThreat.Num() > 0) Input.ThreatSpaces = MoveTemp(EnemyThreat);
  Input.LastMove = Last;
  Input.Hover = BoardInput->MoveHoverCell;
  Input.bLeaderPips = BoardActor && BoardActor->DrawsLeaderPips();
  if (bBenchMoveDraft) Input.Source = TEXT("bench");
  OutView = S08MoveHighlight::BuildDraftView(MatchState.BoardModel, MatchState.Fighters, Input);
  // Live hover path preview: before clicking a reachable destination, trace the exact shortest path arrow.
  const FIntPoint HoverCell = BoardInput->MoveHoverCell;
  if (!bBench && !bBenchMoveDraft && HoverCell.X >= 0 && HoverCell.Y >= 0) {
    FString PreviewMoverId;
    FIntPoint PreviewStart(-1, -1);
    int32 PreviewMaxSteps = 0;
    FS08ReachOptions PreviewOpts;
    bool bHoverReachable = false;
    if (bDraft && !CommandUi.SelectedFighterId.IsEmpty() && CommandUi.SelectedTiers.bValid &&
        CommandUi.SelectedTiers.FighterId == CommandUi.SelectedFighterId) {
      PreviewMoverId = CommandUi.SelectedFighterId;
      PreviewStart = CommandUi.SelectedTiers.Start;
      PreviewMaxSteps = FMath::Max(CommandUi.SelectedTiers.BaseSteps, CommandUi.SelectedTiers.BoostSteps);
      bHoverReachable = HoverCell != PreviewStart &&
                        (CommandUi.SelectedTiers.BaseTier.Contains(HoverCell) ||
                         CommandUi.SelectedTiers.BoostTier.Contains(HoverCell));
    } else if (bPending && CommandUi.PendingChoice.Type == TEXT("MOVE") && !CommandUi.PendingFighterId.IsEmpty()) {
      PreviewMoverId = CommandUi.PendingFighterId;
      if (const FS08BoardFighter* Mover = FindFighter(PreviewMoverId)) PreviewStart = FIntPoint(Mover->X, Mover->Y);
      PreviewMaxSteps = CommandUi.PendingChoice.bHasValue ? CommandUi.PendingChoice.Value : 1;
      PreviewOpts.bPassThroughEnemies = CommandUi.PendingChoice.bCanPassThroughEnemies;
      PreviewOpts.bPassThroughEnemySidekicks = CommandUi.PendingChoice.bCanPassThroughEnemySidekicks;
      bHoverReachable = HoverCell != PreviewStart &&
                        CommandUi.PendingCells.Contains(FS08BoardModel::CellKey(HoverCell.X, HoverCell.Y));
    }
    if (bHoverReachable && PreviewStart.X >= 0 && PreviewMaxSteps > 0) {
      const bool bAlreadyDrafted = Input.Moves.ContainsByPredicate([&](const FS08MoveDraftInput::FMove& M) {
        return M.FighterId == PreviewMoverId && M.Dest == HoverCell;
      });
      if (!bAlreadyDrafted) {
        const FS08ReachMap Reach = FS08BoardModel::ComputeReachMap(MatchState.BoardModel, MatchState.Fighters,
                                                                   PreviewMoverId, PreviewMaxSteps, PreviewOpts);
        TArray<FIntPoint> StepPath;
        if (FS08BoardModel::BuildCanonicalPath(MatchState.BoardModel, MatchState.Fighters, Reach, HoverCell, StepPath) &&
            StepPath.Num() > 0) {
          FS08LastPathView Preview;
          Preview.Cells.Add(PreviewStart);
          Preview.Cells.Append(StepPath);
          Preview.bPlace = false;
          Preview.Color = ES08PlateColor::TeamP1;
          OutView.LastPaths.Add(MoveTemp(Preview));
          OutView.Revision = S08MoveHighlight::ViewHash(OutView);
        }
      }
    }
  }
  return true;
}

void AS08FlowGameMode::SyncMovePlates() {
  // 2026-10-15 playtest: the targets of an open TARGET_FIGHTER choice (all legal ones, then the picked one) wear the
  // combat target ring - the choice ring under a figure did not read next to the team ring
  if (BoardActor) {
    TArray<FString> Targets;
    if (CommandUi.Mode == ES09CommandMode::PendingChoice && CommandUi.bHasPendingChoice &&
        CommandUi.PendingChoice.Type == TEXT("TARGET_FIGHTER")) {
      if (!CommandUi.PendingFighterId.IsEmpty()) {
        Targets.Add(CommandUi.PendingFighterId);
      } else {
        CommandUi.PendingLegalFighters(MatchState.Fighters, Targets);
      }
    }
    BoardActor->SetPendingTargets(Targets);
  }
  // 2026-10-15 playtest: the default look is the choice layer (no -S08MovePlates) - a pending target head refreshed
  // nothing there, its rings never showed
  if (!BoardActor || !(BoardActor->UsesMovePlates() || BoardActor->UsesChoiceLayer())) return;
  // what the view depends on besides the selection (whose change already calls SetSelectedFighter)
  uint32 Key = HashCombineFast(GetTypeHash(CommandUi.DraftRevision), static_cast<uint32>(CommandUi.Mode));
  Key = HashCombineFast(Key, (CommandUi.bCommandInFlight ? 1u : 0u) | (CommandUi.PreDraft.bSet ? 2u : 0u) |
                                 (CommandUi.bHasPendingChoice ? 4u : 0u));
  Key = HashCombineFast(Key, GetTypeHash(FIntPoint(CommandUi.PreDraft.X, CommandUi.PreDraft.Y)));
  Key = HashCombineFast(Key, GetTypeHash(CommandUi.PreDraft.FighterId));
  Key = HashCombineFast(Key, GetTypeHash(CommandUi.SelectedFighterId));
  Key = HashCombineFast(Key, GetTypeHash(CommandUi.PendingCells.Num()));
  // MS-T-12: the pending fighter and target (V-04 + path of a picked MOVE / PLACE target)
  Key = HashCombineFast(Key, GetTypeHash(CommandUi.PendingFighterId));
  Key = HashCombineFast(Key, GetTypeHash(CommandUi.bPendingCellSet ? FIntPoint(CommandUi.PendingCellX, CommandUi.PendingCellY)
                                                                   : FIntPoint(-1, -1)));
  Key = HashCombineFast(Key, GetTypeHash(BoardInput->MoveHoverCell));
  Key = HashCombineFast(Key, GetTypeHash(ArtHud.HoveredFighterId));
  // MS-T-17: the last move enters, shows and goes out without a draft operation
  Key = HashCombineFast(Key, LastMoveTracker.GetRevision());
  Key = HashCombineFast(Key, MatchPresentation->OldPathFade.GetRevision());  // VC C3 FX-14: the replaced path's fade starts / ends
  if (Key == BoardInput->MovePlatesKey) return;
  BoardInput->MovePlatesKey = Key;
  BoardActor->RefreshMoveDraftView();
}

bool AS08FlowGameMode::ApplyBenchMoveDraft(const FS08Snapshot& Snapshot, const FString& Path, FString& OutError) {
  FString Text;
  if (!FFileHelper::LoadFileToString(Text, *Path)) {
    OutError = FString::Printf(TEXT("cannot read %s"), *Path);
    return false;
  }
  S09MoveDraftBench::FFixture Fixture;
  TArray<FString> Errors;
  if (!S09MoveDraftBench::Parse(Text, FPaths::GetCleanFilename(Path), Fixture, Errors)) {
    OutError = FString::Join(Errors, TEXT(" | "));
    return false;
  }
  const S09MoveDraftBench::FApplyResult Result =
      S09MoveDraftBench::Apply(Fixture, Snapshot, MatchState.BoardModel, MatchState.Fighters, BenchViewerId, CommandUi);
  if (!Result.MismatchId.IsEmpty()) {
    FS08Trace::Write(FString::Printf(TEXT("MS-BENCH mismatch id=%s file=%s (%s)"), *Result.MismatchId, *Fixture.File,
                                     *Result.Error));
  }
  if (!Result.bOk) {
    OutError = Result.Error;
    return false;
  }
  bBenchMoveDraft = true;
  BoardInput->MoveHoverCell = Result.Hover;
  FS08Trace::Write(Result.Summary);
  // MS-T-17 (MS-AT-30 scenes 3 and 5): the synthesised lastMovement of the bench seq is restored without an animation
  if (Result.bTrail) {
    FeedOpponentView(Result.Snapshot);
    TickOpponentView();
  }
  if (BoardActor) {
    if (CommandUi.IsPendingMovePlace()) {
      BoardActor->SetSelectedFighter(CommandUi.PendingFighterId, CommandUi.PendingCells); // MS-T-12 scene
    } else {
      BoardActor->SetSelectedFighter(CommandUi.SelectedFighterId, CommandUi.ReachableCells);
    }
    FS08Trace::Write(FString::Printf(TEXT("MS-BENCH plates=%d%s"), BoardActor->UsesMovePlates() ? 1 : 0,
                                     BoardActor->UsesMovePlates()
                                         ? TEXT("")
                                         : TEXT(" (no -S08MovePlates or M_UM_MovePlate missing: the old readability ring)")));
  }
  return true;
}
