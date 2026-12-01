// ROAD-02: centralized screen router, modal priority evaluator, and lifecycle orchestrator - see UmScreenRouter.h.
#include "UmScreenRouter.h"

#include "UmConfirmDialog.h"
#include "UmHudRoot.h"
#include "UmReconnectOverlay.h"
#include "UmScreenAborted.h"
#include "UmScreenBase.h"
#include "UmScreenBoot.h"
#include "UmScreenGameOver.h"
#include "UmScreenInspect.h"
#include "UmScreenLoading.h"
#include "UmScreenLobby.h"
#include "UmScreenLogin.h"
#include "UmScreenPause.h"
#include "UmScreenRoom.h"
#include "Components/WidgetSwitcher.h"

void UUmScreenRouter::Init(UUmHudRoot* InRoot) {
  Root = InRoot;
  if (!bSlateBlocksLoaded) RefreshSlateBlocks();
}

const TCHAR* UUmScreenRouter::RouteKey(EUmRoute Route) {
  switch (Route) {
    case EUmRoute::Boot: return TEXT("boot");
    case EUmRoute::Login: return TEXT("login");
    case EUmRoute::Lobby: return TEXT("lobby");
    case EUmRoute::Room: return TEXT("room");
    case EUmRoute::Loading: return TEXT("loading");
    default: return TEXT("");
  }
}

const TCHAR* UUmScreenRouter::RouteTraceName(EUmRoute Route) {
  switch (Route) {
    case EUmRoute::Boot: return TEXT("boot");
    case EUmRoute::Login: return TEXT("login");
    case EUmRoute::Lobby: return TEXT("lobby");
    case EUmRoute::Room: return TEXT("room");
    case EUmRoute::Loading: return TEXT("loading");
    default: return TEXT("game");
  }
}

EUmRoute UUmScreenRouter::ParseRoute(const FString& Key) {
  if (Key == TEXT("boot")) return EUmRoute::Boot;
  if (Key == TEXT("login")) return EUmRoute::Login;
  if (Key == TEXT("lobby")) return EUmRoute::Lobby;
  if (Key == TEXT("room")) return EUmRoute::Room;
  if (Key == TEXT("loading")) return EUmRoute::Loading;
  return EUmRoute::Game;
}

const TCHAR* UUmScreenRouter::PriorityName(EUmModalPriority Priority) {
  switch (Priority) {
    case EUmModalPriority::Reconnect: return TEXT("reconnect");
    case EUmModalPriority::GameOverOrAborted: return TEXT("gameover-or-aborted");
    case EUmModalPriority::Confirm: return TEXT("confirm");
    case EUmModalPriority::Pause: return TEXT("pause");
    case EUmModalPriority::Inspect: return TEXT("inspect");
    case EUmModalPriority::RouteScreen: return TEXT("route-screen");
    default: return TEXT("none");
  }
}

void UUmScreenRouter::RefreshSlateBlocks() {
  SlateBlocks = S08ArtLook::SlateHudBlocks();
  bSlateBlocksLoaded = true;
}

void UUmScreenRouter::RegisterGameWidget(UWidget* InGameWidget) { GameWidget = InGameWidget; }

void UUmScreenRouter::RegisterBoot(UUmScreenBoot* Screen) {
  Boot = Screen;
  ApplyCachedCanvasTo(Screen);
}

void UUmScreenRouter::RegisterLogin(UUmScreenLogin* Screen) {
  Login = Screen;
  ApplyCachedCanvasTo(Screen);
}

void UUmScreenRouter::RegisterLobby(UUmScreenLobby* Screen) {
  Lobby = Screen;
  ApplyCachedCanvasTo(Screen);
}

void UUmScreenRouter::RegisterRoom(UUmScreenRoom* Screen) {
  Room = Screen;
  ApplyCachedCanvasTo(Screen);
}

void UUmScreenRouter::RegisterLoading(UUmScreenLoading* Screen) {
  Loading = Screen;
  ApplyCachedCanvasTo(Screen);
}

void UUmScreenRouter::RegisterPause(UUmScreenPause* Modal) {
  Pause = Modal;
  ApplyCachedCanvasTo(Modal);
}

void UUmScreenRouter::RegisterGameInspect(UUmScreenInspect* Modal) {
  GameInspect = Modal;
  ApplyCachedCanvasTo(Modal);
}

void UUmScreenRouter::RegisterRoomInspect(UUmScreenInspect* Modal) {
  RoomInspect = Modal;
  ApplyCachedCanvasTo(Modal);
}

void UUmScreenRouter::RegisterReconnect(UUmReconnectOverlay* Modal) {
  Reconnect = Modal;
  ApplyCachedCanvasTo(Modal);
}

void UUmScreenRouter::RegisterGameOver(UUmScreenGameOver* Modal) {
  GameOver = Modal;
  ApplyCachedCanvasTo(Modal);
}

void UUmScreenRouter::RegisterAborted(UUmScreenAborted* Modal) {
  Aborted = Modal;
  ApplyCachedCanvasTo(Modal);
}

UUmScreenBase* UUmScreenRouter::GetActiveRouteScreen() const {
  switch (CurrentRoute) {
    case EUmRoute::Boot: return Boot.Get();
    case EUmRoute::Login: return Login.Get();
    case EUmRoute::Lobby: return Lobby.Get();
    case EUmRoute::Room: return Room.Get();
    case EUmRoute::Loading: return Loading.Get();
    default: return nullptr;
  }
}

// ------------------------------------------------------------------------------------------------ pure evaluation

EUmRoute UUmScreenRouter::EvaluateRoute(const FUmRouteEvalInput& In) {
  if (In.bBgHidden) return In.CurrentRoute;
  if (In.bDebugPanelForced || In.bEndHoldsRoute) return EUmRoute::Game;

  EUmRoute Want = EUmRoute::Game;
  if (In.Stage == ES08Stage::Boot) {
    Want = (In.bAuto || !In.bBootHoldExpired || !In.bHasLogin) ? EUmRoute::Boot : EUmRoute::Login;
  } else if (In.Stage == ES08Stage::Failed) {
    Want = In.bHasLogin ? EUmRoute::Login : EUmRoute::Game;
  } else if (In.Stage == ES08Stage::Login && !In.bBootPassDone) {
    Want = EUmRoute::Boot;
  } else if (In.bLobbyWanted) {
    Want = EUmRoute::Lobby;
  } else if (In.RoomRoute != EUmRoute::Game) {
    Want = In.RoomRoute;
  }

  switch (Want) {
    case EUmRoute::Boot: return In.bHasBoot ? EUmRoute::Boot : EUmRoute::Game;
    case EUmRoute::Login: return In.bHasLogin ? EUmRoute::Login : EUmRoute::Game;
    case EUmRoute::Lobby: return In.bHasLobby ? EUmRoute::Lobby : EUmRoute::Game;
    case EUmRoute::Room: return In.bHasRoom ? EUmRoute::Room : EUmRoute::Game;
    case EUmRoute::Loading: return In.bHasLoading ? EUmRoute::Loading : EUmRoute::Game;
    default: return EUmRoute::Game;
  }
}

EUmModalPriority UUmScreenRouter::EvaluateTopModal(const FUmModalState& State) {
  // Contract 2.3 strict priority: Reconnect > GameOver/Aborted > Confirm > Pause > Inspect > RouteScreens > None
  if (State.bReconnectShown) return EUmModalPriority::Reconnect;
  if (State.IsTerminalEndActive()) return EUmModalPriority::GameOverOrAborted;
  if (State.bConfirmOpen) return EUmModalPriority::Confirm;
  if (State.bPauseShown) return EUmModalPriority::Pause;
  if (State.bInspectShown) return EUmModalPriority::Inspect;
  if (State.bRouteScreenActive) return EUmModalPriority::RouteScreen;
  return EUmModalPriority::None;
}

EUmModalEscapeTarget UUmScreenRouter::EvaluateEscapeTarget(const FUmModalState& State) {
  if (State.bReconnectShown) {
    if (State.bConfirmOpen && State.ConfirmOwnerUiId == TEXT("UI-SCR-RECONNECT")) {
      return EUmModalEscapeTarget::ReconnectConfirm;
    }
    return EUmModalEscapeTarget::ReconnectSwallow;
  }
  if (State.IsTerminalEndActive()) return EUmModalEscapeTarget::TerminalScreen;
  if (State.bConfirmOpen) return EUmModalEscapeTarget::ConfirmDialog;
  if (State.bPauseShown) return EUmModalEscapeTarget::Pause;
  if (State.bInspectShown) return EUmModalEscapeTarget::Inspect;
  return EUmModalEscapeTarget::None;
}

bool UUmScreenRouter::HasModalInput(const FUmModalState& State) {
  return EvaluateTopModal(State) != EUmModalPriority::None;
}

bool UUmScreenRouter::CanOpenPause(const FUmModalState& State) { return !State.IsEndBlockingLowerModals(); }

bool UUmScreenRouter::ShouldForceClosePause(const FUmModalState& State) {
  return State.bPauseShown && State.IsEndBlockingLowerModals();
}

bool UUmScreenRouter::ShouldForceCloseInspect(const FUmModalState& State) {
  return State.bInspectShown && (State.IsEndBlockingLowerModals() || State.bPauseShown);
}

bool UUmScreenRouter::CanOpenInspect(const FUmModalState& State) {
  return !State.IsEndBlockingLowerModals() && !State.bPauseShown && !State.bConfirmOpen;
}

bool UUmScreenRouter::ShouldDismissConfirm(const FUmModalState& State) {
  if (!State.bConfirmOpen) return false;
  if (State.bReconnectShown) return State.ConfirmOwnerUiId != TEXT("UI-SCR-RECONNECT");
  return State.IsTerminalEndActive();
}

// ------------------------------------------------------------------------------------------------ live state

FUmModalState UUmScreenRouter::QueryModalState(bool bGameOver, bool bResultScreenShown, bool bRoomAborted, bool bPauseOpen,
                                               bool bEndHoldsRoute) const {
  FUmModalState S;
  const UUmReconnectOverlay* Rc = Reconnect.Get();
  S.bReconnectShown = Rc && Rc->IsShown();
  S.bGameOver = bGameOver;
  S.bResultScreenShown = bResultScreenShown;
  S.bRoomAborted = bRoomAborted;
  if (const UUmHudRoot* R = Root.Get()) {
    S.bConfirmOpen = R->IsConfirmOpen();
    S.ConfirmOwnerUiId = R->GetConfirmOwnerUiId();
  }
  S.bPauseShown = bPauseOpen;
  const UUmScreenInspect* GI = GameInspect.Get();
  const UUmScreenInspect* RI = RoomInspect.Get();
  S.bInspectShown = (GI && GI->IsOpen()) || (RI && RI->IsOpen());
  S.bRouteScreenActive = IsRouteCoveringLegacy(bEndHoldsRoute);
  return S;
}

bool UUmScreenRouter::IsAnyOtherModalShown(const UUmScreenBase* Except) const {
  if (const UUmHudRoot* R = Root.Get()) {
    if (const UUmConfirmDialog* Dlg = R->GetConfirmDialog(); Dlg && Dlg != Except && Dlg->IsOpen()) return true;
  }
  for (UUmScreenBase* S : UmScreens::LiveScreens()) {
    if (S && S->IsModal() && S->IsShown() && S != Except) return true;
  }
  return false;
}

bool UUmScreenRouter::EnforceModalPriority(const FUmModalState& State) {
  bool bChanged = false;
  if (ShouldDismissConfirm(State)) {
    if (UUmHudRoot* R = Root.Get()) {
      bChanged |= R->DismissConfirm();
    }
  }
  if (ShouldForceCloseInspect(State)) {
    if (UUmScreenInspect* GI = GameInspect.Get(); GI && GI->IsOpen()) {
      GI->Close(TEXT("modal-priority"));
      bChanged = true;
    }
    if (UUmScreenInspect* RI = RoomInspect.Get(); RI && RI->IsOpen()) {
      RI->Close(TEXT("modal-priority"));
      bChanged = true;
    }
  }
  return bChanged;
}

// ------------------------------------------------------------------------------------------------ transitions & canvas

bool UUmScreenRouter::TransitionToRoute(EUmRoute WantRoute, bool* OutFirstBootShow) {
  if (OutFirstBootShow) *OutFirstBootShow = false;
  if (WantRoute == CurrentRoute) return false;

  UUmScreenBoot* B = Boot.Get();
  UUmScreenLogin* L = Login.Get();
  UUmScreenLobby* Lb = Lobby.Get();
  UUmScreenRoom* Rm = Room.Get();
  UUmScreenLoading* Ld = Loading.Get();

  // Loading hides itself inside TickUmLoading so showcase resources are released deterministically.
  if (B && WantRoute != EUmRoute::Boot) B->PlayHide();
  if (L && WantRoute != EUmRoute::Login) L->PlayHide();
  if (Lb && WantRoute != EUmRoute::Lobby) Lb->PlayHide();
  if (Rm && WantRoute != EUmRoute::Room) Rm->PlayHide();

  UWidget* Active = nullptr;
  switch (WantRoute) {
    case EUmRoute::Boot: Active = B; break;
    case EUmRoute::Login: Active = L; break;
    case EUmRoute::Lobby: Active = Lb; break;
    case EUmRoute::Room: Active = Rm; break;
    case EUmRoute::Loading: Active = Ld; break;
    default: Active = GameWidget.Get(); break;
  }
  if (UUmHudRoot* R = Root.Get(); R && R->Screens && Active) {
    R->Screens->SetActiveWidget(Active);
  }

  switch (WantRoute) {
    case EUmRoute::Boot:
      if (B) {
        B->PlayShow();
        if (!bBootShownOnce) {
          bBootShownOnce = true;
          if (OutFirstBootShow) *OutFirstBootShow = true;
        }
      }
      break;
    case EUmRoute::Login:
      if (L) {
        L->PlayShow();
        L->OnShown();
      }
      break;
    case EUmRoute::Lobby:
      if (Lb) {
        Lb->PlayShow();
        Lb->OnShown();
      }
      break;
    case EUmRoute::Room:
      if (Rm) Rm->PlayShow();
      break;
    case EUmRoute::Loading:
      if (Ld) Ld->PlayShow();
      break;
    default:
      break;
  }
  CurrentRoute = WantRoute;
  return true;
}

void UUmScreenRouter::ApplyCachedCanvasTo(UUmScreenBase* Screen) const {
  if (!bHasCanvas || !Screen) return;
  if (UUmScreenBoot* B = Cast<UUmScreenBoot>(Screen)) {
    B->ApplyCanvas(LastCanvasSu, bLastClassS, LastPxPerSu);
  } else if (UUmScreenLogin* L = Cast<UUmScreenLogin>(Screen)) {
    L->ApplyCanvas(LastCanvasSu, bLastClassS, LastPxPerSu);
  } else if (UUmScreenLobby* Lb = Cast<UUmScreenLobby>(Screen)) {
    Lb->ApplyCanvas(LastCanvasSu, bLastClassS, LastPxPerSu);
  } else if (UUmScreenRoom* Rm = Cast<UUmScreenRoom>(Screen)) {
    Rm->ApplyCanvas(LastCanvasSu, bLastClassS, LastPxPerSu);
  } else if (UUmScreenLoading* Ld = Cast<UUmScreenLoading>(Screen)) {
    Ld->ApplyCanvas(LastCanvasSu, bLastClassS, LastPxPerSu);
  } else if (UUmScreenPause* P = Cast<UUmScreenPause>(Screen)) {
    P->ApplyCanvas(LastCanvasSu, bLastClassS, LastPxPerSu);
  } else if (UUmScreenInspect* I = Cast<UUmScreenInspect>(Screen)) {
    I->ApplyCanvas(LastCanvasSu, bLastClassS, LastPxPerSu);
  } else if (UUmReconnectOverlay* Rc = Cast<UUmReconnectOverlay>(Screen)) {
    Rc->ApplyCanvas(LastCanvasSu, bLastClassS, LastPxPerSu);
  } else if (UUmScreenGameOver* Go = Cast<UUmScreenGameOver>(Screen)) {
    Go->ApplyCanvas(LastCanvasSu, bLastClassS, LastPxPerSu);
  } else if (UUmScreenAborted* Ab = Cast<UUmScreenAborted>(Screen)) {
    Ab->ApplyCanvas(LastCanvasSu, bLastClassS, LastPxPerSu);
  } else {
    Screen->SetCanvas(LastCanvasSu, bLastClassS, LastPxPerSu);
  }
}

void UUmScreenRouter::SyncCanvas(const FVector2D& CanvasSu, bool bClassS, float PxPerSu, bool bForce) {
  if (CanvasSu.X <= 0.0 || CanvasSu.Y <= 0.0) return;
  const float Px = PxPerSu > 0.0f ? PxPerSu : 1.0f;
  if (!bForce && bHasCanvas && LastCanvasSu.Equals(CanvasSu, 0.01) && bLastClassS == bClassS &&
      FMath::IsNearlyEqual(LastPxPerSu, Px, 1e-4f)) {
    return;
  }
  bHasCanvas = true;
  LastCanvasSu = CanvasSu;
  bLastClassS = bClassS;
  LastPxPerSu = Px;

  if (UUmScreenBoot* B = Boot.Get()) B->ApplyCanvas(CanvasSu, bClassS, Px);
  if (UUmScreenLogin* L = Login.Get()) L->ApplyCanvas(CanvasSu, bClassS, Px);
  if (UUmScreenLobby* Lb = Lobby.Get()) Lb->ApplyCanvas(CanvasSu, bClassS, Px);
  if (UUmScreenRoom* Rm = Room.Get()) Rm->ApplyCanvas(CanvasSu, bClassS, Px);
  if (UUmScreenLoading* Ld = Loading.Get()) Ld->ApplyCanvas(CanvasSu, bClassS, Px);
  if (UUmScreenPause* P = Pause.Get()) P->ApplyCanvas(CanvasSu, bClassS, Px);
  if (UUmScreenInspect* GI = GameInspect.Get()) GI->ApplyCanvas(CanvasSu, bClassS, Px);
  if (UUmScreenInspect* RI = RoomInspect.Get()) RI->ApplyCanvas(CanvasSu, bClassS, Px);
  if (UUmReconnectOverlay* Rc = Reconnect.Get()) Rc->ApplyCanvas(CanvasSu, bClassS, Px);
  if (UUmScreenGameOver* Go = GameOver.Get()) Go->ApplyCanvas(CanvasSu, bClassS, Px);
  if (UUmScreenAborted* Ab = Aborted.Get()) Ab->ApplyCanvas(CanvasSu, bClassS, Px);
  if (UUmHudRoot* R = Root.Get()) R->ApplyConfirmCanvas(CanvasSu, bClassS, Px);
}

// ------------------------------------------------------------------------------------------------ lifecycle

void UUmScreenRouter::AddLeaveHook(FName HookId, TFunction<void(const TCHAR* Reason)> Callback) {
  for (auto& Entry : LeaveHooks) {
    if (Entry.Key == HookId) {
      Entry.Value = MoveTemp(Callback);
      return;
    }
  }
  LeaveHooks.Emplace(HookId, MoveTemp(Callback));
}

void UUmScreenRouter::AddNewMatchHook(FName HookId, TFunction<void(const FString& GameId)> Callback) {
  for (auto& Entry : NewMatchHooks) {
    if (Entry.Key == HookId) {
      Entry.Value = MoveTemp(Callback);
      return;
    }
  }
  NewMatchHooks.Emplace(HookId, MoveTemp(Callback));
}

void UUmScreenRouter::ResetOnLeave(const TCHAR* Reason, bool bIncludeReconnect) {
  const TCHAR* SafeReason = Reason ? Reason : TEXT("leave");
  if (UUmScreenInspect* GI = GameInspect.Get(); GI && GI->IsOpen()) GI->Close(SafeReason);
  if (UUmScreenInspect* RI = RoomInspect.Get(); RI && RI->IsOpen()) RI->Close(SafeReason);
  if (UUmHudRoot* R = Root.Get()) {
    const UUmReconnectOverlay* Rc = Reconnect.Get();
    const bool bKeepReconnectConfirm = !bIncludeReconnect && Rc && Rc->IsShown() && R->IsConfirmOpenFor(TEXT("UI-SCR-RECONNECT"));
    if (!bKeepReconnectConfirm) R->DismissConfirm();
  }
  if (UUmScreenRoom* Rm = Room.Get()) Rm->ResetRoomState();
  ActiveMatchGameId.Reset();
  ++LeaveResetCount;
  for (const auto& Entry : LeaveHooks) {
    if (Entry.Value) Entry.Value(SafeReason);
  }
}

void UUmScreenRouter::ResetOnNewMatch(const FString& NewGameId) {
  if (!NewGameId.IsEmpty() && NewGameId == ActiveMatchGameId) return;
  ActiveMatchGameId = NewGameId;
  if (UUmScreenInspect* GI = GameInspect.Get(); GI && GI->IsOpen()) GI->Close(TEXT("new-match"));
  if (UUmScreenInspect* RI = RoomInspect.Get(); RI && RI->IsOpen()) RI->Close(TEXT("new-match"));
  if (UUmHudRoot* R = Root.Get()) {
    if (!R->IsConfirmOpenFor(TEXT("UI-SCR-RECONNECT"))) R->DismissConfirm();
  }
  if (UUmScreenAborted* Ab = Aborted.Get(); Ab && Ab->IsShown()) Ab->PlayHide();
  if (UUmScreenGameOver* Go = GameOver.Get(); Go && Go->IsShown()) Go->SetViewAlphas(0.0f, 0.0f);
  ++NewMatchResetCount;
  for (const auto& Entry : NewMatchHooks) {
    if (Entry.Value) Entry.Value(NewGameId);
  }
}
