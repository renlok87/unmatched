// Core C++ audit remediation tests (2026-12-01, AUD-P0-17..24, AUD-P1-16..27, AUD-P2-11..17):
//   Unmatched.S08.CoreAudit.FlowHttpAliveToken               - AUD-P0-17: HTTP callback AliveToken UAF + single-shot guard
//   Unmatched.S08.CoreAudit.WsErrorReentrancy                - AUD-P0-21: WS error-frame re-entrancy + transport-end dedup
//   Unmatched.S08.CoreAudit.HttpUrlToWsUrl                   - AUD-P0-22: https -> wss / http -> ws conversion
//   Unmatched.S08.CoreAudit.ClockCalibrationAndDefense       - AUD-P0-23: HTTP Date offset + non-blocking ConfirmDefense
//   Unmatched.S08.CoreAudit.PendingDiscardAndRevealed        - AUD-P0-24: DISCARD_CARDS clamp/SelectableCardIds + REVEALED_CARD_CHOICE
//   Unmatched.S08.CoreAudit.ProtocolPlaceRuleCodeAndStances  - AUD-P1-18: PLACE_NOT_ADJACENT, heroStances, zoneFighterId, mirror PLACE
//   Unmatched.S08.CoreAudit.FlowDeadlineLoginCatalogAndTrace - AUD-P1-16/18/20/23: unified mutation deadline, Login errors, catalogHeroes, trace code redaction
//   Unmatched.S08.CoreAudit.HudModelNullMetaAndGates         - AUD-P0-19/P1-26/P2-17: null metadata guard, 0-action gates, ResolveCombat in-flight gate
//   Unmatched.S08.CoreAudit.CuesReviveAndMisc                - AUD-P1-19/P1-27/P2-13/P2-17: ComputeCues guards, DeathStage/Fighter revive, Draw sting, HeroSlug fog
#if WITH_AUTOMATION_TESTS

#include "S08Ambience.h"
#include "S08BoardModel.h"
#include "S08Contracts.h"
#include "S08CueDispatcher.h"
#include "S08FighterActor.h"
#include "S08FlowController.h"
#include "S08GraphqlWs.h"
#include "S08MusicDirector.h"
#include "S08WhyText.h"
#include "../S09/S09DeathStage.h"
#include "../S09/S09HudModel.h"
#include "../S09/S09ManeuverUi.h"
#include "Dom/JsonObject.h"
#include "Dom/JsonValue.h"
#include "Engine/Engine.h"
#include "Engine/World.h"
#include "Misc/AutomationTest.h"

namespace S08CoreAuditTest {

const TCHAR* const Viewer = TEXT("p-viewer");
const TCHAR* const Opp = TEXT("p-opp");

TSharedPtr<FJsonValue> ParseVal(const FString& Text) {
  TSharedPtr<FJsonValue> Out;
  FString Problem;
  FS08Contracts::TryParseJsonValue(Text, Out, Problem);
  return Out;
}

FS08BoardModel MakeZonedBoard(int32 W, int32 H, const TMap<FIntPoint, FString>& Zones) {
  FS08BoardModel Board;
  Board.Width = W;
  Board.Height = H;
  Board.Cells.SetNum(W * H);
  for (int32 Y = 0; Y < H; ++Y) {
    for (int32 X = 0; X < W; ++X) {
      FS08Cell& C = Board.Cells[Y * W + X];
      C.X = X;
      C.Y = Y;
      C.Type = ES08CellType::Normal;
      if (const FString* Zone = Zones.Find(FIntPoint(X, Y))) {
        C.Zones.Add(*Zone);
      }
    }
  }
  return Board;
}

FS08Snapshot MakeBaseSnapshot(int32 Seq, const TCHAR* Phase, const TCHAR* TurnPlayerId,
                              const FString& HandJson = TEXT("[]"),
                              const FString& MetaJson = TEXT("{}")) {
  FS08Snapshot S;
  S.SequenceNumber = Seq;
  S.Phase = Phase;
  S.TurnCount = 1;
  S.CurrentTurnPlayerId = TurnPlayerId;
  S.Players = ParseVal(FString::Printf(
      TEXT("[{\"userId\":\"%s\",\"username\":\"v\"},{\"userId\":\"%s\",\"username\":\"o\"}]"), Viewer, Opp));
  S.Fighters = ParseVal(FString::Printf(
      TEXT("[{\"id\":\"f-own\",\"ownerId\":\"%s\",\"name\":\"Medusa\",\"heroSlug\":\"medusa\",\"type\":\"HERO\",")
      TEXT("\"attackType\":\"MELEE\",\"health\":10,\"maxHealth\":16,\"movement\":3,\"position\":{\"x\":0,\"y\":0}},")
      TEXT("{\"id\":\"f-opp\",\"ownerId\":\"%s\",\"name\":\"Medusa\",\"heroSlug\":\"medusa\",\"type\":\"HERO\",")
      TEXT("\"attackType\":\"MELEE\",\"health\":10,\"maxHealth\":16,\"movement\":3,\"position\":{\"x\":1,\"y\":0}}]"),
      Viewer, Opp));
  S.BoardState = ParseVal(
      TEXT("{\"width\":3,\"height\":2,\"cells\":[[{\"x\":0,\"y\":0,\"type\":\"normal\"},")
      TEXT("{\"x\":1,\"y\":0,\"type\":\"normal\"},{\"x\":2,\"y\":0,\"type\":\"normal\"}],")
      TEXT("[{\"x\":0,\"y\":1,\"type\":\"normal\"},{\"x\":1,\"y\":1,\"type\":\"normal\"},")
      TEXT("{\"x\":2,\"y\":1,\"type\":\"normal\"}]]}"));
  S.HandZones = ParseVal(FString::Printf(
      TEXT("{\"%s\":{\"cards\":%s,\"maxSize\":7},\"%s\":{\"cards\":[],\"maxSize\":7}}"), Viewer, *HandJson, Opp));
  S.Metadata = ParseVal(MetaJson);
  return S;
}

void ProveStreamReadyForTest(FS08FlowController& Flow, int32 Seq, const TCHAR* Phase) {
  Flow.SetAuthForTest(TEXT("tok-a"), TEXT("tok-r"));
  Flow.SetRoomForTest(TEXT("g-audit"), ES08Stage::Started);
  Flow.AttachStreamHarnessForTest(TEXT("g-audit"));
  const FS08Snapshot Snap = MakeBaseSnapshot(Seq, Phase, Viewer, TEXT("[]"), TEXT("{\"actionsRemaining\":1}"));
  Flow.ApplySnapshot(Snap);
  Flow.InjectWsFrameForTest(FString::Printf(
      TEXT("{\"type\":\"next\",\"id\":\"s08-1\",\"payload\":{\"data\":{\"gameStateUpdated\":")
      TEXT("{\"sequenceNumber\":%d,\"phase\":\"%s\",\"turnCount\":1,\"currentTurnPlayerId\":\"%s\",")
      TEXT("\"players\":\"[{\\\"userId\\\":\\\"%s\\\"},{\\\"userId\\\":\\\"%s\\\"}]\",")
      TEXT("\"fighters\":\"[{\\\"id\\\":\\\"f-own\\\",\\\"ownerId\\\":\\\"%s\\\"},{\\\"id\\\":\\\"f-opp\\\",\\\"ownerId\\\":\\\"%s\\\"}]\",")
      TEXT("\"handZones\":\"{\\\"%s\\\":{\\\"cards\\\":[],\\\"maxSize\\\":7},\\\"%s\\\":{\\\"cards\\\":[],\\\"maxSize\\\":7}}\"}}}}"),
      Seq, Phase, Viewer, Viewer, Opp, Viewer, Opp, Viewer, Opp));
}

struct FScopedClockOffsetReset {
  ~FScopedClockOffsetReset() { FS08Contracts::SetServerClockOffsetSeconds(0.0); }
};

}  // namespace S08CoreAuditTest

IMPLEMENT_SIMPLE_AUTOMATION_TEST(
    FS08CoreAuditFlowHttpAliveTokenTest,
    "Unmatched.S08.CoreAudit.FlowHttpAliveToken",
    EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)
bool FS08CoreAuditFlowHttpAliveTokenTest::RunTest(const FString&) {
  TUniquePtr<FS08FlowController> Flow =
      MakeUnique<FS08FlowController>(TEXT("http://test.invalid/graphql"), TEXT("ws://test.invalid/graphql"),
                                     S08CoreAuditTest::Viewer);
  int32 LiveCalls = 0;
  FS08GraphqlClient::FResult LiveWrapped = Flow->WrapHttpCallbackForTest(
      [&LiveCalls](bool, const TArray<FS08GraphQLError>&, TSharedPtr<FJsonObject>, const FString&) { ++LiveCalls; });
  LiveWrapped(true, {}, nullptr, FString());
  LiveWrapped(true, {}, nullptr, FString());  // duplicate completion must be dropped (single-shot)
  TestEqual(TEXT("alive callback runs exactly once"), LiveCalls, 1);

  int32 DeadCalls = 0;
  FS08GraphqlClient::FResult DeadWrapped = Flow->WrapHttpCallbackForTest(
      [&DeadCalls](bool, const TArray<FS08GraphQLError>&, TSharedPtr<FJsonObject>, const FString&) { ++DeadCalls; });
  Flow.Reset();
  DeadWrapped(true, {}, nullptr, FString());
  TestEqual(TEXT("callback after FS08FlowController destruction is a no-op"), DeadCalls, 0);
  return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(
    FS08CoreAuditWsErrorReentrancyTest,
    "Unmatched.S08.CoreAudit.WsErrorReentrancy",
    EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)
bool FS08CoreAuditWsErrorReentrancyTest::RunTest(const FString&) {
  // 1. Destroying FS08GraphqlWs inside OnError of an "error" frame must not crash or fire OnOperationEnded into freed memory.
  {
    TUniquePtr<FS08GraphqlWs> Ws = MakeUnique<FS08GraphqlWs>(TEXT("ws://test.invalid/graphql"), TEXT("jwt"));
    Ws->ForceAckedForTest();
    int32 ErrorCalls = 0;
    int32 EndedCalls = 0;
    Ws->OnOperationEnded.AddLambda([&EndedCalls](const FString&, const FString&) { ++EndedCalls; });
    const FString OpId = Ws->SubscribeGameStateUpdated(
        TEXT("g-1"), 0,
        [](const FS08Snapshot&) {},
        [&Ws, &ErrorCalls](const FS08GraphQLError&) {
          ++ErrorCalls;
          Ws.Reset();
        });
    TestFalse(TEXT("subscribed op id non-empty"), OpId.IsEmpty());
    Ws->InjectServerFrameForTest(FString::Printf(
        TEXT("{\"type\":\"error\",\"id\":\"%s\",\"payload\":[{\"message\":\"subscription boom\"}]}"), *OpId));
    TestEqual(TEXT("OnError invoked once"), ErrorCalls, 1);
    TestFalse(TEXT("WS destroyed inside OnError"), Ws.IsValid());
    TestEqual(TEXT("OnOperationEnded skipped after owner destroyed"), EndedCalls, 0);
  }
  // 2. Duplicate transport-ended callbacks (OnConnectionError + OnClosed) deduplicate to a single broadcast.
  {
    TUniquePtr<FS08GraphqlWs> Ws = MakeUnique<FS08GraphqlWs>(TEXT("ws://test.invalid/graphql"), TEXT("jwt"));
    Ws->ForceAckedForTest();
    int32 ClosedCalls = 0;
    Ws->OnClosedTransport.AddLambda([&ClosedCalls](int32, const FString&) { ++ClosedCalls; });
    const TFunction<void(int32, const FString&)> Ended = Ws->TransportEndedHandlerForTest();
    Ended(-1, TEXT("connection error"));
    Ended(1006, TEXT("closed"));
    TestEqual(TEXT("transport ended fires once despite double socket callback"), ClosedCalls, 1);
  }
  return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(
    FS08CoreAuditHttpUrlToWsUrlTest,
    "Unmatched.S08.CoreAudit.HttpUrlToWsUrl",
    EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)
bool FS08CoreAuditHttpUrlToWsUrlTest::RunTest(const FString&) {
  TestEqual(TEXT("https -> wss"), FS08Contracts::HttpUrlToWsUrl(TEXT("https://api.example.com/graphql")),
            FString(TEXT("wss://api.example.com/graphql")));
  TestEqual(TEXT("http -> ws"), FS08Contracts::HttpUrlToWsUrl(TEXT("http://localhost:3000/graphql")),
            FString(TEXT("ws://localhost:3000/graphql")));
  TestEqual(TEXT("uppercase HTTPS -> wss"), FS08Contracts::HttpUrlToWsUrl(TEXT("HTTPS://prod.game/graphql")),
            FString(TEXT("wss://prod.game/graphql")));
  TestEqual(TEXT("wss passthrough"), FS08Contracts::HttpUrlToWsUrl(TEXT("wss://already.ws/graphql")),
            FString(TEXT("wss://already.ws/graphql")));
  return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(
    FS08CoreAuditClockCalibrationAndDefenseTest,
    "Unmatched.S08.CoreAudit.ClockCalibrationAndDefense",
    EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)
bool FS08CoreAuditClockCalibrationAndDefenseTest::RunTest(const FString&) {
  S08CoreAuditTest::FScopedClockOffsetReset ResetGuard;

  // Simulate a PC clock 60s fast relative to server UTC (server Date header = local UTC - 60s).
  const FDateTime ServerNow = FDateTime::UtcNow() - FTimespan::FromSeconds(60.0);
  FS08Contracts::UpdateServerClockFromHttpDate(ServerNow.ToHttpDate());
  TestTrue(TEXT("calibrated offset is negative (~-60s)"),
           FS08Contracts::GetServerClockOffsetSeconds() < -45.0 &&
               FS08Contracts::GetServerClockOffsetSeconds() > -75.0);

  FS08CombatInfo Info;
  Info.bPresent = true;
  Info.bHasTimeoutAt = true;
  Info.TimeoutAt = ServerNow + FTimespan::FromSeconds(30.0);  // 30s left on server, already 30s past on local PC clock
  const double Remaining = Info.SecondsUntilDeadline();
  TestTrue(TEXT("calibrated SecondsUntilDeadline stays positive (~30s)"), Remaining > 20.0 && Remaining < 40.0);

  // Even when calibrated deadline IS expired, ConfirmDefense must not locally block a legal defense card (server is authoritative).
  FS08Contracts::SetServerClockOffsetSeconds(0.0);
  const FDateTime PastDeadline = FDateTime::UtcNow() - FTimespan::FromSeconds(10.0);
  const FString Hand =
      TEXT("[{\"id\":\"c-def\",\"cardId\":\"card-feint\",\"name\":\"Feint\",\"nameRu\":\"\",\"cardType\":\"DEFENSE\",")
      TEXT("\"defenseValue\":2,\"bannerName\":\"Medusa\",\"text\":\"\",\"isVisible\":true}]");
  const FString Meta = FString::Printf(
      TEXT("{\"combatInfo\":{\"attackerId\":\"f-opp\",\"defenderId\":\"%s\",\"targetFighterId\":\"f-own\",")
      TEXT("\"attackerCardId\":\"hidden\",\"timeoutAt\":\"%s\"}}"),
      S08CoreAuditTest::Viewer, *PastDeadline.ToIso8601());
  const FS08Snapshot Snap = S08CoreAuditTest::MakeBaseSnapshot(2, TEXT("COMBAT"), S08CoreAuditTest::Opp, Hand, Meta);
  TArray<FS08BoardFighter> Fighters;
  FS08BoardModel::DecodeFighters(Snap.Fighters, Fighters);
  FS08BoardModel Board;
  Board.Decode(Snap.BoardState);

  FS09CommandUi Ui;
  Ui.ViewerId = S08CoreAuditTest::Viewer;
  Ui.OnSnapshot(Snap, Board, Fighters);
  TestEqual(TEXT("entered CombatDefense mode"), Ui.Mode, ES09CommandMode::CombatDefense);

  FString Reason;
  TestTrue(TEXT("legal defense card toggles"), Ui.ToggleDefenseCard(TEXT("c-def"), Snap, Fighters, Reason));
  FS09DefenseCommand Cmd;
  TestTrue(TEXT("ConfirmDefense succeeds past local deadline (server authoritative)"),
           Ui.ConfirmDefense(Snap, Fighters, Cmd, Reason));
  TestEqual(TEXT("confirmed card id"), Cmd.CardInstanceId, FString(TEXT("c-def")));
  return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(
    FS08CoreAuditPendingDiscardAndRevealedTest,
    "Unmatched.S08.CoreAudit.PendingDiscardAndRevealed",
    EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)
bool FS08CoreAuditPendingDiscardAndRevealedTest::RunTest(const FString&) {
  using namespace S08CoreAuditTest;

  // 1. Mandatory DISCARD_CARDS requesting 3 cards when viewer holds only 2 -> clamped to 2.
  {
    const FString Hand =
        TEXT("[{\"id\":\"h1\",\"cardId\":\"card-h1\",\"name\":\"A\",\"nameRu\":\"\",\"cardType\":\"ATTACK\",\"bannerName\":\"Medusa\",\"text\":\"\",\"isVisible\":true},")
        TEXT("{\"id\":\"h2\",\"cardId\":\"card-h2\",\"name\":\"B\",\"nameRu\":\"\",\"cardType\":\"DEFENSE\",\"bannerName\":\"Medusa\",\"text\":\"\",\"isVisible\":true}]");
    const FString Meta = FString::Printf(
        TEXT("{\"pendingEffects\":[{\"id\":\"disc-1\",\"playerId\":\"%s\",\"type\":\"DISCARD_CARDS\",\"value\":3}]}"),
        Viewer);
    const FS08Snapshot Snap = MakeBaseSnapshot(3, TEXT("ACTION_MANEUVER"), Viewer, Hand, Meta);
    TArray<FS08BoardFighter> Fighters;
    FS08BoardModel::DecodeFighters(Snap.Fighters, Fighters);
    FS08BoardModel Board;
    Board.Decode(Snap.BoardState);

    FS09CommandUi Ui;
    Ui.ViewerId = Viewer;
    Ui.OnSnapshot(Snap, Board, Fighters);
    TArray<FString> Pool;
    int32 Count = -1;
    TestTrue(TEXT("discard clamp pick plan valid"), Ui.PendingCardPickPlan(Snap, Pool, Count));
    TestEqual(TEXT("clamped count = hand size 2"), Count, 2);
    FString Reason;
    TestTrue(TEXT("toggle h1"), Ui.TogglePendingCard(TEXT("h1"), Snap, Reason));
    TestTrue(TEXT("toggle h2"), Ui.TogglePendingCard(TEXT("h2"), Snap, Reason));
    FS09PendingChoiceCommand Cmd;
    TestTrue(TEXT("mandatory discard confirms with clamped count"), Ui.ConfirmPendingChoice(Snap, false, Cmd, Reason));
    TestEqual(TEXT("command carries 2 card ids"), Cmd.CardIds.Num(), 2);
  }

  // 2. Mandatory DISCARD_CARDS with selectableCardIds filters the legal pool.
  {
    const FString Hand =
        TEXT("[{\"id\":\"h1\",\"cardId\":\"card-h1\",\"name\":\"A\",\"nameRu\":\"\",\"cardType\":\"ATTACK\",\"bannerName\":\"Medusa\",\"text\":\"\",\"isVisible\":true},")
        TEXT("{\"id\":\"h2\",\"cardId\":\"card-h2\",\"name\":\"B\",\"nameRu\":\"\",\"cardType\":\"SCHEME\",\"bannerName\":\"Medusa\",\"text\":\"\",\"isVisible\":true}]");
    const FString Meta = FString::Printf(
        TEXT("{\"pendingEffects\":[{\"id\":\"disc-2\",\"playerId\":\"%s\",\"type\":\"DISCARD_CARDS\",\"value\":1,")
        TEXT("\"selectableCardIds\":[\"h2\"]}]}"),
        Viewer);
    const FS08Snapshot Snap = MakeBaseSnapshot(4, TEXT("ACTION_MANEUVER"), Viewer, Hand, Meta);
    TArray<FS08BoardFighter> Fighters;
    FS08BoardModel::DecodeFighters(Snap.Fighters, Fighters);
    FS08BoardModel Board;
    Board.Decode(Snap.BoardState);

    FS09CommandUi Ui;
    Ui.ViewerId = Viewer;
    Ui.OnSnapshot(Snap, Board, Fighters);
    TArray<FString> Pool;
    int32 Count = -1;
    TestTrue(TEXT("selectableCardIds pick plan valid"), Ui.PendingCardPickPlan(Snap, Pool, Count));
    TestEqual(TEXT("pool restricted to 1 selectable card"), Pool.Num(), 1);
    FString Reason;
    TestFalse(TEXT("unselectable card rejected"), Ui.TogglePendingCard(TEXT("h1"), Snap, Reason));
    TestTrue(TEXT("selectable card accepted"), Ui.TogglePendingCard(TEXT("h2"), Snap, Reason));
    FS09PendingChoiceCommand Cmd;
    TestTrue(TEXT("filtered discard confirms"), Ui.ConfirmPendingChoice(Snap, false, Cmd, Reason));
  }

  // 3. REVEALED_CARD_CHOICE INSPECT_OPPONENT_HAND with empty revealedCards & omitted value -> Need=0, confirms!
  {
    const FString Meta = FString::Printf(
        TEXT("{\"pendingEffects\":[{\"id\":\"ins-1\",\"playerId\":\"%s\",\"type\":\"REVEALED_CARD_CHOICE\",")
        TEXT("\"cardChoice\":\"INSPECT_OPPONENT_HAND\",\"revealedCards\":[]}]}"),
        Viewer);
    const FS08Snapshot Snap = MakeBaseSnapshot(5, TEXT("ACTION_MANEUVER"), Viewer, TEXT("[]"), Meta);
    TArray<FS08BoardFighter> Fighters;
    FS08BoardModel::DecodeFighters(Snap.Fighters, Fighters);
    FS08BoardModel Board;
    Board.Decode(Snap.BoardState);

    FS09CommandUi Ui;
    Ui.ViewerId = Viewer;
    Ui.OnSnapshot(Snap, Board, Fighters);
    TArray<FString> Pool;
    int32 Count = -1;
    TestTrue(TEXT("inspect empty opponent hand plan valid"), Ui.PendingCardPickPlan(Snap, Pool, Count));
    TestEqual(TEXT("inspect need = 0"), Count, 0);
    FString Reason;
    FS09PendingChoiceCommand Cmd;
    TestTrue(TEXT("inspect with empty revealedCards confirms"), Ui.ConfirmPendingChoice(Snap, false, Cmd, Reason));
  }

  // 4. Generic REVEALED_CARD_CHOICE without value defaults to 1 (not 2).
  {
    const FString Meta = FString::Printf(
        TEXT("{\"pendingEffects\":[{\"id\":\"rev-1\",\"playerId\":\"%s\",\"type\":\"REVEALED_CARD_CHOICE\",")
        TEXT("\"cardChoice\":\"FORCE_DISCARD_REVEALED\",")
        TEXT("\"revealedCards\":[{\"id\":\"r1\",\"cardId\":\"card-r1\",\"name\":\"C1\",\"nameRu\":\"\",\"cardType\":\"ATTACK\",\"bannerName\":\"Medusa\",\"text\":\"\",\"isVisible\":true},")
        TEXT("{\"id\":\"r2\",\"cardId\":\"card-r2\",\"name\":\"C2\",\"nameRu\":\"\",\"cardType\":\"DEFENSE\",\"bannerName\":\"Medusa\",\"text\":\"\",\"isVisible\":true}]}]}"),
        Viewer);
    const FS08Snapshot Snap = MakeBaseSnapshot(6, TEXT("ACTION_MANEUVER"), Viewer, TEXT("[]"), Meta);
    TArray<FS08BoardFighter> Fighters;
    FS08BoardModel::DecodeFighters(Snap.Fighters, Fighters);
    FS08BoardModel Board;
    Board.Decode(Snap.BoardState);

    FS09CommandUi Ui;
    Ui.ViewerId = Viewer;
    Ui.OnSnapshot(Snap, Board, Fighters);
    TArray<FString> Pool;
    int32 Count = -1;
    TestTrue(TEXT("generic revealed pick plan valid"), Ui.PendingCardPickPlan(Snap, Pool, Count));
    TestEqual(TEXT("generic REVEALED_CARD_CHOICE defaults need to 1"), Count, 1);
  }
  return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(
    FS08CoreAuditProtocolPlaceRuleCodeAndStancesTest,
    "Unmatched.S08.CoreAudit.ProtocolPlaceRuleCodeAndStances",
    EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)
bool FS08CoreAuditProtocolPlaceRuleCodeAndStancesTest::RunTest(const FString&) {
  using namespace S08CoreAuditTest;

  // 1. PLACE_NOT_ADJACENT classified as Fixable -> why.place.not_adjacent + non-empty fallback text.
  {
    FS08GraphQLError Err;
    Err.Code = TEXT("BAD_REQUEST");
    Err.RuleCode = TEXT("PLACE_NOT_ADJACENT");
    Err.Message = TEXT("Target (1, 1) is not adjacent");
    const FS08Rejection Rej = FS08RuleCodes::Classify({Err}, ES08RejectOp::PendingEffect, {});
    TestEqual(TEXT("WhyKey = why.place.not_adjacent"), Rej.WhyKey, FName(TEXT("why.place.not_adjacent")));
    TestEqual(TEXT("Class = Fixable"), Rej.Class, ES08RejectClass::Fixable);
    TestFalse(TEXT("S08WhyText fallback non-empty"), S08WhyText::En(TEXT("why.place.not_adjacent")).IsEmpty());
  }

  // 2. metadata.heroStances parsing.
  {
    const FS08Snapshot Snap = MakeBaseSnapshot(
        1, TEXT("ACTION_MANEUVER"), Viewer, TEXT("[]"),
        FString::Printf(TEXT("{\"heroStances\":{\"%s\":\"big\",\"%s\":\"small\"}}"), Viewer, Opp));
    TestEqual(TEXT("viewer stance = big"), FS08Contracts::HeroStanceForPlayer(Snap, Viewer), FString(TEXT("big")));
    TestEqual(TEXT("opponent stance = small"), FS08Contracts::HeroStanceForPlayer(Snap, Opp), FString(TEXT("small")));
  }

  // 3. Mirror-match PLACE zoneFighterName matches viewer's own Medusa (zone Z1), NOT opponent's Medusa (zone Z2);
  //    explicit zoneFighterId targets the exact fighter id (f-opp -> Z2).
  {
    TMap<FIntPoint, FString> Zones;
    Zones.Add(FIntPoint(0, 0), TEXT("Z1"));  // f-own (Viewer's Medusa)
    Zones.Add(FIntPoint(0, 1), TEXT("Z1"));  // empty in Z1
    Zones.Add(FIntPoint(1, 0), TEXT("Z2"));  // f-opp (Opponent's Medusa)
    Zones.Add(FIntPoint(1, 1), TEXT("Z2"));  // empty in Z2
    const FS08BoardModel Board = MakeZonedBoard(3, 2, Zones);

    // Mirror-match by zoneFighterName: only Z1 empty cell (0,1) should be legal, NOT Z2 cell (1,1).
    const FString MetaMirror = FString::Printf(
        TEXT("{\"pendingEffects\":[{\"id\":\"pl-1\",\"playerId\":\"%s\",\"type\":\"PLACE\",")
        TEXT("\"fighterIds\":[\"f-own\"],\"zoneFighterName\":\"Medusa\"}]}"),
        Viewer);
    const FS08Snapshot SnapMirror = MakeBaseSnapshot(7, TEXT("ACTION_MANEUVER"), Viewer, TEXT("[]"), MetaMirror);
    TArray<FS08BoardFighter> Fighters;
    FS08BoardModel::DecodeFighters(SnapMirror.Fighters, Fighters);

    FS09CommandUi Ui;
    Ui.ViewerId = Viewer;
    Ui.OnSnapshot(SnapMirror, Board, Fighters);
    const TSet<uint64> MirrorCells = Ui.ComputePendingCells(SnapMirror, Board, Fighters);
    TestTrue(TEXT("own Medusa zone cell (0,1) allowed"), MirrorCells.Contains(FS08BoardModel::CellKey(0, 1)));
    TestFalse(TEXT("opponent Medusa zone cell (1,1) rejected in mirror"),
              MirrorCells.Contains(FS08BoardModel::CellKey(1, 1)));

    // Explicit zoneFighterId = f-opp -> restricts to Z2 cell (1,1).
    const FString MetaId = FString::Printf(
        TEXT("{\"pendingEffects\":[{\"id\":\"pl-2\",\"playerId\":\"%s\",\"type\":\"PLACE\",")
        TEXT("\"fighterIds\":[\"f-own\"],\"zoneFighterId\":\"f-opp\"}]}"),
        Viewer);
    const FS08Snapshot SnapId = MakeBaseSnapshot(8, TEXT("ACTION_MANEUVER"), Viewer, TEXT("[]"), MetaId);
    TArray<FS08PendingEffect> ParsedEffects;
    TestTrue(TEXT("PendingEffects parses zoneFighterId"),
             FS08Contracts::PendingEffects(SnapId, ParsedEffects) && ParsedEffects.Num() == 1 &&
                 ParsedEffects[0].ZoneFighterId == TEXT("f-opp"));
    Ui.OnSnapshot(SnapId, Board, Fighters);
    const TSet<uint64> IdCells = Ui.ComputePendingCells(SnapId, Board, Fighters);
    TestTrue(TEXT("zoneFighterId cell (1,1) allowed"), IdCells.Contains(FS08BoardModel::CellKey(1, 1)));
    TestFalse(TEXT("zoneFighterId excludes Z1 cell (0,1)"), IdCells.Contains(FS08BoardModel::CellKey(0, 1)));
  }

  // 4. CombatInfo::bRevealed respects defenseFaceUp and combatResolutionProgress.
  {
    const FString MetaFaceUp =
        TEXT("{\"combatInfo\":{\"attackerId\":\"f-own\",\"defenderId\":\"p-opp\",\"targetFighterId\":\"f-opp\",")
        TEXT("\"attackerCardId\":\"a1\",\"defenderCardId\":\"d1\",\"defenseFaceUp\":true}}");
    FS08CombatInfo Info;
    TestTrue(TEXT("parse face-up combatInfo"),
             FS08Contracts::CombatInfo(MakeBaseSnapshot(9, TEXT("COMBAT"), Viewer, TEXT("[]"), MetaFaceUp), Info));
    TestTrue(TEXT("bDefenseFaceUp parsed"), Info.bDefenseFaceUp);
    TestFalse(TEXT("defenseFaceUp alone does not mark combat revealed"), Info.bRevealed);

    const FString MetaProgress =
        TEXT("{\"combatInfo\":{\"attackerId\":\"f-own\",\"defenderId\":\"p-opp\",\"targetFighterId\":\"f-opp\",")
        TEXT("\"attackerCardId\":\"a1\",\"defenseFaceUp\":true},\"combatResolutionProgress\":{\"step\":1}}");
    TestTrue(TEXT("parse progress combatInfo"),
             FS08Contracts::CombatInfo(MakeBaseSnapshot(10, TEXT("COMBAT_RESOLVE"), Viewer, TEXT("[]"), MetaProgress),
                                       Info));
    TestTrue(TEXT("combatResolutionProgress marks combat revealed"), Info.bRevealed);
  }
  return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(
    FS08CoreAuditFlowDeadlineLoginCatalogAndTraceTest,
    "Unmatched.S08.CoreAudit.FlowDeadlineLoginCatalogAndTrace",
    EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)
bool FS08CoreAuditFlowDeadlineLoginCatalogAndTraceTest::RunTest(const FString&) {
  using namespace S08CoreAuditTest;

  // 1. Login transport / HTTP 429 error classification (AUD-P1-20).
  {
    FS08FlowController Flow(TEXT("http://test.invalid/graphql"), TEXT("ws://test.invalid/graphql"), Viewer);
    TArray<FS08GraphQLError> Seen;
    Flow.OnFlowError.AddLambda([&Seen](const FS08GraphQLError& E) { Seen.Add(E); });

    FS08GraphQLError NetErr;
    NetErr.Code = TEXT("TRANSPORT");
    NetErr.Message = TEXT("connection refused");
    Flow.QueueHttpResultForTest(false, {NetErr}, false, FString());
    Flow.Login(TEXT("u@test.local"), TEXT("secret"));
    TestEqual(TEXT("transport login error emitted once"), Seen.Num(), 1);
    if (Seen.Num() == 1) TestEqual(TEXT("login preserves TRANSPORT code"), Seen[0].Code, FString(TEXT("TRANSPORT")));

    Seen.Reset();
    FS08GraphQLError RateErr;
    RateErr.Code = TEXT("TOO_MANY_REQUESTS");
    RateErr.HttpStatus = 429;
    RateErr.Message = TEXT("slow down");
    Flow.QueueHttpResultForTest(false, {RateErr}, false, FString());
    Flow.Login(TEXT("u@test.local"), TEXT("secret"));
    TestEqual(TEXT("429 login error emitted once"), Seen.Num(), 1);
    if (Seen.Num() == 1) {
      TestEqual(TEXT("login preserves TOO_MANY_REQUESTS code (not PARSE)"), Seen[0].Code,
                FString(TEXT("TOO_MANY_REQUESTS")));
      TestEqual(TEXT("login preserves HTTP 429 status"), Seen[0].HttpStatus, 429);
    }
  }

  // 2. FetchHeroes hydrates HeroDetails from catalogHeroes (Contract 2.1 / AUD-P1-18).
  {
    FS08FlowController Flow(TEXT("http://test.invalid/graphql"), TEXT("ws://test.invalid/graphql"), Viewer);
    const FString Body =
        TEXT("{\"data\":{\"catalogHeroes\":{\"total\":1,\"items\":[{\"id\":\"h-alice\",\"name\":\"Alice\",")
        TEXT("\"nameEn\":\"Alice\",\"nameRu\":\"Алиса\",\"health\":13,\"movement\":2,")
        TEXT("\"ability\":\"{\\\"text\\\":\\\"Grow and shrink\\\"}\",")
        TEXT("\"properties\":\"{\\\"attackType\\\":\\\"MELEE\\\"}\",")
        TEXT("\"sidekicks\":\"[{\\\"name\\\":\\\"Jabberwock\\\",\\\"health\\\":8,\\\"count\\\":1}]\"}]}}}");
    Flow.QueueHttpResultForTest(true, {}, false, Body);
    Flow.FetchHeroes();
    TestEqual(TEXT("1 catalog hero loaded"), Flow.GetHeroes().Num(), 1);
    TestEqual(TEXT("HeroDetails pre-hydrated Done"),
              Flow.GetHeroDetailsState(TEXT("h-alice")), FS08FlowController::EBootQuery::Done);
    const FS08FlowController::FHeroDetails* Details = Flow.FindHeroDetails(TEXT("h-alice"));
    TestNotNull(TEXT("FindHeroDetails returns hydrated record"), Details);
    if (Details) {
      TestEqual(TEXT("hydrated health = 13"), Details->Health, 13);
      TestEqual(TEXT("hydrated movement = 2"), Details->Movement, 2);
      TestEqual(TEXT("hydrated 1 sidekick"), Details->Sidekicks.Num(), 1);
    }
  }

  // 3. Unified mutation deadline on EndTurn + SetStance + ToggleDoor (AUD-P1-16 / AUD-P1-18).
  {
    FS08FlowController Flow(TEXT("http://test.invalid/graphql"), TEXT("ws://test.invalid/graphql"), Viewer);
    ProveStreamReadyForTest(Flow, 1, TEXT("ACTION_MANEUVER"));

    Flow.QueueHttpResultForTest(true, {}, /*bDeferDelivery=*/true, FString());
    TestTrue(TEXT("EndTurn dispatched"), Flow.EndTurn());
    TestTrue(TEXT("EndTurn sets in-flight"), Flow.IsManeuverInFlight());
    Flow.TickConnectivity(3.1f);
    TestTrue(TEXT("EndTurn marks slow after 3s"), Flow.IsCommandSlow());
    // Queue deferred recovery gameState fetch so hitting the 10s deadline stays offline.
    Flow.QueueHttpResultForTest(true, {}, /*bDeferDelivery=*/true, FString());
    Flow.TickConnectivity(7.0f);
    TestFalse(TEXT("EndTurn cleared at 10s deadline"), Flow.IsManeuverInFlight());
    TestTrue(TEXT("EndTurn entered recovery lock on deadline"), Flow.IsAwaitingStateRecovery());
  }
  {
    FS08FlowController Flow(TEXT("http://test.invalid/graphql"), TEXT("ws://test.invalid/graphql"), Viewer);
    ProveStreamReadyForTest(Flow, 1, TEXT("ACTION_MANEUVER"));
    Flow.QueueHttpResultForTest(true, {}, /*bDeferDelivery=*/true, FString());
    TestTrue(TEXT("SetStance dispatched"), Flow.SetStance(TEXT("big")));
    TestEqual(TEXT("sent setStance mutation"), Flow.CountHttpSendsForTest(TEXT("setStance(")), 1);
    TestTrue(TEXT("SetStance arms in-flight"), Flow.IsManeuverInFlight());
  }
  {
    FS08FlowController Flow(TEXT("http://test.invalid/graphql"), TEXT("ws://test.invalid/graphql"), Viewer);
    ProveStreamReadyForTest(Flow, 1, TEXT("ACTION_MANEUVER"));
    Flow.QueueHttpResultForTest(true, {}, /*bDeferDelivery=*/true, FString());
    TestTrue(TEXT("ToggleDoor dispatched"), Flow.ToggleDoor(2, 1));
    TestEqual(TEXT("sent toggleDoor mutation"), Flow.CountHttpSendsForTest(TEXT("toggleDoor(")), 1);
    TestTrue(TEXT("ToggleDoor arms in-flight"), Flow.IsManeuverInFlight());
  }

  // 4. Trace lines never leak room invite codes (AUD-P1-23).
  {
    FS08FlowController Flow(TEXT("http://test.invalid/graphql"), TEXT("ws://test.invalid/graphql"), Viewer);
    TArray<FString> Traces;
    Flow.OnTrace.AddLambda([&Traces](const FString& Line) { Traces.Add(Line); });
    const FString Body =
        TEXT("{\"data\":{\"myGames\":[{\"id\":\"g-priv\",\"code\":\"SECRET99\",\"status\":\"LOBBY\",")
        TEXT("\"mode\":\"ONE_V_ONE\",\"hostId\":\"p-viewer\",\"boardId\":\"b-1\",\"players\":[]}]}}");
    Flow.QueueHttpResultForTest(true, {}, false, Body);
    Flow.EnterLobby();
    bool bSawRedacted = false;
    for (const FString& Line : Traces) {
      TestFalse(TEXT("trace must never contain raw invite code"), Line.Contains(TEXT("SECRET99")));
      if (Line.Contains(TEXT("hasCode=1"))) bSawRedacted = true;
    }
    TestTrue(TEXT("trace logged redacted hasCode=1"), bSawRedacted);
  }
  return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(
    FS08CoreAuditHudModelNullMetaAndGatesTest,
    "Unmatched.S08.CoreAudit.HudModelNullMetaAndGates",
    EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)
bool FS08CoreAuditHudModelNullMetaAndGatesTest::RunTest(const FString&) {
  using namespace S08CoreAuditTest;

  // 1. FS09HudModel::Build with JSON null Metadata must not crash (AUD-P0-19).
  {
    FS08Snapshot Snap = MakeBaseSnapshot(1, TEXT("ACTION_MANEUVER"), Viewer);
    Snap.Metadata = MakeShared<FJsonValueNull>();
    FS09HudModel Hud;
    Hud.Build(Snap, Viewer, {}, 1, 1);
    TestTrue(TEXT("HudModel builds cleanly with null Metadata"), Hud.bValid);
    TestEqual(TEXT("ActionsRemaining defaults to -1"), Hud.ActionsRemaining, -1);
  }

  // 2. CanOpenAttackDraft & CanOpenSchemeChoice reject actionsRemaining == 0 (AUD-P1-26).
  {
    const FS08Snapshot SnapZero =
        MakeBaseSnapshot(2, TEXT("ACTION_MANEUVER"), Viewer, TEXT("[]"), TEXT("{\"actionsRemaining\":0}"));
    const FS08Snapshot SnapOne =
        MakeBaseSnapshot(3, TEXT("ACTION_MANEUVER"), Viewer, TEXT("[]"), TEXT("{\"actionsRemaining\":1}"));
    FS08BoardModel Board;
    Board.Decode(SnapZero.BoardState);
    TArray<FS08BoardFighter> Fighters;
    FS08BoardModel::DecodeFighters(SnapZero.Fighters, Fighters);

    FS09CommandUi Ui;
    Ui.ViewerId = Viewer;
    Ui.OnSnapshot(SnapZero, Board, Fighters);
    FString Reason;
    TestFalse(TEXT("CanOpenAttackDraft blocked at 0 actions"), Ui.CanOpenAttackDraft(SnapZero, Reason));
    TestFalse(TEXT("CanOpenSchemeChoice blocked at 0 actions"), Ui.CanOpenSchemeChoice(SnapZero, Reason));

    Ui.OnSnapshot(SnapOne, Board, Fighters);
    TestTrue(TEXT("CanOpenAttackDraft open at 1 action"), Ui.CanOpenAttackDraft(SnapOne, Reason));
    TestTrue(TEXT("CanOpenSchemeChoice open at 1 action"), Ui.CanOpenSchemeChoice(SnapOne, Reason));
  }

  // 3. CanResolveCombat rejects while bCommandInFlight == true (AUD-P2-17).
  {
    const FString Meta =
        TEXT("{\"combatInfo\":{\"attackerId\":\"f-own\",\"defenderId\":\"p-opp\",\"targetFighterId\":\"f-opp\",")
        TEXT("\"attackerCardId\":\"a1\",\"defenderCardId\":\"d1\"}}");
    const FS08Snapshot Snap = MakeBaseSnapshot(4, TEXT("COMBAT_RESOLVE"), Viewer, TEXT("[]"), Meta);
    FS08BoardModel Board;
    Board.Decode(Snap.BoardState);
    TArray<FS08BoardFighter> Fighters;
    FS08BoardModel::DecodeFighters(Snap.Fighters, Fighters);

    FS09CommandUi Ui;
    Ui.ViewerId = Viewer;
    Ui.OnSnapshot(Snap, Board, Fighters);
    FString Reason;
    Ui.bCommandInFlight = true;
    TestFalse(TEXT("CanResolveCombat blocked while command in flight"), Ui.CanResolveCombat(Snap, Reason));
    Ui.bCommandInFlight = false;
    TestTrue(TEXT("CanResolveCombat allowed when idle"), Ui.CanResolveCombat(Snap, Reason));
  }
  return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(
    FS08CoreAuditCuesReviveAndMiscTest,
    "Unmatched.S08.CoreAudit.CuesReviveAndMisc",
    EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)
bool FS08CoreAuditCuesReviveAndMiscTest::RunTest(const FString&) {
  using namespace S08CoreAuditTest;

  // 1. ComputeCues ignores off-board negative Y moves and missing health fields (AUD-P1-27).
  {
    FS08BoardModel Board;
    const TSharedPtr<FJsonValue> OldF = ParseVal(
        TEXT("[{\"id\":\"f1\",\"ownerId\":\"p-viewer\",\"position\":{\"x\":1,\"y\":-1},\"health\":10},")
        TEXT("{\"id\":\"f2\",\"ownerId\":\"p-viewer\",\"position\":{\"x\":0,\"y\":0}}]"));
    const TSharedPtr<FJsonValue> NewF = ParseVal(
        TEXT("[{\"id\":\"f1\",\"ownerId\":\"p-viewer\",\"position\":{\"x\":1,\"y\":1}},")
        TEXT("{\"id\":\"f2\",\"ownerId\":\"p-viewer\",\"position\":{\"x\":0,\"y\":0},\"health\":8}]"));
    TArray<FS08Cue> Cues;
    FS08FlowController::ComputeCues(2, OldF, NewF, Board, nullptr, Cues);
    TestEqual(TEXT("no fabricated move or damage/heal cues for negative Y or missing health"), Cues.Num(), 0);
  }

  // 2. FS09DeathStage::OnRevive clears death entry so a revived fighter can stage death again (AUD-P1-19).
  {
    FS09DeathStage Stage;
    FS08CueDispatcher Cues;
    TArray<FString> Lines;
    FS09DeathInput In;
    In.FighterId = TEXT("f-harpy-1");
    In.bHero = false;
    In.Seq = 10;
    TestTrue(TEXT("first death staged"), Stage.Begin(In, 1000, Cues, Lines));
    TestTrue(TEXT("IsStaged true after death"), Stage.IsStaged(TEXT("f-harpy-1")));
    TestTrue(TEXT("OnRevive removes staged entry"), Stage.OnRevive(TEXT("f-harpy-1")));
    TestFalse(TEXT("IsStaged false after revive"), Stage.IsStaged(TEXT("f-harpy-1")));
    In.Seq = 20;
    TestTrue(TEXT("second death staged after revive"), Stage.Begin(In, 5000, Cues, Lines));
  }

  // 3. AS08FighterActor resets dissolve / death flags on revive (AUD-P1-19).
  if (GEngine) {
    UWorld* World = UWorld::CreateWorld(EWorldType::Game, false, FName(TEXT("S08CoreAuditReviveWorld")));
    if (TestNotNull(TEXT("revive test world"), World)) {
      FWorldContext& Ctx = GEngine->CreateNewWorldContext(EWorldType::Game);
      Ctx.SetCurrentWorld(World);
      if (AS08FighterActor* Actor = World->SpawnActor<AS08FighterActor>(AS08FighterActor::StaticClass(),
                                                                        FVector::ZeroVector, FRotator::ZeroRotator)) {
        FS08BoardFighter F;
        F.Id = TEXT("f-harpy-1");
        F.OwnerId = Viewer;
        F.Name = TEXT("Harpy 1");
        F.Label = TEXT("Harpy 1");
        F.HeroSlug = TEXT("medusa");
        F.bIsHero = false;
        F.Health = 1;
        F.MaxHealth = 1;
        F.X = 0;
        F.Y = 0;
        Actor->ApplyFighter(F, FVector::ZeroVector, true, false);
        F.Health = 0;
        F.bDefeated = true;
        Actor->ApplyFighter(F, FVector::ZeroVector, true, false);
        Actor->AdvanceDeathForTest(5.0f);
        // Revive back to full HP
        F.Health = 1;
        F.bDefeated = false;
        Actor->ApplyFighter(F, FVector::ZeroVector, true, false);
        TestFalse(TEXT("revived fighter not in death hold"), Actor->IsInDeathHold());
        TestFalse(TEXT("revived fighter IsDeathDone cleared"), Actor->IsDeathDone());
        TestFalse(TEXT("revived fighter not dissolving"), Actor->IsDissolving());
        TestEqual(TEXT("revived fighter dissolve progress reset to 0"), Actor->GetDissolveProgress(), 0.0f);
      }
      GEngine->DestroyWorldContext(World);
      World->DestroyWorld(false);
    }
  }

  // 4. FS08MusicDirector::Result handles ES08MatchOutcome::Draw without STG-LOSE (AUD-P2-17).
  {
    FS08MusicDirector Music;
    TArray<FString> Lines;
    Music.StartMatch(TEXT("MARMOREAL"), 1000, Lines, false);
    const FString DrawSting = Music.Result(ES08MatchOutcome::Draw, TEXT("MEDUSA"), 5000, Lines);
    TestFalse(TEXT("Draw result never plays STG-LOSE"), DrawSting.StartsWith(TEXT("STG-LOSE")));
    TestFalse(TEXT("Draw result never plays STG-WIN"), DrawSting.StartsWith(TEXT("STG-WIN")));
    TestFalse(TEXT("Draw result sting non-empty"), DrawSting.IsEmpty());
  }

  // 5. FS08BoardModel::MovementNeighbours uses HeroSlug == "invisible-man" (locale-independent) + S08Ambience slugs (AUD-P2-13).
  {
    FS08BoardModel Board;
    Board.Width = 4;
    Board.Height = 1;
    Board.Cells.SetNum(4);
    for (int32 X = 0; X < 4; ++X) {
      Board.Cells[X].X = X;
      Board.Cells[X].Y = 0;
      Board.Cells[X].Type = ES08CellType::Normal;
    }
    Board.FogCells.Add(FIntPoint(0, 0));
    Board.FogCells.Add(FIntPoint(3, 0));

    FS08BoardFighter LocalizedInvisible;
    LocalizedInvisible.Id = TEXT("f-inv");
    LocalizedInvisible.OwnerId = Viewer;
    LocalizedInvisible.Name = TEXT("Человек-невидимка");
    LocalizedInvisible.HeroSlug = TEXT("invisible-man");
    LocalizedInvisible.bIsHero = true;
    const TArray<FIntPoint> Neigh = Board.MovementNeighbours(FIntPoint(0, 0), &LocalizedInvisible);
    TestTrue(TEXT("HeroSlug invisible-man teleports between fog cells even with RU display name"),
             Neigh.Contains(FIntPoint(3, 0)));

    TestEqual(TEXT("ambience slug Baskerville Manor"), S08Ambience::MapKeyOf(TEXT("Baskerville Manor")),
              FString(TEXT("BASKERVILLEMANOR")));
    TestEqual(TEXT("ambience slug soho"), S08Ambience::MapKeyOf(TEXT("soho")), FString(TEXT("SOHO")));
  }
  return true;
}

#endif  // WITH_AUTOMATION_TESTS
