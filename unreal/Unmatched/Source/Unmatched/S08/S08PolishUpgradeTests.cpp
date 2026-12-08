// Automation tests for the polish / gameplay / UX upgrades:
//   - FS08GraphqlWs::IsLoopbackUrl (loopback WS proxy bypass detection)
//   - US08BoardInputComponent::EvalCameraShake & AS08BoardActor::EvalKineticImpulseWeight
//   - S08MoveHighlight::ComputeThreatSpaces (melee vs ranged threat range)
//   - UmWorldDamage::BlockSentinel & UmWorldLayer::PlateHeightSu with hero ability text
//   - UUmScreenRoom VS_AI AI hero selector & UUmScreenGameOver stats summary strip
#if WITH_AUTOMATION_TESTS

#include "Misc/AutomationTest.h"
#include "S08BoardActor.h"
#include "S08BoardInputComponent.h"
#include "S08BoardModel.h"
#include "S08GraphqlWs.h"
#include "S08MoveHighlight.h"
#include "UI/UmHeroShowcase.h"
#include "UI/UmScreenGameOver.h"
#include "UI/UmScreenRoom.h"
#include "UI/UmWorldDamage.h"
#include "UI/UmWorldLayer.h"
#include "Components/TextBlock.h"
#include "Engine/Engine.h"
#include "Engine/World.h"

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FS08PolishWsLoopbackTest, "Unmatched.S08.Polish.WsLoopbackUrl",
                                 EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)
bool FS08PolishWsLoopbackTest::RunTest(const FString&) {
  TestTrue(TEXT("127.0.0.1 is loopback"), FS08GraphqlWs::IsLoopbackUrl(TEXT("ws://127.0.0.1:3000/graphql")));
  TestTrue(TEXT("localhost is loopback"), FS08GraphqlWs::IsLoopbackUrl(TEXT("ws://localhost:3000/graphql")));
  TestTrue(TEXT("LOCALHOST uppercase is loopback"), FS08GraphqlWs::IsLoopbackUrl(TEXT("wss://LOCALHOST/graphql")));
  TestTrue(TEXT("[::1] IPv6 is loopback"), FS08GraphqlWs::IsLoopbackUrl(TEXT("ws://[::1]:3000/graphql")));
  TestTrue(TEXT("127.0.1.1 is loopback"), FS08GraphqlWs::IsLoopbackUrl(TEXT("ws://127.0.1.1:8080/ws")));
  TestFalse(TEXT("remote host is not loopback"), FS08GraphqlWs::IsLoopbackUrl(TEXT("wss://api.unmatched.gg/graphql")));
  TestFalse(TEXT("LAN IP is not loopback"), FS08GraphqlWs::IsLoopbackUrl(TEXT("ws://192.168.1.10:3000/graphql")));
  TestFalse(TEXT("spoofed localhost subdomain is not loopback"),
            FS08GraphqlWs::IsLoopbackUrl(TEXT("wss://localhost.evil.com/graphql")));
  return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FS08PolishCameraKineticTest, "Unmatched.S08.Polish.CameraShakeAndKinetic",
                                 EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)
bool FS08PolishCameraKineticTest::RunTest(const FString&) {
  const FVector Start = US08BoardInputComponent::EvalCameraShake(0.0f, 0.30f, 12.0f, FVector2D(1.0f, 0.0f));
  const FVector Mid = US08BoardInputComponent::EvalCameraShake(0.05f, 0.30f, 12.0f, FVector2D(1.0f, 0.0f));
  const FVector Late = US08BoardInputComponent::EvalCameraShake(0.24f, 0.30f, 12.0f, FVector2D(1.0f, 0.0f));
  const FVector End = US08BoardInputComponent::EvalCameraShake(0.30f, 0.30f, 12.0f, FVector2D(1.0f, 0.0f));
  const FVector ZeroAmp = US08BoardInputComponent::EvalCameraShake(0.05f, 0.30f, 0.0f, FVector2D(1.0f, 0.0f));

  TestTrue(TEXT("mid shake is non-zero"), Mid.Size() > 1.0f);
  TestTrue(TEXT("late shake decays below mid"), Late.Size() < Mid.Size());
  TestTrue(TEXT("shake settles strictly to zero at duration"), End.IsZero());
  TestTrue(TEXT("zero amplitude produces zero shake"), ZeroAmp.IsZero());
  (void)Start;

  const float W0 = AS08BoardActor::EvalKineticImpulseWeight(0.0, 260.0);
  const float WPeak = AS08BoardActor::EvalKineticImpulseWeight(57.2, 260.0);
  const float WMid = AS08BoardActor::EvalKineticImpulseWeight(160.0, 260.0);
  const float WEnd = AS08BoardActor::EvalKineticImpulseWeight(260.0, 260.0);
  TestEqual(TEXT("kinetic weight zero at t=0"), W0, 0.0f);
  TestTrue(TEXT("kinetic weight peaks near 1.0"), WPeak > 0.95f && WPeak <= 1.001f);
  TestTrue(TEXT("kinetic weight decays monotonically on return"), WMid > 0.0f && WMid < WPeak);
  TestEqual(TEXT("kinetic weight returns to zero at end"), WEnd, 0.0f);
  return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FS08PolishThreatAndPlateTest, "Unmatched.S08.Polish.ThreatRangeAndPlate",
                                 EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)
bool FS08PolishThreatAndPlateTest::RunTest(const FString&) {
  FS08BoardModel Board;
  Board.Width = 4;
  Board.Height = 2;
  Board.Cells.SetNum(8);
  for (int32 Y = 0; Y < 2; ++Y) {
    for (int32 X = 0; X < 4; ++X) {
      FS08Cell& C = Board.Cells[Y * 4 + X];
      C.X = X;
      C.Y = Y;
      C.Type = ES08CellType::Normal;
      C.Zones = {Y == 0 ? TEXT("red") : TEXT("blue")};
    }
  }

  FS08BoardFighter Melee;
  Melee.Id = TEXT("f-melee");
  Melee.Health = 10;
  Melee.MaxHealth = 10;
  Melee.X = 0;
  Melee.Y = 0;
  Melee.AttackType = TEXT("melee");
  const TArray<FIntPoint> MeleeThreat = S08MoveHighlight::ComputeThreatSpaces(Board, Melee);
  TestEqual(TEXT("corner melee fighter threatens 2 adjacent spaces"), MeleeThreat.Num(), 2);
  TestTrue(TEXT("melee threatens (1,0)"), MeleeThreat.Contains(FIntPoint(1, 0)));
  TestTrue(TEXT("melee threatens (0,1)"), MeleeThreat.Contains(FIntPoint(0, 1)));
  TestFalse(TEXT("melee does not threaten distant same-zone (3,0)"), MeleeThreat.Contains(FIntPoint(3, 0)));

  FS08BoardFighter Ranged = Melee;
  Ranged.Id = TEXT("f-ranged");
  Ranged.AttackType = TEXT("ranged");
  const TArray<FIntPoint> RangedThreat = S08MoveHighlight::ComputeThreatSpaces(Board, Ranged);
  TestEqual(TEXT("ranged threatens adjacent (0,1) + all 3 other zone-1 spaces"), RangedThreat.Num(), 4);
  TestTrue(TEXT("ranged threatens distant same-zone (3,0)"), RangedThreat.Contains(FIntPoint(3, 0)));
  TestFalse(TEXT("ranged does not threaten own space (0,0)"), RangedThreat.Contains(FIntPoint(0, 0)));

  FS08BoardFighter Dead = Ranged;
  Dead.Health = 0;
  TestEqual(TEXT("defeated fighter threatens 0 spaces"), S08MoveHighlight::ComputeThreatSpaces(Board, Dead).Num(), 0);

  // Plate height with and without hero ability text
  TestEqual(TEXT("empty ability preserves exact legacy plate height"),
            UmWorldLayer::PlateHeightSu(false, FText::GetEmpty()), UmWorldLayer::PlateHeightSu(false));
  TestTrue(TEXT("non-empty ability expands plate height cleanly"),
           UmWorldLayer::PlateHeightSu(false, FText::FromString(TEXT("После боя нанесите 1 урон врагу в зоне."))) >
               UmWorldLayer::PlateHeightSu(false) + 20.0f);

  // Block badge text
  const FString BlockTxt = UmWorldDamage::NumberText(UmWorldDamage::BlockSentinel).ToString();
  TestTrue(TEXT("BlockSentinel formats as БЛОК! or BLOCKED!"),
           BlockTxt == TEXT("БЛОК!") || BlockTxt == TEXT("BLOCKED!"));
  return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FS08PolishRoomAiAndStatsTest, "Unmatched.S08.Polish.RoomAiAndGameOverStats",
                                 EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)
bool FS08PolishRoomAiAndStatsTest::RunTest(const FString&) {
  UmShowcase::SetEnabledOverrideForTest(true);
  ON_SCOPE_EXIT { UmShowcase::ResetEnabledOverrideForTest(); };
  UWorld* World = UWorld::CreateWorld(EWorldType::Game, false, FName(TEXT("S08PolishRoomTest")));
  if (!TestNotNull(TEXT("world"), World)) return false;
  GEngine->CreateNewWorldContext(EWorldType::Game).SetCurrentWorld(World);
  ON_SCOPE_EXIT {
    GEngine->DestroyWorldContext(World);
    World->DestroyWorld(false);
  };

  UUmScreenRoom* Room = CreateWidget<UUmScreenRoom>(World, UUmScreenRoom::StaticClass());
  if (TestNotNull(TEXT("room"), Room)) {
    FString PickedAi;
    UUmScreenRoom::FInput In;
    In.OnPickAi = [&](const FString& Id) { PickedAi = Id; };
    Room->SetInput(MakeShared<FS09HudPressArbiter>(), MoveTemp(In));
    Room->ApplyCanvas(FVector2D(1920.0, 1080.0), false, 1.0f);
    FUmRoomModel M;
    M.bVsAi = true;
    M.bHost = true;
    M.OwnHeroId = TEXT("h-arthur");
    M.bOppPresent = true;
    M.bOppHero = true;
    M.bOppReady = true;
    Room->ApplyModel(M);
    TestFalse(TEXT("AI pick mode starts off"), Room->IsPickingAiHero());
    Room->SimulatePress(FName(TEXT("screens.sel.ai.pick")));
    TestTrue(TEXT("AI pick toggle turns on"), Room->IsPickingAiHero());
    TestFalse(TEXT("Board step suppressed while picking AI hero"), Room->IsBoardStep());
    Room->SimulatePress(FName(TEXT("screens.sel.ai.random")));
    TestEqual(TEXT("Random AI button calls OnPickAi(random)"), PickedAi, FString(TEXT("random")));
    TestFalse(TEXT("AI pick mode closes after random roll"), Room->IsPickingAiHero());
  }

  UUmScreenGameOver* Go = CreateWidget<UUmScreenGameOver>(World, UUmScreenGameOver::StaticClass());
  if (TestNotNull(TEXT("gameover"), Go)) {
    Go->ApplyCanvas(FVector2D(1920.0, 1080.0), false, 1.0f);
    FUmGameOverModel GM;
    GM.Outcome = EUmGameOverOutcome::Victory;
    GM.WinnerHero = TEXT("Король Артур");
    GM.Turn = 8;
    GM.StatsSummary = TEXT("Урон: 16  ·  Макс. удар: 5  ·  Бои: 4/5");
    Go->ApplyModel(GM);
    Go->SetViewAlphas(1.0f, 0.0f);
    TestNotNull(TEXT("StatsStrip created"), Go->StatsStrip.Get());
    TestNotNull(TEXT("StatsText created"), Go->StatsText.Get());
    if (Go->StatsText) {
      TestEqual(TEXT("StatsText shows match summary"), Go->StatsText->GetText().ToString(), GM.StatsSummary);
    }
  }
  return true;
}

#endif
