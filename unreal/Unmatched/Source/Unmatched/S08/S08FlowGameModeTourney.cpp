// Real-UI 36x36 All-vs-All Tournament & 453-Card Coverage Driver + Live UMG Invariant Auditor.
// Activated strictly via -S09Tourney=<absdir> -S09TourneyRole=<host|joiner> (non-Shipping builds only).
// Runs persistent multi-match PvP loops inside two real UE5 5.9 clients with full UMG HUD active,
// auditing UUmHudPending, UUmHudHand, UUmHudCombatEdge/Center, card rules, and localization on every state transition.
#include "S08FlowGameMode.h"

#if !UE_BUILD_SHIPPING

#include "S08BoardActor.h"
#include "S08FlowGameModeUmHudInternal.h"
#include "S08TraceLog.h"
#include "UI/UmButton.h"
#include "UI/UmHudCombatCenter.h"
#include "UI/UmHudCombatEdge.h"
#include "UI/UmHudHand.h"
#include "UI/UmHudPending.h"
#include "UI/UmNumberPicker.h"
#include "Dom/JsonObject.h"
#include "Dom/JsonValue.h"
#include "HAL/FileManager.h"
#include "HAL/PlatformMisc.h"
#include "Misc/CommandLine.h"
#include "Misc/FileHelper.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "Serialization/JsonWriter.h"
#include "UnrealClient.h"

struct FS09TourneyJob {
  int32 MatchIndex = -1;
  FString BoardId;
  FString HeroId;
  FString HeroSlug;
  FString OppHeroSlug;
  FString Code;
  TSet<FString> PriorityCardIds;
  TSet<FString> PriorityCardNames;
  float MaxDurationSec = 75.0f;
  bool bCaptureShowcase = false;
  FString ShowcaseShotPath;
  /** Optional QA Match Lab config JSON staged via qaConfigureMatch(gameId) before StartGame. */
  FString QaConfigJson;
  /** When true, actively exercise maneuver & combat BOOST with priority cards (e.g. Houdini ON_BOOST). */
  bool bForceBoost = false;
  /** When true, prefer attacking adjacent enemy sidekicks (e.g. Beowulf WON_ATTACK_AGAINST_SIDEKICK). */
  bool bTargetSidekickFirst = false;
  /** When true, choose damaging/Not-To-Be option on Hamlet turn-start prompt (HAMLET_DAMAGED). */
  bool bPreferNotToBeOption = false;
  /** Optional preferred numeric choice (e.g. Sherlock Elementary / Confirm Suspicion). */
  int32 PreferredNumberChoice = -1;
};

struct FS09TourneyRuntime {
  enum class EState : uint8 {
    LoginWait,
    LobbyWait,
    RoomCreating,
    RoomWaitCode,
    RoomSetup,
    InMatch,
    LeavingToLobby,
  };

  FString Dir;
  FString Role;
  bool bHost = false;
  FString EventsPath;
  FString ShotsDir;
  EState State = EState::LoginWait;

  FS09TourneyJob Job;
  int32 LastCompletedMatch = -1;
  bool bHeroesFetched = false;
  bool bLoginSent = false;

  float StateEnteredAt = 0.0f;
  float MatchStartElapsed = 0.0f;
  float LastProgressElapsed = 0.0f;
  int32 LastProgressSeq = -1;
  float NextActionAt = 0.0f;
  float RoomPollAt = 0.0f;
  float JobPollAt = 0.0f;
  float LeaveSentAt = -1.0f;

  bool bRoomWritten = false;
  bool bQaConfigSent = false;
  bool bQaConfigDone = false;
  bool bHeroSent = false;
  bool bReadySent = false;
  bool bStartSent = false;
  bool bShowcaseShotTaken = false;
  bool bDoneWritten = false;
  bool bAliceStanceChecked = false;
  bool bHeorotDoorChecked = false;

  int32 LastTurnCount = -1;
  int32 SchemesPlayedThisTurn = 0;
  int32 AttacksThisMatch = 0;
  int32 ManeuversThisMatch = 0;
  int32 PendingCounter = 0;
  int32 SameHeadAttempts = 0;
  FString SameHeadId;
  int32 ResolveAttempts = 0;
  FString ResolveKey;
  float ResolveNextAt = 0.0f;
  int32 AttackRejectsThisTurn = 0;
  int32 AttackRejectTurn = -1;
  int32 SchemeRejectsThisTurn = 0;
  int32 SchemeRejectTurn = -1;
  TSet<FString> BlockedSchemeInstanceIds;
  TSet<FString> BlockedAttackCardIdsThisTurn;

  FString ActiveGameId;
  FString LastAuditKey;
  TSet<FString> MatchCardsPlayed;
  TSet<FString> MatchCardInstancesSeenInDiscard;
  TSet<FString> MatchPendingSeen;
  TArray<FString> MatchBugs;
  TArray<FString> MatchRejections;
  TSet<FString> MatchBugKeys;
  TSet<FString> GlobalShotBugKeys;
  TSet<FString> AuditedPendingHeads;
  TSet<FString> AuditedCombatKeys;
  TMap<FString, FS09CardView> KnownHandCards;
  TMap<FString, int32> MatchCardPlayCounts;

  void ResetForJob(const FS09TourneyJob& InJob, float Now) {
    Job = InJob;
    StateEnteredAt = Now;
    MatchStartElapsed = Now;
    LastProgressElapsed = Now;
    LastProgressSeq = -1;
    NextActionAt = Now + 0.05f;
    RoomPollAt = Now;
    LeaveSentAt = -1.0f;
    bRoomWritten = false;
    bQaConfigSent = false;
    bQaConfigDone = false;
    bHeroSent = false;
    bReadySent = false;
    bStartSent = false;
    bShowcaseShotTaken = false;
    bDoneWritten = false;
    bAliceStanceChecked = false;
    bHeorotDoorChecked = false;
    LastTurnCount = -1;
    SchemesPlayedThisTurn = 0;
    AttacksThisMatch = 0;
    ManeuversThisMatch = 0;
    PendingCounter = 0;
    SameHeadAttempts = 0;
    SameHeadId.Reset();
    ResolveAttempts = 0;
    ResolveKey.Reset();
    ResolveNextAt = 0.0f;
    AttackRejectsThisTurn = 0;
    AttackRejectTurn = -1;
    SchemeRejectsThisTurn = 0;
    SchemeRejectTurn = -1;
    BlockedSchemeInstanceIds.Reset();
    BlockedAttackCardIdsThisTurn.Reset();
    ActiveGameId.Reset();
    LastAuditKey.Reset();
    MatchCardsPlayed.Reset();
    MatchCardInstancesSeenInDiscard.Reset();
    MatchPendingSeen.Reset();
    MatchBugs.Reset();
    MatchRejections.Reset();
    MatchBugKeys.Reset();
    AuditedPendingHeads.Reset();
    AuditedCombatKeys.Reset();
    KnownHandCards.Reset();
    MatchCardPlayCounts.Reset();
  }
};

namespace {

FString TourneySerializeJson(const TSharedRef<FJsonObject>& Obj) {
  FString Out;
  TSharedRef<TJsonWriter<TCHAR, TCondensedJsonPrintPolicy<TCHAR>>> Writer =
      TJsonWriterFactory<TCHAR, TCondensedJsonPrintPolicy<TCHAR>>::Create(&Out);
  FJsonSerializer::Serialize(Obj, Writer);
  return Out;
}

void TourneyAppendEvent(const FS09TourneyRuntime& T, const TSharedRef<FJsonObject>& Obj) {
  Obj->SetNumberField(TEXT("matchIndex"), T.Job.MatchIndex);
  Obj->SetStringField(TEXT("role"), T.Role);
  Obj->SetStringField(TEXT("heroSlug"), T.Job.HeroSlug);
  Obj->SetStringField(TEXT("oppHeroSlug"), T.Job.OppHeroSlug);
  Obj->SetStringField(TEXT("boardId"), T.Job.BoardId);
  if (!T.ActiveGameId.IsEmpty()) {
    Obj->SetStringField(TEXT("gameId"), T.ActiveGameId);
  }
  const FString Line = TourneySerializeJson(Obj) + TEXT("\n");
  FFileHelper::SaveStringToFile(Line, *T.EventsPath, FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM,
                                &IFileManager::Get(), FILEWRITE_Append);
}

bool TourneyWriteAtomicJson(const FString& TargetPath, const TSharedRef<FJsonObject>& Obj) {
  const FString TmpPath = TargetPath + TEXT(".tmp");
  const FString Body = TourneySerializeJson(Obj);
  if (!FFileHelper::SaveStringToFile(Body, *TmpPath, FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM)) {
    return false;
  }
  return IFileManager::Get().Move(*TargetPath, *TmpPath, true, true);
}

bool TourneyReadJsonFile(const FString& Path, TSharedPtr<FJsonObject>& OutObj) {
  if (!FPaths::FileExists(Path)) return false;
  FString Raw;
  if (!FFileHelper::LoadFileToString(Raw, *Path)) return false;
  FString Err;
  return FS08Contracts::TryParseJsonObject(Raw, OutObj, Err) && OutObj.IsValid();
}

bool TourneyHasRuLocLeak(const FString& Text) {
  if (Text.IsEmpty()) return false;
  // Detect English mechanical prompt fragments leaking into Russian UI.
  static const TCHAR* Patterns[] = {
      TEXT(" — move"),
      TEXT("Move up to"),
      TEXT("Choose one"),
      TEXT("Choose a "),
      TEXT("Choose an "),
      TEXT("Discard "),
      TEXT("Draw "),
      TEXT("Place "),
      TEXT("You may "),
      TEXT("Deal "),
      TEXT("Recover "),
      TEXT("Shuffle "),
      TEXT("Look at "),
      TEXT("opponent's hand"),
      TEXT("fighter in "),
      TEXT("adjacent space"),
      TEXT("this card cannot"),
      TEXT("Pick "),
  };
  for (const TCHAR* Pat : Patterns) {
    if (Text.Contains(Pat, ESearchCase::IgnoreCase)) return true;
  }
  return false;
}

bool TourneyIsLokiTrick(const FS09CardView& Card) {
  return Card.bHasBoostValue && Card.BoostValue <= 0 &&
         (Card.SourceHeroSlug == TEXT("loki") || Card.Name.Contains(TEXT("Trick"), ESearchCase::IgnoreCase) ||
          Card.Text.Contains(TEXT("Trick"), ESearchCase::IgnoreCase));
}

bool TourneyIsValidBoostCard(const FS09CardView& Card) {
  if (Card.bHidden || !Card.bHasBoostValue) return false;
  if (Card.BoostValue <= 0) return false;
  return true;
}

FString TourneySanitizeFilename(const FString& In) {
  FString Out;
  Out.Reserve(In.Len());
  for (const TCHAR Ch : In) {
    if ((Ch >= 'a' && Ch <= 'z') || (Ch >= 'A' && Ch <= 'Z') || (Ch >= '0' && Ch <= '9') || Ch == '-' || Ch == '_') {
      Out.AppendChar(Ch);
    } else {
      Out.AppendChar('_');
    }
  }
  if (Out.Len() > 64) Out.LeftInline(64);
  return Out;
}

}  // namespace

void AS08FlowGameMode::InitTourney() {
  FString TourneyDir;
  if (!FParse::Value(FCommandLine::Get(), TEXT("S09Tourney="), TourneyDir) || TourneyDir.IsEmpty()) {
    return;
  }
  TourneyDir = TourneyDir.TrimQuotes();
  FString TourneyRole = TEXT("host");
  FParse::Value(FCommandLine::Get(), TEXT("S09TourneyRole="), TourneyRole);
  TourneyRole = TourneyRole.TrimQuotes().ToLower();

  Tourney = MakeShared<FS09TourneyRuntime>();
  Tourney->Dir = TourneyDir;
  Tourney->Role = TourneyRole == TEXT("joiner") ? TEXT("joiner") : TEXT("host");
  Tourney->bHost = Tourney->Role == TEXT("host");
  Tourney->EventsPath = TourneyDir / FString::Printf(TEXT("events-%s.jsonl"), *Tourney->Role);
  Tourney->ShotsDir = TourneyDir / TEXT("shots");
  IFileManager::Get().MakeDirectory(*Tourney->Dir, true);
  IFileManager::Get().MakeDirectory(*Tourney->ShotsDir, true);

  // Suppress menu/room/loading VS-7 screen delays while keeping 100% of UMG gameplay HUD active.
  bAuto = true;
  bAutoS09 = false;
  AutoExitAfter = 0.0f;

  FS08Trace::Write(FString::Printf(TEXT("TOURNEY init role=%s dir=%s"), *Tourney->Role, *Tourney->Dir));
}

void AS08FlowGameMode::NoteTourneyRejection(const FString& Tag, const FString& Reason) {
  if (!Tourney.IsValid()) return;
  FS09TourneyRuntime& T = *Tourney;
  if (T.State != FS09TourneyRuntime::EState::InMatch) return;

  const FString Entry = Tag + TEXT(": ") + Reason;
  T.MatchRejections.Add(Entry);

  const int32 TurnNow = Flow.IsValid() ? Flow->GetAppliedSnapshot().TurnCount : -1;
  if (Tag == TEXT("ATTACK")) {
    if (T.AttackRejectTurn != TurnNow) {
      T.AttackRejectTurn = TurnNow;
      T.AttackRejectsThisTurn = 0;
      T.BlockedAttackCardIdsThisTurn.Reset();
    }
    ++T.AttackRejectsThisTurn;
    if (!CommandUi.AttackCardId.IsEmpty()) {
      T.BlockedAttackCardIdsThisTurn.Add(CommandUi.AttackCardId);
    }
    CommandUi.Mode = ES09CommandMode::None;
    CommandUi.AttackAttackerId.Reset();
    CommandUi.AttackTargetId.Reset();
    CommandUi.AttackCardId.Reset();
    CommandUi.AttackAbilityBoostCardId.Reset();
    CommandUi.CloseAttackAbilityPrompt();
  } else if (Tag == TEXT("SCHEME") || Reason.Contains(TEXT("scheme"), ESearchCase::IgnoreCase)) {
    if (T.SchemeRejectTurn != TurnNow) {
      T.SchemeRejectTurn = TurnNow;
      T.SchemeRejectsThisTurn = 0;
    }
    ++T.SchemeRejectsThisTurn;
  }

  TSharedRef<FJsonObject> Obj = MakeShared<FJsonObject>();
  Obj->SetStringField(TEXT("event"), TEXT("REJECTION"));
  Obj->SetStringField(TEXT("tag"), Tag);
  Obj->SetStringField(TEXT("reason"), Reason);
  Obj->SetNumberField(TEXT("seq"), Flow.IsValid() ? Flow->GetAppliedSnapshot().SequenceNumber : -1);
  Obj->SetNumberField(TEXT("turn"), TurnNow);
  Obj->SetStringField(TEXT("phase"), Flow.IsValid() ? Flow->GetAppliedSnapshot().Phase : TEXT(""));
  Obj->SetNumberField(TEXT("mode"), static_cast<int32>(CommandUi.Mode));
  TourneyAppendEvent(T, Obj);

  T.NextActionAt = FMath::Max(T.NextActionAt, Elapsed + 0.12f);
}

void AS08FlowGameMode::NoteTourneyApplied(const FS08Snapshot& Snapshot) {
  if (!Tourney.IsValid()) return;
  FS09TourneyRuntime& T = *Tourney;
  if (T.State != FS09TourneyRuntime::EState::InMatch) return;

  if (Snapshot.SequenceNumber > T.LastProgressSeq) {
    T.LastProgressSeq = Snapshot.SequenceNumber;
    T.LastProgressElapsed = Elapsed;
  }
  if (Flow.IsValid() && T.ActiveGameId.IsEmpty()) {
    T.ActiveGameId = Flow->GetRoom().GameId;
  }

  // Record own hand cards so we can resolve Catalog CardId whenever any instance is played/discarded.
  if (const FS09PlayerPanel* Own = Hud.ViewerPanel()) {
    for (const FS09CardView& Card : Own->Cards) {
      if (!Card.bHidden && !Card.InstanceId.IsEmpty()) {
        T.KnownHandCards.Add(Card.InstanceId, Card);
      }
    }
    // Any newly appearing non-hidden card in own discard pile or ongoing schemes counts as exercised in this match.
    const auto RecordSeenCard = [&](const FS09CardView& Card) {
      if (Card.bHidden || Card.InstanceId.IsEmpty()) return;
      if (!T.MatchCardInstancesSeenInDiscard.Contains(Card.InstanceId)) {
        T.MatchCardInstancesSeenInDiscard.Add(Card.InstanceId);
        const FString CatId = !Card.CardId.IsEmpty() ? Card.CardId : Card.Name;
        if (!CatId.IsEmpty()) {
          T.MatchCardsPlayed.Add(CatId);
          TSharedRef<FJsonObject> Obj = MakeShared<FJsonObject>();
          Obj->SetStringField(TEXT("event"), TEXT("CARD_DISCARD_SEEN"));
          Obj->SetStringField(TEXT("cardId"), CatId);
          Obj->SetStringField(TEXT("cardName"), Card.Name);
          Obj->SetStringField(TEXT("cardNameRu"), Card.NameRu);
          Obj->SetStringField(TEXT("cardType"), Card.CardType);
          Obj->SetNumberField(TEXT("seq"), Snapshot.SequenceNumber);
          Obj->SetNumberField(TEXT("turn"), Snapshot.TurnCount);
          TourneyAppendEvent(T, Obj);
        }
      }
    };
    for (const FS09CardView& Disc : Own->Discard) RecordSeenCard(Disc);
    for (const FS09CardView& Ongoing : Own->OngoingSchemes) RecordSeenCard(Ongoing);
  }
}

void AS08FlowGameMode::TickTourney() {
  if (!Tourney.IsValid() || !Flow.IsValid()) return;
  FS09TourneyRuntime& T = *Tourney;

  // Clean shutdown signal from orchestrator.
  if (FPaths::FileExists(T.Dir / TEXT("stop.flag"))) {
    FS08Trace::Write(TEXT("TOURNEY stop.flag detected - exiting cleanly"));
    DrainPendingScreenshotWrites();
    FS08Trace::Close();
    FGenericPlatformMisc::RequestExit(false);
    return;
  }

  const ES08Stage Stage = Flow->GetStage();
  const FS08RoomState& Room = Flow->GetRoom();

  auto RecordBug = [&](const FString& Code, const FString& Detail, bool bCaptureShot) {
    const FString DedupKey = Code + TEXT("|") + Detail.Left(48);
    if (T.MatchBugKeys.Contains(DedupKey)) return;
    T.MatchBugKeys.Add(DedupKey);
    T.MatchBugs.Add(Code + TEXT(": ") + Detail);

    FString ShotPath;
    if (bCaptureShot && !T.GlobalShotBugKeys.Contains(Code) && !FScreenshotRequest::IsScreenshotRequested()) {
      T.GlobalShotBugKeys.Add(Code);
      ShotPath = T.ShotsDir / FString::Printf(TEXT("bug-%s-m%03d-%s.png"),
                                              *TourneySanitizeFilename(Code), T.Job.MatchIndex, *T.Role);
      TakeEvidenceShot(ShotPath);
    }

    TSharedRef<FJsonObject> Obj = MakeShared<FJsonObject>();
    Obj->SetStringField(TEXT("event"), TEXT("UI_BUG"));
    Obj->SetStringField(TEXT("code"), Code);
    Obj->SetStringField(TEXT("detail"), Detail);
    Obj->SetNumberField(TEXT("seq"), Flow->GetAppliedSnapshot().SequenceNumber);
    Obj->SetNumberField(TEXT("turn"), Flow->GetAppliedSnapshot().TurnCount);
    Obj->SetStringField(TEXT("phase"), Flow->GetAppliedSnapshot().Phase);
    if (!ShotPath.IsEmpty()) {
      Obj->SetStringField(TEXT("shot"), ShotPath);
    }
    TourneyAppendEvent(T, Obj);
    FS08Trace::Write(FString::Printf(TEXT("TOURNEY UI_BUG [%s] %s"), *Code, *Detail));
  };

  auto WriteMatchDone = [&](const FString& Status, const FString& Note) {
    if (T.bDoneWritten) return;
    T.bDoneWritten = true;
    const FS08Snapshot& Snap = Flow->GetAppliedSnapshot();

    TSharedRef<FJsonObject> Obj = MakeShared<FJsonObject>();
    Obj->SetStringField(TEXT("event"), TEXT("MATCH_DONE"));
    Obj->SetNumberField(TEXT("matchIndex"), T.Job.MatchIndex);
    Obj->SetStringField(TEXT("role"), T.Role);
    Obj->SetStringField(TEXT("heroSlug"), T.Job.HeroSlug);
    Obj->SetStringField(TEXT("oppHeroSlug"), T.Job.OppHeroSlug);
    Obj->SetStringField(TEXT("boardId"), T.Job.BoardId);
    Obj->SetStringField(TEXT("gameId"), T.ActiveGameId.IsEmpty() ? Room.GameId : T.ActiveGameId);
    Obj->SetStringField(TEXT("status"), Status);
    Obj->SetStringField(TEXT("note"), Note);
    Obj->SetStringField(TEXT("outcome"), Hud.bGameOver ? Hud.OutcomeWord() : TEXT("INCOMPLETE"));
    Obj->SetStringField(TEXT("winnerHero"), Hud.WinnerHeroName);
    Obj->SetNumberField(TEXT("turns"), Snap.TurnCount);
    Obj->SetNumberField(TEXT("finalSeq"), Snap.SequenceNumber);
    Obj->SetNumberField(TEXT("durationSec"), FMath::Max(0.0f, Elapsed - T.MatchStartElapsed));
    Obj->SetNumberField(TEXT("attacks"), T.AttacksThisMatch);
    Obj->SetNumberField(TEXT("maneuvers"), T.ManeuversThisMatch);
    Obj->SetNumberField(TEXT("bugCount"), T.MatchBugs.Num());
    Obj->SetNumberField(TEXT("rejectionCount"), T.MatchRejections.Num());

    TArray<TSharedPtr<FJsonValue>> CardsArr;
    for (const FString& Cid : T.MatchCardsPlayed) CardsArr.Add(MakeShared<FJsonValueString>(Cid));
    Obj->SetArrayField(TEXT("cardsPlayed"), CardsArr);

    TArray<TSharedPtr<FJsonValue>> PendArr;
    for (const FString& P : T.MatchPendingSeen) PendArr.Add(MakeShared<FJsonValueString>(P));
    Obj->SetArrayField(TEXT("pendingSeen"), PendArr);

    TArray<TSharedPtr<FJsonValue>> BugsArr;
    for (const FString& B : T.MatchBugs) BugsArr.Add(MakeShared<FJsonValueString>(B));
    Obj->SetArrayField(TEXT("bugs"), BugsArr);

    TArray<TSharedPtr<FJsonValue>> RejArr;
    for (const FString& R : T.MatchRejections) RejArr.Add(MakeShared<FJsonValueString>(R));
    Obj->SetArrayField(TEXT("rejections"), RejArr);

    TourneyAppendEvent(T, Obj);

    const FString DonePath = T.Dir / FString::Printf(TEXT("done-%s-%04d.json"), *T.Role, T.Job.MatchIndex);
    TourneyWriteAtomicJson(DonePath, Obj);
    T.LastCompletedMatch = T.Job.MatchIndex;
    FS08Trace::Write(FString::Printf(
        TEXT("TOURNEY match=%d role=%s status=%s outcome=%s turns=%d seq=%d cards=%d bugs=%d rej=%d dur=%.1fs"),
        T.Job.MatchIndex, *T.Role, *Status, *Hud.OutcomeWord(), Snap.TurnCount, Snap.SequenceNumber,
        T.MatchCardsPlayed.Num(), T.MatchBugs.Num(), T.MatchRejections.Num(), Elapsed - T.MatchStartElapsed));
  };

  auto RecordCardPlay = [&](const FS09CardView& Card, const FString& PlayMode) {
    const FString CatId = !Card.CardId.IsEmpty() ? Card.CardId : Card.Name;
    if (CatId.IsEmpty()) return;
    T.MatchCardsPlayed.Add(CatId);
    T.MatchCardPlayCounts.FindOrAdd(CatId)++;
    TSharedRef<FJsonObject> Obj = MakeShared<FJsonObject>();
    Obj->SetStringField(TEXT("event"), TEXT("CARD_PLAYED"));
    Obj->SetStringField(TEXT("cardId"), CatId);
    Obj->SetStringField(TEXT("cardName"), Card.Name);
    Obj->SetStringField(TEXT("cardNameRu"), Card.NameRu);
    Obj->SetStringField(TEXT("cardType"), Card.CardType);
    Obj->SetStringField(TEXT("playMode"), PlayMode);
    Obj->SetNumberField(TEXT("seq"), Flow->GetAppliedSnapshot().SequenceNumber);
    Obj->SetNumberField(TEXT("turn"), Flow->GetAppliedSnapshot().TurnCount);
    TourneyAppendEvent(T, Obj);
  };

  // ---- STATE 1: LOGIN -------------------------------------------------------
  if (T.State == FS09TourneyRuntime::EState::LoginWait) {
    if (!T.bLoginSent && Stage == ES08Stage::Boot) {
      T.bLoginSent = true;
      Flow->Login(AutoEmail, AutoPassword);
      return;
    }
    if (Stage == ES08Stage::Login) {
      if (!T.bHeroesFetched) {
        T.bHeroesFetched = true;
        Flow->FetchHeroes();
        Flow->EnterLobby();
      }
      return;
    }
    if (Stage == ES08Stage::Room || Stage == ES08Stage::Started) {
      // Stale room/match left over from a prior interrupted run: leave cleanly before accepting new jobs.
      if (T.LeaveSentAt < 0.0f || Elapsed > T.LeaveSentAt + 2.0f) {
        T.LeaveSentAt = Elapsed;
        Flow->LeaveRoom();
      }
      return;
    }
    if (Stage == ES08Stage::Lobby) {
      T.State = FS09TourneyRuntime::EState::LobbyWait;
      T.StateEnteredAt = Elapsed;
      T.JobPollAt = Elapsed;
      TSharedRef<FJsonObject> ReadyObj = MakeShared<FJsonObject>();
      ReadyObj->SetStringField(TEXT("role"), T.Role);
      ReadyObj->SetStringField(TEXT("userId"), Flow->GetUserId());
      ReadyObj->SetStringField(TEXT("state"), TEXT("READY"));
      TourneyWriteAtomicJson(T.Dir / FString::Printf(TEXT("ready-%s.json"), *T.Role), ReadyObj);
      FS08Trace::Write(FString::Printf(TEXT("TOURNEY ready role=%s userId=%s"), *T.Role, *Flow->GetUserId()));
    }
    return;
  }

  // ---- STATE 2: LOBBY WAIT FOR NEXT JOB -------------------------------------
  if (T.State == FS09TourneyRuntime::EState::LobbyWait) {
    if (Stage == ES08Stage::Room || Stage == ES08Stage::Started) {
      if (T.LeaveSentAt < 0.0f || Elapsed > T.LeaveSentAt + 2.0f) {
        T.LeaveSentAt = Elapsed;
        Flow->LeaveRoom();
      }
      return;
    }
    if (Elapsed < T.JobPollAt) return;
    T.JobPollAt = Elapsed + 0.15f;

    const FString JobPath = T.Dir / FString::Printf(TEXT("next-%s.json"), *T.Role);
    TSharedPtr<FJsonObject> JobObj;
    if (!TourneyReadJsonFile(JobPath, JobObj)) return;

    int32 MatchIdx = -1;
    if (!JobObj->TryGetNumberField(TEXT("matchIndex"), MatchIdx) || MatchIdx <= T.LastCompletedMatch) {
      return;
    }

    FS09TourneyJob NewJob;
    NewJob.MatchIndex = MatchIdx;
    JobObj->TryGetStringField(TEXT("boardId"), NewJob.BoardId);
    JobObj->TryGetStringField(TEXT("heroId"), NewJob.HeroId);
    JobObj->TryGetStringField(TEXT("heroSlug"), NewJob.HeroSlug);
    JobObj->TryGetStringField(TEXT("oppHeroSlug"), NewJob.OppHeroSlug);
    JobObj->TryGetStringField(TEXT("code"), NewJob.Code);
    double MaxDur = 75.0;
    if (JobObj->TryGetNumberField(TEXT("maxDurationSec"), MaxDur)) {
      NewJob.MaxDurationSec = FMath::Clamp(static_cast<float>(MaxDur), 20.0f, 300.0f);
    }
    JobObj->TryGetBoolField(TEXT("captureShowcase"), NewJob.bCaptureShowcase);
    JobObj->TryGetStringField(TEXT("showcaseShotPath"), NewJob.ShowcaseShotPath);
    JobObj->TryGetStringField(TEXT("qaConfigJson"), NewJob.QaConfigJson);
    JobObj->TryGetBoolField(TEXT("forceBoost"), NewJob.bForceBoost);
    JobObj->TryGetBoolField(TEXT("targetSidekickFirst"), NewJob.bTargetSidekickFirst);
    JobObj->TryGetBoolField(TEXT("preferNotToBeOption"), NewJob.bPreferNotToBeOption);
    double PrefNum = -1.0;
    if (JobObj->TryGetNumberField(TEXT("preferredNumberChoice"), PrefNum)) {
      NewJob.PreferredNumberChoice = static_cast<int32>(PrefNum);
    }
    const TArray<TSharedPtr<FJsonValue>>* PrioArr = nullptr;
    if (JobObj->TryGetArrayField(TEXT("priorityCardIds"), PrioArr) && PrioArr) {
      for (const TSharedPtr<FJsonValue>& Val : *PrioArr) {
        FString S;
        if (Val.IsValid() && Val->TryGetString(S) && !S.IsEmpty()) NewJob.PriorityCardIds.Add(S);
      }
    }
    const TArray<TSharedPtr<FJsonValue>>* PrioNames = nullptr;
    if (JobObj->TryGetArrayField(TEXT("priorityCardNames"), PrioNames) && PrioNames) {
      for (const TSharedPtr<FJsonValue>& Val : *PrioNames) {
        FString S;
        if (Val.IsValid() && Val->TryGetString(S) && !S.IsEmpty()) NewJob.PriorityCardNames.Add(S);
      }
    }

    T.ResetForJob(NewJob, Elapsed);
    FS08Trace::Write(FString::Printf(TEXT("TOURNEY job match=%d role=%s hero=%s vs=%s board=%s prio=%d"),
                                     NewJob.MatchIndex, *T.Role, *NewJob.HeroSlug, *NewJob.OppHeroSlug,
                                     *NewJob.BoardId, NewJob.PriorityCardIds.Num()));
    if (T.bHost) {
      Flow->CreateRoom(TEXT("ONE_V_ONE"), NewJob.BoardId);
      T.State = FS09TourneyRuntime::EState::RoomCreating;
      T.StateEnteredAt = Elapsed;
    } else {
      T.State = FS09TourneyRuntime::EState::RoomWaitCode;
      T.StateEnteredAt = Elapsed;
    }
    return;
  }

  // ---- STATE 3A: HOST WAITING FOR ROOM CREATION -----------------------------
  if (T.State == FS09TourneyRuntime::EState::RoomCreating) {
    if (Stage == ES08Stage::Room && !Room.GameId.IsEmpty() && !Room.Code.IsEmpty()) {
      T.ActiveGameId = Room.GameId;
      if (!T.bRoomWritten) {
        T.bRoomWritten = true;
        TSharedRef<FJsonObject> RoomObj = MakeShared<FJsonObject>();
        RoomObj->SetNumberField(TEXT("matchIndex"), T.Job.MatchIndex);
        RoomObj->SetStringField(TEXT("gameId"), Room.GameId);
        RoomObj->SetStringField(TEXT("code"), Room.Code);
        RoomObj->SetStringField(TEXT("boardId"), Room.BoardId);
        TourneyWriteAtomicJson(T.Dir / FString::Printf(TEXT("room-%04d.json"), T.Job.MatchIndex), RoomObj);
      }
      T.State = FS09TourneyRuntime::EState::RoomSetup;
      T.StateEnteredAt = Elapsed;
      T.RoomPollAt = Elapsed + 0.2f;
      return;
    }
    if (Elapsed > T.StateEnteredAt + 12.0f) {
      WriteMatchDone(TEXT("ROOM_CREATE_TIMEOUT"), TEXT("Timed out waiting for CreateRoom response"));
      T.State = FS09TourneyRuntime::EState::LeavingToLobby;
      T.LeaveSentAt = -1.0f;
    }
    return;
  }

  // ---- STATE 3B: JOINER WAITING FOR HOST ROOM CODE --------------------------
  if (T.State == FS09TourneyRuntime::EState::RoomWaitCode) {
    if (Stage == ES08Stage::Room && !Room.GameId.IsEmpty()) {
      T.ActiveGameId = Room.GameId;
      T.State = FS09TourneyRuntime::EState::RoomSetup;
      T.StateEnteredAt = Elapsed;
      T.RoomPollAt = Elapsed + 0.2f;
      return;
    }
    if (Elapsed > T.StateEnteredAt + 20.0f) {
      WriteMatchDone(TEXT("ROOM_JOIN_TIMEOUT"), TEXT("Timed out waiting for room code or joinGame"));
      T.State = FS09TourneyRuntime::EState::LeavingToLobby;
      T.LeaveSentAt = -1.0f;
      return;
    }
    if (Elapsed < T.RoomPollAt) return;
    T.RoomPollAt = Elapsed + 0.15f;

    FString CodeToJoin = T.Job.Code;
    if (CodeToJoin.IsEmpty()) {
      TSharedPtr<FJsonObject> RoomObj;
      if (TourneyReadJsonFile(T.Dir / FString::Printf(TEXT("room-%04d.json"), T.Job.MatchIndex), RoomObj)) {
        RoomObj->TryGetStringField(TEXT("code"), CodeToJoin);
      }
    }
    if (!CodeToJoin.IsEmpty()) {
      T.Job.Code = CodeToJoin;
      Flow->JoinRoomByCode(CodeToJoin);
      T.RoomPollAt = Elapsed + 1.5f;
    }
    return;
  }

  // ---- STATE 4: ROOM HERO PICK / READY / START ------------------------------
  if (T.State == FS09TourneyRuntime::EState::RoomSetup) {
    if (Stage == ES08Stage::Started) {
      T.ActiveGameId = Room.GameId;
      T.State = FS09TourneyRuntime::EState::InMatch;
      T.MatchStartElapsed = Elapsed;
      T.LastProgressElapsed = Elapsed;
      T.LastProgressSeq = Flow->GetAppliedSnapshot().SequenceNumber;
      T.NextActionAt = Elapsed + 0.15f;
      return;
    }
    if (Stage == ES08Stage::Lobby) {
      WriteMatchDone(TEXT("ROOM_ABORTED_EARLY"), TEXT("Returned to lobby before match started"));
      T.State = FS09TourneyRuntime::EState::LobbyWait;
      T.JobPollAt = Elapsed + 0.15f;
      return;
    }
    if (Elapsed > T.StateEnteredAt + 20.0f) {
      WriteMatchDone(TEXT("ROOM_SETUP_TIMEOUT"), TEXT("Timed out in RoomSetup waiting for ready/start"));
      T.State = FS09TourneyRuntime::EState::LeavingToLobby;
      T.LeaveSentAt = -1.0f;
      return;
    }

    // Fast 0.25s room poll during tournament RoomSetup.
    if (Elapsed >= T.RoomPollAt) {
      T.RoomPollAt = Elapsed + 0.25f;
      if (Flow->WantsPolling()) Flow->PollRoom();
    }

    const FString Me = Flow->GetUserId();
    const FS08RoomPlayer* MySeat = Room.Players.FindByPredicate(
        [&Me](const FS08RoomPlayer& P) { return P.UserId == Me; });

    if (!T.bHeroSent && (!MySeat || MySeat->HeroId != T.Job.HeroId)) {
      T.bHeroSent = true;
      Flow->SelectHero(T.Job.HeroId);
      return;
    }
    if (T.bHeroSent && !T.bReadySent && MySeat && MySeat->HeroId == T.Job.HeroId && !MySeat->bIsReady) {
      T.bReadySent = true;
      Flow->ToggleReady();
      return;
    }
    // Stage QA hand-refill & preset config on host BEFORE StartGame!
    if (T.bHost && !T.Job.QaConfigJson.IsEmpty() && !T.bQaConfigDone) {
      if (!T.bQaConfigSent) {
        T.bQaConfigSent = true;
        TWeakObjectPtr<AS08FlowGameMode> WeakSelf(this);
        const int32 ExpectedMatch = T.Job.MatchIndex;
        Flow->QaConfigureMatch(Room.GameId, T.Job.QaConfigJson, [WeakSelf, ExpectedMatch](bool bOk, const FString& Res) {
          AS08FlowGameMode* Self = WeakSelf.Get();
          if (!Self || !Self->Tourney.IsValid() || Self->Tourney->Job.MatchIndex != ExpectedMatch) return;
          Self->Tourney->bQaConfigDone = true;
          if (!bOk) {
            Self->Tourney->MatchBugs.Add(TEXT("QA_CONFIG_FAILED: ") + Res);
          }
        });
      }
      return;
    }

    if (T.bHost && !T.bStartSent && Room.Players.Num() == 2 &&
        Room.Players[0].bIsReady && Room.Players[1].bIsReady &&
        !Room.Players[0].HeroId.IsEmpty() && !Room.Players[1].HeroId.IsEmpty()) {
      T.bStartSent = true;
      Flow->StartGame();
    }
    return;
  }

  // ---- STATE 6: LEAVING BACK TO LOBBY ---------------------------------------
  if (T.State == FS09TourneyRuntime::EState::LeavingToLobby) {
    if (Stage == ES08Stage::Lobby) {
      T.State = FS09TourneyRuntime::EState::LobbyWait;
      T.JobPollAt = Elapsed + 0.1f;
      return;
    }
    if (T.LeaveSentAt < 0.0f || Elapsed > T.LeaveSentAt + 2.5f) {
      T.LeaveSentAt = Elapsed;
      bS09LobbyReturnSent = false;
      Flow->LeaveRoom();
    }
    return;
  }

  // ---- STATE 5: IN MATCH (LIVE UI AUDIT + COVERAGE-AWARE DRIVER) ------------
  if (T.State != FS09TourneyRuntime::EState::InMatch) return;

  if (Stage == ES08Stage::Lobby) {
    WriteMatchDone(TEXT("EXITED_TO_LOBBY"), TEXT("Stage flipped to Lobby during match"));
    T.State = FS09TourneyRuntime::EState::LobbyWait;
    T.JobPollAt = Elapsed + 0.1f;
    return;
  }
  if (Flow->IsRoomAborted()) {
    WriteMatchDone(TEXT("ABORTED"), TEXT("Room aborted by server/peer"));
    T.State = FS09TourneyRuntime::EState::LeavingToLobby;
    T.LeaveSentAt = -1.0f;
    return;
  }

  const FS08Snapshot& Snap = Flow->GetAppliedSnapshot();
  if (Snap.SequenceNumber <= 0) {
    if (Elapsed > T.MatchStartElapsed + 15.0f) {
      WriteMatchDone(TEXT("NO_FIRST_SNAPSHOT"), TEXT("No initial gameState snapshot received within 15s"));
      T.State = FS09TourneyRuntime::EState::LeavingToLobby;
      T.LeaveSentAt = -1.0f;
    }
    return;
  }

  // 1) Showcase screenshot (1 per unique hero across tournament, once board + hand painted).
  if (T.Job.bCaptureShowcase && !T.bShowcaseShotTaken && !T.Job.ShowcaseShotPath.IsEmpty() &&
      BoardActor && BoardActor->IsArtActive() && Elapsed >= T.MatchStartElapsed + 1.2f &&
      !FScreenshotRequest::IsScreenshotRequested()) {
    T.bShowcaseShotTaken = true;
    TakeEvidenceShot(T.Job.ShowcaseShotPath);
  }

  auto RequestTourneyShot = [&](const FString& Tag) {
    if (T.GlobalShotBugKeys.Contains(Tag) || FScreenshotRequest::IsScreenshotRequested()) return;
    T.GlobalShotBugKeys.Add(Tag);
    const FString Path = T.Dir / TEXT("shots") / FString::Printf(TEXT("%s-%s.png"), *Tag, *T.Role);
    TakeEvidenceShot(Path);
  };

  // 2) LIVE UMG HUD INVARIANT AUDIT (runs on every seq/mode/pending/combat transition BEFORE skipping holds!)
  const FString AuditKey = FString::Printf(
      TEXT("%d|%d|%s|%s|%d"), Snap.SequenceNumber, static_cast<int32>(CommandUi.Mode),
      CommandUi.bHasPendingChoice ? *CommandUi.PendingChoice.Id : TEXT("-"),
      CommandUi.Combat.bPresent ? *FString::Printf(TEXT("%s:%s:%d:%d"), *CommandUi.Combat.AttackerId,
                                                   *CommandUi.Combat.TargetFighterId,
                                                   CommandUi.Combat.bRevealed ? 1 : 0,
                                                   CommandUi.Combat.bDefenseFaceUp ? 1 : 0)
                                : TEXT("-"),
      Hud.bGameOver ? 1 : 0);

  if (AuditKey != T.LastAuditKey) {
    T.LastAuditKey = AuditKey;

    // 2A. Audit own hand card metadata & boost/discard UMG markings.
    if (const FS09PlayerPanel* Own = Hud.ViewerPanel()) {
      for (const FS09CardView& Card : Own->Cards) {
        if (Card.bHidden) continue;
        if (Card.NameRu.IsEmpty()) {
          RecordBug(TEXT("CARD_MISSING_NAME_RU"),
                    FString::Printf(TEXT("cardId=%s name=%s has empty nameRu"), *Card.CardId, *Card.Name), false);
        }
        if (Card.CardType.IsEmpty()) {
          RecordBug(TEXT("CARD_MISSING_TYPE"),
                    FString::Printf(TEXT("cardId=%s name=%s has empty cardType"), *Card.CardId, *Card.Name), false);
        }
      }
    }

    if (UmHud.IsValid() && UmHud->Hand.IsValid()) {
      const FUmHandModel& HM = UmHud->Hand->GetModel();
      if (HM.Mode == EUmHandMode::Boost) {
        for (const FUmHandCardModel& HC : HM.Cards) {
          if (HC.Card.bHidden) continue;
          if (!HC.Card.bHasBoostValue && HC.bPlayable) {
            RecordBug(TEXT("HAND_NOBOOST_OFFERED_AS_BOOST"),
                      FString::Printf(TEXT("hero=%s card=%s (%s) boost=null marked playable in Boost mode"),
                                      *T.Job.HeroSlug, *HC.Card.Name, *HC.Card.CardId),
                      true);
          } else if (HC.Card.bHasBoostValue && HC.Card.BoostValue <= 0 && HC.bPlayable) {
            RecordBug(TEXT("HAND_ZERO_BOOST_OFFERED_AS_BOOST"),
                      FString::Printf(TEXT("hero=%s card=%s (%s) boost=%d marked playable in Boost mode"),
                                      *T.Job.HeroSlug, *HC.Card.Name, *HC.Card.CardId, HC.Card.BoostValue),
                      true);
          }
        }
      }
      if (CommandUi.Mode == ES09CommandMode::PendingChoice && CommandUi.PendingChoice.Type == TEXT("DISCARD_CARDS") &&
          CommandUi.PendingChoice.SelectableCardIds.Num() > 0) {
        for (const FUmHandCardModel& HC : HM.Cards) {
          if (!CommandUi.PendingChoice.SelectableCardIds.Contains(HC.Card.InstanceId) &&
              (HC.bCandidate || HC.bPlayable)) {
            RecordBug(TEXT("HAND_DISCARD_UNSELECTABLE_MARKED"),
                      FString::Printf(TEXT("hero=%s card=%s not in selectableCardIds(%d) still marked candidate=%d playable=%d"),
                                      *T.Job.HeroSlug, *HC.Card.Name, CommandUi.PendingChoice.SelectableCardIds.Num(),
                                      HC.bCandidate ? 1 : 0, HC.bPlayable ? 1 : 0),
                      true);
            break;
          }
        }
      }
    }

    // 2B. Audit UUmHudPending on every viewer-owned PendingChoice head!
    if (CommandUi.Mode == ES09CommandMode::PendingChoice && CommandUi.bHasPendingChoice &&
        UmHud.IsValid() && UmHud->Pending.IsValid()) {
      const FS08PendingEffect& H = CommandUi.PendingChoice;
      const FUmPendingModel& PM = UmHud->Pending->GetModel();
      const FString PendSig = FString::Printf(TEXT("%s:%s:%s"), *H.Type, *H.CardChoice, *H.Mode);
      T.MatchPendingSeen.Add(PendSig);

      if (!T.AuditedPendingHeads.Contains(H.Id)) {
        T.AuditedPendingHeads.Add(H.Id);

        TSharedRef<FJsonObject> PObj = MakeShared<FJsonObject>();
        PObj->SetStringField(TEXT("event"), TEXT("PENDING_SEEN"));
        PObj->SetStringField(TEXT("id"), H.Id);
        PObj->SetStringField(TEXT("type"), H.Type);
        PObj->SetStringField(TEXT("cardChoice"), H.CardChoice);
        PObj->SetStringField(TEXT("mode"), H.Mode);
        PObj->SetBoolField(TEXT("optional"), H.bOptional);
        PObj->SetBoolField(TEXT("flexible"), H.bFlexibleCardCount);
        PObj->SetNumberField(TEXT("value"), H.bHasValue ? H.Value : -1);
        PObj->SetNumberField(TEXT("stage"), H.Stage);
        PObj->SetNumberField(TEXT("optionsCount"), H.Options.Num());
        PObj->SetNumberField(TEXT("selectableCount"), H.SelectableCardIds.Num());
        PObj->SetNumberField(TEXT("pmCardsCount"), PM.Cards.Num());
        PObj->SetNumberField(TEXT("pmPickNeed"), PM.PickNeed);
        PObj->SetStringField(TEXT("pmView"), UmHudPending::ViewName(PM.View));
        PObj->SetStringField(TEXT("pmBody"), UmHudPending::BodyName(PM.Body));
        PObj->SetStringField(TEXT("pmTitle"), PM.Title);
        PObj->SetStringField(TEXT("pmText"), PM.Text);
        PObj->SetBoolField(TEXT("pmConfirmBlocked"), PM.ConfirmWhy.IsSet());
        PObj->SetNumberField(TEXT("seq"), Snap.SequenceNumber);
        TourneyAppendEvent(T, PObj);

        // Check INSPECT_OPPONENT_HAND / zero-pick soft-lock!
        if (H.IsRevealedCardChoice()) {
          TArray<FString> Pool;
          int32 PlanNeed = 0;
          const bool bHasPlan = CommandUi.PendingCardPickPlan(Snap, Pool, PlanNeed);
          if (bHasPlan && PlanNeed == 0 && PM.PickNeed > 0) {
            RecordBug(TEXT("PENDING_INSPECT_SOFTLOCK"),
                      FString::Printf(TEXT("id=%s cardChoice=%s planNeed=0 but UUmHudPending.PickNeed=%d ConfirmBlocked=%d"),
                                      *H.Id, *H.CardChoice, PM.PickNeed, PM.ConfirmWhy.IsSet() ? 1 : 0),
                      true);
          }
          if (H.CardChoice == TEXT("STACK_FROM_HAND") && H.bHasValue && H.Value == 1 &&
              PM.Body == EUmPendingBody::Order) {
            RecordBug(TEXT("PENDING_STACK_SINGLE_AS_ORDER"),
                      FString::Printf(TEXT("id=%s cardChoice=STACK_FROM_HAND value=1 rendered as Body=Order"), *H.Id),
                      true);
          }
          if (H.SelectableCardIds.Num() > 0 && PM.Cards.Num() > H.SelectableCardIds.Num()) {
            bool bAnyUnselectableLit = false;
            for (const FUmPendingCard& PC : PM.Cards) {
              if (!H.SelectableCardIds.Contains(PC.Card.InstanceId) && PC.bSelectable) {
                bAnyUnselectableLit = true;
                break;
              }
            }
            if (bAnyUnselectableLit) {
              RecordBug(TEXT("PENDING_UNSELECTABLE_NOT_DIMMED"),
                        FString::Printf(TEXT("id=%s cardChoice=%s totalCards=%d selectable=%d (unselectable card still bSelectable=1)"),
                                        *H.Id, *H.CardChoice, PM.Cards.Num(), H.SelectableCardIds.Num()),
                        true);
            } else {
              RequestTourneyShot(FString::Printf(TEXT("fix-dimmed-modal-m%03d"), T.Job.MatchIndex));
            }
          }
          if (PM.View == EUmPendingView::Modal && H.bFlexibleCardCount && !PM.bFlexible) {
            RecordBug(TEXT("PENDING_FLEXIBLE_LESS_THAN_MAX"),
                      FString::Printf(TEXT("id=%s cardChoice=%s flexible=1 but PM.bFlexible=0"),
                                      *H.Id, *H.CardChoice),
                      true);
          }
          if (H.CardChoice == TEXT("INSPECT_OPPONENT_HAND") && PM.PickNeed == 0 && !PM.ConfirmWhy.IsSet()) {
            RequestTourneyShot(FString::Printf(TEXT("fix-inspect-hand-m%03d"), T.Job.MatchIndex));
          }
        }
        // Check UUmNumberPicker mandatory cancel button!
        if (PM.Body == EUmPendingBody::Number && !H.bOptional && UmHud->Pending->Picker &&
            UmHud->Pending->Picker->CancelButton) {
          if (UmHud->Pending->Picker->CancelButton->GetVisibility() != ESlateVisibility::Collapsed) {
            RecordBug(TEXT("PENDING_MANDATORY_NUMBER_CANCEL"),
                      FString::Printf(TEXT("id=%s mandatory NUMBER picker renders visible CancelButton"), *H.Id), true);
          } else {
            RequestTourneyShot(FString::Printf(TEXT("fix-mandatory-number-m%03d"), T.Job.MatchIndex));
          }
        }
        // Check empty title / raw keys / EN text leakage under RU!
        if (PM.View == EUmPendingView::Modal || PM.View == EUmPendingView::Compact) {
          if (PM.Title.IsEmpty()) {
            RecordBug(TEXT("PENDING_EMPTY_TITLE"),
                      FString::Printf(TEXT("id=%s type=%s cardChoice=%s has empty Title"), *H.Id, *H.Type, *H.CardChoice),
                      true);
          }
          if (PM.Title.Contains(TEXT("why.")) || PM.Title.Contains(TEXT("hud.")) || PM.Title.Contains(TEXT("ms.")) ||
              PM.Text.Contains(TEXT("why.")) || PM.Text.Contains(TEXT("hud.")) || PM.Text.Contains(TEXT("ms."))) {
            RecordBug(TEXT("PENDING_RAW_LOC_KEY"),
                      FString::Printf(TEXT("id=%s title='%s' text='%s'"), *H.Id, *PM.Title, *PM.Text.Left(80)), true);
          }
          if (TourneyHasRuLocLeak(PM.Text)) {
            RecordBug(TEXT("PENDING_RU_LOC_LEAK"),
                      FString::Printf(TEXT("id=%s type=%s cardChoice=%s text='%s'"),
                                      *H.Id, *H.Type, *H.CardChoice, *PM.Text.Left(100)),
                      true);
          }
        }
      }
    }

    // 2C. Audit Combat Edges (defenseFaceUp, attackFaceUp, Witness My Last Battle ranged violation).
    // Only audit during an active COMBAT / COMBAT_RESOLVE window (not terminal GAME_OVER where HUD hides combat edges).
    if (CommandUi.Combat.bPresent && !Hud.bGameOver &&
        (Hud.Phase == TEXT("COMBAT") || Hud.Phase == TEXT("COMBAT_RESOLVE")) && UmHud.IsValid()) {
      const FString CKey = FString::Printf(TEXT("%d:%s:%s:%d:%d"), Snap.SequenceNumber, *CommandUi.Combat.AttackerId,
                                           *CommandUi.Combat.TargetFighterId, CommandUi.Combat.bDefenseFaceUp ? 1 : 0,
                                           CommandUi.Combat.bAttackFaceUp ? 1 : 0);
      if (!T.AuditedCombatKeys.Contains(CKey)) {
        T.AuditedCombatKeys.Add(CKey);
        const UUmHudCombatEdge* OwnE = UmHud->Combat.GetEdge(EUmEdgeSide::Own);
        const UUmHudCombatEdge* OppE = UmHud->Combat.GetEdge(EUmEdgeSide::Opp);
        if (CommandUi.Combat.bDefenseFaceUp && !CommandUi.Combat.bRevealed) {
          const UUmHudCombatEdge* DefE =
              (OwnE && OwnE->GetModel().bShow && OwnE->GetModel().Role == EUmEdgeRole::Defense)
                  ? OwnE
                  : ((OppE && OppE->GetModel().bShow && OppE->GetModel().Role == EUmEdgeRole::Defense) ? OppE : nullptr);
          if (DefE && (!DefE->GetModel().bFace || DefE->GetModel().State != EUmEdgeState::Reveal)) {
            RecordBug(TEXT("COMBAT_DEFENSE_FACEUP_SHOWN_FACEDOWN"),
                      FString::Printf(TEXT("bDefenseFaceUp=1 but UUmHudCombatEdge State=%s bFace=%d"),
                                      UmHudCombatEdge::StateName(DefE->GetModel().State),
                                      DefE->GetModel().bFace ? 1 : 0),
                      true);
          } else if (DefE) {
            RequestTourneyShot(FString::Printf(TEXT("fix-defense-faceup-m%03d"), T.Job.MatchIndex));
          }
        }
        if (CommandUi.Combat.bAttackFaceUp && !CommandUi.Combat.bRevealed) {
          const UUmHudCombatEdge* AtkE =
              (OwnE && OwnE->GetModel().bShow && OwnE->GetModel().Role == EUmEdgeRole::Attack)
                  ? OwnE
                  : ((OppE && OppE->GetModel().bShow && OppE->GetModel().Role == EUmEdgeRole::Attack) ? OppE : nullptr);
          if (AtkE && (!AtkE->GetModel().bFace || AtkE->GetModel().State != EUmEdgeState::Reveal)) {
            RecordBug(TEXT("COMBAT_ATTACK_FACEUP_SHOWN_FACEDOWN"),
                      FString::Printf(TEXT("bAttackFaceUp=1 but UUmHudCombatEdge State=%s bFace=%d"),
                                      UmHudCombatEdge::StateName(AtkE->GetModel().State),
                                      AtkE->GetModel().bFace ? 1 : 0),
                      true);
          } else if (AtkE) {
            RequestTourneyShot(FString::Printf(TEXT("fix-attack-faceup-m%03d"), T.Job.MatchIndex));
          }
        }
      }
    }

    // 2D. Audit Large fighter SecondaryX/SecondaryY attack range desync.
    for (const FS08BoardFighter& A : MatchState.Fighters) {
      if (!A.IsAlive()) continue;
      for (const FS08BoardFighter& B : MatchState.Fighters) {
        if (!B.IsAlive() || B.OwnerId == A.OwnerId) continue;
        if (!A.bIsLarge && !B.bIsLarge) continue;
        const bool bPrimaryAdj = MatchState.BoardModel.IsAdjacent(FIntPoint(A.X, A.Y), FIntPoint(B.X, B.Y));
        bool bSecondaryAdj = false;
        if (A.bIsLarge && A.SecondaryX >= 0 &&
            MatchState.BoardModel.IsAdjacent(FIntPoint(A.SecondaryX, A.SecondaryY), FIntPoint(B.X, B.Y))) {
          bSecondaryAdj = true;
        }
        if (B.bIsLarge && B.SecondaryX >= 0 &&
            MatchState.BoardModel.IsAdjacent(FIntPoint(A.X, A.Y), FIntPoint(B.SecondaryX, B.SecondaryY))) {
          bSecondaryAdj = true;
        }
        if (bSecondaryAdj && !bPrimaryAdj &&
            !FS09CommandUi::IsTargetInAttackRange(MatchState.BoardModel, A, B)) {
          RecordBug(TEXT("LARGE_FIGHTER_SECONDARY_RANGE_BUG"),
                    FString::Printf(TEXT("attacker=%s(%d,%d/%d,%d) target=%s(%d,%d/%d,%d) adjacent via secondary but IsTargetInAttackRange=false"),
                                    *A.Name, A.X, A.Y, A.SecondaryX, A.SecondaryY, *B.Name, B.X, B.Y, B.SecondaryX,
                                    B.SecondaryY),
                    true);
        }
      }
    }

    // 2E. Audit Alice stance choice UI & Heorot door UI once per match on Turn 1.
    if (!T.bAliceStanceChecked && T.Job.HeroSlug == TEXT("alice") && CanChooseAliceStartStance()) {
      T.bAliceStanceChecked = true;
      const bool bHasStancePrompt =
          UmHud.IsValid() && UmHud->Pending.IsValid() && UmHud->Pending->IsShown() &&
          UmHud->Pending->GetModel().HeadId == TEXT("alice-start-stance");
      if (!bHasStancePrompt) {
        RecordBug(TEXT("MISSING_UI_ALICE_STANCE_CHOICE"),
                  TEXT("Alice starts game with stanceChoiceAtStart=true but UUmHudPending did not show alice-start-stance"),
                  true);
      } else {
        RequestTourneyShot(FString::Printf(TEXT("fix-alice-stance-m%03d"), T.Job.MatchIndex));
      }
    }
    if (!T.bHeorotDoorChecked &&
        (T.Job.BoardId == TEXT("cc955ce4da46ae88f3039fbf2") ||
         Flow->GetBoardKeyName(T.Job.BoardId).Contains(TEXT("Heorot"), ESearchCase::IgnoreCase))) {
      T.bHeorotDoorChecked = true;
      if (!MatchState.BoardModel.Mechanics.DoorState.IsConfigured()) {
        RecordBug(TEXT("MISSING_UI_HEOROT_DOOR_CONTROL"),
                  TEXT("Heorot board did not decode Mechanics.DoorState for interactive door UI"),
                  true);
      }
    }
  }

  // 3) Check GAME_OVER completion.
  if (Snap.Phase == TEXT("GAME_OVER") || Hud.bGameOver) {
    if (Hud.bOutcomeUnknown) {
      RecordBug(TEXT("GAMEOVER_OUTCOME_UNKNOWN"),
                FString::Printf(TEXT("GAME_OVER reached at seq=%d with bOutcomeUnknown=true"), Snap.SequenceNumber),
                true);
    }
    // Wait briefly for ResultGate (or fast-forward death staging if animations are none).
    if (MatchPresentation && MatchPresentation->CombatStage.IsActive()) {
      TArray<FString> SkipLines;
      TArray<FS09CombatStageEvent> SkipEvents;
      MatchPresentation->CombatStage.Skip(NowMs(), TEXT("tourney"), MatchPresentation->CueDispatcher, SkipLines, SkipEvents);
      RunCombatEvents(SkipEvents);
    }
    WriteMatchDone(TEXT("FINISHED"), Hud.OutcomeWord());
    T.State = FS09TourneyRuntime::EState::LeavingToLobby;
    T.LeaveSentAt = -1.0f;
    return;
  }

  // 4) Stall / max duration guard.
  const float MatchAge = Elapsed - T.MatchStartElapsed;
  const float StallAge = Elapsed - T.LastProgressElapsed;
  if (StallAge > 16.0f || MatchAge > T.Job.MaxDurationSec) {
    const FString Why = StallAge > 16.0f
                            ? FString::Printf(TEXT("STALL %.1fs at seq=%d phase=%s mode=%d pending=%s"),
                                              StallAge, Snap.SequenceNumber, *Snap.Phase,
                                              static_cast<int32>(CommandUi.Mode),
                                              CommandUi.bHasPendingChoice ? *CommandUi.PendingChoice.Type : TEXT("-"))
                            : FString::Printf(TEXT("TIMEOUT %.1fs at seq=%d turns=%d"),
                                              MatchAge, Snap.SequenceNumber, Snap.TurnCount);
    if (StallAge > 16.0f) {
      RecordBug(TEXT("MATCH_STALL"), Why, true);
    }
    WriteMatchDone(StallAge > 16.0f ? TEXT("STALLED") : TEXT("TIMEOUT"), Why);
    T.State = FS09TourneyRuntime::EState::LeavingToLobby;
    T.LeaveSentAt = -1.0f;
    return;
  }

  // Fast-forward presentation holds AFTER audit so 630 matches complete smoothly in real UE5.
  if (MatchPresentation) {
    if (MatchPresentation->CardSlot.HoldsEffect()) {
      TArray<FString> Lines;
      if (MatchPresentation->CardSlot.Skip(NowMs(), TEXT("tourney"), Lines)) {
        OnCardSlotReleased(true, TEXT("tourney"));
      }
    }
    if (MatchPresentation->CombatStage.IsSkippable(NowMs())) {
      TArray<FString> Lines;
      TArray<FS09CombatStageEvent> Events;
      MatchPresentation->CombatStage.Skip(NowMs(), TEXT("tourney"), MatchPresentation->CueDispatcher, Lines, Events);
      RunCombatEvents(Events);
    }
  }

  // 5) Gate & pacing checks.
  if (Flow->IsManeuverInFlight()) return;
  if (Elapsed < T.NextActionAt) return;

  // Turn boundary bookkeeping.
  if (Hud.bViewerTurn && Snap.TurnCount != T.LastTurnCount) {
    T.LastTurnCount = Snap.TurnCount;
    T.SchemesPlayedThisTurn = 0;
    T.BlockedAttackCardIdsThisTurn.Reset();
    T.BlockedSchemeInstanceIds.Reset();
  }

  // Helper: score a card for coverage priority (unplayed priority cards first, then least played this match).
  auto CardCoverageScore = [&](const FS09CardView& Card) -> int32 {
    const FString CatId = !Card.CardId.IsEmpty() ? Card.CardId : Card.Name;
    if (T.Job.PriorityCardIds.Contains(CatId) || T.Job.PriorityCardNames.Contains(Card.Name)) {
      if (!T.MatchCardsPlayed.Contains(CatId)) return 1000;
    }
    const int32 PlayedCount = T.MatchCardPlayCounts.FindRef(CatId);
    return FMath::Max(0, 100 - PlayedCount * 20);
  };

  // ---- 5A: COMBAT DEFENSE WINDOW --------------------------------------------
  if (CommandUi.Mode == ES09CommandMode::CombatDefense) {
    const FS09PlayerPanel* Own = Hud.ViewerPanel();
    if (!Own) return;
    const FS09CardView* BestDef = nullptr;
    int32 BestScore = -1;
    FString Reason;
    for (const FS09CardView& Card : Own->Cards) {
      if (Card.bHidden) continue;
      // Probe legality by toggling on and checking, then keep best.
      const int32 Score = CardCoverageScore(Card);
      if (Score <= BestScore) continue;
      const FString PrevDef = CommandUi.DefenseCardId;
      if (CommandUi.ToggleDefenseCard(Card.InstanceId, Snap, MatchState.Fighters, Reason)) {
        BestDef = &Card;
        BestScore = Score;
      } else if (!PrevDef.IsEmpty()) {
        CommandUi.DefenseCardId = PrevDef;
      }
    }
    if (BestDef) {
      if (CommandUi.DefenseCardId != BestDef->InstanceId) {
        CommandUi.ToggleDefenseCard(BestDef->InstanceId, Snap, MatchState.Fighters, Reason);
      }
      if (ConfirmCombat()) {
        RecordCardPlay(*BestDef, TEXT("defense"));
        T.NextActionAt = Elapsed + 0.08f;
      }
    } else {
      NoDefenseCommand();
      T.NextActionAt = Elapsed + 0.08f;
    }
    return;
  }

  // ---- 5B: COMBAT RESOLVE WINDOW --------------------------------------------
  if (CommandUi.Mode == ES09CommandMode::CombatResolve) {
    if (CommandUi.PendingQueue.Num() > 0 || CommandUi.Combat.bRevealed) return;
    const FString RKey = FString::Printf(TEXT("%d:%s:%s"), Snap.SequenceNumber, *CommandUi.Combat.AttackerId,
                                         *CommandUi.Combat.TargetFighterId);
    if (T.ResolveKey != RKey) {
      T.ResolveKey = RKey;
      T.ResolveAttempts = 0;
      // Host resolves right away, joiner staggers 1.50s to avoid concurrent resolveCombat races when ON_REVEAL/AFTER pending opens.
      T.ResolveNextAt = Elapsed + (T.bHost ? 0.04f : 1.50f);
    }
    if (Elapsed < T.ResolveNextAt || T.ResolveAttempts >= 4) return;
    FString GateReason;
    if (CommandUi.CanResolveCombat(Snap, GateReason) && Flow->CanIssueCombatCommand(GateReason)) {
      ++T.ResolveAttempts;
      T.ResolveNextAt = Elapsed + 0.6f;
      ResolveCombatCommand();
    }
    return;
  }

  // Reset per-head retry counter whenever we leave PendingChoice (UIBUG-006).
  if (CommandUi.Mode != ES09CommandMode::PendingChoice) {
    T.SameHeadId.Reset();
    T.SameHeadAttempts = 0;
  }

  // ---- 5C: PENDING CHOICE ---------------------------------------------------
  if (CommandUi.Mode == ES09CommandMode::PendingChoice && CommandUi.bHasPendingChoice) {
    const FS08PendingEffect& H = CommandUi.PendingChoice;
    if (T.SameHeadId != H.Id) {
      T.SameHeadId = H.Id;
      T.SameHeadAttempts = 0;
    }
    if (T.SameHeadAttempts >= 4) {
      if (H.bOptional && T.SameHeadAttempts == 4) {
        ++T.SameHeadAttempts;
        DeclinePendingChoiceCommand();
        T.NextActionAt = Elapsed + 0.15f;
      }
      return;
    }

    FString Reason;
    bool bPicked = false;
    const FString& Type = H.Type;

    if (Type == TEXT("MOVE") || Type == TEXT("PLACE") || Type == TEXT("CHOOSE_SPACE")) {
      TArray<FString> LegalFighters;
      CommandUi.PendingLegalFighters(MatchState.Fighters, LegalFighters);
      if ((Type == TEXT("MOVE") || Type == TEXT("PLACE")) && LegalFighters.Num() > 0) {
        for (const FString& FighterId : LegalFighters) {
          if (!CommandUi.SelectPendingFighter(FighterId, Snap, MatchState.Fighters, Reason)) continue;
          const TSet<uint64> CellSet =
              CommandUi.ComputePendingCells(Snap, MatchState.BoardModel, MatchState.Fighters);
          TArray<uint64> Cells = CellSet.Array();
          // Prefer moving off current space when possible so movement effects actually exercise pathing.
          if (const FS08BoardFighter* Me = FindFighter(FighterId)) {
            const uint64 Here = FS08BoardModel::CellKey(Me->X, Me->Y);
            Cells.StableSort([Here](const uint64& A, const uint64& B) { return A != Here && B == Here; });
          }
          for (const uint64 Key : Cells) {
            const int32 X = static_cast<int32>(Key >> 32);
            const int32 Y = static_cast<int32>(Key & 0xFFFFFFFF);
            if (CommandUi.SelectPendingCell(X, Y, Snap, MatchState.BoardModel, MatchState.Fighters, Reason)) {
              bPicked = true;
              break;
            }
          }
          if (bPicked) break;
          CommandUi.PendingFighterId.Reset();
        }
        if (!bPicked && Type == TEXT("MOVE")) {
          const FS09PendingMovePrompt Prompt =
              CommandUi.DescribePendingMovePlace(MatchState.BoardModel, MatchState.Fighters);
          if (Prompt.bValid && Prompt.bCanStay) {
            ++T.SameHeadAttempts;
            StayPendingInPlaceCommand();
            T.NextActionAt = Elapsed + 0.12f;
            return;
          }
        }
      } else {
        const TSet<uint64> Cells = CommandUi.ComputePendingCells(Snap, MatchState.BoardModel, MatchState.Fighters);
        for (const uint64 Key : Cells) {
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
      if (H.Options.Num() > 0) {
        int32 OptIdx = (T.Job.MatchIndex + T.PendingCounter + T.SameHeadAttempts) % H.Options.Num();
        if (T.Job.bPreferNotToBeOption && H.Options.Num() >= 2 &&
            (H.Id.Contains(TEXT("hamlet"), ESearchCase::IgnoreCase) ||
             H.Text.Contains(TEXT("Not To Be"), ESearchCase::IgnoreCase) ||
             H.Text.Contains(TEXT("не быть"), ESearchCase::IgnoreCase))) {
          OptIdx = 1;  // Take 2 damage -> activates HAMLET_DAMAGED ("Not To Be")
        } else if (T.Job.PreferredNumberChoice >= 0 && H.Mode == TEXT("NUMBER")) {
          for (int32 Oi = 0; Oi < H.Options.Num(); ++Oi) {
            if (FCString::Atoi(*H.Options[Oi].Label) == T.Job.PreferredNumberChoice) {
              OptIdx = Oi;
              break;
            }
          }
        }
        if (CommandUi.SelectPendingOption(OptIdx, Reason)) {
          bPicked = true;
        }
      }
    } else if (H.IsRevealedCardChoice() || Type == TEXT("DISCARD_CARDS") || Type == TEXT("BOOST_CHOICE")) {
      TArray<FString> Pool;
      int32 Need = 0;
      if (CommandUi.PendingCardPickPlan(Snap, Pool, Need)) {
        FS09AutoDraftTransitions::ResetStalePendingCardPicks(CommandUi.PendingCardIds);

        // Special case 1: INSPECT_OPPONENT_HAND (Need == 0)
        if (Need == 0) {
          FS09PendingChoiceCommand Probe;
          if (CommandUi.ConfirmPendingChoice(Snap, false, Probe, Reason)) {
            bPicked = true;
          }
        } else {
          // Filter pool for BOOST_CHOICE to valid printed positive boosts (avoid Loki Tricks / Sinbad Voyages)
          if (Type == TEXT("BOOST_CHOICE")) {
            if (const FS09PlayerPanel* Own = Hud.ViewerPanel()) {
              TArray<FString> ValidBoostPool;
              for (const FString& Id : Pool) {
                const FS09CardView* Found = Own->Cards.FindByPredicate(
                    [&Id](const FS09CardView& C) { return C.InstanceId == Id; });
                if (Found && TourneyIsValidBoostCard(*Found)) {
                  ValidBoostPool.Add(Id);
                }
              }
              if (T.Job.bForceBoost) {
                ValidBoostPool.Sort([&](const FString& A, const FString& B) {
                  const FS09CardView* CA = Own->Cards.FindByPredicate([&A](const FS09CardView& C) { return C.InstanceId == A; });
                  const FS09CardView* CB = Own->Cards.FindByPredicate([&B](const FS09CardView& C) { return C.InstanceId == B; });
                  return (CA ? CardCoverageScore(*CA) : 0) > (CB ? CardCoverageScore(*CB) : 0);
                });
              }
              Pool = MoveTemp(ValidBoostPool);
            }
          }
          // Special case 2: REVEAL_MATCHING_PAIR (Annie Christmas — Quite a Pair): pick 2 cards with identical Name!
          if (H.CardChoice == TEXT("REVEAL_MATCHING_PAIR") && Need == 2) {
            TArray<FS09CardView> RevCards;
            CommandUi.PendingRevealedCards(RevCards);
            TArray<FString> PairIds;
            for (int32 I = 0; I < RevCards.Num() && PairIds.IsEmpty(); ++I) {
              if (!Pool.Contains(RevCards[I].InstanceId)) continue;
              for (int32 J = I + 1; J < RevCards.Num(); ++J) {
                if (!Pool.Contains(RevCards[J].InstanceId)) continue;
                if (!RevCards[I].Name.IsEmpty() && RevCards[I].Name == RevCards[J].Name) {
                  PairIds.Add(RevCards[I].InstanceId);
                  PairIds.Add(RevCards[J].InstanceId);
                  break;
                }
              }
            }
            if (PairIds.Num() == 2) {
              Pool = MoveTemp(PairIds);
            } else if (H.bOptional) {
              Pool.Reset();  // No matching pair -> decline cleanly
            }
          }

          const int32 TargetCount = H.bFlexibleCardCount ? FMath::Min(Need, Pool.Num()) : Need;
          if (TargetCount > 0 && Pool.Num() >= TargetCount) {
            TArray<FString> PickedIds;
            for (const FString& Id : Pool) {
              if (PickedIds.Num() >= TargetCount) break;
              if (CommandUi.TogglePendingCard(Id, Snap, Reason)) {
                PickedIds.Add(Id);
              }
            }
            if (PickedIds.Num() == TargetCount) {
              FS09PendingChoiceCommand Probe;
              if (CommandUi.ConfirmPendingChoice(Snap, false, Probe, Reason)) {
                bPicked = true;
              } else {
                FS09AutoDraftTransitions::ResetStalePendingCardPicks(CommandUi.PendingCardIds);
              }
            } else {
              FS09AutoDraftTransitions::ResetStalePendingCardPicks(CommandUi.PendingCardIds);
            }
          }
        }
      }
    }

    if (bPicked) {
      if (ConfirmCombat()) {
        ++T.SameHeadAttempts;
        ++T.PendingCounter;
        // Record boost card if BOOST_CHOICE
        if (Type == TEXT("BOOST_CHOICE") && CommandUi.PendingCardIds.Num() > 0) {
          if (const FS09CardView* Found = T.KnownHandCards.Find(CommandUi.PendingCardIds[0])) {
            RecordCardPlay(*Found, TEXT("combat_boost"));
          }
        }
        T.NextActionAt = Elapsed + 0.08f;
      } else {
        // Command gate temporarily busy (e.g. WS connecting on turn 1 seq=1): wait without burning SameHeadAttempts!
        T.NextActionAt = Elapsed + 0.15f;
      }
    } else if (H.bOptional) {
      ++T.SameHeadAttempts;
      DeclinePendingChoiceCommand();
      T.NextActionAt = Elapsed + 0.12f;
    } else {
      ++T.SameHeadAttempts;
      RecordBug(TEXT("PENDING_MANDATORY_NO_LEGAL_PICK"),
                FString::Printf(TEXT("id=%s type=%s cardChoice=%s mode=%s value=%d options=%d"),
                                *H.Id, *H.Type, *H.CardChoice, *H.Mode, H.bHasValue ? H.Value : -1, H.Options.Num()),
                true);
      T.NextActionAt = Elapsed + 0.5f;
    }
    return;
  }

  // ---- 5D: DISCARD TO HAND LIMIT --------------------------------------------
  if (CommandUi.Mode == ES09CommandMode::DiscardDraft) {
    const FS09PlayerPanel* Own = Hud.ViewerPanel();
    if (!Own) return;
    FString Reason;
    // Discard non-priority cards first so priority cards stay in hand to be played!
    TArray<const FS09CardView*> Sorted;
    for (const FS09CardView& Card : Own->Cards) {
      if (!Card.bHidden) Sorted.Add(&Card);
    }
    Sorted.Sort([&](const FS09CardView& A, const FS09CardView& B) {
      return CardCoverageScore(A) < CardCoverageScore(B);
    });
    for (const FS09CardView* Card : Sorted) {
      if (CommandUi.DiscardSelection.Num() >= CommandUi.PendingDiscard.Count) break;
      CommandUi.ToggleDiscardCard(Card->InstanceId, Snap, Reason);
    }
    if (CommandUi.DiscardSelection.Num() == CommandUi.PendingDiscard.Count) {
      ConfirmDraft();
      T.NextActionAt = Elapsed + 0.1f;
    }
    return;
  }

  // ---- 5E: MANEUVER DRAFT (APPROACH WITH ALL LIVING FIGHTERS + OPTIONAL BOOST) ----
  if (CommandUi.Mode == ES09CommandMode::ManeuverDraft) {
    TSet<uint64> Reserved;
    // Move EVERY living own fighter (handles multi-hero teams like Sisters/Raptors/Cloak&Dagger and vanished heroes!)
    for (const FS08BoardFighter& Fighter : MatchState.Fighters) {
      if (Fighter.OwnerId != CommandUi.ViewerId || !Fighter.IsAlive()) continue;
      if (FS09DraftEval::IsImmobilized(Fighter)) continue;
      const int32 Allowance = FS08BoardModel::FighterMovement(Fighter);
      if (Allowance <= 0) continue;

      CommandUi.SelectFighter(Fighter.Id, Snap, MatchState.BoardModel, MatchState.Fighters);
      FIntPoint Dest(-1, -1);
      int32 FromDist = 0, ToDist = 0, Steps = 0;
      FString Reason;
      bool bMoved = false;
      if (FS08BoardModel::PickApproachDestination(MatchState.BoardModel, MatchState.Fighters, Fighter.Id, Allowance,
                                                  Dest, FromDist, ToDist, Steps) &&
          !Reserved.Contains(FS08BoardModel::CellKey(Dest.X, Dest.Y))) {
        if (CommandUi.SetDestination(Fighter.Id, Dest.X, Dest.Y, Snap, MatchState.BoardModel, MatchState.Fighters,
                                     Reason)) {
          // Verify Ok without unresolved NeedBoost
          bool bOk = false;
          for (const FS09DraftMove& M : CommandUi.Moves) {
            if (M.FighterId == Fighter.Id && M.Status == ES09DraftMoveStatus::Ok) bOk = true;
          }
          if (bOk) {
            Reserved.Add(FS08BoardModel::CellKey(Dest.X, Dest.Y));
            bMoved = true;
          } else {
            CommandUi.ClearMove(Fighter.Id, MatchState.BoardModel, MatchState.Fighters);
          }
        }
      }
      if (!bMoved) {
        if (S08GmAutoDrive::StepOneCell(CommandUi, Snap, MatchState.BoardModel, MatchState.Fighters, Fighter.Id)) {
          for (const FS09DraftMove& M : CommandUi.Moves) {
            if (M.FighterId == Fighter.Id) Reserved.Add(FS08BoardModel::CellKey(M.DestX, M.DestY));
          }
        }
      }
    }

    // Exercise maneuver boost: once per normal match when hand >= 5 (burning an already-covered card first
    // so scripted/uncovered combat cards aren't wasted), OR every maneuver when Job.bForceBoost is explicitly set!
    if ((T.ManeuversThisMatch == 1 && !T.Job.QaConfigJson.Contains(TEXT("SCRIPTED_REFILL_QUEUE"))) || T.Job.bForceBoost) {
      if (const FS09PlayerPanel* Own = Hud.ViewerPanel()) {
        if (Own->Cards.Num() >= (T.Job.bForceBoost ? 2 : 5)) {
          const FS09CardView* PickedBoost = nullptr;
          int32 BestBoostScore = -1;
          for (const FS09CardView& Card : Own->Cards) {
            if (!TourneyIsValidBoostCard(Card)) continue;
            const int32 Sc = T.Job.bForceBoost ? CardCoverageScore(Card) : (1000 - CardCoverageScore(Card));
            if (Sc > BestBoostScore) {
              BestBoostScore = Sc;
              PickedBoost = &Card;
            }
          }
          if (PickedBoost) {
            FString BoostWhy;
            if (CommandUi.ToggleBoostCard(PickedBoost->InstanceId, Snap, MatchState.BoardModel, MatchState.Fighters, BoostWhy)) {
              RecordCardPlay(*PickedBoost, TEXT("maneuver_boost"));
            }
          }
        }
      }
    }

    ++T.ManeuversThisMatch;
    ConfirmDraft();
    T.NextActionAt = Elapsed + 0.08f;
    return;
  }

  // ---- 5E2: RECOVER STRANDED ATTACK DRAFT (UIBUG-005) -----------------------
  if (CommandUi.Mode == ES09CommandMode::AttackDraft && !Flow->IsManeuverInFlight() && !Flow->IsAwaitingStateRecovery()) {
    CommandUi.Mode = ES09CommandMode::None;
    CommandUi.AttackAttackerId.Reset();
    CommandUi.AttackTargetId.Reset();
    CommandUi.AttackCardId.Reset();
    CommandUi.CloseAttackAbilityPrompt();
    RefreshHud();
    T.NextActionAt = Elapsed + 0.08f;
    return;
  }

  // ---- 5E3: ALICE START-OF-GAME STANCE CHOICE UI (UIBUG-010) ----------------
  if (CanChooseAliceStartStance()) {
    AliceStanceOptionIndex = (T.Job.MatchIndex % 2 == 0) ? 0 : 1;
    bAliceStanceCollapsed = false;
    RefreshHud();
    if (ConfirmAliceStartStance()) {
      T.NextActionAt = Elapsed + 0.12f;
      return;
    }
  }

  // ---- 5E4: HEOROT PORTABLE DOOR UI EXERCISE (UIBUG-010) --------------------
  if (T.ManeuversThisMatch == 1 && Hud.ActionsRemaining >= 1) {
    const TArray<FHeorotDoorOption> DoorOpts = AvailableHeorotDoorActions();
    for (const FHeorotDoorOption& Opt : DoorOpts) {
      if (!Opt.bClosed) {  // Closing costs 0 movement and exercises real ToggleDoor UI path!
        RequestTourneyShot(FString::Printf(TEXT("fix-heorot-door-m%03d"), T.Job.MatchIndex));
        if (ToggleHeorotDoorCommand(Opt)) {
          ++T.ManeuversThisMatch;  // exercise once per match
          T.NextActionAt = Elapsed + 0.12f;
          return;
        }
      }
    }
  }

  // ---- 5F: OWN TURN ACTION SELECTION (PRIORITY SCHEME -> PRIORITY ATTACK -> SCHEME -> ATTACK -> MANEUVER -> END) ----
  if (!Hud.bViewerTurn || CommandUi.Mode != ES09CommandMode::None) return;
  if (CommandUi.bHasPendingChoice || !FS08Contracts::PendingManeuverId(Snap).IsEmpty()) return;

  if (Hud.ActionsRemaining == 0) {
    if (FS08FlowController::IsEndTurnPhase(Snap.Phase)) {
      EndTurnCommand();
      T.NextActionAt = Elapsed + 0.08f;
    }
    return;
  }

  if (Snap.Phase != TEXT("ACTION_MANEUVER") && Snap.Phase != TEXT("ACTION_ATTACK")) return;

  const FS09PlayerPanel* Own = Hud.ViewerPanel();

  // Gather best legal Scheme in hand.
  const FS09CardView* BestScheme = nullptr;
  int32 BestSchemeScore = -1;
  if (Own && T.SchemesPlayedThisTurn < 2 && T.SchemeRejectsThisTurn < 2) {
    for (const FS09CardView& Card : Own->Cards) {
      if (Card.bHidden || Card.CardType != TEXT("SCHEME")) continue;
      if (T.BlockedSchemeInstanceIds.Contains(Card.InstanceId)) continue;
      if (!FS09CommandUi::SchemePlayableByLivingFighters(Card, MatchState.Fighters, CommandUi.ViewerId)) continue;
      const int32 Score = CardCoverageScore(Card);
      if (Score > BestSchemeScore) {
        BestSchemeScore = Score;
        BestScheme = &Card;
      }
    }
  }

  // Gather best legal (Attacker, Target, Card) using FULL IsTargetInAttackRange (melee + ranged + AttackRange>=2!).
  FString BestAttackerId, BestTargetId;
  const FS09CardView* BestAttackCard = nullptr;
  int32 BestAttackScore = -1;
  bool bBestWitnessRangedViolation = false;

  FString DraftReason;
  FString GateReason;
  if (Own && T.AttackRejectsThisTurn < 3 && CommandUi.CanOpenAttackDraft(Snap, DraftReason) &&
      Flow->CanIssueCombatCommand(GateReason)) {
    for (const FS08BoardFighter& Attacker : MatchState.Fighters) {
      if (Attacker.OwnerId != CommandUi.ViewerId || !Attacker.IsAlive()) continue;
      for (const FS08BoardFighter& Enemy : MatchState.Fighters) {
        if (Enemy.OwnerId == CommandUi.ViewerId || !Enemy.IsAlive()) continue;
        if (!FS09CommandUi::IsTargetInAttackRange(MatchState.BoardModel, Attacker, Enemy)) continue;
        const bool bAdj = FS09CommandUi::AreFightersAdjacent(MatchState.BoardModel, Attacker, Enemy);
        for (const FS09CardView& Card : Own->Cards) {
          if (Card.bHidden) continue;
          if (T.BlockedAttackCardIdsThisTurn.Contains(Card.InstanceId)) continue;
          if (Card.CardType != TEXT("ATTACK") && Card.CardType != TEXT("VERSATILE") &&
              Card.CardType != TEXT("UNIVERSAL")) {
            continue;
          }
          if (!FS09CommandUi::BannerAllowsFighter(Card.BannerName, Attacker.Name)) continue;

          // Audit Tomoe Gozen's "Witness My Last Battle" adjacent-only card rule!
          if (!bAdj && (Card.CardId.Contains(TEXT("witness-my-last-battle")) ||
                        Card.Name.Equals(TEXT("Witness My Last Battle"), ESearchCase::IgnoreCase))) {
            if (!FS09CommandUi::CardRequiresAdjacentTarget(Card)) {
              RecordBug(TEXT("CARD_RULE_WITNESS_RANGED_ALLOW"),
                        FString::Printf(TEXT("Tomoe Gozen card '%s' allowed non-adjacent target %s in UE5 UI"),
                                        *Card.Name, *Enemy.Name),
                        true);
              bBestWitnessRangedViolation = true;
            }
            continue;
          }

          int32 Score = CardCoverageScore(Card);
          if (bAdj) Score += 5;
          if (T.Job.bTargetSidekickFirst && !Enemy.bIsHero) Score += 35;
          if (Score > BestAttackScore) {
            BestAttackScore = Score;
            BestAttackerId = Attacker.Id;
            BestTargetId = Enemy.Id;
            BestAttackCard = &Card;
          }
        }
      }
    }
  }
  (void)bBestWitnessRangedViolation;

  // Decision order:
  // 1) Priority (unplayed) Scheme or Priority (unplayed) Attack (whichever scores higher; schemes beat equal score so schemes get coverage)
  // 2) Any Attack (drives matches to GAME_OVER swiftly)
  // 3) Any Scheme (when no attack is available and < 2 schemes played this turn)
  // 4) Maneuver (approach enemies & draw new cards!)
  const bool bPlaySchemeFirst =
      BestScheme && (!BestAttackCard || (BestSchemeScore >= 1000 && BestSchemeScore >= BestAttackScore) ||
                     (T.SchemesPlayedThisTurn == 0 && (T.AttacksThisMatch % 3 == 2)));

  if (bPlaySchemeFirst && BestScheme) {
    if (Flow->PlayScheme(BestScheme->InstanceId)) {
      ++T.SchemesPlayedThisTurn;
      T.BlockedSchemeInstanceIds.Add(BestScheme->InstanceId);
      RecordCardPlay(*BestScheme, TEXT("scheme"));
      NoteActionChosen(TEXT("scheme"));
      T.NextActionAt = Elapsed + 0.12f;
      return;
    }
  }

  if (BestAttackCard && !BestAttackerId.IsEmpty() && !BestTargetId.IsEmpty()) {
    FString Why;
    CommandUi.Mode = ES09CommandMode::AttackDraft;
    bool bReady = CommandUi.SelectAttacker(BestAttackerId, MatchState.BoardModel, MatchState.Fighters, Why) &&
                  CommandUi.SelectTarget(BestTargetId, MatchState.BoardModel, MatchState.Fighters, Why) &&
                  CommandUi.ToggleAttackCard(BestAttackCard->InstanceId, Snap, MatchState.Fighters, Why);
    if (bReady) {
      // Exercise hero attack-ability boost (e.g., King Arthur) when available and we have a spare valid boost card!
      if (CommandUi.AttackAbilityAvailable(Snap, MatchState.Fighters)) {
        CommandUi.OpenAttackAbilityPrompt();
        const TArray<FS09CardView> BoostCards = CommandUi.AttackAbilityBoostCards(Snap);
        // Audit whether AttackAbilityBoostCards leaked any boost=0 Trick card!
        for (const FS09CardView& BC : BoostCards) {
          if (BC.BoostValue <= 0) {
            RecordBug(TEXT("ABILITY_BOOST_ZERO_OFFERED"),
                      FString::Printf(TEXT("hero=%s AttackAbilityBoostCards offered boost<=0 card=%s"),
                                      *T.Job.HeroSlug, *BC.Name),
                      true);
          }
        }
        if (BoostCards.Num() > 0 && (T.AttacksThisMatch % 2 == 0)) {
          FString BoostWhy;
          for (const FS09CardView& BC : BoostCards) {
            if (!TourneyIsValidBoostCard(BC)) continue;
            if (CommandUi.ToggleAttackAbilityBoost(BC.InstanceId, Snap, BoostWhy)) {
              RecordCardPlay(BC, TEXT("ability_boost"));
              break;
            }
          }
        }
      }
      if (ConfirmCombat()) {
        ++T.AttacksThisMatch;
        RecordCardPlay(*BestAttackCard, TEXT("attack"));
        T.NextActionAt = Elapsed + 0.08f;
        return;
      }
    }
    // Reset cleanly if draft could not dispatch.
    CommandUi.Mode = ES09CommandMode::None;
    CommandUi.AttackAttackerId.Reset();
    CommandUi.AttackTargetId.Reset();
    CommandUi.AttackCardId.Reset();
    CommandUi.AttackAbilityBoostCardId.Reset();
    CommandUi.CloseAttackAbilityPrompt();
  }

  if (BestScheme) {
    if (Flow->PlayScheme(BestScheme->InstanceId)) {
      ++T.SchemesPlayedThisTurn;
      T.BlockedSchemeInstanceIds.Add(BestScheme->InstanceId);
      RecordCardPlay(*BestScheme, TEXT("scheme"));
      NoteActionChosen(TEXT("scheme"));
      T.NextActionAt = Elapsed + 0.12f;
      return;
    }
  }

  // Otherwise Maneuver to draw cards and close distance!
  BeginManeuverCommand();
  T.NextActionAt = Elapsed + 0.12f;
}

#endif  // !UE_BUILD_SHIPPING
