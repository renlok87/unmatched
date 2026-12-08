// ROAD-01 Stage 2: UActorComponent owning the S08/AU-S4/AU-S5/AU-S6 audio runtime
// (music director, VO director, ambience scheduler, CUE sound router, deadline beeper,
// UAudioComponent lifecycle, master submix peak limiter, subtitle box, and clean EndPlay teardown).
#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "Math/RandomStream.h"
#include "S08Ambience.h"
#include "S08AudioCues.h"
#include "S08CueSound.h"
#include "S08FlowController.h"
#include "S08MusicDirector.h"
#include "S08VoDirector.h"
#include "../S09/S09ManeuverUi.h"
#include "S08AudioDirectorComponent.generated.h"

class SBox;
class STextBlock;
class UAudioComponent;
class USoundBase;
class USoundEffectSubmixPreset;

/** AU-S4: a one-shot due later (a dissolve after the settle, a VO answer, the result line). */
struct FS08DelayedSound {
  int64 DueMs = 0;
  FString BankId;        // a bank id, or the VO event for SoundClass "VO"
  FString SoundClass;    // UI / SFX / Music / Ambience / VO
  FString Tag;           // trace tag, or the VO speaker key
  FString VoiceOwnerId;  // set for a team line; resolve its speaker when it plays
  bool bAnswer = false;
  bool bMuffled = false;
  float LpfCutoffHz = 0.0f;
  float GainMul = 1.0f;
  bool bThunderSubtitle = false;
};

/** AU-S4: a hit of this frame - hits of one frame are one sound (02-audio-design §4.5). */
struct FS08PendingHit {
  FS08SoundRequest Request;
  int32 Damage = 0;
  bool bStaged = false;
};

UCLASS(ClassGroup = (S08))
class UNMATCHED_API US08AudioDirectorComponent : public UActorComponent {
  GENERATED_BODY()

public:
  US08AudioDirectorComponent();

  virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;

  // ---- Lifecycle ----
  void InitCueSound(int64 NowMs, TArray<FString>& PendingTrace);
  void ApplyAudioSettings(bool bStart, int64 NowMs, TArray<FString>& PendingTrace);
  void InitRuntime(TArray<FString>& PendingTrace);
  void Shutdown(int64 NowMs);
  void ResetAudioMatch();
  void StopMatchVoice(const TCHAR* Reason, int64 NowMs, TFunctionRef<void()> HideUmSubtitle);
  void StopAmbienceBedsAndEvictPerMatch();

  // ---- Loading & playback ----
  USoundBase* LoadAudio(const FString& SoftPath);
  void PlayCueSound(const FS08SoundRequest& Request, int64 NowMs, TArray<FString>& OutCueLines);
  void PlayBankSfx(const FString& BankId, const TCHAR* SoundClass, const TCHAR* Tag, int64 NowMs,
                   float GainMul = 1.0f);
  void PlayFilteredBankSfx(const FString& BankId, const TCHAR* SoundClass, const TCHAR* Tag, int64 NowMs,
                           float GainMul, bool bMuffled, float LpfCutoffHz);
  void PlayCueBank(const TCHAR* CueId, const FString& Subject, int32 Seq, const FString& BankId, int64 NowMs,
                   TArray<FString>& OutCueLines);
  void DelaySound(int64 NowMs, int32 InMs, const FString& BankId, const TCHAR* SoundClass, const TCHAR* Tag);
  void DelaySoundVo(int64 NowMs, const FString& Event, const FString& Speaker, int32 InMs, bool bAnswer = false,
                    const FString& OwnerId = FString());
  void StartTheme(const FString& Theme, int64 NowMs);
  void StartAmbience(const FString& MapKey, int64 NowMs, TArray<FString>& OutLines);
  /** 29-Map Weather System: manages looping weather beds with optional LPF muffling, 1/sqrt(N) scaling, and base
   *  ambience ducking (-3 dB default). */
  void ApplyWeatherAudio(const TArray<FString>& BedBankIds, float Intensity, bool bMuffled, float LpfCutoffHz,
                         float BaseAmbDuckLinear, int64 NowMs);
  /** Schedules a delayed thunder one-shot through DelayedSounds with optional indoor/underground LPF and synced subtitle. */
  void TriggerWeatherThunder(const FString& BankId, int32 DelayMs, bool bMuffled, float LpfCutoffHz, int64 NowMs,
                             bool bEmitSubtitle = false);
  void StopWeatherAudio(float FadeOutSeconds = 0.0f);
  void PruneFadingWeatherBeds();
  void FlushPendingHits(int64 NowMs, TArray<FString>& OutCueLines);
  void DropStepSounds(int64 NowMs, const TCHAR* Reason, TArray<FString>& OutLines,
                      const FString& FighterId = FString());

  // ---- Mix limiter & dev recording ----
  void InstallMasterLimiter(TArray<FString>& PendingTrace);
  void RemoveMasterLimiter();
  void StartAudioRecording(int64 NowMs);
  void StopAudioRecording(const TCHAR* Why, int64 NowMs);

  // ---- Screen / modal / match hooks ----
  void PlayScreenSound(FName BankId, int64 NowMs);
  void SetAudioPaused(bool bPaused, int64 NowMs);
  void PlayHeroSelectSting(const FString& HeroName, int64 NowMs);
  void NoteAudioInput(int64 NowMs);
  void AudioNotePlace(const FString& FighterId, int32 Seq);
  void AudioOnEffectTrail(int32 Seq, const TArray<FString>& Pushed);
  void AudioOnSkippedEffect(int64 NowMs);
  void AudioOnRoom(const FS08RoomState& Room, const FString& ViewerId, int64 NowMs);
  void AudioTickDeadline(ES09CommandMode Mode, const FS08CombatInfo& Combat, int64 NowMs);

  // ---- Helpers & inspection (also used by S08FlowGameModeAudio.cpp & tests) ----
  static void DestroyAudioComp(TObjectPtr<UAudioComponent>& Comp);
  static void ApplyManagedAudioGain(UAudioComponent* Comp, float Gain);
  static bool IsPerMatchAudioAssetPath(const FString& SoftPath);

  bool HasLiveAudioComponents() const {
    return MusicL1 != nullptr || MusicL2 != nullptr || VoAudio != nullptr || AmbBeds.Num() > 0 ||
           WeatherBeds.Num() > 0 || FadingWeatherBeds.Num() > 0 || MasterLimiter != nullptr;
  }
  bool HasSubtitleWidget() const { return SubtitleBox.IsValid() || SubtitleText.IsValid(); }
  int32 CachedAudioAssetCount() const { return CueSoundAssets.Num(); }

  // ---- Owned runtime directors & audio state ----
  FS08CueSound CueSound;
  FS08MusicDirector Music;
  FS08VoDirector Vo;
  FS08AmbienceScheduler Ambience;
  FS08DeadlineBeeper DeadlineBeeper;
  FRandomStream AudioRng;
  TArray<FS08DelayedSound> DelayedSounds;
  TArray<FS08PendingHit> PendingHits;
  TMap<FString, int32> AudioLastHp;
  TSet<FString> AudioLowHpDone;
  FString AudioMapKey;
  FString AudioOwnHeroKey;
  FString AudioMatchGameId;
  bool bAudioMatchStarted = false;
  bool bAudioDiscardDraft = false;
  bool bVoPlaying = false;
  bool bIdleOffered = false;
  int32 AudioIdleCount = 0;
  int32 AudioOwnTurns = 0;
  int32 AudioOwnHand = -1;
  int32 AudioOppHand = -1;
  int32 AudioOwnDeck = -1;
  int32 AudioOppDeck = -1;
  int64 AudioLastInputMs = 0;
  int64 AudioHandLimitMs = MIN_int64 / 2;
  int64 SubtitleUntilMs = 0;
  TSharedPtr<SBox> SubtitleBox;
  TSharedPtr<STextBlock> SubtitleText;

  // AU-S5 / AU-S6 watchers & match state
  FS08RoomState AudioRoom;
  TSet<FString> AudioPlaceSteps;
  bool bAudioDeckPanelOpen = false;
  bool bAudioDiscardOpen = false;
  bool bAudioInspecting = false;
  FString AudioInspectedId;
  FString AudioBoostCardId;
  uint64 AudioNoTargetFrame = 0;
  bool bAudioStreamSeenReady = false;
  bool bAudioNetLost = false;
  int64 AudioStreamDownSinceMs = -1;
  int64 AudioRoomCountGoMs = MIN_int64 / 2;
  FString AudioGazeHeadId;
  bool bAudioGazeRequestDue = false;
  FString AudioDraftManeuverId;
  TMap<int32, TArray<FString>> AudioPushBySeq;
  bool bAudioBoostDeclared = false;
  bool bAudioBoostFizzle = false;
  FString AudioRecordFile;
  bool bAudioRecording = false;
  int64 AudioRecordStopMs = -1;
  float AudioRecordPrevUnfocused = 0.0f;
  int64 LastNowMs = 0;

  // GC-tracked loaded assets, live channel components, and master submix limiter
  UPROPERTY()
  TMap<FString, TObjectPtr<UObject>> CueSoundAssets;

  UPROPERTY()
  TObjectPtr<UAudioComponent> MusicL1;

  UPROPERTY()
  TObjectPtr<UAudioComponent> MusicL2;

  UPROPERTY()
  TObjectPtr<UAudioComponent> VoAudio;

  UPROPERTY()
  TArray<TObjectPtr<UAudioComponent>> AmbBeds;

  UPROPERTY()
  TArray<TObjectPtr<UAudioComponent>> WeatherBeds;

  UPROPERTY()
  TArray<TObjectPtr<UAudioComponent>> FadingWeatherBeds;

  TArray<FString> ActiveWeatherBedIds;
  float BaseAmbWeatherDuck = 1.0f;
  float WeatherBedGain = 0.0f;
  bool bWeatherAudioMuffled = false;
  bool bWeatherBedsAttempted = false;
  float WeatherAudioLpfHz = 20000.0f;
  int64 WeatherFadeInUntilMs = 0;

  UPROPERTY()
  TObjectPtr<USoundEffectSubmixPreset> MasterLimiter;
};
