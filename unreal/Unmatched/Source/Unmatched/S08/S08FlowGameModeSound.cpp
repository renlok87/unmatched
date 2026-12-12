// DE-032 / ROAD-01 Stage 2: thin GameMode adapter delegating CUE sync-point sound playback to US08AudioDirectorComponent.
#include "S08FlowGameMode.h"

#include "S08BoardActor.h"
#include "S08TraceLog.h"

void AS08FlowGameMode::InitCueSound() {
  if (AudioDirector) AudioDirector->InitCueSound(NowMs(), ArtHud.PendingTrace);
}

void AS08FlowGameMode::ApplyAudioSettings(bool bStart) {
  if (AudioDirector) AudioDirector->ApplyAudioSettings(bStart, NowMs(), ArtHud.PendingTrace);
}

void AS08FlowGameMode::PlayCueSound(const FS08SoundRequest& Request) {
  if (!AudioDirector) return;
  TArray<FString> Lines;
  AudioDirector->PlayCueSound(Request, NowMs(), Lines);
  WriteCueLines(Lines);
}

void AS08FlowGameMode::PlayUiSound(const TCHAR* CueId, const FString& Subject) {
  NoteAudioInput();  // AU-S4: the idle line counts from the last input
  FS08SoundRequest Request;
  Request.Point = ES08SoundPoint::Ui;
  Request.CueId = CueId;
  Request.Subject = Subject;
  Request.Seq = Flow.IsValid() ? Flow->GetAppliedSnapshot().SequenceNumber : -1;
  Request.EventMs = NowMs();
  PlayCueSound(Request);
}

void AS08FlowGameMode::PlayBoardUiSound(const FS09InputResult& Result, const FString& FighterId) {
  const bool bRefused = Result.Toast.IsSet() || Result.IllegalCell.X >= 0;
  const bool bCommand = Result.bBeginManeuver || Result.bConfirmManeuver;
  const FS08BoardFighter* Fighter = MatchState.FindFighter(FighterId);
  const bool bPickedOwn = Result.bSelectionChanged && Fighter && !Fighter->OwnerId.IsEmpty() &&
                          Fighter->OwnerId == ViewerIdNow();
  if (const TCHAR* Cue = S08SoundRows::BoardUiCue(bRefused, bCommand, bPickedOwn, Result.bSelectionChanged)) {
    PlayUiSound(Cue, FighterId);
  }
}

void AS08FlowGameMode::ScheduleStepSounds(const TArray<FS08MovePlan>& Plans) {
  S08FxMovePlans(Plans);  // VS-6 FX-13: the CUE-007 rows and the dust at every landing
  if (!AudioDirector) return;
  TArray<FString> Lines;
  const int64 Now = NowMs();
  for (const FS08MovePlan& Plan : Plans) {
    if (!BoardActor || !BoardActor->FindFighterActor(Plan.FighterId)) continue;  // no figure on the board: nothing moves
    // CUE-007 jump_to_final: a new move of a figure lands its old one - the old edges are never shown
    AudioDirector->DropStepSounds(Now, TEXT("replace"), Lines, Plan.FighterId);
    AudioDirector->CueSound.ScheduleSteps(Plan.FighterId, Plan.Seq,
                                          Now + static_cast<int64>(FMath::RoundToDouble(Plan.StartMs)), Plan.StepMs,
                                          Plan.Steps, Plan.bSnapped);
    if (Plan.Kind == ES08MoveKind::Place) AudioNotePlace(Plan.FighterId, Plan.Seq);  // AU-S5: BRD-PLACE
    // AU-S5 BRD-PUSH: an enemy figure moved by a card effect - the pulling whistle over its first step
    if (TArray<FString>* Pushed = AudioDirector->AudioPushBySeq.Find(Plan.Seq);
        Pushed && Pushed->Remove(Plan.FighterId) > 0) {
      DelaySound(FMath::Max(0, FMath::RoundToInt(Plan.StartMs)), TEXT("BRD-PUSH"), TEXT("SFX"), TEXT("push"));
    }
  }
  WriteCueLines(Lines);
  TickStepSounds();  // the edges that start now (the first move of the seq) sound in this frame
}

void AS08FlowGameMode::TickStepSounds() {
  if (!AudioDirector || AudioDirector->CueSound.PendingSteps() == 0) return;
  TArray<FS08StepSound> Due;
  AudioDirector->CueSound.TakeDueSteps(NowMs(), Due);
  for (const FS08StepSound& Step : Due) {
    FS08SoundRequest Request;
    Request.Point = ES08SoundPoint::Step;
    Request.CueId = TEXT("CUE-007");
    Request.Subject = Step.FighterId;
    Request.Seq = Step.Seq;
    Request.EventMs = NowMs();  // the figure starts this edge in this frame (it advanced to NowMs just before)
    Request.Edge = Step.Edge;
    Request.Edges = Step.Edges;
    Request.DueMs = Step.DueMs;
    // AU-S5: a placement (Bewilderment, Winged Frenzy) dissolves and appears - the place sound, not a footstep
    if (AudioDirector->AudioPlaceSteps.Remove(FString::Printf(TEXT("%s|%d"), *Step.FighterId, Step.Seq)) > 0) {
      Request.BankId = TEXT("BRD-PLACE");
    } else {
      const FString Key = AudioKeyOf(Step.FighterId);
      Request.BankId = S08AudioBank::FighterBank(S08AudioBank::EFighterSound::Step, Key);
      // The first travelling edge can carry a line. No chatter per cell, placement or snap.
      if (Step.Edge == 0 && Key == TEXT("LITTLERED")) OfferVoLine(TEXT("MOVE"), Key);
    }
    PlayCueSound(Request);
  }
}

void AS08FlowGameMode::PlayHitSound(const FString& FighterId, int32 Seq, int64 DueMs) {
  // AU-S4: the hit type of the attacker, one "multi" sound for the hits of one frame (TickAudioRuntime), the hurt
  // lines; HitReact and the tint start in this frame (PresentHit)
  AudioOnHit(FighterId, Seq, DueMs);
}

void AS08FlowGameMode::PlayTurnSound(int32 Seq, bool bOwnTurn) {
  FS08SoundRequest Request;
  Request.Point = ES08SoundPoint::Turn;
  Request.CueId = TEXT("CUE-015");
  Request.Seq = Seq;
  Request.EventMs = NowMs();  // the banner appears from the apply frame (DE-015)
  Request.bOwnTurn = bOwnTurn;
  PlayCueSound(Request);
  AudioOnTurn(bOwnTurn);  // AU-S4: the turn-start line (not on the first turn), the idle clock
}

void AS08FlowGameMode::PlayResultSting(int32 Seq, int64 ScreenMs) {
  FS08SoundRequest Request;
  Request.Point = ES08SoundPoint::Result;
  Request.CueId = TEXT("CUE-016");
  Request.Seq = Seq;
  Request.EventMs = ScreenMs;
  Request.BankId = AudioOnResult();  // AU-S4: the sting of the own hero and outcome; the theme leaves, the lines follow
  PlayCueSound(Request);
}
