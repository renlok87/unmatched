// 29-Map Interactive Diorama Hotspots, Light Pulses & 29-Map Audio/Ambience Automation Tests.
//   UnrealEditor-Cmd.exe Unmatched.uproject -ExecCmds="Automation RunTests Unmatched.S08.DioramaHotspots; Quit"
//     -unattended -nosplash -nullrhi
#if WITH_AUTOMATION_TESTS

#include "Misc/AutomationTest.h"
#include "Misc/Paths.h"
#include "S08Ambience.h"
#include "S08AudioBank.h"
#include "S08AudioDirectorComponent.h"
#include "S08ConceptPaste.h"
#include "S08DioramaHotspots.h"
#include "S08LiveTune.h"

namespace S08DioramaHotspotsTestPrivate {

const TCHAR* const SampleHotspotsJson = TEXT(R"({
  "schema": "unmatched.diorama-hotspots/1",
  "map": "marmoreal",
  "profileId": "marmoreal-original",
  "mapKey": "MARMOREAL",
  "musicKey": "MARMOREAL",
  "frameHalf": [469.7, 312.7],
  "hotspots": [
    {
      "id": "hs-marm-portal",
      "labelRu": "Портальная арка",
      "labelEn": "Marble Archway",
      "loc": [0.0, -395.0, 30.0],
      "radiusUU": 68.0,
      "tapDebounceS": 0.45,
      "comboCooldownS": 4.5,
      "burstSystem": "/Game/EnvKit/FX/Diorama/Bursts/NS_Burst_ArcanePulse",
      "burstScale": 1.0,
      "burstColor": [2.6, 2.1, 0.95],
      "burstDurationS": 1.6,
      "sfxBankId": "DIO-ARCANE-CHIME",
      "sfxGainMul": 0.62,
      "pulseLightIds": ["portal-glow"],
      "comboAllLights": true,
      "combatReactive": true,
      "combo": {
        "taps": 3,
        "windowS": 10.0,
        "burstSystem": "/Game/EnvKit/FX/Diorama/Bursts/NS_Burst_GoldGlint",
        "burstScale": 1.45,
        "sfxBankId": "DIO-GONG-SOFT",
        "secondarySfxBankId": "DIO-BIRD-FLUTTER",
        "secondaryDelayMs": 260,
        "chainHotspotId": "hs-marm-lantern-e",
        "pulseLightIds": ["lantern-nw", "lantern-ne", "lantern-w", "lantern-e", "portal-glow"]
      }
    },
    {
      "id": "hs-marm-lantern-e",
      "labelEn": "East Stone Lantern",
      "loc": [655.0, 55.0, 45.0],
      "radiusUU": 65.0,
      "tapDebounceS": 0.45,
      "comboCooldownS": 4.5,
      "burstSystem": "/Game/EnvKit/FX/Diorama/Bursts/NS_Burst_SparkFlare",
      "burstScale": 1.0,
      "burstColor": [2.8, 1.9, 0.7],
      "burstDurationS": 1.6,
      "sfxBankId": "DIO-LANTERN-CLINK",
      "sfxGainMul": 0.62,
      "pulseLightIds": ["lantern-e"],
      "combatReactive": true
    },
    {
      "id": "hs-marm-sakura-nw",
      "labelEn": "Sakura Canopy",
      "loc": [-650.0, -185.0, 55.0],
      "radiusUU": 70.0,
      "tapDebounceS": 0.45,
      "comboCooldownS": 4.5,
      "burstSystem": "/Game/EnvKit/FX/Diorama/Bursts/NS_Burst_LeafFlurry",
      "burstScale": 1.0,
      "burstColor": [1.5, 1.0, 1.15],
      "burstDurationS": 1.8,
      "sfxBankId": "DIO-LEAF-GUST",
      "sfxGainMul": 0.62,
      "pulseLightIds": [],
      "combatReactive": false
    }
  ]
})");

}  // namespace S08DioramaHotspotsTestPrivate

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FS08DioramaHotspotsParserTest, "Unmatched.S08.DioramaHotspots.Parser",
                                 EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)
bool FS08DioramaHotspotsParserTest::RunTest(const FString&) {
  FS08DioramaHotspotSet Set;
  TArray<FString> Errors;
  TestTrue(TEXT("valid schema JSON parses"), Set.LoadFromString(S08DioramaHotspotsTestPrivate::SampleHotspotsJson, Errors));
  TestEqual(TEXT("no parse errors"), Errors.Num(), 0);
  TestEqual(TEXT("map slug"), Set.MapSlug, FString(TEXT("marmoreal")));
  TestEqual(TEXT("hotspot count"), Set.Hotspots.Num(), 3);
  TestTrue(TEXT("frameHalf parsed"), FMath::IsNearlyEqual(Set.FrameHalf.X, 469.7) &&
                                         FMath::IsNearlyEqual(Set.FrameHalf.Y, 312.7));
  const FS08DioramaHotspotSpec* Portal = Set.FindById(TEXT("hs-marm-portal"));
  if (TestNotNull(TEXT("portal hotspot found"), Portal)) {
    TestEqual(TEXT("tapDebounceS"), Portal->TapDebounceS, 0.45f);
    TestEqual(TEXT("comboCooldownS"), Portal->ComboCooldownS, 4.5f);
    TestEqual(TEXT("combo taps"), Portal->Combo.Taps, 3);
    TestEqual(TEXT("combo secondaryDelayMs"), Portal->Combo.SecondaryDelayMs, 260);
    TestEqual(TEXT("combo chainHotspotId"), Portal->Combo.ChainHotspotId, FString(TEXT("hs-marm-lantern-e")));
    TestEqual(TEXT("combo pulseLightIds count"), Portal->Combo.PulseLightIds.Num(), 5);
  }

  // Bad schema rejected
  FS08DioramaHotspotSet Bad;
  TArray<FString> BadErrors;
  TestFalse(TEXT("wrong schema refused"),
            Bad.LoadFromString(TEXT("{\"schema\":\"wrong/1\",\"map\":\"soho\",\"hotspots\":[]}"), BadErrors));
  TestTrue(TEXT("wrong schema produces error"), BadErrors.Num() > 0);

  // Duplicate id rejected
  BadErrors.Reset();
  TestFalse(TEXT("duplicate id refused"),
            Bad.LoadFromString(
                TEXT("{\"schema\":\"unmatched.diorama-hotspots/1\",\"map\":\"soho\",\"hotspots\":["
                     "{\"id\":\"a\",\"loc\":[600,0,10],\"radiusUU\":50,\"burstSystem\":\"/Game/EnvKit/FX/A\"},"
                     "{\"id\":\"a\",\"loc\":[-600,0,10],\"radiusUU\":50,\"burstSystem\":\"/Game/EnvKit/FX/A\"}]}"),
                BadErrors));

  // SlugOf distinguishes yukon vs yukon-1900 and handles profiles/names/CUIDs
  TestEqual(TEXT("yukon-1900 slug"), S08DioramaHotspots::SlugOf(TEXT("yukon-1900-klondike")), FString(TEXT("yukon-1900")));
  TestEqual(TEXT("Yukon1900 mapName"), S08DioramaHotspots::SlugOf(TEXT("Yukon1900")), FString(TEXT("yukon-1900")));
  TestEqual(TEXT("yukon slug"), S08DioramaHotspots::SlugOf(TEXT("yukon-authored")), FString(TEXT("yukon")));
  TestEqual(TEXT("baskerville CUID"), S08DioramaHotspots::SlugOf(TEXT("c925f5c36344a7239262d4c44")),
            FString(TEXT("baskerville-manor")));
  TestEqual(TEXT("cobble unknown"), S08DioramaHotspots::SlugOf(TEXT("cobble-5x6")), FString());
  return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FS08DioramaHotspotsFrameGuardAndTimingTest,
                                 "Unmatched.S08.DioramaHotspots.FrameGuardAndTiming",
                                 EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)
bool FS08DioramaHotspotsFrameGuardAndTimingTest::RunTest(const FString&) {
  FS08DioramaHotspotSet Set;
  TArray<FString> Errors;
  if (!TestTrue(TEXT("load set"), Set.LoadFromString(S08DioramaHotspotsTestPrivate::SampleHotspotsJson, Errors))) {
    return false;
  }
  const FVector2D FrameHalf(469.7, 312.7);

  // 1. Hard frame exclusion guard: |X| <= fhx + 8 && |Y| <= fhy + 8 is ALWAYS rejected even if within hotspot radius!
  TestTrue(TEXT("inside frame center"), S08DioramaHotspots::IsInsideFrameGuard(FVector2D(0.0, 0.0), FrameHalf));
  TestTrue(TEXT("on frame+8 boundary"),
           S08DioramaHotspots::IsInsideFrameGuard(FVector2D(469.7 + 8.0, 312.7 + 8.0), FrameHalf));
  TestFalse(TEXT("outside frame+8"), S08DioramaHotspots::IsInsideFrameGuard(FVector2D(0.0, -395.0), FrameHalf));

  // Even if a hotspot circle overlapped inside frame+8, HitTest MUST reject it!
  FS08DioramaHotspotSet OverlapSet = Set;
  OverlapSet.Hotspots[0].Loc = FVector(0.0, -330.0, 30.0);
  OverlapSet.Hotspots[0].RadiusUU = 80.0f;
  bool bBlockedByFrame = false;
  TestEqual(TEXT("click inside frame+8 blocked even inside hotspot radius"),
            S08DioramaHotspots::HitTest(OverlapSet, FVector2D(0.0, -315.0), FrameHalf, &bBlockedByFrame), INDEX_NONE);
  TestTrue(TEXT("blockedByFrame flag set"), bBlockedByFrame);

  // 2. Two-stage Hearthstone timing: 0.45s tap debounce, 0.85x -> 1.05x -> 1.45x combo, 4.5s post-combo cooldown.
  TArray<FS08DioramaHotspotState> States;
  const FVector2D PortalXY(0.0, -395.0);

  // Tap 1 at t = 10.0s -> 0.85x scale, 1 light pulse
  const FS08DioramaClickResult R1 =
      S08DioramaHotspots::EvaluateClick(Set, States, PortalXY, FrameHalf, 10.0, 0, false);
  TestTrue(TEXT("tap 1 triggered"), R1.bHit && R1.bTriggered && !R1.bCombo);
  TestEqual(TEXT("tap 1 index"), R1.TapIndex, 1);
  TestTrue(TEXT("tap 1 scale 0.85x"), FMath::IsNearlyEqual(R1.BurstScale, 0.85f, 1e-4f));
  TestEqual(TEXT("tap 1 single light pulse"), R1.LightPulses.Num(), 1);
  TestEqual(TEXT("tap 1 primary SFX"), R1.SfxEvents.Num() ? R1.SfxEvents[0].BankId : FString(),
            FString(TEXT("DIO-ARCANE-CHIME")));

  // Rapid tap at t = 10.20s (< 0.45s debounce) -> blocked!
  const FS08DioramaClickResult RDeb =
      S08DioramaHotspots::EvaluateClick(Set, States, PortalXY, FrameHalf, 10.20, 0, false);
  TestTrue(TEXT("debounced click reported hit+cooldown"), RDeb.bHit && !RDeb.bTriggered && RDeb.bBlockedByCooldown);

  // Tap 2 at t = 10.50s (>= 0.45s) -> 1.05x scale
  const FS08DioramaClickResult R2 =
      S08DioramaHotspots::EvaluateClick(Set, States, PortalXY, FrameHalf, 10.50, 0, false);
  TestTrue(TEXT("tap 2 triggered"), R2.bTriggered && !R2.bCombo);
  TestEqual(TEXT("tap 2 index"), R2.TapIndex, 2);
  TestTrue(TEXT("tap 2 scale 1.05x"), FMath::IsNearlyEqual(R2.BurstScale, 1.05f, 1e-4f));

  // Tap 3 at t = 11.00s -> COMBO! 1.45x scale, 5-light wave, secondary SFX @ 260ms, chain hotspot!
  const FS08DioramaClickResult R3 =
      S08DioramaHotspots::EvaluateClick(Set, States, PortalXY, FrameHalf, 11.00, 0, false);
  TestTrue(TEXT("tap 3 combo triggered"), R3.bTriggered && R3.bCombo);
  TestEqual(TEXT("tap 3 index"), R3.TapIndex, 3);
  TestTrue(TEXT("tap 3 scale 1.45x"), FMath::IsNearlyEqual(R3.BurstScale, 1.45f, 1e-4f));
  TestEqual(TEXT("combo burst system"), R3.BurstSystem, FString(TEXT("/Game/EnvKit/FX/Diorama/Bursts/NS_Burst_GoldGlint")));
  TestEqual(TEXT("combo light wave count"), R3.LightPulses.Num(), 5);
  TestEqual(TEXT("combo primary + secondary SFX"), R3.SfxEvents.Num(), 2);
  if (R3.SfxEvents.Num() == 2) {
    TestEqual(TEXT("combo primary SFX"), R3.SfxEvents[0].BankId, FString(TEXT("DIO-GONG-SOFT")));
    TestEqual(TEXT("combo secondary SFX"), R3.SfxEvents[1].BankId, FString(TEXT("DIO-BIRD-FLUTTER")));
    TestTrue(TEXT("combo secondary delay 0.26s"), FMath::IsNearlyEqual(R3.SfxEvents[1].DelayS, 0.26f, 1e-4f));
  }
  TestEqual(TEXT("combo chain hotspot"), R3.ChainHotspotId, FString(TEXT("hs-marm-lantern-e")));
  TestTrue(TEXT("combo chain delay 0.26s"), FMath::IsNearlyEqual(R3.ChainDelayS, 0.26f, 1e-4f));

  // Post-combo cooldown blocks clicks for 4.5s (t = 13.0s < 15.5s)
  const FS08DioramaClickResult RCool =
      S08DioramaHotspots::EvaluateClick(Set, States, PortalXY, FrameHalf, 13.0, 0, false);
  TestTrue(TEXT("post-combo cooldown blocks tap"), RCool.bHit && !RCool.bTriggered && RCool.bBlockedByCooldown);

  // After 4.5s cooldown (t = 15.6s), resets cleanly to tap 1 (0.85x)
  const FS08DioramaClickResult RAfter =
      S08DioramaHotspots::EvaluateClick(Set, States, PortalXY, FrameHalf, 15.6, 0, false);
  TestTrue(TEXT("tap after cooldown triggers tap 1"), RAfter.bTriggered && !RAfter.bCombo && RAfter.TapIndex == 1);

  // Max 4 concurrent bursts cap blocks a 5th click
  const FS08DioramaClickResult RCap =
      S08DioramaHotspots::EvaluateClick(Set, States, PortalXY, FrameHalf, 20.0, 4, false);
  TestTrue(TEXT("concurrency cap blocks 5th burst"), RCap.bHit && !RCap.bTriggered && RCap.bBlockedByConcurrency);

  // Chain target evaluation builds burst + SFX + light pulse on linked hotspot
  FS08DioramaClickResult ChainRes;
  TestTrue(TEXT("chain target resolves"), S08DioramaHotspots::EvaluateChainTarget(Set, R3.ChainHotspotId, false, ChainRes));
  TestEqual(TEXT("chain target id"), ChainRes.HotspotId, FString(TEXT("hs-marm-lantern-e")));
  TestEqual(TEXT("chain target light pulses"), ChainRes.LightPulses.Num(), 1);
  return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FS08DioramaHotspotsCombatAndReducedMotionTest,
                                 "Unmatched.S08.DioramaHotspots.CombatAndReducedMotion",
                                 EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)
bool FS08DioramaHotspotsCombatAndReducedMotionTest::RunTest(const FString&) {
  FS08DioramaHotspotSet Set;
  TArray<FString> Errors;
  if (!TestTrue(TEXT("load set"), Set.LoadFromString(S08DioramaHotspotsTestPrivate::SampleHotspotsJson, Errors))) {
    return false;
  }

  // Light hit (Damage = 2, not lethal) -> 0 reactions
  TArray<FS08DioramaCombatReaction> Reactions;
  TestEqual(TEXT("damage 2 triggers no combat reaction"),
            S08DioramaHotspots::EvaluateCombatImpact(Set, FVector(100.0, -200.0, 0.0), 2, false, false, Reactions), 0);

  // Heavy hit (Damage >= 3) -> nearest combatReactive hotspot at 0.7x scale & 0.35x SFX gain, immediate
  TestEqual(TEXT("damage 4 triggers 1 nearest combatReactive"),
            S08DioramaHotspots::EvaluateCombatImpact(Set, FVector(50.0, -300.0, 0.0), 4, false, false, Reactions), 1);
  if (Reactions.Num() == 1) {
    TestEqual(TEXT("nearest combatReactive is portal"), Reactions[0].HotspotId, FString(TEXT("hs-marm-portal")));
    TestTrue(TEXT("heavy scale 0.7x"), FMath::IsNearlyEqual(Reactions[0].BurstScale, 0.7f, 1e-4f));
    TestTrue(TEXT("heavy SFX gain 0.35x"), FMath::IsNearlyEqual(Reactions[0].SfxGainMul, 0.35f, 1e-4f));
    TestTrue(TEXT("heavy delay 0"), FMath::IsNearlyEqual(Reactions[0].DelayS, 0.0f, 1e-4f));
  }

  // Lethal KO -> up to 2 combatReactive hotspots at 1.1x scale after 350ms delay (non-reactive sakura excluded!)
  TestEqual(TEXT("lethal triggers 2 combatReactive hotspots"),
            S08DioramaHotspots::EvaluateCombatImpact(Set, FVector(0.0, 0.0, 0.0), 3, true, false, Reactions), 2);
  for (const FS08DioramaCombatReaction& R : Reactions) {
    TestTrue(TEXT("lethal scale 1.1x"), FMath::IsNearlyEqual(R.BurstScale, 1.1f, 1e-4f));
    TestTrue(TEXT("lethal delay 0.35s"), FMath::IsNearlyEqual(R.DelayS, 0.35f, 1e-4f));
    TestNotEqual(TEXT("non-reactive sakura excluded"), R.HotspotId, FString(TEXT("hs-marm-sakura-nw")));
  }

  // Reduced motion: ZERO automatic combat reactions, ZERO light pulses on manual click, gentle 0.5x burst + SFX
  TestEqual(TEXT("reducedMotion suppresses lethal combat reaction"),
            S08DioramaHotspots::EvaluateCombatImpact(Set, FVector(0.0, 0.0, 0.0), 5, true, true, Reactions), 0);
  TArray<FS08DioramaHotspotState> States;
  const FS08DioramaClickResult RedClick = S08DioramaHotspots::EvaluateClick(
      Set, States, FVector2D(0.0, -395.0), FVector2D(469.7, 312.7), 10.0, 0, /*bReducedMotion=*/true);
  TestTrue(TEXT("reducedMotion manual click still triggers gentle burst"), RedClick.bTriggered && RedClick.bReducedMotion);
  TestTrue(TEXT("reducedMotion burst scale 0.5x"), FMath::IsNearlyEqual(RedClick.BurstScale, 0.5f, 1e-4f));
  TestEqual(TEXT("reducedMotion ZERO light pulses"), RedClick.LightPulses.Num(), 0);
  TestTrue(TEXT("reducedMotion still plays SFX"), RedClick.SfxEvents.Num() == 1 &&
                                                     RedClick.SfxEvents[0].BankId == TEXT("DIO-ARCANE-CHIME"));
  return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FS08DioramaHotspotsLightPulseTest, "Unmatched.S08.DioramaHotspots.LightPulse",
                                 EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)
bool FS08DioramaHotspotsLightPulseTest::RunTest(const FString&) {
  // Smooth 0.08s attack + 0.57s decay envelope
  TestTrue(TEXT("t=0 starts at 0"),
           FMath::IsNearlyEqual(US08ConceptPasteAnimComponent::EvalLightPulseEnvelope(0.0, 0.65f, false), 0.0f, 1e-4f));
  TestTrue(TEXT("t=0.08 peaks at 1.0"),
           FMath::IsNearlyEqual(US08ConceptPasteAnimComponent::EvalLightPulseEnvelope(0.08, 0.65f, false), 1.0f, 1e-4f));
  const float MidDecay = US08ConceptPasteAnimComponent::EvalLightPulseEnvelope(0.365, 0.65f, false);
  TestTrue(TEXT("mid decay in (0, 1)"), MidDecay > 0.1f && MidDecay < 0.6f);
  TestTrue(TEXT("t>=0.65 returns to 0"),
           FMath::IsNearlyEqual(US08ConceptPasteAnimComponent::EvalLightPulseEnvelope(0.65, 0.65f, false), 0.0f, 1e-4f));
  TestTrue(TEXT("static bench peak always 1.0"),
           FMath::IsNearlyEqual(US08ConceptPasteAnimComponent::EvalLightPulseEnvelope(99.0, 0.65f, true), 1.0f, 1e-4f));

  // Component TriggerLightPulse + clamp <= 1.6x
  US08ConceptPasteAnimComponent* Anim = NewObject<US08ConceptPasteAnimComponent>();
  Anim->TriggerLightPulse(TEXT("lantern-w"), 2.5f, 0.65f, false);  // requests 2.5x -> clamped to 1.6x!
  TestTrue(TEXT("clamped <= 1.6x at peak"),
           FMath::IsNearlyEqual(Anim->PulseMultiplierFor(TEXT("lantern-w"), 0.08), 1.6f, 1e-4f));
  TestTrue(TEXT("returns to 1.0x after duration"),
           FMath::IsNearlyEqual(Anim->PulseMultiplierFor(TEXT("lantern-w"), 0.70), 1.0f, 1e-4f));
  TestTrue(TEXT("unrelated light unaffected"),
           FMath::IsNearlyEqual(Anim->PulseMultiplierFor(TEXT("lantern-e"), 0.08), 1.0f, 1e-4f));
  Anim->TriggerLightPulse(TEXT("portal-glow"), 1.35f, 0.65f, true);
  TestTrue(TEXT("static bench peak holds +35%"),
           FMath::IsNearlyEqual(Anim->PulseMultiplierFor(TEXT("portal-glow"), 50.0), 1.35f, 1e-4f));
  Anim->ClearLightPulses();
  TestTrue(TEXT("ClearLightPulses resets to 1.0x"),
           FMath::IsNearlyEqual(Anim->PulseMultiplierFor(TEXT("portal-glow"), 50.0), 1.0f, 1e-4f));
  return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FS08DioramaHotspotsAmbience29Test, "Unmatched.S08.DioramaHotspots.AmbienceAndAudio29",
                                 EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)
bool FS08DioramaHotspotsAmbience29Test::RunTest(const FString&) {
  struct FMapCase {
    const TCHAR* Slug;
    const TCHAR* MapKey;
    const TCHAR* MusicKey;
  };
  static const FMapCase All29[] = {
      {TEXT("marmoreal"), TEXT("MARMOREAL"), TEXT("MARMOREAL")},
      {TEXT("sarpedon"), TEXT("SARPEDON"), TEXT("SARPEDON")},
      {TEXT("baskerville-manor"), TEXT("BASKERVILLEMANOR"), TEXT("BASKERVILLEMANOR")},
      {TEXT("sherwood-forest"), TEXT("SHERWOODFOREST"), TEXT("SHERWOODFOREST")},
      {TEXT("soho"), TEXT("SOHO"), TEXT("SOHO")},
      {TEXT("azuchi-castle"), TEXT("AZUCHICASTLE"), TEXT("MARMOREAL")},
      {TEXT("venice"), TEXT("VENICE"), TEXT("SOHO")},
      {TEXT("globe-theatre"), TEXT("GLOBETHEATRE"), TEXT("SOHO")},
      {TEXT("yukon"), TEXT("YUKON"), TEXT("SHERWOODFOREST")},
      {TEXT("yukon-1900"), TEXT("YUKON1900"), TEXT("SHERWOODFOREST")},
      {TEXT("heorot"), TEXT("HEOROT"), TEXT("SARPEDON")},
      {TEXT("hanging-gardens"), TEXT("HANGINGGARDENS"), TEXT("MARMOREAL")},
      {TEXT("king-solomons-mine"), TEXT("KINGSOLOMONSMINE"), TEXT("SARPEDON")},
      {TEXT("raptor-paddock"), TEXT("RAPTORPADDOCK"), TEXT("SARPEDON")},
      {TEXT("t-rex-paddock"), TEXT("TREXPADDOCK"), TEXT("SARPEDON")},
      {TEXT("hells-kitchen"), TEXT("HELLSKITCHEN"), TEXT("SOHO")},
      {TEXT("helicarrier"), TEXT("HELICARRIER"), TEXT("SARPEDON")},
      {TEXT("navy-pier"), TEXT("NAVYPIER"), TEXT("SOHO")},
      {TEXT("sanctum-sanctorum"), TEXT("SANCTUMSANCTORUM"), TEXT("BASKERVILLEMANOR")},
      {TEXT("the-raft"), TEXT("THERAFT"), TEXT("BASKERVILLEMANOR")},
      {TEXT("kaer-morhen"), TEXT("KAERMORHEN"), TEXT("BASKERVILLEMANOR")},
      {TEXT("fayrlund-forest"), TEXT("FAYRLUNDFOREST"), TEXT("SHERWOODFOREST")},
      {TEXT("streets-of-novigrad"), TEXT("STREETSOFNOVIGRAD"), TEXT("SOHO")},
      {TEXT("naglfar"), TEXT("NAGLFAR"), TEXT("SARPEDON")},
      {TEXT("sunnydale-high"), TEXT("SUNNYDALEHIGH"), TEXT("BASKERVILLEMANOR")},
      {TEXT("the-bronze"), TEXT("THEBRONZE"), TEXT("SOHO")},
      {TEXT("santas-workshop"), TEXT("SANTASWORKSHOP"), TEXT("SHERWOODFOREST")},
      {TEXT("mcminnville-or"), TEXT("MCMINNVILLEOR"), TEXT("BASKERVILLEMANOR")},
      {TEXT("point-pleasant"), TEXT("POINTPLEASANT"), TEXT("BASKERVILLEMANOR")},
  };

  for (const FMapCase& M : All29) {
    const FString Key = S08Ambience::MapKeyOf(M.Slug);
    TestEqual(FString::Printf(TEXT("MapKeyOf(%s)"), M.Slug), Key, FString(M.MapKey));
    TestEqual(FString::Printf(TEXT("SlugOf(%s)"), M.MapKey), S08DioramaHotspots::SlugOf(M.MapKey), FString(M.Slug));
    const FString Music = S08Ambience::MusicKeyOf(Key);
    TestEqual(FString::Printf(TEXT("MusicKeyOf(%s)"), M.MapKey), Music, FString(M.MusicKey));
    TestNotNull(FString::Printf(TEXT("MUS-MAP-%s-L1 exists in audio bank"), *Music),
                S08AudioBank::Find(FString::Printf(TEXT("MUS-MAP-%s-L1"), *Music)));

    const FS08AmbPlan Plan = S08Ambience::PlanFor(Key);
    TestTrue(FString::Printf(TEXT("%s has >= 1 bed"), M.MapKey), Plan.Beds.Num() >= 1);
    TestTrue(FString::Printf(TEXT("%s has >= 2 spots"), M.MapKey), Plan.Spots.Num() >= 2);
    for (const FString& Bed : Plan.Beds) {
      TestNotNull(FString::Printf(TEXT("%s bed %s in audio bank"), M.MapKey, *Bed), S08AudioBank::Find(Bed));
    }
    for (const FS08AmbSpot& Spot : Plan.Spots) {
      TestNotNull(FString::Printf(TEXT("%s spot %s in audio bank"), M.MapKey, *Spot.BankId),
                  S08AudioBank::Find(Spot.BankId));
      if (Spot.BankId.StartsWith(TEXT("DIO-"))) {
        TestTrue(FString::Printf(TEXT("%s DIO spot %s GainMul <= 0.35 (got %.2f)"), M.MapKey, *Spot.BankId,
                                 Spot.GainMul),
                 Spot.GainMul > 0.0f && Spot.GainMul <= 0.35f);
      }
    }
  }

  // TakeDueWeighted returns attenuated GainMul for DIO-* spots
  FS08AmbienceScheduler Sched(7);
  TArray<FString> Lines;
  Sched.Start(S08Ambience::PlanFor(TEXT("HELICARRIER")), 0, Lines);
  int32 DioHits = 0;
  for (int64 T = 0; T <= 300000; T += 500) {
    for (const FS08AmbDueSpot& Due : Sched.TakeDueWeighted(T, Lines)) {
      if (Due.BankId.StartsWith(TEXT("DIO-"))) {
        ++DioHits;
        TestTrue(TEXT("HELICARRIER DIO spot GainMul == 0.28"), FMath::IsNearlyEqual(Due.GainMul, 0.28f, 1e-4f));
      }
    }
  }
  TestTrue(TEXT("HELICARRIER scheduled DIO spots fired"), DioHits > 0);

  // All 31 DIO-* banks (2 variants each) and 10 AMB-DIORAMA-* beds registered in S08AudioBank
  for (const TCHAR* DioId : {TEXT("DIO-TORCH-FLARE"), TEXT("DIO-LANTERN-CLINK"), TEXT("DIO-CHIMNEY-PUFF"),
                             TEXT("DIO-WATER-SPLASH"), TEXT("DIO-BELL-TOLL"), TEXT("DIO-ELECTRIC-ZAP"),
                             TEXT("DIO-ARCANE-CHIME"), TEXT("DIO-WOOD-CREAK"), TEXT("DIO-BIRD-FLUTTER"),
                             TEXT("DIO-LEAF-GUST"), TEXT("DIO-SNOW-CRUNCH"), TEXT("DIO-GOLD-CLINK"),
                             TEXT("DIO-STEAM-HISS"), TEXT("DIO-NEON-BUZZ"), TEXT("DIO-UFO-HUM"),
                             TEXT("DIO-DINO-RUMBLE"), TEXT("DIO-GONG-SOFT"), TEXT("DIO-SHIP-BELL"),
                             TEXT("DIO-TARGET-THWACK"), TEXT("DIO-LUTE-CHORD"), TEXT("DIO-TURBINE-WHINE"),
                             TEXT("DIO-SLEIGH-BELLS"), TEXT("DIO-SCHOOL-BELL"), TEXT("DIO-CLUB-SYNTH"),
                             TEXT("DIO-ICE-CRACK"), TEXT("DIO-MOTH-FLUTTER"), TEXT("DIO-CAR-HORN-SHORT"),
                             TEXT("DIO-KLAXON-BEEP"), TEXT("DIO-WAR-HORN"), TEXT("DIO-WOLF-HOWL"),
                             TEXT("DIO-FAIR-CHIME")}) {
    const TArray<FString>* Variants = S08AudioBank::Find(DioId);
    TestTrue(FString(DioId) + TEXT(" has 2 variants"), Variants && Variants->Num() == 2);
  }
  for (const TCHAR* BedId : {TEXT("AMB-DIORAMA-WINTER"), TEXT("AMB-DIORAMA-CAVERN"), TEXT("AMB-DIORAMA-JUNGLE"),
                             TEXT("AMB-DIORAMA-SCIFI"), TEXT("AMB-DIORAMA-URBAN"), TEXT("AMB-DIORAMA-ARCANE"),
                             TEXT("AMB-DIORAMA-TAVERN"), TEXT("AMB-DIORAMA-HARBOR"), TEXT("AMB-DIORAMA-RURAL"),
                             TEXT("AMB-DIORAMA-CLUB")}) {
    const TArray<FString>* Variants = S08AudioBank::Find(BedId);
    TestTrue(FString(BedId) + TEXT(" registered"), Variants && Variants->Num() == 1);
  }

  // Per-match audio eviction covers /Audio/Amb/ and /Audio/Diorama/
  TestTrue(TEXT("IsPerMatchAudioAssetPath /Audio/Amb/"),
           US08AudioDirectorComponent::IsPerMatchAudioAssetPath(TEXT("/Game/Audio/Amb/SW_AMB_DIORAMA_WINTER.SW_AMB_DIORAMA_WINTER")));
  TestTrue(TEXT("IsPerMatchAudioAssetPath /Audio/Diorama/"),
           US08AudioDirectorComponent::IsPerMatchAudioAssetPath(TEXT("/Game/Audio/Diorama/SW_DIO_UFO_HUM_01.SW_DIO_UFO_HUM_01")));
  TestFalse(TEXT("UI sounds not evicted per match"),
            US08AudioDirectorComponent::IsPerMatchAudioAssetPath(TEXT("/Game/Audio/UI/SW_UI_SELECT.SW_UI_SELECT")));
  return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FS08DioramaHotspotsLiveTuneTest, "Unmatched.S08.DioramaHotspots.LiveTune",
                                 EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)
bool FS08DioramaHotspotsLiveTuneTest::RunTest(const FString&) {
  FS08LiveCommand Cmd;
  TArray<FString> Errors;
  TestTrue(TEXT("hotspot action parses"),
           FS08LiveCommand::Parse(TEXT("{\"seq\":1,\"action\":\"hotspot\",\"hotspot\":\"all\"}"), 1, Cmd, Errors));
  TestTrue(TEXT("action == Hotspot, hotspot == all"),
           Cmd.Action == ES08LiveAction::Hotspot && Cmd.Hotspot == TEXT("all") && Errors.IsEmpty());

  Errors.Reset();
  TestTrue(TEXT("hotspot clear parses"),
           FS08LiveCommand::Parse(TEXT("{\"seq\":2,\"action\":\"hotspot\",\"hotspot\":\"clear\"}"), 2, Cmd, Errors));
  TestTrue(TEXT("hotspot == clear"), Cmd.Action == ES08LiveAction::Hotspot && Cmd.Hotspot == TEXT("clear"));

  Errors.Reset();
  TestTrue(TEXT("shot with hotspot parses"),
           FS08LiveCommand::Parse(
               TEXT("{\"seq\":3,\"action\":\"shot\",\"views\":\"K1\",\"out\":\"C:/tmp/out\",\"hotspot\":\"all\"}"),
               3, Cmd, Errors));
  TestTrue(TEXT("shot hotspot == all"), Cmd.Action == ES08LiveAction::Shot && Cmd.Hotspot == TEXT("all"));
  return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FS08DioramaHotspotsShipped29Test, "Unmatched.S08.DioramaHotspots.ShippedConfigs29",
                                 EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)
bool FS08DioramaHotspotsShipped29Test::RunTest(const FString&) {
  bool bOverride = false;
  const FString Dir = S08DioramaHotspots::ResolveDir(bOverride);
  static const TCHAR* Slugs[] = {
      TEXT("marmoreal"),       TEXT("sarpedon"),            TEXT("baskerville-manor"), TEXT("sherwood-forest"),
      TEXT("soho"),            TEXT("azuchi-castle"),       TEXT("venice"),            TEXT("globe-theatre"),
      TEXT("yukon"),           TEXT("yukon-1900"),          TEXT("heorot"),            TEXT("hanging-gardens"),
      TEXT("king-solomons-mine"), TEXT("raptor-paddock"),   TEXT("t-rex-paddock"),     TEXT("hells-kitchen"),
      TEXT("helicarrier"),     TEXT("navy-pier"),           TEXT("sanctum-sanctorum"), TEXT("the-raft"),
      TEXT("kaer-morhen"),     TEXT("fayrlund-forest"),     TEXT("streets-of-novigrad"), TEXT("naglfar"),
      TEXT("sunnydale-high"),  TEXT("the-bronze"),          TEXT("santas-workshop"),   TEXT("mcminnville-or"),
      TEXT("point-pleasant"),
  };
  int32 TotalHotspots = 0;
  for (const TCHAR* Slug : Slugs) {
    const FString Path = S08DioramaHotspots::FileFor(Dir, Slug);
    if (!TestTrue(FString::Printf(TEXT("%s file exists (%s)"), Slug, *Path), FPaths::FileExists(Path))) continue;
    FS08DioramaHotspotSet Set;
    TArray<FString> Errors;
    if (!TestTrue(FString::Printf(TEXT("%s parses: %s"), Slug, *FString::Join(Errors, TEXT(" | "))),
                  Set.LoadFile(Path, Errors))) {
      continue;
    }
    TestEqual(FString::Printf(TEXT("%s has 4 hotspots"), Slug), Set.Hotspots.Num(), 4);
    TotalHotspots += Set.Hotspots.Num();
    for (const FS08DioramaHotspotSpec& H : Set.Hotspots) {
      TestFalse(FString::Printf(TEXT("%s/%s center outside frame guard"), Slug, *H.Id),
                S08DioramaHotspots::IsInsideFrameGuard(FVector2D(H.Loc.X, H.Loc.Y), Set.FrameHalf));
      if (!H.SfxBankId.IsEmpty()) {
        TestNotNull(FString::Printf(TEXT("%s/%s sfx %s in bank"), Slug, *H.Id, *H.SfxBankId),
                    S08AudioBank::Find(H.SfxBankId));
      }
      if (!H.Combo.SfxBankId.IsEmpty()) {
        TestNotNull(FString::Printf(TEXT("%s/%s combo sfx %s in bank"), Slug, *H.Id, *H.Combo.SfxBankId),
                    S08AudioBank::Find(H.Combo.SfxBankId));
      }
      if (!H.Combo.SecondarySfxBankId.IsEmpty()) {
        TestNotNull(FString::Printf(TEXT("%s/%s secondary sfx %s in bank"), Slug, *H.Id, *H.Combo.SecondarySfxBankId),
                    S08AudioBank::Find(H.Combo.SecondarySfxBankId));
      }
      if (!H.Combo.ChainHotspotId.IsEmpty()) {
        TestNotNull(FString::Printf(TEXT("%s/%s chain target %s exists"), Slug, *H.Id, *H.Combo.ChainHotspotId),
                    Set.FindById(H.Combo.ChainHotspotId));
      }
    }
  }
  TestEqual(TEXT("total shipped hotspots == 116"), TotalHotspots, 116);
  return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FS08DioramaHotspotsRay3DParallaxTest,
                                 "Unmatched.S08.DioramaHotspots.Ray3DParallax",
                                 EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)
bool FS08DioramaHotspotsRay3DParallaxTest::RunTest(const FString&) {
  // Reproduces real Sarpedon elevated bow-deck hotspot (Z=130 UU, R=64 UU) from K1 -55 deg camera:
  // A Z=0 plane intersection misses by ~118.5 UU (1.85x radius!), whereas HitTestRay hits dead-center (0.0 UU)!
  FS08DioramaHotspotSet Set;
  Set.MapSlug = TEXT("sarpedon");
  Set.FrameHalf = FVector2D(469.7, 312.7);
  FS08DioramaHotspotSpec Bow;
  Bow.Id = TEXT("hs-sarp-bow-deck");
  Bow.Loc = FVector(-645.0, 145.0, 130.0);
  Bow.RadiusUU = 64.0f;
  Bow.BurstSystem = TEXT("/Game/EnvKit/FX/Diorama/Bursts/NS_Burst_SmokePuff");
  Bow.SfxBankId = TEXT("DIO-WOOD-CREAK");
  Set.Hotspots.Add(Bow);

  // K1 camera at distance 2714.626, pitch -55 deg, yaw -90 deg
  const double Dist = 2714.626;
  const FVector CamPos(0.0, Dist * FMath::Cos(FMath::DegreesToRadians(55.0)),
                       Dist * FMath::Sin(FMath::DegreesToRadians(55.0)));
  const FVector RayToBow = (Bow.Loc - CamPos).GetSafeNormal();

  bool bBlocked = false;
  const int32 HitIdx = S08DioramaHotspots::HitTestRay(Set, CamPos, RayToBow, Set.FrameHalf, &bBlocked);
  TestFalse(TEXT("elevated bow ray not blocked by frame"), bBlocked);
  TestEqual(TEXT("3D raycast hits elevated Z=130 hotspot dead-center"), HitIdx, 0);

  // Board playfield ray MUST still be strictly blocked by the Z=0 frame guard!
  const FVector RayToBoard = (FVector(0.0, 0.0, 0.0) - CamPos).GetSafeNormal();
  const int32 BoardHit = S08DioramaHotspots::HitTestRay(Set, CamPos, RayToBoard, Set.FrameHalf, &bBlocked);
  TestEqual(TEXT("board ray misses hotspots"), BoardHit, INDEX_NONE);
  TestTrue(TEXT("board ray strictly blocked by Z=0 frame guard"), bBlocked);
  return true;
}

#endif  // WITH_AUTOMATION_TESTS
