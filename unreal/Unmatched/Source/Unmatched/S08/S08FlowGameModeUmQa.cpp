// Developer / QA Match Lab GameMode adapter (non-Shipping builds only).
// Opens via F9 hotkey in Lobby / Room / In-Match, or -S09QaMenuOpen / -S09QaMenuShot=<path> for visual evidence.
#include "S08FlowGameMode.h"

#include "S08TraceLog.h"
#include "UI/UmHudRoot.h"
#include "UI/UmHudScale.h"
#include "UI/UmScreenQaMenu.h"
#include "Components/Overlay.h"
#include "Components/OverlaySlot.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "InputCoreTypes.h"
#include "Misc/CommandLine.h"
#include "Misc/FileHelper.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "UnrealClient.h"

struct FUmQaRuntime {
  TWeakObjectPtr<UUmScreenQaMenu> Menu;
  bool bOpen = false;
  bool bCapsAsked = false;
  bool bHeroesSynced = false;
  bool bAutoOpenFlag = false;
  bool bAutoOpened = false;
  FString ShotPath;
  bool bShotRequested = false;
  double OpenedAtSec = -1.0;

  // Pending QA config staged when user clicks "Создать QA-матч" from Lobby
  bool bAwaitingCreatedRoom = false;
  FString PendingQaConfigJson;
  FString PendingHostHeroId;
  FString StagedRoomGameId;
};

void AS08FlowGameMode::BuildUmQaMenu() {
#if !UE_BUILD_SHIPPING
  if (!UmQaRt.IsValid()) UmQaRt = MakeShared<FUmQaRuntime>();
  FUmQaRuntime& R = *UmQaRt;
  R.bAutoOpenFlag = FParse::Param(FCommandLine::Get(), TEXT("S09QaMenuOpen"));
  FParse::Value(FCommandLine::Get(), TEXT("S09QaMenuShot="), R.ShotPath);
  if (!R.ShotPath.IsEmpty()) R.bAutoOpenFlag = true;

  if (!UmHudRoot || !UmHudRoot->Modals) return;
  UUmScreenQaMenu* Menu = CreateWidget<UUmScreenQaMenu>(UmHudRoot, UUmScreenQaMenu::StaticClass());
  if (!Menu) return;
  if (UOverlaySlot* O = UmHudRoot->Modals->AddChildToOverlay(Menu)) {
    O->SetHorizontalAlignment(HAlign_Fill);
    O->SetVerticalAlignment(VAlign_Fill);
  }
  Menu->SetVisibility(ESlateVisibility::Collapsed);

  const TWeakObjectPtr<AS08FlowGameMode> WeakThis(this);
  UUmScreenQaMenu::FInput In;
  In.OnClose = [WeakThis]() {
    if (AS08FlowGameMode* Self = WeakThis.Get()) Self->CloseUmQaMenu(TEXT("button"));
  };
  In.OnSound = [WeakThis](FName Bank) {
    if (AS08FlowGameMode* Self = WeakThis.Get()) Self->PlayScreenSound(Bank);
  };
  In.OnHeroChanged = [WeakThis](EUmQaSeatTab Seat, const FString& HeroId) {
    AS08FlowGameMode* Self = WeakThis.Get();
    if (!Self || !Self->Flow.IsValid() || !Self->UmQaRt.IsValid() || HeroId.IsEmpty()) return;
    Self->Flow->FetchCatalogCardsForHero(
        HeroId, [WeakThis, Seat](bool bOk, const TArray<FS08CatalogCardEntry>& Cards) {
          AS08FlowGameMode* Inner = WeakThis.Get();
          if (!Inner || !Inner->UmQaRt.IsValid()) return;
          if (UUmScreenQaMenu* M = Inner->UmQaRt->Menu.Get()) {
            if (bOk) M->SetHeroCatalogCards(Seat, Cards);
          }
        });
  };
  In.OnCreateQaMatch = [WeakThis](const FUmQaMenuModel& Model) {
    AS08FlowGameMode* Self = WeakThis.Get();
    if (!Self || !Self->Flow.IsValid() || !Self->UmQaRt.IsValid()) return;
    const FUmQaBoardOption* Board = Model.SelectedBoard();
    const FString BoardId = Board ? Board->Id : FString(TEXT("c121b47f8d6eb28daccb76d05"));
    Self->UmQaRt->PendingQaConfigJson = UmQaMenu::BuildQaConfigJson(Model);
    Self->UmQaRt->PendingHostHeroId = Model.SelectedHostHero() ? Model.SelectedHostHero()->Id : FString();
    Self->UmQaRt->bAwaitingCreatedRoom = true;
    Self->UmQaRt->StagedRoomGameId.Reset();
    if (UUmScreenQaMenu* M = Self->UmQaRt->Menu.Get()) {
      M->SetStatusLine(FString::Printf(TEXT("Создаём QA-комнату (%s)..."), Board ? *Board->Label : TEXT("Marmoreal")));
    }
    FS08Trace::Write(FString::Printf(TEXT("QA-MENU create room board=%s policy=%s"),
                                     *BoardId, UmQaMenu::PolicyApiString(Model.Policy)));
    Self->Flow->CreateRoom(TEXT("ONE_V_ONE"), BoardId);
  };
  In.OnApplyHandNow = [WeakThis](const FUmQaMenuModel& Model) {
    AS08FlowGameMode* Self = WeakThis.Get();
    if (!Self || !Self->Flow.IsValid() || !Self->UmQaRt.IsValid()) return;
    const FString GameId = Self->Flow->GetRoom().GameId;
    if (GameId.IsEmpty()) return;
    const TArray<FString>& Queue = Model.ActiveQueue();
    if (Queue.IsEmpty()) {
      if (UUmScreenQaMenu* M = Self->UmQaRt->Menu.Get()) {
        M->SetStatusLine(TEXT("Очередь пуста — сначала добавьте карты в руку."));
      }
      return;
    }
    FString TargetUid = Self->Flow->GetUserId();
    if (Model.ActiveSeat == EUmQaSeatTab::Joiner) {
      for (const FS08RoomPlayer& P : Self->Flow->GetRoom().Players) {
        if (P.UserId != TargetUid) {
          TargetUid = P.UserId;
          break;
        }
      }
    }
    TArray<FString> HandCards;
    for (int32 I = 0; I < FMath::Min(5, Queue.Num()); ++I) HandCards.Add(Queue[I]);
    const FString CfgJson = UmQaMenu::BuildQaConfigJson(Model);
    Self->Flow->QaConfigureMatch(GameId, CfgJson, nullptr);
    Self->Flow->QaSetHand(GameId, TargetUid, HandCards, [WeakThis](bool bOk, const FString& Res) {
      AS08FlowGameMode* Inner = WeakThis.Get();
      if (!Inner || !Inner->UmQaRt.IsValid()) return;
      if (UUmScreenQaMenu* M = Inner->UmQaRt->Menu.Get()) {
        M->SetStatusLine(bOk ? TEXT("Рука и очередь добора обновлены на сервере!") : (TEXT("Ошибка QA: ") + Res));
      }
    });
  };
  In.OnExportScenario = [WeakThis](const FUmQaMenuModel& Model) {
    AS08FlowGameMode* Self = WeakThis.Get();
    if (!Self || !Self->UmQaRt.IsValid()) return;
    int32 Count = 0;
    const FString Json = UmQaMenu::BuildOrchestratorExportJson(Model, &Count);
    const FString OutPath = FPaths::ProjectSavedDir() / TEXT("S08") / TEXT("qa-menu-scenario.json");
    const bool bSaved = FFileHelper::SaveStringToFile(Json, *OutPath, FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
    if (UUmScreenQaMenu* M = Self->UmQaRt->Menu.Get()) {
      M->SetStatusLine(bSaved
                           ? FString::Printf(TEXT("Экспортировано %d матчей -> Saved/S08/qa-menu-scenario.json"), Count)
                           : TEXT("Не удалось сохранить qa-menu-scenario.json"));
    }
    FS08Trace::Write(FString::Printf(TEXT("QA-MENU export matches=%d saved=%d path=%s"), Count, bSaved ? 1 : 0, *OutPath));
  };

  Menu->SetInput(HudPress, MoveTemp(In));
  R.Menu = Menu;
#endif
}

bool AS08FlowGameMode::UmQaMenuShown() const {
#if !UE_BUILD_SHIPPING
  return UmQaRt.IsValid() && UmQaRt->bOpen && UmQaRt->Menu.IsValid() && UmQaRt->Menu->IsShown();
#else
  return false;
#endif
}

void AS08FlowGameMode::OpenUmQaMenu(const TCHAR* Why) {
#if !UE_BUILD_SHIPPING
  if (!UmQaRt.IsValid()) BuildUmQaMenu();
  if (!UmQaRt.IsValid() || !UmQaRt->Menu.IsValid()) return;
  FUmQaRuntime& R = *UmQaRt;
  UUmScreenQaMenu* M = R.Menu.Get();
  R.bOpen = true;
  R.OpenedAtSec = FPlatformTime::Seconds();

  const FUmHudScaleState& Scale = UmHudScale::Current();
  if (Scale.CanvasSu.X > 0) {
    M->ApplyCanvas(FVector2D(Scale.CanvasSu.X, Scale.CanvasSu.Y), Scale.bClassS, Scale.PxPerSu());
  }
  if (Flow.IsValid()) {
    M->SetInActiveMatch(Flow->GetStage() == ES08Stage::Started);
    if (!R.bCapsAsked) {
      R.bCapsAsked = true;
      TWeakObjectPtr<AS08FlowGameMode> WeakThis(this);
      Flow->FetchQaCapabilities([WeakThis](bool bEnabled) {
        if (AS08FlowGameMode* Self = WeakThis.Get()) {
          if (Self->UmQaRt.IsValid() && Self->UmQaRt->Menu.IsValid()) {
            Self->UmQaRt->Menu->SetServerQaEnabled(bEnabled);
          }
        }
      });
    }
    const TArray<FS08HeroEntry>& Heroes = Flow->GetHeroes();
    if (Heroes.Num() > 0 && !R.bHeroesSynced) {
      R.bHeroesSynced = true;
      M->SetHeroes(Heroes);
      TWeakObjectPtr<AS08FlowGameMode> WeakThis(this);
      if (const FS08HeroEntry* H = M->GetModel().SelectedHostHero()) {
        Flow->FetchCatalogCardsForHero(H->Id, [WeakThis](bool bOk, const TArray<FS08CatalogCardEntry>& Cards) {
          if (AS08FlowGameMode* Self = WeakThis.Get()) {
            if (bOk && Self->UmQaRt.IsValid() && Self->UmQaRt->Menu.IsValid()) {
              Self->UmQaRt->Menu->SetHeroCatalogCards(EUmQaSeatTab::Host, Cards);
            }
          }
        });
      }
      if (const FS08HeroEntry* J = M->GetModel().SelectedJoinerHero()) {
        Flow->FetchCatalogCardsForHero(J->Id, [WeakThis](bool bOk, const TArray<FS08CatalogCardEntry>& Cards) {
          if (AS08FlowGameMode* Self = WeakThis.Get()) {
            if (bOk && Self->UmQaRt.IsValid() && Self->UmQaRt->Menu.IsValid()) {
              Self->UmQaRt->Menu->SetHeroCatalogCards(EUmQaSeatTab::Joiner, Cards);
            }
          }
        });
      }
    }
  }

  M->PlayShow();
  FS08Trace::Write(FString::Printf(TEXT("QA-MENU open why=%s"), Why ? Why : TEXT("-")));
#endif
}

void AS08FlowGameMode::CloseUmQaMenu(const TCHAR* Why) {
#if !UE_BUILD_SHIPPING
  if (!UmQaRt.IsValid()) return;
  FUmQaRuntime& R = *UmQaRt;
  R.bOpen = false;
  if (UUmScreenQaMenu* M = R.Menu.Get()) {
    M->PlayHide();
  }
  FS08Trace::Write(FString::Printf(TEXT("QA-MENU close why=%s"), Why ? Why : TEXT("-")));
#endif
}

void AS08FlowGameMode::ToggleUmQaMenu(const TCHAR* Why) {
#if !UE_BUILD_SHIPPING
  if (UmQaMenuShown()) CloseUmQaMenu(Why);
  else OpenUmQaMenu(Why);
#endif
}

void AS08FlowGameMode::TickUmQaMenu(const FString& Route) {
#if !UE_BUILD_SHIPPING
  if (!UmQaRt.IsValid()) return;
  FUmQaRuntime& R = *UmQaRt;
  UUmScreenQaMenu* M = R.Menu.Get();
  if (!M) return;

  // Hotkey F9 toggles QA Match Lab (Escape closes when open).
  if (APlayerController* PC = GetWorld() ? GetWorld()->GetFirstPlayerController() : nullptr) {
    if (PC->WasInputKeyJustPressed(EKeys::F9)) {
      ToggleUmQaMenu(TEXT("F9"));
    } else if (R.bOpen && PC->WasInputKeyJustPressed(EKeys::Escape)) {
      CloseUmQaMenu(TEXT("Esc"));
    }
  }

  // Auto-open once Lobby/Heroes are ready when launched with -S09QaMenuOpen / -S09QaMenuShot=<path>.
  if (R.bAutoOpenFlag && !R.bAutoOpened && Flow.IsValid() && Flow->GetHeroes().Num() > 0 &&
      (Route == TEXT("lobby") || Route == TEXT("room") || Flow->GetStage() == ES08Stage::Lobby)) {
    R.bAutoOpened = true;
    OpenUmQaMenu(TEXT("cli-flag"));
  }

  // Sync canvas & heroes if heroes arrived after open.
  if (R.bOpen) {
    const FUmHudScaleState& Scale = UmHudScale::Current();
    if (Scale.CanvasSu.X > 0) {
      M->ApplyCanvas(FVector2D(Scale.CanvasSu.X, Scale.CanvasSu.Y), Scale.bClassS, Scale.PxPerSu());
    }
    if (Flow.IsValid()) {
      M->SetInActiveMatch(Flow->GetStage() == ES08Stage::Started);
      if (!R.bHeroesSynced && Flow->GetHeroes().Num() > 0) {
        OpenUmQaMenu(TEXT("heroes-ready"));
      }
    }
  }

  // Stage pending QA config onto newly created room automatically!
  if (R.bAwaitingCreatedRoom && Flow.IsValid() && Flow->GetStage() == ES08Stage::Room) {
    const FS08RoomState& Room = Flow->GetRoom();
    if (!Room.GameId.IsEmpty() && Room.GameId != R.StagedRoomGameId) {
      R.bAwaitingCreatedRoom = false;
      R.StagedRoomGameId = Room.GameId;
      TWeakObjectPtr<AS08FlowGameMode> WeakThis(this);
      const FString HeroToPick = R.PendingHostHeroId;
      Flow->QaConfigureMatch(Room.GameId, R.PendingQaConfigJson, [WeakThis, HeroToPick](bool bOk, const FString& Res) {
        AS08FlowGameMode* Self = WeakThis.Get();
        if (!Self || !Self->UmQaRt.IsValid()) return;
        if (UUmScreenQaMenu* Menu = Self->UmQaRt->Menu.Get()) {
          Menu->SetStatusLine(bOk ? TEXT("QA-конфиг привязан к комнате! Выбираем героя...") : (TEXT("Ошибка QA: ") + Res));
        }
        if (bOk && Self->Flow.IsValid() && !HeroToPick.IsEmpty()) {
          Self->Flow->SelectHero(HeroToPick);
          Self->CloseUmQaMenu(TEXT("room-staged"));
        }
      });
    }
  }

  // Capture crisp visual evidence PNG when -S09QaMenuShot=<path> is requested.
  if (!R.ShotPath.IsEmpty() && R.bOpen && !R.bShotRequested && M->GetAlpha() >= 1.0f &&
      M->GetModel().HostCatalogCards.Num() > 0 && (FPlatformTime::Seconds() - R.OpenedAtSec) >= 0.8) {
    R.bShotRequested = true;
    TakeEvidenceShot(R.ShotPath);
    FS08Trace::Write(FString::Printf(TEXT("QA-MENU shot requested path=%s"), *R.ShotPath));
  }
#endif
}
