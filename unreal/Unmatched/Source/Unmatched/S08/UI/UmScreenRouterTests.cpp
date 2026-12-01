// ROAD-02 automation tests (docs/architecture/2026-12-01-project-audit-remediation-plan.md §2.3, §3.C):
//   Unmatched.S08.Hud.Screens.Router.Priority       Contract 2.3 strict priority ladder (Reconnect > GameOver/Aborted >
//                                                   Confirm > Pause > Inspect > RouteScreens > None) and Escape target routing.
//   Unmatched.S08.Hud.Screens.Router.Route          Pure EvaluateRoute transitions (Boot/Login/Lobby/Room/Loading/Game),
//                                                   EndHoldsRoute, DebugPanelForced, BgHidden, missing-screen fallback.
//   Unmatched.S08.Hud.Screens.Router.SharedConfirm  Single shared UUmConfirmDialog modal host on UUmHudRoot above Screens,
//                                                   Modals, and Reconnect; owner-scoped dismiss, supersede cancel, Escape, canvas.
//   Unmatched.S08.Hud.Screens.Router.Lifecycle      UUmScreenRouter route switching, canvas sync, EnforceModalPriority,
//                                                   ResetOnLeave(), and idempotent ResetOnNewMatch().
// Headless: node tools/s08/run-ue-tests.cjs "Unmatched.S08.Hud.Screens.Router" <abs log>
#if WITH_AUTOMATION_TESTS

#include "Blueprint/WidgetTree.h"
#include "Components/NamedSlot.h"
#include "Components/Overlay.h"
#include "Components/WidgetSwitcher.h"
#include "Engine/Engine.h"
#include "Engine/World.h"
#include "Misc/AutomationTest.h"
#include "UmConfirmDialog.h"
#include "UmGameHud.h"
#include "UmHudRoot.h"
#include "UmReconnectOverlay.h"
#include "UmScreenAborted.h"
#include "UmScreenBoot.h"
#include "UmScreenGameOver.h"
#include "UmScreenInspect.h"
#include "UmScreenLobby.h"
#include "UmScreenLogin.h"
#include "UmScreenRoom.h"
#include "UmScreenRouter.h"

namespace UmScreenRouterTest {
struct FWorld {
  UWorld* World = nullptr;
  explicit FWorld(const TCHAR* Name) {
    World = UWorld::CreateWorld(EWorldType::Game, false, FName(Name));
    if (World) GEngine->CreateNewWorldContext(EWorldType::Game).SetCurrentWorld(World);
  }
  ~FWorld() {
    if (!World) return;
    GEngine->DestroyWorldContext(World);
    World->DestroyWorld(false);
  }
};
}  // namespace UmScreenRouterTest

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FUmScreenRouterPriorityTest, "Unmatched.S08.Hud.Screens.Router.Priority",
                                 EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)
bool FUmScreenRouterPriorityTest::RunTest(const FString&) {
  // 0. Baseline: no modals or route screens active -> Board/Gameplay owns input
  FUmModalState S;
  TestEqual(TEXT("empty state -> None"), UUmScreenRouter::EvaluateTopModal(S), EUmModalPriority::None);
  TestFalse(TEXT("empty state -> HasModalInput false"), UUmScreenRouter::HasModalInput(S));
  TestTrue(TEXT("empty state -> CanOpenPause"), UUmScreenRouter::CanOpenPause(S));
  TestTrue(TEXT("empty state -> CanOpenInspect"), UUmScreenRouter::CanOpenInspect(S));
  TestEqual(TEXT("empty state -> Escape None"), UUmScreenRouter::EvaluateEscapeTarget(S), EUmModalEscapeTarget::None);

  // 1. RouteScreen < Inspect < Pause < Confirm < GameOver/Aborted < Reconnect
  S.bRouteScreenActive = true;
  TestEqual(TEXT("route screen -> RouteScreen"), UUmScreenRouter::EvaluateTopModal(S), EUmModalPriority::RouteScreen);
  TestTrue(TEXT("route screen -> HasModalInput true"), UUmScreenRouter::HasModalInput(S));

  S.bInspectShown = true;
  TestEqual(TEXT("inspect beats route screen"), UUmScreenRouter::EvaluateTopModal(S), EUmModalPriority::Inspect);
  TestFalse(TEXT("inspect not forced closed alone"), UUmScreenRouter::ShouldForceCloseInspect(S));
  TestEqual(TEXT("escape -> Inspect"), UUmScreenRouter::EvaluateEscapeTarget(S), EUmModalEscapeTarget::Inspect);

  S.bPauseShown = true;
  TestEqual(TEXT("pause beats inspect"), UUmScreenRouter::EvaluateTopModal(S), EUmModalPriority::Pause);
  TestTrue(TEXT("pause forces inspect closed"), UUmScreenRouter::ShouldForceCloseInspect(S));
  TestFalse(TEXT("cannot open inspect under pause"), UUmScreenRouter::CanOpenInspect(S));
  TestFalse(TEXT("pause not forced closed alone"), UUmScreenRouter::ShouldForceClosePause(S));
  TestEqual(TEXT("escape -> Pause"), UUmScreenRouter::EvaluateEscapeTarget(S), EUmModalEscapeTarget::Pause);

  S.bConfirmOpen = true;
  S.ConfirmOwnerUiId = TEXT("UI-SCR-PAUSE");
  TestEqual(TEXT("confirm beats pause"), UUmScreenRouter::EvaluateTopModal(S), EUmModalPriority::Confirm);
  TestFalse(TEXT("confirm not dismissed while pause is top"), UUmScreenRouter::ShouldDismissConfirm(S));
  TestEqual(TEXT("escape -> ConfirmDialog"), UUmScreenRouter::EvaluateEscapeTarget(S), EUmModalEscapeTarget::ConfirmDialog);

  S.bGameOver = true;
  TestEqual(TEXT("gameover beats confirm/pause/inspect"), UUmScreenRouter::EvaluateTopModal(S), EUmModalPriority::GameOverOrAborted);
  TestFalse(TEXT("cannot open pause on gameover"), UUmScreenRouter::CanOpenPause(S));
  TestTrue(TEXT("gameover forces pause closed"), UUmScreenRouter::ShouldForceClosePause(S));
  TestTrue(TEXT("gameover forces inspect closed"), UUmScreenRouter::ShouldForceCloseInspect(S));
  TestTrue(TEXT("gameover dismisses pause confirm"), UUmScreenRouter::ShouldDismissConfirm(S));
  TestEqual(TEXT("escape -> TerminalScreen"), UUmScreenRouter::EvaluateEscapeTarget(S), EUmModalEscapeTarget::TerminalScreen);

  // RoomAborted has the same terminal priority
  FUmModalState Aborted;
  Aborted.bRoomAborted = true;
  Aborted.bPauseShown = true;
  Aborted.bConfirmOpen = true;
  Aborted.ConfirmOwnerUiId = TEXT("UI-SCR-PAUSE");
  TestEqual(TEXT("aborted -> GameOverOrAborted"), UUmScreenRouter::EvaluateTopModal(Aborted), EUmModalPriority::GameOverOrAborted);
  TestTrue(TEXT("aborted forces pause closed"), UUmScreenRouter::ShouldForceClosePause(Aborted));
  TestTrue(TEXT("aborted dismisses lower confirm"), UUmScreenRouter::ShouldDismissConfirm(Aborted));

  // Reconnect beats GameOver/Aborted, dismisses non-reconnect Confirm, but keeps UI-SCR-RECONNECT's own Confirm
  S.bReconnectShown = true;
  TestEqual(TEXT("reconnect beats gameover"), UUmScreenRouter::EvaluateTopModal(S), EUmModalPriority::Reconnect);
  TestTrue(TEXT("reconnect dismisses UI-SCR-PAUSE confirm"), UUmScreenRouter::ShouldDismissConfirm(S));
  TestEqual(TEXT("reconnect without own confirm swallows Escape"), UUmScreenRouter::EvaluateEscapeTarget(S),
            EUmModalEscapeTarget::ReconnectSwallow);

  S.ConfirmOwnerUiId = TEXT("UI-SCR-RECONNECT");
  TestFalse(TEXT("reconnect keeps UI-SCR-RECONNECT confirm"), UUmScreenRouter::ShouldDismissConfirm(S));
  TestEqual(TEXT("reconnect with own confirm routes Escape to ReconnectConfirm"), UUmScreenRouter::EvaluateEscapeTarget(S),
            EUmModalEscapeTarget::ReconnectConfirm);
  return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FUmScreenRouterRouteTest, "Unmatched.S08.Hud.Screens.Router.Route",
                                 EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)
bool FUmScreenRouterRouteTest::RunTest(const FString&) {
  // Round-trip route naming
  for (const EUmRoute R : {EUmRoute::Game, EUmRoute::Boot, EUmRoute::Login, EUmRoute::Lobby, EUmRoute::Room, EUmRoute::Loading}) {
    TestEqual(FString::Printf(TEXT("route round-trip %s"), UUmScreenRouter::RouteTraceName(R)),
              UUmScreenRouter::ParseRoute(UUmScreenRouter::RouteKey(R)), R);
  }

  FUmRouteEvalInput In;
  In.bHasBoot = In.bHasLogin = In.bHasLobby = In.bHasRoom = In.bHasLoading = true;

  // Boot hold -> Login
  In.Stage = ES08Stage::Boot;
  In.bBootHoldExpired = false;
  TestEqual(TEXT("boot before hold -> Boot"), UUmScreenRouter::EvaluateRoute(In), EUmRoute::Boot);
  In.bBootHoldExpired = true;
  TestEqual(TEXT("boot after hold -> Login"), UUmScreenRouter::EvaluateRoute(In), EUmRoute::Login);
  In.bAuto = true;
  TestEqual(TEXT("boot under -S08Auto -> Boot"), UUmScreenRouter::EvaluateRoute(In), EUmRoute::Boot);
  In.bAuto = false;

  // Failed -> Login
  In.Stage = ES08Stage::Failed;
  TestEqual(TEXT("failed -> Login"), UUmScreenRouter::EvaluateRoute(In), EUmRoute::Login);

  // Login stage before and after BOOT pass
  In.Stage = ES08Stage::Login;
  In.bBootPassDone = false;
  TestEqual(TEXT("login before boot pass -> Boot"), UUmScreenRouter::EvaluateRoute(In), EUmRoute::Boot);
  In.bBootPassDone = true;
  In.bLobbyWanted = true;
  TestEqual(TEXT("login after boot pass -> Lobby"), UUmScreenRouter::EvaluateRoute(In), EUmRoute::Lobby);

  // Room & Loading
  In.Stage = ES08Stage::Room;
  In.bLobbyWanted = false;
  In.RoomRoute = EUmRoute::Room;
  TestEqual(TEXT("room stage -> Room"), UUmScreenRouter::EvaluateRoute(In), EUmRoute::Room);
  In.Stage = ES08Stage::Started;
  In.RoomRoute = EUmRoute::Loading;
  TestEqual(TEXT("loading route -> Loading"), UUmScreenRouter::EvaluateRoute(In), EUmRoute::Loading);

  // EndHoldsRoute & DebugPanelForced override to Game
  In.bEndHoldsRoute = true;
  TestEqual(TEXT("EndHoldsRoute -> Game"), UUmScreenRouter::EvaluateRoute(In), EUmRoute::Game);
  In.bEndHoldsRoute = false;
  In.bDebugPanelForced = true;
  TestEqual(TEXT("DebugPanelForced -> Game"), UUmScreenRouter::EvaluateRoute(In), EUmRoute::Game);
  In.bDebugPanelForced = false;

  // BgHidden preserves CurrentRoute
  In.bBgHidden = true;
  In.CurrentRoute = EUmRoute::Login;
  TestEqual(TEXT("BgHidden keeps CurrentRoute"), UUmScreenRouter::EvaluateRoute(In), EUmRoute::Login);
  In.bBgHidden = false;

  // Missing screen falls back to Game
  In.bHasLoading = false;
  TestEqual(TEXT("missing loading widget -> Game"), UUmScreenRouter::EvaluateRoute(In), EUmRoute::Game);
  return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FUmScreenRouterSharedConfirmTest, "Unmatched.S08.Hud.Screens.Router.SharedConfirm",
                                 EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)
bool FUmScreenRouterSharedConfirmTest::RunTest(const FString&) {
  UmScreenRouterTest::FWorld W(TEXT("UmRouterSharedConfirm"));
  if (!TestNotNull(TEXT("world"), W.World)) return false;

  UUmHudRoot* Root = CreateWidget<UUmHudRoot>(W.World, UUmHudRoot::StaticClass());
  if (!TestNotNull(TEXT("root"), Root)) return false;
  TestFalse(TEXT("confirm initially closed"), Root->IsConfirmOpen());

  // Apply canvas before EnsureConfirmDialog to verify deferred canvas propagation
  Root->ApplyConfirmCanvas(FVector2D(1920.0, 1080.0), false, 1.0f);

  UUmConfirmDialog* First = Root->EnsureConfirmDialog();
  UUmConfirmDialog* Second = Root->EnsureConfirmDialog();
  if (!TestNotNull(TEXT("shared confirm created"), First)) return false;
  TestTrue(TEXT("EnsureConfirmDialog returns single shared instance"), First == Second);
  FString Missing;
  TestTrue(FString::Printf(TEXT("shared confirm has all parts (%s)"), *Missing), First->HasAllParts(&Missing));

  // Verify Z-order: SharedConfirm is hosted on RootOverlay strictly above Screens, Modals, and Reconnect
  UOverlay* RootOverlay = Root->WidgetTree ? Cast<UOverlay>(Root->WidgetTree->RootWidget) : nullptr;
  if (TestNotNull(TEXT("RootOverlay"), RootOverlay)) {
    const int32 ReconnectIdx = RootOverlay->GetChildIndex(Root->Reconnect.Get());
    const int32 ConfirmIdx = RootOverlay->GetChildIndex(First);
    TestTrue(FString::Printf(TEXT("SharedConfirm (%d) sits above Reconnect (%d) on RootOverlay"), ConfirmIdx, ReconnectIdx),
             ReconnectIdx >= 0 && ConfirmIdx > ReconnectIdx);
  }

  // Open for UI-SCR-ROOM; cross-owner dismiss for UI-SCR-PAUSE must be ignored
  int32 RoomConfirmed = 0, RoomCancelled = 0;
  UUmConfirmDialog::FRequest RoomReq;
  RoomReq.OwnerUiId = TEXT("UI-SCR-ROOM");
  RoomReq.Title = FText::FromString(TEXT("Leave Room?"));
  RoomReq.Message = FText::FromString(TEXT("Leave now?"));
  RoomReq.OnConfirm = [&RoomConfirmed]() { ++RoomConfirmed; };
  RoomReq.OnCancel = [&RoomCancelled]() { ++RoomCancelled; };
  TestTrue(TEXT("OpenConfirm room"), Root->OpenConfirm(MoveTemp(RoomReq)));
  TestTrue(TEXT("IsConfirmOpen true"), Root->IsConfirmOpen());
  TestTrue(TEXT("IsConfirmOpenFor UI-SCR-ROOM"), Root->IsConfirmOpenFor(TEXT("UI-SCR-ROOM")));
  TestFalse(TEXT("IsConfirmOpenFor UI-SCR-PAUSE false"), Root->IsConfirmOpenFor(TEXT("UI-SCR-PAUSE")));
  TestFalse(TEXT("DismissConfirm(UI-SCR-PAUSE) does not close room confirm"), Root->DismissConfirm(TEXT("UI-SCR-PAUSE")));
  TestTrue(TEXT("room confirm still open"), Root->IsConfirmOpenFor(TEXT("UI-SCR-ROOM")));

  // Superseding with UI-SCR-RECONNECT cleanly cancels previous owner once and reopens for new owner
  int32 ReconConfirmed = 0, ReconCancelled = 0;
  UUmConfirmDialog::FRequest ReconReq;
  ReconReq.OwnerUiId = TEXT("UI-SCR-RECONNECT");
  ReconReq.Title = FText::FromString(TEXT("Detach?"));
  ReconReq.Message = FText::FromString(TEXT("Match continues on server."));
  ReconReq.OnConfirm = [&ReconConfirmed]() { ++ReconConfirmed; };
  ReconReq.OnCancel = [&ReconCancelled]() { ++ReconCancelled; };
  TestTrue(TEXT("OpenConfirm reconnect supersedes room"), Root->OpenConfirm(MoveTemp(ReconReq)));
  TestEqual(TEXT("superseded room confirm cancelled once"), RoomCancelled, 1);
  TestEqual(TEXT("superseded room confirm not confirmed"), RoomConfirmed, 0);
  TestTrue(TEXT("owner switched to UI-SCR-RECONNECT"), Root->IsConfirmOpenFor(TEXT("UI-SCR-RECONNECT")));

  // HandleConfirmEscape cancels active owner once and closes dialog
  TestTrue(TEXT("HandleConfirmEscape handled"), Root->HandleConfirmEscape());
  TestEqual(TEXT("reconnect confirm cancelled once"), ReconCancelled, 1);
  TestEqual(TEXT("reconnect confirm not confirmed"), ReconConfirmed, 0);
  TestFalse(TEXT("confirm closed after Escape"), Root->IsConfirmOpen());
  TestFalse(TEXT("second HandleConfirmEscape returns false"), Root->HandleConfirmEscape());
  return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FUmScreenRouterLifecycleTest, "Unmatched.S08.Hud.Screens.Router.Lifecycle",
                                 EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)
bool FUmScreenRouterLifecycleTest::RunTest(const FString&) {
  UmScreenRouterTest::FWorld W(TEXT("UmRouterLifecycle"));
  if (!TestNotNull(TEXT("world"), W.World)) return false;

  UUmHudRoot* Root = CreateWidget<UUmHudRoot>(W.World, UUmHudRoot::StaticClass());
  if (!TestNotNull(TEXT("root"), Root)) return false;
  UUmGameHud* GameHud = Root->EnsureGameHud();
  UUmScreenRouter* Router = Root->EnsureScreenRouter();
  if (!TestNotNull(TEXT("router"), Router) || !TestNotNull(TEXT("game hud"), GameHud)) return false;
  TestTrue(TEXT("EnsureScreenRouter idempotent"), Root->EnsureScreenRouter() == Router);

  UWidget* GameChild = Root->Screens ? Root->Screens->GetActiveWidget() : nullptr;
  Router->RegisterGameWidget(GameChild);

  UUmScreenBoot* Boot = CreateWidget<UUmScreenBoot>(Root, UUmScreenBoot::StaticClass());
  UUmScreenLogin* Login = CreateWidget<UUmScreenLogin>(Root, UUmScreenLogin::StaticClass());
  UUmScreenRoom* Room = CreateWidget<UUmScreenRoom>(Root, UUmScreenRoom::StaticClass());
  UUmScreenInspect* Inspect = CreateWidget<UUmScreenInspect>(Root, UUmScreenInspect::StaticClass());
  UUmReconnectOverlay* Reconnect = CreateWidget<UUmReconnectOverlay>(Root, UUmReconnectOverlay::StaticClass());
  UUmScreenGameOver* GameOver = CreateWidget<UUmScreenGameOver>(Root, UUmScreenGameOver::StaticClass());
  UUmScreenAborted* Aborted = CreateWidget<UUmScreenAborted>(Root, UUmScreenAborted::StaticClass());
  if (!Boot || !Login || !Room || !Inspect || !Reconnect || !GameOver || !Aborted) {
    AddError(TEXT("failed to create test screen widgets"));
    return false;
  }
  Root->Screens->AddChild(Boot);
  Root->Screens->AddChild(Login);
  Root->Screens->AddChild(Room);
  Router->RegisterBoot(Boot);
  Router->RegisterLogin(Login);
  Router->RegisterRoom(Room);
  Router->RegisterGameInspect(Inspect);
  Router->RegisterReconnect(Reconnect);
  Router->RegisterGameOver(GameOver);
  Router->RegisterAborted(Aborted);

  // Route transitions & first-boot logo flag
  bool bFirstBoot = false;
  TestTrue(TEXT("transition Game -> Boot"), Router->TransitionToRoute(EUmRoute::Boot, &bFirstBoot));
  TestTrue(TEXT("first boot show flagged"), bFirstBoot);
  TestEqual(TEXT("active route Boot"), Router->GetCurrentRoute(), EUmRoute::Boot);
  TestTrue(TEXT("Screens active widget is Boot"), Root->Screens->GetActiveWidget() == Boot);
  TestTrue(TEXT("IsRouteCoveringLegacy true on Boot"), Router->IsRouteCoveringLegacy());

  TestTrue(TEXT("transition Boot -> Login"), Router->TransitionToRoute(EUmRoute::Login, &bFirstBoot));
  TestFalse(TEXT("first boot false on Login"), bFirstBoot);
  TestFalse(TEXT("Boot hidden after leaving"), Boot->IsShown());
  TestTrue(TEXT("Login shown"), Login->IsShown());
  TestTrue(TEXT("Screens active widget is Login"), Root->Screens->GetActiveWidget() == Login);

  TestTrue(TEXT("transition Login -> Boot (second time)"), Router->TransitionToRoute(EUmRoute::Boot, &bFirstBoot));
  TestFalse(TEXT("second boot show does not re-trigger first-boot logo"), bFirstBoot);

  TestTrue(TEXT("transition Boot -> Game"), Router->TransitionToRoute(EUmRoute::Game));
  TestTrue(TEXT("Screens restored to GameChild"), Root->Screens->GetActiveWidget() == GameChild);
  TestFalse(TEXT("IsRouteCoveringLegacy false on Game"), Router->IsRouteCoveringLegacy(false));
  TestTrue(TEXT("IsRouteCoveringLegacy true when EndHoldsRoute"), Router->IsRouteCoveringLegacy(true));

  // Canvas distribution
  Router->SyncCanvas(FVector2D(1920.0, 1080.0), false, 1.0f);

  // EnforceModalPriority: Reconnect dismisses lower-owner Confirm and closes Inspect
  FUmInspectModel InspectModel;
  InspectModel.Mode = EUmInspectMode::Own;
  Inspect->Open(InspectModel);
  UUmConfirmDialog::FRequest PauseReq;
  PauseReq.OwnerUiId = TEXT("UI-SCR-PAUSE");
  PauseReq.Title = FText::FromString(TEXT("Leave?"));
  Root->OpenConfirm(MoveTemp(PauseReq));
  Reconnect->PlayShow();

  const FUmModalState ReconState = Router->QueryModalState(false, false, false, false, false);
  TestEqual(TEXT("QueryModalState top is Reconnect"), UUmScreenRouter::EvaluateTopModal(ReconState), EUmModalPriority::Reconnect);
  TestTrue(TEXT("EnforceModalPriority closes Inspect + Pause Confirm"), Router->EnforceModalPriority(ReconState));
  TestFalse(TEXT("Pause confirm dismissed under Reconnect"), Root->IsConfirmOpen());
  TestFalse(TEXT("Inspect closed under Reconnect"), Inspect->IsOpen());

  // Reconnect's own confirm stays open under Reconnect
  UUmConfirmDialog::FRequest ReconReq;
  ReconReq.OwnerUiId = TEXT("UI-SCR-RECONNECT");
  ReconReq.Title = FText::FromString(TEXT("Detach?"));
  Root->OpenConfirm(MoveTemp(ReconReq));
  const FUmModalState ReconWithOwnConfirm = Router->QueryModalState(false, false, false, false, false);
  TestFalse(TEXT("EnforceModalPriority preserves Reconnect's own confirm"), Router->EnforceModalPriority(ReconWithOwnConfirm));
  TestTrue(TEXT("Reconnect confirm still open"), Root->IsConfirmOpenFor(TEXT("UI-SCR-RECONNECT")));
  Reconnect->SetAlphaDirect(0.0f);
  Root->DismissConfirm();

  // ResetOnNewMatch (idempotent per GameId) & ResetOnLeave lifecycle hooks
  int32 LeaveCalls = 0, NewMatchCalls = 0;
  FString LastMatchId;
  Router->AddLeaveHook(FName(TEXT("test")), [&LeaveCalls](const TCHAR*) { ++LeaveCalls; });
  Router->AddNewMatchHook(FName(TEXT("test")), [&NewMatchCalls, &LastMatchId](const FString& Id) {
    ++NewMatchCalls;
    LastMatchId = Id;
  });

  Inspect->Open(InspectModel);
  GameOver->SetViewAlphas(1.0f, 0.0f);
  Aborted->PlayShow();
  Router->ResetOnNewMatch(TEXT("game-1"));
  TestEqual(TEXT("ResetOnNewMatch fired once"), NewMatchCalls, 1);
  TestEqual(TEXT("ActiveMatchGameId == game-1"), Router->GetActiveMatchGameId(), FString(TEXT("game-1")));
  TestEqual(TEXT("LastMatchId == game-1"), LastMatchId, FString(TEXT("game-1")));
  TestFalse(TEXT("Inspect closed on new match"), Inspect->IsOpen());
  TestFalse(TEXT("GameOver hidden on new match"), GameOver->IsShown());
  TestFalse(TEXT("Aborted hidden on new match"), Aborted->IsShown());

  // Duplicate ResetOnNewMatch for same GameId is idempotent
  Router->ResetOnNewMatch(TEXT("game-1"));
  TestEqual(TEXT("duplicate ResetOnNewMatch(game-1) is no-op"), NewMatchCalls, 1);

  // Different GameId triggers fresh reset
  Router->ResetOnNewMatch(TEXT("game-2"));
  TestEqual(TEXT("ResetOnNewMatch(game-2) triggers hook"), NewMatchCalls, 2);
  TestEqual(TEXT("ActiveMatchGameId == game-2"), Router->GetActiveMatchGameId(), FString(TEXT("game-2")));

  // ResetOnLeave closes transient modals, clears ActiveMatchGameId, and fires leave hooks
  Inspect->Open(InspectModel);
  UUmConfirmDialog::FRequest LeaveReq;
  LeaveReq.OwnerUiId = TEXT("UI-SCR-ROOM");
  LeaveReq.Title = FText::FromString(TEXT("Leave Room?"));
  Root->OpenConfirm(MoveTemp(LeaveReq));
  Router->ResetOnLeave(TEXT("test-leave"));
  TestEqual(TEXT("ResetOnLeave fired hook"), LeaveCalls, 1);
  TestEqual(TEXT("LeaveResetCount == 1"), Router->GetLeaveResetCount(), 1);
  TestTrue(TEXT("ActiveMatchGameId cleared on leave"), Router->GetActiveMatchGameId().IsEmpty());
  TestFalse(TEXT("Inspect closed on leave"), Inspect->IsOpen());
  TestFalse(TEXT("Room confirm dismissed on leave"), Root->IsConfirmOpen());
  return true;
}

#endif  // WITH_AUTOMATION_TESTS
