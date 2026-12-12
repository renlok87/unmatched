// ROAD-01 Stage 2: US08AudioDirectorComponent implementation.
#include "S08AudioDirectorComponent.h"

#include "AudioDevice.h"
#include "AudioDeviceManager.h"
#include "AudioMixerBlueprintLibrary.h"
#include "AudioMixerDevice.h"
#include "Components/AudioComponent.h"
#include "Engine/Engine.h"
#include "Engine/GameViewportClient.h"
#include "Engine/World.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/App.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "S08AudioBank.h"
#include "S08MixLimiter.h"
#include "S08TraceLog.h"
#include "S08UserSettings.h"
#include "Sound/SampleBufferIO.h"
#include "Sound/SoundBase.h"
#include "Sound/SoundEffectSubmix.h"
#include "Styling/CoreStyle.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/Text/STextBlock.h"

DEFINE_LOG_CATEGORY_STATIC(LogS08AudioDirector, Log, All);

namespace {
// AU-S5 (07 §9): the make-up gain of the mix bus. A recorded match at the default volumes measured -24.9..-25.7 LUFS-I
// without it (target -20 +-2); FS08PeakLimiter keeps every sample under -1.5 dBFS.
constexpr float GS08DirectorMixMakeupDb = 5.0f;
// P2-1: +3.52 dB weather bed mix lift so -30.5 LUFS-I weather beds sit clearly above base ambience (-23 LUFS music)
// while remaining ~7-8 dB below the -1.5 dBFS master peak limiter ceiling.
constexpr float GS08WeatherBedMixBoost = 1.50f;
}  // namespace

US08AudioDirectorComponent::US08AudioDirectorComponent() {
  PrimaryComponentTick.bCanEverTick = false;
}

void US08AudioDirectorComponent::EndPlay(const EEndPlayReason::Type EndPlayReason) {
  Shutdown(LastNowMs);
  Super::EndPlay(EndPlayReason);
}

// AUD-P1-22 / AUD-ARC-04: stop and destroy owned UAudioComponents instead of leaking registered components.
void US08AudioDirectorComponent::DestroyAudioComp(TObjectPtr<UAudioComponent>& Comp) {
  if (!Comp) return;
  Comp->Stop();
  Comp->DestroyComponent();
  Comp = nullptr;
}

// AUD-P1-22: truly silence muted/0% buses (pause at 0.0 instead of leaving a -60 dB floor at 0.001).
void US08AudioDirectorComponent::ApplyManagedAudioGain(UAudioComponent* Comp, float Gain) {
  if (!Comp) return;
  if (Gain <= KINDA_SMALL_NUMBER) {
    Comp->SetVolumeMultiplier(0.0f);
    if (!Comp->bIsPaused) Comp->SetPaused(true);
  } else {
    if (Comp->bIsPaused) Comp->SetPaused(false);
    Comp->SetVolumeMultiplier(Gain);
  }
}

bool US08AudioDirectorComponent::IsPerMatchAudioAssetPath(const FString& SoftPath) {
  return SoftPath.StartsWith(TEXT("/Game/Experiments/LittleRedModular/Audio/"), ESearchCase::IgnoreCase) ||
         SoftPath.Contains(TEXT("/Audio/VO/"), ESearchCase::IgnoreCase) ||
         SoftPath.Contains(TEXT("/Audio/Music/MUS_MAP_"), ESearchCase::IgnoreCase) ||
         SoftPath.Contains(TEXT("/Audio/Ambience/"), ESearchCase::IgnoreCase) ||
         SoftPath.Contains(TEXT("/Audio/Amb/"), ESearchCase::IgnoreCase) ||
         SoftPath.Contains(TEXT("/Audio/Diorama/"), ESearchCase::IgnoreCase) ||
         SoftPath.Contains(TEXT("/Audio/Weather/"), ESearchCase::IgnoreCase);
}

void US08AudioDirectorComponent::InitCueSound(int64 NowMs, TArray<FString>& PendingTrace) {
  LastNowMs = NowMs;
  TWeakObjectPtr<US08AudioDirectorComponent> WeakSelf(this);
  CueSound.AssetResolver = [WeakSelf](const FString& SoftPath) -> FString {
    US08AudioDirectorComponent* Self = WeakSelf.Get();
    if (!Self || SoftPath.IsEmpty()) return FString();  // no bank variant: the fallback (D10)
    TObjectPtr<UObject>* Cached = Self->CueSoundAssets.Find(SoftPath);
    if (!Cached) {
      USoundBase* Loaded = LoadObject<USoundBase>(nullptr, *SoftPath);
      if (!Loaded) UE_LOG(LogS08AudioDirector, Warning, TEXT("CUE sound %s did not load - fallback"), *SoftPath);
      Cached = &Self->CueSoundAssets.Add(SoftPath, Loaded);
    }
    return *Cached ? S08SoundRows::ShortName(SoftPath) : FString();
  };
  ApplyAudioSettings(true, NowMs, PendingTrace);
}

void US08AudioDirectorComponent::ApplyAudioSettings(bool bStart, int64 NowMs, TArray<FString>& PendingTrace) {
  LastNowMs = NowMs;
  TArray<FString> Lines;
  if (!CueSound.SetAudio(US08UserSettings::AudioNow(), NowMs, bStart, Lines)) return;
  // Master is the whole output of this process (UI, SFX, music and the future backdrop sound) - one device volume.
  if (UWorld* World = GetWorld()) {
    if (FAudioDeviceHandle Device = World->GetAudioDevice()) {
      Device->SetTransientPrimaryVolume(CueSound.GetAudio().MasterGain());
    }
  }
  // At BeginPlay the trace file is not open yet: the line waits with the other boot lines (run D G-LIVE).
  for (const FString& Line : Lines) {
    if (bStart) {
      PendingTrace.Add(Line);
    } else {
      FS08Trace::Write(Line);
    }
  }
  // Live AmbienceVolume / bAmbienceMuted changes take effect immediately on AmbBeds & WeatherBeds without restart.
  if (!bStart && Music.GetState() != ES08MusicState::Result) {
    const float AmbBus = CueSound.ClassGain(TEXT("Ambience"));
    const float AmbDuck = Music.GetState() == ES08MusicState::Combat       ? 0.63f
                          : Music.GetState() == ES08MusicState::HeroFallen ? 0.5f
                                                                           : 1.0f;
    for (const TObjectPtr<UAudioComponent>& Bed : AmbBeds) {
      ApplyManagedAudioGain(Bed, AmbBus * AmbDuck * BaseAmbWeatherDuck);
    }
    if (AmbBus <= KINDA_SMALL_NUMBER || NowMs >= WeatherFadeInUntilMs) {
      for (const TObjectPtr<UAudioComponent>& Bed : WeatherBeds) {
        ApplyManagedAudioGain(Bed, AmbBus * AmbDuck * WeatherBedGain);
      }
    }
  }
}

void US08AudioDirectorComponent::InitRuntime(TArray<FString>& PendingTrace) {
#if !UE_BUILD_SHIPPING
  FParse::Value(FCommandLine::Get(), TEXT("S08AudioRecord="), AudioRecordFile);
#endif
  InstallMasterLimiter(PendingTrace);
  const int32 Seed = 0x5EED;
  Vo.NewMatch(Seed);
  AudioRng.Initialize(Seed);
  if (GEngine && GEngine->GameViewport && !SubtitleBox.IsValid()) {
    SubtitleBox = SNew(SBox)
                      .HAlign(HAlign_Center)
                      .VAlign(VAlign_Bottom)
                      .Padding(FMargin(0.0f, 0.0f, 0.0f, 210.0f))
                      .Visibility(EVisibility::Collapsed)[SAssignNew(SubtitleText, STextBlock)
                                                              .Font(FCoreStyle::GetDefaultFontStyle("Bold", 20))
                                                              .ColorAndOpacity(FLinearColor(0.97f, 0.95f, 0.88f))
                                                              .ShadowOffset(FVector2D(1.5f, 1.5f))
                                                              .ShadowColorAndOpacity(FLinearColor(0, 0, 0, 0.85f))
                                                              .Justification(ETextJustify::Center)
                                                              .WrapTextAt(900.0f)];
    GEngine->GameViewport->AddViewportWidgetContent(SubtitleBox.ToSharedRef(), 40);
  }
}

void US08AudioDirectorComponent::Shutdown(int64 NowMs) {
  LastNowMs = NowMs;
  StopAudioRecording(TEXT("end"), NowMs);
  DestroyAudioComp(MusicL1);
  DestroyAudioComp(MusicL2);
  DestroyAudioComp(VoAudio);
  for (TObjectPtr<UAudioComponent>& Bed : AmbBeds) {
    DestroyAudioComp(Bed);
  }
  AmbBeds.Reset();
  StopWeatherAudio(0.0f);
  Ambience.Stop();
  CueSoundAssets.Reset();
  DelayedSounds.Reset();
  PendingHits.Reset();
  bVoPlaying = false;
  SubtitleUntilMs = 0;
  RemoveMasterLimiter();
  if (GEngine && GEngine->GameViewport && SubtitleBox.IsValid()) {
    GEngine->GameViewport->RemoveViewportWidgetContent(SubtitleBox.ToSharedRef());
  }
  SubtitleBox.Reset();
  SubtitleText.Reset();
  ResetAudioMatch();
}

void US08AudioDirectorComponent::StopAmbienceBedsAndEvictPerMatch() {
  // AUD-P1-21 / AUD-P1-22: stop & destroy map ambience & weather beds on leaving a match and evict per-match audio assets.
  for (TObjectPtr<UAudioComponent>& Bed : AmbBeds) {
    DestroyAudioComp(Bed);
  }
  AmbBeds.Reset();
  StopWeatherAudio(0.0f);
  Ambience.Stop();
  for (auto It = CueSoundAssets.CreateIterator(); It; ++It) {
    if (IsPerMatchAudioAssetPath(It.Key())) It.RemoveCurrent();
  }
}

USoundBase* US08AudioDirectorComponent::LoadAudio(const FString& SoftPath) {
  if (SoftPath.IsEmpty()) return nullptr;
  TObjectPtr<UObject>* Cached = CueSoundAssets.Find(SoftPath);
  if (!Cached) {
    USoundBase* Loaded = LoadObject<USoundBase>(nullptr, *SoftPath);
    if (!Loaded) UE_LOG(LogS08AudioDirector, Warning, TEXT("audio %s did not load"), *SoftPath);
    Cached = &CueSoundAssets.Add(SoftPath, Loaded);
  }
  return Cast<USoundBase>(Cached->Get());
}

void US08AudioDirectorComponent::PlayCueSound(const FS08SoundRequest& Request, int64 NowMs,
                                              TArray<FString>& OutCueLines) {
  LastNowMs = NowMs;
  const FS08SoundDecision Decision = CueSound.Play(Request, NowMs, OutCueLines);
  if (Decision.Result != ES08SoundResult::Played) return;
  const TObjectPtr<UObject>* Asset = CueSoundAssets.Find(Decision.SoundPath);
  USoundBase* Sound = Asset ? Cast<USoundBase>(Asset->Get()) : nullptr;
  if (!Sound || !GetWorld()) return;
  // The concurrency of the row is the asset's USoundConcurrency (CUE-DISPATCHER.md §2); master is the device volume.
  UGameplayStatics::PlaySound2D(this, Sound, Decision.ClassGain, 1.0f, 0.0f, nullptr, nullptr, Decision.bUiSound);
}

void US08AudioDirectorComponent::PlayBankSfx(const FString& BankId, const TCHAR* SoundClass, const TCHAR* Tag,
                                             int64 NowMs, float GainMul) {
  LastNowMs = NowMs;
  const FString Path = CueSound.PickVariant(BankId);
  USoundBase* Sound = LoadAudio(Path);
  const float Gain = CueSound.ClassGain(SoundClass) * GainMul;
  FS08Trace::Write(FString::Printf(TEXT("SFX bank=%s tag=%s class=%s t=%lld sound=%s gain=%.2f"), *BankId, Tag,
                                   SoundClass, static_cast<long long>(NowMs),
                                   Sound ? *S08SoundRows::ShortName(Path) : TEXT("missing"),
                                   CueSound.GetAudio().MasterGain() * Gain));
  if (Sound && Gain > 0.0f && GetWorld()) {
    UGameplayStatics::PlaySound2D(this, Sound, Gain, 1.0f, 0.0f, nullptr, nullptr, false);
  }
  // AU-S5: an effect with a voice layer (the hiss, the prophecy whisper, the gaze whisper) plays it with the effect,
  // on the voice bus
  if (BankId.StartsWith(TEXT("FX-")) && !BankId.EndsWith(TEXT("-VOICE"))) {
    const FString Layer = BankId + TEXT("-VOICE");
    if (S08AudioBank::Find(Layer)) PlayBankSfx(Layer, TEXT("VO"), TEXT("voice"), NowMs);
  }
}

void US08AudioDirectorComponent::PlayFilteredBankSfx(const FString& BankId, const TCHAR* SoundClass, const TCHAR* Tag,
                                                     int64 NowMs, float GainMul, bool bMuffled, float LpfCutoffHz) {
  const bool bUseLpf = bMuffled && LpfCutoffHz > 50.0f && LpfCutoffHz < 19500.0f;
  if (!bUseLpf) {
    PlayBankSfx(BankId, SoundClass, Tag, NowMs, GainMul);
    return;
  }
  LastNowMs = NowMs;
  const FString Path = CueSound.PickVariant(BankId);
  USoundBase* Sound = LoadAudio(Path);
  const float Gain = CueSound.ClassGain(SoundClass) * GainMul;
  const float Cutoff = FMath::Clamp(LpfCutoffHz, 200.0f, 19500.0f);
  FS08Trace::Write(FString::Printf(TEXT("SFX bank=%s tag=%s class=%s t=%lld sound=%s gain=%.2f lpf=%.0f"), *BankId, Tag,
                                   SoundClass, static_cast<long long>(NowMs),
                                   Sound ? *S08SoundRows::ShortName(Path) : TEXT("missing"),
                                   CueSound.GetAudio().MasterGain() * Gain, Cutoff));
  if (Sound && Gain > KINDA_SMALL_NUMBER && GetWorld()) {
    if (UAudioComponent* Comp =
            UGameplayStatics::CreateSound2D(this, Sound, Gain, 1.0f, 0.0f, nullptr, false, /*bAutoDestroy=*/true)) {
      Comp->SetLowPassFilterEnabled(true);
      Comp->SetLowPassFilterFrequency(Cutoff);
      Comp->Play();
    }
  }
}

void US08AudioDirectorComponent::PlayCueBank(const TCHAR* CueId, const FString& Subject, int32 Seq,
                                             const FString& BankId, int64 NowMs, TArray<FString>& OutCueLines) {
  FS08SoundRequest Request;
  Request.Point = ES08SoundPoint::Cue;
  Request.CueId = CueId;
  Request.Subject = Subject;
  Request.Seq = Seq;
  Request.EventMs = NowMs;
  Request.BankId = BankId;
  PlayCueSound(Request, NowMs, OutCueLines);
}

void US08AudioDirectorComponent::DelaySound(int64 NowMs, int32 InMs, const FString& BankId, const TCHAR* SoundClass,
                                            const TCHAR* Tag) {
  LastNowMs = NowMs;
  FS08DelayedSound D;
  D.DueMs = NowMs + InMs;
  D.BankId = BankId;
  D.SoundClass = SoundClass;
  D.Tag = Tag;
  DelayedSounds.Add(D);
}

void US08AudioDirectorComponent::DelaySoundVo(int64 NowMs, const FString& Event, const FString& Speaker, int32 InMs,
                                              bool bAnswer, const FString& OwnerId) {
  LastNowMs = NowMs;
  FS08DelayedSound D;
  D.DueMs = NowMs + InMs;
  D.BankId = Event;
  D.SoundClass = TEXT("VO");
  D.Tag = Speaker;
  D.VoiceOwnerId = OwnerId;
  D.bAnswer = bAnswer;
  DelayedSounds.Add(D);
}

void US08AudioDirectorComponent::StartTheme(const FString& Theme, int64 NowMs) {
  LastNowMs = NowMs;
  DestroyAudioComp(MusicL1);
  DestroyAudioComp(MusicL2);
  if (Theme.IsEmpty()) return;
  USoundBase* L1 = LoadAudio(CueSound.PickVariant(Theme + TEXT("-L1")));
  USoundBase* L2 = LoadAudio(CueSound.PickVariant(Theme + TEXT("-L2")));
  // both layers start in this frame: the same audio render block, sample-aligned (02 §2.3)
  const float InitVol = CueSound.ClassGain(TEXT("Music")) > KINDA_SMALL_NUMBER ? 0.001f : 0.0f;
  if (GetWorld()) {
    if (L1) MusicL1 = UGameplayStatics::CreateSound2D(this, L1, InitVol, 1.0f, 0.0f, nullptr, false, false);
    if (L2) MusicL2 = UGameplayStatics::CreateSound2D(this, L2, InitVol, 1.0f, 0.0f, nullptr, false, false);
    if (MusicL1) MusicL1->Play();
    if (MusicL2) MusicL2->Play();
  }
  FS08Trace::Write(FString::Printf(TEXT("MUSIC theme=%s t=%lld l1=%s l2=%s"), *Theme, static_cast<long long>(NowMs),
                                   L1 ? TEXT("ok") : TEXT("missing"), L2 ? TEXT("ok") : TEXT("missing")));
}

void US08AudioDirectorComponent::StartAmbience(const FString& MapKey, int64 NowMs, TArray<FString>& OutLines) {
  LastNowMs = NowMs;
  for (TObjectPtr<UAudioComponent>& Bed : AmbBeds) {
    DestroyAudioComp(Bed);
  }
  AmbBeds.Reset();
  const FS08AmbPlan Plan = S08Ambience::PlanFor(MapKey);
  Ambience.Start(Plan, NowMs, OutLines);
  const float AmbBus = CueSound.ClassGain(TEXT("Ambience"));
  if (!GetWorld()) return;
  for (const FString& Id : Plan.Beds) {
    if (USoundBase* Bed = LoadAudio(CueSound.PickVariant(Id))) {
      UAudioComponent* C = UGameplayStatics::CreateSound2D(this, Bed, AmbBus, 1.0f, 0.0f, nullptr, false, false);
      if (C) {
        if (AmbBus > KINDA_SMALL_NUMBER) {
          C->FadeIn(2.0f, AmbBus);
        } else {
          C->Play();
          ApplyManagedAudioGain(C, 0.0f);
        }
        AmbBeds.Add(C);
      }
    }
  }
}

void US08AudioDirectorComponent::PruneFadingWeatherBeds() {
  for (int32 I = FadingWeatherBeds.Num() - 1; I >= 0; --I) {
    if (!FadingWeatherBeds[I] || !FadingWeatherBeds[I]->IsPlaying()) {
      DestroyAudioComp(FadingWeatherBeds[I]);
      FadingWeatherBeds.RemoveAtSwap(I);
    }
  }
}

void US08AudioDirectorComponent::StopWeatherAudio(float FadeOutSeconds) {
  if (FadeOutSeconds <= KINDA_SMALL_NUMBER) {
    for (TObjectPtr<UAudioComponent>& Bed : WeatherBeds) {
      DestroyAudioComp(Bed);
    }
    for (TObjectPtr<UAudioComponent>& Bed : FadingWeatherBeds) {
      DestroyAudioComp(Bed);
    }
    FadingWeatherBeds.Reset();
  } else {
    for (TObjectPtr<UAudioComponent>& Bed : WeatherBeds) {
      if (!Bed) continue;
      if (Bed->IsPlaying()) {
        Bed->FadeOut(FadeOutSeconds, 0.0f);
        FadingWeatherBeds.Add(Bed);
      } else {
        DestroyAudioComp(Bed);
      }
    }
  }
  WeatherBeds.Reset();
  ActiveWeatherBedIds.Reset();
  BaseAmbWeatherDuck = 1.0f;
  WeatherBedGain = 0.0f;
  bWeatherAudioMuffled = false;
  bWeatherBedsAttempted = false;
  WeatherAudioLpfHz = 20000.0f;
  WeatherFadeInUntilMs = 0;
}

void US08AudioDirectorComponent::ApplyWeatherAudio(const TArray<FString>& BedBankIds, float Intensity, bool bMuffled,
                                                   float LpfCutoffHz, float BaseAmbDuckLinear, int64 NowMs) {
  LastNowMs = NowMs;
  PruneFadingWeatherBeds();
  const float ClampedIntensity = FMath::Clamp(Intensity, 0.0f, 1.35f);
  const float ClampedDuck = FMath::Clamp(BaseAmbDuckLinear, 0.25f, 1.0f);
  const bool bUseLpf = bMuffled && LpfCutoffHz > 50.0f && LpfCutoffHz < 19500.0f;
  const float SafeLpfHz = bUseLpf ? FMath::Clamp(LpfCutoffHz, 200.0f, 19500.0f) : 20000.0f;

  TArray<FString> ValidIds;
  ValidIds.Reserve(BedBankIds.Num());
  for (const FString& Raw : BedBankIds) {
    const FString Id = Raw.TrimStartAndEnd();
    if (!Id.IsEmpty()) ValidIds.AddUnique(Id);
  }

  if (ValidIds.IsEmpty() || ClampedIntensity <= KINDA_SMALL_NUMBER) {
    if (WeatherBeds.Num() > 0 || !ActiveWeatherBedIds.IsEmpty()) {
      StopWeatherAudio(0.0f);
    }
    BaseAmbWeatherDuck = 1.0f;
    WeatherBedGain = 0.0f;
    bWeatherAudioMuffled = bUseLpf;
    WeatherAudioLpfHz = SafeLpfHz;
    return;
  }

  const float AmbDuck = Music.GetState() == ES08MusicState::Combat       ? 0.63f
                        : Music.GetState() == ES08MusicState::HeroFallen ? 0.5f
                                                                         : 1.0f;
  const float AmbBus = CueSound.ClassGain(TEXT("Ambience"));
  const bool bIdsChanged =
      ValidIds != ActiveWeatherBedIds || (GetWorld() && WeatherBeds.IsEmpty() && !bWeatherBedsAttempted);
  if (bIdsChanged) {
    bWeatherBedsAttempted = true;
    for (TObjectPtr<UAudioComponent>& Bed : WeatherBeds) {
      if (Bed && Bed->IsPlaying() && GetWorld()) {
        Bed->FadeOut(0.8f, 0.0f);
        FadingWeatherBeds.Add(Bed);
      } else {
        DestroyAudioComp(Bed);
      }
    }
    WeatherBeds.Reset();
    ActiveWeatherBedIds = ValidIds;
    const float ScaleN = 1.0f / FMath::Pow(static_cast<float>(FMath::Max(1, ValidIds.Num())), 0.35f);
    const float InitVol = AmbBus * AmbDuck * FMath::Min(ClampedIntensity * GS08WeatherBedMixBoost * ScaleN, 2.2f);
    if (GetWorld()) {
      for (const FString& Id : ValidIds) {
        if (USoundBase* Bed = LoadAudio(CueSound.PickVariant(Id))) {
          if (UAudioComponent* C =
                  UGameplayStatics::CreateSound2D(this, Bed, FMath::Max(InitVol, 0.0f), 1.0f, 0.0f, nullptr, false, false)) {
            C->SetLowPassFilterEnabled(bUseLpf);
            if (bUseLpf) C->SetLowPassFilterFrequency(SafeLpfHz);
            if (InitVol > KINDA_SMALL_NUMBER) {
              C->FadeIn(1.5f, InitVol);
              WeatherFadeInUntilMs = NowMs + 1500;
            } else {
              C->Play();
              ApplyManagedAudioGain(C, 0.0f);
            }
            WeatherBeds.Add(C);
          }
        }
      }
    }
    FS08Trace::Write(FString::Printf(TEXT("WEATHER audio beds=%d loaded=%d muffled=%d lpf=%.0f duck=%.3f t=%lld"),
                                     ValidIds.Num(), WeatherBeds.Num(), bUseLpf ? 1 : 0, SafeLpfHz, ClampedDuck,
                                     static_cast<long long>(NowMs)));
  } else if (bUseLpf != bWeatherAudioMuffled || !FMath::IsNearlyEqual(SafeLpfHz, WeatherAudioLpfHz, 1.0f)) {
    for (const TObjectPtr<UAudioComponent>& Bed : WeatherBeds) {
      if (!Bed) continue;
      Bed->SetLowPassFilterEnabled(bUseLpf);
      if (bUseLpf) Bed->SetLowPassFilterFrequency(SafeLpfHz);
    }
  }

  const int32 ActiveN = FMath::Max(1, WeatherBeds.Num() > 0 ? WeatherBeds.Num() : ValidIds.Num());
  WeatherBedGain =
      FMath::Min((ClampedIntensity * GS08WeatherBedMixBoost) / FMath::Pow(static_cast<float>(ActiveN), 0.35f), 2.2f);
  BaseAmbWeatherDuck = (WeatherBeds.Num() > 0 || !GetWorld())
                           ? FMath::Lerp(1.0f, ClampedDuck, FMath::Clamp(ClampedIntensity, 0.0f, 1.0f))
                           : 1.0f;
  bWeatherAudioMuffled = bUseLpf;
  WeatherAudioLpfHz = SafeLpfHz;

  // P1-2: Fix fade-in clobber (must use &&, not ||) while still letting Ambience mute pause immediately!
  if ((!bIdsChanged && NowMs >= WeatherFadeInUntilMs) || AmbBus <= KINDA_SMALL_NUMBER) {
    for (const TObjectPtr<UAudioComponent>& Bed : WeatherBeds) {
      ApplyManagedAudioGain(Bed, AmbBus * AmbDuck * WeatherBedGain);
    }
  }
}

void US08AudioDirectorComponent::TriggerWeatherThunder(const FString& BankId, int32 DelayMs, bool bMuffled,
                                                       float LpfCutoffHz, int64 NowMs, bool bEmitSubtitle) {
  if (BankId.IsEmpty()) return;
  LastNowMs = NowMs;
  const int32 SafeDelayMs = FMath::Clamp(DelayMs, 0, 10000);
  const bool bUseLpf = bMuffled && LpfCutoffHz > 50.0f && LpfCutoffHz < 19500.0f;
  const float SafeLpfHz = bUseLpf ? FMath::Clamp(LpfCutoffHz, 200.0f, 19500.0f) : 0.0f;
  FS08DelayedSound D;
  D.DueMs = NowMs + SafeDelayMs;
  D.BankId = BankId;
  D.SoundClass = TEXT("Ambience");
  D.Tag = TEXT("weather-thunder");
  D.bMuffled = bUseLpf;
  D.LpfCutoffHz = SafeLpfHz;
  D.GainMul = 1.0f;
  D.bThunderSubtitle = bEmitSubtitle;
  DelayedSounds.Add(D);
  FS08Trace::Write(FString::Printf(TEXT("WEATHER thunder scheduled bank=%s delayMs=%d muffled=%d lpf=%.0f sub=%d t=%lld"),
                                   *BankId, SafeDelayMs, bUseLpf ? 1 : 0, SafeLpfHz, bEmitSubtitle ? 1 : 0,
                                   static_cast<long long>(NowMs)));
}

void US08AudioDirectorComponent::FlushPendingHits(int64 NowMs, TArray<FString>& OutCueLines) {
  // hits of this frame: one sound, the rest grouped (02 §4.5). Called at the end of the frame (HandleEndFrame), after
  // every presentation of the tick (the deferred cascade damage comes late in Tick) - the sound stays in its frame.
  LastNowMs = NowMs;
  if (!PendingHits.Num()) return;
  const bool bMulti = PendingHits.Num() > 1;
  bool bExhaust = bMulti;
  for (const FS08PendingHit& H : PendingHits) bExhaust &= !H.bStaged && H.Damage == 2;
  for (int32 I = 0; I < PendingHits.Num(); ++I) {
    FS08SoundRequest R = PendingHits[I].Request;
    if (I == 0) {
      if (bMulti) R.BankId = bExhaust ? TEXT("CMB-EXHAUST") : TEXT("CMB-HIT-MULTI");
      PlayCueSound(R, NowMs, OutCueLines);
    } else {
      CueSound.Grouped(R, NowMs, OutCueLines);
    }
  }
  PendingHits.Reset();
}

void US08AudioDirectorComponent::DropStepSounds(int64 NowMs, const TCHAR* Reason, TArray<FString>& OutLines,
                                                const FString& FighterId) {
  LastNowMs = NowMs;
  CueSound.DropSteps(NowMs, Reason, OutLines, FighterId);
}

void US08AudioDirectorComponent::StopMatchVoice(const TCHAR* Reason, int64 NowMs,
                                                TFunctionRef<void()> HideUmSubtitle) {
  // the match is left (the result screen -> the lobby): its line, its subtitle and its queued sounds end with it
  LastNowMs = NowMs;
  const int32 Dropped = DelayedSounds.Num();
  DelayedSounds.Reset();
  PendingHits.Reset();
  const bool bWasPlaying = bVoPlaying;
  DestroyAudioComp(VoAudio);
  if (bVoPlaying) {
    bVoPlaying = false;
    Vo.Finished(NowMs);
    Music.SetVoActive(false, NowMs);
  }
  if (SubtitleBox.IsValid()) SubtitleBox->SetVisibility(EVisibility::Collapsed);
  HideUmSubtitle();
  SubtitleUntilMs = 0;
  FS08Trace::Write(FString::Printf(TEXT("VO stop reason=%s playing=%d dropped=%d t=%lld"), Reason, bWasPlaying ? 1 : 0,
                                   Dropped, static_cast<long long>(NowMs)));
}

void US08AudioDirectorComponent::ResetAudioMatch() {
  bAudioMatchStarted = false;
  AudioMatchGameId.Reset();
  AudioOwnTurns = 0;
  AudioOwnHand = -1;
  AudioOppHand = -1;
  AudioOwnDeck = -1;
  AudioOppDeck = -1;
  AudioLastHp.Reset();
  AudioLowHpDone.Reset();
  bIdleOffered = false;
  AudioIdleCount = 0;
  bAudioDiscardDraft = false;
  AudioHandLimitMs = MIN_int64 / 2;
  PendingHits.Reset();
  DelayedSounds.Reset();
  DeadlineBeeper.Reset();
  AudioGazeHeadId.Reset();
  bAudioGazeRequestDue = false;
  AudioDraftManeuverId.Reset();
  AudioPushBySeq.Reset();
  bAudioBoostDeclared = false;
  bAudioBoostFizzle = false;
  AudioPlaceSteps.Reset();
  AudioBoostCardId.Reset();
  bAudioStreamSeenReady = false;
  bAudioNetLost = false;
  AudioStreamDownSinceMs = -1;
}

void US08AudioDirectorComponent::InstallMasterLimiter(TArray<FString>& PendingTrace) {
  if (MasterLimiter || !GetWorld()) return;
#if !UE_BUILD_SHIPPING
  if (FParse::Param(FCommandLine::Get(), TEXT("S08MixLegacy"))) {
    PendingTrace.Add(TEXT("AUDIO-MIX legacy (no limiter, no make-up)"));
    return;
  }
#endif
  FS08MixLimiterSettings Settings;
  Settings.MakeupDb = GS08DirectorMixMakeupDb;
#if !UE_BUILD_SHIPPING
  FParse::Value(FCommandLine::Get(), TEXT("S08MixMakeupDb="), Settings.MakeupDb);
#endif
  Settings.MakeupDb = FMath::Clamp(Settings.MakeupDb, -12.0f, 12.0f);
  Settings.CeilingDb = -1.5f;  // the sample ceiling; the true peak stays <= -1 dBTP
  US08MixLimiterPreset* Preset = NewObject<US08MixLimiterPreset>(this);
  Preset->Settings = Settings;
  Preset->SetSettings(Settings);
  UAudioMixerBlueprintLibrary::AddMasterSubmixEffect(this, Preset);
  Preset->SetSettings(Settings);  // the registered instance picks the settings up on the next audio block as well
  MasterLimiter = Preset;
  PendingTrace.Add(FString::Printf(TEXT("AUDIO-MIX limiter ceiling=%.1f lookahead=%.0f makeup=%.1f"),
                                   Settings.CeilingDb, Settings.LookaheadMs, Settings.MakeupDb));
}

void US08AudioDirectorComponent::RemoveMasterLimiter() {
  if (!MasterLimiter) return;
  if (GetWorld()) {
    UAudioMixerBlueprintLibrary::RemoveMasterSubmixEffect(this, MasterLimiter);
  }
  MasterLimiter = nullptr;
}

void US08AudioDirectorComponent::StartAudioRecording(int64 NowMs) {
  LastNowMs = NowMs;
#if !UE_BUILD_SHIPPING
  if (AudioRecordFile.IsEmpty() || bAudioRecording || !GetWorld()) return;
  Audio::FMixerDevice* Mixer = FAudioDeviceManager::GetAudioMixerDeviceFromWorldContext(this);
  if (!Mixer) {
    FS08Trace::Write(TEXT("AUDIO-REC unavailable (no audio mixer device)"));
    return;
  }
  // An automated client runs unfocused, and the engine mutes an unfocused app before the mix
  // (UnfocusedVolumeMultiplier=0): the recording would be silence. The recording client keeps its volume and silences
  // its speakers at the main submix's output gain instead - the submix records its buffer before that gain.
  AudioRecordPrevUnfocused = FApp::GetUnfocusedVolumeMultiplier();
  FApp::SetUnfocusedVolumeMultiplier(1.0f);
  FApp::SetVolumeMultiplier(1.0f);
  Mixer->SetSubmixOutputVolume(&Mixer->GetMainSubmixObject(), 0.0f);
  Mixer->StartRecording(nullptr, 900.0f);  // the main submix: everything this client plays, after the master volume
  bAudioRecording = true;
  AudioRecordStopMs = -1;
  FS08Trace::Write(FString::Printf(TEXT("AUDIO-REC start t=%lld file=%s master=%.2f"), static_cast<long long>(NowMs),
                                   *AudioRecordFile, CueSound.GetAudio().MasterGain()));
#endif  // !UE_BUILD_SHIPPING
}

void US08AudioDirectorComponent::StopAudioRecording(const TCHAR* Why, int64 NowMs) {
  LastNowMs = NowMs;
#if !UE_BUILD_SHIPPING
  if (!bAudioRecording) return;
  bAudioRecording = false;
  AudioRecordStopMs = -1;
  if (!GetWorld()) return;
  Audio::FMixerDevice* Mixer = FAudioDeviceManager::GetAudioMixerDeviceFromWorldContext(this);
  if (!Mixer) return;
  float Channels = 0.0f;
  float Rate = 0.0f;
  Audio::FAlignedFloatBuffer& Recorded = Mixer->StopRecording(nullptr, Channels, Rate);
  Mixer->SetSubmixOutputVolume(&Mixer->GetMainSubmixObject(), 1.0f);
  FApp::SetUnfocusedVolumeMultiplier(AudioRecordPrevUnfocused);
  if (Recorded.Num() == 0 || Channels < 1.0f || Rate <= 0.0f) {
    FS08Trace::Write(FString::Printf(TEXT("AUDIO-REC stop why=%s ok=0 (no data)"), Why));
    return;
  }
  const double Seconds = Recorded.Num() / (static_cast<double>(Channels) * Rate);
  // written now, on the game thread: an automated client may exit right after the match
  Audio::TSampleBuffer<int16> Samples(Recorded, FMath::RoundToInt(Channels), FMath::RoundToInt(Rate));
  Audio::FSoundWavePCMWriter Writer;
  FString Written;
  const bool bOk = Writer.SynchronouslyWriteToWavFile(Samples, FPaths::GetBaseFilename(AudioRecordFile),
                                                      FPaths::GetPath(AudioRecordFile), &Written);
  FS08Trace::Write(FString::Printf(
      TEXT("AUDIO-REC stop why=%s ok=%d t=%lld seconds=%.1f channels=%d rate=%d master=%.2f file=%s"), Why, bOk ? 1 : 0,
      static_cast<long long>(NowMs), Seconds, FMath::RoundToInt(Channels), FMath::RoundToInt(Rate),
      CueSound.GetAudio().MasterGain(), Written.IsEmpty() ? *AudioRecordFile : *Written));
#else
  (void)Why;
#endif  // !UE_BUILD_SHIPPING
}

void US08AudioDirectorComponent::PlayScreenSound(FName BankId, int64 NowMs) {
  LastNowMs = NowMs;
  const FString Id = BankId.ToString();
  if (!S08AudioBank::Find(Id)) {
    FS08Trace::Write(FString::Printf(TEXT("AUDIO-SCREEN unknown bank=%s"), *Id));
    return;
  }
  if (Id == TEXT("UI-ROOM-COUNT-GO")) AudioRoomCountGoMs = NowMs;  // the stage change does not repeat it
  PlayBankSfx(Id, Id.StartsWith(TEXT("STG-")) ? TEXT("Music") : TEXT("UI"), TEXT("screen"), NowMs);
}

void US08AudioDirectorComponent::SetAudioPaused(bool bPaused, int64 NowMs) {
  LastNowMs = NowMs;
  Music.SetPaused(bPaused, NowMs);
  FS08Trace::Write(FString::Printf(TEXT("MUSIC pause=%d t=%lld"), bPaused ? 1 : 0, static_cast<long long>(NowMs)));
}

void US08AudioDirectorComponent::PlayHeroSelectSting(const FString& HeroName, int64 NowMs) {
  LastNowMs = NowMs;
  const FString Key = S08AudioBank::CharacterKey(HeroName);
  const FString Bank = FString::Printf(TEXT("STG-SELECT-%s"), *Key);
  if (S08AudioBank::Find(Bank)) PlayBankSfx(Bank, TEXT("Music"), TEXT("select"), NowMs);
  DelayedSounds.RemoveAll([](const FS08DelayedSound& D) { return D.SoundClass == TEXT("VO") && D.BankId == TEXT("SELECT"); });
  const int32 VoiceDelayMs = S08AudioCues::HeroSelectVoiceDelayMs(Key);
  if (VoiceDelayMs != INDEX_NONE) DelaySoundVo(NowMs, TEXT("SELECT"), Key, VoiceDelayMs);
}

void US08AudioDirectorComponent::NoteAudioInput(int64 NowMs) {
  LastNowMs = NowMs;
  AudioLastInputMs = NowMs;
}

void US08AudioDirectorComponent::AudioNotePlace(const FString& FighterId, int32 Seq) {
  AudioPlaceSteps.Add(FString::Printf(TEXT("%s|%d"), *FighterId, Seq));
}

void US08AudioDirectorComponent::AudioOnEffectTrail(int32 Seq, const TArray<FString>& Pushed) {
  if (!Pushed.Num()) return;
  AudioPushBySeq.Add(Seq, Pushed);
  for (auto It = AudioPushBySeq.CreateIterator(); It; ++It) {
    if (It.Key() < Seq - 16) It.RemoveCurrent();  // a held scheme releases its moves a few seqs later at most
  }
}

void US08AudioDirectorComponent::AudioOnSkippedEffect(int64 NowMs) {
  LastNowMs = NowMs;
  if (AudioNoTargetFrame == GFrameCounter) return;
  AudioNoTargetFrame = GFrameCounter;
  PlayBankSfx(TEXT("FX-NO-TARGET"), TEXT("SFX"), TEXT("no-target"), NowMs);
}

void US08AudioDirectorComponent::AudioOnRoom(const FS08RoomState& Room, const FString& ViewerId, int64 NowMs) {
  LastNowMs = NowMs;
  for (const FString& Bank : S08AudioCues::RoomSounds(AudioRoom, Room, ViewerId)) {
    PlayBankSfx(Bank, TEXT("UI"), TEXT("room"), NowMs);
  }
  AudioRoom = Room;
}

void US08AudioDirectorComponent::AudioTickDeadline(ES09CommandMode Mode, const FS08CombatInfo& Combat, int64 NowMs) {
  LastNowMs = NowMs;
  if (Mode != ES09CommandMode::CombatDefense || !Combat.bHasTimeoutAt) return;
  const FString Bank = DeadlineBeeper.Feed(Combat.TimeoutAt.ToIso8601(), Combat.SecondsUntilDeadline());
  if (!Bank.IsEmpty()) PlayBankSfx(Bank, TEXT("UI"), TEXT("timer"), NowMs);
}
