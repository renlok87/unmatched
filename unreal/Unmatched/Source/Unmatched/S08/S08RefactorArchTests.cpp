// ROAD-01 + AUD-P1-36 Track B architecture & audio regression tests (world-free):
//   Unmatched.S08.RefactorArch.MatchSessionSubsystem     - Stage 1: US08MatchSessionSubsystem reuse, force-recreate, ResetSession, Deinitialize
//   Unmatched.S08.RefactorArch.MatchStateProjections     - Stage 3: FS09MatchState decode, holds, HUD vs Board projections, resets
//   Unmatched.S08.RefactorArch.MatchPresentationReset    - Stage 3: US08MatchPresentationComponent atomic ResetMatchPresentation & deferred damage
//   Unmatched.S08.RefactorArch.AudioDirectorTeardown     - Stage 2 & 3: US08AudioDirectorComponent eviction/teardown + US08BoardInputComponent reset
//   Unmatched.S08.RefactorArch.SelectStingCoverage36     - AUD-P1-36 Track B: 36/36 STG-SELECT-* bank, uasset package, HeroSelectVoiceDelayMs & CharacterKey
#if WITH_AUTOMATION_TESTS

#include "Dom/JsonObject.h"
#include "Dom/JsonValue.h"
#include "Engine/GameInstance.h"
#include "Misc/AutomationTest.h"
#include "Misc/PackageName.h"
#include "UObject/Package.h"
#include "S08AudioBank.h"
#include "S08AudioCues.h"
#include "S08AudioDirectorComponent.h"
#include "S08BoardInputComponent.h"
#include "S08Contracts.h"
#include "S08MatchPresentationComponent.h"
#include "S08MatchSessionSubsystem.h"
#include "S08MixLimiter.h"
#include "../S09/S09MatchState.h"

namespace S08RefactorArchTest {

TSharedPtr<FJsonValue> ParseVal(const FString& Text) {
  TSharedPtr<FJsonValue> Out;
  FString Problem;
  FS08Contracts::TryParseJsonValue(Text, Out, Problem);
  return Out;
}

FS08Snapshot MakeTwoFighterSnapshot(int32 Seq, int32 OppHealth, int32 OppX, int32 OppY) {
  FS08Snapshot Snap;
  Snap.SequenceNumber = Seq;
  Snap.Phase = TEXT("ACTION_MANEUVER");
  Snap.TurnCount = 1;
  Snap.CurrentTurnPlayerId = TEXT("p-1");
  Snap.BoardState = ParseVal(
      TEXT("{\"width\":3,\"height\":2,\"cells\":[[{\"x\":0,\"y\":0,\"type\":\"normal\"},")
      TEXT("{\"x\":1,\"y\":0,\"type\":\"normal\"},{\"x\":2,\"y\":0,\"type\":\"normal\"}],")
      TEXT("[{\"x\":0,\"y\":1,\"type\":\"normal\"},{\"x\":1,\"y\":1,\"type\":\"normal\"},")
      TEXT("{\"x\":2,\"y\":1,\"type\":\"normal\"}]]}"));
  const FString OppPosJson = (OppX >= 0 && OppY >= 0)
                                 ? FString::Printf(TEXT("{\"x\":%d,\"y\":%d}"), OppX, OppY)
                                 : TEXT("null");
  Snap.Fighters = ParseVal(FString::Printf(
      TEXT("[{\"id\":\"f-arthur\",\"ownerId\":\"p-1\",\"name\":\"King Arthur\",\"heroSlug\":\"king-arthur\",")
      TEXT("\"type\":\"HERO\",\"attackType\":\"MELEE\",\"health\":18,\"maxHealth\":18,\"movement\":2,")
      TEXT("\"position\":{\"x\":0,\"y\":0}},")
      TEXT("{\"id\":\"f-medusa\",\"ownerId\":\"p-2\",\"name\":\"Medusa\",\"heroSlug\":\"medusa\",")
      TEXT("\"type\":\"HERO\",\"attackType\":\"RANGED\",\"health\":%d,\"maxHealth\":16,\"movement\":3,")
      TEXT("\"isDefeated\":%s,\"position\":%s}]"),
      OppHealth, OppHealth <= 0 ? TEXT("true") : TEXT("false"), *OppPosJson));
  return Snap;
}

}  // namespace S08RefactorArchTest

IMPLEMENT_SIMPLE_AUTOMATION_TEST(
    FS08RefactorArchMatchSessionSubsystemTest,
    "Unmatched.S08.RefactorArch.MatchSessionSubsystem",
    EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)
bool FS08RefactorArchMatchSessionSubsystemTest::RunTest(const FString&) {
  UGameInstance* GI = NewObject<UGameInstance>(GetTransientPackage());
  US08MatchSessionSubsystem* Sub = NewObject<US08MatchSessionSubsystem>(GI);
  TestFalse(TEXT("initially no active session"), Sub->HasActiveSession());
  TestEqual(TEXT("initial generation is 0"), Sub->GetSessionGeneration(), 0);

  const FString HttpA = TEXT("http://127.0.0.1:3000/graphql");
  const FString WsA = TEXT("ws://127.0.0.1:3000/graphql");
  TSharedPtr<FS08FlowController> S1 = Sub->CreateOrGetSession(HttpA, WsA);
  TestTrue(TEXT("first session created"), S1.IsValid() && Sub->HasActiveSession());
  TestEqual(TEXT("generation incremented to 1"), Sub->GetSessionGeneration(), 1);
  TestEqual(TEXT("configured HTTP URL stored"), Sub->GetHttpUrl(), HttpA);
  TestEqual(TEXT("configured WS URL stored"), Sub->GetWsUrl(), WsA);

  // Calling again with identical endpoints reuses the exact same FS08FlowController instance.
  TSharedPtr<FS08FlowController> S1Reuse = Sub->CreateOrGetSession(HttpA, WsA, false);
  TestTrue(TEXT("same endpoints reuse existing session pointer"), S1Reuse.Get() == S1.Get());
  TestEqual(TEXT("generation unchanged on reuse"), Sub->GetSessionGeneration(), 1);

  // Changing endpoints or passing bForceRecreate allocates a fresh session.
  TSharedPtr<FS08FlowController> S2 = Sub->CreateOrGetSession(HttpA, WsA, /*bForceRecreate=*/true);
  TestTrue(TEXT("force recreate allocates a new session"), S2.IsValid() && S2.Get() != S1.Get());
  TestEqual(TEXT("generation incremented to 2"), Sub->GetSessionGeneration(), 2);

  // Wrap an HTTP callback on S2, release local ref, then Deinitialize -> AliveToken invalidates callback.
  int32 CallbackCount = 0;
  FS08GraphqlClient::FResult Wrapped = S2->WrapHttpCallbackForTest(
      [&CallbackCount](bool, const TArray<FS08GraphQLError>&, TSharedPtr<FJsonObject>, const FString&) {
        ++CallbackCount;
      });
  S1.Reset();
  S1Reuse.Reset();
  S2.Reset();
  Sub->Deinitialize();
  TestFalse(TEXT("Deinitialize clears active session"), Sub->HasActiveSession());
  TestTrue(TEXT("Deinitialize clears configured URL"), Sub->GetHttpUrl().IsEmpty());
  Wrapped(true, {}, nullptr, FString());
  TestEqual(TEXT("callback after Deinitialize is safely dropped"), CallbackCount, 0);
  return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(
    FS08RefactorArchMatchStateProjectionsTest,
    "Unmatched.S08.RefactorArch.MatchStateProjections",
    EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)
bool FS08RefactorArchMatchStateProjectionsTest::RunTest(const FString&) {
  FS09MatchState State;
  const FS08Snapshot Snap1 = S08RefactorArchTest::MakeTwoFighterSnapshot(1, 16, 1, 0);
  State.DecodeFromSnapshot(Snap1);
  TestEqual(TEXT("AppliedCount incremented"), State.AppliedCount, 1);
  TestEqual(TEXT("BoardModel decoded width"), State.BoardModel.Width, 3);
  TestEqual(TEXT("Fighters decoded count"), State.Fighters.Num(), 2);
  TestNotNull(TEXT("FindFighter finds Medusa"), State.FindFighter(TEXT("f-medusa")));
  TestNull(TEXT("FindFighter empty returns null"), State.FindFighter(FString()));

  // Without holds, ActiveHudFighters returns authoritative Fighters directly.
  TestTrue(TEXT("ActiveHudFighters points to Fighters when idle"),
           &State.ActiveHudFighters(false) == &State.Fighters);

  // Capture pre-scheme snapshot in SlotHeldFighters, then decode a real server lethal snapshot
  // (defeated fighter leaves the board: health=0, isDefeated=true, position=null -> X=-1, Y=-1).
  State.SlotHeldFighters = State.Fighters;
  const FS08Snapshot Snap2 = S08RefactorArchTest::MakeTwoFighterSnapshot(2, 0, -1, -1);
  State.DecodeFromSnapshot(Snap2);
  TestEqual(TEXT("AppliedCount = 2"), State.AppliedCount, 2);

  // 1. CombatHold: HP released (bHpHeld=false), alive still held (bAliveHeld=true) ->
  //    HUD view shows HP=0 & off-board, while 3D board view keeps Medusa alive at old cell (1,0) until Fall!
  FS09CombatHold CombatHold;
  CombatHold.FighterId = TEXT("f-medusa");
  CombatHold.HeldHealth = 16;
  CombatHold.HeldX = 1;
  CombatHold.HeldY = 0;
  CombatHold.bHpHeld = false;
  CombatHold.bAliveHeld = true;
  FS09CombatHold EmptyHold;
  TArray<FS08BoardFighter> BoardView;
  State.RebuildProjections(CombatHold, EmptyHold, /*bSlotHoldsEffect=*/false, &BoardView);

  const FS08BoardFighter* HudMedusa = State.FindShownFighter(TEXT("f-medusa"), /*bAnyHoldActive=*/true);
  const FS08BoardFighter* BoardMedusa =
      BoardView.FindByPredicate([](const FS08BoardFighter& F) { return F.Id == TEXT("f-medusa"); });
  TestNotNull(TEXT("HUD projection has Medusa"), HudMedusa);
  TestNotNull(TEXT("Board projection has Medusa"), BoardMedusa);
  if (HudMedusa && BoardMedusa) {
    TestEqual(TEXT("HUD projection shows updated HP=0 once HP hold releases"), HudMedusa->Health, 0);
    TestEqual(TEXT("HUD projection reflects off-board lethal X=-1"), HudMedusa->X, -1);
    TestEqual(TEXT("Board projection holds Medusa HP=16 while alive held"), BoardMedusa->Health, 16);
    TestFalse(TEXT("Board projection keeps Medusa undefeated while alive held"), BoardMedusa->bDefeated);
    TestEqual(TEXT("Board projection holds Medusa X=1"), BoardMedusa->X, 1);
    TestEqual(TEXT("Board projection holds Medusa Y=0"), BoardMedusa->Y, 0);
  }

  // 2. Card-slot hold overlays pre-scheme position (1,0) and HP=16 onto both HUD and board projections
  //    even after a moved/damaged authoritative snapshot (2,1), HP=12 arrives.
  const FS08Snapshot Snap3 = S08RefactorArchTest::MakeTwoFighterSnapshot(3, 12, 2, 1);
  State.DecodeFromSnapshot(Snap3);
  TestEqual(TEXT("AppliedCount = 3"), State.AppliedCount, 3);
  State.RebuildProjections(EmptyHold, EmptyHold, /*bSlotHoldsEffect=*/true, &BoardView);
  HudMedusa = State.FindShownFighter(TEXT("f-medusa"), /*bAnyHoldActive=*/true);
  BoardMedusa = BoardView.FindByPredicate([](const FS08BoardFighter& F) { return F.Id == TEXT("f-medusa"); });
  if (HudMedusa && BoardMedusa) {
    TestEqual(TEXT("Slot hold restores HUD pre-scheme HP=16"), HudMedusa->Health, 16);
    TestEqual(TEXT("Slot hold restores HUD pre-scheme X=1"), HudMedusa->X, 1);
    TestEqual(TEXT("Slot hold restores HUD pre-scheme Y=0"), HudMedusa->Y, 0);
    TestEqual(TEXT("Slot hold restores Board pre-scheme HP=16"), BoardMedusa->Health, 16);
    TestEqual(TEXT("Slot hold restores Board pre-scheme X=1"), BoardMedusa->X, 1);
    TestEqual(TEXT("Slot hold restores Board pre-scheme Y=0"), BoardMedusa->Y, 0);
  }

  State.ResetProjections();
  TestEqual(TEXT("ResetProjections clears ShownFighters"), State.ShownFighters.Num(), 0);
  TestEqual(TEXT("ResetProjections clears SlotHeldFighters"), State.SlotHeldFighters.Num(), 0);
  TestEqual(TEXT("ResetProjections preserves authoritative Fighters"), State.Fighters.Num(), 2);

  State.ResetAll();
  TestEqual(TEXT("ResetAll clears Fighters"), State.Fighters.Num(), 0);
  TestEqual(TEXT("ResetAll resets AppliedCount"), State.AppliedCount, 0);
  return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(
    FS08RefactorArchMatchPresentationResetTest,
    "Unmatched.S08.RefactorArch.MatchPresentationReset",
    EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)
bool FS08RefactorArchMatchPresentationResetTest::RunTest(const FString&) {
  US08MatchPresentationComponent* Pres = NewObject<US08MatchPresentationComponent>(GetTransientPackage());
  TestTrue(TEXT("fresh component starts idle"), Pres->IsPresentationIdle());

  // Configure custom catch-up parameters that must survive ResetMatchPresentation().
  FS09CatchupConfig CustomCfg;
  CustomCfg.MaxQueued = 7;
  CustomCfg.MaxLagMs = 2500;
  Pres->PresentationCatchup.Configure(CustomCfg);

  // Populate every subsystem owned by US08MatchPresentationComponent.
  Pres->LastCombatResult.bValid = true;
  Pres->LastCombatResult.SequenceNumber = 12;
  Pres->bHasPrevApplied = true;
  Pres->CombatStartTargetId = TEXT("f-medusa");
  Pres->CombatStartFighterHealth.Add(TEXT("f-medusa"), 16);
  Pres->BoardAliveById.Add(TEXT("f-medusa"), true);
  Pres->FallSeq = 12;
  Pres->bCombatDamageShownEarly = true;
  Pres->bCombatOutcomeShown = true;
  Pres->CombatEffectHudKey = 42;
  Pres->CombatSkipFrame = 999;

  // Start CombatStage & AbilityStage.
  {
    FS09CombatStageInput In;
    In.Seq = 12;
    In.AttackerId = TEXT("f-arthur");
    In.TargetId = TEXT("f-medusa");
    In.Damage = 4;
    In.HpBefore = 16;
    In.HpAfter = 12;
    TArray<FString> Lines;
    TArray<FS09CombatStageEvent> Events;
    Pres->CombatStage.Start(In, 1000, Pres->CueDispatcher, Lines, Events);
    TestTrue(TEXT("CombatStage active before reset"), Pres->CombatStage.IsActive());
  }
  {
    FS09AbilityStageInput AIn;
    AIn.Seq = 13;
    AIn.FighterId = TEXT("f-medusa");
    AIn.TargetId = TEXT("f-arthur");
    AIn.Damage = 1;
    AIn.HpBefore = 18;
    AIn.HpAfter = 17;
    TArray<FString> Lines;
    TArray<FS09AbilityStageEvent> Events;
    Pres->AbilityStage.Start(AIn, 1100, Pres->CueDispatcher, Lines, Events);
    TestTrue(TEXT("AbilityStage active before reset"), Pres->AbilityStage.IsActive());
  }
  // Card slot & hand lowering & cues & FX queues & deferred damage.
  {
    FS09SlotCard Card;
    Card.OwnerId = TEXT("p-2");
    Card.bOpponent = true;
    Card.Ribbon = ES09SlotRibbon::Scheme;
    Card.Seq = 14;
    Card.Card.Name = TEXT("Gaze of Stone");
    Card.Card.CardType = TEXT("SCHEME");
    TArray<FString> Lines;
    bool bReleased = false;
    Pres->CardSlot.Show(Card, 1200, false, Lines, bReleased);
    Pres->HandLower.Update(ES09BoardPick::Cell, false, 1200.0);
    Pres->SlotHeldCues.Add(FS08Cue());
    Pres->SlotCarryCues.Add(FS08Cue());
    Pres->SlotCarrySeq = 14;
    Pres->bCardSlotHidesChoice = true;
    Pres->bHandPreviewHidden = true;
    Pres->bCardSlotQueueOpen = true;
    Pres->FieldFx.Moves.AddDefaulted();
    Pres->FieldFx.Chevrons.AddDefaulted();
    Pres->FieldFx.DustDone.Add(TEXT("f-arthur|12"));
    Pres->CombatFx.Stars.AddDefaulted();
    Pres->CombatFx.Heals.AddDefaulted();
    Pres->AbilityFx.WasDissolving.Add(TEXT("f-medusa"));
    Pres->DeferredDamage.Add({TEXT("f-medusa"), 2, 12, 5000});
    Pres->DeferredDamage.Add({TEXT("f-arthur"), 1, 13, 1500});
  }
  TestFalse(TEXT("populated component is not idle"), Pres->IsPresentationIdle());
  TestTrue(TEXT("HasAnyFighterHold is true"), Pres->HasAnyFighterHold());

  // Verify TakeDueDeferredDamage and FlushDeferredDamageNow before atomic reset.
  TArray<FS08DeferredDamage> Due;
  Pres->TakeDueDeferredDamage(2000, Due);
  TestEqual(TEXT("1 deferred damage due at t=2000"), Due.Num(), 1);
  TestEqual(TEXT("remaining deferred damage count = 1"), Pres->DeferredDamage.Num(), 1);
  Pres->FlushDeferredDamageNow(2100);
  TestTrue(TEXT("flushed deferred damage due <= 2100"), Pres->DeferredDamage[0].DueMs <= 2100);

  // Atomic ResetMatchPresentation().
  Pres->ResetMatchPresentation();
  TestTrue(TEXT("ResetMatchPresentation leaves component completely idle"), Pres->IsPresentationIdle());
  TestFalse(TEXT("HasAnyFighterHold is false after reset"), Pres->HasAnyFighterHold());
  TestEqual(TEXT("SlotCarrySeq reset to -1"), Pres->SlotCarrySeq, -1);
  TestEqual(TEXT("FallSeq reset to -1"), Pres->FallSeq, -1);
  TestEqual(TEXT("CombatEffectHudKey reset to -1"), Pres->CombatEffectHudKey, -1);
  TestEqual(TEXT("PresentationCatchup MaxQueued preserved"), Pres->PresentationCatchup.GetConfig().MaxQueued, 7);
  TestEqual(TEXT("PresentationCatchup MaxLagMs preserved"), Pres->PresentationCatchup.GetConfig().MaxLagMs, 2500);
  return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(
    FS08RefactorArchAudioDirectorTeardownTest,
    "Unmatched.S08.RefactorArch.AudioDirectorTeardown",
    EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)
bool FS08RefactorArchAudioDirectorTeardownTest::RunTest(const FString&) {
  US08AudioDirectorComponent* Audio = NewObject<US08AudioDirectorComponent>(GetTransientPackage());
  US08MixLimiterPreset* DummyLimiter = NewObject<US08MixLimiterPreset>(Audio);
  Audio->MasterLimiter = DummyLimiter;
  Audio->bAudioMatchStarted = true;
  Audio->AudioMatchGameId = TEXT("g-test");
  Audio->bVoPlaying = true;
  Audio->SubtitleUntilMs = 9999;
  Audio->AudioLastHp.Add(TEXT("f-arthur"), 14);
  Audio->AudioLowHpDone.Add(TEXT("f-medusa"));
  Audio->AudioPlaceSteps.Add(TEXT("f-arthur|5"));
  Audio->AudioPushBySeq.Add(5, {TEXT("f-medusa")});
  Audio->DelaySound(1000, 500, TEXT("CRD-DRAW"), TEXT("SFX"), TEXT("draw"));
  Audio->PendingHits.AddDefaulted();

  // Populate asset cache with both per-match paths (VO / MUS_MAP / Ambience) and persistent UI paths.
  Audio->CueSoundAssets.Add(TEXT("/Game/Audio/VO/Arthur/SW_VO_ARTHUR_ATTACK_01.SW_VO_ARTHUR_ATTACK_01"), nullptr);
  Audio->CueSoundAssets.Add(TEXT("/Game/Audio/Music/MUS_MAP_MARMOREAL_L1.MUS_MAP_MARMOREAL_L1"), nullptr);
  Audio->CueSoundAssets.Add(TEXT("/Game/Audio/Ambience/SW_AMB_MARMOREAL_BED.SW_AMB_MARMOREAL_BED"), nullptr);
  Audio->CueSoundAssets.Add(TEXT("/Game/Audio/UI/SW_UI_SELECT_01.SW_UI_SELECT_01"), nullptr);
  TestEqual(TEXT("4 cached audio paths before eviction"), Audio->CachedAudioAssetCount(), 4);
  TestTrue(TEXT("HasLiveAudioComponents reflects MasterLimiter"), Audio->HasLiveAudioComponents());

  // Leaving a match evicts ONLY per-match VO/MapMusic/Ambience paths while keeping UI sounds cached.
  Audio->StopAmbienceBedsAndEvictPerMatch();
  TestEqual(TEXT("per-match eviction leaves only 1 persistent UI path"), Audio->CachedAudioAssetCount(), 1);
  TestTrue(TEXT("UI sound path retained"),
           Audio->CueSoundAssets.Contains(TEXT("/Game/Audio/UI/SW_UI_SELECT_01.SW_UI_SELECT_01")));

  // Full Shutdown() tears down limiter, all cached assets, queues, and match audio state cleanly.
  Audio->Shutdown(2000);
  TestFalse(TEXT("HasLiveAudioComponents false after Shutdown"), Audio->HasLiveAudioComponents());
  TestFalse(TEXT("HasSubtitleWidget false after Shutdown"), Audio->HasSubtitleWidget());
  TestEqual(TEXT("CueSoundAssets empty after Shutdown"), Audio->CachedAudioAssetCount(), 0);
  TestEqual(TEXT("DelayedSounds empty after Shutdown"), Audio->DelayedSounds.Num(), 0);
  TestEqual(TEXT("PendingHits empty after Shutdown"), Audio->PendingHits.Num(), 0);
  TestFalse(TEXT("bAudioMatchStarted false after Shutdown"), Audio->bAudioMatchStarted);
  TestFalse(TEXT("bVoPlaying false after Shutdown"), Audio->bVoPlaying);
  TestEqual(TEXT("SubtitleUntilMs zero after Shutdown"), Audio->SubtitleUntilMs, static_cast<int64>(0));
  TestEqual(TEXT("AudioLastHp empty after Shutdown"), Audio->AudioLastHp.Num(), 0);
  TestEqual(TEXT("AudioPushBySeq empty after Shutdown"), Audio->AudioPushBySeq.Num(), 0);

  // Verify US08BoardInputComponent camera zoom & match-exit reset as well.
  US08BoardInputComponent* Input = NewObject<US08BoardInputComponent>(GetTransientPackage());
  Input->CameraZoom.Reset(2000.0f, 1800.0f);
  Input->ApplyWheel(+1, ES08InputSource::Os);
  TestTrue(TEXT("wheel in shrinks target zoom distance"), Input->CameraZoom.Target < 2000.0f);
  Input->ApplySpace(ES08InputSource::Os);
  TestTrue(TEXT("Space returns target distance to overview"),
           FMath::IsNearlyEqual(Input->CameraZoom.Target, 2000.0f, 0.5f));
  Input->MoveInput.bBoostPanelOpen = true;
  Input->MoveInput.bExhaustionOpen = true;
  Input->MoveHoverCell = FIntPoint(2, 3);
  Input->MovePlatesKey = 77;
  Input->ResetForMatchExit();
  TestFalse(TEXT("ResetForMatchExit closes boost panel"), Input->MoveInput.bBoostPanelOpen);
  TestFalse(TEXT("ResetForMatchExit closes exhaustion prompt"), Input->MoveInput.bExhaustionOpen);
  TestEqual(TEXT("ResetForMatchExit resets MoveHoverCell"), Input->MoveHoverCell, FIntPoint(-1, -1));
  TestEqual(TEXT("ResetForMatchExit resets MovePlatesKey"), Input->MovePlatesKey, static_cast<uint32>(0));
  return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(
    FS08RefactorArchSelectStingCoverage36Test,
    "Unmatched.S08.RefactorArch.SelectStingCoverage36",
    EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)
bool FS08RefactorArchSelectStingCoverage36Test::RunTest(const FString&) {
  // All 36 playable heroes across S08AudioBankData.inl (6) + S08StageMagicAudioBankData.inl (30).
  static const TCHAR* const All36HeroKeys[] = {
      TEXT("ACHILLES"),      TEXT("ALICE"),          TEXT("ANCIENTLESHEN"),      TEXT("ANGEL"),
      TEXT("ANNIECHRISTMAS"),TEXT("ARTHUR"),         TEXT("BEOWULF"),            TEXT("BIGFOOT"),
      TEXT("BLACKBEARD"),    TEXT("BLOODYMARY"),     TEXT("BRUCELEE"),           TEXT("CHUPACABRA"),
      TEXT("DRACULA"),       TEXT("DRJEKYLL"),       TEXT("DRJILLTRENT"),        TEXT("GOLDENBAT"),
      TEXT("HAMLET"),        TEXT("HARRYHOUDINI"),   TEXT("INVISIBLEMAN"),       TEXT("LITTLERED"),
      TEXT("LOKI"),          TEXT("MEDUSA"),         TEXT("MUHAMMADALI"),        TEXT("NIKOLATESLA"),
      TEXT("ODANOBUNAGA"),   TEXT("PANDORA"),        TEXT("ROBINHOOD"),          TEXT("SHERLOCKHOLMES"),
      TEXT("SINBAD"),        TEXT("SUNWUKONG"),      TEXT("THEGENIE"),           TEXT("TITANIA"),
      TEXT("TOMOEGOZEN"),    TEXT("WAYWARDSISTER"),  TEXT("WILLIAMSHAKESPEARE"), TEXT("YENNENGA"),
  };
  TestEqual(TEXT("roster defines exactly 36 hero keys"), static_cast<int32>(UE_ARRAY_COUNT(All36HeroKeys)), 36);

  TSet<FString> DistinctPaths;
  for (const TCHAR* Key : All36HeroKeys) {
    const FString BankId = FString::Printf(TEXT("STG-SELECT-%s"), Key);
    const TArray<FString>* Variants = S08AudioBank::Find(BankId);
    if (!TestTrue(BankId + TEXT(" present in S08AudioBank"), Variants && Variants->Num() == 1)) continue;
    const FString& SoftPath = (*Variants)[0];
    TestTrue(BankId + TEXT(" under /Game/Audio/Stings/SW_STG_SELECT_"),
             SoftPath.StartsWith(TEXT("/Game/Audio/Stings/SW_STG_SELECT_")));
    TestFalse(BankId + TEXT(" uses a unique SoundWave asset"), DistinctPaths.Contains(SoftPath));
    DistinctPaths.Add(SoftPath);
    const FString Package = FPackageName::ObjectPathToPackageName(SoftPath);
    TestTrue(BankId + TEXT(" package exists on disk"),
             !Package.IsEmpty() && FPackageName::DoesPackageExist(Package));
    TestTrue(FString(Key) + TEXT(" HeroSelectVoiceDelayMs >= 2000 (personal sting gap)"),
             S08AudioCues::HeroSelectVoiceDelayMs(Key) >= 2000);
  }
  TestEqual(TEXT("36/36 distinct STG-SELECT assets verified"), DistinctPaths.Num(), 36);

  // Verify representative display names resolve via CharacterKey to valid STG-SELECT-* entries and queue select VO.
  US08AudioDirectorComponent* Audio = NewObject<US08AudioDirectorComponent>(GetTransientPackage());
  for (const TCHAR* DisplayName : {TEXT("King Arthur"), TEXT("Medusa"), TEXT("Jekyll & Hyde"),
                                   TEXT("Wayward Sister 1"), TEXT("Shakespeare"), TEXT("Ancient Leshen")}) {
    const FString Key = S08AudioBank::CharacterKey(DisplayName);
    const FString BankId = FString::Printf(TEXT("STG-SELECT-%s"), *Key);
    TestNotNull(FString(DisplayName) + TEXT(" maps to STG-SELECT bank entry"), S08AudioBank::Find(BankId));
    Audio->PlayHeroSelectSting(DisplayName, 1000);
    const bool bQueuedSelectVo = Audio->DelayedSounds.ContainsByPredicate(
        [&Key](const FS08DelayedSound& D) { return D.SoundClass == TEXT("VO") && D.BankId == TEXT("SELECT") && D.Tag == Key; });
    TestTrue(FString(DisplayName) + TEXT(" queues delayed VO SELECT line"), bQueuedSelectVo);
  }
  Audio->Shutdown(2000);
  return true;
}

#endif  // WITH_AUTOMATION_TESTS
