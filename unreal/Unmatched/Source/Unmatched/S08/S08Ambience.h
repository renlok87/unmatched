// AU-S4 (docs/game-design/audio/02-audio-design.md §4.8, card AUC-U05) + 29-Map Diorama Audio Routing
// (docs/art-pipeline/map-vfx-interactivity-29/DESIGN-BIBLE.md §3.7): the map ambience & music routing, world-free.
// A map has looping beds (stereo, pan baked into the assets - the camera never moves, D-10) and spot one-shots at
// random intervals. The spots are scheduled with a seeded stream (a trace repeats). In -Bench (env FX frozen) the
// ambience is silent, like the animated backdrop; in combat the Ambience bus ducks -4 dB (02 §5.2).
//
// Trace: AMB map=<KEY> beds=<n> t=<ms> | AMB spot=<bank id> t=<ms>
#pragma once

#include "CoreMinimal.h"
#include "Math/RandomStream.h"

struct UNMATCHED_API FS08AmbSpot {
  FString BankId;
  float MinS = 20.0f;
  float MaxS = 60.0f;
  FString Follows;      // a spot that follows another one (petals after a gust)
  float FollowDelayS = 0.8f;
  float FollowChance = 0.7f;
  float GainMul = 1.0f; // 1.0 for AMB-* spots; 0.28 for DIO-* background accents (-11 dB below -38 LUFS bed)
};

struct UNMATCHED_API FS08AmbDueSpot {
  FString BankId;
  float GainMul = 1.0f;
};

struct UNMATCHED_API FS08AmbPlan {
  FString MapKey;
  TArray<FString> Beds;
  TArray<FS08AmbSpot> Spots;
};

namespace S08Ambience {
/** The plan of a map key (all 29 Unmatched maps); an empty plan for a map without ambience. */
UNMATCHED_API FS08AmbPlan PlanFor(const FString& MapKey);
/** The map key of a board: slug, profile id, mapImage name, display name or Prisma CUID. */
UNMATCHED_API FString MapKeyOf(const FString& BoardNameOrId);
/** The orchestral MUS-MAP-<KEY> suite key (one of the 5 suites) for any of the 29 map keys. */
UNMATCHED_API FString MusicKeyOf(const FString& MapKey);
}  // namespace S08Ambience

class UNMATCHED_API FS08AmbienceScheduler {
public:
  explicit FS08AmbienceScheduler(int32 Seed = 0xA4B1) : Rng(Seed) {}
  /** Starts a map at TMs (beds now, each spot after its first interval). */
  void Start(const FS08AmbPlan& Plan, int64 TMs, TArray<FString>& OutLines);
  void Stop() { Plan = FS08AmbPlan(); Next.Reset(); Followers.Reset(); }
  /** The spots due at TMs (bank ids), oldest first (kept intact for existing callers/tests). */
  TArray<FString> TakeDue(int64 TMs, TArray<FString>& OutLines);
  /** The spots due at TMs with their per-spot GainMul, oldest first. */
  TArray<FS08AmbDueSpot> TakeDueWeighted(int64 TMs, TArray<FString>& OutLines);
  const FS08AmbPlan& GetPlan() const { return Plan; }

private:
  FRandomStream Rng;
  FS08AmbPlan Plan;
  TArray<int64> Next;                             // per spot
  TArray<TPair<int64, FS08AmbDueSpot>> Followers; // pending follower spots
  int64 Interval(const FS08AmbSpot& Spot);
};
