// VS-2 HB-06: the root of the UMG HUD - see UmHudRoot.h.
#include "UmHudRoot.h"

#include "UmCursor.h"
#include "UmGameHud.h"
#include "UmHudScale.h"
#include "UmScreenRouter.h"
#include "../S08IconMotion.h"
#include "Engine/GameViewportClient.h"
#include "Blueprint/WidgetTree.h"
#include "Components/InvalidationBox.h"
#include "Components/NamedSlot.h"
#include "Components/Overlay.h"
#include "Components/OverlaySlot.h"
#include "Components/WidgetSwitcher.h"
#include "Components/WidgetSwitcherSlot.h"
#include "Engine/World.h"
#include "Misc/CommandLine.h"
#include "Misc/PackageName.h"
#include "Misc/Parse.h"

const TCHAR* const UUmHudRoot::WidgetBlueprintPath = TEXT("/Game/S08/UI/Root/WBP_UmHudRoot");

namespace {
template <typename T>
T* UmRootMake(UWidgetTree& Tree, const TCHAR* Name) {
  return Tree.ConstructWidget<T>(T::StaticClass(), FName(Name));
}

template <typename T>
T* UmRootFind(UWidgetTree* Tree, const TCHAR* Name) {
  return Tree ? Cast<T>(Tree->FindWidget(FName(Name))) : nullptr;
}

void UmRootFill(UWidget* Child) {
  if (UOverlaySlot* Slot = Cast<UOverlaySlot>(Child->Slot)) {
    Slot->SetHorizontalAlignment(HAlign_Fill);
    Slot->SetVerticalAlignment(VAlign_Fill);
  }
}
}  // namespace

bool UUmHudRoot::BuildDefaultTree(UWidgetTree& Tree, FS08AttachWidget Attach, FString* OutError) {
  auto Fail = [OutError](const TCHAR* What) {
    if (OutError) *OutError = FString::Printf(TEXT("attach failed: %s"), What);
    return false;
  };
  UOverlay* Root = UmRootMake<UOverlay>(Tree, TEXT("RootOverlay"));
  Root->SetVisibility(ESlateVisibility::SelfHitTestInvisible);
  if (!Attach(Root, nullptr)) return Fail(TEXT("RootOverlay"));
  // 04 §1: scene -> HUD of the match (Screens: GAME) -> screen veil -> modal -> reconnect overlay (cursor: HB-12)
  UWidgetSwitcher* ScreensWidget = UmRootMake<UWidgetSwitcher>(Tree, TEXT("Screens"));
  ScreensWidget->SetVisibility(ESlateVisibility::SelfHitTestInvisible);
  if (!Attach(ScreensWidget, Root)) return Fail(TEXT("Screens"));
  UmRootFill(ScreensWidget);
  UOverlay* ModalsWidget = UmRootMake<UOverlay>(Tree, TEXT("Modals"));
  ModalsWidget->SetVisibility(ESlateVisibility::SelfHitTestInvisible);
  if (!Attach(ModalsWidget, Root)) return Fail(TEXT("Modals"));
  UmRootFill(ModalsWidget);
  UNamedSlot* ReconnectWidget = UmRootMake<UNamedSlot>(Tree, TEXT("Reconnect"));
  ReconnectWidget->SetVisibility(ESlateVisibility::SelfHitTestInvisible);
  if (!Attach(ReconnectWidget, Root)) return Fail(TEXT("Reconnect"));
  UmRootFill(ReconnectWidget);
  return true;
}

bool UUmHudRoot::Initialize() {
  const bool bFirst = Super::Initialize();
  if (bFirst && WidgetTree && !WidgetTree->RootWidget) {
    FString Error;
    UWidgetTree* Tree = WidgetTree;
    bCodeDefaultTree = BuildDefaultTree(*Tree, [Tree](UWidget* Child, UPanelWidget* Parent) {
      if (!Parent) {
        Tree->RootWidget = Child;
        return true;
      }
      return Parent->AddChild(Child) != nullptr;
    }, &Error);
    if (!bCodeDefaultTree) UE_LOG(LogTemp, Error, TEXT("UMHUD root default tree: %s"), *Error);
    Screens = UmRootFind<UWidgetSwitcher>(Tree, TEXT("Screens"));
    Modals = UmRootFind<UOverlay>(Tree, TEXT("Modals"));
    Reconnect = UmRootFind<UNamedSlot>(Tree, TEXT("Reconnect"));
  }
  if (bFirst) SetVisibility(ESlateVisibility::SelfHitTestInvisible);
  return bFirst;
}

UUmHudRoot* UUmHudRoot::Create(UWorld* World, FString* OutSource) {
  if (!World) return nullptr;
  UClass* Class = UUmHudRoot::StaticClass();
  FString Source = TEXT("code-default");
  const FString Package = WidgetBlueprintPath;
  if (FPackageName::DoesPackageExist(Package)) {
    const FString ClassPath = Package + TEXT(".") + FPackageName::GetShortName(Package) + TEXT("_C");
    if (UClass* Wbp = LoadClass<UUmHudRoot>(nullptr, *ClassPath, nullptr, LOAD_NoWarn | LOAD_Quiet)) {
      Class = Wbp;
      Source = Package;
    }
  }
  UUmHudRoot* Root = CreateWidget<UUmHudRoot>(World, Class);
  if (OutSource) *OutSource = Source;
  return Root;
}

void UUmHudRoot::SetGameInset(const FMargin& InsetSu) {
  UWidget* ScreenChild = GameCache ? static_cast<UWidget*>(GameCache) : static_cast<UWidget*>(GameHud);
  if (UWidgetSwitcherSlot* SwitcherSlot = ScreenChild ? Cast<UWidgetSwitcherSlot>(ScreenChild->Slot) : nullptr) {
    if (!(SwitcherSlot->GetPadding() == InsetSu)) SwitcherSlot->SetPadding(InsetSu);
    // the blocks that run past the canvas edge by design (the resting hand) end at the scene's edge, as in 16:9
    if (ScreenChild->GetClipping() != EWidgetClipping::ClipToBounds) ScreenChild->SetClipping(EWidgetClipping::ClipToBounds);
  }
}

UUmGameHud* UUmHudRoot::EnsureGameHud() {
  if (GameHud || !Screens) return GameHud;
  UClass* Class = UUmGameHud::StaticClass();
  const FString Package = UUmGameHud::WidgetBlueprintPath;
  if (FPackageName::DoesPackageExist(Package)) {
    const FString ClassPath = Package + TEXT(".") + FPackageName::GetShortName(Package) + TEXT("_C");
    if (UClass* Wbp = LoadClass<UUmGameHud>(nullptr, *ClassPath, nullptr, LOAD_NoWarn | LOAD_Quiet)) Class = Wbp;
  }
  GameHud = CreateWidget<UUmGameHud>(this, Class);
  if (!GameHud) return nullptr;
  // VS-5 E4 (HUD-RULES П8): the GAME screen in an invalidation box - every block changes only through UMG setters
  // (text, opacity, transform, slot, visibility), which invalidate what they touch, so the rest of the screen is not
  // painted, measured and hit-tested again each frame; the blocks that tick (tweens, timers) keep ticking
  UWidget* ScreenChild = GameHud;
  if (CacheWanted() && WidgetTree) {
    GameCache = WidgetTree->ConstructWidget<UInvalidationBox>(UInvalidationBox::StaticClass(), FName(TEXT("GameCache")));
    if (GameCache) {
      GameCache->SetVisibility(ESlateVisibility::SelfHitTestInvisible);
      GameCache->SetCanCache(true);
      GameCache->SetContent(GameHud);
      ScreenChild = GameCache;
    }
  }
  Screens->AddChild(ScreenChild);
  if (UWidgetSwitcherSlot* SwitcherSlot = Cast<UWidgetSwitcherSlot>(ScreenChild->Slot)) {
    SwitcherSlot->SetHorizontalAlignment(HAlign_Fill);
    SwitcherSlot->SetVerticalAlignment(VAlign_Fill);
  }
  Screens->SetActiveWidget(ScreenChild);
  return GameHud;
}

bool UUmHudRoot::CacheWanted() { return !FParse::Param(FCommandLine::Get(), TEXT("S08HudNoCache")); }

bool UUmHudRoot::HasAllParts(FString* OutMissing) const {
  TArray<FString> Missing;
  if (!Screens) Missing.Add(TEXT("Screens"));
  if (!Modals) Missing.Add(TEXT("Modals"));
  if (!Reconnect) Missing.Add(TEXT("Reconnect"));
  if (OutMissing) *OutMissing = FString::Join(Missing, TEXT(","));
  return Missing.Num() == 0;
}

// ------------------------------------------------------------------------------------------------ ROAD-02 shared confirm & router

UUmConfirmDialog* UUmHudRoot::EnsureConfirmDialog(const TSharedPtr<FS09HudPressArbiter>& InArbiter) {
  if (!SharedConfirm) {
    // Attach to RootOverlay (topmost layer above Screens, Modals, and Reconnect) so every caller (Room, Pause,
    // Reconnect) shares one Z-topmost UUmConfirmDialog without duplicating modal widgets.
    UOverlay* Host = WidgetTree ? Cast<UOverlay>(WidgetTree->RootWidget) : nullptr;
    if (!Host) Host = Modals;
    if (!Host) return nullptr;
    UUmConfirmDialog* Dlg = CreateWidget<UUmConfirmDialog>(this, UUmConfirmDialog::WidgetClass());
    if (!Dlg) return nullptr;
    Host->AddChildToOverlay(Dlg);
    UmRootFill(Dlg);
    SharedConfirm = Dlg;
    if (bHasConfirmCanvas) {
      SharedConfirm->SetCanvas(ConfirmCanvasSu, bConfirmClassS, ConfirmPxPerSu);
    } else {
      const FUmHudScaleState& Scale = UmHudScale::Current();
      if (Scale.CanvasSu.X > 0 && Scale.CanvasSu.Y > 0) {
        SharedConfirm->SetCanvas(FVector2D(Scale.CanvasSu.X, Scale.CanvasSu.Y), Scale.bClassS, Scale.PxPerSu());
      }
    }
  }
  if (InArbiter.IsValid() && ConfirmArbiter.Pin() != InArbiter) {
    ConfirmArbiter = InArbiter;
    SharedConfirm->SetInput(InArbiter);
  }
  return SharedConfirm;
}

bool UUmHudRoot::OpenConfirm(UUmConfirmDialog::FRequest InRequest, const TSharedPtr<FS09HudPressArbiter>& InArbiter) {
  UUmConfirmDialog* Dlg = EnsureConfirmDialog(InArbiter);
  if (!Dlg) return false;
  if (Dlg->IsOpen()) {
    // Superseding an already open confirm cleanly notifies the previous owner's OnCancel once before reopening.
    Dlg->Answer(false);
  }
  if (!bHasConfirmCanvas) {
    const FUmHudScaleState& Scale = UmHudScale::Current();
    if (Scale.CanvasSu.X > 0 && Scale.CanvasSu.Y > 0) {
      Dlg->SetCanvas(FVector2D(Scale.CanvasSu.X, Scale.CanvasSu.Y), Scale.bClassS, Scale.PxPerSu());
    }
  }
  Dlg->Open(MoveTemp(InRequest));
  return true;
}

bool UUmHudRoot::IsConfirmOpen() const { return SharedConfirm != nullptr && SharedConfirm->IsOpen(); }

bool UUmHudRoot::IsConfirmOpenFor(const TCHAR* OwnerUiId) const {
  return IsConfirmOpen() && OwnerUiId && SharedConfirm->GetOwnerUiId() == OwnerUiId;
}

FString UUmHudRoot::GetConfirmOwnerUiId() const { return IsConfirmOpen() ? SharedConfirm->GetOwnerUiId() : FString(); }

bool UUmHudRoot::HandleConfirmEscape() { return SharedConfirm != nullptr && SharedConfirm->HandleEscape(); }

bool UUmHudRoot::DismissConfirm(const TCHAR* OwnerUiId) {
  if (!IsConfirmOpen()) return false;
  if (OwnerUiId && SharedConfirm->GetOwnerUiId() != OwnerUiId) return false;
  SharedConfirm->Answer(false);
  return true;
}

void UUmHudRoot::ApplyConfirmCanvas(const FVector2D& CanvasSu, bool bClassS, float PxPerSu) {
  if (CanvasSu.X <= 0.0 || CanvasSu.Y <= 0.0) return;
  bHasConfirmCanvas = true;
  ConfirmCanvasSu = CanvasSu;
  bConfirmClassS = bClassS;
  ConfirmPxPerSu = PxPerSu > 0.0f ? PxPerSu : 1.0f;
  if (SharedConfirm) SharedConfirm->SetCanvas(ConfirmCanvasSu, bConfirmClassS, ConfirmPxPerSu);
}

UUmScreenRouter* UUmHudRoot::EnsureScreenRouter() {
  if (!ScreenRouter) {
    ScreenRouter = NewObject<UUmScreenRouter>(this);
    if (ScreenRouter) ScreenRouter->Init(this);
  }
  return ScreenRouter;
}

// ------------------------------------------------------------------------------------------------ HB-12 cursors

bool UUmHudRoot::InstallCursors(FString* OutSource) {
  UWorld* World = GetWorld();
  UGameViewportClient* Viewport = World ? World->GetGameViewport() : nullptr;
  if (!Viewport) return false;
  UninstallCursors();
  for (const EMouseCursor::Type Type : UmCursor::RegisteredTypes()) {
    UUmCursor* Cur = UUmCursor::Create(this, &CursorSource);
    if (!Cur) continue;
    Cur->SetCursorType(Type);
    Cur->ApplyModel(FUmCursorModel{false, UmCursor::SizePx(UmHudScale::Current().PxPerSu()), 0});
    Viewport->SetSoftwareCursorWidget(Type, Cur);
    Cursors.Add(Cur);
  }
  if (OutSource) *OutSource = CursorSource;
  return Cursors.Num() == UmCursor::RegisteredTypes().Num();
}

void UUmHudRoot::UninstallCursors() {
  UWorld* World = GetWorld();
  if (UGameViewportClient* Viewport = World ? World->GetGameViewport() : nullptr) {
    for (const TObjectPtr<UUmCursor>& Cur : Cursors) {
      if (Cur) Viewport->SetSoftwareCursorWidget(Cur->GetCursorType(), static_cast<UUserWidget*>(nullptr));
    }
  }
  Cursors.Reset();
  BusySince = -1.0;
}

void UUmHudRoot::TickCursors(bool bBusy, double NowSeconds) {
  if (Cursors.Num() == 0) return;
  if (bBusy && BusySince < 0.0) BusySince = NowSeconds;
  if (!bBusy) BusySince = -1.0;
  FUmCursorModel Model;
  Model.bBusy = bBusy;
  Model.Px = UmCursor::SizePx(UmHudScale::Current().PxPerSu());
  Model.BusyFrame = bBusy ? UmCursor::BusyFrame((NowSeconds - BusySince) * 1000.0, S08IconMotion::IsReducedMotion()) : 0;
  for (const TObjectPtr<UUmCursor>& Cur : Cursors) {
    if (Cur) Cur->ApplyModel(Model);
  }
}

FString UUmHudRoot::CursorShotLine(EMouseCursor::Type GameCursor) const {
  const UUmCursor* Drawn = nullptr;
  for (const TObjectPtr<UUmCursor>& Cur : Cursors) {
    if (Cur && (!Drawn || Cur->GetLastPaintFrame() > Drawn->GetLastPaintFrame())) Drawn = Cur;
  }
  // Slate paints only the cursor widget of the current shape, and only while the pointer is over the window.
  const bool bPainted = Drawn && Drawn->GetLastPaintFrame() > 0 && Drawn->GetLastPaintFrame() + 2 >= GFrameCounter;
  const FUmCursorModel Model = Drawn ? Drawn->GetModel() : FUmCursorModel();
  const FIntPoint Spot = Drawn ? Drawn->GetHotspot() : FIntPoint::ZeroValue;
  return FString::Printf(
      TEXT("HUD-CURSOR state=%s base=%s busy=%d px=%d hotspot=(%d,%d) frame=%d game=%s painted=%d registered=%d "
           "impl=software source=%s"),
      bPainted ? UmCursor::Name(Drawn->GetShown()) : TEXT("none"),
      bPainted ? UmCursor::Name(UmCursor::BaseShape(Drawn->GetCursorType())) : TEXT("none"), Model.bBusy ? 1 : 0,
      Model.Px, Spot.X, Spot.Y, Model.BusyFrame, UmCursor::Name(UmCursor::BaseShape(GameCursor)), bPainted ? 1 : 0,
      Cursors.Num(), CursorSource.IsEmpty() ? TEXT("none") : *CursorSource);
}
