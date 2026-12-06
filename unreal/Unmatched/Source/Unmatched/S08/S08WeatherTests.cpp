// 29-Map Dynamic Weather System automation tests (docs/art-pipeline/WEATHER-SYSTEM-PLAN.md §3, §5, §6):
//   Unmatched.S08.Weather.Profiles             - real Config/ArtBoards/S08WeatherProfiles.json (all 29 maps, 8 presets,
//                                                5 anomalies, all 22 WTH-* audio banks, guardrails, enclosure specs);
//   Unmatched.S08.Weather.Determinism          - FCrc::StrCrc32(GameId|MapSlug) match seeding, user clear/off/auto modes,
//                                                -S08Weather= CLI override, alias/profileId resolution;
//   Unmatched.S08.Weather.SafetyAndEnclosure   - bReducedMotion & bFrozen strictly force flash==0, indoor_windowed canopy=0
//                                                + LPF active + thunder LPF <= 900 Hz, underground canopy=0 + precip=0 +
//                                                flash==0 + LPF, thunder delay bounds [435..2755] ms, Final Stand +20%
//                                                boost, 4s smooth blend, 20s subtitle throttle, ARTPREVIEW trace line;
//   Unmatched.S08.Weather.LiveTuneAndAudio     - LiveTune {"action":"weather",...} parsing (valid + refused fields) and
//                                                US08AudioDirectorComponent weather bed/thunder/duck/cleanup API.
//
// Run: UnrealEditor-Cmd.exe Unmatched.uproject -ExecCmds="Automation RunTests Unmatched.S08.Weather; Quit" -unattended -nullrhi
#if WITH_AUTOMATION_TESTS

#include "Dom/JsonObject.h"
#include "Engine/Engine.h"
#include "Engine/World.h"
#include "GameFramework/Actor.h"
#include "Components/SceneComponent.h"
#include "Misc/AutomationTest.h"
#include "Misc/Crc.h"
#include "S08AudioBank.h"
#include "S08AudioDirectorComponent.h"
#include "S08ConceptPaste.h"
#include "S08Contracts.h"
#include "S08LiveTune.h"
#include "S08TraceLog.h"
#include "S08Weather.h"
#include "S08WeatherSwitcher.h"

namespace S08WeatherTest {

bool LoadRealProfiles(FS08WeatherProfiles& OutProfiles, TArray<FString>& OutErrors) {
  return OutProfiles.LoadFile(S08Weather::DefaultPath(), OutErrors);
}

}  // namespace S08WeatherTest

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FS08WeatherProfilesTest,
                                 "Unmatched.S08.Weather.Profiles",
                                 EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)
bool FS08WeatherProfilesTest::RunTest(const FString&) {
  FS08WeatherProfiles Profiles;
  TArray<FString> Errors;
  const bool bLoaded = S08WeatherTest::LoadRealProfiles(Profiles, Errors);
  if (!bLoaded) {
    for (const FString& Err : Errors) AddError(FString::Printf(TEXT("S08WeatherProfiles.json: %s"), *Err));
  }
  TestTrue(TEXT("real S08WeatherProfiles.json loads without errors"), bLoaded && Errors.IsEmpty());
  TestEqual(TEXT("schema matches"), Profiles.Schema, FString(S08WeatherSpec::Schema));
  TestEqual(TEXT("8 canonical presets"), Profiles.Presets.Num(), 8);
  TestEqual(TEXT("6 signature anomalies (incl. mothman_crimson)"), Profiles.Anomalies.Num(), 6);
  TestEqual(TEXT("all 29 maps present"), Profiles.Maps.Num(), 29);

  for (const TCHAR* PresetId : {TEXT("clear"), TEXT("overcast_breeze"), TEXT("light_rain"), TEXT("thunderstorm"),
                                TEXT("snowfall"), TEXT("blizzard"), TEXT("heavy_fog"), TEXT("anomaly")}) {
    TestTrue(FString(TEXT("preset present: ")) + PresetId, Profiles.FindPreset(PresetId) != nullptr);
  }

  // Verify enclosure distribution and per-enclosure invariants across all 29 maps.
  int32 OutdoorCount = 0;
  int32 SemiOpenCount = 0;
  int32 IndoorWindowedCount = 0;
  int32 UndergroundCount = 0;
  for (const TPair<FString, FS08WeatherMapSpec>& Pair : Profiles.Maps) {
    const FS08WeatherMapSpec& M = Pair.Value;
    TestTrue(M.Slug + TEXT(" has allowed presets"), M.Allowed.Num() > 0);
    TestTrue(M.Slug + TEXT(" default preset exists"), Profiles.FindPreset(M.DefaultPreset) != nullptr);
    TestTrue(M.Slug + TEXT(" frameHalf positive"), M.FrameHalf.X > 100.0 && M.FrameHalf.Y > 100.0);
    for (const FString& AllowedId : M.Allowed) {
      TestTrue(FString::Printf(TEXT("%s allowed preset %s exists"), *M.Slug, *AllowedId),
               Profiles.FindPreset(AllowedId) != nullptr);
    }
    switch (M.Enclosure) {
      case ES08WeatherEnclosure::Outdoor:
        ++OutdoorCount;
        TestTrue(M.Slug + TEXT(" outdoor allows board canopy"), S08Weather::IsCanopyPrecipitationAllowed(M.Enclosure));
        break;
      case ES08WeatherEnclosure::SemiOpen:
        ++SemiOpenCount;
        TestTrue(M.Slug + TEXT(" semi_open LPF > 0"), S08Weather::EffectiveLpfHz(M) > 1000.0f);
        break;
      case ES08WeatherEnclosure::IndoorWindowed:
        ++IndoorWindowedCount;
        TestFalse(M.Slug + TEXT(" indoor_windowed forbids board canopy"), M.bAllowBoardCanopy);
        TestFalse(M.Slug + TEXT(" indoor_windowed canopy helper false"),
                  S08Weather::IsCanopyPrecipitationAllowed(M.Enclosure));
        TestTrue(M.Slug + TEXT(" indoor_windowed has >= 1 validated windowSlot"), M.WindowSlots.Num() >= 1);
        TestTrue(M.Slug + TEXT(" indoor_windowed LPF in [1000, 1800] Hz"),
                 S08Weather::EffectiveLpfHz(M) >= 1000.0f && S08Weather::EffectiveLpfHz(M) <= 1800.0f);
        break;
      case ES08WeatherEnclosure::Underground:
        ++UndergroundCount;
        TestFalse(M.Slug + TEXT(" underground forbids board canopy"), M.bAllowBoardCanopy);
        TestFalse(M.Slug + TEXT(" underground forbids precipitation"), M.bAllowPrecipitation);
        TestFalse(M.Slug + TEXT(" underground forbids lightning flash"), M.bAllowLightningFlash);
        TestTrue(M.Slug + TEXT(" underground LPF in [800, 1400] Hz"),
                 S08Weather::EffectiveLpfHz(M) >= 800.0f && S08Weather::EffectiveLpfHz(M) <= 1400.0f);
        break;
    }

    // Every audio override bank referenced by this map must exist in S08AudioBank.
    for (const TPair<FString, FS08WeatherAudioOverride>& Ovr : M.AudioOverrides) {
      for (const FString& BankId : Ovr.Value.Beds) {
        TestTrue(FString::Printf(TEXT("%s override bed %s in S08AudioBank"), *M.Slug, *BankId),
                 S08AudioBank::Find(BankId) != nullptr);
      }
      for (const FS08WeatherAudioSpot& Spot : Ovr.Value.Spots) {
        TestTrue(FString::Printf(TEXT("%s override spot %s in S08AudioBank"), *M.Slug, *Spot.BankId),
                 S08AudioBank::Find(Spot.BankId) != nullptr);
      }
    }
  }
  TestEqual(TEXT("21 outdoor maps"), OutdoorCount, 21);
  TestEqual(TEXT("4 semi_open maps (baskerville-manor, globe-theatre, heorot, the-raft)"), SemiOpenCount, 4);
  TestEqual(TEXT("3 indoor_windowed maps (sanctum-sanctorum, the-bronze, santas-workshop)"), IndoorWindowedCount, 3);
  TestEqual(TEXT("1 underground map (king-solomons-mine)"), UndergroundCount, 1);

  // Round-2 enclosure & spatial mask checks.
  const FS08WeatherMapSpec* Heorot = Profiles.FindMap(TEXT("heorot"));
  TestTrue(TEXT("heorot is semi_open with dry indoor hall (allowBoardCanopy=false)"),
           Heorot != nullptr && Heorot->Enclosure == ES08WeatherEnclosure::SemiOpen && !Heorot->bAllowBoardCanopy);
  const FS08WeatherMapSpec* TheRaft = Profiles.FindMap(TEXT("the-raft"));
  TestTrue(TEXT("the-raft is semi_open with ocean waterBounds"),
           TheRaft != nullptr && TheRaft->Enclosure == ES08WeatherEnclosure::SemiOpen && TheRaft->bHasWater &&
               TheRaft->WaterBounds.Num() >= 1);
  const FS08WeatherMapSpec* Baskerville = Profiles.FindMap(TEXT("baskerville-manor"));
  TestTrue(TEXT("baskerville-manor restricts precipEdges to west/south and left-half canopyMaxX"),
           Baskerville != nullptr && Baskerville->bHasPrecipEdges && Baskerville->PrecipEdges.Contains(TEXT("west")) &&
               Baskerville->PrecipEdges.Contains(TEXT("south")) && !Baskerville->PrecipEdges.Contains(TEXT("east")) &&
               !Baskerville->PrecipEdges.Contains(TEXT("north")) && Baskerville->bHasCanopyMaxX &&
               Baskerville->CanopyMaxX <= 0.0f);
  const FS08WeatherMapSpec* Raptor = Profiles.FindMap(TEXT("raptor-paddock"));
  TestTrue(TEXT("raptor-paddock has windDirOverride matching baked jungle rain"),
           Raptor != nullptr && Raptor->bHasWindDirOverride);
  const FS08WeatherMapSpec* PointPleasantMap = Profiles.FindMap(TEXT("point-pleasant"));
  TestTrue(TEXT("point-pleasant uses dedicated mothman_crimson anomaly"),
           PointPleasantMap != nullptr && PointPleasantMap->AnomalyVariant == TEXT("mothman_crimson"));

  // Special board checks: Sarpedon lit3d, T2-LG wide maps.
  const FS08WeatherMapSpec* Sarpedon = Profiles.FindMap(TEXT("sarpedon"));
  TestTrue(TEXT("sarpedon found and lit3d"), Sarpedon != nullptr && Sarpedon->Mode == TEXT("lit3d") && Sarpedon->bHasWater);
  const FS08WeatherMapSpec* McMinnville = Profiles.FindMap(TEXT("mcminnville-or"));
  const FS08WeatherMapSpec* PointPleasant = Profiles.FindMap(TEXT("point-pleasant"));
  TestTrue(TEXT("mcminnville-or uses T2-LG wide frameHalf"),
           McMinnville != nullptr && McMinnville->FrameHalf.X > 550.0 && McMinnville->FrameHalf.Y > 380.0);
  TestTrue(TEXT("point-pleasant uses T2-LG wide frameHalf"),
           PointPleasant != nullptr && PointPleasant->FrameHalf.X > 550.0 && PointPleasant->FrameHalf.Y > 380.0);

  // Verify guardrails + all referenced WTH-* banks across every preset and anomaly.
  auto CheckPreset = [&](const FS08WeatherPresetSpec& P, const FString& Kind) {
    TestTrue(Kind + TEXT(" flashPeak <= 0.35"), P.Lightning.FlashPeak <= S08WeatherSpec::MaxFlashPeak + 1e-4f);
    TestTrue(Kind + TEXT(" flashDuration <= 0.18"), P.Lightning.FlashDurationS <= S08WeatherSpec::MaxFlashDurationS + 1e-4f);
    if (P.Lightning.bEnabled) {
      TestTrue(Kind + TEXT(" minInterval >= 12.0"), P.Lightning.MinIntervalS >= S08WeatherSpec::MinLightningIntervalS - 1e-4f);
      TestTrue(Kind + TEXT(" thunderClose bank registered"), S08AudioBank::Find(P.Audio.ThunderClose) != nullptr);
      TestTrue(Kind + TEXT(" thunderDist bank registered"), S08AudioBank::Find(P.Audio.ThunderDist) != nullptr);
    }
    TestTrue(Kind + TEXT(" fogStartDistance >= 2400"), P.Lighting.FogStartDistanceUU >= S08WeatherSpec::MinFogStartDistanceUU - 1e-3f);
    for (const FS08WeatherVfxLayer& L : P.Vfx) {
      TestTrue(Kind + TEXT(" canopyAlphaMax <= 0.30"), L.CanopyAlphaMax <= S08WeatherSpec::MaxCanopyAlphaSnow + 1e-4f);
    }
    for (const FString& Id : P.Audio.Beds) {
      TestTrue(FString::Printf(TEXT("%s bed %s in S08AudioBank"), *Kind, *Id), S08AudioBank::Find(Id) != nullptr);
    }
    for (const FString& Id : P.Audio.IndoorBeds) {
      TestTrue(FString::Printf(TEXT("%s indoorBed %s in S08AudioBank"), *Kind, *Id), S08AudioBank::Find(Id) != nullptr);
    }
    for (const FString& Id : P.Audio.UndergroundBeds) {
      TestTrue(FString::Printf(TEXT("%s undergroundBed %s in S08AudioBank"), *Kind, *Id), S08AudioBank::Find(Id) != nullptr);
    }
    for (const FS08WeatherAudioSpot& Spot : P.Audio.Spots) {
      TestTrue(FString::Printf(TEXT("%s spot %s in S08AudioBank"), *Kind, *Spot.BankId), S08AudioBank::Find(Spot.BankId) != nullptr);
    }
  };
  for (const TPair<FString, FS08WeatherPresetSpec>& Pair : Profiles.Presets) {
    CheckPreset(Pair.Value, FString(TEXT("preset:")) + Pair.Key);
  }
  for (const TPair<FString, FS08WeatherPresetSpec>& Pair : Profiles.Anomalies) {
    CheckPreset(Pair.Value, FString(TEXT("anomaly:")) + Pair.Key);
  }

  // Verify all 23 WTH-* banks (incl. WTH-ANOMALY-MOTHMAN) are registered in S08AudioBank.
  for (const TCHAR* BankId : {TEXT("WTH-WIND-BREEZE"), TEXT("WTH-WIND-STORM"), TEXT("WTH-RAIN-LIGHT"),
                              TEXT("WTH-RAIN-HEAVY"), TEXT("WTH-RAIN-ROOF"), TEXT("WTH-RAIN-GLASS"),
                              TEXT("WTH-RAIN-FOREST"), TEXT("WTH-RAIN-URBAN"), TEXT("WTH-RAIN-WATER"),
                              TEXT("WTH-RAIN-METAL"), TEXT("WTH-FOG-LOW"), TEXT("WTH-SNOW-SOFT"),
                              TEXT("WTH-BLIZZARD-HOWL"), TEXT("WTH-UNDERGROUND-DRIP"), TEXT("WTH-ABYSS-PRESSURE"),
                              TEXT("WTH-ANOMALY-HELLMOUTH"), TEXT("WTH-ANOMALY-UFO"), TEXT("WTH-ANOMALY-ARCANE"),
                              TEXT("WTH-ANOMALY-FROST"), TEXT("WTH-ANOMALY-MOTHMAN"), TEXT("WTH-THUNDER-CLOSE"),
                              TEXT("WTH-THUNDER-DIST"), TEXT("WTH-BLIZZARD-GUST")}) {
    const TArray<FString>* Assets = S08AudioBank::Find(BankId);
    TestTrue(FString(BankId) + TEXT(" registered in S08AudioBank"), Assets != nullptr && Assets->Num() > 0);
  }

  // Invalid JSON / wrong schema rejection.
  FS08WeatherProfiles Bad;
  TArray<FString> BadErr;
  TestFalse(TEXT("wrong schema refused"),
            Bad.LoadFromString(TEXT("{\"schema\":\"wrong/1\",\"presets\":{},\"maps\":{}}"), BadErr));
  TestTrue(TEXT("wrong schema reports error"), BadErr.Num() > 0);
  return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FS08WeatherDeterminismTest,
                                 "Unmatched.S08.Weather.Determinism",
                                 EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)
bool FS08WeatherDeterminismTest::RunTest(const FString&) {
  FS08WeatherProfiles Profiles;
  TArray<FString> Errors;
  if (!TestTrue(TEXT("profiles load"), S08WeatherTest::LoadRealProfiles(Profiles, Errors))) return false;

  // 1) Same GameId + MapSlug resolves identically every time with exact FCrc::StrCrc32 seed.
  const FString GameId = TEXT("match-cuid-987654");
  const FString MapSlug = TEXT("soho");
  const FS08WeatherMatchDecision A = S08Weather::ResolveMatchWeather(Profiles, MapSlug, GameId, TEXT("auto"), TEXT(""));
  const FS08WeatherMatchDecision B = S08Weather::ResolveMatchWeather(Profiles, MapSlug, GameId, TEXT("auto"), TEXT(""));
  const uint32 ExpectedSeed = FCrc::StrCrc32(*(GameId + TEXT("|") + MapSlug));
  TestEqual(TEXT("deterministic seed matches FCrc::StrCrc32(GameId|MapSlug)"), A.Seed, ExpectedSeed);
  TestEqual(TEXT("same GameId -> same seed"), A.Seed, B.Seed);
  TestEqual(TEXT("same GameId -> same preset"), A.PresetId, B.PresetId);
  TestEqual(TEXT("auto-seed source"), A.Source, FString(TEXT("auto-seed")));
  TestFalse(TEXT("not disabled in auto"), A.bDisabled);

  // 2) Across many distinct GameIds, picks always stay within Map.Allowed and vary across presets.
  const FS08WeatherMapSpec* Soho = Profiles.FindMap(MapSlug);
  TSet<FString> Seen;
  for (int32 I = 0; I < 64; ++I) {
    const FS08WeatherMatchDecision D =
        S08Weather::ResolveMatchWeather(Profiles, MapSlug, FString::Printf(TEXT("game-%d"), I), TEXT("auto"), TEXT(""));
    TestTrue(TEXT("seeded preset is in Soho.Allowed"), Soho && Soho->Allowed.Contains(D.PresetId));
    Seen.Add(D.PresetId);
  }
  TestTrue(TEXT("multiple allowed presets reached across GameIds"), Seen.Num() >= 2);

  // 3) UserWeatherMode clear vs off (P1-8: Clear = calm breeze only, no storms; Off = 100% disabled; CLI clear = pure clear).
  const FS08WeatherMatchDecision ClearMode =
      S08Weather::ResolveMatchWeather(Profiles, MapSlug, GameId, TEXT("clear"), TEXT(""));
  TestEqual(TEXT("user clear on outdoor map allows calm breeze only (no storm/rain/fog)"), ClearMode.PresetId,
            FString(TEXT("overcast_breeze")));
  TestTrue(TEXT("user clear uses gentle breeze intensity"),
           FMath::IsNearlyEqual(ClearMode.IntensityScale, S08WeatherSpec::ClearBreezeIntensityScale, 1e-3f));
  TestFalse(TEXT("user clear -> not disabled"), ClearMode.bDisabled);

  const FS08WeatherMatchDecision CliClear =
      S08Weather::ResolveMatchWeather(Profiles, MapSlug, GameId, TEXT("auto"), TEXT("clear"));
  TestEqual(TEXT("CLI clear stays pure zero-particle clear for -Bench"), CliClear.PresetId, FString(TEXT("clear")));

  const FS08WeatherMatchDecision OffMode =
      S08Weather::ResolveMatchWeather(Profiles, MapSlug, GameId, TEXT("off"), TEXT(""));
  TestEqual(TEXT("user off -> clear"), OffMode.PresetId, FString(TEXT("clear")));
  TestTrue(TEXT("user off -> disabled"), OffMode.bDisabled);
  TestEqual(TEXT("user off -> intensity 0"), OffMode.IntensityScale, 0.0f);

  // 4) CLI override wins over user setting.
  const FS08WeatherMatchDecision CliStorm =
      S08Weather::ResolveMatchWeather(Profiles, MapSlug, GameId, TEXT("off"), TEXT("thunderstorm"));
  TestEqual(TEXT("CLI thunderstorm beats user off"), CliStorm.PresetId, FString(TEXT("thunderstorm")));
  TestFalse(TEXT("CLI thunderstorm not disabled"), CliStorm.bDisabled);
  TestEqual(TEXT("CLI source"), CliStorm.Source, FString(TEXT("cli")));

  const FS08WeatherMatchDecision CliOff =
      S08Weather::ResolveMatchWeather(Profiles, MapSlug, GameId, TEXT("auto"), TEXT("off"));
  TestTrue(TEXT("CLI off disables weather"), CliOff.bDisabled && CliOff.PresetId == TEXT("clear"));

  const FS08WeatherMatchDecision CliAuto =
      S08Weather::ResolveMatchWeather(Profiles, MapSlug, GameId, TEXT("off"), TEXT("auto"));
  TestEqual(TEXT("CLI auto bypasses user off and uses GameId seed"), CliAuto.PresetId, A.PresetId);

  // 5) Command-line parser and profileId/alias lookup.
  TestEqual(TEXT("CliOverrideFromCommandLine parses -S08Weather=blizzard"),
            S08Weather::CliOverrideFromCommandLine(TEXT("-Bench -S08Weather=Blizzard -NoSound")),
            FString(TEXT("blizzard")));
  TestTrue(TEXT("CliOverrideFromCommandLine empty when absent"),
           S08Weather::CliOverrideFromCommandLine(TEXT("-Bench -NoSound")).IsEmpty());

  const FS08WeatherMapSpec* BaskervilleByProfile = Profiles.FindMap(TEXT("baskerville-manor-authored"));
  TestTrue(TEXT("profileId baskerville-manor-authored -> baskerville-manor"),
           BaskervilleByProfile != nullptr && BaskervilleByProfile->Slug == TEXT("baskerville-manor"));
  const FS08WeatherMapSpec* Yukon1900ByProfile = Profiles.FindMap(TEXT("yukon-1900-klondike"));
  TestTrue(TEXT("profileId yukon-1900-klondike -> yukon-1900 (not yukon)"),
           Yukon1900ByProfile != nullptr && Yukon1900ByProfile->Slug == TEXT("yukon-1900"));
  const FS08WeatherMapSpec* SarpedonByProfile = Profiles.FindMap(TEXT("sarpedon-original"));
  TestTrue(TEXT("profileId sarpedon-original -> sarpedon"),
           SarpedonByProfile != nullptr && SarpedonByProfile->Slug == TEXT("sarpedon"));
  return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FS08WeatherSafetyAndEnclosureTest,
                                 "Unmatched.S08.Weather.SafetyAndEnclosure",
                                 EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)
bool FS08WeatherSafetyAndEnclosureTest::RunTest(const FString&) {
  FS08WeatherProfiles Profiles;
  TArray<FString> Errors;
  if (!TestTrue(TEXT("profiles load"), S08WeatherTest::LoadRealProfiles(Profiles, Errors))) return false;

  // 1) Physical thunder delay bounds: Round(Clamp(DistKm, 0.15, 0.95) * 2900) ms.
  TestEqual(TEXT("thunder delay 0.15 km -> 435 ms"), S08Weather::ComputeThunderDelayMs(0.15f), 435);
  TestEqual(TEXT("thunder delay 0.50 km -> 1450 ms"), S08Weather::ComputeThunderDelayMs(0.50f), 1450);
  TestEqual(TEXT("thunder delay 0.95 km -> 2755 ms"), S08Weather::ComputeThunderDelayMs(0.95f), 2755);
  TestEqual(TEXT("thunder delay clamps below 0.15 km"), S08Weather::ComputeThunderDelayMs(0.01f), 435);
  TestEqual(TEXT("thunder delay clamps above 0.95 km"), S08Weather::ComputeThunderDelayMs(4.20f), 2755);

  // 2) Outdoor thunderstorm: lightning fires with flashPeak <= 0.35, skyPulse <= 1.50, minInterval >= 12s, valid thunder delay.
  {
    FS08WeatherController Ctrl;
    Ctrl.Configure(Profiles, TEXT("soho"), 4242u);
    Ctrl.SetTargetPreset(Profiles, TEXT("thunderstorm"), 4.0f, 1.0f, /*bInstant=*/true);
    int32 ThunderCount = 0;
    float MaxFlash = 0.0f;
    float MaxSky = 1.0f;
    double LastStrikeS = -100.0;
    double MinObservedInterval = 999.0;
    for (int32 Step = 0; Step < 2400; ++Step) {  // 120 s @ 20 Hz
      const double NowS = Step * 0.05;
      FS08WeatherFrameState St;
      Ctrl.Tick(0.05f, NowS, /*bReducedMotion=*/false, /*bFrozen=*/false, St);
      MaxFlash = FMath::Max(MaxFlash, St.WeatherFlash);
      MaxSky = FMath::Max(MaxSky, St.SkyIntensityMul);
      for (const FS08WeatherThunderEvent& Ev : St.ThunderEvents) {
        ++ThunderCount;
        TestTrue(TEXT("thunder delay in [435, 2755] ms"), Ev.DelayMs >= 435 && Ev.DelayMs <= 2755);
        TestFalse(TEXT("outdoor thunder not muffled"), Ev.bMuffled);
        TestTrue(TEXT("thunder bank registered"), S08AudioBank::Find(Ev.BankId) != nullptr);
        if (LastStrikeS >= 0.0) MinObservedInterval = FMath::Min(MinObservedInterval, NowS - LastStrikeS);
        LastStrikeS = NowS;
      }
    }
    TestTrue(TEXT("outdoor storm triggers >= 2 lightning strikes in 120s"), ThunderCount >= 2);
    TestTrue(TEXT("outdoor storm flash > 0 and <= 0.35"), MaxFlash > 0.01f && MaxFlash <= S08WeatherSpec::MaxFlashPeak + 1e-4f);
    TestTrue(TEXT("outdoor storm sky pulse <= 1.50"), MaxSky <= S08WeatherSpec::MaxSkyPulseMul + 1e-4f);
    TestTrue(TEXT("lightning min interval >= 12.0s"), MinObservedInterval >= S08WeatherSpec::MinLightningIntervalS - 0.1);
  }

  // 3) Photosensitivity guardrail (P1-1): bReducedMotion == true -> flash STRICTLY 0.0 even with SetForcedFlash,
  //    bSpawnArc == false, while audible thunder STILL schedules!
  {
    FS08WeatherController Ctrl;
    Ctrl.Configure(Profiles, TEXT("soho"), 4242u);
    Ctrl.SetTargetPreset(Profiles, TEXT("thunderstorm"), 4.0f, 1.0f, /*bInstant=*/true);
    Ctrl.SetForcedFlash(0.30f);
    for (int32 Step = 0; Step < 200; ++Step) {
      FS08WeatherFrameState St;
      Ctrl.Tick(0.1f, Step * 0.1, /*bReducedMotion=*/true, /*bFrozen=*/false, St);
      if (St.WeatherFlash != 0.0f) {
        AddError(FString::Printf(TEXT("bReducedMotion produced non-zero flash %.4f"), St.WeatherFlash));
        break;
      }
    }
    Ctrl.SetForcedFlash(-1.0f);
    int32 ReducedThunderCount = 0;
    bool bAnyArc = false;
    float ReducedMaxFlash = 0.0f;
    for (int32 Step = 0; Step < 1200; ++Step) {  // 120s
      FS08WeatherFrameState St;
      Ctrl.Tick(0.1f, 30.0 + Step * 0.1, /*bReducedMotion=*/true, /*bFrozen=*/false, St);
      ReducedMaxFlash = FMath::Max(ReducedMaxFlash, St.WeatherFlash);
      for (const FS08WeatherThunderEvent& Ev : St.ThunderEvents) {
        ++ReducedThunderCount;
        bAnyArc |= Ev.bSpawnArc;
      }
    }
    TestEqual(TEXT("bReducedMotion strictly flash == 0"), ReducedMaxFlash, 0.0f);
    TestFalse(TEXT("bReducedMotion spawns 0 lightning arcs"), bAnyArc);
    TestTrue(TEXT("bReducedMotion still plays audible thunder (>= 2 in 120s)"), ReducedThunderCount >= 2);

    // Round-3 P1-1 WCAG flicker guardrail: LanternFlickerMul MUST be locked to 1.0 under bReducedMotion!
    FS08WeatherFrameState StReduced, StNormal;
    Ctrl.Tick(0.1f, 200.0, /*bReducedMotion=*/true, /*bFrozen=*/false, StReduced);
    Ctrl.Tick(0.1f, 200.1, /*bReducedMotion=*/false, /*bFrozen=*/false, StNormal);
    TestEqual(TEXT("bReducedMotion locks LanternFlickerMul == 1.0 (0 synthesized flicker)"),
              StReduced.LanternFlickerMul, 1.0f);
    TestTrue(TEXT("normal storm allows LanternFlickerMul > 1.0"), StNormal.LanternFlickerMul > 1.10f);
  }

  // 4) Frozen guardrail (-Bench / -EnvFxFreeze): flash STRICTLY 0.0, 0 thunder, and 0 audio spots.
  {
    FS08WeatherController Ctrl;
    Ctrl.Configure(Profiles, TEXT("soho"), 4242u);
    Ctrl.SetTargetPreset(Profiles, TEXT("thunderstorm"), 4.0f, 1.0f, /*bInstant=*/true);
    Ctrl.SetForcedFlash(0.25f);
    int32 FrozenThunder = 0;
    int32 FrozenSpots = 0;
    float FrozenMaxFlash = 0.0f;
    for (int32 Step = 0; Step < 400; ++Step) {
      FS08WeatherFrameState St;
      Ctrl.Tick(0.1f, Step * 0.1, /*bReducedMotion=*/false, /*bFrozen=*/true, St);
      FrozenMaxFlash = FMath::Max(FrozenMaxFlash, St.WeatherFlash);
      FrozenThunder += St.ThunderEvents.Num();
      FrozenSpots += St.SpotEvents.Num();
    }
    TestEqual(TEXT("bFrozen strictly flash == 0"), FrozenMaxFlash, 0.0f);
    TestEqual(TEXT("bFrozen produces 0 thunder events"), FrozenThunder, 0);
    TestEqual(TEXT("bFrozen produces 0 spot events"), FrozenSpots, 0);
  }

  // 5) Indoor windowed (sanctum-sanctorum, the-bronze, santas-workshop): canopy=0, FogDrifts=0, Wetness=0, windowSlotsOnly, LPF active.
  for (const TCHAR* IndoorSlug : {TEXT("sanctum-sanctorum"), TEXT("the-bronze"), TEXT("santas-workshop")}) {
    const FS08WeatherPresetSpec ResolvedBliz = Profiles.ResolveEffectivePreset(IndoorSlug, TEXT("blizzard"));
    int32 IndoorFogOrWind = 0;
    for (const FS08WeatherVfxLayer& L : ResolvedBliz.Vfx) {
      if (L.System.Contains(TEXT("Fog"), ESearchCase::IgnoreCase) ||
          L.System.Contains(TEXT("WindDebris"), ESearchCase::IgnoreCase) ||
          L.System.Contains(TEXT("WindWisps"), ESearchCase::IgnoreCase)) {
        ++IndoorFogOrWind;
      }
    }
    TestEqual(FString(IndoorSlug) + TEXT(" indoor strips FogDrifts & WindDebris"), IndoorFogOrWind, 0);

    FS08WeatherController Ctrl;
    Ctrl.Configure(Profiles, IndoorSlug, 1001u);
    Ctrl.SetTargetPreset(Profiles, TEXT("thunderstorm"), 4.0f, 1.0f, /*bInstant=*/true);
    FS08WeatherFrameState St;
    Ctrl.Tick(0.1f, 1.0, /*bReducedMotion=*/false, /*bFrozen=*/false, St);
    TestFalse(FString(IndoorSlug) + TEXT(" forbids board canopy"), St.bAllowCanopyPrecipitation);
    TestTrue(FString(IndoorSlug) + TEXT(" windowSlotsOnly"), St.bWindowSlotsOnly);
    TestEqual(FString(IndoorSlug) + TEXT(" indoor WeatherWetness == 0"), St.WeatherWetness, 0.0f);
    TestEqual(FString(IndoorSlug) + TEXT(" indoor MistAdd == 0"), St.MistAdd, 0.0f);
    TestTrue(FString(IndoorSlug) + TEXT(" indoor suppresses surround mist tint"), St.bSuppressSurroundMistTint);
    TestTrue(FString(IndoorSlug) + TEXT(" muffled LPF active"), St.bMuffled);
    TestTrue(FString(IndoorSlug) + TEXT(" LPF in [1000, 1800] Hz"), St.LpfCutoffHz >= 1000.0f && St.LpfCutoffHz <= 1800.0f);
    const float ThunderLpf = S08Weather::EffectiveThunderLpfHz(Ctrl.GetMapSpec());
    TestTrue(FString(IndoorSlug) + TEXT(" thunder LPF <= 900 Hz"), ThunderLpf > 0.0f && ThunderLpf <= 900.0f);
  }

  // Round-3 P1-2: IndoorWindowed anomalies (sanctum-sanctorum arcane_maelstrom & the-bronze hellmouth_crimson) retain
  // >= 1 indoorWindowSafe spark/spore layer while still stripping FogDrifts & WindWisps!
  for (const TCHAR* AnomIndoorSlug : {TEXT("sanctum-sanctorum"), TEXT("the-bronze")}) {
    const FS08WeatherPresetSpec ResolvedAnom = Profiles.ResolveEffectivePreset(AnomIndoorSlug, TEXT("anomaly"));
    int32 WindowSafeCount = 0;
    int32 FogOrWindCount = 0;
    for (const FS08WeatherVfxLayer& L : ResolvedAnom.Vfx) {
      if (L.bIndoorWindowSafe) ++WindowSafeCount;
      if (L.System.Contains(TEXT("Fog"), ESearchCase::IgnoreCase) ||
          L.System.Contains(TEXT("WindDebris"), ESearchCase::IgnoreCase) ||
          L.System.Contains(TEXT("WindWisps"), ESearchCase::IgnoreCase)) {
        ++FogOrWindCount;
      }
    }
    TestTrue(FString(AnomIndoorSlug) + TEXT(" anomaly retains >= 1 indoorWindowSafe window-slot layer"),
             WindowSafeCount >= 1);
    TestEqual(FString(AnomIndoorSlug) + TEXT(" anomaly still strips FogDrifts & WindWisps indoors"),
              FogOrWindCount, 0);
  }

  // Round-3 P1-3: Yard-only semi_open globe-theatre suppresses surround gallery mist tint & mistAdd == 0.
  {
    FS08WeatherController CtrlG;
    CtrlG.Configure(Profiles, TEXT("globe-theatre"), 303u);
    CtrlG.SetTargetPreset(Profiles, TEXT("light_rain"), 0.0f, 1.0f, /*bInstant=*/true);
    FS08WeatherFrameState StG;
    CtrlG.Tick(0.1f, 1.0, false, false, StG);
    TestTrue(TEXT("globe-theatre suppresses surround gallery mist tint"), StG.bSuppressSurroundMistTint);
    TestEqual(TEXT("globe-theatre MistAdd == 0"), StG.MistAdd, 0.0f);
  }

  // 5b) Semi-open enclosures: heorot (dry hall -> canopy=0) vs the-raft (ocean deck -> canopy=1).
  {
    FS08WeatherController CtrlH;
    CtrlH.Configure(Profiles, TEXT("heorot"), 555u);
    CtrlH.SetTargetPreset(Profiles, TEXT("snowfall"), 0.0f, 1.0f, /*bInstant=*/true);
    FS08WeatherFrameState StH;
    CtrlH.Tick(0.1f, 1.0, false, false, StH);
    TestEqual(TEXT("heorot enclosure is semi_open"), StH.Enclosure, ES08WeatherEnclosure::SemiOpen);
    TestFalse(TEXT("heorot respects allowBoardCanopy=false"), StH.bAllowCanopyPrecipitation);

    FS08WeatherController CtrlR;
    CtrlR.Configure(Profiles, TEXT("the-raft"), 556u);
    CtrlR.SetTargetPreset(Profiles, TEXT("thunderstorm"), 0.0f, 1.0f, /*bInstant=*/true);
    FS08WeatherFrameState StR;
    CtrlR.Tick(0.1f, 1.0, false, false, StR);
    TestEqual(TEXT("the-raft enclosure is semi_open"), StR.Enclosure, ES08WeatherEnclosure::SemiOpen);
    TestTrue(TEXT("the-raft allows board canopy"), StR.bAllowCanopyPrecipitation);
  }

  // 6) Underground (king-solomons-mine): canopy=0, precip=0, ONLY bUndergroundSafe VFX, visual flash STRICTLY 0,
  //    AND muffled distant audio thunder STILL schedules (P0-2)!
  {
    const TCHAR* UgSlug = TEXT("king-solomons-mine");
    const FS08WeatherPresetSpec Resolved = Profiles.ResolveEffectivePreset(UgSlug, TEXT("thunderstorm"));
    TestFalse(TEXT("king-solomons-mine underground disables visual lightning"), Resolved.Lightning.bEnabled);
    TestEqual(TEXT("king-solomons-mine visual flashPeak == 0"), Resolved.Lightning.FlashPeak, 0.0f);
    TestTrue(TEXT("king-solomons-mine allows muffled audio thunder"), Resolved.Lightning.bAllowAudioThunder);
    int32 UnsafeVfx = 0;
    for (const FS08WeatherVfxLayer& L : Resolved.Vfx) {
      if (!L.bUndergroundSafe) ++UnsafeVfx;
    }
    TestEqual(TEXT("king-solomons-mine allows ONLY bUndergroundSafe VFX layers"), UnsafeVfx, 0);

    FS08WeatherController Ctrl;
    Ctrl.Configure(Profiles, UgSlug, 777u);
    Ctrl.SetTargetPreset(Profiles, TEXT("thunderstorm"), 4.0f, 1.0f, /*bInstant=*/true);
    Ctrl.SetForcedFlash(0.30f);
    FS08WeatherFrameState StForced;
    Ctrl.Tick(0.1f, 1.0, /*bReducedMotion=*/false, /*bFrozen=*/false, StForced);
    TestTrue(TEXT("king-solomons-mine underground flag"), StForced.bUnderground);
    TestFalse(TEXT("king-solomons-mine underground forbids canopy"), StForced.bAllowCanopyPrecipitation);
    TestTrue(TEXT("king-solomons-mine underground muffled"), StForced.bMuffled);
    TestEqual(TEXT("king-solomons-mine forced flash strictly 0"), StForced.WeatherFlash, 0.0f);

    Ctrl.SetForcedFlash(-1.0f);
    int32 UgThunderCount = 0;
    float UgMaxFlash = 0.0f;
    bool bUgAllMuffledNoArc = true;
    for (int32 Step = 0; Step < 1200; ++Step) {
      FS08WeatherFrameState St;
      Ctrl.Tick(0.1f, 2.0 + Step * 0.1, false, false, St);
      UgMaxFlash = FMath::Max(UgMaxFlash, St.WeatherFlash);
      for (const FS08WeatherThunderEvent& Ev : St.ThunderEvents) {
        ++UgThunderCount;
        if (!Ev.bMuffled || Ev.LpfCutoffHz <= 0.0f || Ev.LpfCutoffHz > 900.0f || Ev.bSpawnArc) {
          bUgAllMuffledNoArc = false;
        }
      }
    }
    TestEqual(TEXT("king-solomons-mine 120s visual flash strictly 0"), UgMaxFlash, 0.0f);
    TestTrue(TEXT("king-solomons-mine plays muffled distant thunder (>= 2 in 120s)"), UgThunderCount >= 2);
    TestTrue(TEXT("king-solomons-mine thunder strictly muffled <=900Hz with 0 arcs"), bUgAllMuffledNoArc);
  }

  // 6b) P0-1 Audio spots scheduler (yukon-1900 blizzard -> WTH-BLIZZARD-GUST & DIO-ICE-CRACK deterministic).
  {
    FS08WeatherController CtrlA, CtrlB;
    CtrlA.Configure(Profiles, TEXT("yukon-1900"), 8888u);
    CtrlB.Configure(Profiles, TEXT("yukon-1900"), 8888u);
    CtrlA.SetTargetPreset(Profiles, TEXT("blizzard"), 0.0f, 1.0f, /*bInstant=*/true);
    CtrlB.SetTargetPreset(Profiles, TEXT("blizzard"), 0.0f, 1.0f, /*bInstant=*/true);
    TArray<FString> BanksA, BanksB;
    for (int32 Step = 0; Step < 1200; ++Step) {  // 120s
      FS08WeatherFrameState StA, StB;
      CtrlA.Tick(0.1f, Step * 0.1, false, false, StA);
      CtrlB.Tick(0.1f, Step * 0.1, false, false, StB);
      for (const FS08WeatherSpotEvent& Ev : StA.SpotEvents) BanksA.Add(Ev.BankId);
      for (const FS08WeatherSpotEvent& Ev : StB.SpotEvents) BanksB.Add(Ev.BankId);
    }
    TestTrue(TEXT("blizzard fires WTH-BLIZZARD-GUST spot in 120s"), BanksA.Contains(TEXT("WTH-BLIZZARD-GUST")));
    TestEqual(TEXT("audio.spots schedule is 100% deterministic for same seed"), BanksA, BanksB);
  }

  // 7) Smooth preset transition (BlendS = 4.0s), smooth exit-to-clear crossfade (P1-2), & unclamped Final Stand +20% boost (P1-5).
  {
    FS08WeatherController Ctrl;
    Ctrl.Configure(Profiles, TEXT("marmoreal"), 99u);
    Ctrl.SetTargetPreset(Profiles, TEXT("light_rain"), 4.0f, 1.0f, /*bInstant=*/false);
    FS08WeatherFrameState Mid;
    Ctrl.Tick(2.0f, 2.0, false, false, Mid);
    TestTrue(TEXT("blend midpoint near 0.5"), FMath::IsNearlyEqual(Mid.BlendAlpha, 0.5f, 0.05f));
    FS08WeatherFrameState Full;
    Ctrl.Tick(2.5f, 4.5, false, false, Full);
    TestTrue(TEXT("blend finishes at 1.0"), FMath::IsNearlyEqual(Full.BlendAlpha, 1.0f, 0.01f));
    TestTrue(TEXT("base intensity near 1.0"), FMath::IsNearlyEqual(Full.EffectiveIntensity, 1.0f, 0.01f));

    Ctrl.SetFinalStand(true);
    FS08WeatherFrameState Boosted;
    for (int32 I = 0; I < 70; ++I) {
      Ctrl.Tick(0.1f, 5.0 + I * 0.1, false, false, Boosted);
    }
    TestTrue(TEXT("Final Stand raises EffectiveIntensity by +20% (to ~1.20)"),
             FMath::IsNearlyEqual(Boosted.EffectiveIntensity, 1.20f, 0.02f));
    TestTrue(TEXT("Final Stand raises AudioIntensity unclamped above 1.0 (~1.20)"),
             Boosted.AudioIntensity > 1.15f && Boosted.AudioIntensity <= 1.25f);

    // Smooth exit-to-clear: AudioBeds stay active at midpoint while ramping 1->0, then clear at end!
    Ctrl.SetFinalStand(false);
    Ctrl.SetTargetPreset(Profiles, TEXT("clear"), 4.0f, 1.0f, /*bInstant=*/false);
    FS08WeatherFrameState FadeMid;
    Ctrl.Tick(2.0f, 14.0, false, false, FadeMid);
    TestTrue(TEXT("exit-to-clear keeps AudioBeds during 4s crossfade"), FadeMid.AudioBeds.Num() > 0 && FadeMid.AudioIntensity > 0.2f);
    FS08WeatherFrameState FadeEnd;
    Ctrl.Tick(2.5f, 16.5, false, false, FadeEnd);
    TestEqual(TEXT("exit-to-clear empties AudioBeds after 4s"), FadeEnd.AudioBeds.Num(), 0);
    TestEqual(TEXT("exit-to-clear reaches AudioIntensity 0"), FadeEnd.AudioIntensity, 0.0f);
  }

  // 8) Subtitle throttle (>= 20s), deferred thunder subtitle (P1-4), & ARTPREVIEW trace formatting.
  {
    FS08WeatherController Ctrl;
    Ctrl.Configure(Profiles, TEXT("soho"), 11u);
    Ctrl.SetTargetPreset(Profiles, TEXT("light_rain"), 0.0f, 1.0f, /*bInstant=*/true);
    FS08WeatherFrameState S1;
    Ctrl.Tick(0.1f, 10.0, false, false, S1);
    TestEqual(TEXT("first preset change emits subtitle"), S1.SubtitleEventPreset, FString(TEXT("light_rain")));

    Ctrl.SetTargetPreset(Profiles, TEXT("thunderstorm"), 0.0f, 1.0f, /*bInstant=*/true);
    FS08WeatherFrameState S2;
    Ctrl.Tick(0.1f, 15.0, false, false, S2);
    TestTrue(TEXT("subtitle throttled within 20s window"), S2.SubtitleEventPreset.IsEmpty());

    Ctrl.SetTargetPreset(Profiles, TEXT("heavy_fog"), 0.0f, 1.0f, /*bInstant=*/true);
    FS08WeatherFrameState S3;
    Ctrl.Tick(0.1f, 35.0, false, false, S3);
    TestEqual(TEXT("subtitle allowed after >= 20s"), S3.SubtitleEventPreset, FString(TEXT("heavy_fog")));

    // Thunder subtitle is deferred onto Ev.bEmitSubtitle (never prematurely set on flash frame!).
    FS08WeatherController CtrlT;
    CtrlT.Configure(Profiles, TEXT("soho"), 4242u);
    CtrlT.SetTargetPreset(Profiles, TEXT("thunderstorm"), 0.0f, 1.0f, /*bInstant=*/true);
    bool bSawDeferredThunderSub = false;
    bool bSawPrematureFlashSub = false;
    for (int32 Step = 0; Step < 800; ++Step) {
      FS08WeatherFrameState St;
      CtrlT.Tick(0.1f, 30.0 + Step * 0.1, false, false, St);
      if (St.bSubtitleThunder) bSawPrematureFlashSub = true;
      for (const FS08WeatherThunderEvent& Ev : St.ThunderEvents) {
        if (Ev.bEmitSubtitle) bSawDeferredThunderSub = true;
      }
    }
    TestFalse(TEXT("thunder subtitle never fires prematurely on flash frame"), bSawPrematureFlashSub);
    TestTrue(TEXT("thunder event carries deferred bEmitSubtitle flag"), bSawDeferredThunderSub);

    const FString Trace = S08Weather::FormatTraceLine(TEXT("heorot"), TEXT("blizzard"),
                                                      ES08WeatherEnclosure::SemiOpen, 2600.0f, true, 1.0f, false,
                                                      TEXT("auto-seed"));
    TestTrue(TEXT("trace line matches ARTPREVIEW weather contract"),
             Trace.StartsWith(TEXT("ARTPREVIEW weather map=heorot preset=blizzard enclosure=semi_open lpf=2600 reduced=1")));
  }

  // 9) Double-alpha regression, board NightEV compensation, and upgraded mood tint / mist opacity guardrails.
  {
    TestTrue(TEXT("double-alpha fix: User.Color.A stays 1.0 when system exposes User.Alpha"),
             FMath::IsNearlyEqual(S08Weather::EffectiveNiagaraColorAlpha(1.0f, 0.18f, /*bSystemHasUserAlpha=*/true),
                                  1.0f, 1e-4f));
    TestTrue(TEXT("double-alpha fix: User.Color.A applies LayerAlpha when system lacks User.Alpha"),
             FMath::IsNearlyEqual(S08Weather::EffectiveNiagaraColorAlpha(1.0f, 0.18f, /*bSystemHasUserAlpha=*/false),
                                  0.18f, 1e-4f));

    const float StormBoardComp = S08Weather::ComputeBoardNightEvDelta(0.06f, 0.84f, true);
    const float DirEvDrop = FMath::Log2(0.84f);
    TestTrue(TEXT("board NightEV compensation recovers directional dimming without highlight clip"),
             StormBoardComp > 0.10f && (StormBoardComp + DirEvDrop) <= 0.021f);
    TestEqual(TEXT("inactive clear board NightEV delta == 0"),
              S08Weather::ComputeBoardNightEvDelta(0.06f, 0.84f, false), 0.0f);

    const FLinearColor DarkBase(0.04f, 0.05f, 0.06f, 1.0f);
    const FLinearColor WhiteishTint(0.90f, 0.95f, 1.02f, 1.0f);
    const FLinearColor OutdoorTint =
        S08Weather::ApplyMoodTint(DarkBase, WhiteishTint, 0.78f, 0.015f, S08WeatherSpec::MaxMoodTintLumOutdoor,
                                  S08WeatherSpec::MaxMoodTintChannelOutdoor);
    const FLinearColor MildNightTint =
        S08Weather::ApplyMoodTint(DarkBase, WhiteishTint, 0.78f, 0.015f, S08WeatherSpec::MaxMoodTintLumOutdoor,
                                  S08WeatherSpec::MaxMoodTintChannelOutdoor, 0.16f);
    TestTrue(TEXT("outdoor mistTint stays visible (> 0.08) yet capped <= 0.30 lum / <= 0.40 RGB"),
             OutdoorTint.GetLuminance() > 0.08f && OutdoorTint.GetLuminance() <= 0.30f + 1e-3f &&
                 OutdoorTint.R <= 0.40f + 1e-3f && OutdoorTint.G <= 0.40f + 1e-3f && OutdoorTint.B <= 0.40f + 1e-3f);
    TestTrue(TEXT("P1-3 mild preset LumLiftWeight=0.16 keeps dark night surrounds noticeably darker than heavy fog"),
             MildNightTint.GetLuminance() < OutdoorTint.GetLuminance() - 0.04f);

    const FLinearColor UgTint =
        S08Weather::ApplyMoodTint(FLinearColor(0.055f, 0.065f, 0.078f, 1.0f), WhiteishTint, 0.78f, 0.015f,
                                  S08WeatherSpec::MaxMoodTintLumUnderground, S08WeatherSpec::MaxMoodTintChannelUnderground);
    TestTrue(TEXT("underground mistTint capped <= 0.18 RGB"),
             UgTint.R <= 0.18f + 1e-3f && UgTint.G <= 0.18f + 1e-3f && UgTint.B <= 0.18f + 1e-3f);

    TestTrue(TEXT("indoor_windowed adds 0 mist opacity"),
             FMath::IsNearlyEqual(S08Weather::EffectiveMistOpacity(0.10f, 0.22f, ES08WeatherEnclosure::IndoorWindowed),
                                  0.10f, 1e-4f));
    TestTrue(TEXT("underground caps mist add <= 0.12"),
             FMath::IsNearlyEqual(S08Weather::EffectiveMistOpacity(0.05f, 0.25f, ES08WeatherEnclosure::Underground),
                                  0.17f, 1e-4f));
    TestTrue(TEXT("outdoor caps total mist opacity <= 0.36"),
             S08Weather::EffectiveMistOpacity(0.20f, 0.25f, ES08WeatherEnclosure::Outdoor) <= 0.36f + 1e-4f);
  }
  return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FS08WeatherLiveTuneAndAudioTest,
                                 "Unmatched.S08.Weather.LiveTuneAndAudio",
                                 EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)
bool FS08WeatherLiveTuneAndAudioTest::RunTest(const FString&) {
  // 1) LiveTune weather command parsing.
  FS08LiveCommand Cmd;
  TArray<FString> Err;
  TestTrue(TEXT("weather command parses with int reducedMotion"),
           FS08LiveCommand::Parse(
               TEXT("{\"seq\":9,\"action\":\"weather\",\"preset\":\"thunderstorm\",\"intensity\":1.0,\"flash\":0.25,\"reducedMotion\":1,\"finalStand\":1}"),
               9, Cmd, Err));
  TestTrue(TEXT("weather action & fields"),
           Cmd.Action == ES08LiveAction::Weather && Cmd.WeatherPreset == TEXT("thunderstorm") &&
               FMath::IsNearlyEqual(Cmd.WeatherIntensity, 1.0f, 1e-4f) &&
               FMath::IsNearlyEqual(Cmd.WeatherFlash, 0.25f, 1e-4f) && Cmd.WeatherReducedMotion == 1 &&
               Cmd.WeatherFinalStand == 1 && Cmd.bWeatherInstant);

  Err.Reset();
  TestTrue(TEXT("weather command parses with bool reducedMotion & instant=false"),
           FS08LiveCommand::Parse(
               TEXT("{\"action\":\"weather\",\"preset\":\"light_rain\",\"reducedMotion\":false,\"instant\":false}"),
               10, Cmd, Err));
  TestTrue(TEXT("bool reducedMotion=false -> 0, instant=false"),
           Cmd.Action == ES08LiveAction::Weather && Cmd.WeatherPreset == TEXT("light_rain") &&
               Cmd.WeatherReducedMotion == 0 && !Cmd.bWeatherInstant);

  Err.Reset();
  TestFalse(TEXT("weather command without preset refused"),
            FS08LiveCommand::Parse(TEXT("{\"action\":\"weather\"}"), 11, Cmd, Err));
  Err.Reset();
  TestFalse(TEXT("weather command with flash > 0.35 refused"),
            FS08LiveCommand::Parse(TEXT("{\"action\":\"weather\",\"preset\":\"thunderstorm\",\"flash\":0.8}"), 12, Cmd, Err));
  Err.Reset();
  TestFalse(TEXT("weather command with intensity > 1.5 refused"),
            FS08LiveCommand::Parse(TEXT("{\"action\":\"weather\",\"preset\":\"light_rain\",\"intensity\":3.0}"), 13, Cmd, Err));

  // 2) US08AudioDirectorComponent weather bed & thunder state (world-free component test).
  TestTrue(TEXT("/Game/Audio/Weather/ is classified as per-match evictable audio"),
           US08AudioDirectorComponent::IsPerMatchAudioAssetPath(TEXT("/Game/Audio/Weather/SW_WTH_RAIN_HEAVY")));

  US08AudioDirectorComponent* Dir = NewObject<US08AudioDirectorComponent>();
  TestTrue(TEXT("audio director created"), Dir != nullptr);
  if (Dir) {
    Dir->ApplyWeatherAudio({TEXT("WTH-RAIN-HEAVY"), TEXT("WTH-WIND-STORM")}, 1.0f, /*bMuffled=*/true, 1350.0f, 0.708f, 1000);
    TestEqual(TEXT("active weather bed ids recorded"), Dir->ActiveWeatherBedIds.Num(), 2);
    TestTrue(TEXT("weather audio muffled state stored"), Dir->bWeatherAudioMuffled);
    TestEqual(TEXT("weather audio LPF stored"), Dir->WeatherAudioLpfHz, 1350.0f);
    TestTrue(TEXT("base amb duck applied"), FMath::IsNearlyEqual(Dir->BaseAmbWeatherDuck, 0.708f, 1e-3f));
    const float BaseBedGain = Dir->WeatherBedGain;
    TestTrue(TEXT("P2-1 +3.5 dB weather bed mix lift raises 2-bed WeatherBedGain > 1.05"),
             BaseBedGain > 1.05f && BaseBedGain <= 1.35f);

    Dir->ApplyWeatherAudio({TEXT("WTH-RAIN-HEAVY"), TEXT("WTH-WIND-STORM")}, 1.20f, /*bMuffled=*/true, 1350.0f, 0.708f, 2600);
    TestTrue(TEXT("Final Stand 1.20 intensity boosts WeatherBedGain"), Dir->WeatherBedGain > BaseBedGain * 1.15f);

    Dir->TriggerWeatherThunder(TEXT("WTH-THUNDER-CLOSE"), 750, /*bMuffled=*/true, 900.0f, 1000, /*bEmitSubtitle=*/true);
    TestEqual(TEXT("thunder queued in DelayedSounds"), Dir->DelayedSounds.Num(), 1);
    if (Dir->DelayedSounds.Num() == 1) {
      TestEqual(TEXT("thunder play timestamp"), Dir->DelayedSounds[0].DueMs, static_cast<int64>(1750));
      TestTrue(TEXT("thunder delayed cue muffled"), Dir->DelayedSounds[0].bMuffled);
      TestEqual(TEXT("thunder delayed cue LPF"), Dir->DelayedSounds[0].LpfCutoffHz, 900.0f);
      TestTrue(TEXT("thunder delayed cue carries deferred subtitle flag"), Dir->DelayedSounds[0].bThunderSubtitle);
    }

    Dir->StopAmbienceBedsAndEvictPerMatch();
    TestEqual(TEXT("eviction clears WeatherBeds"), Dir->WeatherBeds.Num(), 0);
    TestEqual(TEXT("eviction clears ActiveWeatherBedIds"), Dir->ActiveWeatherBedIds.Num(), 0);
    TestEqual(TEXT("eviction restores BaseAmbWeatherDuck to 1.0"), Dir->BaseAmbWeatherDuck, 1.0f);
  }
  return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FS08WeatherSwitcherAndSweepTest,
                                 "Unmatched.S08.Weather.SwitcherAndSweep",
                                 EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)
bool FS08WeatherSwitcherAndSweepTest::RunTest(const FString&) {
  FS08WeatherProfiles Profiles;
  TArray<FString> Errors;
  if (!TestTrue(TEXT("profiles load"), S08WeatherTest::LoadRealProfiles(Profiles, Errors))) return false;

  // 1) ForceTriggerThunder: outdoor storm triggers visual flash + delayed thunder + deferred subtitle, and decays cleanly.
  {
    FS08WeatherController Ctrl;
    Ctrl.Configure(Profiles, TEXT("soho"), 1234u);
    Ctrl.SetTargetPreset(Profiles, TEXT("thunderstorm"), 0.0f, 1.0f, /*bInstant=*/true);
    FS08WeatherFrameState St;
    Ctrl.Tick(0.1f, 10.0, /*bReducedMotion=*/false, /*bFrozen=*/false, St);
    TestTrue(TEXT("outdoor ForceTriggerThunder succeeds"), Ctrl.ForceTriggerThunder(10.0, St));
    TestEqual(TEXT("outdoor ForceTriggerThunder emits 1 thunder event"), St.ThunderEvents.Num(), 1);
    TestTrue(TEXT("outdoor ForceTriggerThunder sets flash > 0 and <= 0.35"),
             St.WeatherFlash > 0.05f && St.WeatherFlash <= S08WeatherSpec::MaxFlashPeak + 1e-4f);
    if (St.ThunderEvents.Num() == 1) {
      const FS08WeatherThunderEvent& Ev = St.ThunderEvents[0];
      TestTrue(TEXT("outdoor forced thunder delay in [435, 2755] ms"), Ev.DelayMs >= 435 && Ev.DelayMs <= 2755);
      TestFalse(TEXT("outdoor forced thunder not muffled"), Ev.bMuffled);
      TestTrue(TEXT("outdoor forced thunder emits deferred subtitle"), Ev.bEmitSubtitle);
      TestTrue(TEXT("outdoor forced thunder spawns perimeter arc"), Ev.bSpawnArc);
      TestTrue(TEXT("outdoor forced thunder bank registered"), S08AudioBank::Find(Ev.BankId) != nullptr);
    }
    // Flash decays smoothly back to 0 within MaxFlashDurationS.
    FS08WeatherFrameState After;
    Ctrl.Tick(0.25f, 10.25, false, false, After);
    TestEqual(TEXT("forced thunder flash decays cleanly to 0 after 0.25s"), After.WeatherFlash, 0.0f);
  }

  // 2) ReducedMotion guard during ForceTriggerThunder: flash STRICTLY 0, arc=false, LanternFlickerMul==1.0, thunder audio STILL fires!
  {
    FS08WeatherController Ctrl;
    Ctrl.Configure(Profiles, TEXT("soho"), 1234u);
    Ctrl.SetTargetPreset(Profiles, TEXT("thunderstorm"), 0.0f, 1.0f, /*bInstant=*/true);
    FS08WeatherFrameState St;
    Ctrl.Tick(0.1f, 20.0, /*bReducedMotion=*/true, /*bFrozen=*/false, St);
    TestTrue(TEXT("ReducedMotion ForceTriggerThunder still succeeds for audio"), Ctrl.ForceTriggerThunder(20.0, St));
    TestEqual(TEXT("ReducedMotion forced thunder visual flash STRICTLY 0"), St.WeatherFlash, 0.0f);
    TestEqual(TEXT("ReducedMotion LanternFlickerMul locked to 1.0"), St.LanternFlickerMul, 1.0f);
    TestEqual(TEXT("ReducedMotion forced thunder still emits audible thunder event"), St.ThunderEvents.Num(), 1);
    if (St.ThunderEvents.Num() == 1) {
      TestFalse(TEXT("ReducedMotion forced thunder spawns 0 lightning arcs"), St.ThunderEvents[0].bSpawnArc);
      TestTrue(TEXT("ReducedMotion forced thunder preserves deferred subtitle"), St.ThunderEvents[0].bEmitSubtitle);
    }
    // Subsequent tick also stays strictly flash == 0.
    FS08WeatherFrameState Next;
    Ctrl.Tick(0.05f, 20.05, /*bReducedMotion=*/true, /*bFrozen=*/false, Next);
    TestEqual(TEXT("ReducedMotion next tick flash stays 0"), Next.WeatherFlash, 0.0f);
  }

  // 3) Indoor windowed & underground ForceTriggerThunder + Frozen guardrail.
  {
    FS08WeatherController CtrlIn;
    CtrlIn.Configure(Profiles, TEXT("sanctum-sanctorum"), 515u);
    CtrlIn.SetTargetPreset(Profiles, TEXT("thunderstorm"), 0.0f, 1.0f, /*bInstant=*/true);
    FS08WeatherFrameState StIn;
    CtrlIn.Tick(0.1f, 5.0, false, false, StIn);
    TestTrue(TEXT("indoor_windowed ForceTriggerThunder succeeds"), CtrlIn.ForceTriggerThunder(5.0, StIn));
    TestTrue(TEXT("indoor_windowed forced flash dampened <= MaxFlashPeak * IndoorFlashScale"),
             StIn.WeatherFlash > 0.01f &&
                 StIn.WeatherFlash <= S08WeatherSpec::MaxFlashPeak * S08WeatherSpec::IndoorFlashScale + 1e-4f);
    TestEqual(TEXT("indoor_windowed thunder event emitted"), StIn.ThunderEvents.Num(), 1);
    if (StIn.ThunderEvents.Num() == 1) {
      TestTrue(TEXT("indoor_windowed thunder muffled <= 900 Hz"),
               StIn.ThunderEvents[0].bMuffled && StIn.ThunderEvents[0].LpfCutoffHz <= 900.0f);
      TestFalse(TEXT("indoor_windowed thunder spawns 0 outdoor arcs"), StIn.ThunderEvents[0].bSpawnArc);
    }

    FS08WeatherController CtrlUg;
    CtrlUg.Configure(Profiles, TEXT("king-solomons-mine"), 717u);
    CtrlUg.SetTargetPreset(Profiles, TEXT("thunderstorm"), 0.0f, 1.0f, /*bInstant=*/true);
    FS08WeatherFrameState StUg;
    CtrlUg.Tick(0.1f, 5.0, false, false, StUg);
    TestTrue(TEXT("underground ForceTriggerThunder succeeds for muffled audio"), CtrlUg.ForceTriggerThunder(5.0, StUg));
    TestEqual(TEXT("underground forced thunder visual flash STRICTLY 0"), StUg.WeatherFlash, 0.0f);
    TestEqual(TEXT("underground thunder event emitted"), StUg.ThunderEvents.Num(), 1);
    if (StUg.ThunderEvents.Num() == 1) {
      TestEqual(TEXT("underground forces distant thunder bank"), StUg.ThunderEvents[0].BankId,
                FString(TEXT("WTH-THUNDER-DIST")));
      TestTrue(TEXT("underground thunder muffled <= 900 Hz"),
               StUg.ThunderEvents[0].bMuffled && StUg.ThunderEvents[0].LpfCutoffHz <= 900.0f);
      TestFalse(TEXT("underground thunder spawns 0 arcs"), StUg.ThunderEvents[0].bSpawnArc);
    }

    // Non-storm preset fallback (marmoreal light_rain) + frozen guard.
    FS08WeatherController CtrlNonStorm;
    CtrlNonStorm.Configure(Profiles, TEXT("marmoreal"), 909u);
    CtrlNonStorm.SetTargetPreset(Profiles, TEXT("light_rain"), 0.0f, 1.0f, /*bInstant=*/true);
    FS08WeatherFrameState StFallback;
    CtrlNonStorm.Tick(0.1f, 3.0, false, false, StFallback);
    TestTrue(TEXT("non-storm ForceTriggerThunder uses safe fallback"), CtrlNonStorm.ForceTriggerThunder(3.0, StFallback));
    TestTrue(TEXT("non-storm fallback flash > 0 and <= 0.35"),
             StFallback.WeatherFlash > 0.05f && StFallback.WeatherFlash <= S08WeatherSpec::MaxFlashPeak + 1e-4f);
    FS08WeatherFrameState StDecay;
    CtrlNonStorm.Tick(0.25f, 3.25, false, false, StDecay);
    TestEqual(TEXT("non-storm fallback flash decays to 0"), StDecay.WeatherFlash, 0.0f);

    FS08WeatherFrameState StFrozen;
    CtrlNonStorm.Tick(0.1f, 4.0, false, /*bFrozen=*/true, StFrozen);
    TestFalse(TEXT("bFrozen blocks ForceTriggerThunder"), CtrlNonStorm.ForceTriggerThunder(4.0, StFrozen));
    TestEqual(TEXT("bFrozen thunder flash == 0"), StFrozen.WeatherFlash, 0.0f);
    TestEqual(TEXT("bFrozen thunder events == 0"), StFrozen.ThunderEvents.Num(), 0);
  }

  // 4) ForceTriggerSpot: cycling authored spots, indoor/underground LPF, no-spot fallback vs strict, frozen guard.
  {
    FS08WeatherController CtrlBliz;
    CtrlBliz.Configure(Profiles, TEXT("yukon-1900"), 313u);
    CtrlBliz.SetTargetPreset(Profiles, TEXT("blizzard"), 0.0f, 1.0f, /*bInstant=*/true);
    FS08WeatherFrameState S1, S2;
    CtrlBliz.Tick(0.1f, 2.0, false, false, S1);
    TestTrue(TEXT("yukon-1900 blizzard ForceTriggerSpot #1"), CtrlBliz.ForceTriggerSpot(2.0, S1));
    TestEqual(TEXT("spot #1 emitted"), S1.SpotEvents.Num(), 1);
    CtrlBliz.Tick(0.1f, 3.0, false, false, S2);
    TestTrue(TEXT("yukon-1900 blizzard ForceTriggerSpot #2"), CtrlBliz.ForceTriggerSpot(3.0, S2));
    TestEqual(TEXT("spot #2 emitted"), S2.SpotEvents.Num(), 1);
    if (S1.SpotEvents.Num() == 1 && S2.SpotEvents.Num() == 1) {
      TestNotEqual(TEXT("repeated ForceTriggerSpot cycles distinct spots on blizzard"), S1.SpotEvents[0].BankId,
                   S2.SpotEvents[0].BankId);
      TestFalse(TEXT("outdoor spot not muffled"), S1.SpotEvents[0].bMuffled);
      TestTrue(TEXT("spot #1 bank registered"), S08AudioBank::Find(S1.SpotEvents[0].BankId) != nullptr);
      TestTrue(TEXT("spot #2 bank registered"), S08AudioBank::Find(S2.SpotEvents[0].BankId) != nullptr);
    }

    FS08WeatherController CtrlIndoor;
    CtrlIndoor.Configure(Profiles, TEXT("sanctum-sanctorum"), 414u);
    CtrlIndoor.SetTargetPreset(Profiles, TEXT("anomaly"), 0.0f, 1.0f, /*bInstant=*/true);
    FS08WeatherFrameState SIn;
    CtrlIndoor.Tick(0.1f, 2.0, false, false, SIn);
    TestTrue(TEXT("indoor anomaly ForceTriggerSpot succeeds"), CtrlIndoor.ForceTriggerSpot(2.0, SIn));
    TestEqual(TEXT("indoor spot emitted"), SIn.SpotEvents.Num(), 1);
    if (SIn.SpotEvents.Num() == 1) {
      TestTrue(TEXT("indoor spot muffled with LPF in [1000, 1800] Hz"),
               SIn.SpotEvents[0].bMuffled && SIn.SpotEvents[0].LpfCutoffHz >= 1000.0f &&
                   SIn.SpotEvents[0].LpfCutoffHz <= 1800.0f);
    }

    FS08WeatherController CtrlBask;
    CtrlBask.Configure(Profiles, TEXT("baskerville-manor"), 515u);
    CtrlBask.SetTargetPreset(Profiles, TEXT("light_rain"), 0.0f, 1.0f, /*bInstant=*/true);
    FS08WeatherFrameState SBaskStrict, SBaskFallback, SBaskFrozen;
    CtrlBask.Tick(0.1f, 2.0, false, false, SBaskStrict);
    TestFalse(TEXT("no-spot map returns false when bAllowFallback=false"),
              CtrlBask.ForceTriggerSpot(2.0, SBaskStrict, false, /*bAllowFallback=*/false));
    TestTrue(TEXT("no-spot map emits fallback weather gust with LPF when bAllowFallback=true"),
             CtrlBask.ForceTriggerSpot(2.0, SBaskFallback, false, /*bAllowFallback=*/true));
    if (SBaskFallback.SpotEvents.Num() == 1) {
      TestTrue(TEXT("semi_open fallback spot muffled"), SBaskFallback.SpotEvents[0].bMuffled);
      TestTrue(TEXT("fallback spot bank registered"), S08AudioBank::Find(SBaskFallback.SpotEvents[0].BankId) != nullptr);
    }
    TestFalse(TEXT("bFrozen blocks ForceTriggerSpot"), CtrlBask.ForceTriggerSpot(2.0, SBaskFrozen, /*bFrozen=*/true));
  }

  // 5) GetAllowedPresetsForActiveMap + BuildSweepSteps for outdoor, semi_open, indoor_windowed, underground maps.
  {
    const TCHAR* TestMaps[] = {
        TEXT("marmoreal"),           // outdoor (with anomaly, no thunderstorm)
        TEXT("sarpedon"),            // outdoor lit3d (with thunderstorm + anomaly)
        TEXT("baskerville-manor"),   // semi_open (clear not in allowed -> sweep adds clear)
        TEXT("sanctum-sanctorum"),   // indoor_windowed (with thunderstorm + anomaly)
        TEXT("king-solomons-mine"),  // underground (with thunderstorm + anomaly)
    };
    for (const TCHAR* Slug : TestMaps) {
      const FS08WeatherMapSpec* Map = Profiles.FindMap(Slug);
      if (!TestNotNull(FString(Slug) + TEXT(" found"), Map)) continue;

      FS08WeatherController Ctrl;
      Ctrl.Configure(Profiles, Slug, 42u);
      TestEqual(FString(Slug) + TEXT(" GetAllowedPresetsForActiveMap matches Map.Allowed"),
                Ctrl.GetAllowedPresetsForActiveMap(), Map->Allowed);

      const TArray<FS08WeatherSweepStep> Steps = S08WeatherSwitcher::BuildSweepSteps(Profiles, Slug);
      TestTrue(FString(Slug) + TEXT(" sweep has >= 8 steps"), Steps.Num() >= 8);
      TestEqual(FString(Slug) + TEXT(" step 0 is default"), Steps[0].Action, ES08WeatherSweepAction::DefaultResolved);
      TestEqual(FString(Slug) + TEXT(" last step is restore_auto"), Steps.Last().Action,
                ES08WeatherSweepAction::RestoreAuto);

      TSet<FString> CoveredPresets;
      TSet<FString> UniqueLabels;
      bool bHasFinal = false, bHasThunder = false, bHasSpot = false, bHasRm = false, bHasOff = false, bHasAuto = false;
      for (const FS08WeatherSweepStep& St : Steps) {
        UniqueLabels.Add(St.Label);
        if (St.Action == ES08WeatherSweepAction::Preset) CoveredPresets.Add(St.PresetId);
        if (St.Action == ES08WeatherSweepAction::FinalStand) bHasFinal = St.bFinalStand && !St.PresetId.IsEmpty();
        if (St.Action == ES08WeatherSweepAction::ForceThunder) bHasThunder = St.bTriggerThunder && !St.PresetId.IsEmpty();
        if (St.Action == ES08WeatherSweepAction::ForceSpot) bHasSpot = St.bTriggerSpot && !St.PresetId.IsEmpty();
        if (St.Action == ES08WeatherSweepAction::ReducedMotion) {
          bHasRm = St.bReducedMotion && St.bTriggerThunder && !St.PresetId.IsEmpty();
        }
        if (St.Action == ES08WeatherSweepAction::ModeOff) bHasOff = St.bModeOff;
        if (St.Action == ES08WeatherSweepAction::RestoreAuto) bHasAuto = St.bRestoreAuto;
      }
      for (const FString& AllowedId : Map->Allowed) {
        TestTrue(FString::Printf(TEXT("%s sweep covers allowed preset %s"), Slug, *AllowedId),
                 CoveredPresets.Contains(AllowedId));
      }
      TestTrue(FString(Slug) + TEXT(" sweep always covers clear"), CoveredPresets.Contains(TEXT("clear")));
      TestTrue(FString(Slug) + TEXT(" sweep covers FinalStand"), bHasFinal);
      TestTrue(FString(Slug) + TEXT(" sweep covers ForceThunder"), bHasThunder);
      TestTrue(FString(Slug) + TEXT(" sweep covers ForceSpot"), bHasSpot);
      TestTrue(FString(Slug) + TEXT(" sweep covers ReducedMotion"), bHasRm);
      TestTrue(FString(Slug) + TEXT(" sweep covers ModeOff"), bHasOff);
      TestTrue(FString(Slug) + TEXT(" sweep covers RestoreAuto"), bHasAuto);
      TestEqual(FString(Slug) + TEXT(" sweep labels are unique"), UniqueLabels.Num(), Steps.Num());
    }
  }

  // 6) CLI parsers + telemetry JSON serialization round-trip.
  {
    const TCHAR* SampleCmd =
        TEXT("-game -S08WeatherSwitcher -S08WeatherSweepDir=\"C:/tmp/sweep_test\" -S08WeatherSweepStepS=3.2");
    TestTrue(TEXT("BarFlagFromCommandLine detects -S08WeatherSwitcher"),
             S08WeatherSwitcher::BarFlagFromCommandLine(SampleCmd));
    TestFalse(TEXT("BarFlagFromCommandLine false when absent"),
              S08WeatherSwitcher::BarFlagFromCommandLine(TEXT("-game -NoSound")));
    TestEqual(TEXT("SweepDirFromCommandLine extracts path"), S08WeatherSwitcher::SweepDirFromCommandLine(SampleCmd),
              FString(TEXT("C:/tmp/sweep_test")));
    TestTrue(TEXT("SweepStepSecondsFromCommandLine parses 3.2"),
             FMath::IsNearlyEqual(S08WeatherSwitcher::SweepStepSecondsFromCommandLine(SampleCmd), 3.2f, 1e-3f));
    TestTrue(TEXT("SweepStepSecondsFromCommandLine defaults to 2.6"),
             FMath::IsNearlyEqual(S08WeatherSwitcher::SweepStepSecondsFromCommandLine(TEXT("-game")), 2.6f, 1e-3f));

    FS08WeatherSweepReport Report;
    Report.MapSlug = TEXT("baskerville-manor");
    Report.Enclosure = TEXT("semi_open");
    Report.GameId = TEXT("game-123");
    Report.StepSeconds = 2.6f;
    Report.TotalSteps = 1;
    Report.bCompleted = true;
    Report.AllowedPresets = {TEXT("overcast_breeze"), TEXT("thunderstorm")};
    FS08WeatherSweepRecord Rec;
    Rec.Index = 0;
    Rec.Label = TEXT("force_thunder-thunderstorm");
    Rec.Action = TEXT("force_thunder");
    Rec.Preset = TEXT("thunderstorm");
    Rec.Enclosure = TEXT("semi_open");
    Rec.Intensity = 1.0f;
    Rec.BlendAlpha = 1.0f;
    Rec.Emitters = 6;
    Rec.LiveParticles = 240;
    Rec.CanopyEmitters = 1;
    Rec.Flash = 0.24f;
    Rec.PeakFlash = 0.24f;
    Rec.LanternFlickerMul = 1.35f;
    Rec.bLpfEnabled = true;
    Rec.LpfHz = 3800.0f;
    Rec.WeatherBedsPlaying = 2;
    Rec.bThunderTriggered = true;
    Rec.ThunderBank = TEXT("WTH-THUNDER-CLOSE");
    Rec.ThunderDelayMs = 870;
    Rec.Fps = 60.0f;
    Rec.FrameMs = 16.67f;
    Rec.MatchStage = TEXT("Started");
    Rec.TurnNumber = 3;
    Rec.bInCombat = true;
    Rec.Screenshot = TEXT("sweep-00-force_thunder-thunderstorm.png");
    Rec.bScreenshotSaved = true;
    Report.Steps.Add(Rec);

    const FString Json = S08WeatherSwitcher::SerializeSweepTelemetryJson(Report);
    TSharedPtr<FJsonObject> Parsed;
    FString Problem;
    TestTrue(TEXT("telemetry JSON parses cleanly"), FS08Contracts::TryParseJsonObject(Json, Parsed, Problem));
    if (Parsed.IsValid()) {
      FString Schema;
      Parsed->TryGetStringField(TEXT("schema"), Schema);
      TestEqual(TEXT("telemetry schema matches"), Schema, FString(S08WeatherSwitcher::TelemetrySchema));
      const TArray<TSharedPtr<FJsonValue>>* StepsArr = nullptr;
      TestTrue(TEXT("telemetry steps array present"), Parsed->TryGetArrayField(TEXT("steps"), StepsArr) && StepsArr &&
                                                          StepsArr->Num() == 1);
      if (StepsArr && StepsArr->Num() == 1) {
        const TSharedPtr<FJsonObject> SObj = (*StepsArr)[0]->AsObject();
        for (const TCHAR* Field : {TEXT("preset"), TEXT("enclosure"), TEXT("intensity"), TEXT("blendAlpha"),
                                   TEXT("emitters"), TEXT("liveParticles"), TEXT("canopyEmitters"), TEXT("flash"),
                                   TEXT("lanternFlickerMul"), TEXT("lpfEnabled"), TEXT("lpfHz"),
                                   TEXT("weatherBedsPlaying"), TEXT("thunderTriggered"), TEXT("spotTriggered"),
                                   TEXT("fps"), TEXT("frameMs"), TEXT("matchStage"), TEXT("turnNumber"),
                                   TEXT("inCombat")}) {
          TestTrue(FString(TEXT("telemetry step has field: ")) + Field, SObj.IsValid() && SObj->HasField(Field));
        }
      }
    }
  }
  return true;
}

// ---------------------------------------------------------------------------
// 7) BUG-LIVE-08: WEATHER [F8] Bar Zero-Overlap Top-Strip Dock Geometry
// ---------------------------------------------------------------------------
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FS08WeatherBarDockZeroOverlapTest, "Unmatched.S08.Weather.BarDockZeroOverlap",
                                 EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FS08WeatherBarDockZeroOverlapTest::RunTest(const FString&) {
  const FS08WeatherBarDockRect Dock = S08WeatherSwitcher::ComputeBarDockRect(1920.0f, 1080.0f);
  TestTrue(TEXT("dock Left >= 290 (clears UI-HUD-TOP x<=276)"), Dock.Left >= 290.0f);
  TestTrue(TEXT("dock Right <= 1540 (clears UI-HUD-PANEL-OPP x>=1556)"), Dock.Right() <= 1540.0f);
  TestTrue(TEXT("dock Top >= 12"), Dock.Top >= 12.0f);
  TestTrue(TEXT("dock MaxHeight <= 56"), Dock.MaxHeight <= 56.0f);
  TestTrue(TEXT("dock Bottom <= 68 (clears UI-HUD-PENDING y>=80 and UI-HUD-SLOT y>=84)"), Dock.Bottom() <= 68.0f);

  struct FHudBox {
    const TCHAR* Id;
    float L, T, R, B;
  };
  // Verified live SHOT widget bboxes at 1920x1080 across all 29 maps.
  const FHudBox HudWidgets[] = {
      {TEXT("UI-HUD-TOP"), 24.0f, 24.0f, 276.0f, 68.0f},
      {TEXT("UI-HUD-SLOT"), 24.0f, 84.0f, 214.0f, 380.0f},
      {TEXT("UI-HUD-PENDING-compact"), 600.0f, 80.0f, 1320.0f, 180.0f},
      {TEXT("UI-HUD-PENDING-modal"), 640.0f, 80.0f, 1280.0f, 388.0f},
      {TEXT("UI-HUD-COMBAT"), 680.0f, 80.0f, 1240.0f, 202.0f},
      {TEXT("UI-HUD-PANEL-OPP"), 1556.0f, 24.0f, 1896.0f, 160.0f},
      {TEXT("UI-HUD-OPP-HAND"), 1556.0f, 24.0f, 1896.0f, 200.0f},
      {TEXT("UI-HUD-COMBAT-EDGE-L"), 24.0f, 360.0f, 262.0f, 851.0f},
      {TEXT("UI-HUD-COMBAT-EDGE-R"), 1666.0f, 360.0f, 1896.0f, 711.0f},
      {TEXT("UI-HUD-BANNER"), 750.0f, 144.0f, 1170.0f, 208.0f},
      {TEXT("UI-HUD-TOAST"), 861.0f, 143.0f, 1060.0f, 191.0f},
      {TEXT("UI-HUD-SUB"), 590.0f, 216.0f, 1111.0f, 245.0f},
  };
  for (const FHudBox& W : HudWidgets) {
    const bool bOverlap =
        (Dock.Left < W.R) && (Dock.Right() > W.L) && (Dock.Top < W.B) && (Dock.Bottom() > W.T);
    TestFalse(FString::Printf(TEXT("WEATHER [F8] dock has 0 overlap with %s"), W.Id), bOverlap);
  }
  return true;
}

// ---------------------------------------------------------------------------
// 8) BUG-LIVE-09: UpdateEmitterParams Dirty-Cache Predicate
// ---------------------------------------------------------------------------
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FS08WeatherEmitterDirtyCacheTest, "Unmatched.S08.Weather.EmitterDirtyCache",
                                 EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FS08WeatherEmitterDirtyCacheTest::RunTest(const FString&) {
  const FVector WindA(120.0, -40.0, 0.0);
  const FVector WindSubEps(120.0004, -40.0003, 0.0);
  const FVector WindChanged(122.0, -40.0, 0.0);

  TestFalse(TEXT("uninitialized cache must apply"),
            S08Weather::ShouldSkipEmitterParamUpdate(false, 1.0f, false, WindA, 1.0f, false, WindA));
  TestTrue(TEXT("identical state skips update"),
           S08Weather::ShouldSkipEmitterParamUpdate(true, 1.0f, false, WindA, 1.0f, false, WindA));
  TestTrue(TEXT("sub-1e-3 intensity and wind jitter skips update"),
           S08Weather::ShouldSkipEmitterParamUpdate(true, 1.0f, false, WindA, 1.0005f, false, WindSubEps));
  TestFalse(TEXT("intensity change >= 1e-3 triggers update"),
            S08Weather::ShouldSkipEmitterParamUpdate(true, 1.0f, false, WindA, 1.005f, false, WindA));
  TestFalse(TEXT("ReducedMotion toggle triggers update"),
            S08Weather::ShouldSkipEmitterParamUpdate(true, 1.0f, false, WindA, 1.0f, true, WindA));
  TestFalse(TEXT("wind vector change >= 1e-3 triggers update"),
            S08Weather::ShouldSkipEmitterParamUpdate(true, 1.0f, false, WindA, 1.0f, false, WindChanged));

  // BUG-LIVE-09 & BUG-LIVE-10: buffered trace flush policy flushes immediately on critical/audio-stop/capture lines.
  TestTrue(TEXT("AUDIO-REC stop triggers immediate trace flush"),
           FS08Trace::IsCriticalLine(TEXT("AUDIO-REC stop why=sweep-exit ok=1")));
  TestTrue(TEXT("SHOT captured triggers immediate trace flush"),
           FS08Trace::IsCriticalLine(TEXT("SHOT captured file=sweep-12-restore_auto.png frame=99 px=1920x1080 saved=1")));
  TestTrue(TEXT("WEATHER-SWEEP done triggers immediate trace flush"),
           FS08Trace::IsCriticalLine(TEXT("WEATHER-SWEEP done map=marmoreal completed=12/12")));
  TestTrue(TEXT("trace close marker triggers immediate flush"),
           FS08Trace::IsCriticalLine(TEXT("--- S08 trace close ---")));
  TestFalse(TEXT("routine SNAPSHOT line stays buffered (250 ms cadence)"),
            FS08Trace::IsCriticalLine(TEXT("SNAPSHOT applied seq=12 phase=ACTION_MANEUVER")));
  FS08Trace::Flush();
  return true;
}

// ---------------------------------------------------------------------------
// 9) BUG-LIVE-09: Steady-State Active Weather Tick Never Destroys/Rebuilds Emitters
// ---------------------------------------------------------------------------
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FS08WeatherSteadyTickNoRebuildTest, "Unmatched.S08.Weather.SteadyTickNoEmitterRebuild",
                                 EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FS08WeatherSteadyTickNoRebuildTest::RunTest(const FString&) {
  UWorld* World = UWorld::CreateWorld(EWorldType::Game, false, FName(TEXT("S08WeatherSteadyTickWorld")));
  if (!TestNotNull(TEXT("test world created"), World)) return false;
  GEngine->CreateNewWorldContext(EWorldType::Game).SetCurrentWorld(World);

  AActor* Owner = World->SpawnActor<AActor>();
  USceneComponent* Root = Owner ? NewObject<USceneComponent>(Owner, TEXT("Root")) : nullptr;
  if (Owner && Root) {
    Owner->SetRootComponent(Root);
    Root->RegisterComponent();
  }

  bool bOk = false;
  if (TestNotNull(TEXT("owner actor spawned"), Owner) && TestNotNull(TEXT("root component registered"), Root)) {
    FS08WeatherRuntime Runtime;
    Runtime.ConfigureForBoard(TEXT("sarpedon"), FVector2D(469.7, 312.7), TEXT("perf-regression-game"), TEXT("auto"),
                              TEXT("thunderstorm"), /*bInBench=*/false, /*bReducedMotion=*/false, /*bFrozen=*/false);

    const TArray<TObjectPtr<AActor>> EmptyLights;
    const FS08ConceptPasteRuntime EmptyPaste;
    const FS08ConceptPasteSpec EmptySpec;
    FS08WeatherFrameState State;

    // Tick #1: builds the Niagara emitter pool once and latches SpawnedVisualKey.
    Runtime.Tick(*Owner, Root, EmptyLights, nullptr, EmptyPaste, EmptySpec, /*bLightsOff=*/true, 0.016f, 1.0,
                 /*bReducedMotion=*/false, /*bFrozen=*/false, State);
    TestTrue(TEXT("Tick #1 weather active"), State.bActive);
    TestFalse(TEXT("Tick #1 latches non-empty SpawnedVisualKey"), Runtime.SpawnedVisualKey.IsEmpty());
    TestEqual(TEXT("Tick #1 rebuilds emitters exactly once"), Runtime.EmitterRebuildCount, 1);
    TestTrue(TEXT("Tick #1 spawns active thunderstorm emitters"), Runtime.ActiveEmitterCount() > 0);
    TestEqual(TEXT("Tick #1 applies emitter params once"), Runtime.EmitterParamUpdatesApplied, 1);
    TestEqual(TEXT("Tick #1 skips 0 emitter param updates"), Runtime.EmitterParamUpdatesSkipped, 0);

    const FString KeyAfterTick1 = Runtime.SpawnedVisualKey;
    const int32 EmittersAfterTick1 = Runtime.ActiveEmitterCount();

    // Ticks #2..#5: steady-state frames must NEVER rebuild emitters and MUST hit the dirty-cache skip!
    for (int32 Step = 1; Step <= 4; ++Step) {
      Runtime.Tick(*Owner, Root, EmptyLights, nullptr, EmptyPaste, EmptySpec, /*bLightsOff=*/true, 0.016f,
                   1.0 + Step * 0.016, /*bReducedMotion=*/false, /*bFrozen=*/false, State);
    }
    TestEqual(TEXT("SpawnedVisualKey stays latched across steady ticks"), Runtime.SpawnedVisualKey, KeyAfterTick1);
    TestEqual(TEXT("steady ticks perform 0 extra emitter rebuilds"), Runtime.EmitterRebuildCount, 1);
    TestEqual(TEXT("emitter count stays stable"), Runtime.ActiveEmitterCount(), EmittersAfterTick1);
    TestEqual(TEXT("dirty cache avoids re-applying emitter params"), Runtime.EmitterParamUpdatesApplied, 1);
    TestEqual(TEXT("dirty cache skips all 4 steady ticks"), Runtime.EmitterParamUpdatesSkipped, 4);

    // FinalStand toggle on same preset smoothly updates params WITHOUT rebuilding emitters.
    TestTrue(TEXT("FinalStand switcher toggle succeeds"),
             Runtime.SetSwitcherWeather(FString(), 0.5f, -1.0f, -1, /*FinalStand=*/1, false, 0.5f));
    Runtime.Tick(*Owner, Root, EmptyLights, nullptr, EmptyPaste, EmptySpec, /*bLightsOff=*/true, 0.25f, 1.5,
                 /*bReducedMotion=*/false, /*bFrozen=*/false, State);
    TestEqual(TEXT("FinalStand escalation causes 0 emitter rebuilds"), Runtime.EmitterRebuildCount, 1);
    TestEqual(TEXT("FinalStand escalation updates emitter params smoothly"), Runtime.EmitterParamUpdatesApplied, 2);

    Runtime.Clear();
    bOk = true;
  }

  if (Owner) Owner->Destroy();
  GEngine->DestroyWorldContext(World);
  World->DestroyWorld(false);
  return bOk;
}

#endif  // WITH_AUTOMATION_TESTS
