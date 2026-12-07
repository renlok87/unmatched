// Automated flow drivers: S08 auto login/room/maneuver, GD-036 result flow, S10 abort proof, and S09 shot triggers.
#include "S08FlowGameMode.h"
#include "S08BoardActor.h"
#include "S08TraceLog.h"
#include "HAL/PlatformMisc.h"
#include "Misc/Paths.h"
#include "UnrealClient.h"

void AS08FlowGameMode::RunAutoDrive() {
#if !UE_BUILD_SHIPPING
  if (Tourney.IsValid()) return;
#endif
  // The room code itself is intentionally absent from this line: traces are
  // published evidence and must not carry joinable codes.
  TraceLines.Add(FString::Printf(TEXT("AUTO mode create=%d joinByCode=%s maneuver=%d"),
                                 bAutoCreate ? 1 : 0,
                                 AutoCode.IsEmpty() ? TEXT("no") : TEXT("yes"),
                                 bAutoManeuver ? 1 : 0));
  if (bAutoManeuver && !AutoManeuverPlan.IsEmpty()) {
    FS08Trace::Write(FString::Printf(TEXT("AUTO maneuver plan=%s armed"), *AutoManeuverPlan.ToLower()));
  }
  Flow->Login(AutoEmail, AutoPassword);
}

void AS08FlowGameMode::AutoAdvance() {
#if !UE_BUILD_SHIPPING
  if (Tourney.IsValid()) return;
#endif
  if (!bAuto || !Flow.IsValid()) return;
  const ES08Stage Stage = Flow->GetStage();
  const FS08RoomState& Room = Flow->GetRoom();
  switch (Stage) {
    case ES08Stage::Login:
      // After login: host creates, joiner waits for the code from evidence
      // (operator passes -S08Code when starting the second client).
      Flow->FetchHeroes();
      if (bAutoCreate) {
        Flow->CreateRoom(AutoCreateMode);
        AutoStep = 1;
      } else if (!AutoCode.IsEmpty()) {
        Flow->JoinRoomByCode(AutoCode);
        AutoStep = 1;
      } else {
        Flow->EnterLobby(); // recovery path: myGames(LOBBY)
      }
      break;
    case ES08Stage::Room:
      if (AutoStep == 1) {
        // Room reached: pick hero pair from real content, then ready.
        const FString HeroId = AutoHeroId.IsEmpty()
                                   ? (Flow->GetHeroes().Num() > 0 ? Flow->GetHeroes()[0].Id : FString())
                                   : AutoHeroId;
        if (!HeroId.IsEmpty()) {
          Flow->SelectHero(HeroId);
          ++AutoStep;
        }
      } else if (AutoStep == 2) {
        Flow->ToggleReady();
        ++AutoStep;
      } else if (AutoStep == 3 && Room.IsHost(Flow->GetUserId())) {
        // S10/GD-039: a VS_AI room starts from ONE ready human seat - the
        // server bot takes the second seat inside startGame, so waiting for a
        // second human would never fire. PvP keeps the two-ready gate.
        if (Room.Mode == TEXT("VS_AI")) {
          const bool HumanReady =
              Room.Players.Num() == 1 && Room.Players[0].bIsReady &&
              !Room.Players[0].HeroId.IsEmpty();
          if (HumanReady) {
            Flow->StartGame();
            ++AutoStep;
          }
        } else {
          const bool AllReady = Room.Players.Num() == 2 &&
                                Room.Players[0].bIsReady && Room.Players[1].bIsReady;
          const bool BothHeroes = Room.Players.Num() == 2 && !Room.Players[0].HeroId.IsEmpty() &&
                                  !Room.Players[1].HeroId.IsEmpty();
          if (AllReady && BothHeroes) {
            Flow->StartGame();
            ++AutoStep;
          }
        }
      }
      break;
    case ES08Stage::Started:
      if (AutoStep == 4) {
        ++AutoStep;
        TraceLines.Add(TEXT("AUTO complete: room started, state stream attached"));
      } else if (AutoStep == 5 && bAutoManeuver && !bAutoManeuverDone && BoardActor &&
                 Flow->IsMyTurn() &&
                 (AutoManeuverAfter <= 0.0f || Elapsed >= AutoManeuverAfter)) {
        RunAutoManeuver();
      }
      break;
    default:
      break;
  }
}

void AS08FlowGameMode::DriveS09ResultFlow() {
  if (UmEndDriveOwnsResult()) return;  // VS-7 S5: -S08EndDrive drives the result screen (review tooling)
  // Bounded result-screen capture, one leaveGame, bounded lobby shot, then an
  // EARLY exit - the 10:37 run idled ~300s at a terminal state; once the
  // result/lobby evidence is complete there is nothing left to wait for.
  // DE-019: the result screen comes after the hero's death (gone + 1000 ms) - nothing to capture or leave before.
  if (!bS09LobbyReturnSent && Hud.bGameOver && !MatchPresentation->ResultGate.IsShown()) return;
  if (!bS09ShotResultScreen) {
    if (S09ShotDir.IsEmpty()) {
      // No evidence dir: skip straight to the lobby return.
      bS09ShotResultScreen = true;
      S09ShotResultScreenPath.Reset();
    } else {
      // UI settle (the 11:47 lesson): the shot fired on the SAME tick the
      // result panel was built and caught Slate mid-paint - header/outcome
      // present, supporting text and button absent. Wait a bounded beat
      // (dozens of painted frames at the demo's 30 FPS cap) first.
      if (ResultPanelBuiltAtElapsed < 0.0f) ResultPanelBuiltAtElapsed = Elapsed;
      if (Elapsed < ResultPanelBuiltAtElapsed + 2.0f) return;
      // Run F G-LIVE (DE-029): "Turn N · m:ss" needs endedAt of the FINISHED room row, which the 3 s room poll brings
      // after GAME_OVER - wait for it (bounded) so the frame shows the duration the player sees.
      if (ResultSummary.DurationSec < 0 && Elapsed < ResultPanelBuiltAtElapsed + 8.0f) return;
      bS09ShotResultScreen = true;
      S09ShotResultScreenPath = S09ShotDir / TEXT("s09-result-screen.png");
      ShotResultScreenAtElapsed = Elapsed;
      FS08Trace::Write(TEXT("S09AUTO result-screen shot"));
      TakeEvidenceShot(S09ShotResultScreenPath);
      return;
    }
  }
  if (!S09ShotResultScreenPath.IsEmpty() &&
      !FPaths::FileExists(S09ShotResultScreenPath)) {
    if (ShotResultScreenAtElapsed < 0.0f) ShotResultScreenAtElapsed = Elapsed;
    if (Elapsed < ShotResultScreenAtElapsed + 12.0f) return;
    FS08Trace::Write(TEXT("S09AUTO result shot file never appeared - proceeding WITHOUT the shot"));
    S09ShotResultScreenPath.Reset();
  }
  // Run F G-LIVE (DE-029): the final board - "VIEW BOARD", one frame after the 250 ms crossfade, then the lobby (the
  // lobby return works from either view).
  if (!bS09ShotResultBoard && !S09ShotDir.IsEmpty() && !bS09LobbyReturnSent) {
    if (ShotResultBoardAtElapsed < 0.0f) {
      if (!ResultView.IsBoardView()) ToggleResultBoard(TEXT("auto"));
      ShotResultBoardAtElapsed = Elapsed + 1.0f;
      return;
    }
    if (Elapsed < ShotResultBoardAtElapsed || FScreenshotRequest::IsScreenshotRequested()) return;
    bS09ShotResultBoard = true;
    S09ShotResultBoardPath = S09ShotDir / TEXT("s09-result-board.png");
    FS08Trace::Write(TEXT("S09AUTO run-f shot s09-result-board.png"));
    TakeEvidenceShot(S09ShotResultBoardPath);
    return;
  }
  if (!S09ShotResultBoardPath.IsEmpty() && !FPaths::FileExists(S09ShotResultBoardPath)) {
    if (Elapsed < ShotResultBoardAtElapsed + 12.0f) return;
    FS08Trace::Write(TEXT("S09AUTO result-board shot file never appeared - proceeding WITHOUT the shot"));
    S09ShotResultBoardPath.Reset();
  }
  if (!bS09LobbyReturnSent) {
    // A failed leave must not be fired again on every auto-drive tick. The
    // result screen remains interactive so L/the button can retry explicitly.
    if (bS09AutoLeaveRetryBlocked) return;
    ReturnToLobbyCommand();
    return;
  }
  if (Flow->GetStage() != ES08Stage::Lobby) {
    // leaveGame reply drives the stage; WS/HTTP may still deliver the last
    // GAME_OVER body first. Bounded by the driver's own run timeout.
    return;
  }
  // The gameplay HUD is already cleared: the Lobby stage transition fired
  // OnStageChanged -> ClearGameplayHud (manual and auto paths share it).
  if (!bS09ShotLobby) {
    if (S09ShotDir.IsEmpty()) {
      bS09ShotLobby = true;
    } else {
      // Capture only after the 'returning to the lobby' toast CLEARED and
      // Slate settled: the shot must show the clean lobby panel, not the
      // transition overlay.
      const float NotBefore = FMath::Max(Elapsed + 2.0f, ToastUntil + 1.0f);
      if (LobbyShotNotBeforeElapsed < 0.0f) LobbyShotNotBeforeElapsed = NotBefore;
      if (Elapsed < LobbyShotNotBeforeElapsed) return;
      bS09ShotLobby = true;
      S09ShotLobbyPath = S09ShotDir / TEXT("s09-lobby-return.png");
      ShotLobbyAtElapsed = Elapsed;
      FS08Trace::Write(TEXT("S09AUTO lobby-return shot"));
      TakeEvidenceShot(S09ShotLobbyPath);
      return;
    }
  }
  if (!S09ShotLobbyPath.IsEmpty() && !FPaths::FileExists(S09ShotLobbyPath)) {
    if (ShotLobbyAtElapsed < 0.0f) ShotLobbyAtElapsed = Elapsed;
    if (Elapsed < ShotLobbyAtElapsed + 12.0f) return;
    FS08Trace::Write(TEXT("S09AUTO lobby shot file never appeared - proceeding WITHOUT the shot"));
    S09ShotLobbyPath.Reset();
  }
  if (bS09DuelComplete) return;
  bS09DuelComplete = true;
  FS08Trace::Write(TEXT("S09AUTO duel flow complete (GAME_OVER -> result shown -> lobby return) - exiting"));
  // Early exit with every evidence gate closed; only the -S09Flow driver
  // reaches this (automation/editor runs never pass -S09Flow).
  FPlatformMisc::RequestExit(false);
}

// ---- S10/GD-040 packaged ABORTED proof (opt-in -S10AbortProof) -------------

void AS08FlowGameMode::RunS10AbortProof() {
  // Dormant without the explicit CLI opt-in: the normal UI path (manual
  // L/Enter on the interruption screen) is untouched.
  if (!bS10AbortProof || !Flow.IsValid()) return;
  using EStep = FS10AbortProofTransitions::EStep;
  const ES08Stage Stage = Flow->GetStage();
  // Live = the authoritative ABORTED room row on the live match; tail = the
  // Lobby reached by THIS drive's own leave (a manual leave never arms it).
  const bool bAbortedLive = Stage == ES08Stage::Started && Flow->IsRoomAborted();
  const bool bInLobby = Stage == ES08Stage::Lobby && bS10AbortLeaveSent;

  switch (S10AbortProofStep) {
    case EStep::Idle:
      if (!bAbortedLive) return; // dormant until the interruption row lands
      S10AbortPanelBuiltAtElapsed = Elapsed;
      S10AbortProofStep = FS10AbortProofTransitions::Advance(
          S10AbortProofStep, /*bAbortProofEnabled=*/true, bAbortedLive, bInLobby, false);
      FS08Trace::Write(TEXT(
          "S10ABORTPROOF authoritative ABORTED row - interruption screen (no victory/defeat is declared)"));
      return;
    case EStep::ScreenShotWait: {
      if (S09ShotDir.IsEmpty()) {
        // No evidence dir: skip the capture, still leave exactly once.
        S10AbortProofStep = FS10AbortProofTransitions::Advance(
            S10AbortProofStep, true, bAbortedLive, bInLobby, /*bEvidenceSettled=*/true);
        return;
      }
      if (!bS10AbortScreenShotTaken) {
        // Let the interruption panel paint many frames first (the 11:47
        // mid-paint lesson from the result screen).
        if (S10AbortPanelBuiltAtElapsed < 0.0f) S10AbortPanelBuiltAtElapsed = Elapsed;
        if (Elapsed < S10AbortPanelBuiltAtElapsed + 2.0f) return;
        bS10AbortScreenShotTaken = true;
        S10AbortScreenShotPath = S09ShotDir / TEXT("s10-aborted-screen.png");
        S10AbortScreenShotAtElapsed = Elapsed;
        FS08Trace::Write(TEXT("S10ABORTPROOF aborted-screen shot (interruption panel painted)"));
        TakeEvidenceShot(S10AbortScreenShotPath);
        return;
      }
      bool bSettled = true;
      if (!S10AbortScreenShotPath.IsEmpty() &&
          !FPaths::FileExists(S10AbortScreenShotPath)) {
        if (S10AbortScreenShotAtElapsed < 0.0f) S10AbortScreenShotAtElapsed = Elapsed;
        bSettled = Elapsed >= S10AbortScreenShotAtElapsed + 12.0f;
        if (bSettled) {
          FS08Trace::Write(TEXT(
              "S10ABORTPROOF screen shot file never appeared - proceeding WITHOUT the shot"));
          S10AbortScreenShotPath.Reset();
        }
      }
      if (bSettled) {
        S10AbortProofStep = FS10AbortProofTransitions::Advance(
            S10AbortProofStep, true, bAbortedLive, bInLobby, /*bEvidenceSettled=*/true);
      }
      return;
    }
    case EStep::LeaveOnce:
      if (!bS10AbortLeaveSent) {
        if (!bAbortedLive) return; // manual interference left Started - stay put
        bS10AbortLeaveSent = true;
        bS09LobbyReturnSent = true; // share the one-send guard + OnLeaveFailed
        FS08Trace::Write(TEXT(
            "S10ABORTPROOF leave sent (one leaveGame - the ONLY command after the abort)"));
        Flow->LeaveRoom();
        return;
      }
      // A failed auto leave needs an explicit manual retry - never a second
      // auto send (the shared guard blocked it; OnLeaveFailed traced the loss).
      if (bS09AutoLeaveRetryBlocked) {
        if (!bS10AbortProofComplete) {
          bS10AbortProofComplete = true;
          FS08Trace::Write(TEXT(
              "S10ABORTPROOF leave FAILED - manual retry required; ending without the lobby proof"));
          FPlatformMisc::RequestExit(false);
        }
        return;
      }
      if (!bInLobby) return; // leaveGame reply drives the stage to Lobby
      S10AbortLobbyNotBeforeElapsed = FMath::Max(Elapsed + 2.0f, ToastUntil + 1.0f);
      S10AbortProofStep = FS10AbortProofTransitions::Advance(
          S10AbortProofStep, true, bAbortedLive, bInLobby, false);
      return;
    case EStep::LobbyShotWait: {
      if (S09ShotDir.IsEmpty()) {
        S10AbortProofStep = FS10AbortProofTransitions::Advance(
            S10AbortProofStep, true, bAbortedLive, bInLobby, /*bEvidenceSettled=*/true);
        break; // straight to the clean exit
      }
      if (!bS10AbortLobbyShotTaken) {
        // Capture only after the 'returning to the lobby' toast CLEARED and
        // Slate settled - the shot must show the clean lobby panel, not the
        // transition overlay (same gate as the S09 lobby shot).
        if (S10AbortLobbyNotBeforeElapsed < 0.0f) {
          S10AbortLobbyNotBeforeElapsed = FMath::Max(Elapsed + 2.0f, ToastUntil + 1.0f);
        }
        if (Elapsed < S10AbortLobbyNotBeforeElapsed) return;
        bS10AbortLobbyShotTaken = true;
        S10AbortLobbyShotPath = S09ShotDir / TEXT("s10-aborted-lobby.png");
        S10AbortLobbyShotAtElapsed = Elapsed;
        FS08Trace::Write(TEXT(
            "S10ABORTPROOF aborted-lobby shot (board torn down by the stage transition)"));
        TakeEvidenceShot(S10AbortLobbyShotPath);
        return;
      }
      bool bSettled = true;
      if (!S10AbortLobbyShotPath.IsEmpty() &&
          !FPaths::FileExists(S10AbortLobbyShotPath)) {
        if (S10AbortLobbyShotAtElapsed < 0.0f) S10AbortLobbyShotAtElapsed = Elapsed;
        bSettled = Elapsed >= S10AbortLobbyShotAtElapsed + 12.0f;
        if (bSettled) {
          FS08Trace::Write(TEXT(
              "S10ABORTPROOF lobby shot file never appeared - proceeding WITHOUT the shot"));
          S10AbortLobbyShotPath.Reset();
        }
      }
      if (bSettled) {
        S10AbortProofStep = FS10AbortProofTransitions::Advance(
            S10AbortProofStep, true, bAbortedLive, bInLobby, /*bEvidenceSettled=*/true);
      } else {
        return;
      }
      break;
    }
    case EStep::Complete:
      return;
  }
  // Lobby evidence settled: exit cleanly once (nothing left to wait for).
  if (S10AbortProofStep == EStep::Complete && !bS10AbortProofComplete) {
    bS10AbortProofComplete = true;
    FS08Trace::Write(TEXT(
        "S10ABORTPROOF complete (ABORTED screen -> one leaveGame -> clean lobby) - exiting"));
    FPlatformMisc::RequestExit(false);
  }
}

void AS08FlowGameMode::TakeS09Shots() {
  if (!bAutoS09 || !Flow.IsValid() || S09ShotDir.IsEmpty()) return;
  // W5b-R: the screen damage number must have painted at its place for >= 2 frames (geom=painted) before the frame;
  // at most 0.6 s later the frame is taken anyway (the number lives 0.9 s) and the trace says so.
  const bool bDamagePainted = !ArtHud.bTagsEnabled || ArtHud.DamageStableFrames >= 2;
  if (!bS09ShotDamage && DamageShotAtElapsed >= 0.0f && Elapsed >= DamageShotAtElapsed &&
      (bDamagePainted || Elapsed >= DamageShotAtElapsed + 0.6f) && !FScreenshotRequest::IsScreenshotRequested()) {
    bS09ShotDamage = true;
    FS08Trace::Write(FString::Printf(TEXT("S09AUTO damage-number shot stableFrames=%d"), ArtHud.DamageStableFrames));
    TakeEvidenceShot(S09ShotDir / TEXT("s09-damage-number.png"));
  }
  if (!bS09ShotDamageCombat && DamageCombatShotAtElapsed >= 0.0f && Elapsed >= DamageCombatShotAtElapsed &&
      (ArtHud.DamageStableFrames >= 2 || Elapsed >= DamageCombatShotDeadline) &&
      !FScreenshotRequest::IsScreenshotRequested()) {
    bS09ShotDamageCombat = true;
    FS08Trace::Write(FString::Printf(TEXT("S09AUTO damage-combat shot fighter=%s stableFrames=%d"),
                                     *ArtHud.DamageFighterId, ArtHud.DamageStableFrames));
    TakeEvidenceShot(S09ShotDir / TEXT("s09-damage-combat.png"));
  }
  const FS08Snapshot& Snap = Flow->GetAppliedSnapshot();
  // Shot 1: first confirmed maneuver settled (begin+submit applied, HUD live).
  if (!bS09ShotHud && ShotHudAtElapsed < 0.0f && S09FirstConfirmSeq >= 0 &&
      Snap.SequenceNumber >= S09FirstConfirmSeq + 1 &&
      FS08Contracts::PendingManeuverId(Snap).IsEmpty()) {
    ShotHudAtElapsed = Elapsed + 1.0f;
  }
  // Run D G-LIVE (MS-AT-30): the opponent move in flight, then its last-move highlight + feed line
  if (!bS09ShotOppMove && ShotOppMoveAtElapsed >= 0.0f && Elapsed >= ShotOppMoveAtElapsed &&
      !FScreenshotRequest::IsScreenshotRequested()) {
    bS09ShotOppMove = true;
    FS08Trace::Write(TEXT("S09AUTO opponent-move shot"));
    TakeEvidenceShot(S09ShotDir / TEXT("s09-opponent-move.png"));
  }
  if (!bS09ShotOppLast && ShotOppLastAtElapsed >= 0.0f && Elapsed >= ShotOppLastAtElapsed &&
      !FScreenshotRequest::IsScreenshotRequested()) {
    bS09ShotOppLast = true;
    FS08Trace::Write(TEXT("S09AUTO opponent-last-move shot"));
    TakeEvidenceShot(S09ShotDir / TEXT("s09-opponent-last-move.png"));
  }
  // Run E G-LIVE: the turn banner (DE-023), the hand-limit toast (DE-024), the source-card slot per owner (DE-026)
  auto TakeOnce = [this](bool& bTaken, float AtElapsed, const TCHAR* Leaf) {
    if (bTaken || AtElapsed < 0.0f || Elapsed < AtElapsed || FScreenshotRequest::IsScreenshotRequested()) return;
    bTaken = true;
    FS08Trace::Write(FString::Printf(TEXT("S09AUTO run-e shot %s"), Leaf));
    TakeEvidenceShot(S09ShotDir / Leaf);
  };
  TakeOnce(bS09ShotBanner, ShotBannerAtElapsed, TEXT("s09-turn-banner.png"));
  TakeOnce(bS09ShotHint, ShotHintAtElapsed, TEXT("s09-hand-limit-hint.png"));
  TakeOnce(bS09ShotSlotOpp, ShotSlotOppAtElapsed, TEXT("s09-card-slot-opp.png"));
  TakeOnce(bS09ShotSlotOwn, ShotSlotOwnAtElapsed, TEXT("s09-card-slot-own.png"));
  TakeOnce(bS09ShotStamp, ShotStampAtElapsed, TEXT("s09-no-defense-stamp.png"));  // run I acceptance (AB-8)
  TakeS09DeckPanelShots();
  if (!bS09ShotHud && ShotHudAtElapsed >= 0.0f && Elapsed >= ShotHudAtElapsed) {
    bS09ShotHud = true;
    TakeEvidenceShot(S09ShotDir / TEXT("s09-hud-after-first-maneuver.png"));
  }
  // Shot 2: the discard draft is open with the overlay visible.
  if (!bS09ShotDiscard && ShotDiscardAtElapsed < 0.0f &&
      CommandUi.Mode == ES09CommandMode::DiscardDraft) {
    ShotDiscardAtElapsed = Elapsed + 1.0f;
  }
  if (!bS09ShotDiscard && ShotDiscardAtElapsed >= 0.0f && Elapsed >= ShotDiscardAtElapsed) {
    bS09ShotDiscard = true;
    S09ShotDiscardPath = S09ShotDir / TEXT("s09-discard-open.png");
    TakeEvidenceShot(S09ShotDiscardPath);
  }
}

// ---- demo drive ----------------------------------------------------------

void AS08FlowGameMode::RunAutoManeuver() {
  if (!Flow.IsValid() || !BoardActor) return;
  // S10/GD-040: never attempt a maneuver in an interrupted room - the gate
  // would reject it every poll tick (blocked-trace spam in the live run).
  if (Flow->IsRoomAborted()) return;
  // MS-R-62 / RK-13: the demo driver goes through the S09 draft - a pre-draft
  // of one hero step (src=auto), beginManeuver, the snapshot with the
  // pendingManeuver carries it into the draft, Tick confirms it. The demo gate
  // stays begin + 1, maneuver + 1 (ManeuverStartSeq + 2, FS09MoveInput::
  // AutoManeuverSettled).
  if (CommandUi.Mode != ES09CommandMode::None) return;
  FString HeroId;
  FIntPoint Target;
  // M1: with -S08ManeuverPlan the hero step is optional - a hero boxed in by
  // its own sidekicks (the Cobble 5x6 opening) begins without a pre-draft and
  // the plan fills the draft (sidekicks first). Without the flag: unchanged.
  const bool bHeroStep = FS09MoveInput::AutoManeuverTarget(CommandUi, MatchState.BoardModel, MatchState.Fighters, HeroId, Target);
  if (!FS09MoveInput::AutoManeuverBegins(bHeroStep, AutoManeuverPlan)) return;
  const FS08Snapshot& Snap = Flow->GetAppliedSnapshot();
  bool bPreDraft = true;
  if (bHeroStep) {
    const ES09InputSource PreviousSource = CommandUi.DraftSource;
    CommandUi.DraftSource = ES09InputSource::Auto;
    bool bUnchanged = false;
    bPreDraft = CommandUi.InspectFighter(HeroId, Snap, MatchState.BoardModel, MatchState.Fighters) &&
                CommandUi.SetPreDraft(HeroId, Target.X, Target.Y, Snap, MatchState.BoardModel, MatchState.Fighters, bUnchanged);
    CommandUi.DraftSource = PreviousSource;
  } else if (!bAutoManeuverNoStepTraced) {
    bAutoManeuverNoStepTraced = true;
    FS08Trace::Write(FString::Printf(TEXT("AUTO maneuver plan=%s: the hero has no free step - begin without a pre-draft"),
                                     *AutoManeuverPlan.ToLower()));
  }
  FString Reason;
  if (!bPreDraft || !CommandUi.CanBeginManeuver(Snap, Reason) || !Flow->BeginManeuver()) {
    CommandUi.ClearPreDraft();
    FS08Trace::Write(FString::Printf(TEXT("AUTO maneuver not begun (%s) - retry on the next poll"),
                                     Reason.IsEmpty() ? *CommandUi.LastReason.Describe() : *Reason));
    return;
  }
  NoteActionChosen(TEXT("maneuver"));  // DE-023 (01 F-12)
  BoardActor->SetSelectedFighter(CommandUi.SelectedFighterId, CommandUi.ReachableCells);
  Toast = bHeroStep ? FString::Printf(TEXT("AUTO maneuver: %s -> %s (through the draft)"), *HeroId,
                                      *MatchState.BoardModel.CellLabel(Target.X, Target.Y))
                    : FString::Printf(TEXT("AUTO maneuver: plan %s (through the draft)"), *AutoManeuverPlan.ToLower());
  ToastUntil = Elapsed + 5.0f;
  bAutoManeuverDone = true; // one shot only; WS/HTTP dedupe proven by traces
  bAutoManeuverAwaitDraft = true;
  ManeuverStartSeq = Snap.SequenceNumber;
}
