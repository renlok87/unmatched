// AU-S4 automation tests (docs/game-design/audio/02-audio-design.md), world-free:
//   Unmatched.S08.Audio.Bank      - the generated bank: every registry group present, VO lines with subtitles, the
//                                   character keys and hit types, the bag plays every variant before a repeat;
//   Unmatched.S08.Audio.Music     - states and gains: intro, combat (L2 in 400 ms, out 2.5 s after the 4 s tail), final
//                                   stand once, hero fallen, the result sting per hero / outcome, ducks;
//   Unmatched.S08.Audio.Vo        - one voice, priorities and interrupt, the 3 s gap, cooldowns, once-per-match,
//                                   harpy pitch versions, no repeat;
//   Unmatched.S08.Audio.Ambience  - plans per map, the spot schedule (seeded), followers, the map key of a board;
//   Unmatched.S08.Audio.Settings  - the bus volumes and the subtitle switches (console names, gains, defaults);
//   Unmatched.S08.Audio.Cues      - AU-S5: the deadline beeps, the push of an enemy figure, Medusa's gaze head,
//                                   the placement cascade;
//   Unmatched.S08.Audio.Limiter   - AU-S5: the mix bus never passes the ceiling, the bed keeps the make-up.
#if WITH_AUTOMATION_TESTS

#include "Misc/AutomationTest.h"
#include "Misc/PackageName.h"
#include "Dom/JsonObject.h"
#include "Dom/JsonValue.h"
#include "../S09/S09OpponentView.h"
#include "S08Ambience.h"
#include "S08AudioCues.h"
#include "S08CueSound.h"
#include "S08FlowController.h"
#include "S08MixLimiter.h"
#include "S08AudioBank.h"
#include "S08BoardModel.h"
#include "S08MusicDirector.h"
#include "S08UserSettings.h"
#include "S08VoDirector.h"
#include "Sound/SoundWave.h"

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FS08HuntsmanAudioTest, "Unmatched.S08.Audio.Huntsman",
                                 EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)
bool FS08HuntsmanAudioTest::RunTest(const FString&) {
  using S08AudioBank::EFighterSound;
  using S08AudioBank::FighterBank;
  const FString Key = S08AudioBank::CharacterKey(TEXT("Huntsman"));
  TestEqual(TEXT("sidekick key"), Key, FString(TEXT("HUNTSMAN")));
  TestEqual(TEXT("physical hit type unchanged"), S08AudioBank::HitType(Key), FString(TEXT("BLADE")));
  TestEqual(TEXT("generic blade"), FighterBank(EFighterSound::Hit, TEXT("ARTHUR")), FString(TEXT("CMB-HIT-BLADE")));
  TestEqual(TEXT("generic block"), FighterBank(EFighterSound::Block, TEXT("MEDUSA")), FString(TEXT("CMB-BLOCK-SHIELD")));
  TestEqual(TEXT("unlisted death"), FighterBank(EFighterSound::Death, FString()), FString(TEXT("DTH-TEMPLATE")));
  TestEqual(TEXT("existing death"), FighterBank(EFighterSound::Death, TEXT("MERLIN")), FString(TEXT("DTH-MERLIN")));
  TestTrue(TEXT("owner reaction remains available"), S08AudioBank::Find(TEXT("VO-LITTLERED-ALLY-DOWN")) != nullptr);

  struct FCase {
    EFighterSound Sound;
    const TCHAR* Id;
    int32 Count;
    float MinSeconds;
    float MaxSeconds;
  };
  const FCase Cases[] = {
      {EFighterSound::Lunge, TEXT("CMB-LUNGE-HUNTSMAN"), 3, .2f, .5f},
      {EFighterSound::Hit, TEXT("CMB-HIT-HUNTSMAN"), 3, .25f, 1.f},
      {EFighterSound::Block, TEXT("CMB-BLOCK-HUNTSMAN"), 2, .25f, .5f},
      {EFighterSound::Death, TEXT("DTH-HUNTSMAN"), 2, .6f, 1.3f},
  };
  FS08CueSound Player;
  TArray<FString> Lines;
  FS08AudioSettings Audio;
  Player.SetAudio(Audio, 0, true, Lines);
  Player.AssetResolver = [](const FString& Path) {
    const auto* Wave = LoadObject<USoundWave>(nullptr, *Path);
    return Wave ? Wave->GetName() : FString();
  };
  for (const FCase& C : Cases) {
    const FString Id = FighterBank(C.Sound, Key);
    TestEqual(C.Id, Id, FString(C.Id));
    const TArray<FString>* Paths = S08AudioBank::Find(Id);
    if (!TestNotNull(C.Id, Paths)) continue;
    TestEqual(C.Id, Paths->Num(), C.Count);
    TSet<FString> Picked;
    FString Previous;
    for (int32 I = 0; I < C.Count * 2; ++I) {
      const FString Path = Player.PickVariant(Id);
      TestTrue(C.Id, Paths->Contains(Path) && Path != Previous);
      Previous = Path;
      Picked.Add(Path);
      if (I < C.Count) {
        const USoundWave* Wave = LoadObject<USoundWave>(nullptr, *Path);
        if (!TestNotNull(*Path, Wave)) continue;
        TestTrue(*Path, !Wave->bLooping && Wave->NumChannels == 1 && Wave->Duration >= C.MinSeconds &&
                        Wave->Duration <= C.MaxSeconds);
      }
    }
    TestEqual(C.Id, Picked.Num(), C.Count);
    if (C.Sound == EFighterSound::Lunge) continue;
    FS08SoundRequest Req;
    const bool bDeath = C.Sound == EFighterSound::Death;
    Req.Point = bDeath ? ES08SoundPoint::Cue : ES08SoundPoint::Hit;
    Req.CueId = bDeath ? TEXT("CUE-013") : TEXT("CUE-011");
    Req.Subject = TEXT("f-1-sk0");
    Req.BankId = Id;
    Req.EventMs = Req.DueMs = 292;
    const auto Play = Player.Play(Req, 292, Lines);
    TestTrue(C.Id, Play.Result == ES08SoundResult::Played && Paths->Contains(Play.SoundPath));
    Audio.SfxPercent = 0;
    Player.SetAudio(Audio, 300, false, Lines);
    TestEqual(TEXT("respects SFX mute"), Player.Play(Req, 310, Lines).Result, ES08SoundResult::Silent);
    Audio.SfxPercent = 80;
    Player.SetAudio(Audio, 320, false, Lines);
  }
  return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FS08HuntsmanVoiceBankTest, "Unmatched.S08.Audio.HuntsmanVoice",
                                 EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)

bool FS08HuntsmanVoiceBankTest::RunTest(const FString&) {
  const FString Key = TEXT("HUNTSMAN");
  TArray<FS08BoardFighter> Fighters;
  auto Add = [&](const TCHAR* Owner, bool bHero) {
    FS08BoardFighter& F = Fighters.AddDefaulted_GetRef();
    F.Name = bHero ? TEXT("Little Red") : TEXT("Huntsman");
    F.OwnerId = Owner;
    F.Health = 7;
    F.X = 2;
    F.Y = 3;
    F.bIsHero = bHero;
    F.bIsSidekick = !bHero;
  };
  Add(TEXT("p1"), true);
  Add(TEXT("p2"), false);
  TestFalse(TEXT("other player's sidekick cannot answer"), S08AudioCues::HasHuntsmanPair(Fighters, TEXT("p1")));
  Add(TEXT("p1"), false);
  TestTrue(TEXT("living partners"), S08AudioCues::HasHuntsmanPair(Fighters, TEXT("p1")));
  TestFalse(TEXT("no owner"), S08AudioCues::HasHuntsmanPair(Fighters, FString()));
  Fighters[2].Health = 0;
  TestFalse(TEXT("no answer after defeat"), S08AudioCues::HasHuntsmanPair(Fighters, TEXT("p1")));
  Fighters[2].Health = 7;
  Fighters[2].bDefeated = true;
  TestFalse(TEXT("defeated flag takes precedence"), S08AudioCues::HasHuntsmanPair(Fighters, TEXT("p1")));
  Fighters[2].bDefeated = false;
  Fighters[0].Health = 0;
  TestFalse(TEXT("no answer after Red falls"), S08AudioCues::HasHuntsmanPair(Fighters, TEXT("p1")));
  TestTrue(TEXT("opening call"), S08AudioCues::CallsHuntsman(TEXT("LITTLERED-MATCH-START-01")));
  TestTrue(TEXT("turn call"), S08AudioCues::CallsHuntsman(TEXT("LITTLERED-TURN-START-03")));
  TestFalse(TEXT("no call on ally defeat"), S08AudioCues::CallsHuntsman(TEXT("LITTLERED-ALLY-DOWN-01")));
  TestFalse(TEXT("no unrelated reply"), S08AudioCues::CallsHuntsman(TEXT("LITTLERED-TURN-START-02")));

  struct FGroup { const TCHAR* Event; int32 Count; };
  const FGroup Groups[] = {
      {TEXT("ATTACK"), 4}, {TEXT("DEFEND"), 3}, {TEXT("HURT"), 3}, {TEXT("DEATH"), 2},
      {TEXT("ENEMY-DOWN"), 2}, {TEXT("ALLY-LOW"), 2}, {TEXT("CARD-TALE"), 2},
      {TEXT("CARD-TRAIL"), 2}, {TEXT("CARD-PELT"), 2}, {TEXT("REPLY"), 2},
  };
  TSet<FString> Heard;
  for (const FGroup& Group : Groups) {
    const FString BankId = TEXT("VO-HUNTSMAN-") + FString(Group.Event);
    const TArray<FString>* Paths = S08AudioBank::Find(BankId);
    if (!TestTrue(BankId, Paths && Paths->Num() == Group.Count)) continue;
    TestTrue(BankId, S08AudioCues::HasVoBankAsset(Key, Group.Event));
    for (const FString& Path : *Paths) {
      TestTrue(Path, Path.StartsWith(TEXT("/Game/Audio/VO/Huntsman/SW_VO_HUNTSMAN_")));
      const USoundWave* Wave = LoadObject<USoundWave>(nullptr, *Path);
      if (!TestNotNull(*Path, Wave)) continue;
      TestTrue(Path, !Wave->bLooping && Wave->NumChannels == 1 && Wave->Duration >= .2f && Wave->Duration <= 2.f);
      if (FString(Group.Event) == TEXT("DEATH")) TestTrue(TEXT("finishes before Red grieves"), Wave->Duration < 1.4f);
    }
    // Use the real director and random bag. Restart for once-per-match events.
    FS08VoOffer Offer;
    Offer.Speaker = Key;
    Offer.Event = Group.Event;
    Offer.bAnswer = Offer.Event == TEXT("REPLY");
    TSet<FString> Picks;
    for (int32 Seed = 0; Seed < 256 && Picks.Num() < Group.Count; ++Seed) {
      FS08VoDirector Director(Seed);
      TArray<FString> Trace;
      const FS08VoDecision D = Director.Offer(Offer, Trace);
      if (!D.bPlay) continue;
      const FS08VoLine* Line = S08AudioBank::FindVoLine(D.LineId);
      if (!TestTrue(D.LineId, Line && Line->Event == Offer.Event && Line->Fighter == Key &&
                                    Line->Path == D.Path && Paths->Contains(D.Path))) continue;
      const bool bEffort = Offer.Event == TEXT("DEATH") || Offer.Event == TEXT("HURT") ||
                           D.LineId == TEXT("HUNTSMAN-ATTACK-04");
      TestTrue(D.LineId, D.En.IsEmpty() == bEffort && D.Ru.IsEmpty() == bEffort);
      Picks.Add(D.Path);
      Heard.Add(D.LineId);
    }
    TestEqual(BankId + TEXT(" selectable variants"), Picks.Num(), Group.Count);
  }
  TestEqual(TEXT("all recorded takes reachable"), Heard.Num(), 24);
  FS08VoDirector Director;
  TArray<FString> Trace;
  FS08VoOffer Offer;
  Offer.Speaker = Key;
  Offer.Event = TEXT("DEATH");
  TestTrue(TEXT("fall voiced"), Director.Offer(Offer, Trace).bPlay);
  Director.Started(0, 1200);
  Offer.Speaker = TEXT("LITTLERED");
  Offer.Event = TEXT("ALLY-DOWN");
  Offer.TMs = 1400;
  TestTrue(TEXT("owner reaction still plays"), Director.Offer(Offer, Trace).bPlay);
  return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FS08AudioBankTest, "Unmatched.S08.Audio.Bank",
                                 EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)
bool FS08AudioBankTest::RunTest(const FString&) {
  for (const TCHAR* Id : {TEXT("UI-SELECT"), TEXT("UI-BTN-HOVER"), TEXT("UI-TURN-CHIME"), TEXT("CRD-DRAW"), TEXT("BRD-STEP"),
                          TEXT("CMB-HIT-BLADE"), TEXT("CMB-HIT-CLAW"), TEXT("CMB-HIT-ARROW"), TEXT("CMB-HIT-MAGIC"),
                          TEXT("CMB-BLOCK-SHIELD"), TEXT("DTH-ARTHUR"), TEXT("DTH-MEDUSA"), TEXT("DTH-ANCIENTLESHEN"),
                          TEXT("FX-PETRIFY"), TEXT("FX-LESHEN-CROWS"), TEXT("FX-LESHEN-HEART"), TEXT("DIO-WOLF-HOWL"),
                          TEXT("MUS-MENU-L1"), TEXT("MUS-MAP-MARMOREAL-L2"), TEXT("MUS-MAP-SARPEDON-L1"),
                          TEXT("MUS-MAP-BASKERVILLEMANOR-L1"), TEXT("MUS-MAP-BASKERVILLEMANOR-L2"),
                          TEXT("MUS-MAP-SHERWOODFOREST-L1"), TEXT("MUS-MAP-SHERWOODFOREST-L2"),
                          TEXT("MUS-MAP-SOHO-L1"), TEXT("MUS-MAP-SOHO-L2"),
                          TEXT("STG-MATCH-START"), TEXT("STG-WIN-ARTHUR"), TEXT("STG-LOSE-MEDUSA"), TEXT("STG-ABORTED"),
                          TEXT("STG-SIDEKICK-DOWN-ARTHUR"), TEXT("STG-SIDEKICK-DOWN-ENEMY"),
                          TEXT("AMB-MARMOREAL-BED"), TEXT("AMB-SARPEDON-FALLS"),
                          TEXT("AMB-BASKERVILLEMANOR-BED"), TEXT("AMB-BASKERVILLEMANOR-FIREPLACE"), TEXT("AMB-BASKERVILLEMANOR-HOUND"),
                          TEXT("AMB-SHERWOODFOREST-BED"), TEXT("AMB-SHERWOODFOREST-BROOK"), TEXT("AMB-SHERWOODFOREST-BIRDS"),
                          TEXT("AMB-SOHO-BED"), TEXT("AMB-SOHO-GASLAMP"), TEXT("AMB-SOHO-CARRIAGE"),
                          TEXT("VO-ARTHUR-ATTACK"),
                          TEXT("VO-HARPY-ATTACK-H2")}) {
    const TArray<FString>* V = S08AudioBank::Find(Id);
    TestTrue(FString(Id) + TEXT(" in the bank"), V && V->Num() > 0);
    if (V && V->Num()) TestTrue(FString(Id) + TEXT(" soft path"), (*V)[0].StartsWith(TEXT("/Game/Audio/")));
  }
  TestEqual("five step variants", S08AudioBank::Find(TEXT("BRD-STEP")) ? S08AudioBank::Find(TEXT("BRD-STEP"))->Num() : 0,
            5);
  const TArray<FS08VoLine>& VoiceLines = S08AudioBank::VoLines();
  TestEqual("1586 registered VO lines", VoiceLines.Num(), 1586);
  struct FVoiceCounts {
    const TCHAR* Key;
    int32 Lines;
    int32 Efforts;
  };
  const FVoiceCounts Counts[] = {
      {TEXT("DRACULA"), 42, 4}, {TEXT("INVISIBLEMAN"), 42, 4}, {TEXT("ODANOBUNAGA"), 42, 4},
      {TEXT("TOMOEGOZEN"), 42, 4}, {TEXT("HAMLET"), 42, 4}, {TEXT("TITANIA"), 42, 4},
      {TEXT("WILLIAMSHAKESPEARE"), 42, 4}, {TEXT("WAYWARDSISTER"), 14, 2},
      {TEXT("WAYWARDSISTER2"), 14, 1}, {TEXT("WAYWARDSISTER3"), 14, 1},
      {TEXT("LOKI"), 42, 4}, {TEXT("CHUPACABRA"), 42, 4},
      {TEXT("ANNIECHRISTMAS"), 42, 4}, {TEXT("DRJILLTRENT"), 42, 4},
      {TEXT("BLACKBEARD"), 42, 4}, {TEXT("PANDORA"), 42, 4},
      {TEXT("NIKOLATESLA"), 42, 4}, {TEXT("GOLDENBAT"), 42, 4},
      {TEXT("HARRYHOUDINI"), 42, 4}, {TEXT("THEGENIE"), 42, 4}, {TEXT("SUNWUKONG"), 42, 4},
      {TEXT("DRJEKYLL"), 23, 2}, {TEXT("MRHYDE"), 19, 2},
      {TEXT("YENNENGA"), 42, 4}, {TEXT("BLOODYMARY"), 42, 4},
      {TEXT("ACHILLES"), 42, 4}, {TEXT("BEOWULF"), 42, 4},
      {TEXT("LITTLERED"), 75, 8}, {TEXT("HUNTSMAN"), 24, 6}, {TEXT("ROBINHOOD"), 42, 4},
      {TEXT("BRUCELEE"), 42, 4}, {TEXT("MUHAMMADALI"), 42, 4},
      {TEXT("SHERLOCKHOLMES"), 42, 4}, {TEXT("SINBAD"), 42, 4},
      {TEXT("ALICE"), 42, 4}, {TEXT("BIGFOOT"), 42, 4},
      {TEXT("ANCIENTLESHEN"), 42, 4}, {TEXT("ANGEL"), 42, 4},
  };
  for (const FVoiceCounts& Expected : Counts) {
    const TCHAR* Fighter = Expected.Key;
    int32 FighterLines = 0;
    int32 Efforts = 0;
    TSet<FString> Paths;
    for (const FS08VoLine& Line : VoiceLines) {
      if (Line.Fighter != Fighter) continue;
      ++FighterLines;
      if (Line.En.IsEmpty()) ++Efforts;
      TestEqual(Line.Id + TEXT(" bilingual subtitle presence"), Line.Ru.IsEmpty(), Line.En.IsEmpty());
      const FString BankKey = FString::Printf(TEXT("VO-%s-%s"), Fighter, *Line.Event);
      const TArray<FString>* Assets = S08AudioBank::Find(BankKey);
      TestTrue(Line.Id + TEXT(" is in its event bank"), Assets && Assets->Contains(Line.Path));
      Paths.Add(Line.Path);
    }
    TestEqual(FString(Fighter) + TEXT(" recorded line count"), FighterLines, Expected.Lines);
    TestEqual(FString(Fighter) + TEXT(" one sound wave per line"), Paths.Num(), FighterLines);
    TestEqual(FString(Fighter) + TEXT(" recorded efforts without subtitles"), Efforts, Expected.Efforts);
  }
  for (const TCHAR* Hero : {TEXT("ODANOBUNAGA"), TEXT("TOMOEGOZEN"), TEXT("HAMLET"), TEXT("TITANIA"),
                            TEXT("WILLIAMSHAKESPEARE"), TEXT("WAYWARDSISTER")}) {
    for (const TCHAR* Event : {TEXT("SELECT"), TEXT("WIN"), TEXT("LOSE")}) {
      const FString Key = FString::Printf(TEXT("STG-%s-%s"), Event, Hero);
      const TArray<FString>* Motif = S08AudioBank::Find(Key);
      TestTrue(Key + TEXT(" has one musical cue"), Motif && Motif->Num() == 1);
    }
  }
  for (const TCHAR* Hero : {TEXT("ODANOBUNAGA"), TEXT("HAMLET"), TEXT("TITANIA"), TEXT("WILLIAMSHAKESPEARE")}) {
    const FString Key = FString::Printf(TEXT("STG-SIDEKICK-DOWN-%s"), Hero);
    const TArray<FString>* Motif = S08AudioBank::Find(Key);
    TestTrue(Key + TEXT(" has one musical cue"), Motif && Motif->Num() == 1);
  }
  TSet<FString> ExpansionCues;
  const auto TestExpansionCue = [&](const FString& Key) {
    const TArray<FString>* Motif = S08AudioBank::Find(Key);
    if (!TestTrue(Key + TEXT(" has one musical cue"), Motif && Motif->Num() == 1)) return;
    const FString& Path = (*Motif)[0];
    TestFalse(Key + TEXT(" uses a distinct sound"), ExpansionCues.Contains(Path));
    ExpansionCues.Add(Path);
    const USoundWave* Wave = LoadObject<USoundWave>(nullptr, *Path);
    if (TestNotNull(Key + TEXT(" sound loads"), Wave)) {
      TestTrue(Key + TEXT(" one-shot duration"), Wave->Duration >= 1.5f && Wave->Duration <= 4.f);
    }
  };
  for (const TCHAR* Hero : {TEXT("BLACKBEARD"), TEXT("CHUPACABRA"), TEXT("LOKI"), TEXT("PANDORA"),
                            TEXT("ANNIECHRISTMAS"), TEXT("DRJILLTRENT"), TEXT("NIKOLATESLA"), TEXT("GOLDENBAT"),
                            TEXT("BRUCELEE"), TEXT("SHERLOCKHOLMES"), TEXT("SINBAD"), TEXT("MUHAMMADALI"),
                            TEXT("ACHILLES"), TEXT("BEOWULF"), TEXT("LITTLERED"), TEXT("ROBINHOOD"),
                            TEXT("BLOODYMARY"), TEXT("ALICE"), TEXT("BIGFOOT"),
                            TEXT("ANCIENTLESHEN"), TEXT("ANGEL")}) {
    for (const TCHAR* Event : {TEXT("SELECT"), TEXT("WIN"), TEXT("LOSE")}) {
      TestExpansionCue(FString::Printf(TEXT("STG-%s-%s"), Event, Hero));
    }
  }
  for (const TCHAR* Hero : {TEXT("BLACKBEARD"), TEXT("PANDORA"), TEXT("ANNIECHRISTMAS"), TEXT("DRJILLTRENT"),
                            TEXT("SHERLOCKHOLMES"), TEXT("SINBAD"), TEXT("ACHILLES"), TEXT("BEOWULF"),
                            TEXT("LITTLERED"), TEXT("ROBINHOOD"), TEXT("ALICE"), TEXT("BIGFOOT"),
                            TEXT("ANCIENTLESHEN"), TEXT("ANGEL")}) {
    TestExpansionCue(FString(TEXT("STG-SIDEKICK-DOWN-")) + Hero);
  }
  TestEqual("Tomoe's ranged attack sound", S08AudioBank::HitType(TEXT("TOMOEGOZEN")), FString(TEXT("ARROW")));
  const FS08VoLine* L = S08AudioBank::FindVoLine(TEXT("ARTHUR-ATTACK-02"));
  TestTrue("a line with EN and RU", L && L->En == TEXT("For Camelot!") && !L->Ru.IsEmpty());
  const FS08VoLine* Effort = S08AudioBank::FindVoLine(TEXT("MEDUSA-HURT-01"));
  TestTrue("an effort has no subtitle", Effort && Effort->En.IsEmpty() && Effort->Ru.IsEmpty());
  TestEqual("character key", S08AudioBank::CharacterKey(TEXT("King Arthur")), FString(TEXT("ARTHUR")));
  TestEqual("harpy key", S08AudioBank::CharacterKey(TEXT("Harpies 2")), FString(TEXT("HARPY")));
  TestEqual("unknown hero", S08AudioBank::CharacterKey(TEXT("Unregistered Figure Test")), FString());
  TestEqual("angel key", S08AudioBank::CharacterKey(TEXT("Angel")), FString(TEXT("ANGEL")));
  TestEqual("faith key", S08AudioBank::CharacterKey(TEXT("Faith")), FString(TEXT("FAITH")));
  TestEqual("ancient leshen key", S08AudioBank::CharacterKey(TEXT("Ancient Leshen")), FString(TEXT("ANCIENTLESHEN")));
  TestEqual("achilles key", S08AudioBank::CharacterKey(TEXT("Achilles")), FString(TEXT("ACHILLES")));
  TestEqual("beowulf key", S08AudioBank::CharacterKey(TEXT("Beowulf")), FString(TEXT("BEOWULF")));
  TestEqual("bruce key", S08AudioBank::CharacterKey(TEXT("Bruce Lee")), FString(TEXT("BRUCELEE")));
  TestEqual("watson key", S08AudioBank::CharacterKey(TEXT("Dr. Watson")), FString(TEXT("WATSON")));
  TestEqual("angel cuts", S08AudioBank::HitType(TEXT("ANGEL")), FString(TEXT("BLADE")));
  TestEqual("faith cuts", S08AudioBank::HitType(TEXT("FAITH")), FString(TEXT("BLADE")));
  TestEqual("ancient leshen casts", S08AudioBank::HitType(TEXT("ANCIENTLESHEN")), FString(TEXT("MAGIC")));
  TestEqual("wolf claws", S08AudioBank::HitType(TEXT("WOLF")), FString(TEXT("CLAW")));
  TestEqual("achilles cuts", S08AudioBank::HitType(TEXT("ACHILLES")), FString(TEXT("BLADE")));
  TestEqual("beowulf cuts", S08AudioBank::HitType(TEXT("BEOWULF")), FString(TEXT("BLADE")));
  TestEqual("bruce hit", S08AudioBank::HitType(TEXT("BRUCELEE")), FString(TEXT("CLAW")));
  TestEqual("watson hit", S08AudioBank::HitType(TEXT("WATSON")), FString(TEXT("ARROW")));
  TestEqual("medusa shoots", S08AudioBank::HitType(TEXT("MEDUSA")), FString(TEXT("ARROW")));
  TestEqual("unknown blunt", S08AudioBank::HitType(FString()), FString(TEXT("BLUNT")));
  TArray<FS08BoardFighter> Sisters;
  for (int32 Number = 1; Number <= 3; ++Number) {
    FS08BoardFighter& Sister = Sisters.AddDefaulted_GetRef();
    Sister.Name = FString::Printf(TEXT("Wayward Sister %d"), Number);
    Sister.OwnerId = TEXT("own");
    Sister.Health = 6;
  }
  FS08BoardFighter EnemySister = Sisters[0];
  EnemySister.OwnerId = TEXT("other");
  Sisters.Add(EnemySister);
  TestEqual("all three living sisters may speak for their team",
            S08AudioBank::LivingSisterVoices(Sisters, TEXT("own"), TEXT("TURN-START")).Num(), 3);
  Sisters[0].Health = 0;
  Sisters[2].bDefeated = true;
  const TArray<FString> Surviving = S08AudioBank::LivingSisterVoices(Sisters, TEXT("own"), TEXT("VICTORY"));
  TestTrue("only the surviving sister on this side may speak",
           Surviving.Num() == 1 && Surviving[0] == TEXT("WAYWARDSISTER2"));
  TestTrue("the surviving sister does not borrow another voice's line",
           S08AudioBank::LivingSisterVoices(Sisters, TEXT("own"), TEXT("ENEMY-DOWN")).IsEmpty());
  Sisters[1].Health = 0;
  TestTrue("a fully defeated trio does not speak",
           S08AudioBank::LivingSisterVoices(Sisters, TEXT("own")).IsEmpty());

  // the bag: all variants once per round, no repeat across rounds
  FS08SoundBag Bag;
  FRandomStream Rng(7);
  const TArray<FString> V = {TEXT("a"), TEXT("b"), TEXT("c"), TEXT("d")};
  FString Prev;
  for (int32 Round = 0; Round < 25; ++Round) {
    TSet<FString> Seen;
    for (int32 I = 0; I < V.Num(); ++I) {
      const FString P = Bag.Pick(TEXT("k"), V, Rng);
      TestFalse("no immediate repeat", P == Prev);
      Prev = P;
      Seen.Add(P);
    }
    TestEqual("a round plays every variant", Seen.Num(), V.Num());
  }
  TestEqual("one variant", Bag.Pick(TEXT("one"), {TEXT("x")}, Rng), FString(TEXT("x")));
  TestEqual("no variant", Bag.Pick(TEXT("none"), {}, Rng), FString());
  return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FS08AudioMusicTest, "Unmatched.S08.Audio.Music",
                                 EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)
bool FS08AudioMusicTest::RunTest(const FString&) {
  FS08MusicDirector M;
  TArray<FString> Lines;
  M.StartMatch(TEXT("MARMOREAL"), 1000, Lines);
  TestEqual("intro line", Lines.Last(),
            FString(TEXT("MUSIC state=intro theme=MUS-MAP-MARMOREAL t=1000 sting=STG-MATCH-START")));
  TArray<FString> Stings = M.TakeStings();
  TestTrue("match-start sting", Stings.Num() == 1 && Stings[0] == TEXT("STG-MATCH-START"));
  FS08MusicMix Mix = M.Mix(1000);
  TestTrue("theme starts", Mix.bThemeChanged && Mix.Theme == TEXT("MUS-MAP-MARMOREAL"));
  TestFalse("only once", M.Mix(1001).bThemeChanged);
  Mix = M.Mix(6000);
  TestTrue("L1 up after the intro (no duck)", FMath::IsNearlyEqual(Mix.L1, 1.0f, 0.01f));
  TestTrue("L2 off", Mix.L2 < 0.01f);
  TestTrue("maneuver", M.GetState() == ES08MusicState::Maneuver);
  FS08MusicDirector Resumed;
  Resumed.StartMatch(TEXT("SARPEDON"), 1000, Lines, false);
  TestEqual("resume line", Lines.Last(), FString(TEXT("MUSIC state=maneuver theme=MUS-MAP-SARPEDON t=1000 reason=resume")));
  TestTrue("resume has no match-start sting", Resumed.TakeStings().IsEmpty());
  const FS08MusicMix ResumedMix = Resumed.Mix(3000);
  TestTrue("resume starts the map theme without the intro duck",
           ResumedMix.bThemeChanged && ResumedMix.Theme == TEXT("MUS-MAP-SARPEDON") &&
               FMath::IsNearlyEqual(ResumedMix.L1, 1.0f, 0.01f));
  M.CombatBegin(7000, Lines);
  TestTrue("combat state", M.GetState() == ES08MusicState::Combat);
  Mix = M.Mix(7400);
  TestTrue("L2 in after 400 ms (+4 dB)", FMath::IsNearlyEqual(Mix.L2, FMath::Pow(10.0f, 0.2f), 0.02f));
  M.CombatEnd(9000, Lines);
  TestTrue("L2 held during the tail", M.Mix(12000).L2 > 1.0f);
  M.Mix(13000);  // tail over: the ramp out starts
  TestTrue("L2 out 2.5 s later", M.Mix(15600).L2 < 0.01f);
  // final stand once: L2 rests at -8 dB
  M.HeroHp(4, 18, 16000, Lines);
  TestTrue("final stand", M.IsFinalStand() && Lines.Last().Contains(TEXT("state=final_stand")));
  const int32 Before = Lines.Num();
  M.HeroHp(3, 18, 16100, Lines);
  TestEqual("once", Lines.Num(), Before);
  TestTrue("L2 at -8 dB", FMath::IsNearlyEqual(M.Mix(20000).L2, FMath::Pow(10.0f, -0.4f), 0.02f));
  // VO ducks -6 dB
  M.SetVoActive(true, 20000);
  TestTrue("VO duck", FMath::IsNearlyEqual(M.Mix(20000).L1, 0.5f, 0.02f));
  M.SetVoActive(false, 20100);
  // hero fallen: both layers leave in 1.2 s
  M.HeroFallen(21000, Lines);
  TestTrue("fallen", M.Mix(22300).L1 < 0.01f && M.Mix(22300).L2 < 0.01f);
  // the result: the own hero's sting, then the quiet menu theme after the gap
  TestEqual("win sting", M.Result(ES08MatchOutcome::Win, TEXT("ARTHUR"), 23000, Lines), FString(TEXT("STG-WIN-ARTHUR")));
  TestTrue("result sting queued", M.TakeStings().Contains(TEXT("STG-WIN-ARTHUR")));
  Mix = M.Mix(30000);
  TestTrue("menu theme after the result", Mix.bThemeChanged && Mix.Theme == TEXT("MUS-MENU"));
  FS08MusicDirector N;
  TestEqual("lose sting", N.Result(ES08MatchOutcome::Lose, TEXT("MEDUSA"), 0, Lines), FString(TEXT("STG-LOSE-MEDUSA")));
  TestEqual("Dracula victory motif", N.Result(ES08MatchOutcome::Win, TEXT("DRACULA"), 0, Lines),
            FString(TEXT("STG-WIN-DRACULA")));
  TestEqual("Dracula defeat motif", N.Result(ES08MatchOutcome::Lose, TEXT("DRACULA"), 0, Lines),
            FString(TEXT("STG-LOSE-DRACULA")));
  TestEqual("Invisible Man victory motif", N.Result(ES08MatchOutcome::Win, TEXT("INVISIBLEMAN"), 0, Lines),
            FString(TEXT("STG-WIN-INVISIBLEMAN")));
  TestEqual("Invisible Man defeat motif", N.Result(ES08MatchOutcome::Lose, TEXT("INVISIBLEMAN"), 0, Lines),
            FString(TEXT("STG-LOSE-INVISIBLEMAN")));
  TestEqual("Jekyll and Hyde share the roster selection motif", S08AudioBank::CharacterKey(TEXT("Jekyll & Hyde")),
            FString(TEXT("DRJEKYLL")));
  TestEqual("Jekyll and Hyde victory motif", N.Result(ES08MatchOutcome::Win, TEXT("DRJEKYLL"), 0, Lines),
            FString(TEXT("STG-WIN-DRJEKYLL")));
  TestEqual("Yennenga defeat motif", N.Result(ES08MatchOutcome::Lose, TEXT("YENNENGA"), 0, Lines),
            FString(TEXT("STG-LOSE-YENNENGA")));
  for (const TCHAR* Hero : {TEXT("BRUCELEE"), TEXT("SHERLOCKHOLMES"), TEXT("SINBAD"), TEXT("MUHAMMADALI"),
                            TEXT("ACHILLES"), TEXT("BEOWULF"), TEXT("LITTLERED"), TEXT("ROBINHOOD"),
                            TEXT("BLOODYMARY")}) {
    TestEqual(FString(Hero) + TEXT(" victory motif"), N.Result(ES08MatchOutcome::Win, Hero, 0, Lines),
              FString(TEXT("STG-WIN-")) + Hero);
    TestEqual(FString(Hero) + TEXT(" defeat motif"), N.Result(ES08MatchOutcome::Lose, Hero, 0, Lines),
              FString(TEXT("STG-LOSE-")) + Hero);
  }
  TestEqual("fallback sting", N.Result(ES08MatchOutcome::Win, TEXT("ROBIN"), 0, Lines), FString(TEXT("STG-WIN")));
  TestEqual("aborted", N.Result(ES08MatchOutcome::Aborted, TEXT("ARTHUR"), 0, Lines), FString(TEXT("STG-ABORTED")));
  FS08MusicDirector Sidekicks;
  Sidekicks.SidekickDown(TEXT("ARTHUR"), 3, 1000, Lines);
  Sidekicks.SidekickDown(TEXT("DRACULA"), 4, 2000, Lines);
  Sidekicks.SidekickDown(FString(), 5, 3000, Lines);
  Sidekicks.SidekickDown(TEXT("YENNENGA"), 6, 4000, Lines);
  TestTrue("own motif when present, shared accent otherwise", Sidekicks.TakeStings() == TArray<FString>{
      TEXT("STG-SIDEKICK-DOWN-ARTHUR"), TEXT("STG-SIDEKICK-DOWN-ENEMY"), TEXT("STG-SIDEKICK-DOWN-ENEMY"),
      TEXT("STG-SIDEKICK-DOWN-YENNENGA")});
  Sidekicks.SidekickDown(TEXT("WILLIAMSHAKESPEARE"), 22, 5000, Lines);
  Sidekicks.SidekickDown(FString(), 22, 5001, Lines);
  Sidekicks.SidekickDown(TEXT("WILLIAMSHAKESPEARE"), 22, 5002, Lines);
  Sidekicks.SidekickDown(TEXT("WILLIAMSHAKESPEARE"), 23, 6000, Lines);
  TestTrue("simultaneous actor defeats play their motif once per snapshot", Sidekicks.TakeStings() == TArray<FString>{
      TEXT("STG-SIDEKICK-DOWN-WILLIAMSHAKESPEARE"), TEXT("STG-SIDEKICK-DOWN-ENEMY"),
      TEXT("STG-SIDEKICK-DOWN-WILLIAMSHAKESPEARE")});
  Sidekicks.StartMatch(TEXT("MARMOREAL"), 7000, Lines);
  Sidekicks.TakeStings();
  Sidekicks.SidekickDown(TEXT("WILLIAMSHAKESPEARE"), 23, 8000, Lines);
  TestTrue("the same sequence can play its motif in a new match", Sidekicks.TakeStings() == TArray<FString>{
      TEXT("STG-SIDEKICK-DOWN-WILLIAMSHAKESPEARE")});
  return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FS08AudioVoTest, "Unmatched.S08.Audio.Vo",
                                 EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)
bool FS08AudioVoTest::RunTest(const FString&) {
  FS08VoDirector Vo(1);
  TArray<FString> Lines;
  auto Offer = [&](const TCHAR* Event, const TCHAR* Speaker, int64 T, bool bAnswer = false) {
    FS08VoOffer O;
    O.Event = Event;
    O.Speaker = Speaker;
    O.TMs = T;
    O.bAnswer = bAnswer;
    return Vo.Offer(O, Lines);
  };
  FS08VoDecision D = Offer(TEXT("MATCH-START"), TEXT("ARTHUR"), 1000);
  TestTrue("match start plays", D.bPlay && D.LineId.StartsWith(TEXT("ARTHUR-MATCH-START-")) && !D.En.IsEmpty());
  TestTrue("trace", Lines.Last().StartsWith(TEXT("VO event=MATCH-START speaker=ARTHUR t=1000 result=played")));
  Vo.Started(1000, 2000);
  D = Offer(TEXT("HURT"), TEXT("MEDUSA"), 1500);
  TestTrue("busy: an equal or lower priority is dropped", !D.bPlay && D.Reason == TEXT("busy"));
  D = Offer(TEXT("DEATH"), TEXT("MEDUSA"), 1600);
  TestTrue("priority 1 interrupts", D.bPlay && D.bInterrupt);
  Vo.Started(1600, 800);
  Vo.Finished(2400);
  D = Offer(TEXT("CARD-EXCALIBUR"), TEXT("ARTHUR"), 3000);
  TestTrue("the 3 s gap", !D.bPlay && D.Reason == TEXT("gap"));
  D = Offer(TEXT("LOW-HP"), TEXT("ARTHUR"), 5000);
  TestTrue("low HP plays", D.bPlay);
  Vo.Finished(6000);
  D = Offer(TEXT("LOW-HP"), TEXT("ARTHUR"), 20000);
  TestTrue("once per match", !D.bPlay && D.Reason == TEXT("once"));
  // cooldowns and no repeat: hurt-big has a 10 s cooldown, two lines alternate
  D = Offer(TEXT("HURT-BIG"), TEXT("MEDUSA"), 30000);
  const FString First = D.LineId;
  Vo.Finished(31000);
  D = Offer(TEXT("HURT-BIG"), TEXT("MEDUSA"), 35000);
  TestTrue("cooldown", !D.bPlay && D.Reason == TEXT("cooldown"));
  D = Offer(TEXT("HURT-BIG"), TEXT("MEDUSA"), 41000);
  TestTrue("the other line next", D.bPlay && D.LineId != First);
  Vo.Finished(42000);
  // harpies: the pitch version of the harpy
  FS08VoOffer H;
  H.Event = TEXT("DEATH");
  H.Speaker = TEXT("HARPY");
  H.HarpyIndex = 3;
  H.TMs = 50000;
  D = Vo.Offer(H, Lines);
  TestTrue("harpy 3 cry", D.bPlay && D.Path.Contains(TEXT("_H3")) && D.En.IsEmpty());
  Vo.Finished(51000);
  // an unknown speaker (a hero without VO) stays silent
  D = Offer(TEXT("ATTACK"), TEXT("ROBIN"), 60000);
  TestTrue("no lines", !D.bPlay);
  // rules
  TestEqual("attack chance", FS08VoDirector::RuleFor(TEXT("ARTHUR"), TEXT("ATTACK")).Chance, 0.5f);
  TestEqual("medusa ability chance", FS08VoDirector::RuleFor(TEXT("MEDUSA"), TEXT("ABILITY")).Chance, 0.7f);
  TestEqual("death priority", FS08VoDirector::RuleFor(TEXT("MERLIN"), TEXT("DEATH")).Priority, 1);
  TestEqual("idle priority", FS08VoDirector::RuleFor(TEXT("ARTHUR"), TEXT("IDLE")).Priority, 5);
  return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FS08AudioAmbienceTest, "Unmatched.S08.Audio.Ambience",
                                 EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)
bool FS08AudioAmbienceTest::RunTest(const FString&) {
  TestEqual("marmoreal by profile", S08Ambience::MapKeyOf(TEXT("marmoreal-original")), FString(TEXT("MARMOREAL")));
  TestEqual("sarpedon by board id", S08Ambience::MapKeyOf(TEXT("c7fa64a26c29a0835f2383e63")), FString(TEXT("SARPEDON")));
  TestEqual("baskerville by board id", S08Ambience::MapKeyOf(TEXT("c925f5c36344a7239262d4c44")), FString(TEXT("BASKERVILLEMANOR")));
  TestEqual("sherwood by board id", S08Ambience::MapKeyOf(TEXT("c21e8cafc978d16d3f55accd4")), FString(TEXT("SHERWOODFOREST")));
  TestEqual("soho by board id", S08Ambience::MapKeyOf(TEXT("cc92745cc858c94223a24c9be")), FString(TEXT("SOHO")));
  TestEqual("a synthetic board has none", S08Ambience::MapKeyOf(TEXT("cobble-5x6")), FString());
  const FS08AmbPlan Sarp = S08Ambience::PlanFor(TEXT("SARPEDON"));
  TestEqual("sarpedon beds", Sarp.Beds.Num(), 5);
  TestFalse("no cannon shots", Sarp.Spots.ContainsByPredicate([](const FS08AmbSpot& S) {
    return S.BankId.Contains(TEXT("CANNON"));
  }));
  TestEqual("baskerville beds", S08Ambience::PlanFor(TEXT("BASKERVILLEMANOR")).Beds.Num(), 2);
  TestEqual("baskerville spots", S08Ambience::PlanFor(TEXT("BASKERVILLEMANOR")).Spots.Num(), 3);
  TestEqual("sherwood beds", S08Ambience::PlanFor(TEXT("SHERWOODFOREST")).Beds.Num(), 2);
  TestEqual("sherwood spots", S08Ambience::PlanFor(TEXT("SHERWOODFOREST")).Spots.Num(), 3);
  TestEqual("soho beds", S08Ambience::PlanFor(TEXT("SOHO")).Beds.Num(), 2);
  TestEqual("soho spots", S08Ambience::PlanFor(TEXT("SOHO")).Spots.Num(), 3);
  TestEqual("empty plan", S08Ambience::PlanFor(TEXT("COBBLE")).Beds.Num(), 0);
  FS08AmbienceScheduler A(3);
  TArray<FString> Lines;
  A.Start(S08Ambience::PlanFor(TEXT("MARMOREAL")), 0, Lines);
  TestEqual("start line", Lines.Last(), FString(TEXT("AMB map=MARMOREAL beds=1 spots=4 t=0")));
  int32 Gusts = 0, Petals = 0, Total = 0;
  for (int64 T = 0; T <= 600000; T += 100) {
    for (const FString& Id : A.TakeDue(T, Lines)) {
      ++Total;
      Gusts += Id == TEXT("AMB-MARMOREAL-GUST");
      Petals += Id == TEXT("AMB-MARMOREAL-PETALS");
    }
  }
  TestTrue("gusts every 15-40 s over 10 min", Gusts >= 15 && Gusts <= 40);
  TestTrue("petals follow some gusts", Petals > 0 && Petals <= Gusts);
  TestTrue("spots are sparse (< 1 per 6 s)", Total < 100);
  return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FS08AudioSettingsTest, "Unmatched.S08.Audio.Settings",
                                 EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)
bool FS08AudioSettingsTest::RunTest(const FString&) {
  FS08AudioSettings A;
  TestEqual("music default 60", A.BusGain(TEXT("Music")), 0.6f);
  TestEqual("sfx default 80", A.BusGain(TEXT("SFX")), 0.8f);
  TestEqual("ui default 80", A.BusGain(TEXT("UI")), 0.8f);
  TestEqual("vo default 80", A.BusGain(TEXT("VO")), 0.8f);
  TestEqual("ambience default 60", A.BusGain(TEXT("Ambience")), 0.6f);
  TestTrue("subtitles on by default", A.bSubtitles);
  TestFalse("describe sounds off by default", A.bDescribeSounds);
  US08UserSettings* S = NewObject<US08UserSettings>();
  FString Error;
  TestTrue("music=35", S->ApplySetting(TEXT("music"), TEXT("35"), Error));
  TestTrue("vo=0", S->ApplySetting(TEXT("vo"), TEXT("0"), Error));
  TestTrue("subtitles=0", S->ApplySetting(TEXT("subtitles"), TEXT("0"), Error));
  TestFalse("sfx=150 refused", S->ApplySetting(TEXT("sfx"), TEXT("150"), Error));
  const FS08AudioSettings Saved = S->GetSavedAudio();
  TestEqual("music stored", Saved.MusicPercent, 35);
  TestEqual("vo stored", Saved.VoPercent, 0);
  TestFalse("subtitles stored", Saved.bSubtitles);
  TestTrue("describe has the buses", S->Describe().Contains(TEXT("music=35 sfx=80 ui=80 vo=0 subtitles=0")));
  return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FS08AudioCuesTest, "Unmatched.S08.Audio.Cues",
                                 EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FS08AudioCuesTest::RunTest(const FString& Parameters) {
  // the deadline: WARN once at <= 10 s, TICK on 5..1 once each, nothing after expiry, a new key starts over
  FS08DeadlineBeeper Beeper;
  TestEqual("30 s: nothing", Beeper.Feed(TEXT("d1"), 29.8), FString());
  TestEqual("10 s: warn", Beeper.Feed(TEXT("d1"), 9.9), FString(TEXT("UI-TIMER-WARN")));
  TestEqual("warn once", Beeper.Feed(TEXT("d1"), 9.6), FString());
  TestEqual("5 s: tick", Beeper.Feed(TEXT("d1"), 4.9), FString(TEXT("UI-TIMER-TICK")));
  TestEqual("same second: no repeat", Beeper.Feed(TEXT("d1"), 4.3), FString());
  TestEqual("4 s: tick", Beeper.Feed(TEXT("d1"), 3.95), FString(TEXT("UI-TIMER-TICK")));
  TestEqual("a skipped second ticks once", Beeper.Feed(TEXT("d1"), 1.5), FString(TEXT("UI-TIMER-TICK")));
  TestEqual("expired: silent", Beeper.Feed(TEXT("d1"), -0.2), FString());
  TestEqual("a new deadline warns again", Beeper.Feed(TEXT("d2"), 8.0), FString(TEXT("UI-TIMER-WARN")));
  FS08DeadlineBeeper Late;
  TestEqual("a late join in the last seconds ticks", Late.Feed(TEXT("d3"), 2.2), FString(TEXT("UI-TIMER-TICK")));
  TestEqual("and never warns after", Late.Feed(TEXT("d3"), 2.1), FString());

  // the push: an EFFECT trail moving a figure of another player; a maneuver or an own figure is a plain step
  FS09LastMovement Trail;
  Trail.bValid = true;
  Trail.PlayerId = TEXT("p1");
  Trail.Source = TEXT("EFFECT");
  Trail.Moves.AddDefaulted_GetRef().FighterId = TEXT("enemy");
  Trail.Moves.AddDefaulted_GetRef().FighterId = TEXT("own");
  Trail.Moves.AddDefaulted_GetRef().FighterId = TEXT("unknown");
  auto OwnerOf = [](const FString& Id) -> FString {
    return Id == TEXT("enemy") ? TEXT("p2") : Id == TEXT("own") ? TEXT("p1") : FString();
  };
  const TArray<FString> Pushed = S08AudioCues::PushedFighters(Trail, OwnerOf);
  TestTrue("only the enemy figure is pushed", Pushed.Num() == 1 && Pushed[0] == TEXT("enemy"));
  Trail.Source = TEXT("MANEUVER");
  TestEqual("a maneuver pushes nobody", S08AudioCues::PushedFighters(Trail, OwnerOf).Num(), 0);
  Trail.Source = TEXT("EFFECT");
  Trail.bValid = false;
  TestEqual("no trail, no push", S08AudioCues::PushedFighters(Trail, OwnerOf).Num(), 0);

  for (const TCHAR* Name : {TEXT("King Arthur"), TEXT("Medusa"), TEXT("Oda Nobunaga"), TEXT("Tomoe Gozen"),
                            TEXT("Hamlet"), TEXT("Titania"), TEXT("Dracula"), TEXT("Invisible Man"),
                            TEXT("Shakespeare"), TEXT("The Wayward Sisters"), TEXT("Harry Houdini"), TEXT("The Genie"),
                            TEXT("Sun Wukong"), TEXT("Jekyll & Hyde"), TEXT("Yennenga")}) {
    const FString Key = S08AudioBank::CharacterKey(Name);
    TestEqual(FString(Name) + TEXT(" selection voice follows the sting"),
              S08AudioCues::HeroSelectVoiceDelayMs(Key), 2000);
  }
  for (const TCHAR* Name : {TEXT("Loki"), TEXT("Chupacabra"), TEXT("Annie Christmas"), TEXT("Dr. Jill Trent"),
                            TEXT("Blackbeard"), TEXT("Pandora"), TEXT("Nikola Tesla"), TEXT("Golden Bat"),
                            TEXT("Bruce Lee"), TEXT("Sherlock Holmes"), TEXT("Sinbad"), TEXT("Muhammad Ali"),
                            TEXT("Achilles"), TEXT("Beowulf"), TEXT("Little Red"), TEXT("Robin Hood"),
                            TEXT("Bloody Mary"), TEXT("Alice"), TEXT("Bigfoot"),
                            TEXT("Ancient Leshen"), TEXT("Angel")}) {
    const FString Key = S08AudioBank::CharacterKey(Name);
    TestEqual(FString(Name) + TEXT(" selection voice follows the longer sting"),
              S08AudioCues::HeroSelectVoiceDelayMs(Key), 2260);
  }
  TestEqual("no selection voice for an unknown hero", S08AudioCues::HeroSelectVoiceDelayMs(FString()), INDEX_NONE);

  const TSharedRef<FJsonObject> PublicMetadata = MakeShared<FJsonObject>();
  const TSharedPtr<FJsonValue> PublicBody = MakeShared<FJsonValueObject>(PublicMetadata);
  const TSharedRef<FJsonObject> Receipt = MakeShared<FJsonObject>();
  const TSharedPtr<FJsonValue> Fighters = MakeShared<FJsonValueArray>(TArray<TSharedPtr<FJsonValue>>{});
  TArray<FS08Cue> Cues;
  FS08FlowController::ComputeCues(9, Fighters, Fighters, FS08BoardModel(), PublicBody, nullptr, Cues);
  TestTrue("no cue before confirming the ability", Cues.IsEmpty());
  PublicMetadata->SetObjectField(TEXT("lastExpansionAbility"), Receipt);
  Receipt->SetStringField(TEXT("heroSlug"), TEXT("pandora"));
  Receipt->SetNumberField(TEXT("sequenceNumber"), 9);
  FS08FlowController::ComputeCues(9, Fighters, Fighters, FS08BoardModel(), PublicBody, nullptr, Cues);
  TestTrue("Pandora speaks after the opening is confirmed", Cues.Num() == 1 &&
      Cues[0].Type == ES08CueType::HeroAbilityVoice && Cues[0].HeroKey == TEXT("PANDORA"));
  FS08FlowController::ComputeCues(10, Fighters, Fighters, FS08BoardModel(), PublicBody, nullptr, Cues);
  TestTrue("a retained receipt does not fire on subsequent reveals", Cues.IsEmpty());
  Receipt->SetStringField(TEXT("heroSlug"), TEXT("blackbeard"));
  Receipt->SetNumberField(TEXT("sequenceNumber"), 10);
  FS08FlowController::ComputeCues(10, Fighters, Fighters, FS08BoardModel(), PublicBody, nullptr, Cues);
  TestTrue("Blackbeard speaks after the purchase is confirmed", Cues.Num() == 1 &&
      Cues[0].Type == ES08CueType::HeroAbilityVoice && Cues[0].HeroKey == TEXT("BLACKBEARD"));

  // HeroAbilityVoice precedes DamageCues on the same seq (e.g. Pandora Pain opening does not get suppressed by enemy HURT)
  auto MakeFighterJson = [](const TCHAR* Id, int32 Hp) -> TSharedPtr<FJsonValue> {
    TSharedRef<FJsonObject> Obj = MakeShared<FJsonObject>();
    Obj->SetStringField(TEXT("id"), Id);
    Obj->SetNumberField(TEXT("health"), Hp);
    Obj->SetBoolField(TEXT("isDefeated"), false);
    return MakeShared<FJsonValueObject>(Obj);
  };
  const TSharedPtr<FJsonValue> OldHurt = MakeShared<FJsonValueArray>(TArray<TSharedPtr<FJsonValue>>{MakeFighterJson(TEXT("e1"), 10)});
  const TSharedPtr<FJsonValue> NewHurt = MakeShared<FJsonValueArray>(TArray<TSharedPtr<FJsonValue>>{MakeFighterJson(TEXT("e1"), 9)});
  Receipt->SetStringField(TEXT("heroSlug"), TEXT("pandora"));
  Receipt->SetNumberField(TEXT("sequenceNumber"), 11);
  FS08FlowController::ComputeCues(11, OldHurt, NewHurt, FS08BoardModel(), PublicBody, nullptr, Cues);
  TestTrue("HeroAbilityVoice precedes FighterDamaged on the same sequence",
           Cues.Num() == 2 && Cues[0].Type == ES08CueType::HeroAbilityVoice && Cues[0].HeroKey == TEXT("PANDORA") &&
               Cues[1].Type == ES08CueType::FighterDamaged && Cues[1].FighterId == TEXT("e1"));

  // HasVoBankAsset gates unrecorded VO banks without blocking voiced heroes
  TestTrue("voiced hero bank reports available asset", S08AudioCues::HasVoBankAsset(TEXT("ARTHUR"), TEXT("ATTACK")));
  TestTrue("voiced harpy bank reports available asset", S08AudioCues::HasVoBankAsset(TEXT("HARPY"), TEXT("DEATH"), 3));
  TestFalse("unregistered hero bank reports no asset", S08AudioCues::HasVoBankAsset(TEXT("UNREGISTERED"), TEXT("ATTACK")));
  TestFalse("empty event reports no asset", S08AudioCues::HasVoBankAsset(TEXT("ARTHUR"), FString()));
  for (const TCHAR* Hero : {TEXT("BLACKBEARD"), TEXT("PANDORA"), TEXT("NIKOLATESLA"), TEXT("GOLDENBAT"),
                            TEXT("HARRYHOUDINI"), TEXT("THEGENIE"), TEXT("SUNWUKONG"),
                            TEXT("DRJEKYLL"), TEXT("MRHYDE"), TEXT("YENNENGA"), TEXT("BLOODYMARY"),
                            TEXT("ACHILLES"), TEXT("BEOWULF"), TEXT("LITTLERED"), TEXT("ROBINHOOD"),
                            TEXT("BRUCELEE"), TEXT("MUHAMMADALI"), TEXT("SHERLOCKHOLMES"), TEXT("SINBAD"),
                            TEXT("ALICE"), TEXT("BIGFOOT"), TEXT("ANCIENTLESHEN"), TEXT("ANGEL")}) {
    TestTrue(FString(Hero) + TEXT(" HasVoBankAsset reports available asset"),
             S08AudioCues::HasVoBankAsset(Hero, TEXT("ATTACK")));
  }

  // Medusa's gaze head and the placement cascade
  TestTrue("gaze head", S08AudioCues::IsMedusaGazeHead(TEXT("ability-medusa-target-p3")));
  TestFalse("another head", S08AudioCues::IsMedusaGazeHead(TEXT("card-effect-17")));
  const TArray<int32> Setup = S08AudioCues::SetupDelays(8);
  TestTrue("at most 6 placements, 140 ms apart", Setup.Num() == 6 && Setup[0] == 300 && Setup[5] == 1000);

  TestFalse("a missing match ID has no matchup intro", S08AudioCues::UseMatchupIntro(FString()));
  int32 MatchupIntros = 0;
  for (int32 Index = 0; Index < 100; ++Index) {
    MatchupIntros += S08AudioCues::UseMatchupIntro(FString::Printf(TEXT("match-%d"), Index));
  }
  TestTrue("match IDs distribute the matchup intro around half the matches", MatchupIntros >= 35 && MatchupIntros <= 65);

  // the room: a new room for its host alone creates, a viewer who joins hears the join; then join / ready / leave
  // of the other player, nothing on a repeated answer
  FS08RoomState Empty, Room;
  Room.GameId = TEXT("g1");
  Room.HostId = TEXT("me");
  Room.Players.AddDefaulted_GetRef().UserId = TEXT("me");
  TestTrue("create", S08AudioCues::RoomSounds(Empty, Room, TEXT("me")) == TArray<FString>{TEXT("UI-ROOM-CREATE")});
  TestTrue("a room without the viewer is silent", S08AudioCues::RoomSounds(Empty, Room, TEXT("other")).Num() == 0);
  FS08RoomState Two = Room;
  Two.Players.AddDefaulted_GetRef().UserId = TEXT("other");
  TestTrue("the other joins", S08AudioCues::RoomSounds(Room, Two, TEXT("me")) == TArray<FString>{TEXT("UI-ROOM-JOIN")});
  TestTrue("the joiner itself", S08AudioCues::RoomSounds(Empty, Two, TEXT("other")) == TArray<FString>{TEXT("UI-ROOM-JOIN")});
  FS08RoomState Ready = Two;
  Ready.Players[1].bIsReady = true;
  TestTrue("ready", S08AudioCues::RoomSounds(Two, Ready, TEXT("me")) == TArray<FString>{TEXT("UI-ROOM-READY")});
  TestEqual("a repeated answer is silent", S08AudioCues::RoomSounds(Ready, Ready, TEXT("me")).Num(), 0);
  TestTrue("the other leaves", S08AudioCues::RoomSounds(Ready, Room, TEXT("me")) == TArray<FString>{TEXT("UI-ROOM-LEAVE")});
  return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FS08AudioLimiterTest, "Unmatched.S08.Audio.Limiter",
                                 EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FS08AudioLimiterTest::RunTest(const FString& Parameters) {
  // the mix bus: +5 dB make-up, a 2 ms transient at full scale stays under the -1.5 dBFS ceiling, a quiet bed passes
  // with the make-up only, and the output is the input delayed by the look-ahead
  FS08PeakLimiter L;
  L.Init(2, 48000.0f, -1.5f, 5.0f, 5.0f, 120.0f);
  const int32 Frames = 48000;
  TArray<float> In, Out;
  In.SetNumZeroed(Frames * 2);
  Out.SetNumZeroed(Frames * 2);
  for (int32 I = 0; I < Frames; ++I) {
    const float Bed = 0.1f * FMath::Sin(I * 0.05f);
    const float Spike = (I >= 24000 && I < 24096) ? 0.9f * FMath::Sin(I * 0.7f) : 0.0f;
    In[I * 2] = Bed + Spike;
    In[I * 2 + 1] = Bed - Spike;
  }
  for (int32 Block = 0; Block < Frames; Block += 1024) {
    const int32 N = FMath::Min(1024, Frames - Block);
    L.Process(In.GetData() + Block * 2, Out.GetData() + Block * 2, N);
  }
  float Peak = 0.0f;
  for (const float V : Out) Peak = FMath::Max(Peak, FMath::Abs(V));
  const float Ceiling = FMath::Pow(10.0f, -1.5f / 20.0f);
  TestTrue(TEXT("no sample over the ceiling"), Peak <= Ceiling + 1e-6f);
  TestTrue(TEXT("the transient was limited"), L.MinGain() < 0.6f);
  const int32 Delay = 240;  // 5 ms at 48 kHz
  const float Makeup = FMath::Pow(10.0f, 5.0f / 20.0f);
  TestTrue(TEXT("the bed before the transient: make-up only, delayed by the look-ahead"),
           FMath::IsNearlyEqual(Out[(12000 + Delay) * 2], In[12000 * 2] * Makeup, 1e-4f));
  TestTrue(TEXT("the bed recovers after the release"),
           FMath::IsNearlyEqual(Out[(47000 + Delay) * 2], In[47000 * 2] * Makeup, 5e-3f));
  return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FS08LittleRedAudioTest, "Unmatched.S08.Audio.LittleRed",
                                 EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)
bool FS08LittleRedAudioTest::RunTest(const FString&) {
  using S08AudioBank::EFighterSound;
  using S08AudioBank::FighterBank;
  const FString Key = S08AudioBank::CharacterKey(TEXT("Little Red"));
  TestEqual(TEXT("hero key"), Key, FString(TEXT("LITTLERED")));
  TestEqual(TEXT("hit family"), S08AudioBank::HitType(Key), FString(TEXT("BLADE")));
  TestEqual(TEXT("other fighters keep generic steps"), FighterBank(EFighterSound::Step, TEXT("MEDUSA")), FString(TEXT("BRD-STEP")));
  TestEqual(TEXT("unknown fighter"), FighterBank(EFighterSound::Step, FString()), FString(TEXT("BRD-STEP")));

  struct FSample {
    FString Bank;
    const TCHAR* Expected;
    int32 Count;
    float Seconds;
    const TCHAR* Cue;
    ES08SoundPoint Point;
  };
  const FSample Samples[] = {
      {FighterBank(EFighterSound::Step, Key), TEXT("BRD-STEP-LITTLERED"), 5, .223f, TEXT("CUE-007"), ES08SoundPoint::Step},
      {FighterBank(EFighterSound::Lunge, Key), TEXT("CMB-LUNGE-LITTLERED"), 3, .337f, nullptr, ES08SoundPoint::Cue},
      {FighterBank(EFighterSound::Hit, Key), TEXT("CMB-HIT-LITTLERED"), 3, .553f, TEXT("CUE-011"), ES08SoundPoint::Hit},
      {FighterBank(EFighterSound::Block, Key), TEXT("CMB-BLOCK-LITTLERED"), 2, .482f, TEXT("CUE-011"), ES08SoundPoint::Hit},
      {FighterBank(EFighterSound::Death, Key), TEXT("DTH-LITTLERED"), 2, 1.286f, TEXT("CUE-013"), ES08SoundPoint::Cue},
      {TEXT("FX-LITTLERED-BASKET"), TEXT("FX-LITTLERED-BASKET"), 3, .459f, TEXT("CUE-014"), ES08SoundPoint::Cue},
      {TEXT("FX-LITTLERED-IDLE"), TEXT("FX-LITTLERED-IDLE"), 2, .96f, nullptr, ES08SoundPoint::Cue},
      {TEXT("CMB-REACT-LITTLERED"), TEXT("CMB-REACT-LITTLERED"), 3, .404f, nullptr, ES08SoundPoint::Cue},
      {TEXT("FX-LITTLERED-VICTORY"), TEXT("FX-LITTLERED-VICTORY"), 2, 1.24f, nullptr, ES08SoundPoint::Cue},
      {TEXT("FX-LITTLERED-DEFEAT"), TEXT("FX-LITTLERED-DEFEAT"), 2, 1.10f, nullptr, ES08SoundPoint::Cue},
      {TEXT("FX-LITTLERED-CARD-BASKET"), TEXT("FX-LITTLERED-CARD-BASKET"), 2, .67f, nullptr, ES08SoundPoint::Cue},
      {TEXT("FX-LITTLERED-CARD-EYES"), TEXT("FX-LITTLERED-CARD-EYES"), 2, .74f, nullptr, ES08SoundPoint::Cue},
      {TEXT("FX-LITTLERED-SCHEME"), TEXT("FX-LITTLERED-SCHEME"), 2, .58f, TEXT("CUE-006"), ES08SoundPoint::Cue},
  };
  TSet<FString> All;
  for (const auto& Sample : Samples) {
    if (!TestEqual(Sample.Expected, Sample.Bank, FString(Sample.Expected))) return false;
    const auto* Paths = S08AudioBank::Find(Sample.Bank);
    if (!TestTrue(Sample.Expected, Paths && Paths->Num() == Sample.Count)) return false;
    FS08CueSound Player;
    TArray<FString> Trace;
    FS08AudioSettings Settings;
    Player.SetAudio(Settings, 0, true, Trace);
    Player.AssetResolver = [](const FString& Path) {
      const auto* Wave = LoadObject<USoundWave>(nullptr, *Path);
      return Wave ? Wave->GetName() : FString();
    };
    FString Last;
    for (int32 Pass = 0; Pass < 2; ++Pass) {
      TSet<FString> Batch;
      for (int32 I = 0; I < Sample.Count; ++I) {
        const FString Path = Player.PickVariant(Sample.Bank);
        TestTrue(*Path, Paths->Contains(Path) && Path != Last);
        Batch.Add(Path);
        Last = Path;
        if (Pass) continue;
        All.Add(Path);
        const auto* Wave = LoadObject<USoundWave>(nullptr, *Path);
        if (!TestNotNull(*Path, Wave)) return false;
        TestTrue(*Path, !Wave->bLooping && Wave->NumChannels == 1 &&
                        FMath::IsNearlyEqual(Wave->Duration, Sample.Seconds, .003f));
      }
      TestEqual(Sample.Expected, Batch.Num(), Sample.Count);
    }
    if (!Sample.Cue) continue;  // Plain or delayed one-shots are verified in the client mixer.
    FS08SoundRequest Req;
    Req.CueId = Sample.Cue;
    Req.Subject = TEXT("f-1-hero");
    Req.Point = Sample.Point;
    Req.BankId = Sample.Bank;
    Req.EventMs = Req.DueMs = 292;
    const auto Decision = Player.Play(Req, 292, Trace);
    TestTrue(Sample.Expected, Decision.Result == ES08SoundResult::Played && Paths->Contains(Decision.SoundPath));
    Settings.SfxPercent = 0;
    Player.SetAudio(Settings, 300, false, Trace);
    TestEqual(TEXT("SFX off"), Player.Play(Req, 310, Trace).Result, ES08SoundResult::Silent);
  }
  TestEqual(TEXT("separate ElevenLabs effects"), All.Num(), 33);
  return true;
}

#endif  // WITH_AUTOMATION_TESTS
