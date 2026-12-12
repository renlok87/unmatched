// AAA Modular Hero & Combat Animation Automation Tests (Unmatched.S08.Modular.*).
// Verifies:
//   1. S08HeroesV2.json "modular" block parsing, validation, and -S08ModularLegacy rollback;
//   2. Spawning AS08FighterActor for Sherlock Holmes, Dr. Jekyll, Sinbad, and The Porter with LeaderPose wearables,
//      real USkeletalMeshSocket props (0.0 cm offset), board scale, and US08ContactAnimNotify ("notify" @ 333 ms);
//   3. Runtime 1-click SetModularSkin() across all 3 skins per hero (visibility toggles + material overrides);
//   4. Full combat & movement animation/FX lifecycle: PlayMove -> Walk -> Idle, Attack -> LungeAttack,
//      Blocked -> DefenseBlock, Damaged -> HitReact + HitTint / FxFlash / Rim CPD propagation to all parts & props,
//      Defeated -> DeathSettle + Ash Dissolve CPD propagation -> hidden.
#if WITH_AUTOMATION_TESTS

#include "S08HeroesV2.h"
#include "S08BoardModel.h"
#include "S08FighterActor.h"
#include "S08MoveAnim.h"
#include "S08UserSettings.h"
#include "../S09/S09DeathStage.h"
#include "UI/UmHeroShowcase.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Components/SpotLightComponent.h"
#include "Fx/S08FigureFxChannels.h"
#include "Engine/Engine.h"
#include "Engine/World.h"
#include "Materials/MaterialInterface.h"
#include "Misc/AutomationTest.h"
#include "Misc/FileHelper.h"
#include "Misc/PackageName.h"
#include "Misc/ScopeExit.h"
#include "Engine/StaticMesh.h"
#include "Fx/S08CueFx.h"
#include "S08IconMotion.h"
#include "Engine/SkinnedAsset.h"
#include "Rendering/SkeletalMeshRenderData.h"
#include "Rendering/SkeletalMeshLODRenderData.h"

namespace S08ModularTest {

bool HasBodyPackage(const S08HeroesV2::FHeroSpec* Spec) {
  return Spec && Spec->HasModular() &&
         FPackageName::DoesPackageExist(FPackageName::ObjectPathToPackageName(Spec->Modular.BodyMeshPath));
}

struct FModularFlagScope {
  explicit FModularFlagScope(bool bOn) { Set(bOn); }
  void Set(bool bOn) { S08HeroesV2::SetModularOverrideForTest(bOn); }
  ~FModularFlagScope() { S08HeroesV2::ResetModularOverrideForTest(); }
};

struct FV2FlagScope {
  explicit FV2FlagScope(bool bOn) { S08HeroesV2::SetFlagOverrideForTest(bOn); }
  ~FV2FlagScope() { S08HeroesV2::ResetFlagOverrideForTest(); }
};

FS08BoardFighter MakeFighter(const TCHAR* Id, const TCHAR* Name, bool bHero, const TCHAR* Slug, int32 X, int32 Y) {
  FS08BoardFighter F;
  F.Id = Id;
  F.OwnerId = TEXT("owner");
  F.Name = Name;
  F.Label = Name;
  F.HeroSlug = Slug;
  F.bIsHero = bHero;
  F.Health = 14;
  F.MaxHealth = 14;
  F.X = X;
  F.Y = Y;
  return F;
}

UWorld* CreateTestWorld(const TCHAR* Name) {
  UWorld* World = UWorld::CreateWorld(EWorldType::Game, false, Name);
  if (World) {
    FWorldContext& Context = GEngine->CreateNewWorldContext(EWorldType::Game);
    Context.SetCurrentWorld(World);
  }
  return World;
}

void DestroyTestWorld(UWorld* World) {
  if (!World) return;
  GEngine->DestroyWorldContext(World);
  World->DestroyWorld(false);
}

}  // namespace S08ModularTest

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FS08ModularRegistryTest,
    "Unmatched.S08.Modular.Registry parses modular specs, skins, clips and honors -S08ModularLegacy",
    EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)
bool FS08ModularRegistryTest::RunTest(const FString&) {
  using namespace S08HeroesV2;
  using namespace S08ModularTest;
  TestEqual("rollback flag name", FString(ModularLegacyFlagName), FString(TEXT("S08ModularLegacy")));
  TestEqual("opt-in flag name", FString(ModularNextLevelFlagName), FString(TEXT("S08ModularNextLevel")));
  TestFalse("opt-in Next Level setting is off by default", US08UserSettings::ResolveNextLevelModels(false, TEXT("")));
  TestTrue("opt-in Next Level setting enables modular when saved true", US08UserSettings::ResolveNextLevelModels(true, TEXT("")));
  TestFalse("rollback -S08ModularLegacy forces off even when saved true",
            US08UserSettings::ResolveNextLevelModels(true, TEXT("-S08ModularLegacy")));
  TestEqual("hero-select showcase keeps Google Flow video for Sinbad",
            UmShowcase::VideoPath(TEXT("Sinbad")), FString(TEXT("Movies/Showcases/Sinbad.mp4")));
  TestEqual("hero-select showcase keeps Google Flow video for Sherlock Holmes",
            UmShowcase::VideoPath(TEXT("SherlockHolmes")), FString(TEXT("Movies/Showcases/SherlockHolmes.mp4")));
  {
    FModularFlagScope Off(false);
    TestFalse("modular override off", ModularEnabled());
  }
  {
    FModularFlagScope On(true);
    TestTrue("modular override on", ModularEnabled());
  }

  const TCHAR* ModularNames[] = {TEXT("Sherlock Holmes"), TEXT("Dr. Jekyll"), TEXT("Sinbad"), TEXT("The Porter")};
  for (const TCHAR* Name : ModularNames) {
    const FHeroSpec* Spec = Find(true, true, Name);
    if (!TestNotNull(FString(Name) + TEXT(" found in registry"), Spec)) continue;
    TestTrue(FString(Name) + TEXT(" has modular config"), Spec->HasModular());
    TestTrue(FString(Name) + TEXT(" has >= 6 wearable parts"), Spec->Modular.Parts.Num() >= 6);
    TestTrue(FString(Name) + TEXT(" has >= 3 socketed props"), Spec->Modular.Props.Num() >= 3);
    TestEqual(FString(Name) + TEXT(" has 3 modular skins"), Spec->Modular.Skins.Num(), 3);
    TestTrue(FString(Name) + TEXT(" defaultSkin exists"), Spec->Modular.FindSkin(Spec->Modular.DefaultSkin) != nullptr);
    for (const EClip C : {EClip::Idle, EClip::Walk, EClip::LungeAttack, EClip::HitReact, EClip::DeathSettle,
                          EClip::DefenseBlock, EClip::Victory}) {
      TestFalse(FString::Printf(TEXT("%s has %s modular clip path"), Name, ClipName(C)),
                ModularClipPath(*Spec, C).IsEmpty());
    }
    const float Scale = ModularScale(*Spec);
    TestTrue(FString::Printf(TEXT("%s modular scale %.3f in [0.35, 0.55]"), Name, Scale), Scale >= 0.35f && Scale <= 0.55f);
  }

  // Animation is dispatched once, between the fallen hero leaving and the results overlay.
  FS09ResultGate Gate;
  FString Line;
  TestFalse("no premature victory", Gate.TakeVictoryCue(1, false));
  Gate.Update(10, 17, true, true, -1, Line, 330);
  TestFalse("the fatal attack is still staged", Gate.TakeVictoryCue(11, true));
  Gate.Update(200, 17, true, false, 400, Line, 330);
  TestFalse("wait for the fallen hero", Gate.TakeVictoryCue(399, false));
  TestTrue("winner can celebrate on gone", Gate.TakeVictoryCue(400, false));
  TestFalse("no repeat on another tick", Gate.TakeVictoryCue(401, false));
  Gate.Reset();
  Gate.Update(20, 2, true, false, -1, Line);
  TestTrue("new match without a death", Gate.TakeVictoryCue(20, false));

  // Verify extended NextClip transitions (Walk, DefenseBlock, Victory) keep DeathSettle immutable.
  TestEqual("MoveStart -> Walk", FString(ClipName(NextClip(EClip::Idle, EEvent::MoveStart).Clip)), FString(TEXT("Walk")));
  TestTrue("Walk loops", ClipLoops(EClip::Walk));
  TestEqual("MoveEnd -> Idle", FString(ClipName(NextClip(EClip::Walk, EEvent::MoveEnd).Clip)), FString(TEXT("Idle")));
  TestEqual("Blocked -> DefenseBlock", FString(ClipName(NextClip(EClip::Idle, EEvent::Blocked).Clip)),
            FString(TEXT("DefenseBlock")));
  TestEqual("DefenseBlock finished -> Idle", FString(ClipName(NextClip(EClip::DefenseBlock, EEvent::ClipFinished).Clip)),
            FString(TEXT("Idle")));
  TestEqual("Victory -> Victory", FString(ClipName(NextClip(EClip::Idle, EEvent::Victory).Clip)), FString(TEXT("Victory")));
  TestEqual("Dead ignores MoveStart", FString(ClipName(NextClip(EClip::DeathSettle, EEvent::MoveStart).Clip)),
            FString(TEXT("DeathSettle")));
  return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FS08ModularActorAndSkinsTest,
    "Unmatched.S08.Modular.Actor spawns all 4 modular heroes with LeaderPose, sockets, Contact notify and 1-click skins",
    EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)
bool FS08ModularActorAndSkinsTest::RunTest(const FString&) {
  using namespace S08HeroesV2;
  using namespace S08ModularTest;
  FV2FlagScope V2On(true);
  FModularFlagScope ModOn(true);

  UWorld* World = CreateTestWorld(TEXT("S08ModularActorWorld"));
  if (!TestNotNull("test world created", World)) return false;

  struct FCase {
    const TCHAR* Id;
    const TCHAR* Name;
    bool bHero;
    const TCHAR* Slug;
    const TCHAR* Skin1;
    const TCHAR* Skin2;
    const TCHAR* Skin3;
    int32 ExpectedParts;
    int32 ExpectedProps;
  };
  const FCase Cases[] = {
      {TEXT("f-sh"), TEXT("Sherlock Holmes"), true, TEXT("sherlock-holmes"),
       TEXT("classic"), TEXT("baskerville_noir"), TEXT("study_221b"), 7, 3},
      {TEXT("f-jk"), TEXT("Dr. Jekyll"), true, TEXT("jekyll-hyde"),
       TEXT("classic"), TEXT("aristocrat"), TEXT("lab_coatless"), 7, 4},
      {TEXT("f-sb"), TEXT("Sinbad"), true, TEXT("sinbad"),
       TEXT("classic"), TEXT("crimson_corsair"), TEXT("deck_sailor"), 7, 3},
      {TEXT("f-pt"), TEXT("The Porter"), false, TEXT("sinbad"),
       TEXT("classic"), TEXT("caravan_merchant"), TEXT("unburdened_dockhand"), 6, 4},
  };

  const FVector Cell(0.0, -50.0, 0.0);
  for (const FCase& C : Cases) {
    AS08FighterActor* Actor = World->SpawnActor<AS08FighterActor>(AS08FighterActor::StaticClass(), Cell, FRotator::ZeroRotator);
    if (!TestNotNull(FString(C.Name) + TEXT(" spawned"), Actor)) continue;

    Actor->SetTeam(ES08TeamSlot::P1, ES08TeamSlot::P1, ES08TeamColorMode::Absolute);
    Actor->ApplyFighter(MakeFighter(C.Id, C.Name, C.bHero, C.Slug, 2, 2), Cell, true, true);

    TestTrue(FString(C.Name) + TEXT(" is HeroV2"), Actor->IsHeroV2());
    const FHeroSpec* Spec = Find(true, true, C.Name, C.Slug);
    // Optional local art packs may be absent in a clean clone. A partial install must still fail this test.
    if (Spec && Spec->HasModular() && !HasBodyPackage(Spec)) {
      TestFalse(FString(C.Name) + TEXT(" absent pack falls back"), Actor->IsModularFigure());
      TestEqual(TEXT("no dangling parts"), Actor->GetModularPartCount(), 0);
      TestEqual(TEXT("no dangling props"), Actor->GetModularPropCount(), 0);
      TestTrue(TEXT("classic Idle available"), Actor->GetHeroClipAssetName(EClip::Idle).StartsWith(TEXT("AM_")));
      Actor->Destroy();
      continue;
    }
    TestTrue(FString(C.Name) + TEXT(" is ModularFigure"), Actor->IsModularFigure());
    TestEqual(FString(C.Name) + TEXT(" wearable parts"), Actor->GetModularPartCount(), C.ExpectedParts);
    TestEqual(FString(C.Name) + TEXT(" socketed props"), Actor->GetModularPropCount(), C.ExpectedProps);
    TestEqual(FString(C.Name) + TEXT(" default skin"), Actor->GetActiveModularSkin(), FString(C.Skin1));

    // Verify LeaderPoseComponent linkage on every wearable & socket attachment on every prop
    USkeletalMeshComponent* Body = Actor->GetArtBodyComponent();
    if (TestNotNull(FString(C.Name) + TEXT(" ArtBody"), Body)) {
      for (USkeletalMeshComponent* Part : Actor->GetModularPartComponents()) {
        TestTrue(FString(C.Name) + TEXT(" part uses LeaderPoseComponent"),
                 Part && Part->LeaderPoseComponent.Get() == Body);
      }
      for (UStaticMeshComponent* Prop : Actor->GetModularPropComponents()) {
        TestTrue(FString(C.Name) + TEXT(" prop attached to real socket"),
                 Prop && Prop->GetAttachParent() == Body && !Prop->GetAttachSocketName().IsNone());
        if (Prop && !Prop->GetAttachSocketName().IsNone()) {
          const FVector SockLoc = Body->GetSocketLocation(Prop->GetAttachSocketName());
          const double ErrUU = FVector::Distance(SockLoc, Prop->GetComponentLocation());
          TestTrue(FString::Printf(TEXT("%s prop socket err %.4f <= 0.1 uu"), C.Name, ErrUU), ErrUU <= 0.1);
        }
      }
    }

    // Verify real US08ContactAnimNotify ("notify" @ 333 ms)
    FString Source;
    const int32 ContactMs = Actor->GetLungeContactMs(Source);
    TestEqual(FString(C.Name) + TEXT(" contact source is notify"), Source, FString(TEXT("notify")));
    TestEqual(FString(C.Name) + TEXT(" contact time is 333 ms"), ContactMs, 333);

    // Verify 1-click runtime skin switching across all 3 skins + rejection of unknown skin
    TestTrue(FString(C.Name) + TEXT(" switch to skin 2"), Actor->SetModularSkin(C.Skin2));
    TestEqual(FString(C.Name) + TEXT(" active skin 2"), Actor->GetActiveModularSkin(), FString(C.Skin2));
    TestTrue(FString(C.Name) + TEXT(" switch to skin 3"), Actor->SetModularSkin(C.Skin3));
    TestEqual(FString(C.Name) + TEXT(" active skin 3"), Actor->GetActiveModularSkin(), FString(C.Skin3));
    TestFalse(FString(C.Name) + TEXT(" unknown skin rejected"), Actor->SetModularSkin(TEXT("nonexistent_skin")));
    TestEqual(FString(C.Name) + TEXT(" active skin unchanged"), Actor->GetActiveModularSkin(), FString(C.Skin3));
    TestTrue(FString(C.Name) + TEXT(" restore skin 1"), Actor->SetModularSkin(C.Skin1));

    // Verify rollback flag (-S08ModularLegacy) switches cleanly back to TabletopMetal
    {
      ModOn.Set(false);
      Actor->ApplyFighter(MakeFighter(C.Id, C.Name, C.bHero, C.Slug, 2, 2), Cell, true, true);
      TestFalse(FString(C.Name) + TEXT(" legacy fallback disables modular"), Actor->IsModularFigure());
      TestEqual(FString(C.Name) + TEXT(" legacy fallback destroys parts"), Actor->GetModularPartCount(), 0);
      TestEqual(FString(C.Name) + TEXT(" legacy fallback destroys props"), Actor->GetModularPropCount(), 0);
    }

    ModOn.Set(true);
    Actor->Destroy();
  }

  DestroyTestWorld(World);
  return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FS08ModularCombatLifecycleTest,
    "Unmatched.S08.Modular.CombatLifecycle drives Walk, LungeAttack, DefenseBlock, HitReact, HitTint, and Ash Dissolve",
    EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)
bool FS08ModularCombatLifecycleTest::RunTest(const FString&) {
  using namespace S08HeroesV2;
  using namespace S08ModularTest;
  FV2FlagScope V2On(true);
  FModularFlagScope ModOn(true);

  UWorld* World = CreateTestWorld(TEXT("S08ModularCombatWorld"));
  if (!TestNotNull("test world created", World)) return false;

  const FVector StartCell(0.0, -50.0, 0.0);
  const FVector DestCell(100.0, -50.0, 0.0);
  AS08FighterActor* Actor = World->SpawnActor<AS08FighterActor>(AS08FighterActor::StaticClass(), StartCell, FRotator::ZeroRotator);
  if (!TestNotNull("actor spawned", Actor)) {
    DestroyTestWorld(World);
    return false;
  }

  Actor->SetTeam(ES08TeamSlot::P1, ES08TeamSlot::P1, ES08TeamColorMode::Absolute);
  // Use the distributed sidekick to exercise every transition even on machines without the local Sherlock pack.
  const bool bSherlock = HasBodyPackage(Find(true, true, TEXT("Sherlock Holmes")));
  FS08BoardFighter F = bSherlock
      ? MakeFighter(TEXT("f-sh-combat"), TEXT("Sherlock Holmes"), true, TEXT("sherlock-holmes"), 2, 2)
      : MakeFighter(TEXT("f-h-combat"), TEXT("Huntsman"), false, TEXT("little-red"), 2, 2);
  Actor->ApplyFighter(F, StartCell, true, true);
  TestTrue("real modular assets available", Actor->IsModularFigure());
  TestEqual("Spawn -> Idle", FString(ClipName(Actor->GetHeroClip())), FString(TEXT("Idle")));

  // 1. Movement -> WalkCycle -> EndMove -> Idle
  FS08MovePlan Plan;
  Plan.Kind = ES08MoveKind::Move;
  Plan.Points = {StartCell, DestCell};
  Plan.StepMs = 300.0;
  Plan.Steps = 1;
  FS08MoveAnimParams Params;
  Actor->PlayMove(Plan, Params, 1000);
  TestTrue("PlayMove active", Actor->IsMoving());
  TestEqual("PlayMove -> Walk", FString(ClipName(Actor->GetHeroClip())), FString(TEXT("Walk")));
  Actor->TickMove(1150);
  TestEqual("Mid-move still Walk", FString(ClipName(Actor->GetHeroClip())), FString(TEXT("Walk")));
  Actor->FinishMove();
  TestEqual("FinishMove -> Idle", FString(ClipName(Actor->GetHeroClip())), FString(TEXT("Idle")));

  // 2. Attack -> LungeAttack -> ClipFinished -> Idle
  Actor->NotifyHeroAnimEvent(EEvent::Attack, 1, 1.0f);
  TestEqual("Attack -> LungeAttack", FString(ClipName(Actor->GetHeroClip())), FString(TEXT("LungeAttack")));
  Actor->NotifyHeroAnimEvent(EEvent::ClipFinished, -1);
  TestEqual("Lunge finished -> Idle", FString(ClipName(Actor->GetHeroClip())), FString(TEXT("Idle")));

  // 3. Blocked -> DefenseBlock -> ClipFinished -> Idle
  Actor->NotifyHeroAnimEvent(EEvent::Blocked, 2, 1.0f);
  TestEqual("Blocked -> DefenseBlock", FString(ClipName(Actor->GetHeroClip())), FString(TEXT("DefenseBlock")));
  Actor->NotifyHeroAnimEvent(EEvent::ClipFinished, -1);
  TestEqual("DefenseBlock finished -> Idle", FString(ClipName(Actor->GetHeroClip())), FString(TEXT("Idle")));

  // 4. Damaged -> HitReact + HitTint + FxChannels
  Actor->NotifyHeroAnimEvent(EEvent::Damaged, 3, 1.0f);
  TestEqual("Damaged -> HitReact", FString(ClipName(Actor->GetHeroClip())), FString(TEXT("HitReact")));
  Actor->PlayHitTint(0.45f);
  TestTrue("HitTint active", Actor->GetHitTintValue() > 0.5f);
  Actor->SetFxBenchChannels(1.0f, 0.8f, 0.35f);
  TestTrue("FxFlash set", FMath::IsNearlyEqual(Actor->GetFxFlashValue(), 1.0f, 1e-3f));
  TestTrue("FxRim set", FMath::IsNearlyEqual(Actor->GetRimIntensity(), 0.8f, 1e-3f));

  // 5. Defeated -> DeathSettle -> Still -> Ash Dissolve -> Hidden (without material swap!)
  FS08BoardFighter Dead = F;
  Dead.Health = 0;
  Dead.X = -1;
  Dead.Y = -1;
  Actor->ApplyFighter(Dead, FVector(-9999.0, -9999.0, 0.0), true, true);
  TestEqual("Defeated -> DeathSettle", FString(ClipName(Actor->GetHeroClip())), FString(TEXT("DeathSettle")));
  TestTrue("Death hold active", Actor->IsInDeathHold() && !Actor->IsHidden());
  FDeathPlan DPlan;
  FString DStyle;
  if (TestTrue("Death plan available", Actor->GetDeathPlan(DPlan, DStyle))) {
    TestEqual("DeathSettle matches clip duration", FMath::RoundToInt(DPlan.SettleSeconds * 1000.0f), bSherlock ? 1000 : 1333);
    TestEqual("Modular death uses native DissolveStyle", DStyle, FString(DissolveStyleName(DissolveStyle())));
    Actor->AdvanceDeathForTest(DPlan.DissolveStartSeconds() + 0.5f * DPlan.DissolveSeconds);
    TestTrue("Dissolving halfway", Actor->IsDissolving() && FMath::IsNearlyEqual(Actor->GetDissolveProgress(), 0.5f, 1e-3f));
    Actor->AdvanceDeathForTest(DPlan.GoneSeconds());
    TestTrue("Gone: hidden after dissolve", Actor->IsHidden() && !Actor->IsInDeathHold());
  }

  Actor->Destroy();
  DestroyTestWorld(World);
  return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FS08ModularHuntsmanTest,
    "Unmatched.S08.Modular.Huntsman plays the complete sidekick lifecycle on the real assets",
    EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)
bool FS08ModularHuntsmanTest::RunTest(const FString&) {
  using namespace S08HeroesV2;
  using namespace S08ModularTest;
  FV2FlagScope V2On(true);
  FModularFlagScope ModOn(true);
  const FHeroSpec* Spec = Find(true, true, TEXT("Huntsman"), TEXT("little-red"));
  if (!TestNotNull(TEXT("Little Red's Huntsman registered"), Spec)) return false;
  TestFalse(TEXT("sidekick"), Spec->bHero);
  TestTrue(TEXT("native local forward points along +Y"), FMath::IsNearlyEqual(Spec->Modular.ForwardYawDeg, 90.0794f, .01f));
  UWorld* World = CreateTestWorld(TEXT("S08HuntsmanWorld"));
  if (!TestNotNull(TEXT("test world"), World)) return false;
  const FVector Cell(0., -50., 0.);
  AS08FighterActor* A = World->SpawnActor<AS08FighterActor>(AS08FighterActor::StaticClass(), Cell, FRotator::ZeroRotator);
  if (!TestNotNull(TEXT("spawn"), A)) {
    DestroyTestWorld(World);
    return false;
  }
  A->SetTeam(ES08TeamSlot::P2, ES08TeamSlot::P2, ES08TeamColorMode::Absolute);
  FS08BoardFighter F = MakeFighter(TEXT("f-1-sk0"), TEXT("Huntsman"), false, TEXT("little-red"), 5, 3);
  A->ApplyFighter(F, Cell, false, true);
  USkeletalMeshComponent* Body = A->GetArtBodyComponent();
  if (!TestNotNull(TEXT("real art"), Body) || !TestTrue(TEXT("loaded modular pack"), A->IsModularFigure())) {
    DestroyTestWorld(World);
    return false;
  }
  TestEqual(TEXT("parts"), A->GetModularPartCount(), 12);
  TestEqual(TEXT("prop"), A->GetModularPropCount(), 1);
  TestTrue(TEXT("click volume matches budget"), FMath::IsNearlyEqual(A->GetFigureHeightUU(), 71.999f, .01f));
  TestEqual(TEXT("first pose"), A->GetHeroClip(), EClip::Idle);
  FS08HeroLightSpec BoardLight;
  BoardLight.bSet = BoardLight.bEnabled = BoardLight.Key.bSet = true;
  BoardLight.Key.Lux = 5.5f;
  const FString BoardSignature = BoardLight.Signature();
  const float UsualCd = S08HeroLight::Place(BoardLight, BoardLight.Key, A->GetFigureHeightUU()).Candelas;
  A->ApplyHeroLight(&BoardLight, 1, true);
  A->ApplyHeroLight(&BoardLight, 1, true);
  TestEqual(TEXT("lighting budget unchanged"), A->GetHeroLightCount(), 1);
  TestEqual(TEXT("board profile untouched"), BoardLight.Signature(), BoardSignature);
  if (const USpotLightComponent* Key = A->GetHeroLight(0)) {
    TestTrue(TEXT("gain applied once on modular body"),
             FMath::IsNearlyEqual(Key->Intensity, UsualCd * Spec->Modular.KeyLightScale, .01f));
    TestTrue(TEXT("key restricted to local figure"), Key->OuterConeAngle < BoardLight.Key.OuterConeDeg &&
             !Key->LightingChannels.bChannel0 && Key->LightingChannels.bChannel1);
  }
  TestFalse(TEXT("pedestal excluded from lighting"), A->GetHeroPedestal()->LightingChannels.bChannel1);
  auto CheckDirection = [&]() {
    const float Angle = Body->GetRelativeRotation().Yaw + 90.0794f;
    TestTrue(TEXT("physical front matches board yaw"), FMath::Abs(FMath::FindDeltaAngleDegrees(Angle, A->GetFigureYawDeg())) < .2f);
  };
  CheckDirection();
  A->ApplyRestFacing(TEXT("test"), false, FVector(0, 380, 620), true, FVector(-500, -50, 0), TEXT("other"));
  A->AdvanceFacingTurn(1.f);
  TestTrue(TEXT("front remains visible from the board camera"),
           FMath::IsNearlyEqual(A->GetFigureYawDeg(), 90.f + Spec->Modular.RestMaxOffDeg, .1f));
  CheckDirection();
  A->ApplyRestFacing(TEXT("test"), false, FVector(0, 380, 620), true, FVector(500, -50, 0), TEXT("other"));
  A->AdvanceFacingTurn(1.f);
  TestTrue(TEXT("rest cap also works on the other side"),
           FMath::IsNearlyEqual(A->GetFigureYawDeg(), 90.f - Spec->Modular.RestMaxOffDeg, .1f));
  CheckDirection();
  FString Source;
  TestEqual(TEXT("frame 7 at 24 fps"), A->GetLungeContactMs(Source), 292);
  TestEqual(TEXT("real notify"), Source, FString(TEXT("notify")));
  for (const auto Clip : {EClip::Idle, EClip::Walk, EClip::LungeAttack, EClip::HitReact, EClip::DefenseBlock,
                          EClip::Victory, EClip::DeathSettle}) {
    TestTrue(ClipName(Clip), A->GetHeroClipAssetName(Clip).StartsWith(TEXT("Anim_Huntsman_")));
  }
  for (const auto& Skin : Spec->Modular.Skins) {
    TestTrue(*Skin.Id, A->SetModularSkin(Skin.Id));
    TestFalse(TEXT("English label"), Skin.LabelEn.IsEmpty());
    TestFalse(TEXT("Russian label"), Skin.LabelRu.IsEmpty());
    A->ApplyFighter(F, Cell, false, true);
    TestEqual(TEXT("wardrobe survives a snapshot"), A->GetActiveModularSkin(), Skin.Id);
    auto Parts = A->GetModularPartComponents();
    if (!TestEqual(TEXT("all parts after change"), Parts.Num(), Spec->Modular.Parts.Num())) continue;
    for (int32 I = 0; I < Parts.Num(); ++I) {
      const FString& Id = Spec->Modular.Parts[I].Id;
      TestTrue(*Id, Parts[I]->LeaderPoseComponent.Get() == Body);
      TestEqual(*Id, Parts[I]->IsVisible(), !Skin.HiddenParts.Contains(Id));
      const TArray<FString>* Slots = Skin.MaterialOverrides.Find(Id);
      if (!TestNotNull(TEXT("material slots"), Slots)) continue;
      TestEqual(*Id, Parts[I]->GetNumMaterials(), Slots->Num());
      for (int32 M = 0; M < Slots->Num(); ++M) {
        const auto* MI = Parts[I]->GetMaterial(M);
        TestTrue(*Id, MI && MI->GetOutermost()->GetName() == (*Slots)[M]);
      }
    }
  }
  TestFalse(TEXT("unknown skin rejected"), A->SetModularSkin(TEXT("unknown")));
  for (auto* Prop : A->GetModularPropComponents()) {
    const FName Socket(TEXT("Socket_HandR_Axe"));
    TestEqual(TEXT("hand"), Prop->GetAttachSocketName(), Socket);
    TestTrue(TEXT("real hand socket"), Body->DoesSocketExist(Socket));
    TestTrue(TEXT("placed on the socket"), Prop->GetComponentLocation().Equals(Body->GetSocketLocation(Socket), .001));
  }
  {
    ModOn.Set(false);
    A->ApplyFighter(F, Cell, false, true);
    TestTrue(TEXT("rollback keeps the actual old figure"), A->IsHeroV2() && !A->IsModularFigure());
    TestEqual(TEXT("no old followers"), A->GetModularPartCount(), 0);
    A->ApplyHeroLight(&BoardLight, 1, true);
    if (const USpotLightComponent* Key = A->GetHeroLight(0)) {
      const float Standard = S08HeroLight::Place(BoardLight, BoardLight.Key, A->GetFigureHeightUU()).Candelas;
      TestTrue(TEXT("classic lighting restored"), FMath::IsNearlyEqual(Key->Intensity, Standard, .01f));
    }
    TestEqual(TEXT("old Idle restored"), A->GetHeroClipAssetName(EClip::Idle), FString(TEXT("AM_Huntsman_Idle")));
    TestTrue(TEXT("no leaked victory on another skeleton"), A->GetHeroClipAssetName(EClip::Victory).IsEmpty());
  }
  ModOn.Set(true);
  A->ApplyFighter(F, Cell, false, true);
  TestTrue(TEXT("reenabled"), A->IsModularFigure());
  TestEqual(TEXT("correct new Idle"), A->GetHeroClipAssetName(EClip::Idle), FString(TEXT("Anim_Huntsman_Idle")));
  FS08MovePlan Plan;
  Plan.Kind = ES08MoveKind::Move;
  Plan.Points = {Cell, Cell + FVector(100., 0., 0.)};
  Plan.StepMs = 300.;
  Plan.Steps = 1;
  A->PlayMove(Plan, FS08MoveAnimParams(), 1000);
  A->TickMove(1150);
  TestEqual(TEXT("walk"), A->GetHeroClip(), EClip::Walk);
  A->FinishMove();
  TestEqual(TEXT("settled"), A->GetHeroClip(), EClip::Idle);
  for (const auto Event : {EEvent::Attack, EEvent::Blocked, EEvent::Damaged, EEvent::Victory}) {
    A->NotifyHeroAnimEvent(Event, 2, 1.f);
    TestEqual(EventName(Event), A->GetHeroClip(), NextClip(EClip::Idle, Event).Clip);
    A->NotifyHeroAnimEvent(EEvent::ClipFinished, 2);
    TestEqual(TEXT("back to Idle"), A->GetHeroClip(), EClip::Idle);
  }
  A->PlayHitTint(.45f);
  auto CheckCPD = [&](int32 Index, float Expected) {
    auto CheckMesh = [&](UPrimitiveComponent* Mesh) {
      const auto& Data = Mesh->GetCustomPrimitiveData().Data;
      TestTrue(*Mesh->GetName(), Data.IsValidIndex(Index) && FMath::IsNearlyEqual(Data[Index], Expected, .002f));
    };
    CheckMesh(Body);
    for (auto* Part : A->GetModularPartComponents()) CheckMesh(Part);
    for (auto* Prop : A->GetModularPropComponents()) CheckMesh(Prop);
  };
  CheckCPD(HitTintCpdIndex, A->GetHitTintValue());
  A->SetFxBenchChannels(.95f, .8f, .35f);
  CheckCPD(S08FigureFx::CueFlashCpdIndex, .95f);
  CheckCPD(S08FigureFx::CueRimCpdIndex, .8f);
  CheckCPD(S08FigureFx::CueRimWidthCpdIndex, .35f);
  auto CheckOverlay = [&](UMeshComponent* Mesh) {
    const auto* Cue = Mesh->GetOverlayMaterial();
    TestTrue(*Mesh->GetName(), Cue && Cue->GetPathName() == S08FigureFx::CueOverlayPath);
    TestTrue(TEXT("body and accessories on lighting channel 1"), Mesh->LightingChannels.bChannel1);
  };
  CheckOverlay(Body);
  for (auto* Part : A->GetModularPartComponents()) CheckOverlay(Part);
  for (auto* Prop : A->GetModularPropComponents()) CheckOverlay(Prop);
  A->SetFxBenchChannels(0.f, 0.f, 0.f);
  CheckCPD(S08FigureFx::CueFlashCpdIndex, 0.f);
  CheckCPD(S08FigureFx::CueRimCpdIndex, 0.f);
  // Teleports use CPD on the existing outfit. A replacement body MIC would leave the clothes behind.
  Plan.Kind = ES08MoveKind::Place;
  Plan.StepMs = 240.;
  Plan.Points = {A->GetActorLocation(), Cell};
  UMaterialInterface* BeforePlace = Body->GetMaterial(0);
  A->PlayMove(Plan, FS08MoveAnimParams(), 2000);
  A->TickMove(2060);
  TestEqual(TEXT("place has no walk"), A->GetHeroClip(), EClip::Idle);
  TestTrue(TEXT("no material swap while fading"), BeforePlace && Body->GetMaterial(0) == BeforePlace);
  CheckCPD(DissolveCpdIndex, .5f);
  A->TickMove(2180);
  CheckCPD(DissolveCpdIndex, .5f);
  A->TickMove(2240);
  TestTrue(TEXT("place landed"), !A->IsMoving() && A->GetActorLocation().Equals(Cell, .01));
  CheckCPD(DissolveCpdIndex, 0.f);
  FS08BoardFighter Dead = F;
  Dead.Health = 0;
  Dead.X = Dead.Y = -1;
  A->ApplyFighter(Dead, Cell, false, true);
  A->NotifyHeroAnimEvent(EEvent::Victory, 3);
  TestEqual(TEXT("death cannot be interrupted by victory"), A->GetHeroClip(), EClip::DeathSettle);
  FDeathPlan Death;
  FString Style;
  if (TestTrue(TEXT("death has a plan"), A->GetDeathPlan(Death, Style))) {
    TestTrue(TEXT("native 32-frame settle"), FMath::IsNearlyEqual(Death.SettleSeconds, 32.f / 24, .001f));
    TestTrue(TEXT("sidekick has no extra delay"), FMath::IsNearlyZero(Death.StillSeconds));
    A->AdvanceDeathForTest(Death.DissolveStartSeconds() + Death.DissolveSeconds * .5f);
    CheckCPD(DissolveCpdIndex, .5f);
    A->AdvanceDeathForTest(Death.GoneSeconds() + .01f);
    TestTrue(TEXT("hidden on schedule"), A->IsHidden());
    A->ApplyFighter(F, Cell, false, true);
    TestTrue(TEXT("restored from a new snapshot"), !A->IsHidden() && A->GetHeroClip() == EClip::Idle);
    CheckCPD(DissolveCpdIndex, 0.f);
  }
  A->Destroy();
  DestroyTestWorld(World);
  return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FS08LittleRedBoardTest, "Unmatched.S08.Modular.LittleRed",
                                 EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)
bool FS08LittleRedBoardTest::RunTest(const FString&) {
  using namespace S08HeroesV2;
  using namespace S08ModularTest;
  FV2FlagScope V2(true);
  FModularFlagScope Modular(true);
  const FHeroSpec* Spec = Find(true, true, TEXT("Little Red"), TEXT("little-red"));
  if (!TestTrue(TEXT("Little Red registered"), Spec && Spec->bHero && HasBodyPackage(Spec))) return false;

  UWorld* World = CreateTestWorld(TEXT("LittleRedTestWorld"));
  if (!TestNotNull(TEXT("test world"), World)) return false;
  ON_SCOPE_EXIT { DestroyTestWorld(World); };
  const FVector Cell(120., -50., 3.);
  AS08FighterActor* A = World->SpawnActor<AS08FighterActor>(AS08FighterActor::StaticClass(), Cell, FRotator::ZeroRotator);
  if (!TestNotNull(TEXT("spawn"), A)) return false;
  A->SetTeam(ES08TeamSlot::P2, ES08TeamSlot::P2, ES08TeamColorMode::Absolute);
  FS08BoardFighter Live = MakeFighter(TEXT("f-1-hero"), TEXT("Little Red"), true, TEXT("little-red"), 3, 5);
  A->ApplyFighter(Live, Cell, false, true);
  USkeletalMeshComponent* Body = A->GetArtBodyComponent();
  if (!TestTrue(TEXT("modular figure loaded"), Body && A->IsModularFigure())) return false;
  TestTrue(TEXT("click capsule height"), FMath::IsNearlyEqual(A->GetFigureHeightUU(), 84.513f, .01f));
  TestTrue(TEXT("click radius bounded"), A->GetClickRadiusUU() >= 14.f && A->GetClickRadiusUU() <= 22.f);
  TestTrue(TEXT("body does not intercept clicks"), Body->GetCollisionEnabled() == ECollisionEnabled::NoCollision);
  TestEqual(TEXT("initial clip"), A->GetHeroClip(), EClip::Idle);
  TestEqual(TEXT("skin count"), Spec->Modular.Skins.Num(), 3);
  const auto Parts = A->GetModularPartComponents();
  const auto Props = A->GetModularPropComponents();
  if (!TestEqual(TEXT("parts"), Parts.Num(), 10) || !TestEqual(TEXT("props"), Props.Num(), 2) ||
      !TestEqual(TEXT("registered parts"), Spec->Modular.Parts.Num(), Parts.Num())) return false;

  USkeletalMeshComponent* Boots = nullptr;
  USkeletalMeshComponent* Apron = nullptr;
  TMap<FString, const UPrimitiveComponent*> Components;
  Components.Add(TEXT("Body"), Body);
  Components.Add(TEXT("Pedestal"), A->GetHeroPedestal());
  for (int32 I = 0; I < Parts.Num(); ++I) {
    const FString& Id = Spec->Modular.Parts[I].Id;
    Components.Add(Id, Parts[I]);
    TestTrue(*Id, Parts[I]->LeaderPoseComponent.Get() == Body && Parts[I]->GetAttachParent() == Body);
    if (Id == TEXT("Boots")) Boots = Parts[I];
    if (Id == TEXT("Apron")) Apron = Parts[I];
  }
  for (const auto& Prop : Spec->Modular.Props) {
    const FName Socket(*Prop.SocketName);
    UStaticMeshComponent* const* Found = Props.FindByPredicate([Socket](auto* P) { return P->GetAttachSocketName() == Socket; });
    if (!TestTrue(*Prop.Id, Found && Body->DoesSocketExist(Socket))) return false;
    TestEqual(*Prop.Id, Body->GetSocketBoneName(Socket), FName(Prop.Id == TEXT("Axe") ? TEXT("hand_r") : TEXT("hand_l")));
    TestTrue(*Prop.Id, (*Found)->GetAttachParent() == Body && (*Found)->GetRelativeScale3D().Equals(FVector::OneVector));
    Components.Add(Prop.Id, *Found);
  }
  for (const FString& Id : {FString(TEXT("wolf_hunter")), FString(TEXT("village_hoodless")), FString(TEXT("classic"))}) {
    const FModularSkinSpec* Skin = Spec->Modular.FindSkin(Id);
    if (!TestTrue(*Id, Skin && A->SetModularSkin(Id))) return false;
    TestTrue(*Id, !Skin->LabelEn.IsEmpty() && !Skin->LabelRu.IsEmpty());
    A->ApplyFighter(Live, Cell, false, true);
    TestEqual(TEXT("skin survives a board snapshot"), A->GetActiveModularSkin(), Id);
    int32 FigureTriangles = 0;
    int32 BaseTriangles = 0;
    for (const auto& Entry : Components) {
      const UPrimitiveComponent* Mesh = Entry.Value;
      const auto* Slots = Skin->MaterialOverrides.Find(Entry.Key);
      if (!TestTrue(*Entry.Key, Mesh && Slots && Slots->Num() == Mesh->GetNumMaterials())) return false;
      TestEqual(*Entry.Key, Mesh->IsVisible(), !Skin->HiddenParts.Contains(Entry.Key) && !Skin->HiddenProps.Contains(Entry.Key));
      TestTrue(*Entry.Key, Mesh->GetCollisionEnabled() == ECollisionEnabled::NoCollision);
      if (Mesh->IsVisible()) {
        int32 Faces = 0;
        if (const auto* Skinned = Cast<USkeletalMeshComponent>(Mesh)) {
          const auto* Data = Skinned->GetSkinnedAsset() ? Skinned->GetSkinnedAsset()->GetResourceForRendering() : nullptr;
          if (!TestTrue(*Entry.Key, Data && Data->LODRenderData.Num() == 1)) return false;
          Faces = Data->LODRenderData[0].GetTotalFaces();
        } else if (const auto* Static = Cast<UStaticMeshComponent>(Mesh)) {
          if (!TestTrue(*Entry.Key, Static->GetStaticMesh() != nullptr)) return false;
          Faces = Static->GetStaticMesh()->GetNumTriangles(0);
        }
        TestTrue(*Entry.Key, Faces > 0);
        AddInfo(FString::Printf(TEXT("LittleRed skin=%s mesh=%s triangles=%d"), *Id, *Entry.Key, Faces));
        if (Entry.Key == TEXT("Pedestal")) BaseTriangles = Faces;
        else FigureTriangles += Faces;
      }
      for (int32 M = 0; M < Slots->Num(); ++M) {
        const UMaterialInterface* Mat = Mesh->GetMaterial(M);
        TestTrue(*Entry.Key, Mat && Mat->GetOutermost()->GetName() == (*Slots)[M]);
      }
    }
    AddInfo(FString::Printf(TEXT("LittleRed skin=%s triangles=%d base=%d"), *Id, FigureTriangles, BaseTriangles));
    TestTrue(TEXT("figure budget with both props"), FigureTriangles > 0 && FigureTriangles <= 750000);
    TestTrue(TEXT("pedestal budget"), BaseTriangles > 0 && BaseTriangles <= 2500);
  }
  TestFalse(TEXT("unknown skin"), A->SetModularSkin(TEXT("no-such-variant")));
  TestEqual(TEXT("intact after invalid request"), A->GetActiveModularSkin(), FString(TEXT("classic")));
  UStaticMeshComponent* Arc = nullptr;
  TArray<UStaticMeshComponent*> StaticMeshes;
  A->GetComponents(StaticMeshes);
  for (UStaticMeshComponent* Component : StaticMeshes) {
    const UStaticMesh* Mesh = Component->GetStaticMesh();
    if (Mesh && Mesh->GetOutermost()->GetName() == TEXT("/Game/Experiments/LittleRedModular/Meshes/SM_LittleRed_Slash")) {
      if (Arc) { AddError(TEXT("Duplicate contact arc")); return false; }
      Arc = Component;
    }
  }
  if (!TestTrue(TEXT("contact graphic is inert at rest"), Arc && !Arc->IsVisible() && Arc->GetAttachParent() == Body &&
                !Arc->GetGenerateOverlapEvents() && Arc->GetCollisionEnabled() == ECollisionEnabled::NoCollision)) return false;
  const bool bShowArc = S08CueFx::FxEnabled() && !S08IconMotion::IsReducedMotion();
  int32 ArcSamples = 0;
  FString Source;
  TestEqual(TEXT("contact at 7/24"), A->GetLungeContactMs(Source), 292);
  TestEqual(TEXT("registered animation notify"), Source, FString(TEXT("notify")));
  if (!TestTrue(TEXT("boot render mesh"), Boots && Boots->GetSkinnedAsset() && Boots->GetSkinWeightBuffer(0))) return false;

  // CPU skin the actual follower, not the uncompressed FBX. Check both sides independently:
  // a minimum over both soles would pass even with one boot floating above the slate.
  const FSkeletalMeshRenderData* Render = Boots->GetSkinnedAsset()->GetResourceForRendering();
  if (!TestTrue(TEXT("single boot LOD"), Render && Render->LODRenderData.Num() == 1)) return false;
  const auto& Lod = Render->LODRenderData[0];
  const auto& Ref = Lod.StaticVertexBuffers.PositionVertexBuffer;
  TArray<FMatrix44f> Matrices;
  TArray<FVector3f> Points;
  // Both pieces share one mesh. Body-vs-garment overlap checks cannot catch
  // a ribbon disappearing through the apron when the front leg bends.
  if (!TestTrue(TEXT("apron render mesh"), Apron && Apron->GetSkinnedAsset() && Apron->GetSkinWeightBuffer(0))) return false;
  const auto& ClothLod = Apron->GetSkinnedAsset()->GetResourceForRendering()->LODRenderData[0];
  TArray<uint32> ClothIndices;
  ClothLod.MultiSizeIndexContainer.GetIndexBuffer(ClothIndices);
  TArray<uint32> Panel, Ribbon;
  for (const auto& Section : ClothLod.RenderSections) {
    if (Section.MaterialIndex != 0 && Section.MaterialIndex != 3) continue;
    const uint32 End = Section.BaseIndex + 3 * Section.NumTriangles;
    if (!TestTrue(TEXT("apron index range"), End <= static_cast<uint32>(ClothIndices.Num()))) return false;
    for (uint32 I = Section.BaseIndex; I < End; I += 3) {
      (Section.MaterialIndex == 0 ? Panel : Ribbon).Add(I);
    }
  }
  if (!TestTrue(TEXT("apron panel and bow topology"), Panel.Num() > 500 && Ribbon.Num() > 500)) return false;
  TArray<FBox3f> RibbonBoxes;
  TArray<FVector3f> ClothPoints;
  RibbonBoxes.SetNumUninitialized(Ribbon.Num());
  auto TriBounds = [&](uint32 I) {
    const FVector3f& V = ClothPoints[ClothIndices[I]];
    FBox3f Box(V, V);
    Box += ClothPoints[ClothIndices[I + 1]];
    Box += ClothPoints[ClothIndices[I + 2]];
    return Box;
  };
  auto Crosses = [&](uint32 EdgeTri, uint32 FaceTri) {
    const FVector P(ClothPoints[ClothIndices[FaceTri]]);
    const FVector Q(ClothPoints[ClothIndices[FaceTri + 1]]);
    const FVector R(ClothPoints[ClothIndices[FaceTri + 2]]);
    FVector Hit, Normal;
    for (uint32 I = 0; I < 3; ++I) {
      const FVector V(ClothPoints[ClothIndices[EdgeTri + I]]);
      const FVector W(ClothPoints[ClothIndices[EdgeTri + (I + 1) % 3]]);
      if (FMath::SegmentTriangleIntersection(V, W, P, Q, R, Hit, Normal)) return true;
    }
    return false;
  };
  int32 ClothSamples = 0;
  auto ApronClear = [&]() {
    Apron->GetCurrentRefToLocalMatrices(Matrices, 0);
    USkinnedMeshComponent::ComputeSkinnedPositions(Apron, ClothPoints, Matrices, ClothLod, *Apron->GetSkinWeightBuffer(0));
    if (ClothPoints.Num() != static_cast<int32>(ClothLod.GetNumVertices()) ||
        ClothPoints.ContainsByPredicate([](const FVector3f& V) { return V.ContainsNaN(); })) return false;
    FBox3f BowBounds(ForceInit);
    for (int32 I = 0; I < Ribbon.Num(); ++I) {
      RibbonBoxes[I] = TriBounds(Ribbon[I]);
      BowBounds += RibbonBoxes[I];
    }
    for (uint32 P : Panel) {
      const FBox3f Box = TriBounds(P);
      if (!Box.Intersect(BowBounds)) continue;
      for (int32 I = 0; I < Ribbon.Num(); ++I) {
        if (Box.Intersect(RibbonBoxes[I]) && (Crosses(P, Ribbon[I]) || Crosses(Ribbon[I], P))) return false;
      }
    }
    ++ClothSamples;
    return true;
  };
  // A clean walk cycle in component space can still cut through the slate on the board.
  // Exercise the live board transform, a turn, snapshot replay, skip and a PLACE transfer.
  const auto* Slate = A->GetHeroPedestal();
  const FVector From = Cell - FVector(100, 100, 0), Via = Cell - FVector(0, 100, 0);
  FS08MovePlan Walk;
  Walk.FighterId = Live.Id;
  Walk.Points = {From, Via, Cell};
  Walk.Steps = 2;
  Walk.StepMs = 280.;
  Walk.Kind = ES08MoveKind::Move;
  Walk.StartRestYawDeg = FS08MoveAnim::RestYawDeg(From);
  Walk.EndRestYawDeg = FS08MoveAnim::RestYawDeg(Cell);
  const FS08MoveAnimParams MoveParams;
  A->PlayMove(Walk, MoveParams, 1000);
  if (!TestTrue(TEXT("board walk"), Slate && A->IsMoving() && A->GetHeroClip() == EClip::Walk)) return false;
  float TravelLow = MAX_flt, TravelHigh = -MAX_flt;
  int32 TravelSamples = 0;
  for (int32 Ms = 0; Ms < 560; Ms += 5) {
    A->TickMove(1000 + Ms);
    if (Ms == 140) A->ApplyFighter(Live, Cell, false, true);
    TestTrue(TEXT("logical click location stays at the destination"),
             FVector2D(A->GetClickVolumeLocation()).Equals(FVector2D(Cell), .01));
    if (!TestTrue(TEXT("walk remains active"), A->GetHeroClip() == EClip::Walk)) return false;
    Body->SetPosition(Ms * .001f, false);
    Body->TickAnimation(0.f, false);
    Body->RefreshBoneTransforms();
    Body->UpdateComponentToWorld();
    Boots->UpdateComponentToWorld();
    const FTransform BootToSlate = Boots->GetComponentTransform().GetRelativeTransform(Slate->GetComponentTransform());
    Boots->GetCurrentRefToLocalMatrices(Matrices, 0);
    USkinnedMeshComponent::ComputeSkinnedPositions(Boots, Points, Matrices, Lod, *Boots->GetSkinWeightBuffer(0));
    float Low[] = {MAX_flt, MAX_flt};
    for (int32 I = 0; I < Points.Num(); ++I) {
      if (Points[I].Z > 35.f) continue;
      const int32 Side = Ref.VertexPosition(I).Y > 0.f;
      const double Z = BootToSlate.TransformPosition(FVector(Points[I])).Z;
      Low[Side] = FMath::Min(Low[Side], static_cast<float>(Z));
    }
    TravelLow = FMath::Min3(TravelLow, Low[0], Low[1]);
    TravelHigh = FMath::Max3(TravelHigh, Low[0], Low[1]);
    ++TravelSamples;
  }
  AddInfo(FString::Printf(TEXT("LittleRed travel samples=%d min_mm=%.5f max_mm=%.5f"),
                          TravelSamples, (TravelLow - 21.f) * 10, (TravelHigh - 21.f) * 10));
  TestTrue(TEXT("both soles stay on the moving slate"), TravelLow >= 20.99f && TravelHigh <= 21.01f);
  TestTrue(TEXT("skip lands on cell"), A->FinishMove() && A->GetActorLocation().Equals(Cell, .01));
  TestTrue(TEXT("walk returns to idle"), !A->IsMoving() && A->GetHeroClip() == EClip::Idle);
  FS08MovePlan Place = Walk;
  Place.Points = {From, Cell};
  Place.Kind = ES08MoveKind::Place;
  Place.StepMs = 240.;
  Place.Steps = 1;
  A->PlayMove(Place, MoveParams, 2000);
  for (const int32 Ms : {60, 180, 240}) {
    A->TickMove(2000 + Ms);
    TestTrue(TEXT("PLACE uses the correct cell"), A->GetActorLocation().Equals(Ms == 60 ? From : Cell, .01));
    for (const auto& Entry : Components) {
      const auto& Data = Entry.Value->GetCustomPrimitiveData().Data;
      TestTrue(*Entry.Key, Data.IsValidIndex(DissolveStyleCpdIndex) &&
               FMath::IsNearlyEqual(Data[DissolveCpdIndex], Ms == 240 ? 0.f : .5f, .002f) &&
               Data[DissolveStyleCpdIndex] == static_cast<float>(EDissolveStyle::Fade));
    }
  }
  TestTrue(TEXT("PLACE leaves no arc, tilt or pending transfer"), !A->IsMoving() &&
           FMath::IsNearlyZero(A->GetFigureLeanDeg()) && !Arc->IsVisible());
  int32 Samples = 0;
  for (const auto Clip : {EClip::Idle, EClip::Walk, EClip::LungeAttack, EClip::HitReact,
                          EClip::DefenseBlock, EClip::DeathSettle, EClip::Victory}) {
    double At, Length, Root;
    FBenchClipPoseSpec Pose;
    Pose.Clip = Clip;
    if (!TestTrue(ClipName(Clip), A->BenchHoldClipPose(Pose, At, Length, Root))) return false;
    const int32 Steps = FMath::RoundToInt(Length * 96.);
    float Worst = 0.f, Radius = 0.f;
    double SocketDrift = 0.;
    for (int32 J = 0; J <= Steps; ++J) {
      Body->SetPosition(J / 96.f, false);
      Body->TickAnimation(0.f, false);
      Body->RefreshBoneTransforms();
      Body->UpdateComponentToWorld();
      const bool bArcWindow = bShowArc && Clip == EClip::LungeAttack && J > 16 && J < 40;
      if (Arc->IsVisible() != bArcWindow) {
        AddError(FString::Printf(TEXT("Unexpected contact graphic at %s quarter-frame %d"), ClipName(Clip), J));
        return false;
      }
      if (bArcWindow) {
        ++ArcSamples;
        const FTransform Socket = Body->GetSocketTransform(TEXT("Socket_HandR_Axe"), RTS_Component);
        const FVector Center = Socket.TransformPositionNoScale(FVector(0, 0, 21)) + FVector(-9, 4, 1);
        TestTrue(TEXT("arc follows animated hand"), Arc->GetRelativeLocation().Equals(Center, .001));
        TestEqual(TEXT("peak only at contact"), Arc->GetRelativeScale3D().Equals(FVector::OneVector, .0001), J == 28);
      }
      for (auto* Prop : Props) {
        Prop->UpdateComponentToWorld();
        SocketDrift = FMath::Max(SocketDrift, FVector::Dist(Prop->GetComponentLocation(),
                                                             Body->GetSocketLocation(Prop->GetAttachSocketName())));
      }
      Boots->GetCurrentRefToLocalMatrices(Matrices, 0);
      USkinnedMeshComponent::ComputeSkinnedPositions(Boots, Points, Matrices, Lod, *Boots->GetSkinWeightBuffer(0));
      if (Points.Num() != static_cast<int32>(Ref.GetNumVertices()) || Points.IsEmpty()) {
        AddError(TEXT("Incomplete boot skinning readback"));
        return false;
      }
      float Low[] = {MAX_flt, MAX_flt};
      for (int32 I = 0; I < Points.Num(); ++I) {
        const FVector3f P = Points[I];
        if (P.ContainsNaN()) { AddError(TEXT("Nonfinite boot position")); return false; }
        const int32 Side = Ref.VertexPosition(I).Y > 0.f;
        Low[Side] = FMath::Min(Low[Side], P.Z);
        if (P.Z < 22.5f) Radius = FMath::Max(Radius, P.Size2D());
      }
      if (!ApronClear()) {
        AddError(FString::Printf(TEXT("Invalid apron/bow at %s quarter-frame %d"), ClipName(Clip), J));
        return false;
      }
      Worst = FMath::Max3(Worst, FMath::Abs(Low[0] - 21.f), FMath::Abs(Low[1] - 21.f));
      ++Samples;
    }
    AddInfo(FString::Printf(TEXT("LittleRed %s samples=%d sole_mm=%.5f radius_cm=%.5f socket_uu=%.7f"),
                            ClipName(Clip), Steps + 1, Worst * 10, Radius, SocketDrift));
    TestTrue(ClipName(Clip), Worst < .05f && Radius > 10.f && Radius < 50.f && SocketDrift < .001);
  }
  TestEqual(TEXT("quarter-frames with endpoints"), Samples, 839);
  TestEqual(TEXT("apron and bow clear at every sample"), ClothSamples, 839);
  AddInfo(FString::Printf(TEXT("LittleRed apron samples=%d panel=%d ribbon=%d"), ClothSamples, Panel.Num(), Ribbon.Num()));
  TestEqual(TEXT("visible arc quarter-frames"), ArcSamples, bShowArc ? 23 : 0);
  AddInfo(FString::Printf(TEXT("LittleRed contact arc samples=%d"), ArcSamples));
  FBenchClipPoseSpec Contact;
  Contact.Clip = EClip::LungeAttack;
  Contact.Value = 7;
  double Time, Duration, Delta;
  if (!A->BenchHoldClipPose(Contact, Time, Duration, Delta)) return false;
  Body->TickAnimation(0.f, false);
  Body->RefreshBoneTransforms();
  TestEqual(TEXT("graphic at contact"), Arc->IsVisible(), bShowArc);
  A->NotifyHeroAnimEvent(EEvent::Damaged, 3);
  TestFalse(TEXT("interrupt removes arc immediately"), Arc->IsVisible());
  // This isolated actor has no board manager. Apply the real one-key board profile
  // explicitly and verify that the local multiplier leaves the slate and profile intact.
  FS08HeroLightSpec Profile;
  Profile.bSet = Profile.bEnabled = Profile.Key.bSet = true;
  Profile.Key.Lux = 5.5f;
  const float ExpectedCd = S08HeroLight::Place(Profile, Profile.Key, A->GetFigureHeightUU()).Candelas * 2.6f;
  A->ApplyHeroLight(&Profile, 1, true);
  const USpotLightComponent* LocalLight = A->GetHeroLight(0);
  TestTrue(TEXT("local light only"), A->GetHeroLightCount() == 1 && LocalLight &&
           FMath::IsNearlyEqual(LocalLight->Intensity, ExpectedCd, .01f) && Profile.Key.Lux == 5.5f &&
           !Slate->LightingChannels.bChannel1);
  // Both the native tint and the board flash/outline must reach the whole outfit.
  A->PlayHitTint(.45f);
  A->SetFxBenchChannels(.93f, .81f, .35f);
  for (const auto& Entry : Components) {
    if (Entry.Key == TEXT("Pedestal")) continue;
    const UMeshComponent* Mesh = Cast<UMeshComponent>(Entry.Value);
    if (!TestNotNull(*Entry.Key, Mesh)) return false;
    const auto& Data = Mesh->GetCustomPrimitiveData().Data;
    TestTrue(*Entry.Key, Data.IsValidIndex(S08FigureFx::CueRimWidthCpdIndex) &&
             FMath::IsNearlyEqual(Data[HitTintCpdIndex], 1.f) &&
             FMath::IsNearlyEqual(Data[S08FigureFx::CueFlashCpdIndex], .93f) &&
             FMath::IsNearlyEqual(Data[S08FigureFx::CueRimCpdIndex], .81f) &&
             FMath::IsNearlyEqual(Data[S08FigureFx::CueRimWidthCpdIndex], .35f));
    const auto* Overlay = Mesh->GetOverlayMaterial();
    TestTrue(*(Entry.Key + TEXT(" overlay")), Overlay && Overlay->GetPathName() == S08FigureFx::CueOverlayPath);
    TestTrue(*(Entry.Key + TEXT(" lighting")), Mesh->LightingChannels.bChannel1);
  }
  A->SetFxBenchChannels(0.f, 0.f, 0.f);
  for (const auto& Entry : Components) {
    if (Entry.Key == TEXT("Pedestal")) continue;
    const auto& Data = Entry.Value->GetCustomPrimitiveData().Data;
    TestTrue(*Entry.Key, Data.IsValidIndex(S08FigureFx::CueRimCpdIndex) &&
             Data[S08FigureFx::CueFlashCpdIndex] == 0.f && Data[S08FigureFx::CueRimCpdIndex] == 0.f);
  }
  A->NotifyHeroAnimEvent(EEvent::ClipFinished, 4);
  FS08BoardFighter Dead = Live;
  Dead.Health = 0;
  Dead.X = Dead.Y = -1;
  A->ApplyFighter(Dead, Cell, false, true);
  A->NotifyHeroAnimEvent(EEvent::Victory, 5);
  TestEqual(TEXT("defeat holds"), A->GetHeroClip(), EClip::DeathSettle);
  FDeathPlan Death;
  FString Style;
  if (!TestTrue(TEXT("dissolve scheduled"), A->GetDeathPlan(Death, Style))) return false;
  A->AdvanceDeathForTest(Death.DissolveStartSeconds() + .5f * Death.DissolveSeconds);
  for (const auto& Entry : Components) {
    if (Entry.Key == TEXT("Pedestal")) continue;
    const auto& Data = Entry.Value->GetCustomPrimitiveData().Data;
    TestTrue(*Entry.Key, Data.IsValidIndex(DissolveStyleCpdIndex) && FMath::IsNearlyEqual(Data[DissolveCpdIndex], .5f, .002f));
  }
  A->AdvanceDeathForTest(Death.GoneSeconds() + .01f);
  TestTrue(TEXT("hidden on schedule"), A->IsHidden());
  A->ApplyFighter(Live, Cell, false, true);
  TestTrue(TEXT("reset after defeat"), !A->IsHidden() && A->GetHeroClip() == EClip::Idle);
  A->Destroy();
  return true;
}

#endif  // WITH_AUTOMATION_TESTS
