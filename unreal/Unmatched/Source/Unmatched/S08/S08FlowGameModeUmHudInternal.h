// Shared private runtime state and inline helpers across the S08FlowGameModeUmHud*.cpp translation units.
// Not part of the public game-mode header; every S08FlowGameModeUmHud*.cpp includes "S08FlowGameMode.h" first, then
// this header.
#pragma once

#include "CoreMinimal.h"
#include "Layout/Margin.h"
#include "S08ArtHud.h"
#include "S08ArtLook.h"
#include "S08BoardModel.h"
#include "UI/UmCursor.h"
#include "UI/UmHudCombatBlocks.h"
#include "UI/UmHudDeckBlocks.h"
#include "UI/UmHudFeedBlocks.h"
#include "UI/UmHudLayout.h"
#include "UI/UmHudPanels.h"
#include "UI/UmHudPerf.h"
#include "UI/UmScreenInspect.h"
#include "UI/UmTopStrip.h"

class UUmHudActions;
class UUmHudHand;
class UUmHudPending;
class UUmHudSourceSlot;
class UUmZoneBadges;

/** Per-run state of the UMG HUD root (owned by the game mode through a shared pointer). */
struct FUmHudRuntime {
  S08ArtLook::FS08SlateHudBlocks Blocks;
  FUmHudLayout Layout;
  bool bLayout = false;
  FString Source;
  FDelegateHandle ScaleHandle;
  // the K1 camera of SetupCameraForBoard (FIELD is the overview's, not the zoomed view's)
  bool bCamera = false;
  FVector CamLoc = FVector::ZeroVector;
  FRotator CamRot = FRotator::ZeroRotator;
  float CamFov = 35.0f;
  FBox2D FieldPx = FBox2D(ForceInit);
  /** The GAME screen's origin in the viewport (su): the constrained camera rectangle's corner (pillarbox / letterbox);
   *  every viewport px -> HUD su conversion subtracts it (S08UmHudInternal::PxToSu). */
  FVector2D OriginSu = FVector2D::ZeroVector;
  /** The bars around the constrained camera rectangle (su; left = OriginSu.X, top = OriginSu.Y): the inset of the GAME
   *  screen and of the legacy Slate HUD canvas. */
  FMargin InsetSu;
  FString LastLayoutLine;
  // VS-4 HB-39...HB-41: the log, the toast stack, the subtitle (UI/UmHudFeedBlocks.h); the K1 rects of the board spaces
  // (the toasts' obstacles, recomputed with the layout); the turn of each applied seq (the log's «Х{n}»: seq -> turn
  // count, turn player); the reconnect watch of «Позиции обновлены»; the EN text of the last keyed toast (the Slate
  // line keeps only the non-keyed ones under -S09Markers); the pending toast's last rect
  FUmFeedBlocks Feed;
  TArray<FBox2D> SpaceRectsSu;
  struct FSeqTurn {
    int32 Seq = 0;
    int32 Turn = 0;
    FString Player;
  };
  TArray<FSeqTurn> SeqTurns;
  FString FeedGameId;       // the match the log and SeqTurns belong to (a new game id clears both)
  FString InspectSeenHead;  // the own pending head the inspector already gave way to (2026-10-15)
  bool bStreamSeenReady = false;
  bool bReconnecting = false;
  int32 ReconnectSeq = 0;
  FString KeyedToastEn;
  FBox2D PendingToastRect = FBox2D(ForceInit);
  // the SD-26 lowering cap of the hand (traced on a change)
  float HandCapSu = -1.0f;
  // VS-2 HB-12: the board half of the software cursor (UmCursor.h)
  FUmBoardCursor BoardCursor;
  // VS-2 HB-14...HB-16: TOP + CONN, STATUS, the banner
  FUmTopStrip TopStrip;
  // VS-2 HB-18...HB-21: PANEL-LOC, PANEL-OPP, OPP-HAND
  FUmPanels Panels;
  // VS-2 exit frames (-S08ExitShots): -1 not read yet / 0 off / 1 on; turn start (Elapsed) of the first non-initial own
  // and opponent turn (-1 none yet); the frames taken (bits own 0.5, own 3.0, opp 0.5, opp 3.0)
  int32 ExitShots = -1;
  float ExitOwnAt = -1.0f;
  float ExitOppAt = -1.0f;
  uint32 ExitTaken = 0;
  // ВР-VS2-72 / -73: the Slate side panel collapsed here; the command panel's shift under TOP (su, traced on a change)
  bool bSideCollapsed = false;
  float CommandShiftSu = 0.0f;
  // ВР-VS2-77: the ids whose SHOT line waits for the late block of the current shot
  TSet<FString> LateIds;
  // VS-3 HB-24 / HB-25: the UMG hand (owned by the GAME screen's widget tree), the own hero slug last seen, the lift of
  // the Slate hand panel over the UMG hand caption (su)
  TWeakObjectPtr<UUmHudHand> Hand;
  FString HandHeroSlug;
  float SlateHandLiftSu = 0.0f;
  // VS-3 HB-27 / HB-28: DECKS and the deck panel (UI/UmHudDeckBlocks.h), the side panel's shift left of the panel
  FUmDeckBlocks DeckBlocks;
  float SideShiftSu = 0.0f;
  // VS-3 HB-30...HB-33: the combat blocks; the defense window deadline anchored on the snapshot's server time (HB-31)
  FUmCombatBlocks Combat;
  FString TimerKey;
  // VS-3 SC-01: -S08ScreenShots (-1 not read yet / 0 off / 1 on) and the UI-SCR-* id-state keys already framed
  int32 ScreenShots = -1;
  TSet<FString> ScreenShotKeys;
  // VS-3 exit frames (-S08ExitShots, sets A and C): the hover of the own exit turn; the held conditions (leaf -> since
  // when true, Elapsed) and the frames taken; the auto attack / defense holds for their frames
  float ExitHoverAt = -1.0f;
  FString ExitHoverPath;
  bool bExitHoverDone = false;
  float HoverTurnAt = -1.0f;  // the own turn the hover is tried in (-1 none), its delay after the turn start
  float HoverDelay = 3.4f;
  TMap<FString, float> ExitSince;
  TSet<FString> ExitDone;
  float ExitAttackHoldAt = -1.0f;
  float ExitAttackAskedAt = -1.0f;
  FString ExitAttackPath;
  bool bExitAttackDone = false;
  float ExitDefenseHoldAt = -1.0f;
  float ExitDefenseSince = -1.0f;
  float ExitDefenseAskedAt = -1.0f;
  FString ExitDefensePath;
  bool bExitDefenseDone = false;
  // VS-4 exit frames (HB-49): the pending head collapsed (0 idle, 1 collapsed, 2 framed, 3 expanded, 4 done); the cursor
  // steps over a hand card and a button (0 wait, 1 over the card, 2 card framed, 3 over the button, 4 button framed,
  // 5 done) on the own turn after the hover frame, through Slate's faux cursor (never the OS pointer)
  int32 ExitPendingStep = 0;
  float ExitPendingAt = -1.0f;
  FString ExitPendingPath;
  int32 ExitCursorStep = 0;
  float ExitCursorAt = -1.0f;
  float ExitCursorTurnAt = -1.0f;
  FString ExitCursorPath;
  bool bExitCursorFaux = false;
  // VS-3 HUD budget (-S08HudPerf, HUD-RULES П8): -1 not read / 0 off / 1 measuring / 2 finished
  int32 Perf = -1;
  float PerfStartAt = -1.0f;
  bool bPerfShown = true;
  FUmHudPerfMeter PerfMeter;
  double TimerDeadlineSec = 0.0;
  float TimerWindowSec = 30.0f;
  float BannerShiftSu = 0.0f;
  // VS-4 HB-35 / HB-37: the choice and the source card; the per-frame refresh key of the choice; the title of the open
  // own head (STATUS «Сделайте выбор: {card}»); the slot's card revision and where it flies from; the command panel's
  // shift right of the slot
  TWeakObjectPtr<UUmHudPending> Pending;
  TWeakObjectPtr<UUmHudSourceSlot> Slot;
  FString PendingTickKey;
  FString PendingHeadId;
  FString PendingTitle;
  uint32 SlotRevision = 0;
  FVector2D SlotFlyFrom = FVector2D::ZeroVector;
  float CommandShiftXSu = 0.0f;
  // VS-4 HB-43: ACTIONS, its per-frame refresh key; UI-ACC-017 (-1 not traced yet / 0 / 1) and the mode last traced
  TWeakObjectPtr<UUmHudActions> Actions;
  FString ActionsTickKey;
  int32 KeyHintsShown = -1;
  FString KeyHintsMode;
  // VS-4 FX-38: the zone icons at the hovered space (a viewport widget of the board layer), the last pick
  TWeakObjectPtr<UUmZoneBadges> Zones;
  FVector2D ZoneMouse = FVector2D(-1.0, -1.0);
  uint64 ZonePickFrame = 0;
  FIntPoint ZoneCell = FIntPoint(-1, -1);
  // VS-4 V4 (H13) SC-21...SC-23 / CP-22: INSPECT in the root's Modals; the key of what it shows, the deck grid side, the
  // source of the next open; CP-21: the CUE-006 show of the last flashed seq (G-CUE) and its done time (game clock)
  TWeakObjectPtr<UUmScreenInspect> Inspect;
  FString InspectKey;
  bool bInspectDeck = false;
  bool bInspectDeckOwn = true;
  TOptional<EUmInspectSource> InspectSourceNext;
  int32 FlashSeq = INDEX_NONE;
  int64 FlashStartMs = -1;
  int64 FlashDoneMs = -1;
  // VS-4 V4 evidence (-S08InspectShots): -1 not read / 0 off / 1 on; the own turn it starts at, the next step; the HB-47
  // skeleton frame (the deck panel opened while the lists load)
  int32 InspectShots = -1;
  float InspectTurnAt = -1.0f;
  int32 InspectShotStep = 0;
  float SkeletonOpenAt = -1.0f;
  float SkeletonAfter = 0.8f;
  float SkeletonFirstAt = -1.0f;
  float SkeletonDoneAt = -1.0f;
  bool bSkeletonShotDone = false;
};

namespace S08UmHudInternal {
inline FBox2D PxToSu(const FS08ScreenRect& R, float PxPerSu) {
  const float S = PxPerSu > 0.0f ? PxPerSu : 1.0f;
  return FBox2D(FVector2D(R.X0 / S, R.Y0 / S), FVector2D(R.X1 / S, R.Y1 / S));
}

/** The hero slug of a player's hero fighter (the back of his deck, the scan key of his cards); '' when unknown. */
inline FString DeckHeroSlug(const TArray<FS08BoardFighter>& InFighters, const FString& PlayerId) {
  FString Slug;
  for (const FS08BoardFighter& F : InFighters) {
    if (F.OwnerId != PlayerId || F.HeroSlug.IsEmpty()) continue;
    Slug = F.HeroSlug;
    if (F.bIsHero) break;
  }
  return Slug;
}
}  // namespace S08UmHudInternal
