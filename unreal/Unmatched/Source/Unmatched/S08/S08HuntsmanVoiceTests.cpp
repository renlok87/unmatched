// Opt-in audio capture on the isolated Little Red/Huntsman fixture. Never runs in a player's match.
#if WITH_AUTOMATION_TESTS && !UE_BUILD_SHIPPING
#include "S08FlowGameMode.h"
#include "S08AudioCues.h"
#include "S08AudioDirectorComponent.h"
#include "S08AudioBank.h"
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

namespace {
struct FHuntsmanTake {
  FS08VoLine Line;
  int32 Seed = INDEX_NONE;
  float Seconds = 0.f;
};

// Find a reproducible bag draw, without overriding probabilities or the path returned by the game.
int32 FindTakeSeed(const FS08VoLine& Line, float Speed) {
  FS08VoOffer O;
  O.Speaker = Line.Fighter;
  O.Event = Line.Event;
  O.SpeedMul = Speed;
  O.bAnswer = Line.Event == TEXT("REPLY");
  for (int32 Seed = 0; Seed < 512; ++Seed) {
    TArray<FString> Trace;
    FS08VoDirector Director(Seed);
    if (Director.Offer(O, Trace).LineId != Line.Id) continue;
    if (Line.Id == TEXT("LITTLERED-TURN-START-03")) {
      Director.Started(0, 1526);
      FS08VoOffer Reply;
      Reply.Speaker = TEXT("HUNTSMAN");
      Reply.Event = TEXT("REPLY");
      Reply.TMs = 2000;
      Reply.bAnswer = true;
      if (Director.Offer(Reply, Trace).LineId != TEXT("HUNTSMAN-REPLY-01")) continue;
    }
    return Seed;
  }
  return INDEX_NONE;
}
}  // namespace

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FS08HuntsmanVoiceRuntimeTest, "Unmatched.S08.Playtest.HuntsmanVoice",
                                 EAutomationTestFlags::ClientContext | EAutomationTestFlags::ProductFilter)

bool FS08HuntsmanVoiceRuntimeTest::RunTest(const FString&) {
  const TCHAR* Cmd = FCommandLine::Get();
  if (!FParse::Param(Cmd, TEXT("S08HuntsmanVoQA"))) return true;
  FString Output;
  if (!TestTrue(TEXT("isolated recording requested"), FParse::Param(Cmd, TEXT("Bench")) &&
                FParse::Value(Cmd, TEXT("S08AudioRecord="), Output) && !Output.IsEmpty())) return false;
  AS08FlowGameMode* Board = nullptr;
  for (const FWorldContext& Ctx : GEngine->GetWorldContexts()) {
    if (Ctx.WorldType == EWorldType::Game && Ctx.World()) {
      Board = Cast<AS08FlowGameMode>(Ctx.World()->GetAuthGameMode());
      if (Board) break;
    }
  }
  if (!TestTrue(TEXT("bench, not a network match"), Board && Board->bBench && Board->AudioDirector)) return false;
  const FString ActorId = TEXT("f-1-sk0");
  const FS08BoardFighter* Actor = Board->FindFighter(ActorId);
  if (!TestTrue(TEXT("fixture has both speakers"), Actor && Board->AudioKeyOf(ActorId) == TEXT("HUNTSMAN") &&
                S08AudioCues::HasHuntsmanPair(Board->MatchState.Fighters, Actor->OwnerId))) return false;
  const FString OwnerId = Actor->OwnerId;
  US08AudioDirectorComponent* Audio = Board->AudioDirector;
  if (!TestTrue(TEXT("subtitle channel"), Audio->SubtitleText.IsValid() && Audio->SubtitleBox.IsValid())) return false;
  const FS08AudioSettings Original = Audio->CueSound.GetAudio();
  TArray<FHuntsmanTake> Plan;
  for (const FS08VoLine& L : S08AudioBank::VoLines()) {
    if (L.Fighter != TEXT("HUNTSMAN") && L.Id != TEXT("LITTLERED-TURN-START-03")) continue;
    const USoundWave* Wave = Cast<USoundWave>(Board->LoadAudio(L.Path));
    if (!TestNotNull(*L.Path, Wave)) return false;
    const int32 Seed = FindTakeSeed(L, Board->CombatSpeedMul());
    if (!TestTrue(L.Id + TEXT(" reachable"), Seed != INDEX_NONE)) return false;
    Plan.Add(FHuntsmanTake{L, Seed, Wave->Duration});
  }
  if (!TestEqual(TEXT("24 lines and one partner call"), Plan.Num(), 25)) return false;

  // The first pair uses an actual delayed response, not two independent offers.
  for (const FString& Id : {FString(TEXT("LITTLERED-TURN-START-03")), FString(TEXT("HUNTSMAN-REPLY-01"))}) {
    const int32 I = Plan.IndexOfByPredicate([&](const FHuntsmanTake& Take) { return Take.Line.Id == Id; });
    if (I == INDEX_NONE) { AddError(Id + TEXT(" missing")); return false; }
    Plan.Swap(I, Id.StartsWith(TEXT("LITTLERED-")) ? 0 : 1);
  }
  TArray<FString> SettingsTrace;
  FS08AudioSettings Settings;
  Settings.bSubtitles = true;
  Audio->CueSound.SetAudio(Settings, Board->NowMs(), true, SettingsTrace);
  const bool bRu = FInternationalization::Get().GetCurrentCulture()->GetTwoLetterISOLanguageName() == TEXT("ru");
  Board->StartAudioRecording();
  if (!TestTrue(TEXT("audio mixer recording"), Audio->bAudioRecording)) {
    Audio->CueSound.SetAudio(Original, Board->NowMs(), true, SettingsTrace);
    return false;
  }
  const double Start = FPlatformTime::Seconds();
  TWeakObjectPtr<AS08FlowGameMode> Weak(Board);
  AddCommand(new FFunctionLatentCommand([this, Weak, Plan, Start, OwnerId, Output, Original, bRu,
                                         Next = .4, Index = 0, bWaitForEnd = false]() mutable {
    AS08FlowGameMode* M = Weak.Get();
    if (!M || !M->AudioDirector) {
      AddError(TEXT("lost the audio test world"));
      return true;
    }
    const double Elapsed = FPlatformTime::Seconds() - Start;
    if (Elapsed < Next) return false;
    US08AudioDirectorComponent& A = *M->AudioDirector;
    // Duration is a lower bound. On a loaded machine the mixer can lag behind wall time.
    // Wait for the component's actual completion and leave a quiet tail before the next take or stop.
    if (bWaitForEnd) {
      if (A.VoAudio && A.VoAudio->IsPlaying()) {
        if (Elapsed < Next + 8.0) return false;
        AddError(Plan[Index - 1].Line.Id + TEXT(" did not finish playing"));
        Index = Plan.Num();
      } else {
        Next = Elapsed + .38;
        bWaitForEnd = false;
        return false;
      }
    }
    if (Index == Plan.Num()) {
      M->StopAudioRecording(TEXT("huntsman-vo"));
      M->StopMatchVoice(TEXT("huntsman-vo"));
      TArray<FString> Trace;
      A.CueSound.SetAudio(Original, M->NowMs(), true, Trace);
      TestTrue(TEXT("recording written"), IFileManager::Get().FileSize(*Output) > 480000);
      return true;
    }
    const FHuntsmanTake& Take = Plan[Index++];
    const FS08VoLine& L = Take.Line;
    const bool bCall = L.Fighter == TEXT("LITTLERED");
    const bool bScheduled = L.Id == TEXT("HUNTSMAN-REPLY-01");
    if (!bScheduled) A.Vo.NewMatch(Take.Seed);
    {
      // Only the explicit test dispatch can make sound. Normal benchmark ticks stay silent.
      TGuardValue<bool> PlayVoice(M->bBench, false);
      if (bScheduled) {
        for (FS08DelayedSound& D : A.DelayedSounds) {
          if (D.SoundClass == TEXT("VO") && D.BankId == TEXT("REPLY") && D.VoiceOwnerId == OwnerId)
            D.DueMs = M->NowMs();
        }
        M->TickAudioRuntime();
      } else {
        M->OfferTeamVoLine(L.Event, L.Fighter, OwnerId, L.Event == TEXT("REPLY"));
      }
    }
    const USoundBase* Played = A.VoAudio ? A.VoAudio->GetSound() : nullptr;
    TestTrue(L.Id + TEXT(" live SoundWave"), A.bVoPlaying && Played && Played->GetPathName() == L.Path);
    const FString Text = bRu ? L.Ru : L.En;
    if (Text.IsEmpty()) {
      TestEqual(L.Id + TEXT(" no stale subtitle"), A.SubtitleUntilMs, int64(0));
    } else {
      const FString Who = bCall ? (bRu ? TEXT("Красная Шапочка") : TEXT("Little Red"))
                                : (bRu ? TEXT("Охотник") : TEXT("Huntsman"));
      TestEqual(L.Id, A.SubtitleText->GetText().ToString(), Who + TEXT(": ") + Text);
      TestTrue(L.Id + TEXT(" caption lifetime"), A.SubtitleUntilMs > M->NowMs());
    }
    if (bCall) {
      int32 Queued = 0;
      for (FS08DelayedSound& D : A.DelayedSounds) {
        if (D.SoundClass != TEXT("VO") || D.BankId != TEXT("REPLY")) continue;
        TestTrue(TEXT("delayed answer after the call on the correct side"), D.Tag == TEXT("HUNTSMAN") &&
                 D.bAnswer && D.VoiceOwnerId == OwnerId && D.DueMs > M->NowMs() + Take.Seconds * 1000);
        // Simulate a due time reached before the audio hardware has finished the call.
        D.DueMs = M->NowMs();
        ++Queued;
      }
      TestEqual(TEXT("one answer queued"), Queued, 1);
      {
        TGuardValue<bool> PlayVoice(M->bBench, false);
        M->TickAudioRuntime();
      }
      FS08DelayedSound* Reply = A.DelayedSounds.FindByPredicate([&](const FS08DelayedSound& D) {
        return D.SoundClass == TEXT("VO") && D.BankId == TEXT("REPLY") && D.VoiceOwnerId == OwnerId;
      });
      TestTrue(TEXT("the answer waits for actual audio completion"), Reply && A.VoAudio &&
               A.VoAudio->IsPlaying() && A.VoAudio->GetSound() == Played);
      // Normal benchmark ticks mute VO. Dispatch it explicitly after Red finishes.
      if (Reply) Reply->DueMs = MAX_int64;
    }
    FS08Trace::Write(FString::Printf(TEXT("HUNTSMAN-VO take=%s seconds=%.3f start=%.3f lang=%s subtitle=%d"),
        *L.Id, Take.Seconds, Elapsed, bRu ? TEXT("ru") : TEXT("en"), Text.IsEmpty() ? 0 : 1));
    Next = Elapsed + Take.Seconds;
    bWaitForEnd = true;
    return false;
  }));
  return true;
}
#endif
