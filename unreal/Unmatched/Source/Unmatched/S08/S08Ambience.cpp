// AU-S4 + 29-Map Interactive Diorama Audio Routing — see S08Ambience.h.
#include "S08Ambience.h"

namespace S08AmbiencePrivate {
FString NormalizeAlphaNumLower(const FString& Input) {
  FString Out;
  Out.Reserve(Input.Len());
  for (const TCHAR C : Input) {
    if (FChar::IsAlnum(C)) Out.AppendChar(FChar::ToLower(C));
  }
  return Out;
}
}  // namespace S08AmbiencePrivate

FS08AmbPlan S08Ambience::PlanFor(const FString& MapKey) {
  FS08AmbPlan Plan;
  Plan.MapKey = MapKey;
  auto Spot = [](const TCHAR* Id, float MinS, float MaxS, float GainMul = 1.0f, const TCHAR* Follows = TEXT("")) {
    FS08AmbSpot S;
    S.BankId = Id;
    S.MinS = MinS;
    S.MaxS = MaxS;
    S.GainMul = GainMul;
    S.Follows = Follows;
    return S;
  };
  constexpr float DioGain = 0.28f;

  if (MapKey == TEXT("MARMOREAL")) {
    Plan.Beds = {TEXT("AMB-MARMOREAL-BED")};
    Plan.Spots = {Spot(TEXT("AMB-MARMOREAL-GUST"), 15, 40),
                  Spot(TEXT("AMB-MARMOREAL-PETALS"), 0, 0, 1.0f, TEXT("AMB-MARMOREAL-GUST")),
                  Spot(TEXT("AMB-MARMOREAL-LANTERN"), 20, 60),
                  Spot(TEXT("AMB-MARMOREAL-BIRD"), 90, 180)};
  } else if (MapKey == TEXT("SARPEDON")) {
    // No cannon shots: the cannons are static, a boom would be mistaken for combat.
    Plan.Beds = {TEXT("AMB-SARPEDON-BED"), TEXT("AMB-SARPEDON-FALLS"), TEXT("AMB-SARPEDON-FIRE-FORT"),
                 TEXT("AMB-SARPEDON-FIRE-BRAZIER"), TEXT("AMB-SARPEDON-BANNER")};
    Plan.Spots = {Spot(TEXT("AMB-SARPEDON-RIGGING"), 20, 50),
                  Spot(TEXT("AMB-SARPEDON-GULLS"), 60, 150),
                  Spot(TEXT("AMB-SARPEDON-CHAIN"), 90, 200)};
  } else if (MapKey == TEXT("BASKERVILLEMANOR")) {
    Plan.Beds = {TEXT("AMB-BASKERVILLEMANOR-BED"), TEXT("AMB-BASKERVILLEMANOR-FIREPLACE")};
    Plan.Spots = {Spot(TEXT("AMB-BASKERVILLEMANOR-CREAK"), 20, 55),
                  Spot(TEXT("AMB-BASKERVILLEMANOR-THUNDER"), 55, 135),
                  Spot(TEXT("AMB-BASKERVILLEMANOR-HOUND"), 80, 175)};
  } else if (MapKey == TEXT("SHERWOODFOREST")) {
    Plan.Beds = {TEXT("AMB-SHERWOODFOREST-BED"), TEXT("AMB-SHERWOODFOREST-BROOK")};
    Plan.Spots = {Spot(TEXT("AMB-SHERWOODFOREST-BIRDS"), 18, 48),
                  Spot(TEXT("AMB-SHERWOODFOREST-RUSTLE"), 22, 58),
                  Spot(TEXT("AMB-SHERWOODFOREST-HORN"), 95, 195)};
  } else if (MapKey == TEXT("SOHO")) {
    Plan.Beds = {TEXT("AMB-SOHO-BED"), TEXT("AMB-SOHO-GASLAMP")};
    Plan.Spots = {Spot(TEXT("AMB-SOHO-CARRIAGE"), 25, 65),
                  Spot(TEXT("AMB-SOHO-CHIME"), 65, 155),
                  Spot(TEXT("AMB-SOHO-FOGHORN"), 85, 185)};
  } else if (MapKey == TEXT("AZUCHICASTLE")) {
    Plan.Beds = {TEXT("AMB-MARMOREAL-BED")};
    Plan.Spots = {Spot(TEXT("AMB-MARMOREAL-GUST"), 18, 45),
                  Spot(TEXT("AMB-MARMOREAL-PETALS"), 0, 0, 1.0f, TEXT("AMB-MARMOREAL-GUST")),
                  Spot(TEXT("DIO-GONG-SOFT"), 75, 160, DioGain)};
  } else if (MapKey == TEXT("VENICE")) {
    Plan.Beds = {TEXT("AMB-DIORAMA-HARBOR")};
    Plan.Spots = {Spot(TEXT("AMB-SARPEDON-GULLS"), 55, 135),
                  Spot(TEXT("DIO-BELL-TOLL"), 75, 155, DioGain),
                  Spot(TEXT("DIO-WATER-SPLASH"), 30, 75, DioGain)};
  } else if (MapKey == TEXT("GLOBETHEATRE")) {
    Plan.Beds = {TEXT("AMB-DIORAMA-TAVERN")};
    Plan.Spots = {Spot(TEXT("DIO-WOOD-CREAK"), 25, 65, DioGain),
                  Spot(TEXT("DIO-LUTE-CHORD"), 65, 145, DioGain),
                  Spot(TEXT("AMB-MARMOREAL-LANTERN"), 30, 70)};
  } else if (MapKey == TEXT("YUKON")) {
    Plan.Beds = {TEXT("AMB-DIORAMA-WINTER"), TEXT("AMB-SHERWOODFOREST-BROOK")};
    Plan.Spots = {Spot(TEXT("AMB-MARMOREAL-GUST"), 20, 50),
                  Spot(TEXT("DIO-SNOW-CRUNCH"), 45, 100, DioGain),
                  Spot(TEXT("DIO-WOLF-HOWL"), 110, 210, DioGain)};
  } else if (MapKey == TEXT("YUKON1900")) {
    Plan.Beds = {TEXT("AMB-DIORAMA-WINTER"), TEXT("AMB-SHERWOODFOREST-BROOK")};
    Plan.Spots = {Spot(TEXT("DIO-WOOD-CREAK"), 25, 65, DioGain),
                  Spot(TEXT("DIO-GOLD-CLINK"), 55, 130, DioGain),
                  Spot(TEXT("DIO-STEAM-HISS"), 70, 150, DioGain)};
  } else if (MapKey == TEXT("HEOROT")) {
    Plan.Beds = {TEXT("AMB-DIORAMA-WINTER"), TEXT("AMB-SARPEDON-FIRE-FORT")};
    Plan.Spots = {Spot(TEXT("DIO-ICE-CRACK"), 40, 100, DioGain),
                  Spot(TEXT("DIO-WOOD-CREAK"), 30, 75, DioGain),
                  Spot(TEXT("DIO-WAR-HORN"), 110, 210, DioGain)};
  } else if (MapKey == TEXT("HANGINGGARDENS")) {
    Plan.Beds = {TEXT("AMB-SHERWOODFOREST-BROOK"), TEXT("AMB-MARMOREAL-BED")};
    Plan.Spots = {Spot(TEXT("AMB-SHERWOODFOREST-BIRDS"), 22, 55),
                  Spot(TEXT("DIO-LEAF-GUST"), 28, 68, DioGain),
                  Spot(TEXT("DIO-WATER-SPLASH"), 35, 80, DioGain)};
  } else if (MapKey == TEXT("KINGSOLOMONSMINE")) {
    Plan.Beds = {TEXT("AMB-DIORAMA-CAVERN"), TEXT("AMB-SARPEDON-FIRE-BRAZIER")};
    Plan.Spots = {Spot(TEXT("DIO-GOLD-CLINK"), 38, 88, DioGain),
                  Spot(TEXT("DIO-WATER-SPLASH"), 28, 68, DioGain),
                  Spot(TEXT("DIO-ARCANE-CHIME"), 65, 145, DioGain)};
  } else if (MapKey == TEXT("RAPTORPADDOCK")) {
    Plan.Beds = {TEXT("AMB-DIORAMA-JUNGLE")};
    Plan.Spots = {Spot(TEXT("DIO-DINO-RUMBLE"), 70, 155, DioGain),
                  Spot(TEXT("AMB-BASKERVILLEMANOR-THUNDER"), 75, 165),
                  Spot(TEXT("DIO-LEAF-GUST"), 28, 70, DioGain)};
  } else if (MapKey == TEXT("TREXPADDOCK")) {
    Plan.Beds = {TEXT("AMB-DIORAMA-JUNGLE")};
    Plan.Spots = {Spot(TEXT("AMB-BASKERVILLEMANOR-THUNDER"), 35, 90),
                  Spot(TEXT("DIO-DINO-RUMBLE"), 55, 125, DioGain),
                  Spot(TEXT("DIO-WATER-SPLASH"), 30, 75, DioGain)};
  } else if (MapKey == TEXT("HELLSKITCHEN")) {
    Plan.Beds = {TEXT("AMB-DIORAMA-URBAN"), TEXT("AMB-SOHO-BED")};
    Plan.Spots = {Spot(TEXT("DIO-NEON-BUZZ"), 30, 75, DioGain),
                  Spot(TEXT("DIO-STEAM-HISS"), 32, 78, DioGain),
                  Spot(TEXT("AMB-BASKERVILLEMANOR-THUNDER"), 90, 180)};
  } else if (MapKey == TEXT("HELICARRIER")) {
    Plan.Beds = {TEXT("AMB-DIORAMA-SCIFI")};
    Plan.Spots = {Spot(TEXT("DIO-TURBINE-WHINE"), 40, 95, DioGain),
                  Spot(TEXT("DIO-STEAM-HISS"), 28, 70, DioGain)};
  } else if (MapKey == TEXT("NAVYPIER")) {
    Plan.Beds = {TEXT("AMB-DIORAMA-HARBOR")};
    Plan.Spots = {Spot(TEXT("AMB-SARPEDON-GULLS"), 50, 130),
                  Spot(TEXT("AMB-SOHO-FOGHORN"), 85, 185),
                  Spot(TEXT("DIO-FAIR-CHIME"), 70, 155, DioGain)};
  } else if (MapKey == TEXT("SANCTUMSANCTORUM")) {
    Plan.Beds = {TEXT("AMB-DIORAMA-ARCANE")};
    Plan.Spots = {Spot(TEXT("DIO-ARCANE-CHIME"), 28, 70, DioGain),
                  Spot(TEXT("DIO-WOOD-CREAK"), 48, 110, DioGain),
                  Spot(TEXT("AMB-MARMOREAL-LANTERN"), 35, 80)};
  } else if (MapKey == TEXT("THERAFT")) {
    Plan.Beds = {TEXT("AMB-DIORAMA-SCIFI"), TEXT("AMB-DIORAMA-HARBOR")};
    Plan.Spots = {Spot(TEXT("DIO-STEAM-HISS"), 28, 70, DioGain),
                  Spot(TEXT("AMB-SARPEDON-CHAIN"), 75, 165)};
  } else if (MapKey == TEXT("KAERMORHEN")) {
    Plan.Beds = {TEXT("AMB-DIORAMA-WINTER"), TEXT("AMB-SARPEDON-FIRE-BRAZIER")};
    Plan.Spots = {Spot(TEXT("DIO-SNOW-CRUNCH"), 35, 85, DioGain),
                  Spot(TEXT("DIO-WOLF-HOWL"), 105, 205, DioGain),
                  Spot(TEXT("DIO-ARCANE-CHIME"), 70, 155, DioGain)};
  } else if (MapKey == TEXT("FAYRLUNDFOREST")) {
    Plan.Beds = {TEXT("AMB-SHERWOODFOREST-BED"), TEXT("AMB-DIORAMA-ARCANE")};
    Plan.Spots = {Spot(TEXT("AMB-SHERWOODFOREST-BIRDS"), 22, 55),
                  Spot(TEXT("DIO-ARCANE-CHIME"), 38, 88, DioGain),
                  Spot(TEXT("AMB-SHERWOODFOREST-RUSTLE"), 25, 65)};
  } else if (MapKey == TEXT("STREETSOFNOVIGRAD")) {
    Plan.Beds = {TEXT("AMB-DIORAMA-TAVERN"), TEXT("AMB-DIORAMA-HARBOR")};
    Plan.Spots = {Spot(TEXT("DIO-BELL-TOLL"), 65, 145, DioGain),
                  Spot(TEXT("DIO-LUTE-CHORD"), 60, 140, DioGain),
                  Spot(TEXT("AMB-SARPEDON-GULLS"), 70, 160)};
  } else if (MapKey == TEXT("NAGLFAR")) {
    Plan.Beds = {TEXT("AMB-DIORAMA-WINTER"), TEXT("AMB-SARPEDON-BED")};
    Plan.Spots = {Spot(TEXT("DIO-ICE-CRACK"), 28, 68, DioGain),
                  Spot(TEXT("AMB-SARPEDON-RIGGING"), 35, 85),
                  Spot(TEXT("AMB-SARPEDON-CHAIN"), 75, 165)};
  } else if (MapKey == TEXT("SUNNYDALEHIGH")) {
    Plan.Beds = {TEXT("AMB-DIORAMA-RURAL")};
    Plan.Spots = {Spot(TEXT("AMB-MARMOREAL-BIRD"), 65, 150),
                  Spot(TEXT("DIO-LEAF-GUST"), 30, 75, DioGain),
                  Spot(TEXT("DIO-WATER-SPLASH"), 45, 110, DioGain)};
  } else if (MapKey == TEXT("THEBRONZE")) {
    Plan.Beds = {TEXT("AMB-DIORAMA-CLUB")};
    Plan.Spots = {Spot(TEXT("DIO-CLUB-SYNTH"), 38, 88, DioGain),
                  Spot(TEXT("DIO-NEON-BUZZ"), 28, 70, DioGain),
                  Spot(TEXT("DIO-STEAM-HISS"), 45, 100, DioGain)};
  } else if (MapKey == TEXT("SANTASWORKSHOP")) {
    Plan.Beds = {TEXT("AMB-BASKERVILLEMANOR-FIREPLACE"), TEXT("AMB-DIORAMA-WINTER")};
    Plan.Spots = {Spot(TEXT("DIO-SLEIGH-BELLS"), 40, 95, DioGain),
                  Spot(TEXT("DIO-WOOD-CREAK"), 42, 98, DioGain),
                  Spot(TEXT("DIO-GOLD-CLINK"), 52, 120, DioGain)};
  } else if (MapKey == TEXT("MCMINNVILLEOR")) {
    Plan.Beds = {TEXT("AMB-DIORAMA-RURAL")};
    Plan.Spots = {Spot(TEXT("DIO-UFO-HUM"), 50, 115, DioGain),
                  Spot(TEXT("AMB-MARMOREAL-BIRD"), 75, 165),
                  Spot(TEXT("DIO-WOOD-CREAK"), 42, 98, DioGain)};
  } else if (MapKey == TEXT("POINTPLEASANT")) {
    Plan.Beds = {TEXT("AMB-DIORAMA-RURAL"), TEXT("AMB-DIORAMA-URBAN")};
    Plan.Spots = {Spot(TEXT("DIO-MOTH-FLUTTER"), 48, 115, DioGain),
                  Spot(TEXT("DIO-NEON-BUZZ"), 32, 78, DioGain),
                  Spot(TEXT("AMB-SOHO-FOGHORN"), 95, 195)};
  }
  return Plan;
}

FString S08Ambience::MapKeyOf(const FString& Board) {
  if (Board.IsEmpty()) return FString();
  // AUD-P2-13: match by canonical map slug/name first (check yukon1900/klondike before yukon).
  const FString Norm = S08AmbiencePrivate::NormalizeAlphaNumLower(Board);
  struct FKeyRow {
    const TCHAR* Token;
    const TCHAR* Key;
  };
  static const FKeyRow TokenTable[] = {
      {TEXT("marmoreal"), TEXT("MARMOREAL")},
      {TEXT("sarpedon"), TEXT("SARPEDON")},
      {TEXT("baskerville"), TEXT("BASKERVILLEMANOR")},
      {TEXT("sherwood"), TEXT("SHERWOODFOREST")},
      {TEXT("soho"), TEXT("SOHO")},
      {TEXT("azuchi"), TEXT("AZUCHICASTLE")},
      {TEXT("venice"), TEXT("VENICE")},
      {TEXT("globetheatre"), TEXT("GLOBETHEATRE")},
      {TEXT("yukon1900"), TEXT("YUKON1900")},
      {TEXT("klondike"), TEXT("YUKON1900")},
      {TEXT("yukon"), TEXT("YUKON")},
      {TEXT("heorot"), TEXT("HEOROT")},
      {TEXT("hanginggardens"), TEXT("HANGINGGARDENS")},
      {TEXT("kingsolomon"), TEXT("KINGSOLOMONSMINE")},
      {TEXT("solomonsmine"), TEXT("KINGSOLOMONSMINE")},
      {TEXT("raptorpaddock"), TEXT("RAPTORPADDOCK")},
      {TEXT("trexpaddock"), TEXT("TREXPADDOCK")},
      {TEXT("hellskitchen"), TEXT("HELLSKITCHEN")},
      {TEXT("helicarrier"), TEXT("HELICARRIER")},
      {TEXT("navypier"), TEXT("NAVYPIER")},
      {TEXT("sanctumsanctorum"), TEXT("SANCTUMSANCTORUM")},
      {TEXT("theraft"), TEXT("THERAFT")},
      {TEXT("kaermorhen"), TEXT("KAERMORHEN")},
      {TEXT("fayrlund"), TEXT("FAYRLUNDFOREST")},
      {TEXT("novigrad"), TEXT("STREETSOFNOVIGRAD")},
      {TEXT("naglfar"), TEXT("NAGLFAR")},
      {TEXT("sunnydale"), TEXT("SUNNYDALEHIGH")},
      {TEXT("thebronze"), TEXT("THEBRONZE")},
      {TEXT("santasworkshop"), TEXT("SANTASWORKSHOP")},
      {TEXT("mcminnville"), TEXT("MCMINNVILLEOR")},
      {TEXT("pointpleasant"), TEXT("POINTPLEASANT")},
  };
  for (const FKeyRow& Row : TokenTable) {
    if (Norm.Contains(Row.Token, ESearchCase::CaseSensitive)) return Row.Key;
  }
  // Prisma CUIDs (legacy fixtures, unit tests, and all 29 shipped boards).
  static const FKeyRow CuidTable[] = {
      {TEXT("c121b47f8d6eb28daccb76d05"), TEXT("MARMOREAL")},
      {TEXT("c7fa64a26c29a0835f2383e63"), TEXT("SARPEDON")},
      {TEXT("c925f5c36344a7239262d4c44"), TEXT("BASKERVILLEMANOR")},
      {TEXT("cmq7d5h3r0003wios7qxr84z5"), TEXT("BASKERVILLEMANOR")},
      {TEXT("c21e8cafc978d16d3f55accd4"), TEXT("SHERWOODFOREST")},
      {TEXT("cmq7d5h5p000qwiosr53zch30"), TEXT("SHERWOODFOREST")},
      {TEXT("cc92745cc858c94223a24c9be"), TEXT("SOHO")},
      {TEXT("cmq7d5h4u000gwiosdpgrc1dk"), TEXT("SOHO")},
      {TEXT("c35694c90dad4a499f4bfa0bd"), TEXT("AZUCHICASTLE")},
      {TEXT("c30f1a914a8bd6df3a8f3d780"), TEXT("VENICE")},
      {TEXT("c4afddd6965bc7dae56265d0b"), TEXT("GLOBETHEATRE")},
      {TEXT("c1cd2a658e5097ee3f0775de4"), TEXT("YUKON")},
      {TEXT("c2ed90f6e580748190b8cc8c9"), TEXT("YUKON1900")},
      {TEXT("cc955ce4da46ae88f3039fbf2"), TEXT("HEOROT")},
      {TEXT("c71a64d31063a846ab0b4e4a7"), TEXT("HANGINGGARDENS")},
      {TEXT("cdbb1c285d98a45bf18b1ae53"), TEXT("KINGSOLOMONSMINE")},
      {TEXT("c9c017740c89004fde863e5a0"), TEXT("RAPTORPADDOCK")},
      {TEXT("c08f2d63bf8cee05f2fa22fed"), TEXT("TREXPADDOCK")},
      {TEXT("cf2494bfb947a045ba63da0fb"), TEXT("HELLSKITCHEN")},
      {TEXT("c6a9f821ebd88d63ba48511b4"), TEXT("HELICARRIER")},
      {TEXT("cccb4750967948a67d0844af4"), TEXT("NAVYPIER")},
      {TEXT("c5f355ec51a65c6c012e8daee"), TEXT("SANCTUMSANCTORUM")},
      {TEXT("c4e1586a7f743bbaa9b917586"), TEXT("THERAFT")},
      {TEXT("c58b0368b09b9e53427c6b709"), TEXT("KAERMORHEN")},
      {TEXT("c917ff772c37a085a5235d04a"), TEXT("FAYRLUNDFOREST")},
      {TEXT("c8c3eb8fb826f1c042ce76a22"), TEXT("STREETSOFNOVIGRAD")},
      {TEXT("cea338b5e92a4fa19aed7d846"), TEXT("NAGLFAR")},
      {TEXT("cad1925510ba0beb4756ec753"), TEXT("SUNNYDALEHIGH")},
      {TEXT("c1926fd99bb119fadc0db4fe1"), TEXT("THEBRONZE")},
      {TEXT("cd8d9dcf2c7165fa066ea4cc9"), TEXT("SANTASWORKSHOP")},
      {TEXT("cb5918857c5d81b6533a7651a"), TEXT("MCMINNVILLEOR")},
      {TEXT("c5456e3876d2148c836d1fc1a"), TEXT("POINTPLEASANT")},
  };
  for (const FKeyRow& Row : CuidTable) {
    if (Board.Contains(Row.Token, ESearchCase::IgnoreCase)) return Row.Key;
  }
  return FString();
}

FString S08Ambience::MusicKeyOf(const FString& MapKey) {
  // Maps all 29 map keys onto the 5 orchestral MUS-MAP-* suites (matching map-vfx-specs.json v2.0).
  if (MapKey == TEXT("MARMOREAL") || MapKey == TEXT("AZUCHICASTLE") || MapKey == TEXT("HANGINGGARDENS")) {
    return TEXT("MARMOREAL");
  }
  if (MapKey == TEXT("SARPEDON") || MapKey == TEXT("HEOROT") || MapKey == TEXT("KINGSOLOMONSMINE") ||
      MapKey == TEXT("RAPTORPADDOCK") || MapKey == TEXT("TREXPADDOCK") || MapKey == TEXT("HELICARRIER") ||
      MapKey == TEXT("NAGLFAR")) {
    return TEXT("SARPEDON");
  }
  if (MapKey == TEXT("BASKERVILLEMANOR") || MapKey == TEXT("SANCTUMSANCTORUM") || MapKey == TEXT("THERAFT") ||
      MapKey == TEXT("KAERMORHEN") || MapKey == TEXT("SUNNYDALEHIGH") || MapKey == TEXT("MCMINNVILLEOR") ||
      MapKey == TEXT("POINTPLEASANT")) {
    return TEXT("BASKERVILLEMANOR");
  }
  if (MapKey == TEXT("SHERWOODFOREST") || MapKey == TEXT("YUKON") || MapKey == TEXT("YUKON1900") ||
      MapKey == TEXT("FAYRLUNDFOREST") || MapKey == TEXT("SANTASWORKSHOP")) {
    return TEXT("SHERWOODFOREST");
  }
  if (MapKey == TEXT("SOHO") || MapKey == TEXT("VENICE") || MapKey == TEXT("GLOBETHEATRE") ||
      MapKey == TEXT("HELLSKITCHEN") || MapKey == TEXT("NAVYPIER") || MapKey == TEXT("STREETSOFNOVIGRAD") ||
      MapKey == TEXT("THEBRONZE")) {
    return TEXT("SOHO");
  }
  return TEXT("MARMOREAL");
}

int64 FS08AmbienceScheduler::Interval(const FS08AmbSpot& Spot) {
  return static_cast<int64>(Rng.FRandRange(Spot.MinS, FMath::Max(Spot.MinS, Spot.MaxS)) * 1000.0f);
}

void FS08AmbienceScheduler::Start(const FS08AmbPlan& InPlan, int64 TMs, TArray<FString>& OutLines) {
  Plan = InPlan;
  Next.Reset();
  Followers.Reset();
  for (const FS08AmbSpot& S : Plan.Spots) Next.Add(S.Follows.IsEmpty() ? TMs + Interval(S) : MAX_int64);
  OutLines.Add(FString::Printf(TEXT("AMB map=%s beds=%d spots=%d t=%lld"), Plan.MapKey.IsEmpty() ? TEXT("-") : *Plan.MapKey,
                               Plan.Beds.Num(), Plan.Spots.Num(), static_cast<long long>(TMs)));
}

TArray<FS08AmbDueSpot> FS08AmbienceScheduler::TakeDueWeighted(int64 TMs, TArray<FString>& OutLines) {
  TArray<FS08AmbDueSpot> Due;
  for (int32 I = 0; I < Plan.Spots.Num(); ++I) {
    if (Next[I] > TMs) continue;
    const FS08AmbSpot& S = Plan.Spots[I];
    Due.Add({S.BankId, S.GainMul});
    Next[I] = TMs + Interval(S);
    for (const FS08AmbSpot& F : Plan.Spots) {
      if (F.Follows == S.BankId && Rng.FRand() < F.FollowChance) {
        Followers.Emplace(TMs + static_cast<int64>(F.FollowDelayS * 1000.0f), FS08AmbDueSpot{F.BankId, F.GainMul});
      }
    }
  }
  for (int32 I = 0; I < Followers.Num();) {
    if (Followers[I].Key <= TMs) {
      Due.Add(Followers[I].Value);
      Followers.RemoveAt(I);
    } else {
      ++I;
    }
  }
  for (const FS08AmbDueSpot& Spot : Due) {
    OutLines.Add(FString::Printf(TEXT("AMB spot=%s t=%lld"), *Spot.BankId, static_cast<long long>(TMs)));
  }
  return Due;
}

TArray<FString> FS08AmbienceScheduler::TakeDue(int64 TMs, TArray<FString>& OutLines) {
  const TArray<FS08AmbDueSpot> Weighted = TakeDueWeighted(TMs, OutLines);
  TArray<FString> Ids;
  Ids.Reserve(Weighted.Num());
  for (const FS08AmbDueSpot& Spot : Weighted) Ids.Add(Spot.BankId);
  return Ids;
}
