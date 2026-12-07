// Legacy Slate flow root, HUD overlay canvas, lobby panel, RefreshUi, and RefreshHud (hand/panels/inspector).
#include "S08FlowGameMode.h"
#include "S08FlowGameModeInternal.h"
#include "S08ArtLook.h"
#include "S08TraceLog.h"
#include "UI/S08HudDebug.h"
#include "UI/UmHudTheme.h"
#include "Engine/Engine.h"
#include "Engine/GameViewportClient.h"
#include "Layout/Visibility.h"
#include "Styling/CoreStyle.h"
#include "Styling/SlateTypes.h"
#include "Widgets/Colors/SColorBlock.h"
#include "Widgets/Input/SButton.h"
#include "Widgets/Input/SCheckBox.h"
#include "Widgets/Input/SEditableTextBox.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/Layout/SConstraintCanvas.h"
#include "Widgets/Layout/SScrollBox.h"
#include "Widgets/Layout/SSeparator.h"
#include "Widgets/Layout/SWrapBox.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/Text/STextBlock.h"

void AS08FlowGameMode::BuildUi() {
  if (!GEngine || !GEngine->GameViewport) return;

  TSharedRef<SVerticalBox> Root = SNew(SVerticalBox);
  Root->AddSlot().AutoHeight()
      [SNew(STextBlock).Text(FText::FromString(TEXT("UNMATCHED S08 grey flow (GD-028..031)")))
           .Font(FCoreStyle::GetDefaultFontStyle("Bold", 16))
           .Visibility(S08HudDebug::Visibility())];  // HB-02: the title only with -S09Markers

  Root->AddSlot().AutoHeight()[SNew(SSeparator)];
  Root->AddSlot().AutoHeight()[SAssignNew(StatusLine, STextBlock)];

  // LOGIN. SAssignNew cannot be used inside a slotted `+ Slot()[...]` chain
  // (parser limitation), so the editable boxes are created up front and
  // exposed to the weak members by hand.
  TSharedRef<SEditableTextBox> EmailRef = SNew(SEditableTextBox);
  EmailBox = EmailRef;
  Root->AddSlot().AutoHeight()
      .Padding(4)[SNew(SHorizontalBox) +
                  SHorizontalBox::Slot().AutoWidth()
                      [SNew(STextBlock).Text(FText::FromString(TEXT("email: ")))] +
                  SHorizontalBox::Slot().FillWidth(0.4f)[EmailRef]];
  TSharedRef<SEditableTextBox> PasswordRef = SNew(SEditableTextBox).IsPassword(true);
  PasswordBox = PasswordRef;
  Root->AddSlot().AutoHeight()
      .Padding(4)[SNew(SHorizontalBox) +
                  SHorizontalBox::Slot().AutoWidth()
                      [SNew(STextBlock).Text(FText::FromString(TEXT("password: ")))] +
                  SHorizontalBox::Slot().FillWidth(0.4f)[PasswordRef]];
  TWeakObjectPtr<AS08FlowGameMode> WeakSelf(this);
  Root->AddSlot().AutoHeight().Padding(4)
      [SNew(SButton).Text(FText::FromString(TEXT("LOGIN")))
           .OnClicked_Lambda([WeakSelf]() {
             AS08FlowGameMode* Self = WeakSelf.Get();
             if (Self && Self->Flow.IsValid() && Self->EmailBox.IsValid() && Self->PasswordBox.IsValid()) {
               Self->Flow->Login(Self->EmailBox.Pin()->GetText().ToString(),
                                 Self->PasswordBox.Pin()->GetText().ToString());
             }
             return FReply::Handled();
           })];

  Root->AddSlot().AutoHeight()[SNew(SSeparator)];
  // LOBBY
  // Room entry stays dead while a match is live (Stage Started, incl. the
  // F10 operator overlay): replacing the room without an accepted LeaveRoom
  // would strand the old WS subscription. LEAVE ROOM is the only live exit.
  // S10/GD-039: visible mode control - ONE_V_ONE (human pair) vs VS_AI (the
  // server bot takes the second seat on startGame).
  {
    TSharedRef<SHorizontalBox> ModeRow = SNew(SHorizontalBox);
    ModeRow->AddSlot().AutoWidth().Padding(0, 0, 8, 0)
        [SNew(STextBlock).Text(FText::FromString(TEXT("mode:")))];
    ModeRow->AddSlot().AutoWidth().Padding(0, 0, 10, 0)
        [SNew(SCheckBox)
             .IsChecked_Lambda([WeakSelf]() {
               const AS08FlowGameMode* Self = WeakSelf.Get();
               return Self && Self->LobbyCreateMode == TEXT("ONE_V_ONE") ? ECheckBoxState::Checked
                                                                         : ECheckBoxState::Unchecked;
             })
             .OnCheckStateChanged_Lambda([WeakSelf](ECheckBoxState) {
               if (AS08FlowGameMode* Self = WeakSelf.Get()) {
                 Self->LobbyCreateMode = TEXT("ONE_V_ONE");
                 Self->RefreshUi();
               }
             })
             .Content()[SNew(STextBlock).Text(FText::FromString(TEXT("ONE_V_ONE")))]];
    ModeRow->AddSlot().AutoWidth()
        [SNew(SCheckBox)
             .IsChecked_Lambda([WeakSelf]() {
               const AS08FlowGameMode* Self = WeakSelf.Get();
               return Self && Self->LobbyCreateMode == TEXT("VS_AI") ? ECheckBoxState::Checked
                                                                     : ECheckBoxState::Unchecked;
             })
             .OnCheckStateChanged_Lambda([WeakSelf](ECheckBoxState) {
               if (AS08FlowGameMode* Self = WeakSelf.Get()) {
                 Self->LobbyCreateMode = TEXT("VS_AI");
                 Self->RefreshUi();
               }
             })
             .Content()[SNew(STextBlock).Text(FText::FromString(TEXT("VS_AI (bot)")))]];
    ModeRow->AddSlot().AutoWidth().Padding(10, 0, 0, 0)
        [SNew(STextBlock)
             .Text_Lambda([WeakSelf]() {
               const AS08FlowGameMode* Self = WeakSelf.Get();
               return FText::FromString(Self && Self->LobbyCreateMode == TEXT("VS_AI")
                                            ? FString(TEXT(
                                                  "VS_AI: you start alone - the server bot joins on start"))
                                            : FString());
             })];
    Root->AddSlot().AutoHeight().Padding(4)[ModeRow];
  }
  {
    TSharedRef<SHorizontalBox> CreateRow = SNew(SHorizontalBox);
    CreateRow->AddSlot().AutoWidth()
        [SNew(SButton).Text(FText::FromString(TEXT("CREATE ROOM")))
             .IsEnabled_Lambda([WeakSelf]() {
               const AS08FlowGameMode* Self = WeakSelf.Get();
               return Self && (!Self->Flow.IsValid() || Self->Flow->GetStage() != ES08Stage::Started);
             })
             .OnClicked_Lambda([WeakSelf]() {
               AS08FlowGameMode* Self = WeakSelf.Get();
               if (Self && Self->Flow.IsValid()) Self->Flow->CreateRoom(Self->LobbyCreateMode);
               return FReply::Handled();
             })];
    CreateRow->AddSlot().AutoWidth().Padding(10, 2, 0, 0)
        [SNew(STextBlock)
             .Text_Lambda([WeakSelf]() {
               const AS08FlowGameMode* Self = WeakSelf.Get();
               return FText::FromString(Self ? TEXT("creates: ") + Self->LobbyCreateMode : FString());
             })];
    Root->AddSlot().AutoHeight().Padding(4)[CreateRow];
  }
  TSharedRef<SEditableTextBox> CodeRef = SNew(SEditableTextBox);
  CodeBox = CodeRef;
  Root->AddSlot().AutoHeight()
      .Padding(4)[SNew(SHorizontalBox) +
                  SHorizontalBox::Slot().AutoWidth()
                      [SNew(STextBlock).Text(FText::FromString(TEXT("room code: ")))] +
                  SHorizontalBox::Slot().FillWidth(0.2f)[CodeRef]];
  Root->AddSlot().AutoHeight().Padding(4)
      [SNew(SButton).Text(FText::FromString(TEXT("JOIN BY CODE")))
           .IsEnabled_Lambda([WeakSelf]() {
             const AS08FlowGameMode* Self = WeakSelf.Get();
             return Self && (!Self->Flow.IsValid() || Self->Flow->GetStage() != ES08Stage::Started);
           })
           .OnClicked_Lambda([WeakSelf]() {
             AS08FlowGameMode* Self = WeakSelf.Get();
             if (Self && Self->Flow.IsValid() && Self->CodeBox.IsValid()) {
               Self->Flow->JoinRoomByCode(Self->CodeBox.Pin()->GetText().ToString().TrimStartAndEnd());
             }
             return FReply::Handled();
           })];
  Root->AddSlot().AutoHeight().Padding(4)
      [SNew(SButton).Text(FText::FromString(TEXT("RECOVER MY ROOM (myGames)")))
           .IsEnabled_Lambda([WeakSelf]() {
             const AS08FlowGameMode* Self = WeakSelf.Get();
             return Self && (!Self->Flow.IsValid() || Self->Flow->GetStage() != ES08Stage::Started);
           })
           .OnClicked_Lambda([WeakSelf]() {
             AS08FlowGameMode* Self = WeakSelf.Get();
             if (Self && Self->Flow.IsValid()) Self->Flow->EnterLobby();
             return FReply::Handled();
           })];

  Root->AddSlot().AutoHeight()[SNew(SSeparator)];
  // ROOM
  Root->AddSlot().AutoHeight()[SAssignNew(RoomLine, STextBlock)];
  Root->AddSlot().AutoHeight()[SAssignNew(PlayersLine, STextBlock)];
  Root->AddSlot().AutoHeight().Padding(4)
      [SNew(SButton).Text(FText::FromString(TEXT("TOGGLE READY")))
           .OnClicked_Lambda([WeakSelf]() {
             AS08FlowGameMode* Self = WeakSelf.Get();
             if (Self && Self->Flow.IsValid()) Self->Flow->ToggleReady();
             return FReply::Handled();
           })];
  Root->AddSlot().AutoHeight().Padding(4)
      [SNew(SButton).Text(FText::FromString(TEXT("START GAME (host)")))
           .OnClicked_Lambda([WeakSelf]() {
             AS08FlowGameMode* Self = WeakSelf.Get();
             if (Self && Self->Flow.IsValid()) Self->Flow->StartGame();
             return FReply::Handled();
           })];
  Root->AddSlot().AutoHeight().Padding(4)
      [SNew(SButton).Text(FText::FromString(TEXT("LEAVE ROOM")))
           .OnClicked_Lambda([WeakSelf]() {
             AS08FlowGameMode* Self = WeakSelf.Get();
             if (Self && Self->Flow.IsValid()) Self->Flow->LeaveRoom();
             return FReply::Handled();
           })];

  Root->AddSlot().AutoHeight()[SNew(SSeparator)];
  // BOARD (GD-030) + command gate (GD-031)
  Root->AddSlot().AutoHeight()[SAssignNew(BoardLine, STextBlock)];
  Root->AddSlot().AutoHeight()[SAssignNew(ToastLine, STextBlock)];
  Root->AddSlot().AutoHeight()[SAssignNew(ProblemLine, STextBlock)];
  // Trace
  Root->AddSlot().FillHeight(1.0f)
      [SNew(SScrollBox) + SScrollBox::Slot()[SAssignNew(TraceBox, SVerticalBox)]];

  LegacyRoot = Root;
  GEngine->GameViewport->AddViewportWidgetContent(Root, 0);
  UpdateLegacyRootVisibility();
  BuildHudWidgets();
}

void AS08FlowGameMode::UpdateLegacyRootVisibility() {
  if (!LegacyRoot.IsValid()) return;
  // Gameplay (and the backend-less probe) must not show the legacy panel:
  // it carries the joinable room code and the full trace log, and it used to
  // stretch across the whole viewport over the board. The post-duel Lobby
  // shows the user-facing HUD lobby panel instead; the legacy form stays an
  // F10 operator overlay there too. Login (pre-auth) and Room keep it.
  const bool bGameplay =
      bS09Probe || bBench || (Flow.IsValid() &&
                    (Flow->GetStage() == ES08Stage::Started ||
                     Flow->GetStage() == ES08Stage::Lobby));
  const bool bVisible = (!bGameplay && !UmFlowScreensCoverLegacy()) || bDebugPanelForced;  // VS-7: a UMG route screen
  LegacyRoot->SetVisibility(bVisible ? EVisibility::Visible : EVisibility::Collapsed);
}

void AS08FlowGameMode::ClearGameplayHud() {
  Hud = FS09HudModel();
  CommandUi = FS09CommandUi();
  AliceStanceOptionIndex = -1;
  bAliceStanceCollapsed = false;
  bWasRecoveringInAttackDraft = false;
  BindManeuverDraftCache();
  if (Flow.IsValid()) CommandUi.ViewerId = Flow->GetUserId();
  ResetMatchPresentation();
  if (BoardInput) BoardInput->ResetForMatchExit();
  SkippedEffects.Reset();
  LastEffects.Reset();
  PendingPresenter.Reset();
  PendingStepTraceKey.Reset();
  PendingNoTargetsTraceKey.Reset();
  ResultView.Reset();  // DE-029
  ResultSummaryTraced.Reset();
  // DE-029: the result screen collapsed the three gameplay panels
  for (const TWeakPtr<SWidget>& Panel : {ArtHud.CommandPanel, ArtHud.SidePanel, ArtHud.HandPanel}) {
    if (const TSharedPtr<SWidget> Widget = Panel.Pin()) Widget->SetVisibility(EVisibility::Visible);
  }
  if (const TSharedPtr<SWidget> Panel = ArtHud.HandPanel.Pin()) Panel->SetRenderTransform(TOptional<FSlateRenderTransform>());
  // MS-T-17: the opponent view belongs to one game
  LastMoveTracker.Reset();
  EventFeed.Reset();
  bOpponentPlanning = false;
  bOpponentPlanningKnown = false;
  EdgeArrowNow = S09OpponentView::FEdgeArrow();
  EdgeArrowTraceKey.Reset();
  // DE-022: the verb, the tracker, the effect sources and the callout belong to one game too
  OpponentVerbNow = ES09OpponentVerb::None;
  bOpponentVerbKnown = false;
  ActionTracker.Reset();
  TurnCue.Reset();  // DE-023
  TrackerMarks.Reset();
  OwnChosenType = NAME_None;
  NoDefenseStampKey.Reset();
  OwnHeart.Reset();
  OpponentHeart.Reset();
  bTrackerResetPending = true;
  TurnHudShownKey.Reset();
  EffectSources.Reset();
  EffectTrailSeq = -1;
  EffectTrailCard.Reset();
  EffectTrailYours.Reset();
  bYoursCallout = false;
  YoursCalloutText.Reset();
  TurnStatusTraceKey.Reset();
  bS09ShotDamage = false;
  DamageShotAtElapsed = -1.0f;
  PreviousOwnHandIds.Reset();
  PreviousHandSeq = 0;
  bDiscardBrowserOpen = false;
  DiscardBrowserPile = 0;
  DiscardBrowserIndex = -1;
  // DE-030: the deck panel and the deck lists belong to one game
  DeckPanel.Reset();
  DeckLists.Reset();
  DeckListsRevision = -1;
  DeckPanelSelected.Reset();
  DeckModelTraced.Reset();
  if (DeckPanelBorder.IsValid()) DeckPanelBorder->SetVisibility(EVisibility::Collapsed);
  InspectedSource = 0;
  bInspecting = false;
  InspectedHandIndex = -1;
  bAwaitManeuverFinish = false;
  ManeuverTargetX = -1;
  ManeuverTargetY = -1;
  RefreshHud();
  FS08Trace::Write(TEXT("GAMEPLAY HUD cleared (left Started)"));
}

// ---- GD-032/033 HUD overlay ----------------------------------------------

void AS08FlowGameMode::BuildHudWidgets() {
  if (!GEngine || !GEngine->GameViewport) return;
  TSharedRef<SConstraintCanvas> Canvas = SNew(SConstraintCanvas);
  HudCanvas = Canvas;
  // ART-004 T2.2 world-anchored layer first: the plate and the combat icon
  // paint below the HUD panels (they are placed around them anyway).
  BuildArtHudWidgets(Canvas);
  TSharedPtr<SBorder> CommandPanelBorder;
  TSharedPtr<SBorder> SidePanelBorder;
  TSharedPtr<SBorder> HandPanelBorder;

  TWeakObjectPtr<AS08FlowGameMode> WeakSelf(this);
  Canvas->AddSlot()
      .Anchors(FAnchors(0.0f, 0.0f))
      .Alignment(FVector2D(0.0f, 0.0f))
      // the command buttons keep inside the scene's rectangle like the UMG HUD (pillarbox / letterbox bars stay empty);
      // the world-anchored plates of this canvas stay in full-viewport coordinates
      .Offset(TAttribute<FMargin>::CreateLambda([WeakSelf]() {
        const AS08FlowGameMode* Self = WeakSelf.Get();
        const FMargin Inset = Self ? Self->UmHudInsetSu() : FMargin(0.0f);
        return FMargin(Inset.Left, Inset.Top, 0.0f, 0.0f);
      }))
      .AutoSize(true)
      [SAssignNew(CommandPanelBorder, SBorder)
           .BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush"))
           // HUD v2: the themed buttons stand on the scene - no flat dark band behind them (the gate layer keeps it)
           .BorderBackgroundColor(TAttribute<FSlateColor>::CreateLambda([]() {
             const bool bV2 = !S08ArtLook::S08Markers() && UUmHudTheme::Get().HasTextureSkin(TEXT("hud.status.banner"));
             return FSlateColor(bV2 ? FLinearColor::Transparent : FLinearColor(0.012f, 0.016f, 0.035f, 0.88f));
           }))
           .Padding(10.0f)
           [SNew(SVerticalBox) +
           SVerticalBox::Slot().AutoHeight()[SAssignNew(CommandBox, SVerticalBox)]]];

  Canvas->AddSlot()
      .Anchors(FAnchors(1.0f, 0.0f))
      .Alignment(FVector2D(1.0f, 0.0f))
      .AutoSize(true)
      [SAssignNew(SidePanelBorder, SBorder)
           .BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush"))
           .BorderBackgroundColor(FSlateColor(FLinearColor(0.012f, 0.016f, 0.035f, 0.88f)))
           .Padding(10.0f)
           // Bounded scroll region: the open discard browser (both piles +
           // inspector) can exceed 720p; an autosize canvas slot would push
           // chips past the viewport edge where clicks cannot reach.
           [SNew(SBox)
               .MaxDesiredHeight(TAttribute<FOptionalSize>::CreateLambda([]() -> FOptionalSize {
                 if (GEngine && GEngine->GameViewport) {
                   const TSharedPtr<SWidget> ViewportWidget =
                       GEngine->GameViewport->GetGameViewportWidget();
                   if (ViewportWidget.IsValid()) {
                     const float ViewportHeightSu =
                         ViewportWidget->GetCachedGeometry().GetLocalSize().Y;
                     if (ViewportHeightSu > 0.0f) {
                       return FMath::Max(160.0f, ViewportHeightSu - 32.0f);
                     }
                   }
                 }
                 return 600.0f;
               }))
               [SNew(SScrollBox) +
               SScrollBox::Slot()[SAssignNew(PanelsBox, SVerticalBox)]]]];

  // Run E review (acceptance defect 2): centred at the bottom while it clears the DE-023 portrait column, else its
  // left edge sits right of the column (S09TurnHud::HandPanelLeft); the chips wrap before the right edge.
  Canvas->AddSlot()
      .Anchors(FAnchors(0.0f, 1.0f))
      .Alignment(FVector2D(0.0f, 1.0f))
      .Offset(TAttribute<FMargin>::CreateLambda([WeakSelf]() {
        const AS08FlowGameMode* Self = WeakSelf.Get();
        if (!Self) return FMargin(0.0f);
        const TSharedPtr<SWidget> Panel = Self->ArtHud.HandPanel.Pin();
        const float CanvasW = Self->HudCanvas.IsValid() ? Self->HudCanvas->GetCachedGeometry().GetLocalSize().X : 0.0f;
        const float PanelW = Panel.IsValid() ? Panel->GetDesiredSize().X : 0.0f;
        return FMargin(S09TurnHud::HandPanelLeft(CanvasW, PanelW, Self->HandObstacleRightSu()), 0.0f, 0.0f, 0.0f);
      }))
      .AutoSize(true)
      [SAssignNew(HandPanelBorder, SBorder)
           .BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush"))
           .BorderBackgroundColor(FSlateColor(FLinearColor(0.012f, 0.016f, 0.035f, 0.88f)))
           .Padding(10.0f)
           [SNew(SVerticalBox) +
           // DE-024 (SD-42): the persistent rule toast over the hand strip (collapsed until the hand reaches the limit)
           SVerticalBox::Slot().AutoHeight()[BuildHandLimitHint()] +
           SVerticalBox::Slot().AutoHeight()[SAssignNew(HandBox, SVerticalBox)]]];
  ArtHud.CommandPanel = CommandPanelBorder;
  ArtHud.SidePanel = SidePanelBorder;
  ArtHud.HandPanel = HandPanelBorder;

  // DE-018 (SD-48 p. 4, accepted by the review): the big combat cards live in the HUD layer at the left and right
  // edge of the field and the outcome label at the top centre - never over the fighting pair (the camera is fixed).
  Canvas->AddSlot()
      .Anchors(FAnchors(0.0f, 0.5f))
      .Alignment(FVector2D(0.0f, 0.5f))
      .Offset(FVector2D(24.0f, 0.0f))
      .AutoSize(true)
      [UmHudWrapEdge(SAssignNew(CombatEdgeLeft, SVerticalBox), true)];  // VS-2 HB-06: kept out of FIELD
  Canvas->AddSlot()
      .Anchors(FAnchors(1.0f, 0.5f))
      .Alignment(FVector2D(1.0f, 0.5f))
      .Offset(FVector2D(-24.0f, 0.0f))
      .AutoSize(true)
      [UmHudWrapEdge(SAssignNew(CombatEdgeRight, SVerticalBox), false)];
  Canvas->AddSlot()
      .Anchors(FAnchors(0.5f, 0.0f))
      .Alignment(FVector2D(0.5f, 0.0f))
      .Offset(FVector2D(0.0f, 24.0f))
      .AutoSize(true)
      [SAssignNew(CombatOutcomeBox, SVerticalBox)];

  Canvas->AddSlot()
      .Anchors(FAnchors(0.5f, 1.0f))
      .Alignment(FVector2D(0.5f, 1.0f))
      .Offset(TAttribute<FMargin>::CreateLambda([WeakSelf]() {
        const AS08FlowGameMode* Self = WeakSelf.Get();
        return Self ? Self->UmHudToastOffset() : FMargin(0.0f);
      }))  // VS-2: the stack (ВР-H06)
      .AutoSize(true)
      [SAssignNew(ToastHudBorder, SBorder)
           .BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush"))
           .BorderBackgroundColor(FSlateColor(FLinearColor(0.05f, 0.05f, 0.05f, 0.85f)))
           .Padding(10.0f, 6.0f)
           [SNew(SVerticalBox) +
           SVerticalBox::Slot().AutoHeight()
               [SAssignNew(ToastHudLine, STextBlock)
                    .Font(FCoreStyle::GetDefaultFontStyle("Bold", 14))
                    .ColorAndOpacity(FSlateColor(FLinearColor(1.0f, 0.9f, 0.6f)))]]];
  BuildOpponentHudWidgets(Canvas);  // MS-T-17: the edge arrow (MS-E-73)
  BuildTurnHudWidgets(Canvas);      // DE-023: the persistent portraits and the "Your turn" banner
  BuildCardSlotWidgets(Canvas);     // DE-026: the source-card slot under the command panel
  BuildDeckPanelWidgets(Canvas);    // DE-030: the deck side panel over the side counters
  BuildResultScreenWidgets(Canvas); // DE-029: the result modal and the board-view bar, over every panel

  GEngine->GameViewport->AddViewportWidgetContent(Canvas, 1);
  BuildUmHud();  // VS-2 HB-06: the UMG HUD root (S08FlowGameModeUmHud.cpp; rollback -S08SlateHud)
}

void AS08FlowGameMode::BuildLobbyPanel() {
  // GD-036: the post-duel Lobby for an authenticated user. The legacy
  // grey-flow form (login + room code + traces) stays behind F10 as the
  // operator overlay; the user-facing panel offers room entry only.
  if (S08ArtLook::S08Markers()) {  // HB-02: the gate marker only with -S09Markers
    CommandBox->AddSlot().AutoHeight().Padding(0, 0, 0, 4)
        [SNew(SBox).WidthOverride(220).HeightOverride(14)[SNew(SColorBlock).Color(S08GmMarkers::LobbyPanelMarker)]];
  }
  CommandBox->AddSlot().AutoHeight().Padding(0, 0, 0, 2)
      // Title tint stays well outside +/-16 of every marker color: a gold
      // tint (255,214,0) collided with the #FFD700 result-header gate.
      [SNew(STextBlock).Text(FText::FromString(TEXT("UNMATCHED")))
           .Font(FCoreStyle::GetDefaultFontStyle("Bold", 16))
           .ColorAndOpacity(FSlateColor(FLinearColor(0.92f, 0.95f, 1.0f, 1.0f)))];
  CommandBox->AddSlot().AutoHeight().Padding(0, 0, 0, 8)
      [SNew(STextBlock).Text(FText::FromString(FString::Printf(
           TEXT("signed in as %s"), *Flow->GetUsername())))
           .Font(FCoreStyle::GetDefaultFontStyle("Regular", 14))];
  // S10/GD-039: the same visible mode control as the legacy panel.
  TWeakObjectPtr<AS08FlowGameMode> WeakSelf(this);
  {
    TSharedRef<SHorizontalBox> ModeRow = SNew(SHorizontalBox);
    ModeRow->AddSlot().AutoWidth().Padding(0, 0, 8, 0)
        [SNew(STextBlock).Text(FText::FromString(TEXT("mode:")))];
    ModeRow->AddSlot().AutoWidth().Padding(0, 0, 10, 0)
        [SNew(SCheckBox)
             .IsChecked_Lambda([WeakSelf]() {
               const AS08FlowGameMode* Self = WeakSelf.Get();
               return Self && Self->LobbyCreateMode == TEXT("ONE_V_ONE") ? ECheckBoxState::Checked
                                                                         : ECheckBoxState::Unchecked;
             })
             .OnCheckStateChanged_Lambda([WeakSelf](ECheckBoxState) {
               if (AS08FlowGameMode* Self = WeakSelf.Get()) Self->LobbyCreateMode = TEXT("ONE_V_ONE");
             })
             .Content()[SNew(STextBlock).Text(FText::FromString(TEXT("ONE_V_ONE")))]];
    ModeRow->AddSlot().AutoWidth()
        [SNew(SCheckBox)
             .IsChecked_Lambda([WeakSelf]() {
               const AS08FlowGameMode* Self = WeakSelf.Get();
               return Self && Self->LobbyCreateMode == TEXT("VS_AI") ? ECheckBoxState::Checked
                                                                     : ECheckBoxState::Unchecked;
             })
             .OnCheckStateChanged_Lambda([WeakSelf](ECheckBoxState) {
               if (AS08FlowGameMode* Self = WeakSelf.Get()) Self->LobbyCreateMode = TEXT("VS_AI");
             })
             .Content()[SNew(STextBlock).Text(FText::FromString(TEXT("VS_AI (bot)")))]];
    CommandBox->AddSlot().AutoHeight().Padding(0, 2)[ModeRow];
  }
  CommandBox->AddSlot().AutoHeight().Padding(0, 2)
      [SNew(SButton).Text(FText::FromString(TEXT("CREATE ROOM")))
           .OnClicked_Lambda([WeakSelf]() {
             AS08FlowGameMode* Self = WeakSelf.Get();
             if (Self && Self->Flow.IsValid()) Self->Flow->CreateRoom(Self->LobbyCreateMode);
             return FReply::Handled();
           })];
  CommandBox->AddSlot().AutoHeight().Padding(0, 2)
      [SNew(STextBlock)
           .Text_Lambda([WeakSelf]() {
             const AS08FlowGameMode* Self = WeakSelf.Get();
             if (!Self) return FText::GetEmpty();
             return FText::FromString(TEXT("creates: ") + Self->LobbyCreateMode +
                                      (Self->LobbyCreateMode == TEXT("VS_AI")
                                           ? TEXT(" - the server bot joins on start")
                                           : TEXT("")));
           })
           .Font(FCoreStyle::GetDefaultFontStyle("Regular", 12))
           .ColorAndOpacity(FSlateColor(FLinearColor(0.7f, 0.7f, 0.7f, 1.0f)))];
  TSharedRef<SHorizontalBox> JoinRow = SNew(SHorizontalBox);
  TSharedRef<SEditableTextBox> CodeRef = SNew(SEditableTextBox)
      .HintText(FText::FromString(TEXT("room code")));
  LobbyCodeBox = CodeRef;
  JoinRow->AddSlot().FillWidth(0.55f)[CodeRef];
  JoinRow->AddSlot().AutoWidth().Padding(6, 0, 0, 0)
      [SNew(SButton).Text(FText::FromString(TEXT("JOIN BY CODE")))
           .OnClicked_Lambda([WeakSelf]() {
             AS08FlowGameMode* Self = WeakSelf.Get();
             if (Self && Self->Flow.IsValid() && Self->LobbyCodeBox.IsValid()) {
               Self->Flow->JoinRoomByCode(
                   Self->LobbyCodeBox.Pin()->GetText().ToString().TrimStartAndEnd());
             }
             return FReply::Handled();
           })];
  CommandBox->AddSlot().AutoHeight().Padding(0, 2)[JoinRow];
  CommandBox->AddSlot().AutoHeight().Padding(0, 2)
      [SNew(SButton).Text(FText::FromString(TEXT("RECOVER MY ROOM")))
           .OnClicked_Lambda([WeakSelf]() {
             AS08FlowGameMode* Self = WeakSelf.Get();
             if (Self && Self->Flow.IsValid()) Self->Flow->EnterLobby();
             return FReply::Handled();
           })];
  CommandBox->AddSlot().AutoHeight().Padding(0, 8, 0, 0)
      [SNew(STextBlock).Text(FText::FromString(
           TEXT("create a room and share its code, or join with a friend's code")))
           .Font(FCoreStyle::GetDefaultFontStyle("Regular", 12))
           .ColorAndOpacity(FSlateColor(FLinearColor(0.7f, 0.7f, 0.7f, 1.0f)))];
}

FString AS08FlowGameMode::CommittedCardLabel(const FString& InstanceId) const {
  for (const FS09PlayerPanel* Panel : {Hud.ViewerPanel(), Hud.OpponentPanel()}) {
    if (!Panel) continue;
    for (const FS09CardView& Card : Panel->Discard) {
      if (Card.InstanceId == InstanceId && !Card.bHidden) return Card.Name;
    }
  }
  return FString(TEXT("committed card"));
}

void AS08FlowGameMode::RefreshHud() {
  SyncCombatFocus();
  if (!HandBox.IsValid() || !PanelsBox.IsValid() || !CommandBox.IsValid()) return;
  // DE-014: every pressable element is rebuilt below; a held press survives by
  // its element id (S09HudPress.h), the arbiter only learns the layout moved.
  HudPress->NoteRebuild();
  HandBox->ClearChildren();
  PanelsBox->ClearChildren();
  CommandBox->ClearChildren();
  const bool bUmHand = RefreshUmHand();  // VS-3 HB-24 / HB-25: the UMG hand (-S08SlateHud=hand keeps the chips below)
  RefreshUmPending();  // VS-4 HB-35 / HB-36 forms: the UMG choice (-S08SlateHud=pending keeps the command panel blocks)
  RefreshUmActions();  // VS-4 HB-43: the UMG action cells (-S08SlateHud=actions keeps the Slate buttons below)
  BuildCombatStageHud();
  RefreshDeckPanel();  // DE-030: the auto-close on a new input demand, then the content while visible

  // Hidden until the match stream is live (login screens stay clean). An
  // authenticated user in the Lobby gets the room ENTRY panel instead - the
  // lobby must not look like an overlaid in-game diagnostic.
  if (!Hud.bValid) {
    if (Flow.IsValid() && Flow->GetStage() == ES08Stage::Lobby &&
        !Flow->GetUserId().IsEmpty() && !UmFlowScreensCoverLegacy()) {  // VS-7 S2: the UMG LOBBY replaces it
      BuildLobbyPanel();
    }
    return;
  }

  // ---- GD-036: terminal result screen (top priority; everything else is
  // dead on GAME_OVER - OnSnapshot cleared the drafts, the command gates
  // reject gameplay, board clicks are ignored). Strictly state-driven: a
  // same-seq merge rebuilds the identical panel and cannot double-present. ----
  // DE-019 (01 F-09): GAME_OVER is applied, but the panel waits until the hero's death played out (+1000 ms): the
  // board (and the edge cards of the killing blow) stay the whole picture; no gameplay panel or hand comes back.
  if (Hud.bGameOver && !MatchPresentation->ResultGate.IsShown()) return;
  // DE-029 (02 §2.9, SD-45): the full-screen modal over the frozen scene (S08FlowGameModeResult.cpp); the command
  // panel stays empty and collapsed, "посмотреть доску" crossfades the modal away.
  if (Hud.bGameOver) {
    RebuildResultScreen();
    return;
  }

  // ---- S10/GD-040: live-room ABORTED interruption screen. Driven ONLY by
  // the authoritative room row (a fresh game(id)/mutation answer - never a
  // snapshot, never a CUE): an interruption is NOT a victory/defeat verdict,
  // the controller gates already block gameplay input, and the leave action
  // remains the only live exit. Rendered above every draft/waiting state. ----
  if (Flow.IsValid() && Flow->GetStage() == ES08Stage::Started && Flow->IsRoomAborted()) {
    if (UmAbortedOnUmg()) return;  // VS-7 S5 SC-38: the UMG ABORTED modal says it (rollback -S08SlateHud=aborted)
    if (S08ArtLook::S08Markers()) {  // HB-02: the gate marker only with -S09Markers
      CommandBox->AddSlot().AutoHeight().Padding(0, 0, 0, 4)
          [SNew(SBox).WidthOverride(220).HeightOverride(14)[SNew(SColorBlock).Color(S08GmMarkers::InterruptMarker)]];
    }
    CommandBox->AddSlot().AutoHeight().Padding(0, 0, 0, 2)
        [SNew(STextBlock).Text(FText::FromString(TEXT("MATCH INTERRUPTED")))
             .Font(FCoreStyle::GetDefaultFontStyle("Bold", 16))
             .ColorAndOpacity(FSlateColor(FLinearColor(1.0f, 0.62f, 0.12f, 1.0f)))];
    CommandBox->AddSlot().AutoHeight()
        [SNew(STextBlock).Text(FText::FromString(
             TEXT("the room was aborted - no winner is declared (this is not a defeat)")))
             .Font(FCoreStyle::GetDefaultFontStyle("Regular", 14))];
    CommandBox->AddSlot().AutoHeight()
        [SNew(STextBlock).Text(FText::FromString(
             TEXT("gameplay input is disabled; L or Enter returns you to the lobby")))
             .Font(FCoreStyle::GetDefaultFontStyle("Regular", 14))];
    CommandBox->AddSlot().AutoHeight().Padding(0, 6, 0, 0)
        [MakeHudPress(
             FName(TEXT("hud.abort.lobby")),
             [this]() { return bS09LobbyReturnSent ? FS09Reason::Make(TEXT("why.syncing")) : FS09Reason(); },
             [this]() {
               ReturnToLobbyCommand();
             },
             FMargin(14, 8), FLinearColor::White,
             SNew(STextBlock)
                  .Text(FText::FromString(bS09LobbyReturnSent
                                              ? TEXT("RETURNING TO LOBBY...")
                                              : TEXT("RETURN TO LOBBY (L)")))
                  .Font(FCoreStyle::GetDefaultFontStyle("Bold", 14)))];
    return;
  }

  // ---- GD-037 (ACC-012): reconnect / lost-response recovery overlay. Input
  // is already locked by the controller gates; the banner states WHY. ----
  if (Flow.IsValid() && !UmHudOwnsSlateBlock(TEXT("reconnect")) &&  // VS-5 E4: CONN says it (HB-14)
      (Flow->IsAwaitingStateRecovery() ||
       (Flow->GetStage() == ES08Stage::Started && !Flow->IsStreamReady()))) {
    CommandBox->AddSlot().AutoHeight().Padding(0, 0, 0, 6)
        [SNew(SBorder)
             .BorderBackgroundColor(FLinearColor(0.55f, 0.35f, 0.1f, 0.9f))
             .Padding(8)
               [SNew(STextBlock)
                    .Text(FText::FromString(
                        Flow->IsAwaitingStateRecovery()
                            ? TEXT("RECONNECTING: restoring authoritative state - input locked")
                            : TEXT("RECONNECTING: re-establishing the live stream - input locked")))
                    .Font(FCoreStyle::GetDefaultFontStyle("Bold", 14))
                    .ColorAndOpacity(FSlateColor(FLinearColor::White))]];
  }

  // ---- own hand strip (exact instance ids - GD-032) ----
  const FS09PlayerPanel* Own = Hud.ViewerPanel();
  if (Own) {
    // Run E review: the chips wrap to a second row before they reach the right edge or the portrait column
    TSharedRef<SWrapBox> Strip = SNew(SWrapBox).PreferredSize(TAttribute<float>::CreateLambda([this]() {
      const float CanvasW = HudCanvas.IsValid() ? HudCanvas->GetCachedGeometry().GetLocalSize().X : 1920.0f;
      return S09TurnHud::HandStripWrap(CanvasW > 0.0f ? CanvasW : 1920.0f, HandObstacleRightSu(), 20.0f);
    }));
    // DE-024 (SD-43): an open discard (the limit or an effect's DISCARD_CARDS) lights the whole hand - every own card
    // a candidate, the picked ones marked; the colours stay off the S09 state markers (#FF00FF, #00FFFF ...).
    const FS09DiscardPick DiscardPick = FS09DiscardPick::From(CommandUi);
    int32 Index = 0;
    static const TArray<FS09CardView> NoChips;  // VS-3 HB-24: the UMG hand draws the cards
    for (const FS09CardView& Card : (bUmHand ? NoChips : Own->Cards)) {
      const int32 I = Index++;
      FString Chip;
      if (Card.bHidden) {
        Chip = TEXT("[hidden]");
      } else {
        Chip = FString::Printf(TEXT("%d %s"), I + 1, *Card.Name);
        if (Card.BoostValue > 0) Chip += FString::Printf(TEXT(" B%d"), Card.BoostValue);
        if (Card.bNew) Chip += TEXT(" *NEW*");
        if (CommandUi.BoostCardId == Card.InstanceId) Chip += TEXT(" [BOOST]");
        if (CommandUi.DiscardSelection.Contains(Card.InstanceId)) Chip += TEXT(" [DROP]");
        if (CommandUi.AttackCardId == Card.InstanceId) Chip += TEXT(" [ATK]");
        if (CommandUi.DefenseCardId == Card.InstanceId) Chip += TEXT(" [DEF]");
        if (CommandUi.Mode == ES09CommandMode::SchemeChoice &&
            CommandUi.SchemeCardId == Card.InstanceId) {
          Chip += TEXT(" [SCH]");
        }
        if (CommandUi.PendingCardIds.Contains(Card.InstanceId)) {
          const int32 PickIndex = CommandUi.PendingCardIds.IndexOfByKey(Card.InstanceId);
          Chip += FString::Printf(TEXT(" [PICK%d]"), PickIndex + 1);
        }
      }
      const bool bSelected = InspectedHandIndex == I;
      const ES09HandMark DiscardMark = DiscardPick.Mark(Card.InstanceId, Card.bHidden);
      const FLinearColor ChipTint =
          DiscardMark == ES09HandMark::Picked      ? FLinearColor(0.50f, 0.16f, 0.12f, 1.0f)
          : DiscardMark == ES09HandMark::Candidate ? FLinearColor(bSelected ? 0.42f : 0.32f, bSelected ? 0.34f : 0.25f,
                                                                  bSelected ? 0.16f : 0.10f, 1.0f)
                                                   : FLinearColor(bSelected ? 0.42f : 0.22f, bSelected ? 0.42f : 0.22f,
                                                                  bSelected ? 0.42f : 0.22f, 1.0f);
      Strip->AddSlot().Padding(3)
          [MakeHudPress(
               FName(*(TEXT("hand.") + Card.InstanceId)),
               nullptr,
               [this, I]() {
                 HandleHandCardClick(I);
               },
               FMargin(10, 8),
               ChipTint,
               SNew(STextBlock).Text(FText::FromString(Chip))
                    .Font(FCoreStyle::GetDefaultFontStyle("Bold", 14)))];
    }
    AddYoursCalloutLine();  // DE-022 (03 §7 п. 3): "Your fighter X: Y effect" while the opponent's effect moves it
    AddEventFeedLines();  // MS-T-17 (03 §7): the three latest maneuver lines over the hand
    AddTurnStatusLine();  // DE-022 (02 SD-31): the "what to do now" line
    if (!bUmHand) HandBox->AddSlot().AutoHeight().Padding(0, 0, 0, 6)
        [SNew(STextBlock)
             .Text(FText::FromString(FString::Printf(
                 TEXT("YOUR HAND  %d/%d   [1-9 inspect | boost/drop while a draft is open]"),
                 Own->HandCount, Own->HandMaxSize)))
             .Font(FCoreStyle::GetDefaultFontStyle("Bold", 14))];
    if (!bUmHand) HandBox->AddSlot().AutoHeight()[Strip];
  }

  // ---- counters + inspector (GD-032: opponent hand is a COUNT, never faces) ----
  auto PanelLine = [](const TCHAR* Who, const FS09PlayerPanel& Panel) {
    return FString::Printf(TEXT("%s: hand=%d%s deck=%d%s discard=%d"), Who,
                           Panel.HandCount, Panel.bIsViewer ? TEXT("") : TEXT("(hidden)"),
                           Panel.DeckCount, Panel.bDeckCountStale ? TEXT("~") : TEXT(""),
                           Panel.Discard.Num());
  };
  const bool bDebugLines = S08ArtLook::S08Markers();  // HB-02 (VR-H16): you:/opponent:/seq= lines only with -S09Markers
  if (Own) {
    if (bDebugLines) PanelsBox->AddSlot().AutoHeight()
        [SNew(STextBlock).Text(FText::FromString(PanelLine(TEXT("you"), *Own)))
             .Font(FCoreStyle::GetDefaultFontStyle("Regular", 14))];
    if (!TurnHudTrackers()) AddActionTrackerRow(false);  // DE-022 (01 F-12): own tracker, always (DE-023: the portrait)
  }
  if (const FS09PlayerPanel* Opponent = Hud.OpponentPanel()) {
    if (bDebugLines) PanelsBox->AddSlot().AutoHeight()
        [SNew(STextBlock).Text(FText::FromString(PanelLine(TEXT("opponent"), *Opponent)))
             .Font(FCoreStyle::GetDefaultFontStyle("Regular", 14))];
    AddOpponentPanelLines();  // MS-T-17 (MS-S-11): "Opponent is planning a maneuver" by the opponent's line
  }
  if (bDebugLines) PanelsBox->AddSlot().AutoHeight()
      [SNew(STextBlock)
           .Text(FText::FromString(FString::Printf(
               TEXT("seq=%d phase=%s turn=%s actions=%d"),
               Hud.SequenceNumber, *Hud.Phase, Hud.bViewerTurn ? TEXT("you") : TEXT("opp"),
               Hud.ActionsRemaining)))
           .Font(FCoreStyle::GetDefaultFontStyle("Regular", 14))];

  // ---- GD-032 public discard browser: BOTH piles are public information,
  // so both are browsable; entries are FS09CardView straight from the model -
  // a face-down placeholder renders and inspects as faceless by construction
  // (selection is read-only: no draft, hand pick or server command changes). ----
  // VS-3 HB-27: the UMG chips of DECKS take these buttons; the Slate ones only with -S08SlateHud=decks
  if (UmHudBlockOnSlate(TEXT("decks"))) PanelsBox->AddSlot().AutoHeight().Padding(0, 6, 0, 0)
      [MakeHudPress(
           FName(TEXT("hud.discard.browse")),
           nullptr,
           [this]() {
             bDiscardBrowserOpen = !bDiscardBrowserOpen;
             DiscardBrowserIndex = -1;
             RefreshHud();
           },
           FMargin(8, 3),
           FLinearColor(bDiscardBrowserOpen ? 0.32f : 0.20f, bDiscardBrowserOpen ? 0.32f : 0.20f,
                        bDiscardBrowserOpen ? 0.32f : 0.20f, 1.0f),
           SNew(STextBlock)
                .Text(FText::FromString(FString::Printf(
                    TEXT("%s DISCARD PILES  (D)"),
                    bDiscardBrowserOpen ? TEXT("HIDE") : TEXT("BROWSE"))))
                .Font(FCoreStyle::GetDefaultFontStyle("Bold", 12)))];
  // DE-030 (01 F-05; 02 §4.7): the deck side panel - the whole composition of my deck or the opponent's
  if (UmHudBlockOnSlate(TEXT("decks"))) {
    auto DeckButton = [this](ES09DeckSide Side, const TCHAR* Id, const TCHAR* Label) -> TSharedRef<SWidget> {
      const bool bActive = DeckPanel.IsOpen() && DeckPanel.Side() == Side;
      const float G = bActive ? 0.32f : 0.20f;
      return MakeHudPress(FName(Id), nullptr, [this, Side]() { ToggleDeckPanel(Side, TEXT("button")); },
                          FMargin(8, 3), FLinearColor(G, G, G, 1.0f),
                          SNew(STextBlock).Text(FText::FromString(Label)).Font(FCoreStyle::GetDefaultFontStyle("Bold", 12)));
    };
    PanelsBox->AddSlot().AutoHeight().Padding(0, 4, 0, 0)
        [SNew(SHorizontalBox) +
         SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 6, 0)
             [DeckButton(ES09DeckSide::Own, TEXT("hud.deck.own"), TEXT("YOUR DECK  (K)"))] +
         SHorizontalBox::Slot().AutoWidth()
             [DeckButton(ES09DeckSide::Opponent, TEXT("hud.deck.opp"), TEXT("OPP DECK  (Shift+K)"))]];
  }
  if (bDiscardBrowserOpen) {
    for (int32 Pile = 0; Pile < 2; ++Pile) {
      const FS09PlayerPanel* Panel =
          Pile == 0 ? Hud.ViewerPanel() : Hud.OpponentPanel();
      if (!Panel) continue;
      PanelsBox->AddSlot().AutoHeight().Padding(0, 6, 0, 0)
          [SNew(STextBlock)
               .Text(FText::FromString(FString::Printf(
                   TEXT("%s discard (%d)%s"), Pile == 0 ? TEXT("your") : TEXT("opponent"),
                   Panel->Discard.Num(), Panel->bDiscardStale ? TEXT(" ~") : TEXT(""))))
               .Font(FCoreStyle::GetDefaultFontStyle("Bold", 12))
               .ColorAndOpacity(FSlateColor(FLinearColor(0.85f, 0.85f, 0.65f)))];
      if (Panel->Discard.Num() == 0) {
        PanelsBox->AddSlot().AutoHeight()
            [SNew(STextBlock).Text(FText::FromString(TEXT("(empty)")))
                 .Font(FCoreStyle::GetDefaultFontStyle("Regular", 12))
                 .ColorAndOpacity(FSlateColor(FLinearColor(0.6f, 0.6f, 0.6f, 1.0f)))];
        continue;
      }
      TSharedRef<SWrapBox> Wrap = SNew(SWrapBox);
      int32 ChipIndex = 0;
      for (const FS09CardView& Card : Panel->Discard) {
        const int32 P = Pile;
        const int32 I = ChipIndex++;
        // Hidden entry: position number only - no name, no values, ever.
        const FString Chip = Card.bHidden
                                 ? FString::Printf(TEXT("%d face-down"), I + 1)
                                 : FString::Printf(TEXT("%d %s"), I + 1, *Card.Name);
        const bool bChipSelected = Pile == DiscardBrowserPile &&
                                   I == DiscardBrowserIndex;
        Wrap->AddSlot().Padding(2)
            [MakeHudPress(
                 FName(*FString::Printf(TEXT("discard.%d.%s"), P, *Card.InstanceId)),
                 nullptr,
                 [this, P, I]() {
                   HandleDiscardCardClick(P, I);
                 },
                 FMargin(8, 3),
                 FLinearColor(bChipSelected ? 0.42f : 0.22f, bChipSelected ? 0.42f : 0.22f,
                              bChipSelected ? 0.42f : 0.22f, 1.0f),
                 SNew(STextBlock).Text(FText::FromString(Chip))
                      .Font(FCoreStyle::GetDefaultFontStyle("Bold", 12)))];
      }
      PanelsBox->AddSlot().AutoHeight()
          [SNew(SBox).WidthOverride(370)[Wrap]];
    }
    PanelsBox->AddSlot().AutoHeight().Padding(0, 4, 0, 0)
        [SNew(STextBlock)
             .Text(FText::FromString(
                 TEXT("Up/Down switch pile; Left/Right or click selects; Esc closes")))
             .Font(FCoreStyle::GetDefaultFontStyle("Regular", 11))
             .ColorAndOpacity(FSlateColor(FLinearColor(0.6f, 0.6f, 0.6f, 1.0f)))];
  }

  // DE-026 (SD-26): while the hand is lowered for a board pick the hand-card preview is not drawn (it never covers
  // the field); the inspection itself stays and comes back with the hand
  if (bInspecting && !(MatchPresentation->bHandPreviewHidden && InspectedSource == 0) && !UmInspectOnUmg()) {  // VS-4 H13: UMG INSPECT
    static const TCHAR* SourceLabels[4] = {TEXT("hand"), TEXT("your discard"),
                                           TEXT("opponent discard"), TEXT("deck")};  // VS-3 HB-28: 3 = a deck row
    const int32 Source = FMath::Clamp(InspectedSource, 0, 3);
    TArray<FString> Lines;
    BuildInspectorLines(InspectedCard, Lines);
    TSharedRef<SVerticalBox> InspectorBox = SNew(SVerticalBox);
    InspectorBox->AddSlot().AutoHeight().Padding(0, 0, 0, 2)
        [SNew(STextBlock)
             .Text(FText::FromString(FString::Printf(TEXT("inspector: %s"),
                                                     SourceLabels[Source])))
             .Font(FCoreStyle::GetDefaultFontStyle("Bold", 12))
             .ColorAndOpacity(FSlateColor(FLinearColor(0.85f, 0.85f, 0.65f)))];
    for (int32 LineIndex = 0; LineIndex < Lines.Num(); ++LineIndex) {
      InspectorBox->AddSlot().AutoHeight()
          [SNew(STextBlock)
               .Text(FText::FromString(Lines[LineIndex]))
               .Font(FCoreStyle::GetDefaultFontStyle(
                   LineIndex == 0 ? "Bold" : "Regular", 12))
               .AutoWrapText(true)
               .ColorAndOpacity(FSlateColor(FLinearColor(0.92f, 0.92f, 0.92f, 1.0f)))];
    }
    PanelsBox->AddSlot().AutoHeight().Padding(0, 6, 0, 0)
        [SNew(SBorder)
             .BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush"))
             .BorderBackgroundColor(FSlateColor(FLinearColor(0.05f, 0.05f, 0.08f, 0.85f)))
             .Padding(6)
             [SNew(SBox).WidthOverride(370)[InspectorBox]]];
  }

  RefreshHudCommandPanel();
}

void AS08FlowGameMode::RefreshUi() {
  UpdateLegacyRootVisibility();
  // HB-02: the command echo and AUTO toasts only with -S09Markers; a toast without text is not drawn at all
  // VS-4 HB-40: the keyed toasts are UMG; the Slate line only on -S08SlateHud=toast (non-keyed ones under -S09Markers)
  const FString ShownToast = UmHudSlateToast(S08HudDebug::PlayerToast(Toast));
  if (ToastHudLine.IsValid()) {
    ToastHudLine.Pin()->SetText(FText::FromString(ShownToast));
  }
  if (ToastHudBorder.IsValid()) {
    ToastHudBorder.Pin()->SetVisibility(
        ShownToast.IsEmpty() ? EVisibility::Collapsed : EVisibility::Visible);
  }
  if (StatusLine.IsValid()) {
    const TCHAR* Names[] = {TEXT("BOOT"), TEXT("LOGIN done"), TEXT("LOBBY"), TEXT("ROOM"),
                            TEXT("STARTED"), TEXT("FAILED")};
    StatusLine.Pin()->SetText(FText::FromString(FString::Printf(
        TEXT("stage: %s   user: %s"), Names[static_cast<int32>(Flow->GetStage())],
        *Flow->GetUsername())));
  }
  if (RoomLine.IsValid() && Flow.IsValid()) {
    const FS08RoomState& R = Flow->GetRoom();
    RoomLine.Pin()->SetText(FText::FromString(FString::Printf(
        TEXT("room %s  code %s  status %s  mode %s"), *R.GameId, *R.Code, *R.Status, *R.Mode)));
  }
  if (PlayersLine.IsValid() && Flow.IsValid()) {
    const FS08RoomState& R = Flow->GetRoom();
    FString Line;
    for (const FS08RoomPlayer& P : R.Players) {
      if (!Line.IsEmpty()) Line += TEXT(" | ");
      Line += FString::Printf(TEXT("%s%s hero=%s ready=%d"), *P.Username,
                              R.IsHost(P.UserId) ? TEXT("(host)") : TEXT(""),
                              *P.HeroId, P.bIsReady ? 1 : 0);
    }
    PlayersLine.Pin()->SetText(FText::FromString(Line));
  }
  if (BoardLine.IsValid() && Flow.IsValid()) {
    FString Line = FString::Printf(TEXT("board %dx%d  fighters %d  seq %d  phase %s  turn %s"),
                                   MatchState.BoardModel.Width, MatchState.BoardModel.Height, MatchState.Fighters.Num(),
                                   Flow->GetAppliedSnapshot().SequenceNumber,
                                   *Flow->GetAppliedSnapshot().Phase,
                                   Flow->IsMyTurn() ? TEXT("yours") : TEXT("opponent"));
    if (!SelectedFighterId.IsEmpty()) {
      for (const FS08BoardFighter& Fighter : MatchState.Fighters) {
        if (Fighter.Id == SelectedFighterId) {
          Line += FString::Printf(TEXT("  selected %s [%s] at (%d,%d)"), *Fighter.Label,
                                  *Fighter.Id, Fighter.X, Fighter.Y);
        }
      }
    }
    BoardLine.Pin()->SetText(FText::FromString(Line));
  }
  if (ToastLine.IsValid()) {
    ToastLine.Pin()->SetText(FText::FromString(Toast));
  }
  if (ProblemLine.IsValid() && Flow.IsValid()) {
    if (Flow->IsInputBlocked()) {
      ProblemLine.Pin()->SetText(FText::FromString(
          TEXT("INPUT BLOCKED - critical fields invalid: ") +
          FString::Join(Flow->GetCriticalProblems(), TEXT("; "))));
    } else {
      FString Reason;
      if (Flow->CanIssueGameplayCommand(Reason)) {
        ProblemLine.Pin()->SetText(FText::FromString(TEXT("input allowed")));
      } else {
        ProblemLine.Pin()->SetText(FText::FromString(TEXT("command gate: ") + Reason));
      }
    }
  }
  if (TraceBox.IsValid()) {
    TraceBox->ClearChildren();
    for (const FString& Line : TraceLines) {
      TraceBox->AddSlot().AutoHeight()
          [SNew(STextBlock).Text(FText::FromString(Line))
               .Font(FCoreStyle::GetDefaultFontStyle("Mono", 8))
               .ColorAndOpacity(FSlateColor(FLinearColor(0.7f, 0.7f, 0.7f)))];
    }
  }
}
