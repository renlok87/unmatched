// UE5 Automation tests for Developer / QA Match Lab (UmScreenQaMenu pure model & JSON builders).
#include "Misc/AutomationTest.h"
#include "UmScreenQaMenu.h"
#include "../S08BoardModel.h"
#include "../../S09/S09ManeuverUi.h"
#include "Dom/JsonObject.h"
#include "Dom/JsonValue.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"

IMPLEMENT_SIMPLE_AUTOMATION_TEST(
    FUmScreenQaMenuQueueAndJsonTest,
    "Unmatched.S08.QaMenu.QueueAndConfigSerialization",
    EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FUmScreenQaMenuQueueAndJsonTest::RunTest(const FString& Parameters) {
  TArray<FS08CatalogCardEntry> Catalog;
  auto AddCard = [&](const TCHAR* Id, const TCHAR* Name, const TCHAR* Type) {
    FS08CatalogCardEntry C;
    C.Id = Id;
    C.Name = Name;
    C.CardType = Type;
    C.Count = 2;
    Catalog.Add(C);
  };
  AddCard(TEXT("c-a1"), TEXT("Strike 1"), TEXT("ATTACK"));
  AddCard(TEXT("c-a2"), TEXT("Strike 2"), TEXT("ATTACK"));
  AddCard(TEXT("c-d1"), TEXT("Guard 1"), TEXT("DEFENSE"));
  AddCard(TEXT("c-v1"), TEXT("Feint"), TEXT("VERSATILE"));
  AddCard(TEXT("c-s1"), TEXT("Plot 1"), TEXT("SCHEME"));

  TArray<FString> Queue;
  UmQaMenu::FillQueueAllUnique(Catalog, Queue);
  TestEqual(TEXT("All unique fills all 5 cards"), Queue.Num(), 5);
  TestEqual(TEXT("Interleaved order starts with ATTACK"), Queue[0], FString(TEXT("c-a1")));
  TestEqual(TEXT("Second slot is DEFENSE"), Queue[1], FString(TEXT("c-d1")));
  TestEqual(TEXT("Third slot is VERSATILE"), Queue[2], FString(TEXT("c-v1")));
  TestEqual(TEXT("Fourth slot is SCHEME"), Queue[3], FString(TEXT("c-s1")));

  UmQaMenu::FillQueueSchemesFirst(Catalog, Queue);
  TestEqual(TEXT("Schemes-first puts SCHEME first"), Queue[0], FString(TEXT("c-s1")));

  FUmQaMenuModel Model;
  Model.Boards = UmQaMenu::DefaultRealBoards();
  Model.Policy = EUmQaRefillPolicy::ScriptedQueue;
  Model.bAutoRefillTo5 = true;
  Model.bAdjacentStart = true;
  Model.bBoostHp24 = true;
  Model.HostQueue = {TEXT("c-a1"), TEXT("c-d1")};
  Model.JoinerQueue = {TEXT("c-v1")};

  const FString CfgJson = UmQaMenu::BuildQaConfigJson(Model);
  TSharedPtr<FJsonObject> Parsed;
  const TSharedRef<TJsonReader<>> Reader = TJsonReaderFactory<>::Create(CfgJson);
  TestTrue(TEXT("BuildQaConfigJson produces valid JSON"), FJsonSerializer::Deserialize(Reader, Parsed) && Parsed.IsValid());
  if (Parsed.IsValid()) {
    TestTrue(TEXT("enabled=true"), Parsed->GetBoolField(TEXT("enabled")));
    TestTrue(TEXT("recordTrace=true"), Parsed->GetBoolField(TEXT("recordTrace")));
    const TSharedPtr<FJsonObject> HostObj = Parsed->GetObjectField(TEXT("host"));
    TestEqual(TEXT("host policy is SCRIPTED_REFILL_QUEUE"), HostObj->GetStringField(TEXT("policy")),
              FString(TEXT("SCRIPTED_REFILL_QUEUE")));
    TestEqual(TEXT("host refillQueue has 2 cards"), HostObj->GetArrayField(TEXT("refillQueue")).Num(), 2);
    const TSharedPtr<FJsonObject> PresetObj = Parsed->GetObjectField(TEXT("preset"));
    TestTrue(TEXT("preset adjacentStart=true"), PresetObj->GetBoolField(TEXT("adjacentStart")));
    TestEqual(TEXT("preset boostHeroHpTo=24"), static_cast<int32>(PresetObj->GetNumberField(TEXT("boostHeroHpTo"))), 24);
  }
  return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(
    FUmScreenQaMenuExportModesTest,
    "Unmatched.S08.QaMenu.OneVsAllAndAllVsAllExport",
    EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FUmScreenQaMenuExportModesTest::RunTest(const FString& Parameters) {
  FUmQaMenuModel Model;
  Model.Boards = UmQaMenu::DefaultRealBoards();
  for (int32 I = 0; I < 6; ++I) {
    FS08HeroEntry H;
    H.Id = FString::Printf(TEXT("hero-%d"), I);
    H.Name = FString::Printf(TEXT("Hero %d"), I);
    Model.Heroes.Add(H);
  }
  Model.HostHeroIndex = 0;
  Model.JoinerHeroIndex = 1;
  Model.Policy = EUmQaRefillPolicy::CycleAllUnique;

  int32 Count1vAll = 0;
  Model.MatchMode = EUmQaMatchMode::OneVsAll;
  const FString OneVsAllJson = UmQaMenu::BuildOrchestratorExportJson(Model, &Count1vAll);
  TestEqual(TEXT("1-vs-All over 6 heroes exports 5 matches"), Count1vAll, 5);
  TestTrue(TEXT("1-vs-All JSON non-empty"), OneVsAllJson.Contains(TEXT("CYCLE_ALL_UNIQUE")));

  int32 CountAllVsAll = 0;
  Model.MatchMode = EUmQaMatchMode::AllVsAll;
  const FString AllVsAllJson = UmQaMenu::BuildOrchestratorExportJson(Model, &CountAllVsAll);
  TestEqual(TEXT("All-vs-All over 6 heroes exports 15 unique pairs"), CountAllVsAll, 15);
  TestTrue(TEXT("All-vs-All JSON contains real board id"), AllVsAllJson.Contains(TEXT("c121b47f8d6eb28daccb76d05")));
  return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(
    FUmClosedDoorPlaceZoneTest,
    "Unmatched.S08.QaMenu.ClosedDoorSplitsPlaceZone",
    EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FUmClosedDoorPlaceZoneTest::RunTest(const FString& Parameters) {
  // MBUG-001 regression: closed Heorot door splits a shared zone for PLACE zoneFighterName validation.
  const FString BoardJson = TEXT(R"({
    "width": 2,
    "height": 1,
    "cells": [[
      {"x":0,"y":0,"type":"empty","zones":["Z1"],"spaceId":"H01","layout":{"x":100,"y":100},"links":[{"x":1,"y":0}]},
      {"x":1,"y":0,"type":"empty","zones":["Z1"],"spaceId":"H02","layout":{"x":200,"y":100},"links":[{"x":0,"y":0}]}
    ]],
    "mechanics": {
      "doors": {
        "doorways": [{"id":"D1","edges":[["H01","H02"]],"isClosed":true}],
        "closedDoorways": ["D1"]
      }
    }
  })");
  TSharedPtr<FJsonValue> Val;
  const TSharedRef<TJsonReader<>> Reader = TJsonReaderFactory<>::Create(BoardJson);
  TestTrue(TEXT("Board JSON parses"), FJsonSerializer::Deserialize(Reader, Val) && Val.IsValid());

  FS08BoardModel Board;
  TestTrue(TEXT("Board decodes with closed doorway"), Board.Decode(Val));
  TestEqual(TEXT("ClosedDoorwayIds contains D1"), Board.Mechanics.DoorState.ClosedDoorwayIds.Num(), 1);

  FS08BoardFighter Anchor;
  Anchor.Id = TEXT("f-0-hero");
  Anchor.OwnerId = TEXT("p1");
  Anchor.Name = TEXT("Robin Hood");
  Anchor.X = 0;
  Anchor.Y = 0;
  Anchor.Health = 13;
  Anchor.MaxHealth = 13;

  FS08BoardFighter Outlaw;
  Outlaw.Id = TEXT("f-0-s1");
  Outlaw.OwnerId = TEXT("p1");
  Outlaw.Name = TEXT("Outlaw 1");
  Outlaw.X = 0;
  Outlaw.Y = 0;
  Outlaw.bDefeated = true;

  TArray<FS08BoardFighter> Fighters = {Anchor, Outlaw};
  FS09CommandUi Cmd;
  Cmd.ViewerId = TEXT("p1");
  Cmd.Mode = ES09CommandMode::PendingChoice;
  Cmd.bHasPendingChoice = true;
  Cmd.PendingChoice.Type = TEXT("PLACE");
  Cmd.PendingChoice.PlayerId = TEXT("p1");
  Cmd.PendingChoice.ZoneFighterName = TEXT("Robin Hood");
  Cmd.PendingChoice.bRestoreFullHealth = true;
  Cmd.PendingChoice.FighterIds = {TEXT("f-0-s1")};
  Cmd.PendingFighterId = TEXT("f-0-s1");

  const FS09Reason ClosedWhy = Cmd.PendingCellReason(1, 0, Board, Fighters);
  TestTrue(TEXT("Closed Heorot door rejects H02 (1,0) with why.place.zone"),
           ClosedWhy.IsSet() && ClosedWhy.Key == FName(TEXT("why.place.zone")));

  Board.Mechanics.DoorState.ClosedDoorwayIds.Reset();
  const FS09Reason OpenWhy = Cmd.PendingCellReason(1, 0, Board, Fighters);
  TestFalse(TEXT("Opened Heorot door allows H02 (1,0) in Robin Hood PLACE zone"), OpenWhy.IsSet());

  // MBUG-003 regression: BannerAllowsFighter mirrors backend bannerAllows (multi-word spans & Any).
  TestTrue(TEXT("Any banner allows any fighter"), FS09CommandUi::BannerAllowsFighter(TEXT("Any"), TEXT("Sun Wukong")));
  TestTrue(TEXT("Empty banner allows any fighter"), FS09CommandUi::BannerAllowsFighter(TEXT(""), TEXT("Mr. Hyde")));
  TestTrue(TEXT("Multi-word banner 'Jill Trent' matches 'Dr. Jill Trent'"),
           FS09CommandUi::BannerAllowsFighter(TEXT("Jill Trent"), TEXT("Dr. Jill Trent")));
  TestTrue(TEXT("Plural banner 'Harpies' matches 'Harpy 2'"),
           FS09CommandUi::BannerAllowsFighter(TEXT("Harpies"), TEXT("Harpy 2")));
  TestFalse(TEXT("Sidekick banner 'Actor' rejects 'Shakespeare'"),
            FS09CommandUi::BannerAllowsFighter(TEXT("Actor"), TEXT("Shakespeare")));
  return true;
}
