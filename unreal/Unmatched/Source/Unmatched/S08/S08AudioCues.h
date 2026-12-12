// AU-S5 (docs/game-design/audio/07-production-log.md §9): world-free decisions of the sounds wired after AU-S4 - the
// defense deadline beeps, the forced move of an enemy figure, Medusa's start-of-turn gaze head, the placement cascade
// at the match start. The game mode (S08FlowGameModeAudio.cpp) feeds them and plays the banks.
#pragma once

#include "CoreMinimal.h"

class FJsonValue;
struct FS08BoardFighter;
struct FS09LastMovement;
struct FS08RoomState;

namespace S08AudioCues {
/** Recheck both speakers when a queued sidekick line becomes due, including mirror matches. */
UNMATCHED_API bool HasHuntsmanPair(const TArray<FS08BoardFighter>& Fighters, const FString& OwnerId);
UNMATCHED_API bool CallsHuntsman(const FString& LineId);

/** Medusa's start-of-turn ability head: the server opens it as `ability-medusa-target-p<N>` (TARGET_FIGHTER,
 *  optional, 1 damage to an enemy in Medusa's zone; generic-hero-ability.handler.ts). */
UNMATCHED_API bool IsMedusaGazeHead(const FString& HeadId);

/** Delay for a roster confirmation voice after its authored 1.9 s sting, or INDEX_NONE if idle. */
UNMATCHED_API int32 HeroSelectVoiceDelayMs(const FString& Key);

/** Half of fresh matches use the matchup intro when one is available. Both clients use the same match ID. */
UNMATCHED_API bool UseMatchupIntro(const FString& GameId);

/** The voice key of a confirmed expansion ability at this sequence, or empty. */
UNMATCHED_API FString ConfirmedExpansionVoice(const TSharedPtr<FJsonValue>& Metadata, int32 Sequence);

/** True if at least one SoundWave package in the speaker/event VO bank exists on disk or in IoStore. */
UNMATCHED_API bool HasVoBankAsset(const FString& SpeakerKey, const FString& Event, int32 HarpyIndex = 1);

/** BRD-PUSH: the figures an EFFECT trail moved that do not belong to the player whose effect moved them. A maneuver
 *  trail, an invalid trail or an unknown owner gives none (the plain BRD-STEP plays). */
UNMATCHED_API TArray<FString> PushedFighters(const FS09LastMovement& Trail,
                                             TFunctionRef<FString(const FString&)> OwnerOf);

/** BRD-SETUP: the delays of the placement sounds at the match start, one per figure, at most 6, 140 ms apart. */
UNMATCHED_API TArray<int32> SetupDelays(int32 Figures, int32 FirstMs = 300);

/** UI-ROOM-*: the sounds of a room answer against the previous one (the answers repeat every 3 s). A new room: CREATE
 *  for its host alone in it, JOIN for the viewer who joined. The same room: JOIN / LEAVE for another player who
 *  appears / leaves, READY for a ready mark that turns on. */
UNMATCHED_API TArray<FString> RoomSounds(const FS08RoomState& Before, const FS08RoomState& After, const FString& Viewer);
}  // namespace S08AudioCues

/** UI-TIMER-WARN / UI-TIMER-TICK of a server deadline: WARN once when 10 s or less are left, TICK on each whole second
 *  5..1. A new deadline (another key) starts over; the HUD refreshes 4 times a second and a re-applied snapshot keeps
 *  the key, so no sound repeats. An expired deadline is silent. */
struct UNMATCHED_API FS08DeadlineBeeper {
  /** The bank to play now ("" for none). */
  FString Feed(const FString& DeadlineKey, double SecondsLeft);
  void Reset();

private:
  FString Key;
  bool bWarned = false;
  int32 LastTick = 0;  // the last whole second that ticked (0: none yet)
};
