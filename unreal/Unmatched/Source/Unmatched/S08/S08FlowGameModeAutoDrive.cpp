// GD-033 / GD-034 / GD-035 packaged S09 auto-play driver (RunS09Auto).
#include "S08FlowGameMode.h"
#include "S08TraceLog.h"
#include "Misc/Paths.h"
#include "UnrealClient.h"

// ---- GD-033 auto drive -----------------------------------------------------

namespace S08GmAutoDrive {
// One step for FighterId into a reachable board neighbour (a linked space on
// an original map, the orthogonal cells +X/-X/+Y/-Y on a grid). A fighter
// whose every neighbour is taken (2026-10-04, real boards only: Medusa opens
// on Marmoreal M13 boxed in by her own Harpies) gets the nearest legal
// endpoint within its movement instead - allies pass-through; fewest steps,
// then lower Y, then lower X - traced 'S09AUTO step fallback'. Returns false
// when nothing is legal.
bool StepOneCell(FS09CommandUi& Ui, const FS08Snapshot& Snap, const FS08BoardModel& Board,
                 const TArray<FS08BoardFighter>& Fighters, const FString& FighterId) {
  Ui.SelectFighter(FighterId, Snap, Board, Fighters);
  const FS08BoardFighter* Fighter = nullptr;
  for (const FS08BoardFighter& Entry : Fighters) {
    if (Entry.Id == FighterId) Fighter = &Entry;
  }
  if (!Fighter) return false;
  const int32 Movement = FS08BoardModel::FighterMovement(*Fighter);
  auto HasOkZeroBoostMove = [&Ui, &FighterId]() -> bool {
    for (const FS09DraftMove& Move : Ui.Moves) {
      if (Move.FighterId == FighterId) {
        return Move.Status == ES09DraftMoveStatus::Ok && Move.RequiredBoost == 0;
      }
    }
    return false;
  };
  auto TryZeroBoostDest = [&](int32 DestX, int32 DestY) -> bool {
    if (DestX == Fighter->X && DestY == Fighter->Y) return false;
    // BUG-LIVE-01: pre-validate 0-boost reachability on directed MovementNeighbours before mutating Ui.Moves / Undo.
    TArray<FIntPoint> Path;
    if (!FS08BoardModel::BuildManeuverPath(Board, Fighters, FighterId, Movement, DestX, DestY, Path)) {
      return false;
    }
    FString Reason;
    if (!Ui.SetDestination(FighterId, DestX, DestY, Snap, Board, Fighters, Reason)) {
      return false;
    }
    if (!HasOkZeroBoostMove()) {
      // SetDestination can return true with Status == NeedBoost (e.g. multi-fighter draft detour);
      // rollback cleanly so ConfirmDraft never stalls on an unboostable NeedBoost move.
      Ui.ClearMove(FighterId, Board, Fighters);
      return false;
    }
    return true;
  };

  // BUG-LIVE-01: traverse directed outgoing MovementNeighbours (never undirected incoming one-way links like SW27->SW20).
  for (const FIntPoint& Next : Board.MovementNeighbours(FIntPoint(Fighter->X, Fighter->Y), Fighter)) {
    if (TryZeroBoostDest(Next.X, Next.Y)) {
      return true;
    }
  }
  struct FStepCandidate {
    int32 Steps;
    int32 X;
    int32 Y;
  };
  TArray<FStepCandidate> Candidates;
  for (const uint64 Key : FS08BoardModel::ComputeReachableCells(Board, Fighters, FighterId, Movement)) {
    const int32 X = static_cast<int32>(static_cast<uint32>(Key >> 32));
    const int32 Y = static_cast<int32>(static_cast<uint32>(Key & 0xffffffffull));
    if (X == Fighter->X && Y == Fighter->Y) continue;
    TArray<FIntPoint> Path;
    if (!FS08BoardModel::BuildManeuverPath(Board, Fighters, FighterId, Movement, X, Y, Path)) continue;
    Candidates.Add({Path.Num(), X, Y});
  }
  Candidates.Sort([](const FStepCandidate& A, const FStepCandidate& B) {
    if (A.Steps != B.Steps) return A.Steps < B.Steps;
    return A.Y != B.Y ? A.Y < B.Y : A.X < B.X;
  });
  for (const FStepCandidate& Candidate : Candidates) {
    if (TryZeroBoostDest(Candidate.X, Candidate.Y)) {
      FS08Trace::Write(FString::Printf(
          TEXT("S09AUTO step fallback fighter=%s from=%s to=%s steps=%d allowance=%d (no free neighbour)"), *FighterId,
          *Board.CellLabel(Fighter->X, Fighter->Y), *Board.CellLabel(Candidate.X, Candidate.Y), Candidate.Steps,
          Movement));
      return true;
    }
  }
  return false;
}
}  // namespace S08GmAutoDrive

void AS08FlowGameMode::RunS09Auto() {
#if !UE_BUILD_SHIPPING
  if (Tourney.IsValid()) return;
#endif
  if (!bAutoS09 || !Flow.IsValid()) return;
  // S10/GD-040 opt-in: the -S10AbortProof drive owns the WHOLE post-abort
  // tail. Without this carve-out the S09 result tail would fire from the
  // Lobby (the abort leave sets bS09LobbyReturnSent via the shared guard) and
  // shoot/exit its GAME_OVER flow over an interrupted match - an abort must
  // never drive the result path.
  if (bS10AbortProof && (Flow->IsRoomAborted() || bS10AbortLeaveSent)) return;
  // GD-036: the result tail must keep ticking AFTER the lobby return - the
  // leaveGame reply flips the stage to Lobby, and without this carve-out the
  // driver dies at its first stage gate with the lobby shot never taken and
  // the early exit never firing (the client then idles to -S08ExitAfter).
  const ES08Stage S09AutoStage = Flow->GetStage();
  const bool bTerminalTail = S09AutoStage == ES08Stage::Lobby && bS09LobbyReturnSent;
  if (S09AutoStage != ES08Stage::Started && !bTerminalTail) return;
  // S10/GD-040: the interrupted-room screen holds no gameplay for the driver
  // - every command gate rejects with the interruption reason, and the
  // per-tick decision tail flooded the log with repeated "blocked" traces in
  // the live ABORTED run. Leave (the only live action) is never a blind
  // gameplay send.
  if (S09AutoStage == ES08Stage::Started && Flow->IsRoomAborted()) return;
  if (Flow->IsManeuverInFlight()) return;
#if !UE_BUILD_SHIPPING
  if (Flow->GetLastCommandRejectSerial() != S09LastRejectSerial) {
    S09LastRejectSerial = Flow->GetLastCommandRejectSerial();
    if (FS09AutoDraftTransitions::ApplyAutoRejectBackoff(
            Flow->GetLastCommandRejectTag(), Flow->WasLastCommandRejectRateLimited(),
            Flow->WasLastCommandRejectConflict(), Elapsed, S09PendingAutoBudget, S09AutoBackoffUntilSec)) {
      FS08Trace::Write(FString::Printf(
          TEXT("S09AUTO backoff %.1fs after %s (%s)"),
          FS09AutoDraftTransitions::RateLimitBackoffSec,
          *Flow->GetLastCommandRejectTag(),
          Flow->WasLastCommandRejectRateLimited() ? TEXT("rate-limit") : TEXT("conflict")));
    }
  }
  if (Elapsed < S09AutoBackoffUntilSec) return;
#endif
  if (Elapsed < NextCommandAt) return;
  // Run F G-LIVE (DE-024 tail): the hand-limit toast closes with the turn - hold the next command (bounded) until its
  // frame is asked for, or the end of the turn takes the toast away before the frame (run E: < 0.4 s on screen).
  if (ShotHintAtElapsed >= 0.0f && !bS09ShotHint && Elapsed < ShotHintAtElapsed + 1.0f) return;
  // Hold every follow-up command until the requested combat-result shot hit
  // the disk (bounded): the frame is captured a few ticks after the request,
  // and the next draft would repaint the command panel into that frame.
  if (bS09ShotResult && !S09ShotResultPath.IsEmpty() &&
      !FPaths::FileExists(S09ShotResultPath)) {
    if (ShotResultAtElapsed < 0.0f || Elapsed < ShotResultAtElapsed + 12.0f) return;
    FS08Trace::Write(TEXT("S09AUTO result shot file never appeared - proceeding WITHOUT the shot"));
    S09ShotResultPath.Reset();
  }
  const FS08Snapshot& Snap = Flow->GetAppliedSnapshot();
  // Accepted leave clears the old applied snapshot before the lobby shot.
  // Keep driving the terminal tail from the explicit Lobby/leave marker.
  if (bTerminalTail || Snap.Phase == TEXT("GAME_OVER")) {
    DriveS09ResultFlow(); // GD-036: result evidence + lobby return + early exit
    return;
  }
  if (static_cast<int32>(CommandUi.Mode) != LastAutoMode) {
    LastAutoMode = static_cast<int32>(CommandUi.Mode);
    FS08Trace::Write(FString::Printf(
        TEXT("S09AUTO drive mode=%d plan=[%s] phase=%s turn=%s"),
        static_cast<int32>(CommandUi.Mode), *FString::Join(S09CombatPlan, TEXT("+")),
        *Snap.Phase, *Snap.CurrentTurnPlayerId));
  }

  // Own-turn boundary: a turn count we have not seen while it is our move.
  if (Hud.bViewerTurn && Snap.TurnCount != LastSeenTurnCount) {
    LastSeenTurnCount = Snap.TurnCount;
    ++OwnTurnIndex;
    FS08Trace::Write(FString::Printf(TEXT("S09AUTO own turn #%d (turnCount=%d)"), OwnTurnIndex,
                                     Snap.TurnCount));
  }

  // ---- GD-034 combat auto-drive (plan tokens from -S09Combat=) ----
  auto HasPlan = [this](const TCHAR* Token) {
    for (const FString& Entry : S09CombatPlan) {
      if (Entry == Token) return true;
    }
    return false;
  };
  // Episode boundary for the bounded pending retries: leaving PendingChoice
  // means the head CLOSED (authoritative resolve/decline). A re-opened head
  // may REUSE the same stable id (the Medusa ability re-arms on every attack)
  // - without this reset three SUCCESSFUL cycles of one id tripped the
  // "stayed open" hold and actually stranded the fresh head (S09 10:29 run).
  if (CommandUi.Mode != ES09CommandMode::PendingChoice) {
    S09PendingAutoBudget.Observe(FString());
  }
#if !UE_BUILD_SHIPPING
  if (CommandUi.Mode != ES09CommandMode::CombatResolve) {
    S09ResolveAutoBudget.Observe(FString());
    S09ResolveStaggerKey.Reset();
  }
#endif
  if (CommandUi.Mode == ES09CommandMode::CombatDefense) {
    // Bounded UI-capture wait (GD-034): hold for the file up to 12s after the
    // request, then proceed WITHOUT it and say so - never wait forever.
    if (!S09ShotDefensePath.IsEmpty() && !FPaths::FileExists(S09ShotDefensePath)) {
      if (ShotDefenseAtElapsed < 0.0f || Elapsed < ShotDefenseAtElapsed + 12.0f) return;
      FS08Trace::Write(TEXT("S09AUTO defense shot file never appeared - proceeding WITHOUT the shot"));
      S09ShotDefensePath.Reset();
    }
    // Run D G-LIVE: a frame requested earlier in this frame (e.g. the damage number) would be replaced by the
    // defense-window request and never written - the defense waits one frame for it (the window stays open).
    if (!S09ShotDir.IsEmpty() && !bS09ShotDefense && FScreenshotRequest::IsScreenshotRequested()) return;
    if (HasPlan(TEXT("nodefense"))) {
      if (!S09ShotDir.IsEmpty() && !bS09ShotDefense) {
        bS09ShotDefense = true;
        S09ShotDefensePath = S09ShotDir / TEXT("s09-combat-defense-open.png");
        ShotDefenseAtElapsed = Elapsed;
        FS08Trace::Write(TEXT("S09AUTO defense-window shot"));
        TakeEvidenceShot(S09ShotDefensePath);
        return;
      }
      FS08Trace::Write(TEXT("S09AUTO no-defense"));
      NoDefenseCommand();
    } else if (HasPlan(TEXT("defend"))) {
      if (!S09ShotDir.IsEmpty() && !bS09ShotDefense) {
        bS09ShotDefense = true;
        S09ShotDefensePath = S09ShotDir / TEXT("s09-combat-defense-open.png");
        ShotDefenseAtElapsed = Elapsed;
        FS08Trace::Write(TEXT("S09AUTO defense-window shot"));
        TakeEvidenceShot(S09ShotDefensePath);
        return;
      }
      if (HoldUmExitDefense()) return;  // VS-3 exit frame «окно защиты» (-S08ExitShots)
      // AU-S6 'slowdefense': the first defense holds until the last seconds of the server window
      if (HasPlan(TEXT("slowdefense")) && !bS09SlowDefenseDone && CommandUi.Combat.bHasTimeoutAt) {
        const double Left = CommandUi.Combat.SecondsUntilDeadline();
        if (Left > 3.5) {
          if (!bS09SlowDefenseTraced) {
            bS09SlowDefenseTraced = true;
            FS08Trace::Write(FString::Printf(TEXT("S09AUTO defense held for the deadline (%.0fs left)"), Left));
          }
          return;
        }
        bS09SlowDefenseDone = true;
        FS08Trace::Write(FString::Printf(TEXT("S09AUTO defense released at %.1fs left"), Left));
      }
      // First legal defense card for the attacked fighter.
      const FS09PlayerPanel* Own = Hud.ViewerPanel();
      if (!Own) return;
      bool bPicked = false;
      FString Reason;
      // AU-S6 'feint': Feint first when it is legal (it cancels the attack card and its boost)
      if (HasPlan(TEXT("feint"))) {
        for (const FS09CardView& Card : Own->Cards) {
          if (!Card.bHidden && Card.Name == TEXT("Feint") &&
              CommandUi.ToggleDefenseCard(Card.InstanceId, Snap, MatchState.Fighters, Reason)) {
            bPicked = true;
            FS08Trace::Write(TEXT("S09AUTO defense card picked (Feint)"));
            break;
          }
        }
      }
      for (const FS09CardView& Card : Own->Cards) {
        if (bPicked) break;
        if (!Card.bHidden &&
            CommandUi.ToggleDefenseCard(Card.InstanceId, Snap, MatchState.Fighters, Reason)) {
          bPicked = true;
          FS08Trace::Write(TEXT("S09AUTO defense card picked"));
          break;
        }
      }
      if (!bPicked) {
        FS08Trace::Write(TEXT("S09AUTO no legal defense card - falling back to no-defense"));
        NoDefenseCommand();
        return;
      }
      ConfirmCombat();
    }
    return; // window belongs to a human otherwise
  }
  if (CommandUi.Mode == ES09CommandMode::CombatResolve) {
    // Reveal-state capture (GD-033): after the reveal the resolve window
    // shows BOTH committed cards + values; grab it before anyone resolves.
    if (!S09ShotDir.IsEmpty() && CommandUi.Combat.bRevealed && !bS09ShotResolveRevealed) {
      bS09ShotResolveRevealed = true;
      S09ShotResolveRevealedPath = S09ShotDir / TEXT("s09-combat-resolve-revealed.png");
      ShotResolveAtElapsed = Elapsed; // fresh 12s budget for THIS capture
      FS08Trace::Write(TEXT("S09AUTO resolve-revealed shot"));
      TakeEvidenceShot(S09ShotResolveRevealedPath);
      return;
    }
    if (!S09ShotResolveRevealedPath.IsEmpty() &&
        !FPaths::FileExists(S09ShotResolveRevealedPath)) {
      if (ShotResolveAtElapsed < 0.0f) ShotResolveAtElapsed = Elapsed;
      if (Elapsed < ShotResolveAtElapsed + 12.0f) return;
      FS08Trace::Write(TEXT("S09AUTO resolve-revealed shot file never appeared - proceeding WITHOUT the shot"));
      S09ShotResolveRevealedPath.Reset();
    }
    // The other seat's pending head blocks resolve HERE too (the same server
    // gate 'Resolve the pending choice first') - capture the blocked resolve
    // window once per head so evidence covers the non-owning seat during the
    // owner's reveal pause (BOOST_CHOICE hold).
    if (CommandUi.PendingQueue.Num() > 0) {
      const FString BlockedType = CommandUi.PendingQueue[0].Type;
      const FString BlockedKey =
          FString::Printf(TEXT("blocked:%s:%s"), *BlockedType,
                          *CommandUi.PendingQueue[0].Id);
      if (!S09ShotDir.IsEmpty() && !S09PendingShotKeys.Contains(BlockedKey)) {
        S09PendingShotKeys.Add(BlockedKey);
        S09ShotBlockedPath =
            S09ShotDir / FString::Printf(TEXT("s09-resolve-blocked-%s.png"), *BlockedType);
        ShotBlockedAtElapsed = Elapsed;
        FS08Trace::Write(FString::Printf(
            TEXT("S09AUTO resolve-blocked shot (type=%s)"), *BlockedType));
        TakeEvidenceShot(S09ShotBlockedPath);
        return;
      }
      if (!S09ShotBlockedPath.IsEmpty() &&
          !FPaths::FileExists(S09ShotBlockedPath)) {
        if (ShotBlockedAtElapsed < 0.0f || Elapsed < ShotBlockedAtElapsed + 12.0f) return;
        FS08Trace::Write(TEXT("S09AUTO resolve-blocked shot file never appeared - proceeding WITHOUT the shot"));
        S09ShotBlockedPath.Reset();
      }
      // BUG-LIVE-03: never fall through to auto-resolveCombat while any combat pending choice is open.
      return;
    }
    if (CommandUi.Combat.bRevealed) {
      // The reveal already ran server-side (this seat's earlier resolve, or
      // the other seat's): the combat is completing - a second resolveCombat
      // from here would only produce a spurious server rejection.
      return;
    }
    if (HasPlan(TEXT("resolve"))) {
      if (!S09ShotDir.IsEmpty() && !bS09ShotResolve) {
        bS09ShotResolve = true;
        S09ShotResolvePath = S09ShotDir / TEXT("s09-combat-resolve-window.png");
        FS08Trace::Write(TEXT("S09AUTO resolve-window shot"));
        TakeEvidenceShot(S09ShotResolvePath);
        return;
      }
      if (!S09ShotResolvePath.IsEmpty() && !FPaths::FileExists(S09ShotResolvePath)) {
        if (ShotResolveAtElapsed < 0.0f) ShotResolveAtElapsed = Elapsed;
        if (Elapsed < ShotResolveAtElapsed + 12.0f) return;
        FS08Trace::Write(TEXT("S09AUTO resolve shot file never appeared - proceeding WITHOUT the shot"));
        S09ShotResolvePath.Reset();
      }
#if !UE_BUILD_SHIPPING
      const FString CombatBudgetKey = FString::Printf(TEXT("%d:%s|%s"), Snap.SequenceNumber,
                                                      *CommandUi.Combat.AttackerId,
                                                      *CommandUi.Combat.TargetFighterId);
      const bool bIsJoiner =
          bAutoS09Boost || (!Flow->GetRoom().HostId.IsEmpty() && !Flow->GetRoom().IsHost(ViewerIdNow()));
      const bool bIsVsAi = Flow->IsVsAiRoom();
      const bool bHasPending = CommandUi.PendingQueue.Num() > 0;
      if (!FS09AutoDraftTransitions::TryAutoResolveCombat(
              CombatBudgetKey, Elapsed, bIsJoiner, S09ResolveAutoBudget, S09ResolveStaggerKey,
              S09ResolveStaggerUntilSec, S09AutoBackoffUntilSec, bIsVsAi, bHasPending)) {
        if (S09ResolveAutoBudget.Exhausted() && S09ResolveExhaustedTraceKey != CombatBudgetKey) {
          S09ResolveExhaustedTraceKey = CombatBudgetKey;
          FS08Trace::Write(FString::Printf(
              TEXT("S09AUTO resolve retries exhausted for %s (%d dispatched) - holding (bounded)"),
              *CombatBudgetKey, S09ResolveAutoBudget.Max));
        }
        return;
      }
      FString ResolveGateReason;
      if (!CommandUi.CanResolveCombat(Snap, ResolveGateReason) || !Flow->CanIssueCombatCommand(ResolveGateReason)) {
        return;
      }
      FS08Trace::Write(TEXT("S09AUTO resolve"));
      ResolveCombatCommand();
      FS09AutoDraftTransitions::NoteAutoResolveDispatched(Elapsed, S09ResolveAutoBudget, S09AutoBackoffUntilSec);
#else
      FS08Trace::Write(TEXT("S09AUTO resolve"));
      ResolveCombatCommand();
#endif
    }
    return;
  }
  if (CommandUi.Mode == ES09CommandMode::PendingChoice) {
    // GD-035: auto-answer ANY viewer-owned queue head so the two-client
    // pipeline cannot stall. Deterministic first-legal pick per type;
    // optional heads with no legal pick decline.
    const FString& Type = CommandUi.PendingChoice.Type;
    // One shot per distinct head VARIETY (type + stage + mode): the first
    // CHOOSE_SPACE head AND its stage-2 replacement both land in evidence
    // (s09-pending-<TYPE>[-sN][-MODE].png), not just the first head ever.
    if (!S09ShotDir.IsEmpty()) {
      const FString ShotKey = FString::Printf(TEXT("%s:%d:%s"), *Type,
                                              CommandUi.PendingChoice.Stage,
                                              *CommandUi.PendingChoice.Mode);
      // DE-031 (run F G-LIVE): one capture at a time - a second request in the same frame replaced the damage-number
      // frame asked a tick earlier (its 'SHOT captured ... saved=1' never came and the provenance gate failed)
      if (!S09PendingShotKeys.Contains(ShotKey) && FScreenshotRequest::IsScreenshotRequested()) return;
      if (!S09PendingShotKeys.Contains(ShotKey)) {
        S09PendingShotKeys.Add(ShotKey);
        FString ShotName = FString::Printf(TEXT("s09-pending-%s"), *Type);
        if (CommandUi.PendingChoice.Stage > 1) {
          ShotName += FString::Printf(TEXT("-s%d"), CommandUi.PendingChoice.Stage);
        }
        if (!CommandUi.PendingChoice.Mode.IsEmpty()) {
          ShotName += TEXT("-") + CommandUi.PendingChoice.Mode;
        }
        S09ShotPendingPath = S09ShotDir / (ShotName + TEXT(".png"));
        ShotPendingAtElapsed = Elapsed;
        FS08Trace::Write(FString::Printf(
            TEXT("S09AUTO pending-open shot (type=%s stage=%d mode=%s)"), *Type,
            CommandUi.PendingChoice.Stage, *CommandUi.PendingChoice.Mode));
        TakeEvidenceShot(S09ShotPendingPath);
        return;
      }
    }
    if (!S09ShotPendingPath.IsEmpty() && !FPaths::FileExists(S09ShotPendingPath)) {
      if (ShotPendingAtElapsed < 0.0f || Elapsed < ShotPendingAtElapsed + 12.0f) return;
      FS08Trace::Write(TEXT("S09AUTO pending shot file never appeared - proceeding WITHOUT the shot"));
      S09ShotPendingPath.Reset();
    }
    if (HoldUmExitPending()) return;  // VS-4 exit frame «свёрнуто» (-S08ExitShots, set D)
    if (Type == TEXT("BOOST_CHOICE")) {
      // GD-033: hold the boost answer a few seconds - an instant reply closes
      // the post-reveal pause before the OTHER seat's reveal capture frame
      // lands. Per-head hold; the pending deadlines dwarf 4s.
      if (S09BoostHoldKey != CommandUi.PendingChoice.Id) {
        S09BoostHoldKey = CommandUi.PendingChoice.Id;
        S09BoostHoldUntil = Elapsed + 4.0f;
        FS08Trace::Write(TEXT("S09AUTO boost choice - holding 4s for the other seat's reveal capture"));
      }
      if (Elapsed < S09BoostHoldUntil) return;
    }
    FString Reason;
    bool bPicked = false;
    const FS09PlayerPanel* Own = Hud.ViewerPanel();
    if (Type == TEXT("MOVE") || Type == TEXT("PLACE") || Type == TEXT("CHOOSE_SPACE")) {
      TArray<FString> LegalFighters;
      CommandUi.PendingLegalFighters(MatchState.Fighters, LegalFighters);
      if ((Type == TEXT("MOVE") || Type == TEXT("PLACE")) && LegalFighters.Num() > 0) {
        for (const FString& FighterId : LegalFighters) {
          if (!CommandUi.SelectPendingFighter(FighterId, Snap, MatchState.Fighters, Reason)) continue;
          const TSet<uint64> CellSet =
              CommandUi.ComputePendingCells(Snap, MatchState.BoardModel, MatchState.Fighters);
          TArray<uint64> Cells = CellSet.Array();
          if (HasPlan(TEXT("storms"))) {
            // AU-S6: a real move (the forced move of an enemy figure is the BRD-PUSH proof) - cells away first
            const FS08BoardFighter* Me =
                MatchState.Fighters.FindByPredicate([&FighterId](const FS08BoardFighter& F) { return F.Id == FighterId; });
            if (Me) {
              const uint64 Here = FS08BoardModel::CellKey(Me->X, Me->Y);
              Cells.StableSort([Here](const uint64& A, const uint64& B) { return A != Here && B == Here; });
            }
          }
          for (const uint64& Key : Cells) {
            const int32 X = static_cast<int32>(Key >> 32);
            const int32 Y = static_cast<int32>(Key & 0xFFFFFFFF);
            if (CommandUi.SelectPendingCell(X, Y, Snap, MatchState.BoardModel, MatchState.Fighters, Reason)) {
              bPicked = true;
              break;
            }
          }
          if (bPicked) break;
          // Fighter without a legal cell: skip it (a later pending may revive).
          CommandUi.PendingFighterId.Reset();
        }
      } else {
        // CHOOSE_SPACE (both stages): first legal cell.
        const TSet<uint64> Cells =
            CommandUi.ComputePendingCells(Snap, MatchState.BoardModel, MatchState.Fighters);
        for (const uint64& Key : Cells) {
          const int32 X = static_cast<int32>(Key >> 32);
          const int32 Y = static_cast<int32>(Key & 0xFFFFFFFF);
          if (CommandUi.SelectPendingCell(X, Y, Snap, MatchState.BoardModel, MatchState.Fighters, Reason)) {
            bPicked = true;
            break;
          }
        }
      }
    } else if (Type == TEXT("TARGET_FIGHTER")) {
      TArray<FString> LegalFighters;
      CommandUi.PendingLegalFighters(MatchState.Fighters, LegalFighters);
      for (const FString& FighterId : LegalFighters) {
        if (CommandUi.SelectPendingFighter(FighterId, Snap, MatchState.Fighters, Reason)) {
          bPicked = true;
          break;
        }
      }
    } else if (Type == TEXT("CHOOSE_ONE")) {
      if (CommandUi.SelectPendingOption(0, Reason)) bPicked = true;
    } else if (CommandUi.PendingChoice.IsRevealedCardChoice() || Type == TEXT("DISCARD_CARDS") ||
               Type == TEXT("BOOST_CHOICE")) {
      // Exact-count card head: the picks must ACCUMULATE the required number
      // of distinct ids BEFORE one confirm (the old single-card probe could
      // never satisfy value > 1 - every confirm failed and un-picked). The
      // legality gates stay server-side + ConfirmPendingChoice; this driver
      // only orders the ids.
      TArray<FString> Pool;
      int32 Need = 0;
      const bool bFlexible = CommandUi.PendingChoice.bFlexibleCardCount || CommandUi.PendingChoice.bDiscardForValue;
      if (CommandUi.PendingCardPickPlan(Snap, Pool, Need)) {
        const int32 TargetMin = bFlexible ? FMath::Min(1, Need) : Need;
        if (Pool.Num() >= TargetMin) {
          // TBUG-009: clear stale picks before toggling so a retry after STATE_CHANGED never untoggles back to 0 chosen.
          FS09AutoDraftTransitions::ResetStalePendingCardPicks(CommandUi.PendingCardIds);
          TArray<FString> PickedIds;
          const int32 Want = FMath::Min(Need, Pool.Num());
          for (const FString& Id : Pool) {
            if (PickedIds.Num() >= Want) break;
            if (CommandUi.TogglePendingCard(Id, Snap, Reason)) PickedIds.Add(Id);
          }
          const bool bCountOk = bFlexible ? (PickedIds.Num() >= TargetMin && PickedIds.Num() <= Need)
                                          : (PickedIds.Num() == Need);
          if (bCountOk) {
            FS09PendingChoiceCommand Probe;
            if (CommandUi.ConfirmPendingChoice(Snap, false, Probe, Reason)) {
              bPicked = true;
            } else {
              const FString PickFail = Reason;
              for (const FString& Id : PickedIds) {
                CommandUi.TogglePendingCard(Id, Snap, Reason); // un-pick
              }
              // Once per head: a stable confirm rejection would re-log on every
              // tick otherwise (the same rate limit the stuck branch uses).
              if (S09PendingWaitTraceKey != CommandUi.PendingChoice.Id) {
                S09PendingWaitTraceKey = CommandUi.PendingChoice.Id;
                FS08Trace::Write(FString::Printf(
                    TEXT("S09AUTO pending pick plan rejected by confirm (type=%s): %s"),
                    *Type, *PickFail));
              }
            }
          } else {
            for (const FString& Id : PickedIds) {
              CommandUi.TogglePendingCard(Id, Snap, Reason); // un-pick
            }
          }
        }
      }
    } else {
      FS08Trace::Write(FString::Printf(
          TEXT("S09AUTO pending type %s has no auto driver - waiting"), *Type));
      return;
    }
    if (bPicked) {
      // Bounded retries: the SAME head still being open after several
      // ACTUALLY DISPATCHED answers means the server keeps rejecting the
      // answer (or the mutation is lost) - stop, log ONCE, let the head stay
      // visibly blocked for the report instead of flooding retries.
      // S10 review P1(1): the budget is consumed ONLY on a real dispatch - a
      // gate-blocked tick (stream reconnecting, recovery lock) leaves the
      // budget intact, so four blocked ticks can no longer permanently hold
      // a head that was never answered.
      S09PendingAutoBudget.Observe(CommandUi.PendingChoice.Id);
      if (S09PendingAutoBudget.Exhausted()) {
        if (S09PendingWaitTraceKey != CommandUi.PendingChoice.Id) {
          S09PendingWaitTraceKey = CommandUi.PendingChoice.Id;
          FS08Trace::Write(FString::Printf(
              TEXT("S09AUTO pending head %s stayed open after %d dispatched auto-answers (type=%s) - holding (bounded)"),
              *CommandUi.PendingChoice.Id, S09PendingAutoBudget.Max, *Type));
        }
        return;
      }
      if (FS09AutoDraftTransitions::PendingAutoAnswer(ConfirmCombat(),
                                                     S09PendingAutoBudget)) {
        FS08Trace::Write(FString::Printf(
            TEXT("S09AUTO pending picked (type=%s stage=%d)"), *Type,
            CommandUi.PendingChoice.Stage));
      }
      // Gate-blocked send: no attempt counted, no mode change, no "sent"
      // trace - the pick stays intact and the next tick retries.
    } else if (CommandUi.PendingChoice.bOptional) {
      // Same once-per-head rate limit as the stuck branch: a rejected decline
      // used to re-log on every tick until the server deadline closed it.
      if (CommandUi.PendingChoice.Id != S09PendingWaitTraceKey) {
        S09PendingWaitTraceKey = CommandUi.PendingChoice.Id;
        FS08Trace::Write(FString::Printf(TEXT("S09AUTO pending declined (type=%s)"), *Type));
      }
      DeclinePendingChoiceCommand();
    } else {
      // Mandatory head with no legal pick: log ONCE per head id (the stuck
      // choice stays visibly blocked; the old per-tick line flooded a 9.7 MB
      // trace in the GD-035 capture).
      const FString WaitKey = CommandUi.PendingChoice.Id;
      if (WaitKey != S09PendingWaitTraceKey) {
        S09PendingWaitTraceKey = WaitKey;
        FS08Trace::Write(FString::Printf(
            TEXT("S09AUTO mandatory pending without a legal pick (type=%s id=%s) - waiting"),
            *Type, *WaitKey));
      }
    }
    return;
  }
  // Run F G-LIVE (-S09SchemeQuiet): no new action until the quiet after the own scheme is over.
  if (Elapsed < S09SchemeQuietUntil) return;
  // attack plan: strike the first legal adjacent pair before maneuvering.
  if (HasPlan(TEXT("attack")) && Hud.bViewerTurn && CommandUi.Mode == ES09CommandMode::None &&
      (Snap.Phase == TEXT("ACTION_MANEUVER") || Snap.Phase == TEXT("ACTION_ATTACK")) &&
      FS08Contracts::PendingManeuverId(Snap).IsEmpty() && Hud.ActionsRemaining > 0) {
    // S10 review P1(5): bounded per-turn attack retries. Every definitive
    // server rejection of a dispatched attack (OnCommandRejected -> the
    // handler below) closes the draft and counts here; a fresh turn opens a
    // new window. Exhausted = skip attacks this turn, fall through to the
    // maneuver plan (the duel keeps progressing, no retry flood).
    const FString AttackBudgetKey = FString::Printf(TEXT("turn-%d"), Snap.TurnCount);
    S09AttackAutoBudget.Observe(AttackBudgetKey);
    FString Reason;
    const bool bAttackBudgetLeft = !S09AttackAutoBudget.Exhausted();
    if (!bAttackBudgetLeft) {
      if (S09AttackRejectTraceKey != AttackBudgetKey) {
        S09AttackRejectTraceKey = AttackBudgetKey;
        FS08Trace::Write(FString::Printf(
            TEXT("S09AUTO attack retries exhausted for turn %d (%d definitive rejections) - falling through to maneuvers"),
            Snap.TurnCount, S09AttackAutoBudget.Max));
      }
    } else if (CommandUi.CanOpenAttackDraft(Snap, Reason)) {
      // P1 regression (packaged run 2026-09-27 14:42:59, seq1 stall): the
      // driver used to enter the draft while the controller's command gate was
      // still closed, log "ATTACK sent", flip the mode and stall the seat for
      // the rest of the run. Entering the draft requires the gate OPEN.
      FString GateReason;
      if (!Flow->CanIssueCombatCommand(GateReason)) {
        const FString WaitKey = TEXT("stream-gate-closed");
        if (S09PendingWaitTraceKey != WaitKey) {
          S09PendingWaitTraceKey = WaitKey;
          FS08Trace::Write(FString::Printf(
              TEXT("S09AUTO attack deferred - command gate closed (%s); retrying when the stream is ready"),
              *GateReason));
        }
        return;
      }
      S09PendingWaitTraceKey.Reset();
      CommandUi.Mode = ES09CommandMode::AttackDraft;
      const FS09PlayerPanel* Own = Hud.ViewerPanel();
      const FS09CardView* Chosen = nullptr;
      bool bChosenZoneTarget = false;
      // Melee pick first: a board-adjacent enemy (linked space; on a grid
      // manhattan 1 in the old order). ENV-O6: on an original-map board a
      // ranged attacker without an adjacent enemy takes the first enemy it
      // shares a zone with (server ranged rule). Grids keep the old
      // melee-only auto pick so the recorded Cobble / art-fixture S09AUTO
      // sequence stays unchanged; manual drafts offer ranged everywhere.
      // ENV-MAPS P5a opt-in 'ranged' token: zone-only picks go first (the
      // joiner's Merlin proof); without it the order is the old loop's.
      const bool bPreferRanged = HasPlan(TEXT("ranged"));
      TArray<FS09CommandUi::FAutoAttackPick> Picks =
          FS09CommandUi::AutoAttackPicks(MatchState.BoardModel, MatchState.Fighters, CommandUi.ViewerId, bPreferRanged);
      const bool bAbilityBoostPlan = HasPlan(TEXT("abilityboost"));
      if (bAbilityBoostPlan) {
        // AU-S6: the attackers whose hero ability boosts the attack go first (the order is otherwise kept)
        auto Boosts = [this](const FS09CommandUi::FAutoAttackPick& P) {
          const FS08BoardFighter* F =
              MatchState.Fighters.FindByPredicate([&P](const FS08BoardFighter& E) { return E.Id == P.AttackerId; });
          return F && FS09CommandUi::AllowsAbilityBoost(*F);
        };
        Picks.StableSort([&Boosts](const FS09CommandUi::FAutoAttackPick& A, const FS09CommandUi::FAutoAttackPick& B) {
          return Boosts(A) && !Boosts(B);
        });
      }
      const bool bSidekickFirst = HasPlan(TEXT("sidekickfirst"));
      if (bSidekickFirst && S09HoldHeroForSidekicks()) {  // ВР-VC-28: the hero waits for the first sidekick attack
        Picks.RemoveAll([this](const FS09CommandUi::FAutoAttackPick& P) {
          const FS08BoardFighter* F = FindFighter(P.AttackerId);
          return !F || F->bIsHero;
        });
      }
      if (bSidekickFirst) {  // VC Frames ВР-VC-28 (AN-24 live): the sidekick attackers (the harpies) go first
        Picks.StableSort([this](const FS09CommandUi::FAutoAttackPick& A, const FS09CommandUi::FAutoAttackPick& B) {
          const FS08BoardFighter* FA = FindFighter(A.AttackerId);
          const FS08BoardFighter* FB = FindFighter(B.AttackerId);
          return FA && FB && !FA->bIsHero && FB->bIsHero;
        });
      }
      for (const FS09CommandUi::FAutoAttackPick& Pick : Picks) {
        const FS08BoardFighter* Candidate = MatchState.Fighters.FindByPredicate(
            [&Pick](const FS08BoardFighter& F) { return F.Id == Pick.AttackerId; });
        const FS08BoardFighter* Target = MatchState.Fighters.FindByPredicate(
            [&Pick](const FS08BoardFighter& F) { return F.Id == Pick.TargetId; });
        if (!Candidate || !Target) continue;
        FString Why;
        if (!CommandUi.SelectAttacker(Candidate->Id, MatchState.BoardModel, MatchState.Fighters, Why)) continue;
        if (!CommandUi.SelectTarget(Target->Id, MatchState.BoardModel, MatchState.Fighters, Why)) continue;
        bChosenZoneTarget = Pick.bZoneOnly;
        if (Pick.bZoneOnly) {
          FS08Trace::Write(FString::Printf(
              TEXT("S09AUTO ranged target attacker=%s at=%s target=%s at=%s via=shared-zone (not linked)%s"),
              *Candidate->Id, *MatchState.BoardModel.CellLabel(Candidate->X, Candidate->Y), *Target->Id,
              *MatchState.BoardModel.CellLabel(Target->X, Target->Y),
              bPreferRanged ? TEXT(" prefer=ranged") : TEXT("")));
        }
        if (!Own) break;
        // Prefer a "You may BOOST this attack" card (Second Shot / Noble
        // Sacrifice): after the reveal the server pauses on the owner's
        // BOOST_CHOICE, which is exactly the post-reveal window the GD-033
        // reveal proof needs to capture on the OTHER seat. Purely a pick
        // order among equally legal cards - the server stays authoritative.
        for (const FS09CardView& Card : Own->Cards) {
          if (Card.bHidden) continue;
          const bool bMayBoost =
              Card.Name == TEXT("Second Shot") || Card.Name == TEXT("Noble Sacrifice");
          if (!bMayBoost && Chosen) continue;
          // ToggleAttackCard REPLACES the pick (AttackCardId = id). The old
          // code toggled the previous card off AFTERWARDS - but that call
          // re-SELECTED it (AttackCardId was no longer equal to it), so the
          // boost-capable card was silently dropped for the earlier pick.
          if (!CommandUi.ToggleAttackCard(Card.InstanceId, Snap, MatchState.Fighters, Reason)) continue;
          Chosen = &Card;
          if (bMayBoost) break;
        }
        break;
      }
      const bool bChoseMayBoost =
          Chosen && (Chosen->Name == TEXT("Second Shot") ||
                     Chosen->Name == TEXT("Noble Sacrifice"));
      // 'ranged' plan token: a zone-only (ranged) attack is the proof itself
      // and is never parked for a may-boost card.
      const bool bRangedProofPick = bPreferRanged && bChosenZoneTarget && Chosen;
      const FS08BoardFighter* ChosenAttacker = FindFighter(CommandUi.AttackAttackerId);
      const bool bSidekickProofPick = bSidekickFirst && Chosen && ChosenAttacker && !ChosenAttacker->bIsHero;
      if (!bChoseMayBoost && !bRangedProofPick && !bSidekickProofPick && !bAbilityBoostPlan && !bS09ShotResolveRevealed && OwnTurnIndex < 8 &&
          Elapsed < 150.0f) {
        // The GD-033 reveal proof needs a may-boost attack (the server pauses
        // after THAT reveal). While no such card is in hand, close the draft
        // and keep maneuvering - draw closer to it. Fallback after 8 own turns
        // / 150s attacks with whatever is legal so the demo still runs.
        FS08Trace::Write(FString::Printf(
            TEXT("S09AUTO attack deferred - no may-boost card in hand (turn#%d elapsed=%.0fs)"),
            OwnTurnIndex, Elapsed));
        if (Chosen) {
          CommandUi.ToggleAttackCard(Chosen->InstanceId, Snap, MatchState.Fighters, Reason);
        }
        CommandUi.Mode = ES09CommandMode::None;
        CommandUi.AttackAttackerId.Reset();
        CommandUi.AttackTargetId.Reset();
        CommandUi.AttackCardId.Reset();
      }
      if (!CommandUi.AttackAttackerId.IsEmpty() && !CommandUi.AttackTargetId.IsEmpty() &&
          !CommandUi.AttackCardId.IsEmpty()) {
        FS08Trace::Write(FString::Printf(
            TEXT("S09AUTO attack (attacker=%s target-set card-set)"),
            *CommandUi.AttackAttackerId));
        if (bSidekickProofPick) bS09SidekickAttacked = true;  // ВР-VC-28
        // AU-S6 'abilityboost': answer the ability prompt with the first boost card (the manual path asks the player)
        if (bAbilityBoostPlan && CommandUi.AttackAbilityAvailable(Snap, MatchState.Fighters)) {
          CommandUi.OpenAttackAbilityPrompt();
          const TArray<FS09CardView> BoostCards = CommandUi.AttackAbilityBoostCards(Snap);
          FString BoostWhy;
          if (BoostCards.Num() && CommandUi.ToggleAttackAbilityBoost(BoostCards[0].InstanceId, Snap, BoostWhy)) {
            FS08Trace::Write(TEXT("S09AUTO attack ability boost added"));
          } else {
            FS08Trace::Write(FString::Printf(TEXT("S09AUTO attack ability boost not added (%s)"), *BoostWhy));
          }
        }
        if (HoldUmExitAttack()) return;  // VS-3 exit frame «выбрана атака» (-S08ExitShots): ResumeUmExitAttack sends it
        if (!ConfirmCombat()) {
          // Gate closed between the pre-entry check and the confirm (e.g. the
          // stream died mid-pick): back out of the draft and retry later
          // instead of parking in mode=AttackDraft forever.
          CommandUi.Mode = ES09CommandMode::None;
          CommandUi.AttackAttackerId.Reset();
          CommandUi.AttackTargetId.Reset();
          CommandUi.AttackCardId.Reset();
          NextCommandAt = Elapsed + 1.0f;
        }
      } else {
        // No legal pair: close the draft and fall through to maneuvering.
        CommandUi.Mode = ES09CommandMode::None;
        CommandUi.AttackAttackerId.Reset();
        CommandUi.AttackTargetId.Reset();
        CommandUi.AttackCardId.Reset();
      }
    }
  }
  if (CommandUi.Mode == ES09CommandMode::AttackDraft) {
    ResumeUmExitAttack();  // VS-3 exit frames: the held draft goes once its frame is written
    return;
  }
  // scheme plan: one scheme card in the next own action phase. Prefer a
  // MULTI-STAGE scheme (Restless Spirits: the CHOOSE_SPACE stage1->stage2
  // pair the pending evidence needs) - purely a pick order among equally
  // legal schemes; the server stays authoritative.
  if (HasPlan(TEXT("scheme")) && Hud.bViewerTurn && CommandUi.Mode == ES09CommandMode::None &&
      (Snap.Phase == TEXT("ACTION_MANEUVER") || Snap.Phase == TEXT("ACTION_ATTACK")) &&
      Hud.ActionsRemaining > 0) {
    const FS09PlayerPanel* Own = Hud.ViewerPanel();
    if (Own) {
      // LEGALITY FIRST (10:41 loop): a named banner whose fighter is dead is
      // rejected by the server - never re-send it. Among the legal schemes
      // prefer Restless Spirits (the CHOOSE_SPACE stage1->stage2 evidence).
      const FS09CardView* Fallback = nullptr;
      for (const FS09CardView& Card : Own->Cards) {
        if (Card.bHidden || Card.CardType != TEXT("SCHEME")) continue;
        if (!FS09CommandUi::SchemePlayableByLivingFighters(Card, MatchState.Fighters,
                                                           CommandUi.ViewerId)) {
          continue;
        }
        if (HasPlan(TEXT("storms")) && Card.Name == TEXT("Command the Storms")) {  // AU-S6: BRD-PUSH
          Fallback = &Card;
          break;
        }
        if (Card.Name == TEXT("Restless Spirits") && !HasPlan(TEXT("storms"))) {
          Fallback = &Card;
          break;
        }
        if (!Fallback) Fallback = &Card;
      }
      if (Fallback) {
        if (Flow->PlayScheme(Fallback->InstanceId)) {
          FS08Trace::Write(TEXT("S09AUTO scheme"));
          NoteActionChosen(TEXT("scheme"));
          NextCommandAt = Elapsed + 1.2f;
          if (S09SchemeQuietSec > 0.0f) {
            S09SchemeQuietUntil = Elapsed + S09SchemeQuietSec;
            FS08Trace::Write(FString::Printf(TEXT("S09AUTO scheme quiet %.1fs (choices answered, next action waits)"),
                                             S09SchemeQuietSec));
          }
        }
        // Blocked scheme: no advance, no log - the next tick retries once the
        // command gate reopens (the controller already traces the block).
        return;
      }
    }
  }

  if (CommandUi.Mode == ES09CommandMode::DiscardDraft) {
    // Let the evidence shot capture the open overlay before confirming. The
    // UI capture writes a few frames after the request: also hold until the
    // file actually exists, or the shot lands on the closed state.
    if (!S09ShotDir.IsEmpty() && ShotDiscardAtElapsed >= 0.0f && !bS09ShotDiscard) return;
    if (!S09ShotDir.IsEmpty() && bS09ShotDiscard && !S09ShotDiscardPath.IsEmpty() &&
        !FPaths::FileExists(S09ShotDiscardPath)) {
      if (Elapsed < ShotDiscardAtElapsed + 12.0f) return;
      FS08Trace::Write(TEXT("S09AUTO discard shot file never appeared - proceeding WITHOUT the shot"));
      S09ShotDiscardPath.Reset();
    }
    // Drive the exact-count discard: pick the first N own hand instances.
    const FS09PlayerPanel* Own = Hud.ViewerPanel();
    if (!Own) return;
    int32 Added = 0;
    FString Reason;
    for (const FS09CardView& Card : Own->Cards) {
      if (CommandUi.DiscardSelection.Num() >= CommandUi.PendingDiscard.Count) break;
      if (CommandUi.ToggleDiscardCard(Card.InstanceId, Snap, Reason)) ++Added;
    }
    if (Added == 0 && CommandUi.DiscardSelection.Num() < CommandUi.PendingDiscard.Count) {
      FS08Trace::Write(TEXT("S09AUTO discard could not reach the required count"));
      return;
    }
    FS08Trace::Write(FString::Printf(TEXT("S09AUTO discard picks=%d"), CommandUi.DiscardSelection.Num()));
    ConfirmDraft();
    return;
  }

  if (CommandUi.Mode == ES09CommandMode::ManeuverDraft) {
    // Coverage plan per own turn/action. beginManeuver already SPENT the
    // action, so inside the draft ActionsDone = 2 - actionsRemaining counts
    // this action as done (first draft of a turn = 1):
    //   turn 1 action 1: host = ZERO moves (draw only); boost variant boosts
    //   the freshly drawn (bNew) card and also confirms zero moves;
    //   turn 1 action 2 / turn 2: hero one step; host turn 2 action 1 also
    //   moves a SECOND fighter (multi-fighter maneuver).
    const int32 ActionsDone = Hud.ActionsRemaining >= 0 ? 2 - Hud.ActionsRemaining : 1;
    const bool bZeroMove =
        OwnTurnIndex == 1 && ActionsDone == 1 && CommandUi.Moves.Num() == 0;
    if (bZeroMove && bAutoS09Boost) {
      const FS09PlayerPanel* Own = Hud.ViewerPanel();
      const FS09CardView* NewCard = nullptr;
      int32 NewCount = 0;
      if (Own) {
        for (const FS09CardView& Card : Own->Cards) {
          if (Card.bNew && !Card.bHidden) {
            ++NewCount;
            if (!NewCard) NewCard = &Card;
          }
        }
      }
      if (NewCount == 0) {
        FS08Trace::Write(FString::Printf(
            TEXT("S09AUTO boost skipped: no bNew card (panel=%d cards=%d)"),
            Own ? 1 : 0, Own ? Own->Cards.Num() : -1));
      } else if (NewCard && CommandUi.BoostCardId != NewCard->InstanceId) {
        FString Reason;
        if (CommandUi.ToggleBoostCard(NewCard->InstanceId, Snap, MatchState.BoardModel, MatchState.Fighters, Reason)) {
          FS08Trace::Write(FString::Printf(TEXT("S09AUTO boost(new card) set (B%d)"),
                                           NewCard->BoostValue));
        } else {
          FS08Trace::Write(FString::Printf(TEXT("S09AUTO boost toggle rejected: %s"), *Reason));
        }
      }
    }
    // First-draft evidence shot (P1): hold with the maneuver-draft overlay
    // open (marker visible) until the capture file exists - the UI capture
    // writes a few frames after the request.
    if (!S09ShotDir.IsEmpty() && !bS09ShotDraft) {
      if (ShotDraftAtElapsed < 0.0f) ShotDraftAtElapsed = Elapsed + 1.0f;
      if (Elapsed < ShotDraftAtElapsed) return;
      bS09ShotDraft = true;
      S09ShotDraftPath = S09ShotDir / TEXT("s09-maneuver-draft-open.png");
      FS08Trace::Write(TEXT("S09AUTO draft-open shot (maneuver marker live)"));
      TakeEvidenceShot(S09ShotDraftPath);
      return;
    }
    if (bS09ShotDraft && !S09ShotDraftPath.IsEmpty() &&
        !FPaths::FileExists(S09ShotDraftPath)) {
      if (Elapsed < ShotDraftAtElapsed + 12.0f) return;
      FS08Trace::Write(TEXT("S09AUTO draft shot file never appeared - proceeding"));
      S09ShotDraftPath.Reset();
    }
    if (!bZeroMove) {
      const FS08BoardFighter* Hero = nullptr;
      const FS08BoardFighter* Sidekick = nullptr;
      for (const FS08BoardFighter& Entry : MatchState.Fighters) {
        if (Entry.OwnerId != CommandUi.ViewerId || !Entry.IsAlive()) continue;
        if (Entry.bIsHero && !Hero) Hero = &Entry;
        if (!Entry.bIsHero && !Sidekick) Sidekick = &Entry;
      }
      if (!Hero) return;
      if (HasPlan(TEXT("refuse")) && S09RefuseProbeStep(*Hero)) return;  // VC Frames ВР-VC-27 (review hook, FX-10)
      if (HasPlan(TEXT("sidekickfirst"))) S09SidekickApproach();  // VC Frames ВР-VC-28: the harpies take their spaces first
      if (HasPlan(TEXT("sidekickfirst")) && S09HoldHeroForSidekicks()) {
        FS08Trace::Write(TEXT("S09AUTO approach: hero holds for the sidekicks (sidekickfirst)"));
      } else if (HasPlan(TEXT("attack"))) {
        // Multi-step approach (stage 3 T5.2): the legal destination within the
        // hero's movement that is closest (terrain distance) to the NEAREST
        // living enemy - allies are pass-through, so a hero boxed in by its
        // own sidekicks and an obstacle still gets out (T.Rex art fixture,
        // T3.2 attempt). The former one-cell greedy step only tried the four
        // neighbours and parked the hero there for the whole game.
        CommandUi.SelectFighter(Hero->Id, Snap, MatchState.BoardModel, MatchState.Fighters);
        FIntPoint Dest(-1, -1);
        int32 FromDist = 0, ToDist = 0, Steps = 0;
        FString Reason;
        const bool bPicked = FS08BoardModel::PickApproachDestination(
            MatchState.BoardModel, MatchState.Fighters, Hero->Id, FS08BoardModel::FighterMovement(*Hero), Dest, FromDist, ToDist, Steps);
        if (bPicked &&
            CommandUi.SetDestination(Hero->Id, Dest.X, Dest.Y, Snap, MatchState.BoardModel, MatchState.Fighters,
                                     Reason)) {
          FS08Trace::Write(FString::Printf(
              TEXT("S09AUTO approach fighter=%s from=(%d,%d) to=(%d,%d) steps=%d allowance=%d enemyDist=%d->%d"),
              *Hero->Id, Hero->X, Hero->Y, Dest.X, Dest.Y, Steps, FS08BoardModel::FighterMovement(*Hero), FromDist,
              ToDist));
        } else if (bPicked) {
          FS08Trace::Write(FString::Printf(
              TEXT("S09AUTO approach: destination (%d,%d) refused by the draft (%s)"), Dest.X, Dest.Y,
              *Reason));
        } else {
          FS08Trace::Write(TEXT("S09AUTO approach: no improving legal step"));
        }
      } else {
        S08GmAutoDrive::StepOneCell(CommandUi, Snap, MatchState.BoardModel, MatchState.Fighters, Hero->Id);
      }
      // ENV-MAPS P5a opt-in 'ranged' token: every own living RANGED sidekick
      // (Merlin) also moves - by the same graph rules (legal reach, links) -
      // to the nearest space from where it has a zone-only target (no linked
      // enemy, a shared zone), clear of the other draft endpoints. Stays put
      // when it already stands in such a position or none is reachable.
      FString RangedMovedId;
      if (HasPlan(TEXT("ranged"))) {
        TSet<uint64> Reserved;
        for (const FS09DraftMove& Move : CommandUi.Moves) {
          Reserved.Add(FS08BoardModel::CellKey(Move.DestX, Move.DestY));
        }
        for (const FS08BoardFighter& Entry : MatchState.Fighters) {
          if (Entry.OwnerId != CommandUi.ViewerId || !Entry.IsAlive() || Entry.bIsHero) continue;
          if (!FS09CommandUi::IsRangedAttacker(Entry)) continue;
          FIntPoint Dest(-1, -1);
          int32 Steps = 0;
          FString ZoneTarget;
          if (!FS09CommandUi::PickRangedPosition(MatchState.BoardModel, MatchState.Fighters, Entry.Id, FS08BoardModel::FighterMovement(Entry),
                                                 Reserved, Dest,
                                                 Steps, ZoneTarget)) {
            continue;
          }
          FString Reason;
          CommandUi.SelectFighter(Entry.Id, Snap, MatchState.BoardModel, MatchState.Fighters);
          if (CommandUi.SetDestination(Entry.Id, Dest.X, Dest.Y, Snap, MatchState.BoardModel, MatchState.Fighters, Reason)) {
            Reserved.Add(FS08BoardModel::CellKey(Dest.X, Dest.Y));
            if (RangedMovedId.IsEmpty()) RangedMovedId = Entry.Id;
            FS08Trace::Write(FString::Printf(
                TEXT("S09AUTO ranged position fighter=%s from=%s to=%s steps=%d zoneTarget=%s"), *Entry.Id,
                *MatchState.BoardModel.CellLabel(Entry.X, Entry.Y), *MatchState.BoardModel.CellLabel(Dest.X, Dest.Y), Steps,
                *ZoneTarget));
          } else {
            FS08Trace::Write(FString::Printf(TEXT("S09AUTO ranged position: destination %s refused by the draft (%s)"),
                                             *MatchState.BoardModel.CellLabel(Dest.X, Dest.Y), *Reason));
          }
        }
      }
      const bool bMultiFighter = !bAutoS09Boost && OwnTurnIndex == 2 && ActionsDone == 1 && Sidekick &&
                                 Sidekick->Id != RangedMovedId && !HasPlan(TEXT("sidekickfirst"));
      if (bMultiFighter) {
        S08GmAutoDrive::StepOneCell(CommandUi, Snap, MatchState.BoardModel, MatchState.Fighters, Sidekick->Id);
        FS08Trace::Write(FString::Printf(TEXT("S09AUTO multi-fighter moves=%d"),
                                         CommandUi.Moves.Num()));
      }
    } else {
      FS08Trace::Write(TEXT("S09AUTO zero-move confirm (draw only, no movement)"));
    }
    ConfirmDraft();
    return;
  }

  if (!Hud.bViewerTurn) return;
  if (Hud.ActionsRemaining > 0 && !Snap.Phase.IsEmpty() &&
      Snap.Phase.StartsWith(TEXT("ACTION_")) &&
      FS08Contracts::PendingManeuverId(Snap).IsEmpty()) {
    BeginManeuverCommand();
  } else if (Hud.ActionsRemaining == 0 &&
             FS08FlowController::IsEndTurnPhase(Snap.Phase) &&
             FS08Contracts::PendingManeuverId(Snap).IsEmpty()) {
    EndTurnCommand();
  }
}
