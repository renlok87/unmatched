// Stage C + Stage E UE5 C++ Automation Tests for all 6 board special-mechanics groups,
// large co-op 1637x1131 frame/tray (SM_MapFrame002_LG + T2-LG), layoutFrame decoding,
// and 29-board lobby/room catalog discovery.
// Headless: node tools/s08/run-ue-tests.cjs "Unmatched.S08.BoardMechanics" <abs log>
#if WITH_AUTOMATION_TESTS

#include "S08BoardArt.h"
#include "S08BoardMechanics.h"
#include "S08BoardModel.h"
#include "S08Contracts.h"
#include "S08Diorama.h"
#include "S08EnvLayout.h"
#include "S08FlowGameMode.h"
#include "../S09/S09ManeuverUi.h"
#include "UI/UmBoardChip.h"
#include "UI/UmScreenLobby.h"
#include "Dom/JsonObject.h"
#include "Dom/JsonValue.h"
#include "Engine/Engine.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "Misc/AutomationTest.h"
#include "Misc/FileHelper.h"
#include "Misc/PackageName.h"
#include "Misc/Paths.h"

namespace S08BoardMechTest {

FString RepoRoot() {
  return FPaths::ConvertRelativePathToFull(FPaths::Combine(FPaths::ProjectDir(), TEXT(".."), TEXT("..")));
}

FString FixturePath(const TCHAR* BoardSlug) {
  return FPaths::Combine(RepoRoot(), TEXT("backend/prisma/fixtures/boards"),
                         FString::Printf(TEXT("%s.topology.json"), BoardSlug));
}

bool LoadFixtureJson(const TCHAR* BoardSlug, TSharedPtr<FJsonObject>& OutObj, FString& OutError) {
  const FString Path = FixturePath(BoardSlug);
  FString Text;
  if (!FFileHelper::LoadFileToString(Text, *Path)) {
    OutError = FString::Printf(TEXT("failed to read %s"), *Path);
    return false;
  }
  return FS08Contracts::TryParseJsonObject(Text, OutObj, OutError);
}

/** Builds a decoded FS08BoardModel directly from a committed backend *.topology.json fixture
 *  (mirroring BgFixtureBoardState: lattice {width, height} + flat cells[] + mechanics -> boardState). */
bool LoadTopologyFixtureIntoBoard(const TCHAR* BoardSlug, FS08BoardModel& OutBoard, FString& OutError) {
  TSharedPtr<FJsonObject> Fixture;
  if (!LoadFixtureJson(BoardSlug, Fixture, OutError) || !Fixture.IsValid()) return false;

  const TSharedPtr<FJsonObject>* Lattice = nullptr;
  if (!Fixture->TryGetObjectField(TEXT("lattice"), Lattice) || !Lattice || !Lattice->IsValid()) {
    OutError = TEXT("fixture missing lattice");
    return false;
  }
  int32 W = 0, H = 0;
  if (!(*Lattice)->TryGetNumberField(TEXT("width"), W) || !(*Lattice)->TryGetNumberField(TEXT("height"), H) ||
      W <= 0 || H <= 0) {
    OutError = TEXT("invalid lattice dimensions");
    return false;
  }

  TArray<TArray<TSharedPtr<FJsonObject>>> Grid;
  Grid.SetNum(H);
  for (int32 Y = 0; Y < H; ++Y) {
    for (int32 X = 0; X < W; ++X) {
      TSharedRef<FJsonObject> Hole = MakeShared<FJsonObject>();
      Hole->SetStringField(TEXT("type"), TEXT("obstacle"));
      Hole->SetNumberField(TEXT("x"), X);
      Hole->SetNumberField(TEXT("y"), Y);
      Grid[Y].Add(Hole);
    }
  }

  const TArray<TSharedPtr<FJsonValue>>* Cells = nullptr;
  if (!Fixture->TryGetArrayField(TEXT("cells"), Cells) || !Cells || Cells->IsEmpty()) {
    OutError = TEXT("fixture missing cells[]");
    return false;
  }
  for (const TSharedPtr<FJsonValue>& Value : *Cells) {
    const TSharedPtr<FJsonObject>* Source = nullptr;
    if (!Value.IsValid() || !Value->TryGetObject(Source) || !Source || !Source->IsValid()) continue;
    int32 X = -1, Y = -1;
    if (!(*Source)->TryGetNumberField(TEXT("x"), X) || !(*Source)->TryGetNumberField(TEXT("y"), Y) ||
        X < 0 || Y < 0 || X >= W || Y >= H) {
      continue;
    }
    bool bObstacle = false;
    (*Source)->TryGetBoolField(TEXT("isObstacle"), bObstacle);
    TSharedRef<FJsonObject> Cell = MakeShared<FJsonObject>();
    Cell->SetStringField(TEXT("type"), bObstacle ? TEXT("obstacle") : TEXT("normal"));
    Cell->SetNumberField(TEXT("x"), X);
    Cell->SetNumberField(TEXT("y"), Y);
    if (!bObstacle) {
      const TArray<TSharedPtr<FJsonValue>>* Zones = nullptr;
      if ((*Source)->TryGetArrayField(TEXT("zones"), Zones) && Zones && Zones->Num() > 0) {
        Cell->SetArrayField(TEXT("zones"), *Zones);
        FString First;
        if ((*Zones)[0].IsValid() && (*Zones)[0]->TryGetString(First)) {
          Cell->SetStringField(TEXT("zone"), First);
        }
      }
      for (const TCHAR* Field : {TEXT("spaceId"), TEXT("layout"), TEXT("start"), TEXT("links")}) {
        const TSharedPtr<FJsonValue> Copy = (*Source)->TryGetField(Field);
        if (Copy.IsValid() && !Copy->IsNull()) Cell->SetField(Field, Copy);
      }
    }
    Grid[Y][X] = Cell;
  }

  TArray<TSharedPtr<FJsonValue>> Rows;
  for (int32 Y = 0; Y < H; ++Y) {
    TArray<TSharedPtr<FJsonValue>> Row;
    for (const TSharedPtr<FJsonObject>& Cell : Grid[Y]) Row.Add(MakeShared<FJsonValueObject>(Cell));
    Rows.Add(MakeShared<FJsonValueArray>(Row));
  }

  TSharedRef<FJsonObject> BoardJson = MakeShared<FJsonObject>();
  BoardJson->SetNumberField(TEXT("width"), W);
  BoardJson->SetNumberField(TEXT("height"), H);
  BoardJson->SetArrayField(TEXT("cells"), Rows);
  BoardJson->SetObjectField(TEXT("doors"), MakeShared<FJsonObject>());
  if (Fixture->HasField(TEXT("mechanics"))) {
    BoardJson->SetField(TEXT("mechanics"), Fixture->TryGetField(TEXT("mechanics")));
  }
  if (Fixture->HasField(TEXT("layoutFrame"))) {
    BoardJson->SetField(TEXT("layoutFrame"), Fixture->TryGetField(TEXT("layoutFrame")));
  }
  if (Fixture->HasField(TEXT("spaces"))) {
    BoardJson->SetField(TEXT("spaces"), Fixture->TryGetField(TEXT("spaces")));
  }

  if (!OutBoard.Decode(MakeShared<FJsonValueObject>(BoardJson))) {
    OutError = TEXT("FS08BoardModel::Decode failed");
    return false;
  }
  return true;
}

struct FTestWorld {
  UWorld* World = nullptr;
  explicit FTestWorld(const TCHAR* Name) {
    World = UWorld::CreateWorld(EWorldType::Game, false, FName(Name));
    if (World) GEngine->CreateNewWorldContext(EWorldType::Game).SetCurrentWorld(World);
  }
  ~FTestWorld() {
    if (!World) return;
    GEngine->DestroyWorldContext(World);
    World->DestroyWorld(false);
  }
};

}  // namespace S08BoardMechTest

// ---- 1. Group 1: Secret Passages --------------------------------------------

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FS08BoardMechanicsSecretPassagesTest,
                                 "Unmatched.S08.BoardMechanics.SecretPassages",
                                 EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FS08BoardMechanicsSecretPassagesTest::RunTest(const FString&) {
  using namespace S08BoardMechTest;
  for (const TCHAR* Slug : {TEXT("baskerville-manor"), TEXT("soho"), TEXT("king-solomons-mine")}) {
    FS08BoardModel Board;
    FString Err;
    if (!TestTrue(FString::Printf(TEXT("%s fixture decoded (%s)"), Slug, *Err),
                  LoadTopologyFixtureIntoBoard(Slug, Board, Err))) {
      continue;
    }
    const FS08BoardMechanics& M = Board.Mechanics;
    const int32 ExpectedSpaces = FCString::Strcmp(Slug, TEXT("king-solomons-mine")) == 0 ? 6 : 4;
    const int32 ExpectedPairs = ExpectedSpaces * (ExpectedSpaces - 1) / 2;
    TestEqual(FString::Printf(TEXT("%s: secret passage space count"), Slug),
              M.SecretPassageSpaces.Num(), ExpectedSpaces);
    TestEqual(FString::Printf(TEXT("%s: unordered secret passage pair count"), Slug),
              M.SecretPassagePairs.Num(), ExpectedPairs);
    if (M.SecretPassagePairs.IsEmpty()) continue;

    // Pick a secret passage pair whose endpoints are NOT also directly connected by a normal board road edge
    // (on King Solomon's Mine, KS01-KS02 share a normal link while KS01-KS24 are connected only via secret passage).
    FString SpaceA, SpaceB;
    const FS08Cell* CellA = nullptr;
    const FS08Cell* CellB = nullptr;
    for (const FS08SpacePair& Pair : M.SecretPassagePairs) {
      const FS08Cell* Ca = Board.FindSpace(Pair.SpaceA);
      const FS08Cell* Cb = Board.FindSpace(Pair.SpaceB);
      if (Ca && Cb && !Board.IsAdjacent(FIntPoint(Ca->X, Ca->Y), FIntPoint(Cb->X, Cb->Y))) {
        SpaceA = Pair.SpaceA;
        SpaceB = Pair.SpaceB;
        CellA = Ca;
        CellB = Cb;
        break;
      }
    }
    if (!TestTrue(FString::Printf(TEXT("%s: found non-adjacent secret passage pair"), Slug),
                  CellA != nullptr && CellB != nullptr)) {
      continue;
    }

    TestTrue(FString::Printf(TEXT("%s: standard fighter can use passage %s <-> %s"), Slug, *SpaceA, *SpaceB),
             M.CanUseSecretPassage(SpaceA, SpaceB, /*bIsLargeFighter=*/false));
    TestTrue(FString::Printf(TEXT("%s: symmetric passage %s <-> %s"), Slug, *SpaceB, *SpaceA),
             M.CanUseSecretPassage(SpaceB, SpaceA, /*bIsLargeFighter=*/false));
    TestFalse(FString::Printf(TEXT("%s: Large fighter blocked from passage"), Slug),
              M.CanUseSecretPassage(SpaceA, SpaceB, /*bIsLargeFighter=*/true));

    const FIntPoint PtA(CellA->X, CellA->Y);
    const FIntPoint PtB(CellB->X, CellB->Y);
    FS08BoardFighter NormalMover;
    NormalMover.bIsLarge = false;
    FS08BoardFighter LargeMover;
    LargeMover.bIsLarge = true;
    TestFalse(FString::Printf(TEXT("%s: passage endpoints not combat-adjacent"), Slug), Board.IsAdjacent(PtA, PtB));
    TestTrue(FString::Printf(TEXT("%s: MovementNeighbours(normal) includes passage"), Slug),
             Board.MovementNeighbours(PtA, &NormalMover).Contains(PtB));
    TestFalse(FString::Printf(TEXT("%s: MovementNeighbours(Large) excludes passage"), Slug),
              Board.MovementNeighbours(PtA, &LargeMover).Contains(PtB));
  }
  return true;
}

// ---- 2. Group 2: Heorot Doors -----------------------------------------------

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FS08BoardMechanicsHeorotDoorsTest,
                                 "Unmatched.S08.BoardMechanics.HeorotDoors",
                                 EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FS08BoardMechanicsHeorotDoorsTest::RunTest(const FString&) {
  using namespace S08BoardMechTest;
  FS08BoardModel Board;
  FString Err;
  if (!TestTrue(FString::Printf(TEXT("heorot fixture decoded (%s)"), *Err),
                LoadTopologyFixtureIntoBoard(TEXT("heorot"), Board, Err))) {
    return false;
  }
  FS08DoorState& Doors = Board.Mechanics.DoorState;
  TestEqual(TEXT("Heorot: 4 hall entrances"), Doors.Doorways.Num(), 4);
  TestEqual(TEXT("Heorot: 3 portable door tokens"), Doors.MaxTokens, 3);
  TestEqual(TEXT("Heorot: startClosed == 0"), Doors.StartClosed, 0);
  TestEqual(TEXT("Heorot: 3 tokens available initially"), Doors.AvailableTokens(), 3);
  TestEqual(TEXT("Heorot: 0 doors closed initially"), Doors.ClosedDoorwayIds.Num(), 0);

  // Close 3 doorways cleanly.
  TestTrue(TEXT("close door-west"), Doors.CloseDoor(TEXT("door-west")));
  TestTrue(TEXT("close door-north"), Doors.CloseDoor(TEXT("door-north")));
  TestTrue(TEXT("close door-south"), Doors.CloseDoor(TEXT("door-south")));
  TestEqual(TEXT("pool empty after 3 closes"), Doors.AvailableTokens(), 0);
  TestFalse(TEXT("closing already closed doorway rejected"), Doors.CloseDoor(TEXT("door-west")));
  TestFalse(TEXT("4th doorway fails when pool empty without relocate"), Doors.CloseDoor(TEXT("door-east")));

  // Relocating an existing placed token to door-east succeeds.
  TestTrue(TEXT("relocate token from door-south to door-east"), Doors.CloseDoor(TEXT("door-east"), TEXT("door-south")));
  TestTrue(TEXT("door-east now closed"), Doors.IsDoorClosed(TEXT("door-east")));
  TestFalse(TEXT("door-south reopened by relocation"), Doors.IsDoorClosed(TEXT("door-south")));
  TestEqual(TEXT("still 3 closed"), Doors.ClosedDoorwayIds.Num(), 3);

  // Closed door-west blocks HE11 <-> HE12 in DoorState AND in FS08BoardModel adjacency/movement.
  TestTrue(TEXT("HE11-HE12 blocked by closed door-west"), Doors.IsEdgeBlockedByDoor(TEXT("HE11"), TEXT("HE12")));
  TestFalse(TEXT("AreSpacesAdjacent false across closed door"), Doors.AreSpacesAdjacent(TEXT("HE11"), TEXT("HE12")));
  TestFalse(TEXT("CanMoveAcrossEdge false across closed door"), Doors.CanMoveAcrossEdge(TEXT("HE11"), TEXT("HE12")));

  const FS08Cell* C11 = Board.FindSpace(TEXT("HE11"));
  const FS08Cell* C12 = Board.FindSpace(TEXT("HE12"));
  if (TestNotNull(TEXT("HE11"), C11) && TestNotNull(TEXT("HE12"), C12)) {
    const FIntPoint P11(C11->X, C11->Y);
    const FIntPoint P12(C12->X, C12->Y);
    TestFalse(TEXT("Board.IsAdjacent blocked across closed door"), Board.IsAdjacent(P11, P12));
    TestFalse(TEXT("Board.MovementNeighbours blocked across closed door"), Board.MovementNeighbours(P11, nullptr).Contains(P12));

    // Open door-west: adjacency and movement restored, token returns to pool.
    TestTrue(TEXT("open door-west"), Doors.OpenDoor(TEXT("door-west")));
    TestEqual(TEXT("1 token returned to pool"), Doors.AvailableTokens(), 1);
    TestFalse(TEXT("HE11-HE12 no longer blocked"), Doors.IsEdgeBlockedByDoor(TEXT("HE11"), TEXT("HE12")));
    TestTrue(TEXT("Board.IsAdjacent restored after opening"), Board.IsAdjacent(P11, P12));
    TestTrue(TEXT("Board.MovementNeighbours restored after opening"), Board.MovementNeighbours(P11, nullptr).Contains(P12));
  }

  // Runtime `mechanicsState` overlay test (wire parity with backend board-mechanics.ts).
  {
    const FString OverlayJson = TEXT(
        "{\"mechanics\":{\"doors\":{\"tokens\":3,\"hallEntrances\":4,\"startClosed\":0,"
        "\"doorways\":[{\"id\":\"door-west\",\"edges\":[[\"HE11\",\"HE12\"]]}]}},"
        "\"mechanicsState\":{\"doors\":{\"closedDoorways\":{\"door-west\":true},\"tokensInPool\":2}}}");
    FS08BoardMechanics Overlay;
    FString ParseErr;
    TestTrue(TEXT("mechanicsState overlay decoded"), Overlay.DecodeFromJsonText(OverlayJson, &ParseErr));
    TestTrue(TEXT("door-west closed from mechanicsState"), Overlay.DoorState.IsDoorClosed(TEXT("door-west")));
    TestEqual(TEXT("2 tokens remaining in pool"), Overlay.DoorState.AvailableTokens(), 2);
  }
  return true;
}

// ---- 3. Group 3: Directional, Deck Connectors & Conveyor Belt ---------------

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FS08BoardMechanicsDirectionalAndConveyorTest,
                                 "Unmatched.S08.BoardMechanics.DirectionalAndConveyor",
                                 EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FS08BoardMechanicsDirectionalAndConveyorTest::RunTest(const FString&) {
  using namespace S08BoardMechTest;

  // 3a. Hanging Gardens: 20 High Ground arrows, +1 uncancellable adjacent bonus, bidirectional movement.
  {
    FS08BoardModel Board;
    FString Err;
    if (TestTrue(FString::Printf(TEXT("hanging-gardens decoded (%s)"), *Err),
                 LoadTopologyFixtureIntoBoard(TEXT("hanging-gardens"), Board, Err))) {
      const FS08BoardMechanics& M = Board.Mechanics;
      TestEqual(TEXT("Hanging Gardens: 20 high-ground arrows"), M.HighGroundArrows.Num(), 20);
      TestEqual(TEXT("HG02 -> HG03 adjacent attack gets +1"), M.GetHighGroundAttackBonus(TEXT("HG02"), TEXT("HG03"), true), 1);
      TestEqual(TEXT("HG03 -> HG02 reverse gets 0"), M.GetHighGroundAttackBonus(TEXT("HG03"), TEXT("HG02"), true), 0);
      TestEqual(TEXT("non-adjacent attack gets 0"), M.GetHighGroundAttackBonus(TEXT("HG02"), TEXT("HG03"), false), 0);
      TestFalse(TEXT("High Ground bonus uncancellable by Feint"), M.IsHighGroundBonusCancelable());
      const FS08Cell* C2 = Board.FindSpace(TEXT("HG02"));
      const FS08Cell* C3 = Board.FindSpace(TEXT("HG03"));
      if (TestNotNull(TEXT("HG02"), C2) && TestNotNull(TEXT("HG03"), C3)) {
        TestTrue(TEXT("movement uphill HG03 -> HG02 still allowed"),
                 Board.MovementNeighbours(FIntPoint(C3->X, C3->Y), nullptr).Contains(FIntPoint(C2->X, C2->Y)));
      }
    }
  }

  // 3b. Raptor Paddock (6 one-way edges) & Kaer Morhen (13 one-way edges): Large ignores, combat 2-way.
  {
    FS08BoardModel RpBoard, KmBoard;
    FString Err;
    if (TestTrue(TEXT("raptor-paddock decoded"), LoadTopologyFixtureIntoBoard(TEXT("raptor-paddock"), RpBoard, Err))) {
      TestEqual(TEXT("Raptor Paddock: 6 one-way edges"), RpBoard.Mechanics.OneWayEdges.Num(), 6);
      TestTrue(TEXT("RP03 -> RP11 forward allowed"), RpBoard.Mechanics.CanTraverseDirectedEdge(TEXT("RP03"), TEXT("RP11"), false));
      TestFalse(TEXT("RP11 -> RP03 reverse blocked for standard"),
                RpBoard.Mechanics.CanTraverseDirectedEdge(TEXT("RP11"), TEXT("RP03"), false));
      TestTrue(TEXT("RP11 -> RP03 reverse allowed for Large"),
               RpBoard.Mechanics.CanTraverseDirectedEdge(TEXT("RP11"), TEXT("RP03"), true));
      const FS08Cell* C3 = RpBoard.FindSpace(TEXT("RP03"));
      const FS08Cell* C11 = RpBoard.FindSpace(TEXT("RP11"));
      if (TestNotNull(TEXT("RP03"), C3) && TestNotNull(TEXT("RP11"), C11)) {
        const FIntPoint P3(C3->X, C3->Y), P11(C11->X, C11->Y);
        FS08BoardFighter NormalMover;
        NormalMover.Id = TEXT("f1");
        NormalMover.OwnerId = TEXT("p1");
        NormalMover.Health = 10;
        NormalMover.X = P3.X;
        NormalMover.Y = P3.Y;
        NormalMover.bIsLarge = false;
        FS08BoardFighter LargeMover;
        LargeMover.bIsLarge = true;
        TestTrue(TEXT("combat adjacency stays 2-way across one-way edge"), RpBoard.IsAdjacent(P11, P3));
        TestFalse(TEXT("MovementNeighbours blocks reverse for standard"),
                  RpBoard.MovementNeighbours(P11, &NormalMover).Contains(P3));
        TestTrue(TEXT("MovementNeighbours allows reverse for Large"),
                 RpBoard.MovementNeighbours(P11, &LargeMover).Contains(P3));
        // Verify canonical path backtracking succeeds along a one-way drop (ReverseMovementNeighbours).
        const TArray<FS08BoardFighter> Fighters = {NormalMover};
        const FS08ReachMap Reach = FS08BoardModel::ComputeReachMap(RpBoard, Fighters, TEXT("f1"), 1);
        TestTrue(TEXT("RP11 reachable from RP03 in 1 step"), Reach.Reaches(P11));
        TArray<FIntPoint> Path;
        TestTrue(TEXT("BuildCanonicalPath succeeds along one-way drop"),
                 FS08BoardModel::BuildCanonicalPath(RpBoard, Fighters, Reach, P11, Path));
        TestEqual(TEXT("canonical path has 1 step (Dest)"), Path.Num(), 1);
        if (Path.Num() == 1) TestEqual(TEXT("canonical path lands on RP11"), Path[0], P11);
      }
    }
    if (TestTrue(TEXT("kaer-morhen decoded"), LoadTopologyFixtureIntoBoard(TEXT("kaer-morhen"), KmBoard, Err))) {
      TestEqual(TEXT("Kaer Morhen: 13 one-way parapet drops"), KmBoard.Mechanics.OneWayEdges.Num(), 13);
      TestTrue(TEXT("KM01 -> KM12 forward allowed"), KmBoard.Mechanics.CanTraverseDirectedEdge(TEXT("KM01"), TEXT("KM12"), false));
      TestFalse(TEXT("KM12 -> KM01 reverse blocked for standard"),
                KmBoard.Mechanics.CanTraverseDirectedEdge(TEXT("KM12"), TEXT("KM01"), false));
      TestTrue(TEXT("KM12 -> KM01 reverse allowed for Large"),
               KmBoard.Mechanics.CanTraverseDirectedEdge(TEXT("KM12"), TEXT("KM01"), true));
    }
  }

  // 3c. Naglfar: 4 colored vertical deck connectors, bidirectional & adjacent for all purposes.
  {
    FS08BoardModel Board;
    FString Err;
    if (TestTrue(TEXT("naglfar decoded"), LoadTopologyFixtureIntoBoard(TEXT("naglfar"), Board, Err))) {
      TestEqual(TEXT("Naglfar: 4 deck connectors"), Board.Mechanics.DeckConnectors.Num(), 4);
      TestTrue(TEXT("NG06 <-> NG16 deck connector symmetric"),
               Board.Mechanics.IsDeckConnectorEdge(TEXT("NG06"), TEXT("NG16")) &&
                   Board.Mechanics.IsDeckConnectorEdge(TEXT("NG16"), TEXT("NG06")));
      const FS08Cell* C6 = Board.FindSpace(TEXT("NG06"));
      const FS08Cell* C16 = Board.FindSpace(TEXT("NG16"));
      if (TestNotNull(TEXT("NG06"), C6) && TestNotNull(TEXT("NG16"), C16)) {
        const FIntPoint P6(C6->X, C6->Y), P16(C16->X, C16->Y);
        TestTrue(TEXT("deck connector adjacent both ways"), Board.IsAdjacent(P6, P16) && Board.IsAdjacent(P16, P6));
      }
    }
  }

  // 3d. Santa's Workshop: 6 conveyor spaces + 6 one-way edges + yellow gift-bin catapult.
  {
    FS08BoardModel Board;
    FString Err;
    if (TestTrue(TEXT("santas-workshop decoded"), LoadTopologyFixtureIntoBoard(TEXT("santas-workshop"), Board, Err))) {
      const FS08BoardMechanics& M = Board.Mechanics;
      TestEqual(TEXT("Santa's Workshop: 6 conveyor spaces"), M.ConveyorTrack.Num(), 6);
      TestEqual(TEXT("Santa's Workshop: 6 one-way drops"), M.OneWayEdges.Num(), 6);
      TestTrue(TEXT("GiftBinSpaces auto-populated from yellow zone"), M.GiftBinSpaces.Num() > 0);
      TestTrue(TEXT("SW16 on conveyor"), M.IsOnConveyor(TEXT("SW16")));
      TestFalse(TEXT("SW01 not on conveyor"), M.IsOnConveyor(TEXT("SW01")));

      TSet<FString> Occupied;
      TestEqual(TEXT("SW16 shifts 1 step to SW24"), M.ComputeConveyorDestination(TEXT("SW16"), Occupied, false),
                FString(TEXT("SW24")));
      TestEqual(TEXT("Large fighter immune to conveyor"), M.ComputeConveyorDestination(TEXT("SW16"), Occupied, true),
                FString(TEXT("SW16")));

      // Catapult from SW34 lands on first empty yellow gift bin; skips occupied bin.
      const FString FirstBin = M.GiftBinSpaces[0];
      TestEqual(TEXT("SW34 catapults to first empty yellow bin"),
                M.ComputeConveyorDestination(TEXT("SW34"), Occupied, false), FirstBin);
      if (M.GiftBinSpaces.Num() >= 2) {
        Occupied.Add(FirstBin);
        TestEqual(TEXT("SW34 skips occupied yellow bin"),
                  M.ComputeConveyorDestination(TEXT("SW34"), Occupied, false), M.GiftBinSpaces[1]);
      }

      // Simultaneous end-of-turn resolution: f1@SW16 + f2@SW24 shift simultaneously while immune Large trex@SW32 stays put.
      TArray<TPair<FString, TPair<FString, bool>>> FightersOnBoard;
      FightersOnBoard.Emplace(FString(TEXT("f1")), TPair<FString, bool>(TEXT("SW16"), false));
      FightersOnBoard.Emplace(FString(TEXT("f2")), TPair<FString, bool>(TEXT("SW24"), false));
      FightersOnBoard.Emplace(FString(TEXT("trex")), TPair<FString, bool>(TEXT("SW32"), true));
      const TArray<FS08ConveyorShiftEntry> Shifts = M.ResolveConveyorTurnEnd(FightersOnBoard);
      TestEqual(TEXT("only the 2 non-Large fighters shifted"), Shifts.Num(), 2);
      const FS08ConveyorShiftEntry* F1Shift =
          Shifts.FindByPredicate([](const FS08ConveyorShiftEntry& E) { return E.FighterId == TEXT("f1"); });
      const FS08ConveyorShiftEntry* F2Shift =
          Shifts.FindByPredicate([](const FS08ConveyorShiftEntry& E) { return E.FighterId == TEXT("f2"); });
      const FS08ConveyorShiftEntry* TrexShift =
          Shifts.FindByPredicate([](const FS08ConveyorShiftEntry& E) { return E.FighterId == TEXT("trex"); });
      TestTrue(TEXT("f2 shifted SW24 -> SW31"), F2Shift && F2Shift->ToSpace == TEXT("SW31"));
      TestTrue(TEXT("f1 moved SW16 -> SW24 as SW24 vacated simultaneously"),
               F1Shift && F1Shift->ToSpace == TEXT("SW24"));
      TestNull(TEXT("Large fighter immune to conveyor turn-end shift"), TrexShift);
    }
  }
  return true;
}

// ---- 4. Group 4: Marvel Battlefield Item Tokens -----------------------------

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FS08BoardMechanicsMarvelItemsTest,
                                 "Unmatched.S08.BoardMechanics.MarvelItemTokens",
                                 EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FS08BoardMechanicsMarvelItemsTest::RunTest(const FString&) {
  using namespace S08BoardMechTest;
  for (const TCHAR* Slug :
       {TEXT("hells-kitchen"), TEXT("helicarrier"), TEXT("navy-pier"), TEXT("sanctum-sanctorum"), TEXT("the-raft")}) {
    FS08BoardModel Board;
    FString Err;
    if (!TestTrue(FString::Printf(TEXT("%s decoded (%s)"), Slug, *Err),
                  LoadTopologyFixtureIntoBoard(Slug, Board, Err))) {
      continue;
    }
    FS08BoardMechanics& M = Board.Mechanics;
    TestEqual(FString::Printf(TEXT("%s: 6 battlefield item token slots"), Slug), M.ItemTokenSlots.Num(), 6);
    if (M.ItemTokenSlots.IsEmpty()) continue;

    const int32 Slot0 = M.ItemTokenSlots[0].SlotIndex;
    const FString Space0 = M.ItemTokenSlots[0].SpaceId;
    TestNotNull(FString::Printf(TEXT("%s: slot 0 available at %s"), Slug, *Space0),
                M.FindAvailableItemAtSpace(Space0));
    FS08ItemTokenSlot Picked;
    TestTrue(FString::Printf(TEXT("%s: pickup slot 0 succeeds"), Slug),
             M.PickupItemAtSpace(Space0, TEXT("daredevil"), &Picked));
    TestEqual(FString::Printf(TEXT("%s: picked slot index matches"), Slug), Picked.SlotIndex, Slot0);
    TestFalse(FString::Printf(TEXT("%s: double pickup refused"), Slug),
              M.PickupItemAtSpace(Space0, TEXT("elektra")));
    TestNull(FString::Printf(TEXT("%s: no available token left at %s"), Slug, *Space0),
             M.FindAvailableItemAtSpace(Space0));
    TestTrue(FString::Printf(TEXT("%s: consume slot 0 succeeds"), Slug), M.ConsumeItemSlot(Slot0));
    TestFalse(FString::Printf(TEXT("%s: double consume refused"), Slug), M.ConsumeItemSlot(Slot0));

    M.ResetItemTokens();
    TestNotNull(FString::Printf(TEXT("%s: reset restores slot 0"), Slug), M.FindAvailableItemAtSpace(Space0));
  }
  return true;
}

// ---- 5. Group 5: Large Fighter 2-Space Footprint ----------------------------

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FS08BoardMechanicsLargeFighterTest,
                                 "Unmatched.S08.BoardMechanics.LargeFighterFootprint",
                                 EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FS08BoardMechanicsLargeFighterTest::RunTest(const FString&) {
  using namespace S08BoardMechTest;
  FS08BoardModel Board;
  FString Err;
  if (!TestTrue(FString::Printf(TEXT("t-rex-paddock decoded (%s)"), *Err),
                LoadTopologyFixtureIntoBoard(TEXT("t-rex-paddock"), Board, Err))) {
    return false;
  }
  const FS08BoardMechanics& M = Board.Mechanics;
  TestTrue(TEXT("T. Rex Paddock has Large fighter rules"), M.bHasLargeFighterRules);
  TestEqual(TEXT("occupies 2 spaces"), M.LargeFighterRules.SpacesOccupied, 2);
  TestEqual(TEXT("melee reach 2"), M.LargeFighterRules.MeleeReachSpaces, 2);
  TestTrue(TEXT("ignores one-way paths"), M.LargeFighterRules.bIgnoresOneWayPaths);
  TestTrue(TEXT("cannot use secret passages"), M.LargeFighterRules.bCannotUseSecretPassages);

  // Pick a connected pair of spaces on T. Rex Paddock and verify footprint helpers.
  const FS08Cell* Root = Board.FindSpace(TEXT("TR01"));
  if (!TestNotNull(TEXT("TR01 exists"), Root)) return false;
  const TArray<FIntPoint> RootNbrs = Board.Neighbours(FIntPoint(Root->X, Root->Y));
  if (!TestTrue(TEXT("TR01 has at least 1 neighbour"), RootNbrs.Num() > 0)) return false;
  const FS08Cell* Second = Board.CellAt(RootNbrs[0].X, RootNbrs[0].Y);
  if (!TestNotNull(TEXT("Second space"), Second)) return false;

  const FS08FighterFootprint Rex(Root->SpaceId, Second->SpaceId);
  TestTrue(TEXT("footprint is 2-space Large"), Rex.IsLarge());
  TestTrue(TEXT("footprint occupies both spaces"),
           Rex.OccupiesSpace(Root->SpaceId) && Rex.OccupiesSpace(Second->SpaceId));

  TSet<FString> EmptyOcc;
  TestTrue(TEXT("CanOccupyPair true for connected unoccupied pair"), M.CanOccupyPair(Board, Root->SpaceId, Second->SpaceId, EmptyOcc));
  TSet<FString> BlockedOcc = {Second->SpaceId};
  TestFalse(TEXT("CanOccupyPair false when second space occupied"), M.CanOccupyPair(Board, Root->SpaceId, Second->SpaceId, BlockedOcc));

  // Find a space adjacent to Second (and distinct from Root) -> adjacent to Rex's footprint & within reach 2!
  const TArray<FIntPoint> SecNbrs = Board.Neighbours(FIntPoint(Second->X, Second->Y));
  FString AdjToSecond;
  FIntPoint AdjPt(-1, -1);
  for (const FIntPoint& Np : SecNbrs) {
    const FS08Cell* Nc = Board.CellAt(Np.X, Np.Y);
    if (Nc && Nc->SpaceId != Root->SpaceId) {
      AdjToSecond = Nc->SpaceId;
      AdjPt = Np;
      break;
    }
  }
  if (TestFalse(TEXT("found neighbour of secondary space"), AdjToSecond.IsEmpty())) {
    TestTrue(TEXT("IsSpaceAdjacentToFootprint true from secondary space"),
             M.IsSpaceAdjacentToFootprint(Board, Rex, AdjToSecond));
    TestTrue(TEXT("IsWithinLargeMeleeReach true at distance 1"),
             M.IsWithinLargeMeleeReach(Board, Rex, AdjToSecond));
    // Distance 2 from Second (not adjacent to Root/Second) still within Large reach-2 melee!
    for (const FIntPoint& FarPt : Board.Neighbours(AdjPt)) {
      const FS08Cell* FarCell = Board.CellAt(FarPt.X, FarPt.Y);
      if (FarCell && !Rex.OccupiesSpace(FarCell->SpaceId) && !M.IsSpaceAdjacentToFootprint(Board, Rex, FarCell->SpaceId)) {
        TestTrue(TEXT("distance-2 space in Large melee reach"),
                 M.IsWithinLargeMeleeReach(Board, Rex, FarCell->SpaceId));
        break;
      }
    }
  }

  // FootprintZones returns union of both spaces' zones.
  const TArray<FString> Zones = M.FootprintZones(Board, Rex);
  for (const FString& Z : Root->Zones) TestTrue(TEXT("root zone included"), Zones.Contains(Z));
  for (const FString& Z : Second->Zones) TestTrue(TEXT("secondary zone included"), Zones.Contains(Z));

  // Enemy Large fighter blocks BOTH occupied spaces during ComputeReachMap.
  FS08BoardFighter EnemyRex;
  EnemyRex.Id = TEXT("trex");
  EnemyRex.OwnerId = TEXT("enemy");
  EnemyRex.Health = 27;
  EnemyRex.X = Root->X;
  EnemyRex.Y = Root->Y;
  EnemyRex.bIsLarge = true;
  EnemyRex.SecondaryX = Second->X;
  EnemyRex.SecondaryY = Second->Y;
  EnemyRex.SecondarySpaceId = Second->SpaceId;
  TestTrue(TEXT("FighterAt finds Large fighter on secondary space"),
           FS08BoardModel::FighterAt({EnemyRex}, Second->X, Second->Y, FString()) != nullptr);
  if (AdjPt.X >= 0) {
    FS08BoardFighter HeroMover;
    HeroMover.Id = TEXT("f1");
    HeroMover.OwnerId = TEXT("hero");
    HeroMover.Health = 14;
    HeroMover.X = AdjPt.X;
    HeroMover.Y = AdjPt.Y;
    const TArray<FS08BoardFighter> Both = {EnemyRex, HeroMover};
    const FS08ReachMap Reach = FS08BoardModel::ComputeReachMap(Board, Both, TEXT("f1"), 2);
    TestFalse(TEXT("enemy Large primary space impassable"), Reach.Reaches(FIntPoint(Root->X, Root->Y)));
    TestFalse(TEXT("enemy Large secondary space impassable"), Reach.Reaches(FIntPoint(Second->X, Second->Y)));
  }
  return true;
}

// ---- 6. Group 6: Tales to Amaze Co-op Boards --------------------------------

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FS08BoardMechanicsTalesToAmazeCoopTest,
                                 "Unmatched.S08.BoardMechanics.TalesToAmazeCoop",
                                 EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FS08BoardMechanicsTalesToAmazeCoopTest::RunTest(const FString&) {
  using namespace S08BoardMechTest;

  // 6a. McMinnville, OR: 8 Alien Fields (1-8), placement/overflow, bordering-space removal.
  {
    FS08BoardModel Board;
    FString Err;
    if (TestTrue(FString::Printf(TEXT("mcminnville-or decoded (%s)"), *Err),
                 LoadTopologyFixtureIntoBoard(TEXT("mcminnville-or"), Board, Err))) {
      FS08BoardMechanics& M = Board.Mechanics;
      TestEqual(TEXT("McMinnville trayPreset T2-LG"), M.TrayPreset, FString(TEXT("T2-LG")));
      TestTrue(TEXT("McMinnville co-op active"), M.bCoopModeActive);
      TestEqual(TEXT("McMinnville: 8 Alien Fields"), M.AlienFields.Num(), 8);
      for (int32 FieldId = 1; FieldId <= 8; ++FieldId) {
        const FS08AlienFieldState* F = M.FindAlienField(FieldId);
        TestNotNull(FString::Printf(TEXT("Alien Field %d present"), FieldId), F);
      }
      const FS08AlienFieldState* F1 = M.FindAlienField(1);
      if (F1 && F1->PerimeterSpaces.Num() > 0) {
        const FString BorderSpace = F1->PerimeterSpaces[0];
        bool bAdvancedThreat = false;
        TestTrue(TEXT("place 10 aliens on Field 1 (max 8 -> +2 threat overflow)"),
                 M.PlaceAlienInField(1, 10, &bAdvancedThreat));
        TestTrue(TEXT("overflow advanced ThreatTrack"), bAdvancedThreat);
        TestEqual(TEXT("Field 1 clamped to 8"), F1->AlienTokens, 8);
        TestEqual(TEXT("ThreatTrack advanced by 2 overflow"), M.ThreatTrack, 2);
        TestFalse(TEXT("non-bordering space cannot remove alien"), M.RemoveAlienFromField(1, TEXT("MC_INVALID"), 1));
        TestTrue(TEXT("bordering space removes 2 aliens"), M.RemoveAlienFromField(1, BorderSpace, 2));
        TestEqual(TEXT("Field 1 reduced to 6"), F1->AlienTokens, 6);
      }
    }
  }

  // 6b. Point Pleasant: 4 Mothman Bridges (1-4), Doom counters, single-discard BOOST + effect, destruction.
  {
    FS08BoardModel Board;
    FString Err;
    if (TestTrue(FString::Printf(TEXT("point-pleasant decoded (%s)"), *Err),
                 LoadTopologyFixtureIntoBoard(TEXT("point-pleasant"), Board, Err))) {
      FS08BoardMechanics& M = Board.Mechanics;
      TestEqual(TEXT("Point Pleasant trayPreset T2-LG"), M.TrayPreset, FString(TEXT("T2-LG")));
      TestTrue(TEXT("Point Pleasant co-op active"), M.bCoopModeActive);
      TestEqual(TEXT("Point Pleasant: 4 Mothman Bridges"), M.Bridges.Num(), 4);
      const FS08BridgeState* B1 = M.FindBridge(1);
      if (TestNotNull(TEXT("Bridge 1 exists"), B1)) {
        const FS08Cell* CellA = Board.FindSpace(B1->SpaceA);
        const FS08Cell* CellB = Board.FindSpace(B1->SpaceB);
        TestFalse(TEXT("Bridge 1 starts intact"), M.IsBridgeDestroyed(1));
        TestTrue(TEXT("Bridge 1 co-op connection intact"), M.IsBridgeConnectionIntact(B1->SpaceA, B1->SpaceB));
        if (CellA && CellB) {
          TestTrue(TEXT("Board.IsAdjacent true across intact Bridge 1"),
                   Board.IsAdjacent(FIntPoint(CellA->X, CellA->Y), FIntPoint(CellB->X, CellB->Y)));
        }

        // Add 5 Doom, then discard a BOOST-3 card with optional bridge effect activation.
        bool bDestroyed = false;
        TestEqual(TEXT("Bridge 1 has 5 Doom"), M.AddDoomToBridge(1, 5, &bDestroyed), 5);
        TestFalse(TEXT("5 Doom does not destroy Bridge 1"), bDestroyed);
        const FS08BridgeDiscardResult Res =
            M.ApplyBridgeDiscard(1, B1->SpaceA, /*CardBoostValue=*/3, /*bActivateBridgeEffect=*/true);
        TestTrue(TEXT("ApplyBridgeDiscard valid"), Res.bValid);
        TestEqual(TEXT("removed 3 Doom"), Res.DoomRemoved, 3);
        TestEqual(TEXT("2 Doom remaining"), Res.RemainingDoom, 2);
        TestTrue(TEXT("bridge effect activated in same discard"), Res.bBridgeEffectActivated);
        TestFalse(TEXT("bridge still intact"), M.IsBridgeDestroyed(1));

        // Push Bridge 1 to MaxDoom (8): destroys bridge & severs co-op link.
        M.AddDoomToBridge(1, 6, &bDestroyed);
        TestTrue(TEXT("adding 6 more Doom destroys Bridge 1"), bDestroyed);
        TestTrue(TEXT("IsBridgeDestroyed(1) true"), M.IsBridgeDestroyed(1));
        TestFalse(TEXT("destroyed bridge no longer connects"), M.IsBridgeConnectionIntact(B1->SpaceA, B1->SpaceB));
        if (CellA && CellB) {
          TestFalse(TEXT("Board.IsAdjacent severed across destroyed Bridge 1"),
                    Board.IsAdjacent(FIntPoint(CellA->X, CellA->Y), FIntPoint(CellB->X, CellB->Y)));
        }
        const FS08BridgeDiscardResult AfterRes = M.ApplyBridgeDiscard(1, B1->SpaceA, 2, true);
        TestFalse(TEXT("cannot discard on destroyed bridge"), AfterRes.bValid);
      }
    }
  }
  return true;
}

// ---- 7. Large Co-op Frame & Tray (SM_MapFrame002_LG + T2-LG) + layoutFrame --

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FS08BoardMechanicsLargeCoopFrameAndTrayTest,
                                 "Unmatched.S08.BoardMechanics.LargeCoopFrameAndTray",
                                 EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FS08BoardMechanicsLargeCoopFrameAndTrayTest::RunTest(const FString&) {
  using namespace S08MapSurfaceSpec;
  using namespace S08Diorama;

  // 7a. Shipped S08ArtBoardProfiles.json resolves large co-op boards to SM_MapFrame002_LG + SM_EnvTray_T2_LG.
  FS08BoardArtData Data;
  TArray<FString> Errors;
  if (TestTrue(TEXT("shipped S08ArtBoardProfiles.json loads cleanly"),
               Data.LoadFile(FS08BoardArtData::DefaultPath(), Errors))) {
    int32 LargeCoopCount = 0;
    for (const FS08BoardArtProfile& B : Data.Boards) {
      if (B.Surface != ES08BoardSurface::MapImage) continue;
      if (B.Id == TEXT("mcminnville-or-authored") || B.Id == TEXT("point-pleasant-authored")) {
        ++LargeCoopCount;
        TestTrue(B.Id + TEXT(": IsLargeCoopBoard()"), B.IsLargeCoopBoard());
        TestEqual(B.Id + TEXT(": EffectiveTrayPreset T2-LG"), B.EffectiveTrayPreset(), FString(TrayPresetT2Lg));
        TestEqual(B.Id + TEXT(": EffectiveFrameAsset SM_MapFrame002_LG"), B.EffectiveFrameAsset(),
                  FString(Frame002LgAssetPath));
        TestEqual(B.Id + TEXT(": EffectiveTrayAsset SM_EnvTray_T2_LG"), B.EffectiveTrayAsset(),
                  FString(TrayT2LgAssetPath));
        const float Apron = T2LgMinApronUU(B.Map.FrameHalfUU(), T2LgDefaultOffsetY);
        TestTrue(B.Id + TEXT(": T2-LG narrowest apron > lip band"), Apron > T2RimUU);
      }
    }
    TestEqual(TEXT("exactly 2 large co-op 1637x1131 profiles"), LargeCoopCount, 2);
  }

  // 7b. Profile JSON parser accepts optional frameAsset / trayAsset / trayPreset / frame-002-lg.
  {
    const FString CustomJson = TEXT(
        "{\"schema\":\"unmatched.s08-art-board-profiles/1\",\"revision\":1,"
        "\"zoneStyles\":{\"a\":{\"stroke\":\"solid\",\"glyph\":\"diamond\",\"color\":\"#102030\"}},"
        "\"fallbackZoneStyle\":{\"stroke\":\"dots5\",\"glyph\":\"bar1\",\"color\":\"#FFFFFF\"},"
        "\"lightProfiles\":{\"L\":{\"directional\":{\"name\":\"key\",\"posUU\":[0,0,600],\"rotation\":[-50,-90,0],"
        "\"intensity\":3,\"castShadows\":true},\"points\":[]}},"
        "\"boards\":[{\"id\":\"lg-test\",\"match\":{\"boardIds\":[\"cidLg\"]},\"surface\":\"map-image\","
        "\"light\":\"L\",\"frameAsset\":\"/Game/EnvKit/MapKitLibrary/Wave34/Frame/SM_MapFrame002_LG\","
        "\"trayAsset\":\"/Game/EnvKit/MapKitLibrary/Wave34/Frame/SM_EnvTray_T2_LG\","
        "\"trayPreset\":\"T2-LG\",\"mapFrame\":{\"kit\":\"frame-002-lg\"},"
        "\"mapImage\":{\"name\":\"McMinnvilleOR\",\"bc\":\"/Game/EnvMaps/McMinnvilleOR/T_McMinnvilleOR_Map_BC_4K\","
        "\"mask\":\"/Game/EnvMaps/McMinnvilleOR/T_McMinnvilleOR_Map_GameMask_4K\","
        "\"sdf\":\"/Game/EnvMaps/Data/McMinnvilleOR/T_McMinnvilleOR_Map_GameSDF_4K\","
        "\"id\":\"/Game/EnvMaps/Data/McMinnvilleOR/T_McMinnvilleOR_Map_SpaceID_4K\","
        "\"materialInstance\":\"/Game/EnvMaps/McMinnvilleOR/MI_McMinnvilleOR_MapBoard\","
        "\"srcSize\":[1637,1131],\"uuPerPx\":0.6666667,\"frameUU\":24},"
        "\"expect\":{\"spaces\":42,\"links\":67,\"zones\":[\"blue\"],\"multizoneCells\":0}}]}");
    FS08BoardArtData Parsed;
    TArray<FString> ParseErrors;
    const bool bParsed = Parsed.ParseJson(CustomJson, ParseErrors);
    TestTrue(FString::Printf(TEXT("explicit T2-LG profile parses (%s)"), *FString::Join(ParseErrors, TEXT(" | "))),
             bParsed);
    if (Parsed.Boards.Num() == 1) {
      TestEqual(TEXT("parsed FrameAsset"), Parsed.Boards[0].FrameAsset, FString(Frame002LgAssetPath));
      TestEqual(TEXT("parsed TrayAsset"), Parsed.Boards[0].TrayAsset, FString(TrayT2LgAssetPath));
      TestEqual(TEXT("parsed TrayPreset"), Parsed.Boards[0].TrayPreset, FString(TrayPresetT2Lg));
      TestEqual(TEXT("parsed MapFrame.Kit"), Parsed.Boards[0].MapFrame.Kit, FString(Frame002LgKit));
    }
  }

  // 7c. Bounds & exclusion validation (+-571.67 x +-403.00 UU) for frame and T2-LG tray.
  {
    FString Reason;
    const FBox ValidFrame(FVector(-571.567, -402.900, -14.0), FVector(571.567, 402.900, 12.0));
    TestTrue(TEXT("SM_MapFrame002_LG bounds inside +-571.67 x +-403.00 exclusion"),
             S08ValidateLargeCoopFrameBounds(ValidFrame, &Reason));
    const FBox OversizedFrame(FVector(-580.0, -410.0, -14.0), FVector(580.0, 410.0, 12.0));
    TestFalse(TEXT("oversized frame rejected"), S08ValidateLargeCoopFrameBounds(OversizedFrame, &Reason));
    const FBox UndersizedFrame(FVector(-500.0, -300.0, -14.0), FVector(500.0, 300.0, 12.0));
    TestFalse(TEXT("undersized frame rejected"), S08ValidateLargeCoopFrameBounds(UndersizedFrame, &Reason));

    const FBox ValidTray(FVector(-880.0, -570.0, -215.7), FVector(880.0, 570.0, -1.29));
    TestTrue(TEXT("SM_EnvTray_T2_LG bounds valid"), ValidateLargeCoopTrayBounds(ValidTray, &Reason));
    const FBox TinyTray(FVector(-500.0, -350.0, -100.0), FVector(500.0, 350.0, -3.0));
    TestFalse(TEXT("undersized tray rejected"), ValidateLargeCoopTrayBounds(TinyTray, &Reason));

    float Mismatch = -1.0f;
    const FTrayFit Fit = FitTrayT2Lg(FVector2D(880.0, 570.0), -50.0f, Mismatch);
    TestTrue(TEXT("FitTrayT2Lg exact match scale 1"),
             FMath::IsNearlyZero(Mismatch, 0.01f) && Fit.Scale.Equals(FVector::OneVector) &&
                 FMath::IsNearlyEqual(Fit.Location.Y, -50.0));
  }

  // 7d. FS08BoardModel::Decode layoutFrame parsing (fixes 1337x742 & 1637x1131 refusal bug).
  {
    const FString BoardWithFrame = TEXT(
        "{\"width\":1,\"height\":1,\"layoutFrame\":{\"srcSize\":[1337,742],\"uuPerPx\":0.6666667,\"spaceRadiusPx\":42},"
        "\"cells\":[[{\"type\":\"normal\",\"spaceId\":\"AZ01\",\"zones\":[\"red\"],\"links\":[],"
        "\"layout\":{\"x\":200,\"y\":200}}]]}");
    FS08BoardModel Model;
    TSharedPtr<FJsonObject> Obj;
    FString Err;
    TestTrue(TEXT("1337x742 board JSON parsed"), FS08Contracts::TryParseJsonObject(BoardWithFrame, Obj, Err));
    TestTrue(TEXT("FS08BoardModel::Decode succeeds"), Model.Decode(MakeShared<FJsonValueObject>(Obj.ToSharedRef())));
    TestTrue(TEXT("LayoutFrame.bSet true"), Model.LayoutFrame.bSet);
    TestTrue(TEXT("LayoutFrame.SrcSize == 1337x742"), Model.LayoutFrame.SrcSize.Equals(FVector2D(1337.0, 742.0), 0.01));

    // Re-decoding without layoutFrame keeps existing LayoutFrame untouched.
    const FString BoardWithoutFrame = TEXT(
        "{\"width\":1,\"height\":1,\"cells\":[[{\"type\":\"normal\",\"spaceId\":\"AZ01\",\"zones\":[\"red\"],"
        "\"links\":[],\"layout\":{\"x\":200,\"y\":200}}]]}");
    TSharedPtr<FJsonObject> Obj2;
    TestTrue(TEXT("frame-less JSON parsed"), FS08Contracts::TryParseJsonObject(BoardWithoutFrame, Obj2, Err));
    TestTrue(TEXT("re-decode succeeds"), Model.Decode(MakeShared<FJsonValueObject>(Obj2.ToSharedRef())));
    TestTrue(TEXT("re-decode preserves previously set 1337x742 frame"),
             Model.LayoutFrame.bSet && Model.LayoutFrame.SrcSize.Equals(FVector2D(1337.0, 742.0), 0.01));
  }

  // 7e. Optional imported-asset validation if SM_MapFrame002_LG / SM_EnvTray_T2_LG are already imported.
  if (FPackageName::DoesPackageExist(FString(Frame002LgAssetPath))) {
    if (UStaticMesh* FrameMesh = LoadObject<UStaticMesh>(nullptr, Frame002LgAssetPath, nullptr, LOAD_NoWarn)) {
      FString Reason;
      TestTrue(FString::Printf(TEXT("imported SM_MapFrame002_LG passes exclusion guard (%s)"), *Reason),
               S08ValidateLargeCoopFrameBounds(FrameMesh->GetBoundingBox(), &Reason));
    }
  } else {
    AddInfo(TEXT("SM_MapFrame002_LG not yet imported into Content — graceful fallback verified"));
  }
  if (FPackageName::DoesPackageExist(FString(T2LgMeshPath))) {
    const FTrayT2Assets Lg = LoadTrayT2Lg();
    if (TestNotNull(TEXT("imported SM_EnvTray_T2_LG loads"), Lg.Mesh)) {
      FString Reason;
      TestTrue(FString::Printf(TEXT("imported SM_EnvTray_T2_LG passes bounds check (%s)"), *Reason),
               ValidateLargeCoopTrayBounds(Lg.Mesh->GetBoundingBox(), &Reason));
    }
  } else {
    AddInfo(TEXT("SM_EnvTray_T2_LG not yet imported into Content — graceful fallback verified"));
  }
  return true;
}

// ---- 8. 29-Board Lobby / Room Catalog Discovery & UI ------------------------

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FS08BoardMechanicsLobbyCatalog29Test,
                                 "Unmatched.S08.BoardMechanics.LobbyCatalog29Boards",
                                 EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FS08BoardMechanicsLobbyCatalog29Test::RunTest(const FString&) {
  using namespace S08BoardMechTest;

  const TArray<UmLobby::FBoardCatalogEntry> Catalog = UmLobby::DiscoverBoardCatalog();
  TestEqual(TEXT("discovers all 29 profiled boards from S08ArtBoardProfiles.json"), Catalog.Num(), 29);
  if (Catalog.Num() < 29) return false;

  // Indices 0..4 stay locked to the 5 Wave-1 board IDs for backward compatibility with existing UI tests.
  for (int32 I = 0; I < UmLobby::BoardCount; ++I) {
    TestEqual(FString::Printf(TEXT("catalog[%d] matches legacy BoardIds[%d]"), I, I), Catalog[I].BoardId,
              FString(UmLobby::BoardIds[I]));
  }

  TMap<FString, FString> All29Names;
  int32 CoopBoards = 0;
  for (int32 I = 0; I < Catalog.Num(); ++I) {
    const UmLobby::FBoardCatalogEntry& E = Catalog[I];
    TestFalse(FString::Printf(TEXT("[%d] BoardId non-empty"), I), E.BoardId.IsEmpty());
    TestFalse(FString::Printf(TEXT("[%d] Key non-empty"), I), E.Key.IsEmpty());
    TestFalse(FString::Printf(TEXT("[%d] DisplayNameEn non-empty"), I), E.DisplayNameEn.IsEmpty());
    TestFalse(FString::Printf(TEXT("[%d] Wave non-empty"), I), E.Wave.IsEmpty());
    TestFalse(FString::Printf(TEXT("[%d] Category non-empty"), I), E.Category.IsEmpty());
    TestTrue(FString::Printf(TEXT("[%d] MaxPlayers is 2 or 4"), I), E.MaxPlayers == 2 || E.MaxPlayers == 4);
    TestFalse(FString::Printf(TEXT("[%d] ThumbTexturePath non-empty"), I), E.ThumbTexturePath.IsEmpty());
    TestTrue(FString::Printf(TEXT("[%d] ShortBaseColorPath follows /Game/EnvMaps/<Map>/T_<Map>_BC"), I),
             E.ShortBaseColorPath.StartsWith(TEXT("/Game/EnvMaps/")) && E.ShortBaseColorPath.EndsWith(TEXT("_BC")));
    TestFalse(FString::Printf(TEXT("[%d] UmBoardChip::ThumbPath non-empty"), I),
              UmBoardChip::ThumbPath(E.BoardId).IsEmpty());
    TestEqual(FString::Printf(TEXT("[%d] BoardIndex round-trip"), I), UmLobby::BoardIndex(E.BoardId), I);
    if (E.bIsCoop) {
      ++CoopBoards;
      TestEqual(E.ProfileId + TEXT(": co-op trayPreset T2-LG"), E.TrayPreset, FString(TEXT("T2-LG")));
      TestTrue(E.ProfileId + TEXT(": co-op badge contains CO-OP"), UmLobby::BoardBadgeText(E).Contains(TEXT("CO-OP")));
    }
    All29Names.Add(E.BoardId, E.DisplayNameEn);
  }
  TestEqual(TEXT("exactly 2 co-op boards (McMinnville + Point Pleasant)"), CoopBoards, 2);

  // Instantiate UUmScreenLobby and verify all 29 boards render & are selectable when unlocked.
  FTestWorld W(TEXT("UmLobby29Boards"));
  if (!TestNotNull(TEXT("world"), W.World)) return false;
  UUmScreenLobby* Lobby = CreateWidget<UUmScreenLobby>(W.World, UUmScreenLobby::StaticClass());
  FString Missing;
  if (!TestTrue(FString::Printf(TEXT("UUmScreenLobby HasAllParts (%s)"), *Missing),
                Lobby && Lobby->HasAllParts(&Missing))) {
    return false;
  }
  Lobby->SetInput(MakeShared<FS09HudPressArbiter>(), UUmScreenLobby::FInput());
  Lobby->ApplyCanvas(FVector2D(1920.0, 1080.0), false, 1.0f);
  Lobby->SetBoardNames(All29Names);
  TestEqual(TEXT("lobby creates 29 board chips"), Lobby->GetBoardChipCount(), 29);
  TestEqual(TEXT("all 29 board chips visible when supplied by catalog"), Lobby->GetVisibleBoardCount(), 29);

  // Select the 29th board (Point Pleasant, index 28) via press event.
  Lobby->SimulatePress(FName(TEXT("screens.lobby.board.28")));
  TestEqual(TEXT("selecting board 28 picks Point Pleasant"), Lobby->GetBoardId(), Catalog[28].BoardId);
  if (UUmBoardChip* Chip28 = Lobby->GetBoardChip(28)) {
    TestTrue(TEXT("Point Pleasant chip marked selected"), Chip28->IsSelected());
    TestTrue(TEXT("Point Pleasant chip displays CO-OP badge"), Chip28->GetBadgeText().Contains(TEXT("CO-OP")));
  }
  return true;
}

// ---- 9. BUG-LIVE-01: One-way conveyor StepOneCell & PickApproachDestination --

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FS08BoardMechanicsOneWayConveyorAutoDriveTest,
                                 "Unmatched.S08.BoardMechanics.OneWayConveyorStepAndApproach",
                                 EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FS08BoardMechanicsOneWayConveyorAutoDriveTest::RunTest(const FString&) {
  using namespace S08BoardMechTest;

  FS08BoardModel Board;
  FString Err;
  if (!TestTrue(FString::Printf(TEXT("santas-workshop decoded (%s)"), *Err),
                LoadTopologyFixtureIntoBoard(TEXT("santas-workshop"), Board, Err))) {
    return false;
  }

  const FS08Cell* Sw27 = Board.FindSpace(TEXT("SW27"));
  const FS08Cell* Sw20 = Board.FindSpace(TEXT("SW20"));
  const FS08Cell* Sw18 = Board.FindSpace(TEXT("SW18"));
  if (!TestNotNull(TEXT("SW27 present"), Sw27) || !TestNotNull(TEXT("SW20 present"), Sw20) ||
      !TestNotNull(TEXT("SW18 present"), Sw18)) {
    return false;
  }

  // Confirm directed edge SW20 -> SW27 (reverse SW27 -> SW20 is forbidden for standard fighters).
  TestTrue(TEXT("SW20 -> SW27 allowed"), Board.Mechanics.CanTraverseDirectedEdge(TEXT("SW20"), TEXT("SW27"), false));
  TestFalse(TEXT("SW27 -> SW20 blocked"), Board.Mechanics.CanTraverseDirectedEdge(TEXT("SW27"), TEXT("SW20"), false));

  FS08BoardFighter Hero;
  Hero.Id = TEXT("f-0-hero");
  Hero.OwnerId = TEXT("p1");
  Hero.Name = TEXT("Tomoe Gozen");
  Hero.bIsHero = true;
  Hero.Health = 14;
  Hero.MaxHealth = 14;
  Hero.Movement = 2;
  Hero.MovementRaw = 2.0;
  Hero.bMovementPresent = true;
  Hero.X = Sw27->X;
  Hero.Y = Sw27->Y;

  FS08BoardFighter Enemy;
  Enemy.Id = TEXT("f-1-hero");
  Enemy.OwnerId = TEXT("p2");
  Enemy.Name = TEXT("King Arthur");
  Enemy.bIsHero = true;
  Enemy.Health = 18;
  Enemy.MaxHealth = 18;
  Enemy.Movement = 2;
  Enemy.MovementRaw = 2.0;
  Enemy.bMovementPresent = true;
  Enemy.X = Sw18->X;
  Enemy.Y = Sw18->Y;

  const TArray<FS08BoardFighter> Fighters = {Hero, Enemy};

  // Build snapshot with an open maneuver draft AND a +3 boost card in hand (which previously made
  // Ui.SetDestination(SW20) return true with Status=NeedBoost and stall the match forever at seq=2).
  FS08Snapshot Snap;
  Snap.SequenceNumber = 2;
  Snap.Phase = TEXT("ACTION_MANEUVER");
  Snap.TurnCount = 1;
  Snap.CurrentTurnPlayerId = TEXT("p1");
  {
    TSharedRef<FJsonObject> Meta = MakeShared<FJsonObject>();
    TSharedRef<FJsonObject> Pending = MakeShared<FJsonObject>();
    Pending->SetStringField(TEXT("id"), TEXT("m-sw-1"));
    Pending->SetStringField(TEXT("playerId"), TEXT("p1"));
    Meta->SetObjectField(TEXT("pendingManeuver"), Pending);
    Snap.Metadata = MakeShared<FJsonValueObject>(Meta);

    TSharedRef<FJsonObject> Card = MakeShared<FJsonObject>();
    Card->SetStringField(TEXT("id"), TEXT("c-boost-3"));
    Card->SetStringField(TEXT("name"), TEXT("Boost Card"));
    Card->SetNumberField(TEXT("boostValue"), 3);
    TArray<TSharedPtr<FJsonValue>> Cards;
    Cards.Add(MakeShared<FJsonValueObject>(Card));
    TSharedRef<FJsonObject> Hand = MakeShared<FJsonObject>();
    Hand->SetArrayField(TEXT("cards"), Cards);
    TSharedRef<FJsonObject> Hands = MakeShared<FJsonObject>();
    Hands->SetObjectField(TEXT("p1"), Hand);
    Snap.HandZones = MakeShared<FJsonValueObject>(Hands);
  }

  FS09CommandUi Ui;
  Ui.ViewerId = TEXT("p1");
  Ui.Mode = ES09CommandMode::ManeuverDraft;

  TestTrue(TEXT("StepOneCell succeeds from SW27 without stalling on SW20"),
           S08GmAutoDrive::StepOneCell(Ui, Snap, Board, Fighters, TEXT("f-0-hero")));
  TestEqual(TEXT("exactly one drafted move"), Ui.Moves.Num(), 1);
  if (Ui.Moves.Num() == 1) {
    const FS09DraftMove& M = Ui.Moves[0];
    const FString DestLabel = Board.CellLabel(M.DestX, M.DestY);
    TestNotEqual(TEXT("StepOneCell never picks incoming one-way neighbour SW20"), DestLabel, FString(TEXT("SW20")));
    TestTrue(TEXT("StepOneCell move is Ok"), M.Status == ES09DraftMoveStatus::Ok);
    TestEqual(TEXT("StepOneCell requires 0 boost"), M.RequiredBoost, 0);
    TestEqual(TEXT("StepOneCell is a single outgoing step"), M.Path.Num(), 1);
  }

  // PickApproachDestination from SW27 toward SW18 must follow directed outgoing links (never stall at SW27).
  FIntPoint ApproachCell(-1, -1);
  int32 FromDist = 0, ToDist = 0, Steps = 0;
  TestTrue(TEXT("PickApproachDestination finds improving directed step from SW27 toward SW18"),
           FS08BoardModel::PickApproachDestination(Board, Fighters, TEXT("f-0-hero"), 2, ApproachCell, FromDist, ToDist,
                                                   Steps));
  TestTrue(TEXT("approach strictly reduces directed distance"), ToDist < FromDist);
  TestNotEqual(TEXT("approach does not pick illegal reverse neighbour SW20"),
               Board.CellLabel(ApproachCell.X, ApproachCell.Y), FString(TEXT("SW20")));
  TArray<FIntPoint> VerifyPath;
  TestTrue(TEXT("approach destination has valid 0-boost directed path"),
           FS08BoardModel::BuildManeuverPath(Board, Fighters, TEXT("f-0-hero"), 2, ApproachCell.X, ApproachCell.Y,
                                             VerifyPath));
  return true;
}

#endif  // WITH_AUTOMATION_TESTS
