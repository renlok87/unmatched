// Opt-in recording in the local packaged fixture only. Uses the normal shuffled bag,
// voice director, subtitle system and main submix. No forced asset paths or synthetic waveforms.
#if WITH_AUTOMATION_TESTS && !UE_BUILD_SHIPPING

#include "S08FlowGameMode.h"
#include "S08AudioBank.h"
#include "S08AudioDirectorComponent.h"
#include "S08TraceLog.h"
#include "S08VoDirector.h"
#include "Components/AudioComponent.h"
#include "Engine/Engine.h"
#include "Engine/World.h"
#include "HAL/FileManager.h"
#include "Internationalization/Culture.h"
#include "Internationalization/Internationalization.h"
#include "Misc/AutomationTest.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Sound/SoundWave.h"
#include "Widgets/Text/STextBlock.h"

IMPLEMENT_COMPLEX_AUTOMATION_TEST(FS08LittleRedVoiceTest, "Unmatched.S08.Audio.LittleRedVoice",
                                  EAutomationTestFlags::ClientContext | EAutomationTestFlags::ProductFilter)

void FS08LittleRedVoiceTest::GetTests(TArray<FString>& Cases, TArray<FString>& Commands) const {
  const TCHAR* Cmd = FCommandLine::Get();
  FString Output;
  if (FParse::Param(Cmd, TEXT("Bench")) && FParse::Param(Cmd, TEXT("S08LittleRedVoQA")) &&
      FParse::Value(Cmd, TEXT("S08AudioRecord="), Output) && Output.EndsWith(TEXT(".wav"))) {
    Cases.Add(TEXT("Playback"));
    Commands.Add(Output);
  }
}

bool FS08LittleRedVoiceTest::RunTest(const FString& Output) {
  AS08FlowGameMode* Board = nullptr;
  for (const auto& Context : GEngine->GetWorldContexts()) {
    if (Context.WorldType == EWorldType::Game && Context.World()) {
      Board = Cast<AS08FlowGameMode>(Context.World()->GetAuthGameMode());
      if (Board) break;
    }
  }
  if (!TestTrue(TEXT("local Little Red match"), Board && Board->bBench && Board->AudioDirector &&
                Board->AudioKeyOf(TEXT("f-1-hero")) == TEXT("LITTLERED")) ||
      !TestFalse(TEXT("fresh capture"), IFileManager::Get().FileExists(*Output))) return false;
  US08AudioDirectorComponent* Audio = Board->AudioDirector;
  if (!TestTrue(TEXT("subtitle channel"), Audio->SubtitleText.IsValid() && Audio->SubtitleBox.IsValid()) ||
      !TestFalse(TEXT("an existing recorder cannot be reused"), Audio->bAudioRecording)) return false;
  struct FTake {
    FS08VoLine Line;
    int32 Seed;
    float Duration;
  };
  TArray<FTake> Plan;
  for (const FS08VoLine& L : S08AudioBank::VoLines()) {
    if (L.Fighter != TEXT("LITTLERED")) continue;
    const USoundWave* Wave = Cast<USoundWave>(Board->LoadAudio(L.Path));
    if (!TestTrue(*L.Id, Wave && Wave->Duration > .05f && !Wave->bLooping && Wave->NumChannels == 1)) return false;
    FS08VoOffer Offer;
    Offer.Speaker = L.Fighter;
    Offer.Event = L.Event;
    Offer.SpeedMul = Board->CombatSpeedMul();
    int32 Seed = 0;
    for (; Seed < 2048; ++Seed) {
      TArray<FString> Trace;
      FS08VoDirector Director(Seed);
      if (Director.Offer(Offer, Trace).LineId == L.Id) break;
    }
    if (!TestTrue(L.Id + TEXT(" reachable"), Seed < 2048)) return false;
    Plan.Add(FTake{L, Seed, Wave->Duration});
  }
  if (!TestEqual(TEXT("all 42 original and 33 additional lines"), Plan.Num(), 75)) return false;
  const FS08AudioSettings Original = Audio->CueSound.GetAudio();
  FS08AudioSettings Settings;
  Settings.bSubtitles = true;
  TArray<FString> Trace;
  Audio->CueSound.SetAudio(Settings, Board->NowMs(), true, Trace);
  const bool bRu = FInternationalization::Get().GetCurrentCulture()->GetTwoLetterISOLanguageName() == TEXT("ru");
  Board->StartAudioRecording();
  if (!TestTrue(TEXT("recording started"), Audio->bAudioRecording)) {
    Audio->CueSound.SetAudio(Original, Board->NowMs(), true, Trace);
    return false;
  }
  const double Start = FPlatformTime::Seconds();
  TWeakObjectPtr<AS08FlowGameMode> Weak(Board);
  AddCommand(new FFunctionLatentCommand([this, Weak, Start, Plan, Output, bRu, Original, I = 0,
                                         Next = .55, bWait = false]() mutable {
    AS08FlowGameMode* Mode = Weak.Get();
    if (!Mode || !Mode->AudioDirector || !Mode->AudioDirector->bAudioRecording) {
      AddError(TEXT("Little Red recording interrupted"));
      return true;
    }
    auto& Director = *Mode->AudioDirector;
    const double Now = FPlatformTime::Seconds() - Start;
    if (Now < Next) return false;
    if (bWait) {
      if (Director.VoAudio && Director.VoAudio->IsPlaying()) {
        if (Now < Next + 8.) return false;
        AddError(Plan[I-1].Line.Id + TEXT(" did not stop"));
        I = Plan.Num();
      } else {
        bWait = false;
        Next = Now + .38;
        return false;
      }
    }
    if (I == Plan.Num()) {
      Mode->StopAudioRecording(TEXT("little-red-vo"));
      Mode->StopMatchVoice(TEXT("little-red-vo"));
      TArray<FString> Log;
      Director.CueSound.SetAudio(Original, Mode->NowMs(), true, Log);
      TestTrue(TEXT("nonempty voice recording"), IFileManager::Get().FileSize(*Output) > 480000);
      return true;
    }
    const FTake& Take = Plan[I++];
    const FS08VoLine& L = Take.Line;
    Director.Vo.NewMatch(Take.Seed);
    {
      // No owner for this isolated audition. Partner timing is
      // separately checked by the full Huntsman dialogue test on the same build.
      TGuardValue<bool> EnableVoice(Mode->bBench, false);
      Mode->OfferVoLine(L.Event, L.Fighter);
    }
    const USoundBase* Playing = Director.VoAudio ? Director.VoAudio->GetSound() : nullptr;
    TestTrue(L.Id + TEXT(" actual playing component"), Director.bVoPlaying && Playing && Playing->GetPathName() == L.Path);
    const FString& Caption = bRu ? L.Ru : L.En;
    if (Caption.IsEmpty()) {
      TestEqual(L.Id + TEXT(" no stale caption"), Director.SubtitleUntilMs, int64(0));
    } else {
      const FString Who = bRu ? TEXT("Красная Шапочка") : TEXT("Little Red");
      TestEqual(L.Id, Director.SubtitleText->GetText().ToString(), Who + TEXT(": ") + Caption);
      TestTrue(L.Id + TEXT(" caption lifetime"), Director.SubtitleUntilMs >= Mode->NowMs() + Take.Duration * 1000);
    }
    FS08Trace::Write(FString::Printf(TEXT("LITTLERED-VO take=%s seconds=%.6f start=%.5f lang=%s subtitle=%d"),
        *L.Id, Take.Duration, Now, bRu ? TEXT("ru") : TEXT("en"), Caption.IsEmpty() ? 0 : 1));
    Next = Now + Take.Duration;
    bWait = true;
    return false;
  }));
  return true;
}
#endif
