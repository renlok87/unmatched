// ROAD-02 (docs/architecture/2026-12-01-project-audit-remediation-plan.md §2.3, §3.C): centralized screen router,
// modal priority evaluator, canvas distributor, and leave/new-match lifecycle orchestrator owned by UUmHudRoot.
//
//   route      evaluates and switches the active child of UUmHudRoot::Screens (Boot / Login / Lobby / Room / Loading /
//              Game) from a pure FUmRouteEvalInput without coupling AS08FlowGameMode.h to individual screen runtimes.
//   priority   enforces the Contract 2.3 modal stack order from highest to lowest:
//                Reconnect > GameOver/Aborted > Confirm > Pause > Inspect > RouteScreen > Board/Gameplay (None).
//              Lower-priority modals (Pause, Inspect, lower-owner Confirm) are blocked or auto-dismissed whenever a
//              higher-priority modal becomes active.
//   lifecycle  ResetOnLeave() and ResetOnNewMatch() coordinate cleanup across all registered screens, modals, the
//              shared UUmConfirmDialog host on UUmHudRoot, and per-feature hooks registered by S08FlowGameModeUm*.cpp.
#pragma once

#include "CoreMinimal.h"
#include "UObject/Object.h"
#include "../S08ArtLook.h"
#include "../S08FlowController.h"
#include "UmScreenRouter.generated.h"

class UWidget;
class UUmHudRoot;
class UUmReconnectOverlay;
class UUmScreenAborted;
class UUmScreenBase;
class UUmScreenBoot;
class UUmScreenGameOver;
class UUmScreenInspect;
class UUmScreenLoading;
class UUmScreenLobby;
class UUmScreenLogin;
class UUmScreenPause;
class UUmScreenRoom;

/** Active route screen hosted inside UUmHudRoot::Screens (Game = the GAME HUD screen). */
enum class EUmRoute : uint8 {
  Game = 0,
  Boot,
  Login,
  Lobby,
  Room,
  Loading,
};

/** Contract 2.3 modal priority hierarchy (strictly ordered: Reconnect > GameOver/Aborted > Confirm > Pause > Inspect > RouteScreen > None). */
enum class EUmModalPriority : uint8 {
  None = 0,
  RouteScreen,
  Inspect,
  Pause,
  Confirm,
  GameOverOrAborted,
  Reconnect,
};

/** Which layer owns the Escape key under the current FUmModalState. */
enum class EUmModalEscapeTarget : uint8 {
  None = 0,
  ReconnectConfirm,
  ReconnectSwallow,
  TerminalScreen,
  ConfirmDialog,
  Pause,
  Inspect,
};

/** Pure inputs to UUmScreenRouter::EvaluateRoute (unit-testable without a world or widgets). */
struct FUmRouteEvalInput {
  ES08Stage Stage = ES08Stage::Boot;
  bool bDebugPanelForced = false;
  bool bAuto = false;
  bool bBootPassDone = false;
  bool bBootHoldExpired = false;
  bool bEndHoldsRoute = false;
  bool bLobbyWanted = false;
  EUmRoute RoomRoute = EUmRoute::Game;
  bool bHasBoot = false;
  bool bHasLogin = false;
  bool bHasLobby = false;
  bool bHasRoom = false;
  bool bHasLoading = false;
  bool bBgHidden = false;
  EUmRoute CurrentRoute = EUmRoute::Game;
};

/** Snapshot of active modal/screen flags used by pure Contract 2.3 priority evaluation. */
struct FUmModalState {
  bool bReconnectShown = false;
  bool bGameOver = false;
  bool bResultScreenShown = false;
  bool bRoomAborted = false;
  bool bConfirmOpen = false;
  FString ConfirmOwnerUiId;
  bool bPauseShown = false;
  bool bInspectShown = false;
  bool bRouteScreenActive = false;

  bool IsTerminalEndActive() const { return bGameOver || bResultScreenShown || bRoomAborted; }
  bool IsEndBlockingLowerModals() const { return bReconnectShown || IsTerminalEndActive(); }
};

UCLASS()
class UNMATCHED_API UUmScreenRouter : public UObject {
  GENERATED_BODY()

 public:
  void Init(UUmHudRoot* InRoot);
  UUmHudRoot* GetRoot() const { return Root.Get(); }

  // ---- Route naming helpers ----
  static const TCHAR* RouteKey(EUmRoute Route);
  static const TCHAR* RouteTraceName(EUmRoute Route);
  static EUmRoute ParseRoute(const FString& Key);
  static const TCHAR* PriorityName(EUmModalPriority Priority);

  // ---- Legacy Slate HUD rollback state (single source of truth across Um* screens) ----
  void RefreshSlateBlocks();
  const S08ArtLook::FS08SlateHudBlocks& GetSlateBlocks() const { return SlateBlocks; }
  bool IsLegacySlate(FName Key) const { return SlateBlocks.IsSlate(Key); }
  bool UseUmgRoot() const { return SlateBlocks.UmgRoot(); }

  // ---- Screen & modal registration ----
  void RegisterGameWidget(UWidget* InGameWidget);
  void RegisterBoot(UUmScreenBoot* Screen);
  void RegisterLogin(UUmScreenLogin* Screen);
  void RegisterLobby(UUmScreenLobby* Screen);
  void RegisterRoom(UUmScreenRoom* Screen);
  void RegisterLoading(UUmScreenLoading* Screen);
  void RegisterPause(UUmScreenPause* Modal);
  void RegisterGameInspect(UUmScreenInspect* Modal);
  void RegisterRoomInspect(UUmScreenInspect* Modal);
  void RegisterReconnect(UUmReconnectOverlay* Modal);
  void RegisterGameOver(UUmScreenGameOver* Modal);
  void RegisterAborted(UUmScreenAborted* Modal);

  UWidget* GetGameWidget() const { return GameWidget.Get(); }
  UUmScreenBoot* GetBoot() const { return Boot.Get(); }
  UUmScreenLogin* GetLogin() const { return Login.Get(); }
  UUmScreenLobby* GetLobby() const { return Lobby.Get(); }
  UUmScreenRoom* GetRoom() const { return Room.Get(); }
  UUmScreenLoading* GetLoading() const { return Loading.Get(); }
  UUmScreenPause* GetPause() const { return Pause.Get(); }
  UUmScreenInspect* GetGameInspect() const { return GameInspect.Get(); }
  UUmScreenInspect* GetRoomInspect() const { return RoomInspect.Get(); }
  UUmReconnectOverlay* GetReconnect() const { return Reconnect.Get(); }
  UUmScreenGameOver* GetGameOver() const { return GameOver.Get(); }
  UUmScreenAborted* GetAborted() const { return Aborted.Get(); }

  EUmRoute GetCurrentRoute() const { return CurrentRoute; }
  FString GetCurrentRouteKey() const { return FString(RouteKey(CurrentRoute)); }
  UUmScreenBase* GetActiveRouteScreen() const;
  bool IsRouteCoveringLegacy(bool bEndHoldsRoute = false) const { return CurrentRoute != EUmRoute::Game || bEndHoldsRoute; }

  // ---- Pure Contract 2.3 evaluation (world-free & unit-testable) ----
  static EUmRoute EvaluateRoute(const FUmRouteEvalInput& In);
  static EUmModalPriority EvaluateTopModal(const FUmModalState& State);
  static EUmModalEscapeTarget EvaluateEscapeTarget(const FUmModalState& State);
  static bool HasModalInput(const FUmModalState& State);
  static bool CanOpenPause(const FUmModalState& State);
  static bool ShouldForceClosePause(const FUmModalState& State);
  static bool ShouldForceCloseInspect(const FUmModalState& State);
  static bool CanOpenInspect(const FUmModalState& State);
  static bool ShouldDismissConfirm(const FUmModalState& State);

  // ---- Live modal state query & enforcement ----
  FUmModalState QueryModalState(bool bGameOver, bool bResultScreenShown, bool bRoomAborted, bool bPauseOpen,
                                bool bEndHoldsRoute = false) const;
  bool IsAnyOtherModalShown(const UUmScreenBase* Except = nullptr) const;
  /** Dismisses lower-priority Confirm / Inspect modals superseded by State; returns true if anything closed. */
  bool EnforceModalPriority(const FUmModalState& State);

  // ---- Route transition & centralized canvas distribution ----
  /** Switches UUmHudRoot::Screens to WantRoute, hiding previous route screens and showing the target.
   *  Returns true when the route changed; sets OutFirstBootShow when Boot shows for the first time. */
  bool TransitionToRoute(EUmRoute WantRoute, bool* OutFirstBootShow = nullptr);
  /** Deduplicated canvas propagation to all registered route screens, modals, and the shared ConfirmDialog host. */
  void SyncCanvas(const FVector2D& CanvasSu, bool bClassS, float PxPerSu, bool bForce = false);

  // ---- Lifecycle orchestration (ResetOnLeave / ResetOnNewMatch) ----
  void AddLeaveHook(FName HookId, TFunction<void(const TCHAR* Reason)> Callback);
  void AddNewMatchHook(FName HookId, TFunction<void(const FString& GameId)> Callback);
  /** Closes transient modals (Inspect, lower-priority Confirm), clears ActiveMatchGameId, and runs leave hooks. */
  void ResetOnLeave(const TCHAR* Reason = TEXT("leave"), bool bIncludeReconnect = false);
  /** Idempotent per non-empty NewGameId: closes stale modals/end screens from a previous match and runs new-match hooks. */
  void ResetOnNewMatch(const FString& NewGameId = FString());

  const FString& GetActiveMatchGameId() const { return ActiveMatchGameId; }
  int32 GetLeaveResetCount() const { return LeaveResetCount; }
  int32 GetNewMatchResetCount() const { return NewMatchResetCount; }

 private:
  void ApplyCachedCanvasTo(UUmScreenBase* Screen) const;

  TWeakObjectPtr<UUmHudRoot> Root;
  S08ArtLook::FS08SlateHudBlocks SlateBlocks;
  bool bSlateBlocksLoaded = false;

  TWeakObjectPtr<UWidget> GameWidget;
  TWeakObjectPtr<UUmScreenBoot> Boot;
  TWeakObjectPtr<UUmScreenLogin> Login;
  TWeakObjectPtr<UUmScreenLobby> Lobby;
  TWeakObjectPtr<UUmScreenRoom> Room;
  TWeakObjectPtr<UUmScreenLoading> Loading;
  TWeakObjectPtr<UUmScreenPause> Pause;
  TWeakObjectPtr<UUmScreenInspect> GameInspect;
  TWeakObjectPtr<UUmScreenInspect> RoomInspect;
  TWeakObjectPtr<UUmReconnectOverlay> Reconnect;
  TWeakObjectPtr<UUmScreenGameOver> GameOver;
  TWeakObjectPtr<UUmScreenAborted> Aborted;

  EUmRoute CurrentRoute = EUmRoute::Game;
  bool bBootShownOnce = false;

  bool bHasCanvas = false;
  FVector2D LastCanvasSu = FVector2D(-1.0, -1.0);
  bool bLastClassS = false;
  float LastPxPerSu = -1.0f;

  FString ActiveMatchGameId;
  int32 LeaveResetCount = 0;
  int32 NewMatchResetCount = 0;

  TArray<TPair<FName, TFunction<void(const TCHAR*)>>> LeaveHooks;
  TArray<TPair<FName, TFunction<void(const FString&)>>> NewMatchHooks;
};
