// Backend-less S09 HUD probe (-S09HudProbe), fixture loader, and queued evidence screenshot capture.
#include "S08FlowGameMode.h"
#include "S08FlowGameModeInternal.h"
#include "S08BoardActor.h"
#include "S08FighterActor.h"
#include "S08Render.h"
#include "S08TraceLog.h"
#include "Async/Async.h"
#include "Components/SkeletalMeshComponent.h"
#include "Containers/Queue.h"
#include "Dom/JsonObject.h"
#include "Dom/JsonValue.h"
#include "Engine/Engine.h"
#include "Engine/GameViewportClient.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/World.h"
#include "Framework/Application/SlateApplication.h"
#include "GameFramework/PlayerController.h"
#include "HAL/FileManager.h"
#include "HAL/PlatformMisc.h"
#include "HAL/PlatformProcess.h"
#include "HAL/PlatformTime.h"
#include "ImageUtils.h"
#include "InputCoreTypes.h"
#include "InputKeyEventArgs.h"
#include "Misc/CommandLine.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Modules/ModuleManager.h"
#include "Serialization/JsonSerializer.h"
#include "Serialization/JsonWriter.h"
#include "Templates/Atomic.h"
#include "UnrealClient.h"
#include "Widgets/Layout/SConstraintCanvas.h"
#include "Widgets/SViewport.h"

/** BUG-LIVE-09: thread-safe state shared between Game Thread and ThreadPool PNG/SHA-256 workers. */
struct FS08AsyncScreenshotState {
  TAtomic<int32> PendingCount{0};
  TQueue<FString, EQueueMode::Mpsc> CompletedLines;
};

// ---- GD-032/033 backend-less packaged probe --------------------------------
// Proves the Slate HUD actually RENDERS in a packaged client: drives the
// captured fixture-04 host body through the real HUD model + command machine
// (no backend, no login), captures UI-inclusive shots of both overlay states
// and checks that a Slate-routed key event reaches the same handler chain
// the manual UI path uses.

namespace S08GmInternal {
// A captured gameState(gameId) response {"raw": <body object or string>}.
// W4-A -Bench reuses it for its scene (Config/Bench/S08Bench<Map>.json, default
// S08BenchMarmoreal.json, which adds benchViewerId / benchBoardId at the root).
bool LoadGameStateFixture(const FString& File, FS08Snapshot& Out, TSharedPtr<FJsonObject>* OutRoot) {
  FString Text;
  if (!FFileHelper::LoadFileToString(Text, *File)) {
    return false;
  }
  TSharedPtr<FJsonValue> Value;
  FString Problem;
  if (!FS08Contracts::TryParseJsonValue(Text, Value, Problem)) return false;
  const TSharedPtr<FJsonObject>* Root = nullptr;
  if (!Value->TryGetObject(Root) || !Root->IsValid()) return false;
  if (OutRoot) *OutRoot = *Root;
  FString Body;
  const TSharedPtr<FJsonObject>* RawObject = nullptr;
  if ((*Root)->TryGetStringField(TEXT("raw"), Body)) {
    if (!FS08Contracts::TryParseJsonValue(Body, Value, Problem)) return false;
  } else if ((*Root)->TryGetObjectField(TEXT("raw"), RawObject) && RawObject->IsValid()) {
    const TSharedRef<TJsonWriter<>> Writer = TJsonWriterFactory<>::Create(&Body);
    FJsonSerializer::Serialize(RawObject->ToSharedRef(), Writer);
  }
  FString RawState;
  FS08GraphQLError Error;
  return FS08Contracts::ParseGameStateQuery(Body, Out, RawState, Error);
}
}  // namespace S08GmInternal

namespace S08GmProbe {
const TCHAR* S09ProbeHostId = TEXT("cmugykjjb0000wi9w2nq4qlkj");

bool S09ProbeLoadSnapshot(FS08Snapshot& Out) {
  FString Dir;
  if (!FParse::Value(FCommandLine::Get(), TEXT("S08Fixtures="), Dir) || Dir.IsEmpty()) {
    Dir = FPaths::Combine(FPaths::ProjectDir(),
                          TEXT("../../docs/game-design/evidence/S08/fixtures"));
  }
  return S08GmInternal::LoadGameStateFixture(FPaths::Combine(Dir, TEXT("04-game-state-query-host.json")), Out);
}

TSharedRef<FJsonObject> S09ProbeMeta(const FS08Snapshot& Snapshot) {
  return MakeShared<FJsonObject>(*(Snapshot.Metadata->AsObject()));
}

void S09ProbeSetPendingManeuver(FS08Snapshot& Snapshot, const FString& Id) {
  const TSharedRef<FJsonObject> Meta = S09ProbeMeta(Snapshot);
  const TSharedRef<FJsonObject> Pending = MakeShared<FJsonObject>();
  Pending->SetStringField(TEXT("id"), Id);
  Pending->SetStringField(TEXT("playerId"), S09ProbeHostId);
  Meta->SetObjectField(TEXT("pendingManeuver"), Pending);
  Snapshot.Metadata = MakeShared<FJsonValueObject>(Meta);
}

void S09ProbeSetPendingDiscard(FS08Snapshot& Snapshot, int32 Count) {
  const TSharedRef<FJsonObject> Meta = S09ProbeMeta(Snapshot);
  Meta->RemoveField(TEXT("pendingManeuver"));
  const TSharedRef<FJsonObject> Pending = MakeShared<FJsonObject>();
  Pending->SetStringField(TEXT("id"), TEXT("discard:1:9"));
  Pending->SetStringField(TEXT("playerId"), S09ProbeHostId);
  Pending->SetNumberField(TEXT("count"), Count);
  Meta->SetObjectField(TEXT("pendingHandDiscard"), Pending);
  Snapshot.Metadata = MakeShared<FJsonValueObject>(Meta);
}

// Appends a fresh drawn instance (the beginManeuver draw) to the own hand.
void S09ProbeDrawCard(FS08Snapshot& Snapshot, const FString& DrawnId) {
  const TSharedRef<FJsonObject> Hands =
      MakeShared<FJsonObject>(*(Snapshot.HandZones->AsObject()));
  const TSharedPtr<FJsonValue> HandValue = Hands->TryGetField(S09ProbeHostId);
  const TSharedPtr<FJsonObject> Hand = HandValue.IsValid() ? HandValue->AsObject() : nullptr;
  if (!Hand.IsValid()) return;
  const TSharedRef<FJsonObject> NewHand = MakeShared<FJsonObject>(*Hand);
  const TArray<TSharedPtr<FJsonValue>>* Cards = nullptr;
  if (!NewHand->TryGetArrayField(TEXT("cards"), Cards) || !Cards || Cards->Num() == 0) return;
  TArray<TSharedPtr<FJsonValue>> Grown = *Cards;
  const TSharedRef<FJsonObject> Drawn = MakeShared<FJsonObject>(*(*Cards)[0]->AsObject());
  Drawn->SetStringField(TEXT("id"), DrawnId);
  Grown.Add(MakeShared<FJsonValueObject>(Drawn));
  NewHand->SetArrayField(TEXT("cards"), Grown);
  Hands->SetObjectField(S09ProbeHostId, NewHand);
  Snapshot.HandZones = MakeShared<FJsonValueObject>(Hands);
}

// Drops every draft-opening pending: back to the quiet ACTION phase fixture.
void S09ProbeClearPending(FS08Snapshot& Snapshot) {
  const TSharedRef<FJsonObject> Meta = S09ProbeMeta(Snapshot);
  Meta->RemoveField(TEXT("pendingManeuver"));
  Meta->RemoveField(TEXT("pendingHandDiscard"));
  Snapshot.Metadata = MakeShared<FJsonValueObject>(Meta);
}

// Scheme-picker scene hand: two LEGAL schemes (any banner + Harpy banner,
// both playable with the living fixture roster), one non-SCHEME card and one
// dead-banner scheme (Merlin lives on the OPPONENT side only) - the picker
// must accept exactly the two legal ones.
void S09ProbeSetSchemeHand(FS08Snapshot& Snapshot) {
  const TSharedRef<FJsonObject> Hands =
      MakeShared<FJsonObject>(*(Snapshot.HandZones->AsObject()));
  const TSharedPtr<FJsonValue> HandValue = Hands->TryGetField(S09ProbeHostId);
  const TSharedPtr<FJsonObject> Hand = HandValue.IsValid() ? HandValue->AsObject() : nullptr;
  if (!Hand.IsValid()) return;
  const TSharedRef<FJsonObject> NewHand = MakeShared<FJsonObject>(*Hand);
  const TArray<TSharedPtr<FJsonValue>>* Cards = nullptr;
  if (!NewHand->TryGetArrayField(TEXT("cards"), Cards) || !Cards || Cards->Num() == 0) return;
  auto CloneCard = [Cards]() {
    return MakeShared<FJsonObject>(*(*Cards)[0]->AsObject());
  };
  auto Scheme = [&CloneCard](const FString& Id, const FString& Name,
                             const FString& Banner) {
    const TSharedRef<FJsonObject> Card = CloneCard();
    Card->SetStringField(TEXT("id"), Id);
    Card->SetStringField(TEXT("name"), Name);
    Card->SetStringField(TEXT("cardType"), TEXT("SCHEME"));
    Card->SetStringField(TEXT("bannerName"), Banner);
    return Card;
  };
  const TSharedRef<FJsonObject> Attack = CloneCard();
  Attack->SetStringField(TEXT("id"), TEXT("atk-plain::3"));
  Attack->SetStringField(TEXT("name"), TEXT("Clutching Claws"));
  Attack->SetStringField(TEXT("cardType"), TEXT("VERSATILE"));
  TArray<TSharedPtr<FJsonValue>> Rebuilt;
  Rebuilt.Add(MakeShared<FJsonValueObject>(
      Scheme(TEXT("sch-any::1"), TEXT("Restless Spirits"), TEXT(""))));
  Rebuilt.Add(MakeShared<FJsonValueObject>(
      Scheme(TEXT("sch-harpy::2"), TEXT("Winged Frenzy"), TEXT("Harpy"))));
  Rebuilt.Add(MakeShared<FJsonValueObject>(Attack));
  Rebuilt.Add(MakeShared<FJsonValueObject>(
      Scheme(TEXT("sch-dead::4"), TEXT("Forbidden Lore"), TEXT("Merlin"))));
  NewHand->SetArrayField(TEXT("cards"), Rebuilt);
  Hands->SetObjectField(S09ProbeHostId, NewHand);
  Snapshot.HandZones = MakeShared<FJsonValueObject>(Hands);
}
}  // namespace S08GmProbe

void AS08FlowGameMode::SimulateSlateKeyProbe(const FKey& Key, bool bUp) {
  if (!GEngine || !GEngine->GameViewport) {
    FS08Trace::Write(TEXT("S09PROBE key sim: no game viewport"));
    return;
  }
  FSlateApplication& App = FSlateApplication::Get();
  // Route like real hardware: focus the game viewport widget so the event
  // tunnels through Slate into UGameViewportClient::InputKey ->
  // PlayerController input -> the same WasInputKeyJustPressed handlers the
  // manual UI path uses.
  TSharedPtr<SViewport> Viewport = GEngine->GameViewport->GetGameViewportWidget();
  if (!Viewport.IsValid()) {
    FS08Trace::Write(TEXT("S09PROBE key sim: viewport widget missing"));
    return;
  }
  App.SetKeyboardFocus(Viewport.ToSharedRef(), EFocusCause::SetDirectly);
  const FName KeyName = Key.GetFName();
  if (bUp) {
    const FKeyEvent Up(Key, FModifierKeysState(), 0, false, 0, 0);
    App.ProcessKeyUpEvent(Up);
    FS08Trace::Write(FString::Printf(TEXT("S09PROBE slate key %s up sent"), *KeyName.ToString()));
  } else {
    // Arm the route attribution so the handler run on the next tick counts
    // as the REAL Slate path (not the direct InputKey fallback).
    S09KeyRouteArmed = 1;
    const FKeyEvent Down(Key, FModifierKeysState(), 0, false, 0, 0);
    const bool bHandled = App.ProcessKeyDownEvent(Down);
    FS08Trace::Write(FString::Printf(TEXT("S09PROBE slate key %s down sent (handled=%d)"),
                                     *KeyName.ToString(), bHandled ? 1 : 0));
  }
}

void AS08FlowGameMode::RunS09HudProbe() {
  const int32 Step = S09ProbeStep;
  if (Step == 0) {
    if (!S08GmProbe::S09ProbeLoadSnapshot(S09ProbeSnapshot)) {
      FS08Trace::Write(TEXT("S09PROBE fixture load FAILED - exiting"));
      FS08Trace::Close();
      FGenericPlatformMisc::RequestExit(false);
      return;
    }
    if (!FS08BoardModel::DecodeFighters(S09ProbeSnapshot.Fighters, MatchState.Fighters) ||
        !MatchState.BoardModel.Decode(S09ProbeSnapshot.BoardState)) {
      FS08Trace::Write(TEXT("S09PROBE fighters/board decode FAILED - exiting"));
      FS08Trace::Close();
      FGenericPlatformMisc::RequestExit(false);
      return;
    }
    // Negative-control frame FIRST: the 3D board renders with the HUD hidden
    // (Hud.bValid false) - this capture MUST fail every state gate later.
    SyncBoardFromApplied();
    RefreshHud();
    FS08Trace::Write(
        TEXT("S09PROBE markers maneuver=#FF00FF discard=#00FFFF (draft panels only)"));
    FS08Trace::Write(TEXT("S09PROBE board-only view live (HUD hidden - negative control)"));
    TakeEvidenceShot(S09ProbeDir / TEXT("s09-probe-board-only.png"));
    S09ProbeStep = 1;
    S09ProbeNextAt = Elapsed + 5.0f;
    return;
  }
  if (Step == 1) {
    // Hold until the negative-control capture exists, then build the draft.
    if (!FPaths::FileExists(S09ProbeDir / TEXT("s09-probe-board-only.png"))) {
      if (Elapsed < S09ProbeNextAt) return;
      FS08Trace::Write(TEXT("S09PROBE board-only shot never appeared - exiting"));
      FS08Trace::Close();
      FGenericPlatformMisc::RequestExit(false);
      return;
    }
    // Quiet-state baseline hand -> previous-hand set (as HandleApplied does).
    FS09HudModel Baseline;
    Baseline.Build(S09ProbeSnapshot, S08GmProbe::S09ProbeHostId, TSet<FString>(),
                   S09ProbeSnapshot.SequenceNumber, S09ProbeSnapshot.SequenceNumber);
    if (const FS09PlayerPanel* Own = Baseline.ViewerPanel()) {
      for (const FS09CardView& Card : Own->Cards) {
        S09ProbePreviousIds.Add(Card.InstanceId);
      }
    }
    // beginManeuver committed: hand grows to 6 with the drawn instance and a
    // pending maneuver opens the draft (boost = the *new* card, as the demo).
    S08GmProbe::S09ProbeDrawCard(S09ProbeSnapshot, TEXT("drawn-new::9"));
    S08GmProbe::S09ProbeSetPendingManeuver(S09ProbeSnapshot, TEXT("maneuver:1:5"));
    CommandUi.ViewerId = S08GmProbe::S09ProbeHostId;
    CommandUi.OnSnapshot(S09ProbeSnapshot, MatchState.BoardModel, MatchState.Fighters);
    Hud.Build(S09ProbeSnapshot, S08GmProbe::S09ProbeHostId, S09ProbePreviousIds,
              S09ProbeSnapshot.SequenceNumber, S09ProbeSnapshot.SequenceNumber);
    FString Reason;
    CommandUi.ToggleBoostCard(TEXT("drawn-new::9"), S09ProbeSnapshot, CommandUi.SnapshotBoard,
                              CommandUi.SnapshotFighters, Reason);
    SyncBoardFromApplied(); // 3D board behind the HUD
    RefreshHud();
    FS08Trace::Write(TEXT("S09PROBE maneuver-draft view live (hand=6, new=drawn-new::9, boost set)"));
    S09ProbeStep = 2;
    S09ProbeNextAt = Elapsed + 1.5f;
    return;
  }
  if (Step == 2) {
    if (Elapsed < S09ProbeNextAt) return;
    TakeEvidenceShot(S09ProbeDir / TEXT("s09-probe-maneuver-draft.png"));
    S09ProbeStep = 3;
    S09ProbeNextAt = Elapsed + 5.0f;
    return;
  }
  if (Step == 3) {
    if (!FPaths::FileExists(S09ProbeDir / TEXT("s09-probe-maneuver-draft.png"))) {
      if (Elapsed < S09ProbeNextAt) return;
      FS08Trace::Write(TEXT("S09PROBE shot1 file never appeared - exiting"));
      FS08Trace::Close();
      FGenericPlatformMisc::RequestExit(false);
      return;
    }
    // Discard overlay: pendingHandDiscard count=2 replaces the maneuver.
    CommandUi.BoostCardId.Reset();
    S08GmProbe::S09ProbeSetPendingDiscard(S09ProbeSnapshot, 2);
    CommandUi.OnSnapshot(S09ProbeSnapshot, MatchState.BoardModel, MatchState.Fighters);
    Hud.Build(S09ProbeSnapshot, S08GmProbe::S09ProbeHostId, S09ProbePreviousIds,
              S09ProbeSnapshot.SequenceNumber, S09ProbeSnapshot.SequenceNumber);
    RefreshHud();
    S09ProbePickCount = CommandUi.DiscardSelection.Num();
    FS08Trace::Write(FString::Printf(TEXT("S09PROBE discard overlay live (count=2, picks=%d)"),
                                     S09ProbePickCount));
    S09ProbeStep = 4;
    S09ProbeNextAt = Elapsed + 1.5f;
    return;
  }
  if (Step == 4) {
    if (Elapsed < S09ProbeNextAt) return;
    TakeEvidenceShot(S09ProbeDir / TEXT("s09-probe-discard-open.png"));
    SimulateSlateKeyProbe(EKeys::One, /*bUp=*/false);
    S09ProbeStep = 5;
    S09ProbeNextAt = Elapsed + 1.0f;
    return;
  }
  if (Step == 5) {
    SimulateSlateKeyProbe(EKeys::One, /*bUp=*/true);
    S09ProbeStep = 6;
    S09ProbeNextAt = Elapsed + 1.0f;
    return;
  }
  if (Step == 6) {
    if (S09SlateKeySeen == 0) {
      // The real Slate route did not reach the handler chain - retry through
      // the engine input entry (below Slate) as a SEPARATE fallback verdict.
      if (auto* PC = GetWorld() ? GetWorld()->GetFirstPlayerController() : nullptr) {
        FS08Trace::Write(
            TEXT("S09PROBE slate route unseen - retry via PlayerController InputKey"));
        FViewport* Viewport = GEngine && GEngine->GameViewport
                                  ? GEngine->GameViewport->Viewport
                                  : nullptr;
        if (Viewport) {
          S09KeyRouteArmed = 2;
          PC->InputKey(FInputKeyEventArgs(Viewport, INPUTDEVICEID_NONE, EKeys::One,
                                          IE_Pressed, 1.0f, false,
                                          FPlatformTime::Cycles()));
        } else {
          FS08Trace::Write(TEXT("S09PROBE viewport handle missing - input retry skipped"));
        }
      }
      S09ProbeStep = 7;
      S09ProbeNextAt = Elapsed + 1.0f;
      return;
    }
    S09ProbeStep = 8;
    return;
  }
  if (Step == 7) {
    if (Elapsed < S09ProbeNextAt) return;
    S09ProbeStep = 8;
    return;
  }
  if (Step == 8) {
    // Split verdict: Slate keyboard UX is accepted ONLY when the real Slate
    // event path reached the handlers; the direct InputKey fallback is
    // reported separately and does NOT satisfy the keyboard gate.
    S09KeyRouteArmed = 0;
    const int32 Picks = CommandUi.DiscardSelection.Num();
    const bool bSlate = S09SlateKeySeen > 0;
    const bool bDirect = S09DirectKeySeen > 0;
    const bool bPickApplied = Picks == S09ProbePickCount + 1;
    const TCHAR* Verdict = (bSlate && bPickApplied) ? TEXT("SLATE-PASS")
                               : ((bSlate || bDirect) && bPickApplied)
                                     ? TEXT("SLATE-FAIL-DIRECT-ONLY")
                                     : TEXT("FAIL");
    FS08Trace::Write(FString::Printf(
        TEXT("S09PROBE verdict slate-key-route seen=%d direct-key-route seen=%d picks=%d -> %s"),
        bSlate ? 1 : 0, bDirect ? 1 : 0, Picks, Verdict));
    // ---- scheme-picker scene: quiet action phase, two legal schemes in
    // hand. The manual key route (G opens, 1 selects, Enter confirms,
    // 4 = dead banner rejected, Esc cancels) runs through the SAME Slate
    // event path as the discard probe above.
    CommandUi.DiscardSelection.Reset();
    S08GmProbe::S09ProbeClearPending(S09ProbeSnapshot);
    S08GmProbe::S09ProbeSetSchemeHand(S09ProbeSnapshot);
    CommandUi.OnSnapshot(S09ProbeSnapshot, MatchState.BoardModel, MatchState.Fighters);
    Hud.Build(S09ProbeSnapshot, S08GmProbe::S09ProbeHostId, S09ProbePreviousIds,
              S09ProbeSnapshot.SequenceNumber, S09ProbeSnapshot.SequenceNumber);
    SyncBoardFromApplied();
    RefreshHud();
    FS08Trace::Write(TEXT("S09PROBE scheme scene staged (2 legal + 1 non-scheme + 1 dead-banner)"));
    SimulateSlateKeyProbe(EKeys::G, /*bUp=*/false);
    S09ProbeStep = 9;
    S09ProbeNextAt = Elapsed + 0.5f;
    return;
  }
  if (Step == 9) {
    if (Elapsed < S09ProbeNextAt) return;
    SimulateSlateKeyProbe(EKeys::G, /*bUp=*/true);
    S09ProbeStep = 10;
    S09ProbeNextAt = Elapsed + 0.5f;
    return;
  }
  if (Step == 10) {
    if (Elapsed < S09ProbeNextAt) return;
    const bool bOpen = CommandUi.Mode == ES09CommandMode::SchemeChoice;
    const int32 Playable = bOpen
        ? CommandUi.CountPlayableSchemes(S09ProbeSnapshot, MatchState.Fighters) : -1;
    FS08Trace::Write(FString::Printf(
        TEXT("S09PROBE scheme picker via slate G: open=%d playable=%d -> %s"),
        bOpen ? 1 : 0, Playable, bOpen && Playable == 2 ? TEXT("PASS") : TEXT("FAIL")));
    TakeEvidenceShot(S09ProbeDir / TEXT("s09-probe-scheme-open.png"));
    SimulateSlateKeyProbe(EKeys::One, /*bUp=*/false);
    S09ProbeStep = 11;
    S09ProbeNextAt = Elapsed + 1.0f;
    return;
  }
  if (Step == 11) {
    if (Elapsed < S09ProbeNextAt) return;
    SimulateSlateKeyProbe(EKeys::One, /*bUp=*/true);
    S09ProbeStep = 12;
    S09ProbeNextAt = Elapsed + 0.5f;
    return;
  }
  if (Step == 12) {
    if (Elapsed < S09ProbeNextAt) return;
    const bool bExact = CommandUi.SchemeCardId == TEXT("sch-any::1");
    FS08Trace::Write(FString::Printf(
        TEXT("S09PROBE scheme pick via slate 1: exact-instance set=%d -> %s"),
        bExact ? 1 : 0, bExact ? TEXT("PASS") : TEXT("FAIL")));
    TakeEvidenceShot(S09ProbeDir / TEXT("s09-probe-scheme-selected.png"));
    SimulateSlateKeyProbe(EKeys::Enter, /*bUp=*/false);
    S09ProbeStep = 13;
    S09ProbeNextAt = Elapsed + 1.0f;
    return;
  }
  if (Step == 13) {
    if (Elapsed < S09ProbeNextAt) return;
    SimulateSlateKeyProbe(EKeys::Enter, /*bUp=*/true);
    S09ProbeStep = 14;
    S09ProbeNextAt = Elapsed + 0.5f;
    return;
  }
  if (Step == 14) {
    if (Elapsed < S09ProbeNextAt) return;
    // Enter confirm: offline probe has no started match, so the transport
    // logs 'SCHEME blocked: match is not started' AFTER the 'SCHEME sent'
    // trace - the confirm route itself is what this step proves. The picker
    // closed and the exact-instance command was issued (never another card).
    const bool bClosed = CommandUi.Mode == ES09CommandMode::None &&
                         CommandUi.SchemeCardId.IsEmpty();
    FS08Trace::Write(FString::Printf(
        TEXT("S09PROBE scheme confirm via Enter: picker closed=%d (offline transport block expected) -> %s"),
        bClosed ? 1 : 0, bClosed ? TEXT("PASS") : TEXT("FAIL")));
    SimulateSlateKeyProbe(EKeys::G, /*bUp=*/false); // reopen for the negatives
    S09ProbeStep = 15;
    S09ProbeNextAt = Elapsed + 0.5f;
    return;
  }
  if (Step == 15) {
    if (Elapsed < S09ProbeNextAt) return;
    SimulateSlateKeyProbe(EKeys::G, /*bUp=*/true);
    S09ProbeStep = 16;
    S09ProbeNextAt = Elapsed + 0.5f;
    return;
  }
  if (Step == 16) {
    if (Elapsed < S09ProbeNextAt) return;
    SimulateSlateKeyProbe(EKeys::Four, /*bUp=*/false); // dead-banner scheme
    S09ProbeStep = 17;
    S09ProbeNextAt = Elapsed + 0.5f;
    return;
  }
  if (Step == 17) {
    if (Elapsed < S09ProbeNextAt) return;
    SimulateSlateKeyProbe(EKeys::Four, /*bUp=*/true);
    S09ProbeStep = 18;
    S09ProbeNextAt = Elapsed + 0.5f;
    return;
  }
  if (Step == 18) {
    if (Elapsed < S09ProbeNextAt) return;
    const bool bDeadRejected = CommandUi.Mode == ES09CommandMode::SchemeChoice &&
                               CommandUi.SchemeCardId.IsEmpty();
    FS08Trace::Write(FString::Printf(
        TEXT("S09PROBE dead-banner scheme pick: rejected=%d (selection stays empty) -> %s"),
        bDeadRejected ? 1 : 0, bDeadRejected ? TEXT("PASS") : TEXT("FAIL")));
    // Esc stops PIE in the editor before the normal packaged probe reaches
    // its final step. Hold here for MCP pointer inspection of the live HUD.
    if (FParse::Param(FCommandLine::Get(), TEXT("S09McpHold"))) {
      CommandUi.CancelSchemeChoice();
      RefreshHud();
      FS08Trace::Write(TEXT("S09PROBE MCP hold: Slate UI ready for pointer inspection"));
      S09ProbeStep = 21;
      return;
    }
    SimulateSlateKeyProbe(EKeys::Escape, /*bUp=*/false);
    S09ProbeStep = 19;
    S09ProbeNextAt = Elapsed + 0.5f;
    return;
  }
  if (Step == 19) {
    if (Elapsed < S09ProbeNextAt) return;
    SimulateSlateKeyProbe(EKeys::Escape, /*bUp=*/true);
    S09ProbeStep = 20;
    S09ProbeNextAt = Elapsed + 0.5f;
    return;
  }
  if (Step == 20) {
    if (Elapsed < S09ProbeNextAt) return;
    const bool bCancelled = CommandUi.Mode == ES09CommandMode::None;
    FS08Trace::Write(FString::Printf(
        TEXT("S09PROBE scheme cancel via Esc: picker closed=%d -> %s"),
        bCancelled ? 1 : 0, bCancelled ? TEXT("PASS") : TEXT("FAIL")));
    FS08Trace::Write(
        TEXT("S09PROBE mouse-click path: MANUAL-OPEN (no real cursor hit-test in the packaged probe)"));
    DrainPendingScreenshotWrites();
    FS08Trace::Close();
    FGenericPlatformMisc::RequestExit(false);
  }
}

bool AS08FlowGameMode::IsEvidenceCaptureBusy() const {
  return FScreenshotRequest::IsScreenshotRequested() || !ArtHud.PendingCapturePath.IsEmpty();
}

void AS08FlowGameMode::TakeEvidenceShot(const FString& InPath) {
  auto* PC = GetWorld() ? GetWorld()->GetFirstPlayerController() : nullptr;
  if (!PC) return;
  bShotTaken = true;
  const FString BasePath = InPath.IsEmpty() ? AutoShotPath : InPath;
  // I-03 (D-1 of run H): only the FScreenshotRequest path holds one engine-wide request; the slate capture and the
  // path-less diagnostics run at once.
  const bool bRequestCapture = !BasePath.IsEmpty() && !(S09ShotMode == TEXT("slate") && HudCanvas.IsValid());
  if (bRequestCapture) {
    const bool bBusy = IsEvidenceCaptureBusy();
    const bool bSameFrame = EvidenceShotQueue.IssuedThisFrame(GFrameCounter);
    const int32 Ahead = EvidenceShotQueue.Num();
    if (!EvidenceShotQueue.Admit(BasePath, GFrameCounter, bBusy)) {
      FS08Trace::Write(FString::Printf(TEXT("SHOT queued file=%s frame=%llu ahead=%d reason=%s"),
                                       *FPaths::GetCleanFilename(BasePath),
                                       static_cast<unsigned long long>(GFrameCounter), Ahead,
                                       Ahead > 0 ? TEXT("order") : bSameFrame ? TEXT("same-frame") : TEXT("in-flight")));
      return;
    }
  }
  CaptureEvidenceShot(BasePath);
}

void AS08FlowGameMode::DrainEvidenceShotQueue() {
  if (EvidenceShotQueue.Num() == 0) return;
  if (!GetWorld() || !GetWorld()->GetFirstPlayerController()) return;
  FS08ShotQueue::FEntry Entry;
  if (!EvidenceShotQueue.PopReady(GFrameCounter, IsEvidenceCaptureBusy(), Entry)) return;
  FS08Trace::Write(FString::Printf(TEXT("SHOT dequeued file=%s frame=%llu queuedFrame=%llu left=%d"),
                                   *FPaths::GetCleanFilename(Entry.Path),
                                   static_cast<unsigned long long>(GFrameCounter),
                                   static_cast<unsigned long long>(Entry.QueuedFrame), EvidenceShotQueue.Num()));
  CaptureEvidenceShot(Entry.Path);
}

void AS08FlowGameMode::CaptureEvidenceShot(const FString& BasePath) {
  auto* PC = GetWorld() ? GetWorld()->GetFirstPlayerController() : nullptr;
  if (!PC) return;
  // Diagnostics: what the renderer actually sees at this moment.
  {
    FVector2D ViewportSize(0.0, 0.0);
    if (GEngine && GEngine->GameViewport) {
      GEngine->GameViewport->GetViewportSize(ViewportSize);
    }
    const FVector CamLoc = PC->PlayerCameraManager
                               ? PC->PlayerCameraManager->GetCameraLocation()
                               : FVector::ZeroVector;
    const FRotator CamRot = PC->PlayerCameraManager
                                ? PC->PlayerCameraManager->GetCameraRotation()
                                : FRotator::ZeroRotator;
    const AActor* VT = PC->GetViewTarget();
    FS08Trace::Write(FString::Printf(
        TEXT("SHOT ctx viewport=%dx%d viewTarget=%s cam=(%.0f,%.0f,%.0f) rot=(%.0f,%.0f,%.0f)"),
        static_cast<int32>(ViewportSize.X), static_cast<int32>(ViewportSize.Y),
        VT ? *VT->GetName() : TEXT("none"), CamLoc.X, CamLoc.Y, CamLoc.Z,
        CamRot.Pitch, CamRot.Yaw, CamRot.Roll));
    // W4-A RENDER fingerprint of THIS frame (RHI, SM, GI/reflections, sg.*,
    // screen percentage, AA, exposure, light units, t.MaxFPS/VSync, profile
    // sha). classify_evidence / qa010 reject frames without it or off the
    // reference (docs/art-pipeline/render-reference.json).
    FS08Trace::Write(S08RenderFingerprint(
        GetWorld(), BoardActor ? BoardActor->GetAppliedRender() : FS08AppliedRender(), TEXT("SHOT")));
    // GD-030 diagnosis: every fighter's projected screen position at shot
    // time - answers "in frame or not" without eyeballing the PNG.
    if (BoardActor) {
      for (const FS08BoardFighter& F : MatchState.Fighters) {
        const FVector World = MatchState.BoardModel.CellToWorld(F.X, F.Y);
        FVector2D Screen(0, 0);
        const bool bProjected = PC->ProjectWorldLocationToScreen(World, Screen, false);
        FS08Trace::Write(FString::Printf(
            TEXT("SHOT fighter %s pos=(%d,%d) world=(%.0f,%.0f,%.0f) screen=(%.0f,%.0f) projected=%d alive=%d"),
            *F.Id, F.X, F.Y, World.X, World.Y, World.Z, Screen.X, Screen.Y,
            bProjected ? 1 : 0, F.IsAlive() ? 1 : 0));
      }
    }
    // ART-004 T1.1: camera state and the Head-socket projection of every
    // visible skeletal art figure, so K2 crops are reproducible from the
    // trace (crop centre = Head, head height = |proj(Head+6uu) - proj(Head-6uu)|).
    if (BoardActor && BoardActor->IsArtActive()) {
      const float DistErrPct = BoardInput->CameraZoom.Target > 0.0f
          ? 100.0f * FMath::Abs(BoardInput->CameraZoom.Current - BoardInput->CameraZoom.Target) / BoardInput->CameraZoom.Target
          : -1.0f;
      const float FocusErr = FVector::Dist(BoardInput->CameraZoom.CurrentFocus, BoardInput->CameraZoom.TargetFocus);
      FS08Trace::Write(FString::Printf(
          TEXT("SHOT camera dist=%.1f target=%.1f overview=%.1f errPct=%.3f focusErr=%.2f settled=%d zoom=%.2f"),
          BoardInput->CameraZoom.Current, BoardInput->CameraZoom.Target, BoardInput->CameraZoom.Overview, DistErrPct,
          FocusErr, (DistErrPct >= 0.0f && DistErrPct < 1.0f && FocusErr < 1.0f) ? 1 : 0,
          BoardInput->CameraZoom.ZoomOf(BoardInput->CameraZoom.Current)));
      for (const FS08BoardFighter& F : MatchState.Fighters) {
        const AS08FighterActor* Actor = BoardActor->FindFighterActor(F.Id);
        const USkeletalMeshComponent* Skel =
            Actor ? Actor->FindComponentByClass<USkeletalMeshComponent>() : nullptr;
        if (!Skel || !Skel->IsVisible() || !Skel->GetSkeletalMeshAsset() ||
            !Skel->DoesSocketExist(TEXT("Head"))) {
          continue;
        }
        const FVector Head = Skel->GetSocketLocation(TEXT("Head"));
        FVector2D HeadScreen(0, 0), TopScreen(0, 0), BottomScreen(0, 0);
        const bool bHead = PC->ProjectWorldLocationToScreen(Head, HeadScreen, false);
        const bool bTop = PC->ProjectWorldLocationToScreen(Head + FVector(0, 0, 6), TopScreen, false);
        const bool bBottom =
            PC->ProjectWorldLocationToScreen(Head - FVector(0, 0, 6), BottomScreen, false);
        FS08Trace::Write(FString::Printf(
            TEXT("SHOT head fighter=%s socket=Head mesh=%s world=(%.1f,%.1f,%.1f) screen=(%.1f,%.1f) top=(%.1f,%.1f) bottom=(%.1f,%.1f) headPx=%.1f projected=%d"),
            *F.Id, *Skel->GetSkeletalMeshAsset()->GetName(), Head.X, Head.Y, Head.Z,
            HeadScreen.X, HeadScreen.Y, TopScreen.X, TopScreen.Y, BottomScreen.X, BottomScreen.Y,
            FVector2D::Distance(TopScreen, BottomScreen), (bHead && bTop && bBottom) ? 1 : 0));
      }
    }
    // ART-004 T2.2 / QA-010: selection, reachable and plate boxes of THIS frame in viewport pixels (format:
    // docs/art-pipeline/qa010/README.md "Новая трасса"). W5b-R: the icon / widget / tag / damage lines moved to the
    // END of this frame (WriteArtHudLateLines) - they report what the capture really contains.
    WriteArtHudShotLines();
    WriteUmHudShotLines();  // VS-2 HB-06: HUD-LAYOUT (class, canvas, FIELD, overlap) + SHOT widget id=UI-SCR-GAME
  }
  // UI-INCLUSIVE evidence capture (GD-032/033): the old SceneCapture and
  // HighResShot paths render the 3D scene only - Slate HUD widgets never
  // reach those pixels, so published shots silently proved nothing about the
  // HUD. FScreenshotRequest::RequestScreenshot(path, bShowUI=true, false)
  // composites the viewport + Slate UI (UE 5.8 UnrealClient.h). "slate" mode
  // renders the HUD canvas widget alone through the Slate renderer for the
  // offscreen fallback probe.
  if (BasePath.IsEmpty()) return;
  if (S09ShotMode == TEXT("slate") && HudCanvas.IsValid()) {
    TArray<FColor> Pixels;
    FIntVector Size(0, 0, 0);
    if (FSlateApplication::Get().TakeScreenshot(HudCanvas.ToSharedRef(), Pixels, Size) &&
        Size.X > 0 && Size.Y > 0) {
      TArray64<uint8> Png;
      FImageUtils::PNGCompressImageArray(Size.X, Size.Y, Pixels, Png);
      if (FFileHelper::SaveArrayToFile(Png, *BasePath)) {
        const FString Line =
            FString::Printf(TEXT("SHOT saved: slate widget %dx%d -> %s"), Size.X, Size.Y, *BasePath);
        TraceLines.Add(Line);
        FS08Trace::Write(Line);
        return;
      }
    }
    FS08Trace::Write(TEXT("SHOT slate widget capture FAILED"));
  } else {
    FScreenshotRequest::RequestScreenshot(BasePath, /*bShowUI=*/true,
                                          /*bAddFilenameSuffix=*/false);
    // W5b-R: HandleScreenshotCaptured saves exactly this path; the late SHOT lines run at the end of this frame.
    ArtHud.PendingCapturePath = BasePath;
    ArtHud.PendingCaptureRequestFrame = GFrameCounter;
    ArtHud.LateShots.Add({FPaths::GetCleanFilename(BasePath), GFrameCounter});
    FS08Trace::Write(FString::Printf(TEXT("SHOT request file=%s frame=%llu"), *FPaths::GetCleanFilename(BasePath),
                                     static_cast<unsigned long long>(GFrameCounter)));
    const FString Line =
        FString::Printf(TEXT("SHOT requested: FScreenshotRequest(bShowUI) -> %s"), *BasePath);
    TraceLines.Add(Line);
    FS08Trace::Write(Line);
  }
}

void AS08FlowGameMode::FlushCompletedScreenshotLines() {
  check(IsInGameThread());
  if (!AsyncScreenshotState.IsValid()) return;
  FString Line;
  while (AsyncScreenshotState->CompletedLines.Dequeue(Line)) {
    TraceLines.Add(Line);
    FS08Trace::Write(Line);
  }
}

void AS08FlowGameMode::DrainPendingScreenshotWrites() {
  check(IsInGameThread());
  if (!AsyncScreenshotState.IsValid()) return;
  const double Deadline = FPlatformTime::Seconds() + 15.0;
  while (AsyncScreenshotState->PendingCount.Load() > 0 && FPlatformTime::Seconds() < Deadline) {
    FlushCompletedScreenshotLines();
    FPlatformProcess::Sleep(0.002f);
  }
  FlushCompletedScreenshotLines();
}

void AS08FlowGameMode::HandleScreenshotCaptured(int32 Width, int32 Height, const TArray<FColor>& Colors) {
  // The engine calls this INSTEAD of writing the PNG (GameViewportClient.cpp ProcessScreenShots: a bound delegate
  // receives the pixels, alpha forced to 255). BUG-LIVE-09: offload SHA-256 + PNG compression + atomic disk write
  // to ThreadPool so the Game Thread never suffers 300-400 ms screenshot hitches.
  const FString Path = ArtHud.PendingCapturePath;
  const uint64 RequestFrame = ArtHud.PendingCaptureRequestFrame;
  const uint64 CapturedFrame = GFrameCounter;
  ArtHud.PendingCapturePath.Reset();
  if (ArtHud.CaptureHitchT0Ms < 0) ArtHud.CaptureHitchT0Ms = NowMs();  // VC C4: the next tick writes SHOT hitch
  ArtHud.CaptureHitchFile = Path.IsEmpty() ? FString(TEXT("-")) : FPaths::GetCleanFilename(Path);

  // Pre-load ImageWrapper on GameThread if BeginPlay was bypassed (no-op once already loaded).
  if (!FModuleManager::Get().IsModuleLoaded(TEXT("ImageWrapper"))) {
    FModuleManager::Get().LoadModule(TEXT("ImageWrapper"));
  }

  if (!AsyncScreenshotState.IsValid()) {
    AsyncScreenshotState = MakeShared<FS08AsyncScreenshotState>();
  }
  TSharedRef<FS08AsyncScreenshotState> State = AsyncScreenshotState.ToSharedRef();
  ++State->PendingCount;

  TArray<FColor> ColorsCopy = Colors;
  TWeakObjectPtr<AS08FlowGameMode> WeakSelf(this);

  Async(EAsyncExecution::ThreadPool,
        [WeakSelf, State, Path, Width, Height, CapturedFrame, ColorsCopy = MoveTemp(ColorsCopy)]() {
          const FString Sha = S08Sha256Hex(reinterpret_cast<const uint8*>(ColorsCopy.GetData()),
                                           static_cast<int64>(ColorsCopy.Num()) * static_cast<int64>(sizeof(FColor)));
          bool bSaved = false;
          if (!Path.IsEmpty() && ColorsCopy.Num() == Width * Height) {
            TArray64<uint8> Png;
            FImageUtils::PNGCompressImageArray(Width, Height, ColorsCopy, Png);
            if (Png.Num() > 0) {
              IFileManager::Get().MakeDirectory(*FPaths::GetPath(Path), true);
              // Atomic write (.tmp -> rename) so FileExists pollers never observe a partial PNG.
              const FString TmpPath =
                  FString::Printf(TEXT("%s.%llu.tmp"), *Path, static_cast<unsigned long long>(CapturedFrame));
              if (FFileHelper::SaveArrayToFile(Png, *TmpPath)) {
                bSaved = IFileManager::Get().Move(*Path, *TmpPath, /*bReplace=*/true, /*bEvenIfReadOnly=*/true);
                if (!bSaved) {
                  IFileManager::Get().Delete(*TmpPath, false, true, true);
                }
              }
            }
          }
          const FString Line = FString::Printf(
              TEXT("SHOT captured file=%s frame=%llu px=%dx%d sha256=%s order=BGRA saved=%d"),
              Path.IsEmpty() ? TEXT("-") : *FPaths::GetCleanFilename(Path),
              static_cast<unsigned long long>(CapturedFrame), Width, Height, *Sha, bSaved ? 1 : 0);
          // Enqueue BEFORE decrementing PendingCount (atomic release barrier) so DrainPendingScreenshotWrites
          // always observes every completed line; marshal TraceLines/FS08Trace::Write strictly onto Game Thread.
          State->CompletedLines.Enqueue(Line);
          --State->PendingCount;
          AsyncTask(ENamedThreads::GameThread, [WeakSelf]() {
            if (AS08FlowGameMode* Self = WeakSelf.Get()) {
              Self->FlushCompletedScreenshotLines();
            }
          });
        });

  // W5b-R: the late SHOT section of THIS capture stays on Game Thread so cached widget geometry matches the frame.
  if (!Path.IsEmpty()) {
    const FString File = FPaths::GetCleanFilename(Path);
    ArtHud.LateShots.RemoveAll([&File](const FS08ArtHudRuntime::FLateShot& S) { return S.File == File; });
    WriteArtHudLateLines(File, RequestFrame);
  }
}
