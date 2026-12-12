// Exercises the board's real mixer. A packaged build opts in only with an
// isolated Bruce Lee fixture and a fresh, explicit output WAV.
#if WITH_AUTOMATION_TESTS && !UE_BUILD_SHIPPING

#include "S08AudioBank.h"
#include "S08AudioDirectorComponent.h"
#include "S08BoardActor.h"
#include "S08CueDispatcher.h"
#include "S08FighterActor.h"
#include "S08FlowGameMode.h"
#include "Components/AudioComponent.h"
#include "Internationalization/Culture.h"
#include "Internationalization/Internationalization.h"
#include "Widgets/Text/STextBlock.h"
#include "Engine/Engine.h"
#include "Engine/World.h"
#include "HAL/FileManager.h"
#include "Misc/AutomationTest.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Sound/SoundWave.h"

namespace BruceAudioQA {
struct FDialogue {
  FS08VoLine Line;
  int32 Seed;
  float Duration;
};

enum class EPart : uint8 { Step, Rush, Strike, Deflect, Settle, Jkd, Water, Inch };

struct FGroup {
  EPart Part;
  const TCHAR* Id;
  int32 Count;
  float Seconds;
  float Spacing;
};

constexpr FGroup Groups[] = {
    {EPart::Step, TEXT("BRD-STEP-BRUCELEE"), 5, .218f, .38f},
    {EPart::Rush, TEXT("CMB-LUNGE-BRUCELEE"), 4, .294f, .53f},
    {EPart::Strike, TEXT("CMB-HIT-BRUCELEE"), 4, .432f, .67f},
    {EPart::Deflect, TEXT("CMB-BLOCK-BRUCELEE"), 3, .399f, .63f},
    {EPart::Settle, TEXT("DTH-BRUCELEE"), 3, 1.25f, 2.55f},
    {EPart::Jkd, TEXT("FX-BRUCELEE-JKD"), 3, .387f, .86f},
    {EPart::Water, TEXT("FX-BRUCELEE-WATER"), 3, .617f, 1.0f},
    {EPart::Inch, TEXT("FX-BRUCELEE-INCH"), 2, .470f, 1.32f},
};

FString RoutedId(const FGroup& Group, const FString& Key) {
  using namespace S08AudioBank;
  switch (Group.Part) {
    case EPart::Step: return FighterBank(EFighterSound::Step, Key);
    case EPart::Rush: return FighterBank(EFighterSound::Lunge, Key);
    case EPart::Strike: return FighterBank(EFighterSound::Hit, Key);
    case EPart::Deflect: return FighterBank(EFighterSound::Block, Key);
    case EPart::Settle: return FighterBank(EFighterSound::Death, Key);
    default: return Group.Id;
  }
}
}  // namespace BruceAudioQA

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FS08BruceLeeSoundBankTest, "Unmatched.S08.Audio.BruceLee.Bank",
                                 EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)
bool FS08BruceLeeSoundBankTest::RunTest(const FString&) {
  using namespace S08AudioBank;
  const FString Key = CharacterKey(TEXT("Bruce Lee"));
  TestEqual(TEXT("audio owner"), Key, FString(TEXT("BRUCELEE")));
  TestEqual(TEXT("physical hit class"), HitType(Key), FString(TEXT("CLAW")));
  TestEqual(TEXT("other defenders"), FighterBank(EFighterSound::Block, TEXT("ARTHUR")), FString(TEXT("CMB-BLOCK-SHIELD")));
  TestFalse(TEXT("non-audio packages stay outside the match cache"),
            US08AudioDirectorComponent::IsPerMatchAudioAssetPath(TEXT("/Game/Experiments/BruceLeeModular/Board/SK_BruceLee_Body")));
  const auto* Local = ModularSounds(Key);
  const auto* Red = ModularSounds(TEXT("LITTLERED"));
  TestTrue(TEXT("other Foley intact"), Red && Red->Num() == 33);
  if (!TestTrue(TEXT("27 independent Bruce Lee waves"), Local && Local->Num() == 27)) return false;
  TSet<FString> Found;
  FS08SoundBag Bag;
  FRandomStream Rng(803);
  for (const auto& Group : BruceAudioQA::Groups) {
    const FString Id = BruceAudioQA::RoutedId(Group, Key);
    TestEqual(Group.Id, Id, FString(Group.Id));
    const auto* Paths = Find(Id);
    if (!TestTrue(Group.Id, Paths && Paths->Num() == Group.Count)) continue;
    FString Previous;
    for (int32 I = 0; I < 2 * Group.Count; ++I) {
      const FString Pick = Bag.Pick(Id, *Paths, Rng);
      TestTrue(Group.Id, Pick != Previous && Local->Contains(Pick));
      Previous = Pick;
      if (I >= Group.Count) continue;
      TestFalse(TEXT("no repeated take within the bag"), Found.Contains(Pick));
      Found.Add(Pick);
      const USoundWave* Sound = LoadObject<USoundWave>(nullptr, *Pick);
      TestTrue(*Pick, Sound && !Sound->bLooping && Sound->NumChannels == 1 &&
                          FMath::IsNearlyEqual(Sound->Duration, Group.Seconds, .0001f));
    }
  }
  TestEqual(TEXT("distinct cues"), Found.Num(), 27);
  int32 Lines = 0;
  for (const auto& Line : VoLines()) {
    if (Line.Fighter != Key) continue;
    ++Lines;
    TestTrue(*Line.Id, LoadObject<USoundWave>(nullptr, *Line.Path) != nullptr);
  }
  TestEqual(TEXT("all original takes retained"), Lines, 42);
  return true;
}

IMPLEMENT_COMPLEX_AUTOMATION_TEST(FS08BruceLeeMixerTest, "Unmatched.S08.Audio.BruceLee.Mixer",
                                  EAutomationTestFlags::ClientContext | EAutomationTestFlags::ProductFilter)
void FS08BruceLeeMixerTest::GetTests(TArray<FString>& Cases, TArray<FString>& Commands) const {
  FString File;
  const TCHAR* Args = FCommandLine::Get();
  const bool bVoice = FParse::Param(Args, TEXT("BruceLeeVoiceQA"));
  if (FParse::Param(Args, TEXT("Bench")) && (bVoice || FParse::Param(Args, TEXT("BruceLeeMixerQA"))) &&
      FParse::Value(Args, TEXT("S08AudioRecord="), File) && File.EndsWith(TEXT(".wav"))) {
    Cases.Add(bVoice ? TEXT("Dialogue") : TEXT("Playback"));
    Commands.Add(File);
  }
}

bool FS08BruceLeeMixerTest::RunTest(const FString& File) {
  using namespace BruceAudioQA;
  AS08FlowGameMode* Game = nullptr;
  for (const auto& Context : GEngine->GetWorldContexts()) {
    if (Context.WorldType == EWorldType::Game && Context.World()) {
      Game = Cast<AS08FlowGameMode>(Context.World()->GetAuthGameMode());
      if (Game) break;
    }
  }
  const FString Hero(TEXT("f-1-hero")), Opponent(TEXT("f-0-hero"));
  if (!TestTrue(TEXT("isolated fixture"), Game && Game->bBench && Game->BoardActor && Game->MatchPresentation &&
                Game->AudioDirector && Game->MatchState.FindFighter(Hero) && Game->MatchState.FindFighter(Opponent)) ||
      !TestFalse(TEXT("fresh WAV"), IFileManager::Get().FileExists(*File))) return false;
  const FString Key = Game->AudioKeyOf(Hero);
  auto* Model = Game->BoardActor->FindFighterActor(Hero);
  FString Source;
  if (!TestEqual(TEXT("fixture owner"), Key, FString(TEXT("BRUCELEE"))) ||
      !TestTrue(TEXT("board figure"), Model && Model->IsModularFigure()) ||
      !TestEqual(TEXT("frame seven at 24 Hz"), Model->GetLungeContactMs(Source), 292) ||
      !TestEqual(TEXT("notify"), Source, FString(TEXT("notify")))) return false;
  US08AudioDirectorComponent* Director = Game->AudioDirector;
  for (const FGroup& Group : Groups) {
    const auto* Paths = S08AudioBank::Find(RoutedId(Group, Key));
    if (!TestTrue(Group.Id, Paths && Paths->Num() == Group.Count)) return false;
    for (const FString& Path : *Paths) {
      if (!TestTrue(*Path, Director->CueSoundAssets.FindRef(Path) != nullptr &&
                            Director->IsPerMatchAudioAssetPath(Path))) return false;
    }
  }
  if (!TestFalse(TEXT("no existing mixer capture"), Director->bAudioRecording)) return false;
  Director->AudioRecordFile = File;
  Director->StartAudioRecording(Director->LastNowMs);
  if (!TestTrue(TEXT("submix is live"), Director->bAudioRecording)) return false;
  TWeakObjectPtr<AS08FlowGameMode> Owner(Game);
  const double Start = FPlatformTime::Seconds();
  if (FParse::Param(FCommandLine::Get(), TEXT("BruceLeeVoiceQA"))) {
    // Each independent draw is a new, offline match. Exercise speaker, bag,
    // subtitles and audio components through the production offer path.
    const FString Language = FInternationalization::Get().GetCurrentCulture()->GetTwoLetterISOLanguageName();
    if (!TestTrue(TEXT("subtitle language"), Language == TEXT("ru") || Language == TEXT("en")) ||
        !TestTrue(TEXT("HUD subtitle channel"), Director->SubtitleText.IsValid() && Director->SubtitleBox.IsValid())) {
      Director->StopAudioRecording(TEXT("BruceLeeVoiceSetup"), Director->LastNowMs);
      return false;
    }
    TArray<FDialogue> Program;
    for (const FS08VoLine& Line : S08AudioBank::VoLines()) {
      if (Line.Fighter != Key) continue;
      const auto* Wave = Cast<USoundWave>(Game->LoadAudio(Line.Path));
      if (!TestTrue(*Line.Id, Wave && Wave->Duration > 0.f && Line.En.IsEmpty() == Line.Ru.IsEmpty())) continue;
      FS08VoOffer Offer;
      Offer.Event = Line.Event;
      Offer.Speaker = Key;
      Offer.SpeedMul = Game->CombatSpeedMul();
      int32 Seed = 0;
      for (; Seed < 512; ++Seed) {
        TArray<FString> Trace;
        FS08VoDirector Trial(Seed);
        if (Trial.Offer(Offer, Trace).LineId == Line.Id) break;
      }
      if (TestTrue(*Line.Id, Seed < 512)) Program.Add(FDialogue{Line, Seed, Wave->Duration});
    }
    if (!TestEqual(TEXT("all takes reachable"), Program.Num(), 42)) {
      Director->StopAudioRecording(TEXT("BruceLeeVoiceSetup"), Director->LastNowMs);
      return false;
    }
    FS08AudioSettings Settings = Director->CueSound.GetAudio();
    Settings.bSubtitles = true;
    TArray<FString> Trace;
    Director->CueSound.SetAudio(Settings, Game->NowMs(), false, Trace);
    AddCommand(new FFunctionLatentCommand([this, Owner, Program = MoveTemp(Program), File, Language, Start,
                                          Index = 0, Due = .5]() mutable {
      AS08FlowGameMode* Mode = Owner.Get();
      if (!Mode || !Mode->bBench || !Mode->AudioDirector || !Mode->AudioDirector->bAudioRecording) {
        AddError(TEXT("Left isolated voice fixture"));
        return true;
      }
      const double Time = FPlatformTime::Seconds() - Start;
      if (Time < Due) return false;
      US08AudioDirectorComponent* A = Mode->AudioDirector.Get();
      if (A->VoAudio && A->VoAudio->IsPlaying() && Time < Due + 2.) return false;
      TestFalse(TEXT("overlapping dialogue"), A->VoAudio && A->VoAudio->IsPlaying());
      if (Index == Program.Num()) {
        A->StopAudioRecording(TEXT("BruceLeeVoice"), Mode->NowMs());
        TestTrue(TEXT("voice submix WAV"), IFileManager::Get().FileSize(*File) > 480000);
        return true;
      }
      const FDialogue& Entry = Program[Index++];
      const FS08VoLine& Line = Entry.Line;
      A->Vo.NewMatch(Entry.Seed);
      {
        // A benchmark normally suppresses all speech. Enable only the call
        // under test, restoring the guard before any gameplay tick.
        TGuardValue<bool> EnableDialogue(Mode->bBench, false);
        Mode->OfferVoLine(Line.Event, Line.Fighter);
      }
      TestTrue(*Line.Id, A->bVoPlaying && A->VoAudio && A->VoAudio->IsPlaying() &&
                         A->VoAudio->GetSound() && A->VoAudio->GetSound()->GetPathName() == Line.Path);
      const FString& Caption = Language == TEXT("ru") ? Line.Ru : Line.En;
      if (Caption.IsEmpty()) {
        TestEqual(*Line.Id, A->SubtitleUntilMs, int64(0));
      } else {
        TestTrue(*Line.Id, A->SubtitleUntilMs > Mode->NowMs() &&
                           A->SubtitleText->GetText().ToString().EndsWith(Caption, ESearchCase::CaseSensitive));
      }
      AddInfo(FString::Printf(TEXT("BruceLee voice=%s lang=%s seed=%d caption=%d t=%.4f length=%.5f"),
                              *Line.Id, *Language, Entry.Seed, !Caption.IsEmpty(), Time, Entry.Duration));
      Due = Time + Entry.Duration + .38;
      return false;
    }));
    return true;
  }
  AddCommand(new FFunctionLatentCommand([this, Owner, Hero, Opponent, Start, File, Due = .5, Index = 0, Take = 0]() mutable {
    auto* Mode = Owner.Get();
    if (!Mode || !Mode->AudioDirector || !Mode->AudioDirector->bAudioRecording) {
      AddError(TEXT("Board left the mixer test early"));
      return true;
    }
    const double Time = FPlatformTime::Seconds() - Start;
    if (Time < Due) return false;
    auto* Mixer = Mode->AudioDirector.Get();
    const int64 Now = Mode->NowMs();
    if (Index == UE_ARRAY_COUNT(Groups)) {
      Mixer->StopAudioRecording(TEXT("BruceLee"), Now);
      TestTrue(TEXT("submix WAV"), IFileManager::Get().FileSize(*File) > 480000);
      Mixer->StopAmbienceBedsAndEvictPerMatch();
      const auto* Paths = S08AudioBank::ModularSounds(TEXT("BRUCELEE"));
      if (TestNotNull(TEXT("Bruce Lee cache"), Paths)) {
        for (const FString& Path : *Paths) TestFalse(*Path, Mixer->CueSoundAssets.Contains(Path));
      }
      return true;
    }
    const FGroup& G = Groups[Index];
    const int32 Seq = 400 + 10 * Index + Take;
    AddInfo(FString::Printf(TEXT("BruceLee bank=%s take=%d t=%.4f"), G.Id, Take + 1, Time));
    if (G.Part == EPart::Step) {
      Mixer->CueSound.ScheduleSteps(Hero, Seq, Now, 180., 1, Take == G.Count - 1);
      Mode->TickStepSounds();
    } else if (G.Part == EPart::Settle) {
      Mode->AudioOnDeath(Hero, true, Seq, 1250);
    } else if (G.Part == EPart::Inch) {
      FS09SlotCard Scheme;
      Scheme.OwnerId = Mode->MatchState.FindFighter(Hero)->OwnerId;
      Scheme.Card.Name = TEXT("One-Inch Punch");
      Scheme.Seq = Seq;
      Mode->AudioOnCardSlot(Scheme);
    } else {
      const bool bDefense = G.Part == EPart::Deflect || G.Part == EPart::Water;
      const bool bCard = G.Part == EPart::Jkd || G.Part == EPart::Water;
      FS09CombatStageInput Input;
      Input.Seq = Seq;
      Input.AttackerId = bDefense ? Opponent : Hero;
      Input.TargetId = bDefense ? Hero : Opponent;
      Input.Damage = bDefense ? 0 : 2;
      Input.HpBefore = 12;
      Input.HpAfter = 12 - Input.Damage;
      Input.Reveal.bAttackKnown = G.Part == EPart::Jkd;
      Input.Reveal.bDefenseKnown = G.Part == EPart::Water;
      Input.Reveal.Attack.Name = TEXT("Jeet Kune Do: High Straight Lead");
      Input.Reveal.Defense.Name = TEXT("Be Like Water");
      if (auto* Fighter = Mode->BoardActor->FindFighterActor(Input.AttackerId)) {
        Input.ContactMs = Fighter->GetLungeContactMs(Input.ContactSource);
      }
      FS08CueDispatcher Dispatcher;
      TArray<FString> Lines;
      TArray<FS09CombatStageEvent> Events;
      // Position the requested boundary at the current clock. This exposes
      // each take to the real event adapters with enough silence for matching.
      FS09CombatStage Clock;
      Clock.Start(Input, 0, Dispatcher, Lines, Events);
      const int64 Offset = G.Part == EPart::Rush ? Clock.GetLungeMs() : Clock.GetContactMs();
      auto& Stage = Mode->MatchPresentation->CombatStage;
      Stage = FS09CombatStage();
      FS08CueDispatcher Live;
      Events.Reset();
      Stage.Start(Input, Now - Offset, Live, Lines, Events);
      if (bCard) {
        Mode->AudioOnCombatEvent({ES09CombatEvent::Slam, Now});
      } else {
        if (!bDefense) TestEqual(TEXT("contact clock"), Stage.GetContactMs() - Stage.GetLungeMs(), int64(292));
        Stage.Tick(Now, Live, Lines, Events);
        const ES09CombatEvent Expected = bDefense ? ES09CombatEvent::Block :
                                            (G.Part == EPart::Rush ? ES09CombatEvent::Lunge : ES09CombatEvent::HitReact);
        const auto* Event = Events.FindByPredicate([Expected](const auto& E) { return E.Type == Expected; });
        if (TestTrue(G.Id, Event && Event->AtMs == Now)) {
          if (G.Part == EPart::Strike) {
            Mode->PlayHitSound(Opponent, Seq, Now);
            Mode->FlushPendingHits();
          } else {
            Mode->AudioOnCombatEvent(*Event);
          }
        }
      }
      Stage = FS09CombatStage();
    }
    Due = Time + G.Spacing;
    if (++Take == G.Count) {
      Take = 0;
      ++Index;
    }
    return false;
  }));
  return true;
}
#endif
