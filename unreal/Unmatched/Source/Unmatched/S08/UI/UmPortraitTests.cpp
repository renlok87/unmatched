// VS-2 CP-08 tests (docs/game-design/visual/06-tasks/cards-portraits.csv CP-08):
//   Unmatched.S08.Hud.Portrait.Tree      US08TurnPortraitWidget: BuildDefaultTree, every BindWidget (code tree and
//                                        WBP_UmPortrait), nothing takes the mouse.
//   Unmatched.S08.Hud.Portrait.Fallback  the registry PNG in the circle (M_UmPortraitDisc MID, UV rect of the disc, no team
//                                        colour); no key / no PNG -> the monogram on a card.navy disc; a harpy -> its
//                                        number, never "H"; -S08PortraitLegacy -> the team disc + monogram; fallen / loser.
//   Unmatched.S08.Hud.Portrait.Cap       ВР-CP04: px shown <= 1.6 x the source circle - 1440p at 150 % (2 px per su) and
//                                        4K at 200 %; the PORTRAIT trace (scale <= 1.6).
// Headless: node tools/s08/run-ue-tests.cjs "Unmatched.S08.Hud.Portrait" <abs log>
#if WITH_AUTOMATION_TESTS

#include "UmCardMedia.h"
#include "UmHudPanels.h"
#include "UmHudPlayerPanel.h"
#include "UmHudTheme.h"
#include "UmPortrait.h"
#include "../S08TurnPortraitWidget.h"
#include "Components/Image.h"
#include "Components/TextBlock.h"
#include "Components/Border.h"
#include "Engine/Engine.h"
#include "Engine/Texture2D.h"
#include "Engine/World.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Misc/AutomationTest.h"
#include "Misc/PackageName.h"

namespace UmPortraitTest {
struct FWorld {
  UWorld* World = nullptr;
  explicit FWorld(const TCHAR* Name) {
    World = UWorld::CreateWorld(EWorldType::Game, false, FName(Name));
    if (World) GEngine->CreateNewWorldContext(EWorldType::Game).SetCurrentWorld(World);
  }
  ~FWorld() {
    if (!World) return;
    GEngine->DestroyWorldContext(World);
    World->DestroyWorld(false);
  }
};

float Scalar(UMaterialInstanceDynamic* Mid, const TCHAR* Name) {
  float V = -1.0f;
  if (Mid) Mid->GetScalarParameterValue(FMaterialParameterInfo(FName(Name)), V);
  return V;
}

bool Visible(const UWidget* W) { return W && W->GetVisibility() != ESlateVisibility::Collapsed; }
}  // namespace UmPortraitTest

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FUmPortraitTreeTest, "Unmatched.S08.Hud.Portrait.Tree",
                                 EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)
bool FUmPortraitTreeTest::RunTest(const FString&) {
  using namespace UmPortraitTest;
  FWorld W(TEXT("UmPortraitTree"));
  if (!TestNotNull(TEXT("test world"), W.World)) return false;
  US08TurnPortraitWidget* Code = CreateWidget<US08TurnPortraitWidget>(W.World, US08TurnPortraitWidget::StaticClass());
  if (!TestNotNull(TEXT("portrait"), Code)) return false;
  FString Missing;
  TestTrue(TEXT("code default tree"), Code->UsesCodeDefaultTree());
  TestTrue(FString::Printf(TEXT("every part bound (missing %s)"), *Missing), Code->HasAllParts(&Missing));
  TestTrue(TEXT("the panel never takes a click"), Code->Panel && Code->Panel->GetVisibility() == ESlateVisibility::HitTestInvisible);
  TestNotNull(TEXT("heart icon added in code"), Code->GetHeartIcon());
  const FString Package(UmPortrait::WidgetBlueprintPath);
  if (FPackageName::DoesPackageExist(Package)) {
    FString Source;
    US08TurnPortraitWidget* FromWbp = US08TurnPortraitWidget::Create(W.World, &Source);
    TestEqual(TEXT("Create takes WBP_UmPortrait"), Source, Package);
    TestTrue(TEXT("WBP_UmPortrait: every part"), FromWbp && FromWbp->HasAllParts(&Missing));
    TestTrue(TEXT("WBP_UmPortrait: heart icon added in code"), FromWbp && FromWbp->GetHeartIcon() != nullptr);
  } else {
    AddError(TEXT("WBP_UmPortrait missing - run tools/s08/hud_contract/ue_author_um_hud.py"));
  }
  return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FUmPortraitFallbackTest, "Unmatched.S08.Hud.Portrait.Fallback",
                                 EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)
bool FUmPortraitFallbackTest::RunTest(const FString&) {
  using namespace UmPortraitTest;
  // the keys of the registry (CP-02) and the slug of a server name
  TestEqual(TEXT("slug of King Arthur"), UmPortrait::SlugOf(TEXT("King Arthur")), FString(TEXT("king-arthur")));
  TestEqual(TEXT("combined form name matches the deck and portrait registry"), UmPortrait::SlugOf(TEXT("Jekyll & Hyde")),
            FString(TEXT("jekyll-hyde")));
  TestNotNull(TEXT("registry: king-arthur"), UmPortrait::Find(TEXT("king-arthur")));
  TestNotNull(TEXT("registry: medusa"), UmPortrait::Find(TEXT("medusa")));
  TestNotNull(TEXT("registry: king-arthur/merlin"), UmPortrait::Find(TEXT("king-arthur/merlin")));
  TestNotNull(TEXT("registry: medusa/harpies"), UmPortrait::Find(TEXT("medusa/harpies")));
  TestNull(TEXT("registry: no such hero"), UmPortrait::Find(TEXT("nobody")));
  // ВР-CP09: a harpy is its number, never the "H" of the monogram
  for (int32 N = 1; N <= 3; ++N) {
    TestEqual(*FString::Printf(TEXT("harpy %d fallback"), N), UmPortrait::FallbackText(TEXT("medusa/harpies"), TEXT("Harpies"), N),
              FString::FromInt(N));
  }
  TestEqual(TEXT("hero fallback = monogram"), UmPortrait::FallbackText(TEXT("king-arthur"), TEXT("King Arthur")), FString(TEXT("KA")));
  if (const FUmCardMediaEntry* Ka = UmPortrait::Find(TEXT("king-arthur"))) {
    // the accepted CP-07 disc (0.49, 0.39, 0.54) of 800 px in a 1024 pad: uv 0.78125 (CP-09)
    const FVector4 R = UmPortrait::UvRect(*Ka);
    TestTrue(FString::Printf(TEXT("king-arthur UV rect (%.4f, %.4f, %.4f, %.4f)"), R.X, R.Y, R.Z, R.W),
             FMath::IsNearlyEqual(R.X, 0.22 * 0.78125, 1e-4) && FMath::IsNearlyEqual(R.Y, 0.12 * 0.78125, 1e-4) &&
                 FMath::IsNearlyEqual(R.Z, 0.76 * 0.78125, 1e-4) && FMath::IsNearlyEqual(R.W, 0.66 * 0.78125, 1e-4));
    TestTrue(TEXT("king-arthur source circle 432 px"), FMath::IsNearlyEqual(UmPortrait::SourceCirclePx(*Ka), 432.0f, 1e-3f));
  }

  FWorld W(TEXT("UmPortraitFallback"));
  if (!TestNotNull(TEXT("test world"), W.World)) return false;
  const UUmHudTheme& Theme = UUmHudTheme::Get();
  US08TurnPortraitWidget* P = CreateWidget<US08TurnPortraitWidget>(W.World, US08TurnPortraitWidget::StaticClass());
  if (!TestNotNull(TEXT("portrait"), P)) return false;
  P->SetPortraitLegacyForTest(0);
  P->Setup(false, FS08TurnHudLook(), FLinearColor::Red);
  // the name picks the portrait while no key was given (gallery / bench); the avatar in the circle
  P->SetHeroName(TEXT("King Arthur"));
  TestEqual(TEXT("key from the name"), P->GetPortraitKey(), FName(TEXT("king-arthur")));
  TestTrue(TEXT("king-arthur avatar shown"), P->IsAvatarShown());
  TestTrue(TEXT("avatar image visible"), Visible(P->AvatarImage));
  TestFalse(TEXT("team disc hidden under the avatar"), Visible(P->Disc));
  TestFalse(TEXT("no monogram over the avatar"), Visible(P->MonogramText));
  TestTrue(TEXT("T_Portrait_king_arthur"), P->GetAvatarTexture() && P->GetAvatarTexture()->GetName() == TEXT("T_Portrait_king_arthur"));
  UMaterialInstanceDynamic* Mid = P->GetAvatarMaterial();
  TestTrue(TEXT("MID of M_UmPortraitDisc"), Mid && Mid->Parent && Mid->Parent->GetName() == TEXT("M_UmPortraitDisc"));
  TestEqual(TEXT("desaturation 0"), Scalar(Mid, UmPortrait::ParamDesaturation), 0.0f);
  TestEqual(TEXT("opacity 1"), Scalar(Mid, UmPortrait::ParamOpacity), 1.0f);
  TestTrue(TEXT("rim: keyline fraction 1 / 42"), FMath::IsNearlyEqual(Scalar(Mid, UmPortrait::ParamKeylineFrac), 1.0f / 42.0f, 1e-4f));
  // fallen / loser (04 §1.10, §2.2)
  P->SetPortraitState(EUmPortraitState::Fallen, false);
  TestEqual(TEXT("fallen: saturation 0"), Scalar(Mid, UmPortrait::ParamDesaturation), 1.0f);
  TestEqual(TEXT("fallen: opacity 1"), Scalar(Mid, UmPortrait::ParamOpacity), 1.0f);
  P->SetPortraitState(EUmPortraitState::Loser, false);
  TestEqual(TEXT("loser: opacity 0.6"), Scalar(Mid, UmPortrait::ParamOpacity), UmPortrait::LoserOpacity);
  P->SetPortraitState(EUmPortraitState::Avatar, false);
  // an explicit key the registry lacks: the monogram on card.navy, text.primary
  P->SetPortrait(TEXT("nobody"));
  TestFalse(TEXT("no PNG: no avatar"), P->IsAvatarShown());
  TestTrue(TEXT("no PNG: disc visible"), Visible(P->Disc));
  TestTrue(TEXT("no PNG: monogram visible"), Visible(P->MonogramText));
  TestEqual(TEXT("no PNG: monogram KA"), P->MonogramText ? P->MonogramText->GetText().ToString() : FString(), FString(TEXT("KA")));
  TestTrue(TEXT("no PNG: disc card.navy, not the team colour"),
           P->Disc && P->Disc->GetColorAndOpacity().Equals(Theme.Color(TEXT("card.navy")), 1e-3f));
  TestTrue(TEXT("no PNG: monogram text.primary"),
           P->MonogramText && P->MonogramText->GetColorAndOpacity().GetSpecifiedColor().Equals(Theme.Color(TEXT("text.primary")), 1e-3f));
  TestTrue(TEXT("trace tex=monogram"), P->PortraitShotLine().Contains(TEXT("tex=monogram")));
  // a harpy without its PNG: the digit
  P->SetHeroName(TEXT("Harpies"));
  P->SetPortrait(TEXT("medusa/harpies"), 2);
  TestTrue(TEXT("harpies avatar shown"), P->IsAvatarShown());
  TestEqual(TEXT("harpy fallback text is its number"), P->GetMonogram(), FString(TEXT("2")));
  // the rollback: the team disc + monogram as before
  US08TurnPortraitWidget* L = CreateWidget<US08TurnPortraitWidget>(W.World, US08TurnPortraitWidget::StaticClass());
  if (!TestNotNull(TEXT("legacy portrait"), L)) return false;
  L->SetPortraitLegacyForTest(1);
  L->Setup(true, FS08TurnHudLook(), FLinearColor::Green);
  L->SetHeroName(TEXT("Medusa"));
  L->SetPortrait(TEXT("medusa"));
  TestFalse(TEXT("legacy: no avatar"), L->IsAvatarShown());
  TestTrue(TEXT("legacy: team disc"), L->Disc && L->Disc->GetColorAndOpacity().Equals(FLinearColor::Green, 1e-3f));
  TestEqual(TEXT("legacy: monogram M"), L->MonogramText ? L->MonogramText->GetText().ToString() : FString(), FString(TEXT("M")));
  TestTrue(TEXT("legacy trace"), L->PortraitShotLine().Contains(TEXT("tex=legacy")));
  return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FUmPortraitCapTest, "Unmatched.S08.Hud.Portrait.Cap",
                                 EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)
bool FUmPortraitCapTest::RunTest(const FString&) {
  using namespace UmPortraitTest;
  // ВР-CP04 at 1440p 150 % (DPI 1.333 x 1.5 = 2 px per su): the pure rule on a 96 px circle (the ВР-CP01 start)
  TestEqual(TEXT("panel 42 su of Merlin at 2 px/su: no cap"), UmPortrait::CappedSu(42.0f, 96.0f, 2.0f), 42.0f);
  TestTrue(TEXT("loading 160 su of Merlin at 2 px/su: 1.6 x 96 / 2 = 76.8 su"),
           FMath::IsNearlyEqual(UmPortrait::CappedSu(160.0f, 96.0f, 2.0f), 76.8f, 1e-3f));
  TestEqual(TEXT("loading 160 su of King Arthur (480 px): no cap"), UmPortrait::CappedSu(160.0f, 480.0f, 2.0f), 160.0f);
  FWorld W(TEXT("UmPortraitCap"));
  if (!TestNotNull(TEXT("test world"), W.World)) return false;
  US08TurnPortraitWidget* P = CreateWidget<US08TurnPortraitWidget>(W.World, US08TurnPortraitWidget::StaticClass());
  if (!TestNotNull(TEXT("portrait"), P)) return false;
  P->SetPortraitLegacyForTest(0);
  P->SetPxPerSuForTest(2.0f);
  P->SetHeroName(TEXT("Merlin"));
  P->SetPortrait(TEXT("king-arthur/merlin"));
  TestTrue(TEXT("merlin avatar"), P->IsAvatarShown());
  TestEqual(TEXT("1440p 150 %: 42 su"), P->GetCircleSu(), 42.0f);
  // the accepted CP-07 crop (CP-10): Merlin's circle is 0.69 x 128 = 88.32 px -> 84 / 88.32
  const FString Line = P->PortraitShotLine();
  TestTrue(FString::Printf(TEXT("trace scale 0.951 (%s)"), *Line), Line.Contains(TEXT("scale=0.951")) && Line.Contains(TEXT("capped=0")));
  // 4K at 200 % (4 px per su): 1.6 x 88.32 / 4 = 35.33 su, the rest is padding
  US08TurnPortraitWidget* Q = CreateWidget<US08TurnPortraitWidget>(W.World, US08TurnPortraitWidget::StaticClass());
  if (!TestNotNull(TEXT("portrait 4K"), Q)) return false;
  Q->SetPortraitLegacyForTest(0);
  Q->SetPxPerSuForTest(4.0f);
  Q->SetPortrait(TEXT("king-arthur/merlin"));
  TestTrue(FString::Printf(TEXT("4K 200 %%: capped to 35.33 su (got %.2f)"), Q->GetCircleSu()),
           FMath::IsNearlyEqual(Q->GetCircleSu(), 35.328f, 1e-3f));
  TestTrue(TEXT("4K trace scale 1.600 capped=1"),
           Q->PortraitShotLine().Contains(TEXT("scale=1.600")) && Q->PortraitShotLine().Contains(TEXT("capped=1")));
  return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FUmPortraitRuntimeAliasesAndPanelTest, "Unmatched.S08.Hud.Portrait.RuntimeAliases",
                                 EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)
bool FUmPortraitRuntimeAliasesAndPanelTest::RunTest(const FString&) {
  using namespace UmPortraitTest;
  UmCardMedia::ResetForTest();
  // TBUG-008: runtime names dr-jekyll, mr-hyde, wayward-sister-1..3 resolve without fallback.
  TestNotNull(TEXT("UmPortrait::Find dr-jekyll"), UmPortrait::Find(FName(TEXT("dr-jekyll"))));
  TestNotNull(TEXT("UmPortrait::Find mr-hyde"), UmPortrait::Find(FName(TEXT("mr-hyde"))));
  TestNotNull(TEXT("UmPortrait::Find wayward-sister-1"), UmPortrait::Find(FName(TEXT("wayward-sister-1"))));

  FWorld W(TEXT("UmPortraitRuntimeAliases"));
  if (!TestNotNull(TEXT("test world"), W.World)) return false;

  // Player panel gather + ApplyModel carries HeroPortraitKey from HeroSlug and sets portrait before HeroName.
  UUmHudPlayerPanel* Panel = CreateWidget<UUmHudPlayerPanel>(W.World, UUmHudPlayerPanel::StaticClass());
  if (!TestNotNull(TEXT("player panel"), Panel) || !TestNotNull(TEXT("panel portrait"), Panel->Portrait.Get())) return false;
  Panel->Setup(EUmPanelSide::Own, FS08TurnHudLook(), FLinearColor::Red);
  Panel->Portrait->SetPortraitLegacyForTest(0);

  UmHudPanel::FSideMemory Mem;
  FS08BoardFighter Jekyll;
  Jekyll.Id = TEXT("f-0-hero");
  Jekyll.OwnerId = TEXT("p1");
  Jekyll.Name = TEXT("Dr. Jekyll");
  Jekyll.Label = TEXT("Dr. Jekyll");
  Jekyll.HeroSlug = TEXT("jekyll-hyde");
  Jekyll.bIsHero = true;
  Jekyll.Health = 16;
  Jekyll.MaxHealth = 16;
  const FUmPlayerPanelModel JekyllModel = UmHudPanel::Gather(
      EUmPanelSide::Own, TEXT("p1"), TEXT("Dr. Jekyll"), {Jekyll}, true, false, false,
      [](const FString&) { return false; }, Mem);
  TestEqual(TEXT("Dr. Jekyll HeroPortraitKey"), JekyllModel.HeroPortraitKey, FName(TEXT("jekyll-hyde")));
  Panel->ApplyModel(JekyllModel);
  TestEqual(TEXT("panel portrait key is jekyll-hyde"), Panel->Portrait->GetPortraitKey(), FName(TEXT("jekyll-hyde")));
  TestTrue(TEXT("Dr. Jekyll avatar shown"), Panel->Portrait->IsAvatarShown());

  // Transformed to Mr. Hyde: keeps jekyll-hyde portrait key without fallback.
  Jekyll.Name = TEXT("Mr. Hyde");
  Jekyll.Label = TEXT("Mr. Hyde");
  Jekyll.Health = 12;
  const FUmPlayerPanelModel HydeModel = UmHudPanel::Gather(
      EUmPanelSide::Own, TEXT("p1"), TEXT("Mr. Hyde"), {Jekyll}, true, false, false,
      [](const FString&) { return false; }, Mem);
  TestEqual(TEXT("Mr. Hyde HeroPortraitKey"), HydeModel.HeroPortraitKey, FName(TEXT("jekyll-hyde")));
  Panel->ApplyModel(HydeModel);
  TestEqual(TEXT("Mr. Hyde portrait key is jekyll-hyde"), Panel->Portrait->GetPortraitKey(), FName(TEXT("jekyll-hyde")));
  TestTrue(TEXT("Mr. Hyde avatar shown"), Panel->Portrait->IsAvatarShown());

  // Wayward Sisters panel model carries the-wayward-sisters portrait key.
  UmHudPanel::FSideMemory SistersMem;
  FS08BoardFighter Sister;
  Sister.Id = TEXT("f-1-hero0");
  Sister.OwnerId = TEXT("p2");
  Sister.Name = TEXT("Wayward Sister 1");
  Sister.Label = TEXT("Wayward Sister 1");
  Sister.HeroSlug = TEXT("the-wayward-sisters");
  Sister.bIsHero = true;
  Sister.Health = 6;
  Sister.MaxHealth = 6;
  const FUmPlayerPanelModel SistersModel = UmHudPanel::Gather(
      EUmPanelSide::Opp, TEXT("p2"), TEXT("Wayward Sister 1"), {Sister}, false, false, false,
      [](const FString&) { return false; }, SistersMem);
  TestEqual(TEXT("Wayward Sisters HeroPortraitKey"), SistersModel.HeroPortraitKey, FName(TEXT("the-wayward-sisters")));
  Panel->ApplyModel(SistersModel);
  TestEqual(TEXT("Wayward Sisters portrait key"), Panel->Portrait->GetPortraitKey(), FName(TEXT("the-wayward-sisters")));
  TestTrue(TEXT("Wayward Sisters avatar shown"), Panel->Portrait->IsAvatarShown());

  // Even without explicit SetPortrait, runtime names resolve cleanly through alias normalization.
  US08TurnPortraitWidget* AliasOnly = CreateWidget<US08TurnPortraitWidget>(W.World, US08TurnPortraitWidget::StaticClass());
  if (!TestNotNull(TEXT("alias portrait"), AliasOnly)) return false;
  AliasOnly->SetPortraitLegacyForTest(0);
  AliasOnly->SetHeroName(TEXT("Mr. Hyde"));
  TestTrue(TEXT("Mr. Hyde resolves avatar via alias"), AliasOnly->IsAvatarShown());
  return true;
}

#endif  // WITH_AUTOMATION_TESTS
