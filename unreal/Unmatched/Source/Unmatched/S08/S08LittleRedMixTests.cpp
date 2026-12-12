// Opt-in end-to-end Foley probe. Only an isolated -Bench with -S08AudioRecord=<new.wav>
// may run these game-mode events. The main submix records before speaker mute.
#if WITH_AUTOMATION_TESTS && !UE_BUILD_SHIPPING

#include "S08AudioDirectorComponent.h"
#include "S08AudioBank.h"
#include "S08BoardActor.h"
#include "S08CueDispatcher.h"
#include "S08FighterActor.h"
#include "S08FlowGameMode.h"
#include "Engine/Engine.h"
#include "Engine/World.h"
#include "HAL/FileManager.h"
#include "Misc/AutomationTest.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"

IMPLEMENT_COMPLEX_AUTOMATION_TEST(FS08LittleRedMixTest, "Unmatched.S08.Audio.LittleRedMix",
                                  EAutomationTestFlags::ClientContext | EAutomationTestFlags::ProductFilter)

void FS08LittleRedMixTest::GetTests(TArray<FString>& Cases, TArray<FString>& Commands) const {
  const TCHAR* Cmd = FCommandLine::Get();
  FString Output;
  if (FParse::Param(Cmd, TEXT("Bench")) && FParse::Value(Cmd, TEXT("S08AudioRecord="), Output) &&
      Output.EndsWith(TEXT(".wav"))) {
    Cases.Add(TEXT("Playback"));
    Commands.Add(Output);
  }
}

bool FS08LittleRedMixTest::RunTest(const FString& Output) {
  using namespace S08AudioBank;
  AS08FlowGameMode* Board = nullptr;
  for (const auto& Ctx : GEngine->GetWorldContexts()) {
    if (Ctx.WorldType == EWorldType::Game && Ctx.World()) {
      Board = Cast<AS08FlowGameMode>(Ctx.World()->GetAuthGameMode());
      if (Board) break;
    }
  }
  const FString Hero(TEXT("f-1-hero")), Opp(TEXT("f-0-hero"));
  if (!TestTrue(TEXT("isolated board"), Board && Board->bBench && Board->AudioDirector && Board->MatchPresentation &&
                                        Board->BoardActor && Board->MatchState.FindFighter(Opp)) ||
      !TestEqual(TEXT("fixture hero"), Board->AudioKeyOf(Hero), FString(TEXT("LITTLERED"))) ||
      !TestFalse(TEXT("fresh output"), IFileManager::Get().FileExists(*Output))) return false;
  auto* Figure = Board->BoardActor->FindFighterActor(Hero);
  FString ContactSource;
  if (!TestTrue(TEXT("live modular model"), Figure && Figure->IsModularFigure()) ||
      !TestEqual(TEXT("contact time"), Figure->GetLungeContactMs(ContactSource), 292) ||
      !TestEqual(TEXT("contact source"), ContactSource, FString(TEXT("notify")))) return false;
  US08AudioDirectorComponent* Director = Board->AudioDirector;
  if (!TestFalse(TEXT("no other recording"), Director->bAudioRecording)) return false;
  const FString Key = Board->AudioKeyOf(Hero);
  struct FCue {
    FString Id;
    int32 Count;
    float Spacing;
  };
  const TArray<FCue> Sequence = {
      {FighterBank(EFighterSound::Step, Key), 5, .34f},
      {FighterBank(EFighterSound::Lunge, Key), 3, .48f},
      {FighterBank(EFighterSound::Hit, Key), 3, .70f},
      {FighterBank(EFighterSound::Block, Key), 2, .64f},
      {FighterBank(EFighterSound::Death, Key), 2, 2.58f},
      {TEXT("FX-LITTLERED-BASKET"), 3, .87f},
      {TEXT("FX-LITTLERED-IDLE"), 2, 1.25f},
      {TEXT("CMB-REACT-LITTLERED"), 3, .75f},
      {TEXT("FX-LITTLERED-VICTORY"), 2, 1.56f},
      {TEXT("FX-LITTLERED-DEFEAT"), 2, 1.41f},
      {TEXT("FX-LITTLERED-CARD-BASKET"), 2, .93f},
      {TEXT("FX-LITTLERED-CARD-EYES"), 2, 1.02f},
      {TEXT("FX-LITTLERED-SCHEME"), 2, .88f},
  };
  for (const auto& Cue : Sequence) {
    const TArray<FString>* Paths = Find(Cue.Id);
    if (!TestTrue(*Cue.Id, Paths && Paths->Num() == Cue.Count)) return false;
    for (const auto& Path : *Paths) {
      if (!TestTrue(*Path, Director->CueSoundAssets.FindRef(Path) != nullptr &&
                              US08AudioDirectorComponent::IsPerMatchAudioAssetPath(Path))) return false;
    }
  }
  Director->AudioRecordFile = Output;
  Director->StartAudioRecording(Director->LastNowMs);
  if (!TestTrue(TEXT("submix recorder running"), Director->bAudioRecording)) return false;
  const double Start = FPlatformTime::Seconds();
  TWeakObjectPtr<AS08FlowGameMode> Weak(Board);
  AddCommand(new FFunctionLatentCommand([this, Weak, Sequence, Start, Output, Hero, Opp, Due = .45, I = 0, J = 0]() mutable {
    auto* Mode = Weak.Get();
    if (!Mode || !Mode->AudioDirector || !Mode->AudioDirector->bAudioRecording) {
      AddError(TEXT("Submix recording was interrupted"));
      return true;
    }
    const double Time = FPlatformTime::Seconds() - Start;
    if (Time < Due) return false;
    auto* Mixer = Mode->AudioDirector.Get();
    const int64 Now = Mode->NowMs();
    if (!Sequence.IsValidIndex(I)) {
      Mixer->StopAudioRecording(TEXT("LittleRed"), Now);
      TestTrue(TEXT("mixer captured PCM"), IFileManager::Get().FileSize(*Output) > 480000);
      Mixer->StopAmbienceBedsAndEvictPerMatch();
      for (const auto& Row : Sequence) {
        for (const FString& Path : *S08AudioBank::Find(Row.Id)) {
          TestFalse(TEXT("released at match end"), Mixer->CueSoundAssets.Contains(Path));
        }
      }
      return true;
    }
    const auto& Sound = Sequence[I];
    const int32 Seq = 100 + I * 10 + J;
    AddInfo(FString::Printf(TEXT("Foley %s take=%d t=%.4f"), *Sound.Id, J + 1, Time));
    if (I == 0) {
      Mixer->CueSound.ScheduleSteps(Hero, Seq, Now, 180., 1, J == 4);
      Mode->TickStepSounds();
    } else if (I <= 3) {
      // Separate the phases for unambiguous waveform matching. Let the real stage
      // resolve the contact/blocked event and the game mode choose the bank.
      FS09CombatStageInput In;
      In.Seq = Seq;
      In.AttackerId = I == 3 ? Opp : Hero;
      In.TargetId = I == 3 ? Hero : Opp;
      In.Damage = I == 3 ? 0 : 2;
      In.HpBefore = 12;
      In.HpAfter = In.HpBefore - In.Damage;
      if (auto* Attacker = Mode->BoardActor->FindFighterActor(In.AttackerId)) {
        In.ContactMs = Attacker->GetLungeContactMs(In.ContactSource);
      }
      FS08CueDispatcher Dispatcher;
      TArray<FString> Lines;
      TArray<FS09CombatStageEvent> Events;
      FS09CombatStage& Stage = Mode->MatchPresentation->CombatStage;
      // Put the requested boundary at the current game clock. This isolates
      // the individual events without scheduling the contact in the future.
      FS09CombatStage Clock;
      FS08CueDispatcher Timing;
      Clock.Start(In, 0, Timing, Lines, Events);
      const int64 Offset = I == 1 ? Clock.GetLungeMs() : Clock.GetContactMs();
      Events.Reset();
      Lines.Reset();
      Stage = FS09CombatStage();
      Stage.Start(In, Now - Offset, Dispatcher, Lines, Events);
      const ES09CombatEvent Expected = I == 1 ? ES09CombatEvent::Lunge
                                             : (I == 2 ? ES09CombatEvent::HitReact : ES09CombatEvent::Block);
      const int64 Boundary = I == 1 ? Stage.GetLungeMs() : Stage.GetContactMs();
      TestEqual(TEXT("dispatch clock"), Boundary, Now);
      Stage.Tick(Boundary, Dispatcher, Lines, Events);
      const auto* Found = Events.FindByPredicate([Expected](const auto& E) { return E.Type == Expected; });
      if (I != 3) TestEqual(TEXT("normal-speed notify"), Stage.GetContactMs() - Stage.GetLungeMs(), int64(292));
      if (TestTrue(TEXT("expected combat event"), Found && Found->AtMs == Boundary)) {
        if (I == 2) {
          Mode->PlayHitSound(In.TargetId, Seq, Found->AtMs);
          Mode->FlushPendingHits();
        } else {
          Mode->AudioOnCombatEvent(*Found);
        }
      }
      Stage = FS09CombatStage();
    } else if (I == 4) {
      Mode->AudioOnDeath(Hero, true, Seq, 1633);
    } else if (I == 5) {
      // Replay an unchanged public state after each change. No duplicate effect may fire.
      auto& Fighters = Mode->MatchState.Fighters;
      const auto Before = Fighters;
      auto* Red = Fighters.FindByPredicate([&Hero](const auto& F) { return F.Id == Hero; });
      if (TestNotNull(TEXT("basket bearer"), Red)) {
        FS08Snapshot Next;
        Next.SequenceNumber = Seq;
        Mixer->bAudioMatchStarted = true;
        Red->Effects.RemoveAll([](const auto& Effect) { return Effect.StartsWith(TEXT("BASKET ")); });
        Red->Effects.Add(J == 0 ? TEXT("BASKET PELT") : (J == 1 ? TEXT("BASKET WOLFSBANE") : TEXT("BASKET KNIFE")));
        Mode->AudioOnApplied(Next, Before);
        Mode->AudioOnApplied(Next, Fighters);
        Fighters = Before;
      }
    } else if (I == 6) {
      Mode->AudioOnIdle(Mode->AudioKeyOf(Hero));
    } else if (I == 7) {
      // Keep the real target reaction, isolate it from the unrelated primary hit bank.
      const FS08BoardFighter* Target = Mode->FindFighter(Hero);
      if (TestNotNull(TEXT("living target"), Target)) {
        const auto Before = Mixer->PendingHits;
        Mixer->AudioLastHp.Add(Hero, Target->Health + 1);
        Mode->AudioOnHit(Hero, Seq, Now);
        TestEqual(TEXT("one primary hit"), Mixer->PendingHits.Num(), Before.Num() + 1);
        Mixer->PendingHits = Before;
      }
    } else if (I == 8 || I == 9) {
      const auto Before = Mixer->DelayedSounds;
      Mode->QueueResultAudio(Mode->AudioKeyOf(Hero), I == 8);
      int32 Count = 0;
      for (auto& Pending : Mixer->DelayedSounds) {
        if (Pending.BankId != Sound.Id || Pending.SoundClass != TEXT("SFX")) continue;
        TestTrue(TEXT("delayed result accent"), Pending.DueMs >= Now + 3200 && Pending.DueMs < Now + 3350);
        Pending.DueMs = Now;
        ++Count;
      }
      TestEqual(TEXT("one result accent"), Count, 1);
      Mode->TickAudioRuntime();
      Mixer->DelayedSounds = Before;
    } else if (I == 10 || I == 11) {
      // The reveal normally adds a simultaneous card slam. Test its selector in
      // Audio.LittleRedCards and isolate each accent here for PCM comparison.
      Mode->PlayBankSfx(Sound.Id, TEXT("SFX"), TEXT("card"));
    } else {
      FS09SlotCard Card;
      Card.Seq = Seq;
      Card.OwnerId = Mode->FindFighter(Hero)->OwnerId;
      Card.Ribbon = ES09SlotRibbon::Scheme;
      Mode->AudioOnCardSlot(Card);
    }
    Due = Time + Sound.Spacing;
    if (++J == Sound.Count) {
      J = 0;
      ++I;
    }
    return false;
  }));
  return true;
}

#endif
