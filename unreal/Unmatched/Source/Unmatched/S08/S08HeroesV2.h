// Wave 5c-B: the look-dev C heroes (rig v2 UM_HUMANOID_17_v2, M_UM_Figure_v2.1 with
// TeamAccent) on the live S08 board. ART-DEFAULT (2026-10-04, S08ArtLook.h): they are the DEFAULT figures of every
// art board; the former opt-in flag -ArtPreviewHeroesV2 is a no-op alias. Rollback: -S08HeroesLegacy (or the
// -ArtPreview -ArtPreviewAllMedusa review) - nothing here is consulted then and the figures are byte-for-byte the
// previous ones (the isolated Medusa candidate, the ART-003 grey blockouts). The grey board (-S08GreyBoard, or a
// board without a registered art profile) never maps a figure.
//
// One place for the whole mapping (world-free, automation-tested in
// S08HeroesV2Tests.cpp):
//   * fighter name -> skeletal mesh, pedestal, body/pedestal MI by the team LOOK
//     (P1 -> *_P1, P2 -> *_P2), four H2Anim clips and the canonical skeleton;
//   * facing: rig v2 looks along +X (UM_FBX_v1, RIG-CONTRACT.md §5), the legacy
//     candidate along +Y; FacingYawOffsetDeg (+90) turns a v2 figure to the same
//     world direction as the legacy figure on the same cell;
//   * scale: visible figure height normalised to the per-hero height budget;
//   * clip selection per combat event (Idle loop with a per-fighter phase,
//     LungeAttack, HitReact, DeathSettle holds its final pose).
// Traces: "ARTPREVIEW heroesV2 fighter=<id> mesh=<path> mi=<path> yaw=<deg> scale=<k> ..."
// and "ARTPREVIEW anim fighter=<id> clip=<name> len=<s> ...".
#pragma once

#include "CoreMinimal.h"
#include "S08Team.h"

class UAnimSequenceBase;
class UPrimitiveComponent;
struct FS08BoardFighter;

namespace S08HeroesV2 {

/** Rollback flag (ART-DEFAULT): -S08HeroesLegacy keeps the pre-default figures (Medusa candidate, ART-003 blockouts). */
inline const TCHAR* const LegacyFlagName = TEXT("S08HeroesLegacy");
/** Rollback flag for AAA modular multi-part figures: -S08ModularLegacy forces TabletopMetal even if Next Level is on. */
inline const TCHAR* const ModularLegacyFlagName = TEXT("S08ModularLegacy");
/** Opt-in CLI flag for AAA modular multi-part figures (equivalent to enabling Next Level in Graphics settings). */
inline const TCHAR* const ModularNextLevelFlagName = TEXT("S08ModularNextLevel");
/** The former opt-in flag -ArtPreviewHeroesV2: still accepted (scripts pass it), a no-op - v2 is the default. */
inline const TCHAR* const FlagName = TEXT("ArtPreviewHeroesV2");

/** World-free rule: v2 figures unless the rollback flag, or the six-Medusa review (-ArtPreview -ArtPreviewAllMedusa)
 *  that asks for the Medusa candidate on every fighter. */
constexpr bool Decide(bool bLegacyFlag, bool bAllMedusaReview) { return !bLegacyFlag && !bAllMedusaReview; }

/** True when the v2 figures are on: by default; false with -S08HeroesLegacy or -ArtPreview -ArtPreviewAllMedusa (or
 *  the automation override). (The name is the opt-in one: it read -ArtPreviewHeroesV2 before ART-DEFAULT.) */
UNMATCHED_API bool FlagEnabled();
/** True when -S08HeroesLegacy is on the command line (the trace names the reason of a legacy run). */
UNMATCHED_API bool LegacyRequested();
/** True when AAA modular figures are enabled for heroes with a "modular" spec block
 *  (opt-in via Graphics -> Next Level models or -S08ModularNextLevel; off by default; -S08ModularLegacy forces off). */
UNMATCHED_API bool ModularEnabled();
/** Automation tests only: force the flag on/off (Reset -> read the command line again). */
UNMATCHED_API void SetFlagOverrideForTest(bool bEnabled);
UNMATCHED_API void ResetFlagOverrideForTest();
UNMATCHED_API void SetModularOverrideForTest(bool bEnabled);
UNMATCHED_API void ResetModularOverrideForTest();

/** Rig v2 faces +X at yaw 0; the legacy candidate (and the S08 cell yaw 0/180) faces +Y.
 *  FRotator(0, LegacyYaw + 90, 0) maps +X onto the direction FRotator(0, LegacyYaw, 0) maps +Y to.
 *  (anim-v2-decisions (6) wrote "-90"; the sign is +90 - proven by FS08HeroesV2FacingTest.) */
constexpr float FacingYawOffsetDeg = 90.0f;

// ---- DE-019 (W-16, 01 F-09): death by stages from the contact frame, one scheme for all six v2 figures.
//   HitReact + red tint 0-450 (the combat staging, S09CombatStage.h) -> DeathSettle 450-1325 (the clip, 875 ms) ->
//   still (hero 300, sidekick 0) -> dissolve (hero 500, sidekick 400; DE-011 below) -> gone (hero ~2125, sidekick
//   ~1725 from the contact). The old grey-slice hold (DeathSettle + 2.0 s, then an instant hide) is gone.
/** After DeathSettle ends the final pose stays still this long before the dissolve: hero 0.3 s, sidekick 0. */
constexpr float DeathStillSecondsHero = 0.3f;
constexpr float DeathStillSecondsSidekick = 0.0f;
/** The death plan of one figure from its fall (the start of DeathSettle), in seconds. Settle = the DeathSettle play
 *  length (0 without the clip); Dissolve = 0 when the dissolve MIC is missing (cue-table CUE-013 fallback: the figure
 *  hides at once when the still ends). */
struct FDeathPlan {
  float SettleSeconds = 0.0f;
  float StillSeconds = 0.0f;
  float DissolveSeconds = 0.0f;
  float DissolveStartSeconds() const { return SettleSeconds + StillSeconds; }
  float GoneSeconds() const { return SettleSeconds + StillSeconds + DissolveSeconds; }
};

enum class EClip : uint8 { None, Idle, LungeAttack, HitReact, DeathSettle, Walk, DefenseBlock, Victory };
constexpr int32 ClipCount = 8;
enum class EEvent : uint8 { Spawn, Attack, Damaged, Defeated, ClipFinished, MoveStart, MoveEnd, Blocked, Victory };

UNMATCHED_API const TCHAR* ClipName(EClip Clip);
UNMATCHED_API const TCHAR* EventName(EEvent Event);
/** Idle and Walk loop; LungeAttack / HitReact / DefenseBlock / Victory return to Idle; DeathSettle holds its last frame. */
inline bool ClipLoops(EClip Clip) { return Clip == EClip::Idle || Clip == EClip::Walk; }

/** Clip to play after Event while Current plays. bRestart = (re)start the clip now.
 *  A defeated fighter stays in DeathSettle whatever arrives later (a late damage cue of the
 *  killing blow, an attack event of the same snapshot). */
struct FClipChoice {
  EClip Clip = EClip::None;
  bool bRestart = false;
};
UNMATCHED_API FClipChoice NextClip(EClip Current, EEvent Event);

/** Deterministic Idle phase in [0, 1) from the fighter id (FNV-1a 32 over the characters,
 *  mod 10000): three Harpies do not breathe in sync, and a rerun gives the same phase. */
UNMATCHED_API float IdlePhase(const FString& FighterId);

/** Legacy S08 figure yaw on a cell: the board's negative-Y side faces +Y (0), the far side -Y (180). */
inline float LegacyFigureYawDeg(double CellY) { return CellY < 0.0 ? 0.0f : 180.0f; }
/** Yaw of a rig v2 figure on the same cell (same world facing as the legacy figure). */
inline float FigureYawDeg(double CellY) { return LegacyFigureYawDeg(CellY) + FacingYawOffsetDeg; }

/** Wearable LeaderPose skeletal module attached to the modular hero's ArtBody. */
struct FModularPartSpec {
  FString Id;
  FString MeshPath;
};

/** Socket-attached rigid StaticMesh prop/accessory on a real USkeletalMeshSocket of ArtBody. */
struct FModularPropSpec {
  FString Id;
  FString MeshPath;
  FString SocketName;
  // Optional additive contact graphic, authored in the prop socket's local units.
  FString ContactArcPath;
};

/** 1-click runtime skin preset for a modular hero (visibility toggles + per-slot MI overrides). */
struct FModularSkinSpec {
  FString Id;
  FString DisplayName;
  // Optional short, localized labels for the in-match graphics selector.
  FString LabelEn;
  FString LabelRu;
  TArray<FString> HiddenParts;
  TArray<FString> HiddenProps;
  TMap<FString, TArray<FString>> MaterialOverrides;
};

/** Optional AAA modular figure definition parsed from the "modular" object in S08HeroesV2.json. */
struct FModularHeroSpec {
  bool bEnabled = false;
  FString BodyMeshPath;
  FString PedestalMeshPath;
  FString DefaultSkin;
  // Local forward measured on import. Rest/attack yaw stays in world-facing degrees.
  float ForwardYawDeg = 0.0f;
  // Board presentation only. Never widen the standard facing limit or add another light.
  float RestMaxOffDeg = 45.0f;
  float KeyLightScale = 1.0f;
  // Planted walk cycles can author their own torso lean with both soles on the slate.
  float MovementLeanScale = 1.0f;
  float FigureTopUU = 180.0f;
  float BoundsTopUU = 185.0f;
  int32 LungeContactFrame = 8;
  TArray<FModularPartSpec> Parts;
  TArray<FModularPropSpec> Props;
  TArray<FModularSkinSpec> Skins;
  TMap<EClip, FString> ClipPaths;

  const FModularSkinSpec* FindSkin(const FString& SkinId) const {
    for (const FModularSkinSpec& S : Skins) {
      if (S.Id.Equals(SkinId, ESearchCase::IgnoreCase)) return &S;
    }
    return nullptr;
  }
};

struct FHeroSpec {
  FString FighterName;  // FS08BoardFighter::Name (server data), case-insensitive
  FString Key;          // asset key: KingArthur / Merlin / Medusa / Harpy
  FString Stage;        // asset folder, e.g. TabletopMetal or H2LD
  bool bHero = false;   // hero (true) or sidekick
  // Height budget (uu): the build profile figure_height_m (art/pipeline-candidates/ASSET-*/build-profiles/
  // *-ue-import.json), inside the card range of 17 §4.2 (BudgetMinUU..BudgetMaxUU, proposal until GD-058).
  float BudgetUU = 0.0f;
  float BudgetMinUU = 0.0f;
  float BudgetMaxUU = 0.0f;
  // Measured in UE (look-dev C reports, docs/art-pipeline/<hero>-lookdev-v2.md "UE (look-dev C)"):
  // top of the FIGURE above the pedestal bottom (crown / hood / head, not the weapon)
  float FigureTopUU = 0.0f;
  // and the imported skeletal bounds top (sword tip of Arthur, staff crystal of Merlin).
  float BoundsTopUU = 0.0f;
  float IdleSeconds = 0.0f;  // AM_<Key>_Idle play length (anim-v2 decisions (4))
  // DE-010 (01 F-03): contact frame of AM_<Key>_LungeAttack at ClipFps, from the clip build profile
  // (art/pipeline-candidates/ASSET-*/build-profiles/*-h2anim.json): Arthur's chop k.7, Merlin's staff thrust k.8,
  // Medusa's arrow release k.8, the Harpy's claw strike k.7 (its strike window is k.7-9: contact = first frame).
  int32 LungeContactFrame = 0;
  FString AudioKey;
  FString HitType;
  FString LegacyAudioMatch;  // alias for already shipped names such as "Harpies 2"
  FString ShowcaseMeshPath;  // optional static high-poly mesh for the selection screens
  FString ShowcaseVideoPath;  // optional Content-relative MP4 (Movies/Showcases/<Key>.mp4) for selection screens
  FString GameplayAlias;     // optional exact server name for a figure with a distinct ArtView name
  FString OwnerHeroSlug;     // optional roster owner, used when a snapshot supplies heroSlug
  bool bIdleOnly = false;    // tabletop rigid casts keep the neutral Idle and use normal cue fallbacks
  FString RigOwnerKey;       // optional registered cast whose canonical skeleton is shared
  int32 LungeFrames = 14;    // duration in 24 fps intervals, not including the first key
  int32 HitFrames = 10;
  int32 DeathFrames = 21;
  FModularHeroSpec Modular;  // optional match model, enabled by Next Level

  bool HasModular() const { return Modular.bEnabled && !Modular.BodyMeshPath.IsEmpty(); }
};

/** The stored fighter registry. References are stable for the life of the process. */
UNMATCHED_API const TArray<FHeroSpec>& Specs();
UNMATCHED_API FString RegistryPath();
/** Reads a complete registry and only updates Out on success. */
UNMATCHED_API bool TryParseRegistry(const FString& Text, TArray<FHeroSpec>& Out, FString& OutError);
/** Spec for a fighter name or its configured gameplay alias. An available owner slug must match a scoped spec.
 *  Name-only callers and old snapshots without a slug keep their existing lookup. */
UNMATCHED_API const FHeroSpec* Find(bool bArtBoard, bool bHeroesV2, const FString& FighterName,
                                  const FString& OwnerHeroSlug = FString());

/** Scale that brings the measured figure top to the budget: BudgetUU / FigureTopUU, clamped to [0.5, 2]. */
UNMATCHED_API float FigureScale(const FHeroSpec& Spec);
/** Scale for a 180 cm AAA modular figure normalized to the hero's board BudgetUU, clamped to [0.25, 2]. */
UNMATCHED_API float ModularScale(const FHeroSpec& Spec);
/** Clip object path configured inside Spec.Modular.ClipPaths (empty when absent). */
UNMATCHED_API FString ModularClipPath(const FHeroSpec& Spec, EClip Clip);

// Asset paths (object paths without the ".Name" suffix, as LoadObject takes them).
UNMATCHED_API FString MeshPath(const FHeroSpec& Spec);
UNMATCHED_API FString PedestalPath(const FHeroSpec& Spec);
UNMATCHED_API FString BodyMaterialPath(const FHeroSpec& Spec, ES08TeamSlot Look);
UNMATCHED_API FString PedestalMaterialPath(const FHeroSpec& Spec, ES08TeamSlot Look);
UNMATCHED_API FString SkeletonPath(const FHeroSpec& Spec);
/** /Game/PipelineCandidates/<Key>/H2Anim/AM_<Key>_<Clip>; empty for EClip::None. */
UNMATCHED_API FString ClipPath(const FHeroSpec& Spec, EClip Clip);
/** Expected play length of a clip (s): Idle per hero, LungeAttack 0.583, HitReact 0.417, DeathSettle 0.875. */
UNMATCHED_API float ExpectedClipSeconds(const FHeroSpec& Spec, EClip Clip);

// ---- DE-010 (W-26, 01 F-03): the contact frame of LungeAttack and the hit tint of the figure material.
/** Frame rate of the H2Anim clips (build profiles "fps"). */
constexpr float ClipFps = 24.0f;
/** Event name of the contact notify in every LungeAttack (US08ContactAnimNotify). */
inline const TCHAR* const ContactNotifyName = TEXT("Contact");
/** Contact time of the build profile (s): LungeContactFrame / ClipFps - the fallback when a clip has no notify. */
UNMATCHED_API float ProfileContactSeconds(const FHeroSpec& Spec);
/** Trigger time (s) of the first "Contact" notify of Anim, or a negative value (no clip, no notify). */
UNMATCHED_API float NotifyContactSeconds(const UAnimSequenceBase* Anim);
/** Contact time of a LungeAttack: the notify when the clip has one, otherwise the profile frame. */
UNMATCHED_API float ContactSeconds(const FHeroSpec& Spec, const UAnimSequenceBase* LungeAttack);

/** Custom Primitive Data slot of the hit tint in M_UM_Figure_v2 (v2.2, DE-010): scalar CPD_HitTint, 0 = off (the
 *  figure renders exactly as without it), 1 = full red fill (HitTintColor x HitTintStrength on the albedo plus
 *  HitTintEmissive). The v1 slots 0-11 (art/um-materials/um-masters.json) are unchanged. Driven by CUE-011 (DE-018):
 *  450 ms from the contact frame, 550 ms when lethal. */
constexpr int32 HitTintCpdIndex = 12;
inline const TCHAR* const HitTintParamName = TEXT("CPD_HitTint");

// ---- FX-05 (VS-6 Z-2; ВР-20 / ВР-23): the v1 cue channels of M_UM_Figure_v2 kept by the v2 graph
// (um-masters.json custom_primitive_data): FxFlash slots 5-8 (rgb = flash colour, a = intensity; a = 0 = off,
// exactly the unflashed figure) and the rim slots 9/10 (RimIntensity 0..1 x RimColor, 10 = fresnel exponent
// lerp(8, 1, RimWidth)). RimColor defaults to fx.rim = card.cream since FX-05 (hero MIs never override it);
// the pedestal M_UM_BaseMarker has neither channel. Driven by CUE-001/009 hover / defense (FX-06/17) and the
// white flash of the hit (FX-19); rollback -S08FxLegacy / -S08HitTintLegacy stop the writers, 0 is neutral.
constexpr int32 FxFlashCpdIndex = 5;
constexpr int32 RimIntensityCpdIndex = 9;
constexpr int32 RimWidthCpdIndex = 10;
inline const TCHAR* const FxFlashParamName = TEXT("CPD_FxFlash");
inline const TCHAR* const RimIntensityParamName = TEXT("CPD_RimIntensity");
inline const TCHAR* const RimWidthParamName = TEXT("CPD_RimWidth");
/** CPD_FxFlash rgb = the token fx.flash (S08HudTokens; FromSRGBColor only, AD-OPEN-39). */
UNMATCHED_API FLinearColor FxFlashColor();
/** Writes the flash channel (rgb x a); a = 0 is the neutral figure. */
UNMATCHED_API void SetFxFlash(UPrimitiveComponent* Body, const FLinearColor& Rgb, float A);
/** Writes the rim channels; intensity 0 (any width) is the neutral figure. */
UNMATCHED_API void SetRim(UPrimitiveComponent* Body, float Intensity, float Width);
/** FX-19 ВР-20: the flash holds a = 1 for the whole window and drops to 0 in one frame at Ms. */
UNMATCHED_API float FxFlashValueAt(double T, double Ms);
/** The rim pulse of FX-06/17/19: an ease-out ramp 0 -> Peak over RampInMs, the peak until Total - RampOutMs,
 *  then down to 0 at TotalMs. RampInMs < 0 = 20% and RampOutMs < 0 = 40% of TotalMs (the defense pulse shape);
 *  RampInMs = 0 is the hard start of the hit rim. */
UNMATCHED_API float RimIntensityAt(double T, double TotalMs, double Peak, double RampInMs, double RampOutMs);

// ---- DE-011 (W-27, 01 F-09): the death dissolve of the v2 figures (tools/art/de011/de011.py).
// M_UM_Figure_v2 v2.3 has a static switch UseDissolve, off in every hero MI: the accepted figures stay Opaque and
// compile the v2.2 graph unchanged. One dissolve MIC per body MI (/Game/UM/Materials/v2/Dissolve/MI_<Key>_<Stage>_
// <Look>_Dissolve) is a child of that MI (textures, knobs and static switches inherited) with UseDissolve on and the
// blend mode overridden to Masked. A dying figure swaps its body slots to it (DE-019) and drives the progress by CPD.
/** Static switch of M_UM_Figure_v2 that compiles the dissolve (default off). */
inline const TCHAR* const DissolveSwitchName = TEXT("UseDissolve");
/** CPD slots read only by the dissolve permutation: progress 0..1 (0 = the whole figure, exactly its MI look; 1 =
 *  every pixel clipped) and style (EDissolveStyle). 0 is neutral in both. */
constexpr int32 DissolveCpdIndex = 13;
constexpr int32 DissolveStyleCpdIndex = 14;
inline const TCHAR* const DissolveParamName = TEXT("CPD_Dissolve");
inline const TCHAR* const DissolveStyleParamName = TEXT("CPD_DissolveStyle");
/** The pedestal (M_UM_BaseMarker, v1, Opaque) has no dissolve: its v1 slot CPD_Fade greys it out with the same
 *  progress, and the caller hides it with the figure at the end. */
constexpr int32 PedestalFadeCpdIndex = 11;
/** 01 F-09: the dissolve takes 500 ms for a hero (Arthur, Medusa) and 400 ms for a sidekick (Merlin, Harpies). */
constexpr float DissolveSecondsHero = 0.5f;
constexpr float DissolveSecondsSidekick = 0.4f;
inline float DissolveSeconds(const FHeroSpec& Spec) { return Spec.bHero ? DissolveSecondsHero : DissolveSecondsSidekick; }
inline float DeathStillSeconds(const FHeroSpec& Spec) {
  return Spec.bHero ? DeathStillSecondsHero : DeathStillSecondsSidekick;
}
/** DE-019: the plan of a v2 figure (F-09). SettleSeconds = the loaded DeathSettle length (0 without the clip),
 *  bDissolveMaterial = the dissolve MIC loaded. */
inline FDeathPlan MakeDeathPlan(const FHeroSpec& Spec, float SettleSeconds, bool bDissolveMaterial) {
  FDeathPlan Plan;
  Plan.SettleSeconds = FMath::Max(0.0f, SettleSeconds);
  Plan.StillSeconds = DeathStillSeconds(Spec);
  Plan.DissolveSeconds = bDissolveMaterial ? DissolveSeconds(Spec) : 0.0f;
  return Plan;
}
/** Dissolve progress 0..1 at T seconds after the fall (0 before the dissolve, 1 once the figure is gone). */
UNMATCHED_API float DissolveProgressAt(const FDeathPlan& Plan, float SecondsSinceFall);

/** Fade = screen-space dither that TSR resolves into a smooth fade: the rollback (-S08DissolveFade), the reduced-motion
 *  style and the Place move. Ash = the figure burns away from the feet up: a warm front (DissolveFrontColor =
 *  accent.warm, M_UM_Figure_v2 v2.5) over team-colour ash, with the NS_FX_AshEmbers of FX-26 - the default death since
 *  ВР-13 (AN-29 / FX-27, VS-6 F3, by delegation). */
enum class EDissolveStyle : uint8 { Fade = 0, Ash = 1 };
/** ВР-13: the rollback of the ash death to the fade of before (ARTLOOK death=legacy(-S08DissolveFade)). */
inline const TCHAR* const DissolveFadeFlagName = TEXT("S08DissolveFade");
/** -S08DissolveAsh: the flag of the A/B candidate before ВР-13, now an empty alias (the bench scripts pass it). */
inline const TCHAR* const DissolveAshFlagName = TEXT("S08DissolveAsh");
/** World-free rule (ВР-13): ash by default; the fade with -S08DissolveFade or under reduced motion. */
constexpr EDissolveStyle DecideDissolveStyle(bool bFadeFlag, bool bReducedMotion) {
  return bFadeFlag || bReducedMotion ? EDissolveStyle::Fade : EDissolveStyle::Ash;
}
/** DecideDissolveStyle with -S08DissolveFade from the command line and S08IconMotion::IsReducedMotion(). */
UNMATCHED_API EDissolveStyle DissolveStyle();
/** The ARTLOOK field: death=ash | death=legacy(-S08DissolveFade) | death=fade(reduced). */
UNMATCHED_API FString DeathLookField();
UNMATCHED_API const TCHAR* DissolveStyleName(EDissolveStyle Style);
/** The material that reads dissolve CPD. Tabletop metal uses its normal team material. */
UNMATCHED_API FString DissolveMaterialPath(const FHeroSpec& Spec, ES08TeamSlot Look);
/** One dissolve frame: CPD_Dissolve = Progress (clamped to 0..1) and CPD_DissolveStyle on Body, CPD_Fade = Progress on
 *  Pedestal. Either component may be null. The body must carry the material from DissolveMaterialPath. */
UNMATCHED_API void SetDissolve(UPrimitiveComponent* Body, UPrimitiveComponent* Pedestal, float Progress,
                               EDissolveStyle Style);

/** DE-019 G-COST bench (render_bench.py *-dissolve-* variants): -Bench -BenchDissolve=<progress 0..1> freezes every
 *  living v2 figure at that dissolve progress (the dissolve MIC, style by DissolveStyle()) - a worst case of six
 *  dissolving figures for the pass cost. Negative = off (no -Bench, no -BenchDissolve, or an unparsable value). */
inline const TCHAR* const BenchDissolveParamName = TEXT("BenchDissolve=");
UNMATCHED_API float BenchDissolveProgress();

// ---- AN-17 (ВР-17): the clip-pose stand -Bench -BenchClipPose=<Clip>@<f1>,<f2>[;<Clip>@...] ----
// Review tooling only (no game-path effect): the bench walks every pose x every -BenchViews view with every living v2
// figure frozen at that pose (SetPosition + SetPlaying(false)), so any frame of any D-11 clip can be sheeted on the
// real maps. A frame is a plain number (frame at ClipFps) or "q<pct>" - a percent of the clip length, resolved per
// hero (the Idle lengths differ; the q25 frame is 15 on Arthur's 2.5 s and 18 on Merlin's 3.0 s).
inline const TCHAR* const BenchClipPoseParamName = TEXT("BenchClipPose=");
/** -BenchClipPoseFighter=<KingArthur|Merlin|Medusa|Harpy|id> (Harpy = the first harpy): the K2 views focus this
 *  fighter, like -BenchMovePoseFighter; without the parameter the bench's own hero. */
inline const TCHAR* const BenchClipPoseFighterParamName = TEXT("BenchClipPoseFighter=");
/** One pose of the parsed list, still unresolved (q resolves against the hero's clip length). */
struct FBenchClipPoseSpec {
  EClip Clip = EClip::None;
  bool bQuarter = false;  // q<pct> (a percent of the clip) instead of a frame number
  int32 Value = 0;        // frame index at ClipFps, or the percent 0..100
};
/** Parses "<Clip>@<f1>,<f2>[;<Clip>@...]": any registered clip name, frames >= 0,
 *  q percents 0..100. False (OutError, Out empty) on any other token - the bench then runs without poses. */
UNMATCHED_API bool ParseBenchClipPoses(const FString& Text, TArray<FBenchClipPoseSpec>& Out, FString& OutError);
/** The pose time (s) of a spec against one figure's clip length: frame / ClipFps, or pct% of the clip. */
UNMATCHED_API double BenchClipPoseSeconds(const FBenchClipPoseSpec& Spec, double ClipSeconds);

// ---- AN-31 (ВР-07, ВР-72): the harpy number on the base ----
/** The harpy's number 1..3: the last digit of the label (GD-030; Р-09 of GD-058), 1 without one - the same digit as
 *  the HUD tag and the audio key (AudioKeyOf). */
UNMATCHED_API int32 HarpyNumber(const FS08BoardFighter& Fighter);
/** Rollback: -S08BaseDigitLegacy - no disc / digit on the harpy base. */
inline const TCHAR* const BaseDigitLegacyFlagName = TEXT("S08BaseDigitLegacy");
/** /Game/UM/Materials/v2/M_UM_BaseDigit - the disc: Unlit, opaque, EyeAdaptationInverse(VectorParameter "Color") on
 *  the emissive (the game-layer rule: the token lands on screen whatever the exposure); base_digit_import.py. */
UNMATCHED_API FString BaseDigitMaterialPath();
/** /Game/UM/Materials/v2/M_UM_BaseDigitText - the digit: Unlit, masked, FontSampleParameter "Font" (its alpha = the
 *  opacity mask), EyeAdaptationInverse(VectorParameter "Color") on the emissive (base_digit_import.py). */
UNMATCHED_API FString BaseDigitTextMaterialPath();
/** /Game/UM/Fonts/F_UM_RobotoBoldCondensed_Offline - the OFFLINE (texture-page, distance-field) font of the digits
 *  0-9, Roboto Bold Condensed (font.card, Apache 2.0) imported by UTrueTypeFontFactory (base_digit_import.py,
 *  ВР-Z1R-03). UTextRenderComponent draws only offline fonts - a runtime-cached one never renders. */
UNMATCHED_API FString BaseDigitFontPath();
/** Roboto Bold Condensed metrics (hhea/OS2, 2048 units per em): the GDI cell (winAscent + winDescent = the offline
 *  font's char height, i.e. the TextRender WorldSize) and the digit height, per em. */
constexpr float RobotoCellPerEm = 2458.0f / 2048.0f;
constexpr float RobotoDigitPerEm = 1477.0f / 2048.0f;
/** ВР-Z1R-03 (по делегированию) geometry of the base digit (the ВР-AN08 one overhung the pedestal, sat under the
 *  talons and gave a ~6 px digit): disc 0.5 x the top-face diameter, its centre 0.48 R from the pedestal centre on
 *  the camera axis turned 60 deg (the front side, clear of the talons), digit em 0.9 x the disc, centred, flat, the
 *  glyph top away from the camera. The turn is signed against the figure's rest offset: +60 = away from it, -60 = the
 *  mirrored side, towards it. ВР-Z1R-03's wing rule chose -60: at +60 the near wing covered > 25 % of the disc in
 *  the K2 crops (A/B C:/tmp/visual/Z-1/ab-turn*, 2026-10-07), at -60 all six digits read on both maps.
 *  ВР-VS8-01 (по делегированию, ВР-Z1R-09): at -60 / 0.48 R the disc reached the pedestal centre and the legs hid the
 *  top of the «2» / «3» («3» read as «5»). Now: disc 0.40 x the top diameter, its centre 0.58 R out, turned -25 deg
 *  (the front edge, clear of the talons), digit em 1.05 x the disc (cap 6.7 uu, ~10 px at K2x1.6); A/B of three
 *  geometries on Sarpedon K2x1.6 (C:/tmp/visual/VS8/A1/ab-c123.png), docs/game-design/evidence/VISUAL/AN-31/.
 *  ВР-VC-02 (VC C1, CLOSEOUT item 5): at K2x2.5 Marmoreal a talon still touched the top left of the «2» - the centre
 *  0.60 R (the disc's outer edge on the rim) and the digit em 0.95 x the disc (cap 6.0 uu, ~9-11 px at K2x1.6); A/B
 *  of three variants on Marmoreal K1 / K2x1.6 / K2x2.5 (C:/tmp/visual/VC/C1/dig-*.png), docs/.../VISUAL/VC/. */
constexpr float BaseDigitDiscOfTopDiameter = 0.40f;
constexpr float BaseDigitCentreOfRadius = 0.60f;
constexpr float BaseDigitSideTurnDeg = -25.0f;
constexpr float BaseDigitEmOfDisc = 0.95f;
constexpr float BaseDigitDiscThicknessUU = 0.4f;  // the disc plate (the engine cylinder scaled flat)
constexpr float BaseDigitDiscLiftUU = 0.1f;       // the plate's bottom above the pedestal top
constexpr float BaseDigitTextLiftUU = 0.3f;       // the text above the plate's top
/** Review A/B only: -S08BaseDigitTurn=<deg> overrides BaseDigitSideTurnDeg (-90..90; negative = the mirrored side of
 *  the wing rule of ВР-Z1R-03, 0 = on the camera axis). */
inline const TCHAR* const BaseDigitTurnParamName = TEXT("S08BaseDigitTurn=");
UNMATCHED_API float BaseDigitTurnDeg();
/** The geometry the placement uses: the constants above. VS-8 review A/B only (ВР-VS8-01): -S08BaseDigitDisc=,
 *  -S08BaseDigitCentre=, -S08BaseDigitEm= override them (the disc kept inside the top: centre <= 1 - disc). */
struct FBaseDigitGeometry {
  float DiscOfTopDiameter = BaseDigitDiscOfTopDiameter;
  float CentreOfRadius = BaseDigitCentreOfRadius;
  float EmOfDisc = BaseDigitEmOfDisc;
  float TurnDeg = BaseDigitSideTurnDeg;
};
UNMATCHED_API FBaseDigitGeometry BaseDigitReviewGeometry();
/** Where the disc and the digit go - world-free (automation-tested). */
struct FBaseDigitPlacement {
  FVector DiscCenter = FVector::ZeroVector;  // world
  FVector DiscScale = FVector::OneVector;    // of the 100 uu engine cylinder
  float DiscDiameterUU = 0.0f;
  FVector TextLocation = FVector::ZeroVector;  // world
  FRotator TextRotation = FRotator::ZeroRotator;  // world: local X (the text normal) = +Z, local Z (glyph up) = away
  float TextWorldSizeUU = 0.0f;               // UTextRenderComponent WorldSize (= the font cell)
  float CapUU = 0.0f;                         // the digit height
  int32 Side = 1;                             // the turn of the place from the camera axis: +1 / -1
};
/** PedestalCenter: the pedestal axis (world XY; Z ignored), TopZ / TopRadiusUU: its top face, CameraPos: the view
 *  camera, RestYawDeg: the figure's rest facing (world yaw). */
UNMATCHED_API FBaseDigitPlacement BaseDigitPlacement(const FVector& PedestalCenter, float TopZ, float TopRadiusUU,
                                                     const FVector& CameraPos, double RestYawDeg,
                                                     const FBaseDigitGeometry& Geometry = FBaseDigitGeometry());

// ---- AN-32 (ВР-16): the heroMaterials Fix group of the map light profile ----
/** Rollback: -S08HeroMatFixLegacy - the light profile's "heroMaterials" block is ignored (the plain hero MIs). */
inline const TCHAR* const HeroMatFixLegacyFlagName = TEXT("S08HeroMatFixLegacy");

}  // namespace S08HeroesV2
