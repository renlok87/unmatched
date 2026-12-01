// Dev UI gallery sheets (-S08IconGallery*) for UMG HUD components: skins, buttons, top strip, panels, cards, hand,
// decks, combat, pending, feed, actions, world layer, and inspect.
#include "S08FlowGameMode.h"

#include "S08AnimatedIconWidget.h"
#include "S08TraceLog.h"
#include "UI/UmActionsGallery.h"
#include "UI/UmCardGallery.h"
#include "UI/UmCombatGallery.h"
#include "UI/UmDecksGallery.h"
#include "UI/UmFeedGallery.h"
#include "UI/UmHandGallery.h"
#include "UI/UmHudGallery.h"
#include "UI/UmHudScale.h"
#include "UI/UmInspectGallery.h"
#include "UI/UmPendingGallery.h"
#include "UI/UmWorldGallery.h"
#include "Engine/Engine.h"
#include "Engine/GameViewportClient.h"
#include "Engine/World.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"

void AS08FlowGameMode::UmGalleryBegin(int32 SizePx) {
  const TCHAR* Cmd = FCommandLine::Get();
  int32 Page = 0;
  const bool bSkins = FParse::Param(Cmd, TEXT("S08IconGallerySkins")) || FParse::Value(Cmd, TEXT("S08IconGallerySkins="), Page);
  int32 Variant = 0;
  const bool bButtons = FParse::Param(Cmd, TEXT("S08IconGalleryButtons")) || FParse::Value(Cmd, TEXT("S08IconGalleryButtons="), Variant);
  const bool bTopStrip = FParse::Param(Cmd, TEXT("S08IconGalleryTopStrip"));  // VS-2 HB-14...HB-16
  int32 PanelsPage = 1;  // VS-2 HB-18...HB-21
  const bool bPanels = FParse::Param(Cmd, TEXT("S08IconGalleryPanels")) || FParse::Value(Cmd, TEXT("S08IconGalleryPanels="), PanelsPage);
  int32 CardsPage = 1;  // VS-3 CP-03...CP-20 (UI/UmCardGallery.h)
  const bool bCards = FParse::Param(Cmd, TEXT("S08IconGalleryCards")) || FParse::Value(Cmd, TEXT("S08IconGalleryCards="), CardsPage);
  FString HandBoard;  // VS-3 HB-24 / HB-25 (UI/UmHandGallery.h): -S08IconGalleryHand=marmoreal|sarpedon
  const bool bHand = FParse::Value(Cmd, TEXT("S08IconGalleryHand="), HandBoard);
  FString DecksBoard;  // VS-3 HB-27 / HB-28 / HB-47 (UI/UmDecksGallery.h): -S08IconGalleryDecks=marmoreal|sarpedon
  const bool bDecks = FParse::Value(Cmd, TEXT("S08IconGalleryDecks="), DecksBoard);
  // VS-3 HB-30...HB-33 / SC-01 (UI/UmCombatGallery.h): -S08IconGalleryCombat=<board>, -S08IconGalleryConfirm=<board>
  FString CombatBoard;
  const bool bConfirm = FParse::Value(Cmd, TEXT("S08IconGalleryConfirm="), CombatBoard);
  const bool bCombat = bConfirm || FParse::Value(Cmd, TEXT("S08IconGalleryCombat="), CombatBoard);
  FString PendingBoard;  // VS-4 HB-35 / HB-37 (UI/UmPendingGallery.h): -S08IconGalleryPending=marmoreal|sarpedon
  const bool bPending = FParse::Value(Cmd, TEXT("S08IconGalleryPending="), PendingBoard);
  FString FeedBoard;  // VS-4 HB-39...HB-41 (UI/UmFeedGallery.h): -S08IconGalleryFeed=marmoreal|sarpedon
  const bool bFeed = FParse::Value(Cmd, TEXT("S08IconGalleryFeed="), FeedBoard);
  FString ActionsBoard;  // VS-4 HB-43 (UI/UmActionsGallery.h): -S08IconGalleryActions=marmoreal|sarpedon
  const bool bActions = FParse::Value(Cmd, TEXT("S08IconGalleryActions="), ActionsBoard);
  FString WorldBoard;  // VS-4 HB-45 / HB-46 / FX-38 (UI/UmWorldGallery.h): -S08IconGalleryWorld=marmoreal|sarpedon
  const bool bWorld = FParse::Value(Cmd, TEXT("S08IconGalleryWorld="), WorldBoard);
  FString InspectBoard;  // VS-4 V4 SC-21...SC-23 / CP-22 (UI/UmInspectGallery.h): -S08IconGalleryInspect=marmoreal|sarpedon
  const bool bInspect = FParse::Value(Cmd, TEXT("S08IconGalleryInspect="), InspectBoard);
  if (!bSkins && !bButtons && !bTopStrip && !bPanels && !bCards && !bHand && !bDecks && !bCombat && !bPending && !bFeed && !bActions &&
      !bWorld && !bInspect) {
    return;
  }
  if (IconGallery) IconGallery->SetVisibility(ESlateVisibility::Collapsed);  // the sheet takes the screen
  // the canvas of the sheet: the applied HUD scale (BeginPlay may run before the first window apply - the sheet is
  // built again on every OnUiScaleChanged, which also covers a window or UI-scale change)
  const int32 PageIndex = FMath::Max(0, Page - 1);
  TWeakObjectPtr<AS08FlowGameMode> WeakThis(this);
  auto Build = [WeakThis, bSkins, bTopStrip, bPanels, PanelsPage, PageIndex, Variant, SizePx, bCards, CardsPage, bHand,
                HandBoard, bDecks, DecksBoard, bCombat, bConfirm, CombatBoard, bPending, PendingBoard, bFeed, FeedBoard, bActions,
                ActionsBoard, bWorld, WorldBoard, bInspect, InspectBoard]() {
    AS08FlowGameMode* Self = WeakThis.Get();
    if (!Self || !Self->GetWorld()) return;
    FVector2D Viewport(1920.0, 1080.0);
    if (GEngine && GEngine->GameViewport) GEngine->GameViewport->GetViewportSize(Viewport);
    const FUmHudScaleState& Scale = UmHudScale::Current();
    const float PxPerSu = Scale.Window.X > 0 ? Scale.PxPerSu() : 1.0f;
    if (Self->UmGallery) Self->UmGallery->RemoveFromParent();
    if (bInspect) {
      UUmInspectGalleryWidget* Sheet = CreateWidget<UUmInspectGalleryWidget>(Self->GetWorld(), UUmInspectGalleryWidget::StaticClass());
      if (!Sheet) return;
      for (const FString& Line : Sheet->Build(InspectBoard, Viewport / PxPerSu, PxPerSu)) FS08Trace::Write(Line);
      Sheet->AddToViewport(1001);
      Self->UmGallery = Sheet;
      return;
    }
    if (bWorld) {
      UUmWorldGalleryWidget* Sheet = CreateWidget<UUmWorldGalleryWidget>(Self->GetWorld(), UUmWorldGalleryWidget::StaticClass());
      if (!Sheet) return;
      for (const FString& Line : Sheet->Build(WorldBoard, Viewport / PxPerSu, PxPerSu)) FS08Trace::Write(Line);
      Sheet->AddToViewport(1001);
      Self->UmGallery = Sheet;
      return;
    }
    if (bActions) {
      UUmActionsGalleryWidget* Sheet = CreateWidget<UUmActionsGalleryWidget>(Self->GetWorld(), UUmActionsGalleryWidget::StaticClass());
      if (!Sheet) return;
      for (const FString& Line : Sheet->Build(ActionsBoard, Viewport / PxPerSu, PxPerSu)) FS08Trace::Write(Line);
      Sheet->AddToViewport(1001);
      Self->UmGallery = Sheet;
      return;
    }
    if (bFeed) {
      UUmFeedGalleryWidget* Sheet = CreateWidget<UUmFeedGalleryWidget>(Self->GetWorld(), UUmFeedGalleryWidget::StaticClass());
      if (!Sheet) return;
      for (const FString& Line : Sheet->Build(FeedBoard, Viewport / PxPerSu, PxPerSu)) FS08Trace::Write(Line);
      Sheet->AddToViewport(1001);
      Self->UmGallery = Sheet;
      return;
    }
    if (bPending) {
      UUmPendingGalleryWidget* Sheet = CreateWidget<UUmPendingGalleryWidget>(Self->GetWorld(), UUmPendingGalleryWidget::StaticClass());
      if (!Sheet) return;
      for (const FString& Line : Sheet->Build(PendingBoard, Viewport / PxPerSu, PxPerSu)) FS08Trace::Write(Line);
      Sheet->AddToViewport(1001);
      Self->UmGallery = Sheet;
      return;
    }
    if (bCombat) {
      UUmCombatGalleryWidget* Sheet = CreateWidget<UUmCombatGalleryWidget>(Self->GetWorld(), UUmCombatGalleryWidget::StaticClass());
      if (!Sheet) return;
      for (const FString& Line : Sheet->Build(CombatBoard, Viewport / PxPerSu, PxPerSu, bConfirm)) FS08Trace::Write(Line);
      Sheet->AddToViewport(1001);
      Self->UmGallery = Sheet;
      return;
    }
    if (bDecks) {
      UUmDecksGalleryWidget* Sheet = CreateWidget<UUmDecksGalleryWidget>(Self->GetWorld(), UUmDecksGalleryWidget::StaticClass());
      if (!Sheet) return;
      for (const FString& Line : Sheet->Build(DecksBoard, Viewport / PxPerSu, PxPerSu)) FS08Trace::Write(Line);
      Sheet->AddToViewport(1001);
      Self->UmGallery = Sheet;
      return;
    }
    if (bHand) {
      UUmHandGalleryWidget* Sheet = CreateWidget<UUmHandGalleryWidget>(Self->GetWorld(), UUmHandGalleryWidget::StaticClass());
      if (!Sheet) return;
      for (const FString& Line : Sheet->Build(HandBoard, Viewport / PxPerSu, PxPerSu)) FS08Trace::Write(Line);
      Sheet->AddToViewport(1001);
      Self->UmGallery = Sheet;
      return;
    }
    if (bCards) {
      UUmCardsGalleryWidget* Sheet = CreateWidget<UUmCardsGalleryWidget>(Self->GetWorld(), UUmCardsGalleryWidget::StaticClass());
      if (!Sheet) return;
      for (const FString& Line : Sheet->Build(CardsPage, Viewport / PxPerSu, PxPerSu)) FS08Trace::Write(Line);
      Sheet->AddToViewport(1001);
      Self->UmGallery = Sheet;
      return;
    }
    if (bPanels) {
      UUmPanelsGalleryWidget* Sheet = CreateWidget<UUmPanelsGalleryWidget>(Self->GetWorld(), UUmPanelsGalleryWidget::StaticClass());
      if (!Sheet) return;
      for (const FString& Line : Sheet->Build(FMath::Clamp(PanelsPage, 1, 3) - 1, Viewport / PxPerSu, PxPerSu)) FS08Trace::Write(Line);  // 3: CP-09...12
      Sheet->AddToViewport(1001);
      Self->UmGallery = Sheet;
      return;
    }
    if (bTopStrip) {
      UUmTopStripGalleryWidget* Sheet = CreateWidget<UUmTopStripGalleryWidget>(Self->GetWorld(), UUmTopStripGalleryWidget::StaticClass());
      if (!Sheet) return;
      for (const FString& Line : Sheet->Build(Viewport / PxPerSu, PxPerSu)) FS08Trace::Write(Line);
      Sheet->AddToViewport(1001);
      Self->UmGallery = Sheet;
      return;
    }
    if (bSkins) {
      UUmSkinGalleryWidget* Sheet = CreateWidget<UUmSkinGalleryWidget>(Self->GetWorld(), UUmSkinGalleryWidget::StaticClass());
      if (!Sheet) return;
      FS08Trace::Write(Sheet->Build(PageIndex, Viewport / PxPerSu, PxPerSu));
      Sheet->AddToViewport(1001);
      Self->UmGallery = Sheet;
      return;
    }
    UUmButtonGalleryWidget* Sheet = CreateWidget<UUmButtonGalleryWidget>(Self->GetWorld(), UUmButtonGalleryWidget::StaticClass());
    if (!Sheet) return;
    for (const FString& Line : Sheet->Build(Viewport / PxPerSu, Variant)) FS08Trace::Write(Line);
    FS08Trace::Write(FString::Printf(TEXT("UMGALLERY buttons pxPerSu=%.3f size=%d"), PxPerSu, SizePx));
    Sheet->AddToViewport(1001);
    Self->UmGallery = Sheet;
  };
  Build();
  UmHudScale::OnUiScaleChanged().AddWeakLambda(this, [Build](const FUmHudScaleState&) { Build(); });
}

void AS08FlowGameMode::UmGalleryAt(float TMs) {
  // VS-3: the card sheets freeze every card at the gallery time (motion sheets of CP-16...CP-20)
  if (UUmCardsGalleryWidget* Cards = Cast<UUmCardsGalleryWidget>(UmGallery)) {
    for (const FString& Line : Cards->SetClockMs(TMs)) FS08Trace::Write(Line);
  }
  // VS-3 HB-24 / HB-25: the hand sheet - one state per second of the gallery clock
  if (UUmHandGalleryWidget* HandSheet = Cast<UUmHandGalleryWidget>(UmGallery)) {
    for (const FString& Line : HandSheet->SetClockMs(TMs)) FS08Trace::Write(Line);
  }
  // VS-3 HB-27 / HB-28 / HB-47: the deck sheet - one state per second of the gallery clock
  if (UUmDecksGalleryWidget* DecksSheet = Cast<UUmDecksGalleryWidget>(UmGallery)) {
    for (const FString& Line : DecksSheet->SetClockMs(TMs)) FS08Trace::Write(Line);
  }
  // VS-3 HB-30...HB-33 / SC-01: the combat states (one per second) or the confirm modal
  if (UUmCombatGalleryWidget* CombatSheet = Cast<UUmCombatGalleryWidget>(UmGallery)) {
    for (const FString& Line : CombatSheet->SetClockMs(TMs)) FS08Trace::Write(Line);
  }
  // VS-4 HB-35 / HB-37: the choice and source-card states (one per second)
  if (UUmFeedGalleryWidget* FeedSheet = Cast<UUmFeedGalleryWidget>(UmGallery)) {
    for (const FString& Line : FeedSheet->SetClockMs(TMs)) FS08Trace::Write(Line);
  }
  if (UUmPendingGalleryWidget* PendingSheet = Cast<UUmPendingGalleryWidget>(UmGallery)) {
    for (const FString& Line : PendingSheet->SetClockMs(TMs)) FS08Trace::Write(Line);
  }
  // VS-4 HB-43: the ACTIONS states (one per second)
  if (UUmActionsGalleryWidget* ActionsSheet = Cast<UUmActionsGalleryWidget>(UmGallery)) {
    for (const FString& Line : ActionsSheet->SetClockMs(TMs)) FS08Trace::Write(Line);
  }
  // VS-4 V4: the INSPECT states (one per second)
  if (UUmInspectGalleryWidget* InspectSheet = Cast<UUmInspectGalleryWidget>(UmGallery)) {
    for (const FString& Line : InspectSheet->SetClockMs(TMs)) FS08Trace::Write(Line);
  }
  // VS-4 HB-45 / HB-46 / FX-38: the world layer states (one per second)
  if (UUmWorldGalleryWidget* WorldSheet = Cast<UUmWorldGalleryWidget>(UmGallery)) {
    for (const FString& Line : WorldSheet->SetClockMs(TMs)) FS08Trace::Write(Line);
  }
}
