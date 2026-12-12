// Applied snapshot handling, authoritative board sync, camera setup/tick, cues, and death staging.
#include "S08FlowGameMode.h"
#include "S08BoardActor.h"
#include "S08AudioBank.h"
#include "S08FighterActor.h"
#include "S08HeroesV2.h"
#include "S08IconMotion.h"
#include "S08LiveTune.h"
#include "S08Team.h"
#include "S08TraceLog.h"
#include "UI/UmScreenLobby.h"
#include "Engine/World.h"
#include "InputCoreTypes.h"

// ---- GD-030 board rendering ---------------------------------------------

void AS08FlowGameMode::HandleApplied(const FS08Snapshot& Snapshot, ES08SeqDecision Decision) {
  ++MatchState.AppliedCount;
  FS08Trace::Write(FString::Printf(TEXT("HANDLE_APPLIED #%d seq=%d decision=%d fightersValid=%d boardValid=%d"),
      MatchState.AppliedCount, Snapshot.SequenceNumber, static_cast<int32>(Decision),
      Snapshot.Fighters.IsValid() ? 1 : 0, Snapshot.BoardState.IsValid() ? 1 : 0));
  S08FxNetOnApplied(Snapshot.SequenceNumber, Decision == ES08SeqDecision::Apply);  // VS-6 FX-36: the recovered state (D4)
  TrackCombatResult(Snapshot, Decision);
  if (Decision == ES08SeqDecision::Apply && Flow.IsValid()) S08FxAbilityCues(Flow->GetApplyingCues());  // VS-6 FX-30
  // R-03: the state is applied at once; a staging that lags behind it catches up (after a new result replaced it)
  if (Decision == ES08SeqDecision::Apply) RunPresentationCatchup(&Snapshot);
  // DE-026 (01 F-10): the fighters as they stood before this snapshot - an opponent's scheme holds them until its
  // effect is due
  const TArray<FS08BoardFighter> FightersBefore = MatchState.Fighters;
  // MS-T-04: the board of THIS snapshot is decoded before the command UI sees
  // it - a maneuver draft (one restored after a re-entry too) is evaluated on
  // it, not on the previous (or the reset, empty) board. The render path
  // below reuses the result.
  const bool bBoardDecoded = MatchState.BoardModel.Decode(Snapshot.BoardState);
  // AUD-P1-24: decode Fighters ONCE per HandleApplied and reuse for both CommandUi and board sync.
  const bool bFightersDecoded = FS08BoardModel::DecodeFighters(Snapshot.Fighters, MatchState.Fighters);
  // ---- GD-032/033: feed the HUD model and the command-state machine ----
  const FString ViewerId = Flow.IsValid() ? Flow->GetUserId() : FString();
  if (!ViewerId.IsEmpty()) {
    CommandUi.ViewerId = ViewerId;
    CommandUi.bCommandInFlight = Flow->IsManeuverInFlight();
    // UIBUG-005: if a lost HTTP response triggered mutation recovery while in AttackDraft and the
    // recovered snapshot did NOT open combat, reset the stranded AttackDraft so play resumes cleanly.
    if (Flow->IsAwaitingStateRecovery() && CommandUi.Mode == ES09CommandMode::AttackDraft) {
      bWasRecoveringInAttackDraft = true;
    } else if (!Flow->IsAwaitingStateRecovery() && bWasRecoveringInAttackDraft) {
      bWasRecoveringInAttackDraft = false;
      if (CommandUi.Mode == ES09CommandMode::AttackDraft && Snapshot.Phase != TEXT("COMBAT") &&
          Snapshot.Phase != TEXT("COMBAT_RESOLVE")) {
        CommandUi.Mode = ES09CommandMode::None;
        CommandUi.AttackAttackerId.Reset();
        CommandUi.AttackTargetId.Reset();
        CommandUi.AttackCardId.Reset();
        CommandUi.CloseAttackAbilityPrompt();
        FS08Trace::Write(TEXT("RECOVERY attack-draft reset (attack not applied on recovered snapshot)"));
      }
    }
    const ES09CommandMode OldMode = CommandUi.Mode;
    if (bFightersDecoded &&
        CommandUi.OnSnapshot(Snapshot, MatchState.BoardModel, MatchState.Fighters)) {
      const TCHAR* ModeName = CommandUi.Mode == ES09CommandMode::ManeuverDraft
                                  ? TEXT("MANEUVER-DRAFT")
                                  : CommandUi.Mode == ES09CommandMode::DiscardDraft
                                        ? TEXT("DISCARD-DRAFT")
                                        : TEXT("closed");
      FString Line = FString::Printf(TEXT("%s mode=%s"), ModeName,
                                     CommandUi.Mode == ES09CommandMode::ManeuverDraft
                                         ? *CommandUi.PendingManeuverId
                                         : TEXT(""));
      if (CommandUi.Mode == ES09CommandMode::DiscardDraft) {
        Line = FString::Printf(TEXT("DISCARD-DRAFT count=%d pending=%s"),
                               CommandUi.PendingDiscard.Count,
                               *CommandUi.PendingDiscard.Id);
      }
      TraceLines.Add(Line);
      FS08Trace::Write(Line);
      if (OldMode == ES09CommandMode::None &&
          CommandUi.Mode == ES09CommandMode::ManeuverDraft) {
        // The server draw is committed: beginManeuver MUST NOT be re-sent.
        FS08Trace::Write(TEXT("DRAFT-OPEN draw committed (resume instead of begin)"));
        // MS-R-02: the pre-draft target found no path with the new hand.
        if (CommandUi.LastReason.Key == FName(TEXT("why.predraft.lost"))) ShowReason(CommandUi.LastReason, 4.0f);
        AudioOnDraftOpen(CommandUi.PendingManeuverId, CommandUi.MovableFighterIds(MatchState.Fighters).Num());  // AU-S5
      }
    }
    if (AudioDirector) AudioDirector->AudioBoostCardId = CommandUi.BoostCardId;  // AU-S5: a snapshot restores / drops the boost silently
    const bool bExhaustionWasOpen = BoardInput->MoveInput.bExhaustionOpen;
    BoardInput->MoveInput.OnSnapshot(CommandUi, Snapshot);
    if (bExhaustionWasOpen && !BoardInput->MoveInput.bExhaustionOpen) {
      Toast.Reset(); // the MS-S-04 prompt is gone with its state
      ToastUntil = 0.0f;
    }
    if (CommandUi.Mode == ES09CommandMode::None && CommandUi.LastReason.Key == FName(TEXT("why.predraft.lost"))) {
      ShowReason(CommandUi.LastReason, 4.0f);
      CommandUi.LastReason.Reset();
    }
    Hud.Build(Snapshot, ViewerId, PreviousOwnHandIds, Flow->GetDecksSeq(),
              Flow->GetDiscardPilesSeq());
    // DE-015 (SD-47): the own turn takes input from THIS apply - CommandUi,
    // MoveInput and the HUD model above are already fed; nothing waits for
    // the turn ring or a banner.
    const FString TurnOpen = TurnInputWatch.OnApplied(Hud.bViewerTurn, Hud.bGameOver, Snapshot.SequenceNumber,
                                                      GFrameCounter);
    if (!TurnOpen.IsEmpty()) FS08Trace::Write(TurnOpen);
    FS08Trace::Write(FString::Printf(TEXT("MODE seq=%d mode=%d combat=%d pending=%d"),
        Snapshot.SequenceNumber, static_cast<int32>(CommandUi.Mode),
        CommandUi.Combat.bPresent ? 1 : 0, CommandUi.bHasPendingChoice ? 1 : 0));
    FeedPendingPresentation(Snapshot); // DE-020: skipped-effect notes, modal / compact / toast
    FeedOpponentView(Snapshot);        // MS-T-17: planning indicator, last-move highlight (MS-P-03), feed
    FeedTurnHud(Snapshot);             // DE-023: turn ring + banner, tracker marks of the portraits
    FeedHandLimitHint(Snapshot);       // DE-024: the one-shot hand limit rule toast (UI-ACC-012)
    FeedCardSlot(Snapshot, FightersBefore);  // DE-026: the source-card slot; the opponent's scheme holds its effect
    AudioOnApplied(Snapshot, FightersBefore);  // AU-S4: match start, draws, heals, the hand limit
    // GD-036: one RESULT trace line per authoritative seq - an equal-seq
    // merge (WS push + HTTP refetch of the terminal body) never re-logs.
    if (Hud.bGameOver && Snapshot.SequenceNumber != S09ResultTraceSeq) {
      S09ResultTraceSeq = Snapshot.SequenceNumber;
      FS08Trace::Write(FString::Printf(TEXT("RESULT seq=%d outcome=%s winner=%s"),
          Snapshot.SequenceNumber, *Hud.OutcomeWord(),
          Hud.bWinnerKnown ? *Hud.WinnerHeroName : TEXT("(none)")));
    }
    FS08Trace::Write(Hud.SummaryLine());
    // GD-036: the result screen presents only the server verdict. A gameplay
    // action toast set seconds before GAME_OVER (3-5s TTL) would still be
    // live at the 2s-settled result capture and render over the panel.
    if (Hud.bGameOver && !Toast.IsEmpty()) {
      Toast.Reset();
      ToastUntil = 0.0f;
    }
    // Refresh the previous-hand baseline only in a QUIET state: while a
    // draft (own maneuver/discard) is open the freshly drawn card must stay
    // flagged *new* across WS push + HTTP refetch re-applies of the same
    // state, or the boost pick loses it before the confirm.
    if (Snapshot.HandZones.IsValid() && CommandUi.Mode == ES09CommandMode::None &&
        Snapshot.SequenceNumber != PreviousHandSeq) {
      PreviousHandSeq = Snapshot.SequenceNumber;
      PreviousOwnHandIds.Reset();
      if (const FS09PlayerPanel* Own = Hud.ViewerPanel()) {
        for (const FS09CardView& Card : Own->Cards) {
          PreviousOwnHandIds.Add(Card.InstanceId);
        }
      }
    }
    RefreshHud();
#if !UE_BUILD_SHIPPING
    NoteTourneyApplied(Snapshot);
#endif
  }
  if (!bFightersDecoded) {
    FS08Trace::Write(TEXT("BOARD: fighters projection missing - board not rendered"));
    return;
  }
  if (!bBoardDecoded) {
    FS08Trace::Write(TEXT("BOARD: boardState undecodable - board not rendered"));
    return;
  }
  SyncBoardFromApplied();
}

void AS08FlowGameMode::SyncBoardFromApplied() {
  // W4-A -Bench has no room: the fixture names the board row and the viewer.
  const FString RoomBoardId = bBench ? BenchBoardId : Flow->GetRoom().BoardId;
  const FString ViewerId = bBench ? BenchViewerId : Flow->GetUserId();
  if (RoomBoardId == UmLobby::SohoId && MatchState.BoardModel.bHasTopology && !MatchState.BoardModel.LayoutFrame.bSet) {
    MatchState.BoardModel.SetLayoutFrame(FVector2D(FS08LayoutFrame::DefaultSrcWidthPx, FS08LayoutFrame::DefaultSrcHeightPx),
                              FS08LayoutFrame::DefaultUuPerPx, 51.0f);
  }
  auto ApplyProfileLayoutFrameIfUnset = [this, &RoomBoardId]() {
    // Non-1337x866 topology boards (1337x742 2P & 1637x1131 large co-op): when the decoded boardState did not
    // carry an explicit layoutFrame, derive it from the matched map-image profile before BoardActor->Rebuild so
    // CellToWorld/WorldToCell and the map plane share the exact frame (explicit bSet frames stay untouched).
    if (!BoardActor || !MatchState.BoardModel.bHasTopology || MatchState.BoardModel.LayoutFrame.bSet) return;
    ES08ProfileMatch Match = ES08ProfileMatch::None;
    const FS08BoardArtProfile* Profile = BoardActor->GetArtData().Select(MatchState.BoardModel, RoomBoardId, Match);
    if (Profile && Profile->Surface == ES08BoardSurface::MapImage && Profile->Map.bSet &&
        Profile->Map.SrcSizePx.X > 0 && Profile->Map.SrcSizePx.Y > 0 && Profile->Map.UuPerPx > 0.0f) {
      const float RadiusPx =
          RoomBoardId == UmLobby::SohoId ? 51.0f : FS08LayoutFrame::DefaultSpaceRadiusPx;
      MatchState.BoardModel.SetLayoutFrame(FVector2D(Profile->Map.SrcSizePx), Profile->Map.UuPerPx, RadiusPx);
    }
  };
  if (!BoardActor) {
    FActorSpawnParameters Params;
    Params.Owner = this;
    // VS-7 SC-02: the menu's Marmoreal board becomes the match board (no second copy); another board spawns here
    BoardActor = UmMenuBackdropHandOver(RoomBoardId);
    if (!BoardActor) {
      BoardActor = GetWorld()->SpawnActor<AS08BoardActor>(
          AS08BoardActor::StaticClass(), FVector::ZeroVector, FRotator::ZeroRotator, Params);
    }
    // ENV-MAPS live tune: the board actor's BeginPlay lines end here (the shots' bench.trace.log keeps them)
    if (LiveTune.IsValid() && LiveTune->BoardBootEnd < 0) LiveTune->BoardBootEnd = FS08Trace::JournalNum();
    if (BoardActor) {
      // T3.2: the room's Board row id selects the -ArtPreview board profile.
      BoardActor->SetRoomBoardId(RoomBoardId);
      const FString MatchGameId = (!bBench && Flow.IsValid()) ? Flow->GetRoom().GameId : FString();
      BoardActor->SetWeatherContext(MatchGameId, bBench);
      // MS-T-08 / AUD-P0-18: weak-guard GameMode capture so BoardActor never UAFs after EndPlay.
      TWeakObjectPtr<AS08FlowGameMode> WeakSelf(this);
      BoardActor->SetMoveDraftViewProvider(
          [WeakSelf](const FString& FighterId, const TSet<uint64>& Reachable, FS08MoveDraftView& OutView) {
            AS08FlowGameMode* Self = WeakSelf.Get();
            return Self ? Self->BuildMoveDraftViewFor(FighterId, Reachable, OutView) : false;
          });
      FiguresAttachBoard();  // Z-1: the board's game clock for the FACING traces (S08FlowGameModeFigures.cpp)
      ApplyProfileLayoutFrameIfUnset();
      S08FxBoardReady();     // Z-2 FX-03: the FX prewarm, the CUE asset resolver and the profile grade
      BoardActor->Rebuild(MatchState.BoardModel);
      SetupCameraForBoard();
      // INT-019 control points (evidence line, also asserted by automation
      // tests against the same formula).
      const FVector CornerA = MatchState.BoardModel.CellToWorld(0, 0);
      const FVector CornerB = MatchState.BoardModel.CellToWorld(MatchState.BoardModel.Width - 1, MatchState.BoardModel.Height - 1);
      const FVector NeighborA = MatchState.BoardModel.CellToWorld(MatchState.BoardModel.Width / 2, MatchState.BoardModel.Height / 2);
      const FVector NeighborB = MatchState.BoardModel.CellToWorld(MatchState.BoardModel.Width / 2, MatchState.BoardModel.Height / 2 + 1);
      const FString Line = FString::Printf(
          TEXT("BOARD %dx%d cells | control points: (0,0)=(%.0f,%.0f,%.0f) (%d,%d)=(%.0f,%.0f,%.0f) | neighbor pair (dist %.0f uu)"),
          MatchState.BoardModel.Width, MatchState.BoardModel.Height, CornerA.X, CornerA.Y, CornerA.Z,
          MatchState.BoardModel.Width - 1, MatchState.BoardModel.Height - 1, CornerB.X, CornerB.Y, CornerB.Z,
          FVector::Dist(NeighborA, NeighborB));
      TraceLines.Add(Line);
      FS08Trace::Write(Line);
      if (MatchState.BoardModel.bHasTopology) {
        // ENV-MAPS evidence: the client plays this board on its link graph.
        int32 Spaces = 0, LinkEnds = 0;
        FString Starts;
        for (int32 Y = 0; Y < MatchState.BoardModel.Height; ++Y) {
          for (int32 X = 0; X < MatchState.BoardModel.Width; ++X) {
            const FS08Cell* Cell = MatchState.BoardModel.CellAt(X, Y);
            if (!Cell || !Cell->bHasLayout) continue;
            ++Spaces;
            LinkEnds += MatchState.BoardModel.Neighbours(FIntPoint(X, Y)).Num();
            if (Cell->StartSlot > 0) {
              Starts += FString::Printf(TEXT("%s%d:%s"), Starts.IsEmpty() ? TEXT("") : TEXT(","),
                                        Cell->StartSlot, *MatchState.BoardModel.CellLabel(X, Y));
            }
          }
        }
        const FS08LayoutFrame& Frame = MatchState.BoardModel.LayoutFrame;
        const FString TopologyLine = FString::Printf(
            TEXT("BOARD topology spaces=%d links=%d starts=%s frame=%.0fx%.0fpx uuPerPx=%.4f radius=%.1fuu (%s)"),
            Spaces, LinkEnds / 2, Starts.IsEmpty() ? TEXT("-") : *Starts, Frame.SrcSize.X,
            Frame.SrcSize.Y, Frame.UuPerPx, Frame.SpaceRadiusUU(),
            Frame.bSet ? TEXT("profile") : TEXT("default"));
        TraceLines.Add(TopologyLine);
        FS08Trace::Write(TopologyLine);
      }
    }
  } else {
    BoardActor->SetRoomBoardId(RoomBoardId);
    const FString MatchGameId = (!bBench && Flow.IsValid()) ? Flow->GetRoom().GameId : FString();
    BoardActor->SetWeatherContext(MatchGameId, bBench);
    ApplyProfileLayoutFrameIfUnset();
    BoardActor->Rebuild(MatchState.BoardModel);
  }
  if (BoardActor) {
    // W5b-R D-2: absolute teams by the room seat order (P1 = seat 0 / host); the bench has no room (fighter prefix).
    {
      const FString P1Owner = (!bBench && Flow.IsValid())
          ? S08TeamP1OwnerId(Flow->GetRoom().Players, Flow->GetRoom().HostId) : FString();
      const ES08TeamColorMode Mode = static_cast<ES08TeamColorMode>(ArtHud.TeamColorMode);
      BoardActor->SetTeamMapping(P1Owner, Mode);
      TArray<FString> P1, P2;
      for (const FS08BoardFighter& F : MatchState.Fighters) {
        (BoardActor->TeamOfFighter(F) == ES08TeamSlot::P1 ? P1 : P2).Add(F.Id);
        // Resolve the short one-shots while building this match. No synchronous
        // package load on the first step or the frame of a combat notify.
        if (F.bIsHero && F.HeroSlug == TEXT("little-red") && AudioDirector && GetWorld()->AllowAudioPlayback()) {
          for (const TCHAR* Bank : {TEXT("BRD-STEP-LITTLERED"), TEXT("CMB-LUNGE-LITTLERED"), TEXT("CMB-HIT-LITTLERED"),
                                    TEXT("CMB-BLOCK-LITTLERED"), TEXT("DTH-LITTLERED"), TEXT("FX-LITTLERED-BASKET"),
                                    TEXT("FX-LITTLERED-IDLE"), TEXT("CMB-REACT-LITTLERED"),
                                    TEXT("FX-LITTLERED-VICTORY"), TEXT("FX-LITTLERED-DEFEAT"),
                                    TEXT("FX-LITTLERED-CARD-BASKET"), TEXT("FX-LITTLERED-CARD-EYES"),
                                    TEXT("FX-LITTLERED-SCHEME")}) {
            if (const auto* Paths = S08AudioBank::Find(Bank)) {
              for (const auto& Path : *Paths) AudioDirector->LoadAudio(Path);  // cached until leaving the match
            }
          }
        }
      }
      const FString Mapping = FString::Printf(
          TEXT("ARTPREVIEW team mapping mode=%s source=%s viewerTeam=%s p1=%s p2=%s"), S08TeamColorModeName(Mode),
          bBench ? TEXT("fighter-prefix") : (Flow.IsValid() && Flow->GetRoom().Players.Num() > 0 ? TEXT("seatOrder")
                                                                                              : TEXT("host")),
          P1Owner.IsEmpty() ? TEXT("-") : (P1Owner == ViewerId ? TEXT("P1") : TEXT("P2")),
          *FString::Join(P1, TEXT(",")), *FString::Join(P2, TEXT(",")));
      if (Mapping != LastTeamMappingLine) {
        LastTeamMappingLine = Mapping;
        FS08Trace::Write(Mapping);
      }
    }
    // DE-018: the staged target keeps its HP (and, for a lethal blow, its figure) until the contact frame.
    MatchState.ShownFighters = MatchState.Fighters;
    MatchPresentation->CombatStage.GetHold().Apply(MatchState.ShownFighters, /*bBoardView=*/false);
    MatchPresentation->AbilityStage.GetHold().Apply(MatchState.ShownFighters, /*bBoardView=*/false);  // VS-6 FX-30: the gaze target until contact
    ApplyCardSlotHold(MatchState.ShownFighters);  // DE-026: the opponent's scheme waits 1500 ms before its effect
    {
      TArray<FS08BoardFighter> BoardView = MatchState.Fighters;
      MatchPresentation->CombatStage.GetHold().Apply(BoardView, /*bBoardView=*/true);
      MatchPresentation->AbilityStage.GetHold().Apply(BoardView, /*bBoardView=*/true);
      ApplyCardSlotHold(BoardView);
      BoardActor->SyncFighters(MatchState.BoardModel, BoardView, ViewerId);
      NoteBoardDeaths(BoardView);
    }
    SyncCombatFocus();
    // GD-030 six-fighter evidence line: the projection's roster, split into
    // own/enemy for THIS viewer (asserted by the demo driver; the image
    // checker alone cannot count silhouettes).
    int32 Alive = 0, Own = 0, Enemy = 0;
    for (const FS08BoardFighter& F : MatchState.Fighters) {
      if (!F.IsAlive()) continue;
      ++Alive;
      if (F.OwnerId == ViewerId) ++Own; else ++Enemy;
    }
    FS08Trace::Write(FString::Printf(TEXT("FIGHTERS synced n=%d alive=%d own=%d enemy=%d"),
                                     MatchState.Fighters.Num(), Alive, Own, Enemy));
    // Selection survived the update: recompute reachability from fresh data.
    // In a GD-033 maneuver draft the draft's own selection (with boost
    // allowance) wins over the plain board selection; in a GD-035 pending
    // draft the pending fighter + its legal cells win.
    if (CommandUi.Mode == ES09CommandMode::PendingChoice &&
        (!CommandUi.PendingFighterId.IsEmpty() || CommandUi.PendingCells.Num() > 0)) {
      BoardActor->SetSelectedFighter(CommandUi.PendingFighterId, CommandUi.PendingCells);
    } else if ((CommandUi.Mode == ES09CommandMode::ManeuverDraft || CommandUi.Mode == ES09CommandMode::None) &&
               !CommandUi.SelectedFighterId.IsEmpty()) {
      // MS-T-07: the draft selection and the MS-S-02/03 inspection alike.
      BoardActor->SetSelectedFighter(CommandUi.SelectedFighterId, CommandUi.ReachableCells);
    } else if (!SelectedFighterId.IsEmpty()) {
      SelectFighter(SelectedFighterId);
    } else if (CommandUi.Mode == ES09CommandMode::None && !bLegacyQuickMove) {
      BoardActor->SetSelectedFighter(FString(), TSet<uint64>()); // the inspection ended (turn passed)
    }
    // DE-017 (MS-R-75): the candidate rings V-17 of a draft that opened with no fighter selected - in this frame,
    // not on the next tick (the plates' key covers the mode, the draft revision and the selection)
    if (CommandUi.Mode == ES09CommandMode::ManeuverDraft) SyncMovePlates();
  }
  RefreshUi();
}

void AS08FlowGameMode::SyncCombatFocus() {
  if (!BoardActor || !Flow.IsValid()) return;
  if (CommandUi.Combat.bPresent &&
      (Flow->GetAppliedSnapshot().Phase == TEXT("COMBAT") ||
       Flow->GetAppliedSnapshot().Phase == TEXT("COMBAT_RESOLVE"))) {
    BoardActor->SetCombatFocus(CommandUi.Combat.AttackerId,
                               CommandUi.Combat.TargetFighterId);
  } else if (CommandUi.Mode == ES09CommandMode::AttackDraft) {
    BoardActor->SetCombatFocus(CommandUi.AttackAttackerId,
                               CommandUi.AttackTargetId);
  } else if (MatchPresentation->CombatStage.IsActive()) {
    // DE-018 (SD-48 p. 3): the focus on the pair is the aim ring and markers, never the camera.
    BoardActor->SetCombatFocus(MatchPresentation->CombatStage.GetInput().AttackerId, MatchPresentation->CombatStage.GetInput().TargetId);
  } else {
    BoardActor->SetCombatFocus(FString(), FString());
  }
}

void AS08FlowGameMode::SetupCameraForBoard() {
  if (!GetWorld() || !BoardInput) return;
  FVector Location = FVector::ZeroVector;
  float Hfov = 35.0f;
  BoardInput->SetupCameraForBoard(this, GetWorld(), BoardActor, MatchState.BoardModel, BoardCamera, Location, Hfov,
                                  TraceLines);
  UpdateUmHudField(Location, FRotator(-55.0f, -90.0f, 0.0f), Hfov);  // VS-2 HB-06: FIELD of this K1 camera (ВР-H02)
}

void AS08FlowGameMode::UpdateBoardCamera(float DeltaSeconds) {
  if (!BoardInput) return;
  FS08BoardCameraTickContext Ctx;
  Ctx.World = GetWorld();
  Ctx.BoardCamera = BoardCamera;
  Ctx.BoardActor = BoardActor;
  Ctx.BoardModel = &MatchState.BoardModel;
  Ctx.Fighters = &MatchState.Fighters;
  Ctx.ArtView = ArtView.Get();
  Ctx.SelectedFighterId = SelectedFighterId;
  Ctx.CommandSelectedFighterId = CommandUi.SelectedFighterId;
  Ctx.bGameplayCameraOpen = Flow.IsValid() && Flow->GetStage() == ES08Stage::Started && !Hud.bGameOver &&
                            !HasModalInput() && !UmPauseOwnsInput();
  Ctx.bViewportHasFocus = ViewportHasFocus();
  Ctx.bCursorOverHud = CursorOverHud();
  Ctx.bBench = bBench;
  Ctx.bReducedMotion = S08IconMotion::IsReducedMotion();
  Ctx.CombatSkipFrame = MatchPresentation ? MatchPresentation->CombatSkipFrame : MAX_uint64;
  BoardInput->UpdateBoardCamera(DeltaSeconds, Ctx);
}

void AS08FlowGameMode::HandleCues(const TArray<FS08Cue>& InCues) {
  // One cue set per authoritative seq (GD-031): the same seq arriving again
  // over the second channel merges silently and never re-fires these.
  bSawCue = true;
  // DE-026 (01 F-10): the effect of the opponent's scheme waits for the end of its hold (or the skip)
  if (HoldCardSlotCues(InCues)) {
    FlushCardSlotCarry();  // a new scheme replaced a held one: the old one's moves play now
    return;
  }
  // Run E review: the held moves of a scheme this seq released play joined with its own (one path per fighter)
  TArray<FS08Cue> Joined;
  const TArray<FS08Cue>& Cues = TakeCardSlotCarry(InCues, Joined) ? Joined : InCues;
  // MS-T-16 (CUE-007): the moves of this seq start in the frame the snapshot is applied (SD-13, MS-R-22) - the
  // figures were just synced to their snapshot cells and now travel there from their start cells; damage of the same
  // seq waits for its target's arrival (MS-E-48).
  TMap<FString, double> ArriveMs;
  const TArray<FS08MovePlan> Plans = FS08MoveAnim::BuildPlans(
      Cues, MoveMotion, [this](const FIntPoint& Cell) { return MatchState.BoardModel.CellToWorld(Cell.X, Cell.Y); });
  if (Plans.Num() > 0) {
    const int32 Animated = BoardActor ? BoardActor->PlayFighterMoves(Plans, MoveAnimParams, NowMs()) : 0;
    if (BoardActor) ScheduleStepSounds(Plans);  // DE-032: one step per edge; the first ones play in this frame
    double EndMs = 0.0;
    for (const FS08MovePlan& Plan : Plans) {
      ArriveMs.Add(Plan.FighterId, Plan.ArriveMs());
      EndMs = FMath::Max(EndMs, Plan.EndMs(MoveAnimParams));
    }
    FS08Trace::Write(FString::Printf(TEXT("MS-ANIM play seq=%d moves=%d animated=%d speed=%s reduced=%d end=%d"),
                                     Plans[0].Seq, Plans.Num(), Animated, S08Motion::SpeedName(MoveMotion.Speed),
                                     MoveMotion.bReducedMotion ? 1 : 0, FMath::RoundToInt32(EndMs)));
    // MS-T-17: the last-move highlight of this seq appears when its animation ends (MS-P-01 / MS-P-02 -> MS-P-03)
    if (Animated > 0) LastMoveTracker.OnMoveAnimation(Plans[0].Seq, static_cast<double>(NowMs()) + EndMs);
    // Run D G-LIVE (MS-AT-30): one opponent-client frame of the first opponent move in flight, at its mid point
    if (Animated > 0 && bAutoS09 && !S09ShotDir.IsEmpty() && ShotOppMoveAtElapsed < 0.0f && !Plans[0].bSnapped) {
      const FS08BoardFighter* Mover = FindFighter(Plans[0].FighterId);
      if (Mover && !Mover->OwnerId.IsEmpty() && Mover->OwnerId != ViewerIdNow()) {
        const double MidMs = 0.5 * (Plans[0].StartMs + Plans[0].ArriveMs());
        ShotOppMoveAtElapsed = Elapsed + static_cast<float>(MidMs / 1000.0);
        FS08Trace::Write(FString::Printf(TEXT("S09AUTO opponent-move shot scheduled seq=%d fighter=%s atMs=%d"),
                                         Plans[0].Seq, *Plans[0].FighterId, FMath::RoundToInt32(MidMs)));
      }
    }
  }
  for (const FS08Cue& Cue : Cues) {
    FString Line;
    if (Cue.Type == ES08CueType::FighterMoved) {
      Line = FString::Printf(TEXT("CUE move %s (%d,%d)->(%d,%d) seq=%d"), *Cue.FighterId,
                             Cue.FromX, Cue.FromY, Cue.ToX, Cue.ToY, Cue.SequenceNumber);
    } else if (Cue.Type == ES08CueType::AbilityTriggered) {
      // VS-6 F3 FX-28: the gaze staging started at the apply (S08FxAbilityCues); its damage cue below waits for it
      Line = FString::Printf(TEXT("CUE ability-cue hero=%s fighter=%s target=%s -%d seq=%d"), *Cue.HeroKey.ToLower(),
                             *Cue.FighterId, *Cue.TargetId, Cue.Damage, Cue.SequenceNumber);
    } else if (Cue.Type == ES08CueType::HeroAbilityVoice) {
      Line = FString::Printf(TEXT("CUE ability-voice hero=%s seq=%d"), *Cue.HeroKey, Cue.SequenceNumber);
      if (!Hud.bGameOver) OfferVoLine(TEXT("ABILITY"), Cue.HeroKey);
    } else if (Cue.Type == ES08CueType::FighterHealed) {
      Line = FString::Printf(TEXT("CUE heal %s +%d seq=%d"), *Cue.FighterId, Cue.Damage, Cue.SequenceNumber);
      S08FxHealCue(Cue.FighterId, Cue.Damage, Cue.SequenceNumber);  // VS-6 F2 FX-25: CUE-012 (+200 or stage=end)
    } else {
      Line = FString::Printf(TEXT("CUE damage %s -%d seq=%d"), *Cue.FighterId, Cue.Damage,
                             Cue.SequenceNumber);
      // DE-018 (01 F-03): the damage of the staged combat waits for the contact frame of the attacker's lunge -
      // the staging plays HitReact + tint at the contact, "-N" +60 ms and the HP +80 ms. Any other damage (an
      // ability, an AFTER COMBAT effect, a combat paused after its damage) is presented at once.
      const FS09CombatStageInput& Staged = MatchPresentation->CombatStage.GetInput();
      const bool bStaged = MatchPresentation->CombatStage.IsActive() && Staged.Seq == Cue.SequenceNumber &&
                           Staged.TargetId == Cue.FighterId && !Staged.bDamageShown;
      // Only a target that really travels (a dead or missing figure does not) holds its damage.
      const AS08FighterActor* Mover = BoardActor ? BoardActor->FindFighterActor(Cue.FighterId) : nullptr;
      const double* Arrive = Mover && Mover->IsMoving() ? ArriveMs.Find(Cue.FighterId) : nullptr;
      if (bStaged) {
        Line += TEXT(" staged=contact");
      } else if (S08FxAbilityHoldsDamage(Cue)) {
        Line += TEXT(" staged=ability");  // VS-6 F3 FX-30: shown at the gaze's contact (t0 + 454)
      } else if (BoardActor && Arrive && *Arrive > 0.0) {
        // MS-E-48 cascade: the hit plays when the moving target arrives (a skip makes it due at once).
        MatchPresentation->DeferredDamage.Add({Cue.FighterId, Cue.Damage, Cue.SequenceNumber,
                            NowMs() + static_cast<int64>(FMath::CeilToDouble(*Arrive))});
        Line += FString::Printf(TEXT(" after=move ms=%d"), FMath::RoundToInt32(*Arrive));
      } else if (BoardActor) {
        PresentDamageNumber(Cue.FighterId, Cue.Damage, Cue.SequenceNumber,
                            FS09CombatStage::MinusLifeMsAt(CombatSpeedMul()) / 1000.0f);
        if (Cue.Damage > 0) PresentHit(Cue.FighterId, Cue.SequenceNumber, FS09CombatTiming::HitTintMs);
      }
      if (!bStaged && BoardActor && CommandUi.Combat.bPresent && CommandUi.Combat.TargetFighterId == Cue.FighterId) {
        MatchPresentation->bCombatDamageShownEarly = true;  // the closing staging must not show it a second time
      }
      if (bStaged) S08HealProbeOnDamage(Cue.FighterId, Cue.Damage, Cue.SequenceNumber);  // VC Frames ВР-VC-29 (staged combat)
    }
    TraceLines.Add(Line);
    FS08Trace::Write(Line);
  }
}

void AS08FlowGameMode::TickDeferredDamage() {
  if (!MatchPresentation) return;
  TArray<FS08DeferredDamage> Due;
  MatchPresentation->TakeDueDeferredDamage(NowMs(), Due);
  for (const FS08DeferredDamage& D : Due) {
    PresentDamageNumber(D.FighterId, D.Damage, D.Seq, FS09CombatStage::MinusLifeMsAt(CombatSpeedMul()) / 1000.0f);
    if (D.Damage > 0) PresentHit(D.FighterId, D.Seq, FS09CombatTiming::HitTintMs);
    FS08Trace::Write(FString::Printf(TEXT("MS-ANIM cascade damage fighter=%s seq=%d amount=%d"), *D.FighterId, D.Seq,
                                     D.Damage));
  }
}

void AS08FlowGameMode::TryMoveSkip() {
  if (!BoardInput || !BoardActor) return;
  // Contract 2.3 (AUD-P1-28): never skip fighter moves while unfocused or under any modal/overlay.
  const bool bCanSkip = !ArtView.IsValid() && ViewportHasFocus() && !HasModalInput() && !UmPauseOwnsInput();
  FKey PressedKey;
  int32 Skipped = 0;
  if (!BoardInput->TryMoveSkip(GetWorld(), BoardActor, bCanSkip, PressedKey, Skipped)) return;
  if (MatchPresentation) MatchPresentation->FlushDeferredDamageNow(NowMs());
  if (AudioDirector) {
    TArray<FString> Lines;  // DE-032: the landed edges are not shown - their step sounds do not play
    AudioDirector->DropStepSounds(NowMs(), TEXT("skip"), Lines);
    WriteCueLines(Lines);
  }
  FS08Trace::Write(FString::Printf(TEXT("MS-ANIM skip key=%s fighters=%d frame=%llu"), *PressedKey.ToString(), Skipped,
                                   static_cast<unsigned long long>(GFrameCounter)));
}

void AS08FlowGameMode::PresentDamageNumber(const FString& FighterId, int32 Damage, int32 Seq, float LifeSeconds) {
  if (!BoardActor) return;
  // VS-6 F2 FX-22: reduced motion - 450 ms without the rise (04 §3.5)
  LifeSeconds = S08CombatFx::NumberLifeMs(false, FMath::RoundToInt(LifeSeconds * 1000.0f), S08IconMotion::IsReducedMotion()) / 1000.0f;
  BoardActor->ShowDamageNumber(FighterId, Damage, Seq, LifeSeconds);
  // 29-Map Interactive Diorama Hotspots: combat reactivity on heavy hits (Damage >= 3) and lethal KOs.
  if (!bBench && BoardActor->GetDioramaHotspotCount() > 0) {
    const FS08BoardFighter* Target = MatchState.FindFighter(FighterId);
    const bool bLethal = (Target && (Target->Health <= 0 || Target->bDefeated)) ||
                         (MatchPresentation && MatchPresentation->CombatStage.IsActive() &&
                          MatchPresentation->CombatStage.GetInput().TargetId == FighterId &&
                          MatchPresentation->CombatStage.GetInput().bLethal);
    if (Damage >= 3 || bLethal) {
      const FVector ImpactLoc = Target ? BoardActor->CellToWorld(Target->X, Target->Y) : FVector::ZeroVector;
      TArray<FS08DioramaSfxEvent> CombatSfx;
      BoardActor->NotifyDioramaCombatImpact(ImpactLoc, Damage, bLethal, static_cast<double>(Elapsed),
                                            S08IconMotion::IsReducedMotion(), CombatSfx);
      for (const FS08DioramaSfxEvent& Sfx : CombatSfx) {
        if (!Sfx.BankId.IsEmpty()) PlayBankSfx(Sfx.BankId, TEXT("SFX"), TEXT("diorama-combat"), Sfx.GainMul);
      }
    }
  }
  if (BoardActor->IsArtActive() && !bS09ShotDamage && DamageShotAtElapsed < 0.0f && !S09ShotDir.IsEmpty()) {
    DamageShotAtElapsed = Elapsed + 0.2f;
  }
  // W5b-R: the damage number of the first COMBAT (the first damage of a game can be an ability's). The CUE of
  // a combat usually arrives with the snapshot that already closed it (COMBAT-RESULT is traced first, the
  // live combat state is gone): the just-closed combat's target within 2 snapshots counts too. A terminal
  // snapshot (GAME_OVER) is skipped - the result panel owns the screen and the number is not painted.
  // DE-018: a staged number appears at contact + 60 ms; the frame is scheduled from that moment.
  const bool bLiveCombatTarget = CommandUi.Combat.bPresent && CommandUi.Combat.TargetFighterId == FighterId;
  const bool bClosedCombatTarget = MatchPresentation->LastCombatResult.bValid && MatchPresentation->LastCombatResult.TargetFighterId == FighterId &&
                                   FMath::Abs(Seq - MatchPresentation->LastCombatResult.SequenceNumber) <= 2;
  const bool bTerminal = Hud.bGameOver ||
                         (Flow.IsValid() && Flow->GetAppliedSnapshot().Phase == TEXT("GAME_OVER"));
  if (BoardActor->IsArtActive() && ArtHud.bTagsEnabled && !bS09ShotDamageCombat &&
      DamageCombatShotAtElapsed < 0.0f && !S09ShotDir.IsEmpty() && !bTerminal &&
      (bLiveCombatTarget || bClosedCombatTarget)) {
    DamageCombatShotAtElapsed = Elapsed + 0.2f;
    DamageCombatShotDeadline = Elapsed + 0.8f;
    FS08Trace::Write(FString::Printf(
        TEXT("S09AUTO damage-combat scheduled fighter=%s amount=%d seq=%d source=%s combatResultSeq=%d"),
        *FighterId, Damage, Seq,
        bLiveCombatTarget ? TEXT("cue-on-live-combat-target") : TEXT("cue-on-closed-combat-target"),
        MatchPresentation->LastCombatResult.bValid ? MatchPresentation->LastCombatResult.SequenceNumber : -1));
  }
}

void AS08FlowGameMode::PresentHit(const FString& FighterId, int32 Seq, int32 TintMs, int64 DueMs) {
  if (!BoardActor) return;
  // Wave 5c-B: HitReact of a v2 figure; Z-2 FX-19 (ВР-20): the white flash + cream rim from the contact frame
  // (the red tint only with -S08HitTintLegacy); the tint= window of the staging trace stays 450 / 550.
  BoardActor->NotifyFighterAnimEvent(FighterId, S08HeroesV2::EEvent::Damaged, Seq);
  BoardActor->PlayFighterHitFx(FighterId, TintMs / 1000.0f, /*bDamage=*/true);
  S08FxHit(FighterId, Seq, DueMs >= 0);  // VS-6 F2 FX-21 / FX-23: the hit star at C+70 (the FX capture hook)
  PlayHitSound(FighterId, Seq, DueMs);  // DE-032 (SD-51 p. 2): the hit sound in the same (contact) frame
}

void AS08FlowGameMode::WriteCueLines(const TArray<FString>& Lines) {
  for (const FString& Line : Lines) FS08Trace::Write(Line);
  S08FxCueLines(Lines);  // VS-6 FX-16: an interrupting combat cue cuts the chevrons
}

const TArray<FS08BoardFighter>& AS08FlowGameMode::HudFighters() const {
  return MatchState.ActiveHudFighters(MatchPresentation && MatchPresentation->HasAnyFighterHold());
}

const FS08BoardFighter* AS08FlowGameMode::FindShownFighter(const FString& FighterId) const {
  return MatchState.FindShownFighter(FighterId, MatchPresentation && MatchPresentation->HasAnyFighterHold());
}

void AS08FlowGameMode::RefreshShownFighters(bool bSyncBoard) {
  if (!MatchPresentation) return;
  const FS09CombatHold& CombatHold = MatchPresentation->CombatStage.GetHold();
  const FS09CombatHold& AbilityHold = MatchPresentation->AbilityStage.GetHold();
  const bool bSlotHold = MatchPresentation->CardSlot.HoldsEffect();
  if (!bSyncBoard || !BoardActor || MatchState.Fighters.Num() == 0) {
    MatchState.RebuildProjections(CombatHold, AbilityHold, bSlotHold, nullptr);
    return;
  }
  TArray<FS08BoardFighter> BoardView;
  MatchState.RebuildProjections(CombatHold, AbilityHold, bSlotHold, &BoardView);
  BoardActor->SyncFighters(MatchState.BoardModel, BoardView, Flow.IsValid() ? Flow->GetUserId() : FString());
  NoteBoardDeaths(BoardView);
  SyncCombatFocus();
}

void AS08FlowGameMode::NoteBoardDeaths(const TArray<FS08BoardFighter>& BoardView) {
  // DE-019 (01 F-09): a staged lethal blow releases the figure at contact + 450 (the Fall event); any other death
  // (an ability, an AFTER COMBAT effect, a combat whose staging was cut) falls in the frame of its snapshot. The
  // figure actor plays its own death; here the schedule is traced and the hero's gone time feeds the result gate.
  TArray<FString> Lines;
  for (const FS08BoardFighter& F : BoardView) {
    // Vanish takes a living fighter off the board without changing its health.
    const bool bAlive = F.Health > 0;
    const bool* Was = MatchPresentation->BoardAliveById.Find(F.Id);
    if (Was && !*Was && bAlive) {
      // AUD-P1-19: clear death entry on revive so a second defeat stages normally.
      MatchPresentation->DeathStage.OnRevive(F.Id);
      AudioOnRevive(F.Id);  // AU-S5: a harpy returns
    }
    if (Was && *Was && !bAlive && !MatchPresentation->DeathStage.IsStaged(F.Id)) {
      FS09DeathInput In;
      In.FighterId = F.Id;
      In.bHero = F.bIsHero;
      In.bStaged = MatchPresentation->FallSeq >= 0 && MatchPresentation->CombatStage.GetInput().TargetId == F.Id;
      In.Seq = In.bStaged ? MatchPresentation->FallSeq : (Flow.IsValid() ? Flow->GetAppliedSnapshot().SequenceNumber : -1);
      S08HeroesV2::FDeathPlan Plan;
      FString Style;
      if (BoardActor && BoardActor->GetFighterDeathPlan(F.Id, Plan, Style)) {
        In.SettleMs = FMath::RoundToInt(Plan.SettleSeconds * 1000.0f);
        In.StillMs = FMath::RoundToInt(Plan.StillSeconds * 1000.0f);
        In.DissolveMs = FMath::RoundToInt(Plan.DissolveSeconds * 1000.0f);
        In.Style = Style;
      }
      // run I (AB-8): the heart mark crosses the fallen hero's heart (resource-hp-fallen) wherever the portraits draw
      // it; -S08CrossLegacy and the grey board (no portraits) keep the dark heart
      MatchPresentation->DeathStage.Begin(In, NowMs(), MatchPresentation->CueDispatcher, Lines, OwnPortrait != nullptr && TurnHudLook.bCrossGlyphs);
      AudioOnDeath(In.FighterId, In.bHero, In.Seq, In.SettleMs + In.StillMs);  // AU-S4: CUE-013, VO, stings
    }
    MatchPresentation->BoardAliveById.Add(F.Id, bAlive);
  }
  WriteCueLines(Lines);
}

void AS08FlowGameMode::TickDeathStage() {
  TArray<FString> Lines;
  MatchPresentation->DeathStage.Tick(NowMs(), Lines);
  WriteCueLines(Lines);
  // A staged lethal blow on a hero holds the screen until its fall (the gone time is known from then on).
  bool bHeroFallPending = false;
  const FS09CombatStageInput& In = MatchPresentation->CombatStage.GetInput();
  if (MatchPresentation->CombatStage.IsActive() && In.bLethal && MatchPresentation->CombatStage.GetHold().bAliveHeld) {
    const FS08BoardFighter* Target = MatchState.Fighters.FindByPredicate([&In](const FS08BoardFighter& F) {
      return F.Id == In.TargetId;
    });
    bHeroFallPending = Target && Target->bIsHero;
  }
  if (MatchPresentation->AbilityStage.IsActive() && MatchPresentation->AbilityStage.GetHold().bAliveHeld) {  // VS-6 FX-30: a lethal gaze on a hero
    const FString& GazeTarget = MatchPresentation->AbilityStage.GetInput().TargetId;
    const FS08BoardFighter* Target =
        MatchState.Fighters.FindByPredicate([&GazeTarget](const FS08BoardFighter& F) { return F.Id == GazeTarget; });
    bHeroFallPending |= Target && Target->bIsHero;
  }
  // A death at the snapshot (staged=0) may land while an earlier combat is still staged: the screen waits for it.
  const int64 StagingEndMs = MatchPresentation->CombatStage.IsActive() ? MatchPresentation->CombatStage.GetEndMs() : -1;
  FString Line;
  const int64 Now = NowMs();
  FS09ResultGate& Gate = MatchPresentation->ResultGate;
  const bool bShowResult = Gate.Update(Now, Hud.SequenceNumber, Hud.bGameOver, bHeroFallPending,
                                       MatchPresentation->DeathStage.LatestHeroGoneMs(), Line, StagingEndMs);
  if (BoardActor && Hud.bGameOver && Hud.bWinnerKnown && !Hud.bDraw && !Hud.bOutcomeUnknown &&
      !S08IconMotion::IsReducedMotion() && !S08Motion::Current().SnapsMoves() &&
      Gate.TakeVictoryCue(Now, bHeroFallPending)) {
    for (const FS08BoardFighter& F : MatchState.Fighters) {
      if (F.IsAlive() && !F.bDefeated && F.OwnerId == Hud.WinnerPlayerId) {
        BoardActor->NotifyFighterAnimEvent(F.Id, S08HeroesV2::EEvent::Victory, Hud.SequenceNumber);
      }
    }
  }
  if (bShowResult) {
    FS08Trace::Write(Line);
    PlayResultSting(Hud.SequenceNumber, NowMs());  // DE-032 (SD-51 p. 5): the sting starts with the screen
    RefreshHud();
  }
}

const FS08BoardFighter* AS08FlowGameMode::FindFighter(const FString& FighterId) const {
  return MatchState.FindFighter(FighterId);
}
