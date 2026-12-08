// ART-004 art HUD widget construction, combat icon, fighter plate, and board label placement.
#include "S08FlowGameMode.h"
#include "S08FlowGameModeInternal.h"
#include "S08BoardActor.h"
#include "S08FighterActor.h"
#include "S08ArtLook.h"
#include "S08Render.h"
#include "S08IconMotion.h"
#include "S08ArtHudStyle.h"
#include "S08ArtHudText.h"
#include "S08ArtHudViews.h"
#include "S08AnimatedIconWidget.h"
#include "S08ArtHudWidgets.h"
#include "S08Team.h"
#include "S08TraceLog.h"
#include "UI/UmCardMedia.h"
#include "UI/UmHudScale.h"
#include "UI/UmTeamChip.h"
#include "UI/UmText.h"
#include "UI/UmWorldLayer.h"
#include "UI/UmWorldDamage.h"
#include "Blueprint/UserWidget.h"
#include "Dom/JsonObject.h"
#include "Dom/JsonValue.h"
#include "Engine/Engine.h"
#include "Engine/GameViewportClient.h"
#include "Engine/Texture2D.h"
#include "Engine/World.h"
#include "Misc/CommandLine.h"
#include "Styling/SlateTypes.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/Layout/SConstraintCanvas.h"
#include "Widgets/SBoxPanel.h"

// ---- ART-004 stage 3 T2.2: art HUD, zoom input and QA-010 traces -----------
//
// Everything below is active only on a live art board
// (BoardActor->IsArtActive(), i.e. -ArtPreview on a board with a profile in
// Config/ArtBoards/S08ArtBoardProfiles.json - Cobble 5x6 or a T3.2 fixture);
// the grey S08/S09 paths never build a plate or an icon. Colors that a pixel
// gate may look for are sRGB bytes through FLinearColor(FColor(...)) (memory
// ue-pipeline-traps 9): SColorBlock/SBorder tints are linear and the back
// buffer converts back, so the PNG carries exactly these bytes.

void AS08FlowGameMode::BuildArtHudWidgets(const TSharedRef<SConstraintCanvas>& Canvas) {
  // BuildUi runs before BeginPlay opens the trace file: these lines are kept
  // in ArtHud.PendingTrace and flushed right after FS08Trace::Open().
  const TCHAR* Cmd = FCommandLine::Get();
  // ART-DEFAULT (2026-10-04, S08ArtLook.h): the art HUD layer - plate, screen tags, team chips, the target token and
  // the damage number - is part of the accepted look: default on, -S08GreyBoard off. -ArtPreview is the review tooling
  // only (the icon probe and the flag input plan below).
  const bool bArtLook = S08ArtLook::Enabled();
  const bool bReview = S08ArtLook::ReviewTooling();
  ArtHud.bEnabled = bArtLook && !FParse::Param(Cmd, TEXT("ArtPreviewNoPlate"));
  ArtHud.bIconProbe = bArtLook && bReview && FParse::Param(Cmd, TEXT("ArtPreviewIconProbe"));
  FString SizeText;
  FParse::Value(Cmd, TEXT("ArtPreviewIconSize="), SizeText);
  ArtHud.IconSize = S08ParseIconSize(SizeText, 32);
  // W5b-R D-2 / D-1 flags.
  {
    FString ModeText;
    FParse::Value(Cmd, TEXT("S08TeamColorMode="), ModeText);
    ES08TeamColorMode Mode = ES08TeamColorMode::Absolute;
    if (!S08ParseTeamColorMode(ModeText, Mode)) {
      ArtHud.PendingTrace.Add(FString::Printf(
          TEXT("HUD team colour mode '%s' refused (absolute/relative only) - using absolute"), *ModeText));
      Mode = ES08TeamColorMode::Absolute;
    }
    ArtHud.TeamColorMode = static_cast<uint8>(Mode);
    FString Names;
    FParse::Value(Cmd, TEXT("ArtPreviewTagNames="), Names);
    ArtHud.bTagNamesAll = Names.Equals(TEXT("all"), ESearchCase::IgnoreCase);
  }
  if (ArtHud.IconSize == 0) {
    ArtHud.PendingTrace.Add(FString::Printf(TEXT("HUD icon size '%s' refused (24/32/48 only) - using 32"), *SizeText));
    ArtHud.IconSize = 32;
  }
  // Exact-size combat icon textures (no mips, UI group): a 1254 px concept
  // drawn at 24 px without mips aliases badly, so each size is its own
  // pre-filtered texture (tools/art/art004_hud_icon_import.py).
  if (bArtLook) {
    // W5b-R D-5: the opaque target token (dark body, light rim); the T2.2 concept size stays the fallback.
    const FString TokenPath = FString::Printf(TEXT("/Game/ArtTests/ARTMarkers/Textures/T_UI_Action_AttackToken_%d"),
                                              ArtHud.IconSize);
    const FString ConceptPath = FString::Printf(TEXT("/Game/ArtTests/ARTMarkers/Textures/T_UI_Action_Attack_%d"),
                                                ArtHud.IconSize);
    UTexture2D* Texture = S08LegacyRender() ? nullptr : LoadObject<UTexture2D>(nullptr, *TokenPath);
    const FString Path = Texture ? TokenPath : ConceptPath;
    if (!Texture) Texture = LoadObject<UTexture2D>(nullptr, *ConceptPath);
    ArtHud.IconTexturePath = Texture ? Path : FString(TEXT("none"));
    // W5b-R D-3, VS-2 IC-44 / IC-45: team shape chips (circle P1 / hexagon P2) tinted by the chip colour - the v3
    // team-chip export for the carrier's chip su (UI/UmTeamChip.h), -S08IconLegacy the mvp-v1 12 px chips.
    const UmTeamChip::FUmTeamChipBrushes Chips =
        UmTeamChip::Load(FS08ArtHudTagStyle().ChipSu, UmHudScale::Current().PxPerSu(), FCommandLine::Get());
    const bool bChips = !S08LegacyRender() && Chips.bReady;
    if (bChips) {
      for (UTexture2D* Chip : Chips.Textures) ArtHudAssets.Add(Chip);
      ArtHud.ChipCircleBrush = Chips.Brushes[0];
      ArtHud.ChipHexBrush = Chips.Brushes[1];
    }
    ArtHud.bChipBrushes = bChips;
    ArtHud.PendingTrace.Add(FString::Printf(TEXT("HUD team chips ready=%d %s mode=%s tagNames=%s"), bChips ? 1 : 0,
                                            *Chips.TraceFields(),
                                            S08TeamColorModeName(static_cast<ES08TeamColorMode>(ArtHud.TeamColorMode)),
                                            ArtHud.bTagNamesAll ? TEXT("all") : TEXT("rule")));
    ArtHud.bIconTextureReady = Texture != nullptr;
    if (Texture) {
      ArtHudAssets.Add(Texture);
      ArtHud.IconBrush.SetResourceObject(Texture);
      ArtHud.IconBrush.ImageSize = FVector2D(ArtHud.IconSize, ArtHud.IconSize);
      ArtHud.IconBrush.DrawAs = ESlateBrushDrawType::Image;
      ArtHud.IconBrush.Tiling = ESlateBrushTileType::NoTile;
    }
    ArtHud.PendingTrace.Add(FString::Printf(TEXT("HUD icon texture size=%d ready=%d path=%s texture=%dx%d probe=%d plate=%d"),
                                     ArtHud.IconSize, Texture ? 1 : 0, *Path,
                                     Texture ? Texture->GetSizeX() : 0, Texture ? Texture->GetSizeY() : 0,
                                     ArtHud.bIconProbe ? 1 : 0, ArtHud.bEnabled ? 1 : 0));
    FString PlanText;
    if (bReview && FParse::Value(Cmd, TEXT("ArtPreviewInputPlan="), PlanText) && !PlanText.IsEmpty()) {
      FString Error;
      if (S08ParseInputPlan(PlanText, ArtHud.Plan, Error)) {
        // BuildUi runs before BeginPlay parses -ArtPreviewShotAfter: read it here.
        float ShotAfter = -1.0f;
        FParse::Value(Cmd, TEXT("ArtPreviewShotAfter="), ShotAfter);
        float After = ShotAfter >= 0.0f ? ShotAfter + 1.5f : 30.0f;
        FParse::Value(Cmd, TEXT("ArtPreviewInputAfter="), After);
        float StepSeconds = 0.35f;
        FParse::Value(Cmd, TEXT("ArtPreviewInputStep="), StepSeconds);
        ArtHud.PlanStartAt = After;
        ArtHud.PlanStepSeconds = FMath::Clamp(StepSeconds, 0.05f, 5.0f);
        ArtHud.PendingTrace.Add(FString::Printf(TEXT("INPUT plan src=flag steps=%d after=%.2f step=%.2f plan=%s"),
                                         ArtHud.Plan.Num(), ArtHud.PlanStartAt, ArtHud.PlanStepSeconds,
                                         *PlanText));
      } else {
        ArtHud.PendingTrace.Add(FString::Printf(TEXT("INPUT plan src=flag REFUSED: %s"), *Error));
      }
    }
  }

  // ---- W4-C hybrid HUD: views (S08ArtHudViews.h). -ArtHudImpl=umg (default:
  // the WBP children of the UMG widget classes, else their code default tree)
  // | slate (the T2.2 Slate widgets, transitional) | compare (UMG shown + a
  // Slate twin at render opacity 0 in the same slot geometry; both traced).
  FString ImplText;
  FParse::Value(Cmd, TEXT("ArtHudImpl="), ImplText);
  ES08ArtHudImpl Impl = ES08ArtHudImpl::Umg;
  if (!S08ParseArtHudImpl(ImplText, Impl)) {
    ArtHud.PendingTrace.Add(FString::Printf(TEXT("HUD art impl '%s' refused (umg/slate/compare only) - using umg"),
                                            *ImplText));
    Impl = ES08ArtHudImpl::Umg;
  }
  ArtHud.Impl = static_cast<uint8>(Impl);
  ArtHud.bTextTableReady = S08ArtHudText::EnsureTable();
  // The plate and the icon exist only on the art look (bEnabled and the icon both require it); a -S08GreyBoard run
  // (the S09 HUD harness) gets no art layer.
  if (!bArtLook) return;

  const bool bUmg = Impl != ES08ArtHudImpl::Slate;
  const bool bSlate = Impl != ES08ArtHudImpl::Umg;
  const bool bTwinSlate = Impl == ES08ArtHudImpl::Compare;
  if (Impl == ES08ArtHudImpl::Alternate) {
    // Same-process A/B: starts after the evidence shot (-ArtPreviewShotAfter
    // + 4 s: no screenshot hitch or camera tween inside a bucket), swaps every
    // -ArtHudAlternateSeconds (default 3); -ArtHudAlternateFirst=slate flips
    // the order so runs can balance it.
    FParse::Value(Cmd, TEXT("ArtHudAlternateSeconds="), ArtHud.AlternateSeconds);
    ArtHud.AlternateSeconds = FMath::Clamp(ArtHud.AlternateSeconds, 1.0f, 60.0f);
    float ShotAfter = -1.0f;
    FParse::Value(Cmd, TEXT("ArtPreviewShotAfter="), ShotAfter);
    ArtHud.AlternateStartAt = ShotAfter >= 0.0f ? ShotAfter + 4.0f : 0.0f;
    FParse::Value(Cmd, TEXT("ArtHudAlternateStart="), ArtHud.AlternateStartAt);
    FString First;
    FParse::Value(Cmd, TEXT("ArtHudAlternateFirst="), First);
    ArtHud.AlternateFirst = First.Equals(TEXT("slate"), ESearchCase::IgnoreCase) ? 1 : 0;
    ArtHud.PendingTrace.Add(FString::Printf(TEXT("HUD alternate config periodS=%.1f startAt=%.1f first=%s"),
                                            ArtHud.AlternateSeconds, ArtHud.AlternateStartAt,
                                            ArtHud.AlternateFirst ? TEXT("slate") : TEXT("umg")));
  }
  UWorld* World = GetWorld();
  auto AddPlate = [&](const TSharedRef<IS08ArtPlateView>& View, bool bTwin) {
    const FVector2D Size = View->SizeSu();
    Canvas->AddSlot()
        .Anchors(FAnchors(0.0f, 0.0f))
        .Alignment(FVector2D(0.0f, 0.0f))
        .AutoSize(false)
        .Offset(FMargin(0.0f, 0.0f, Size.X, Size.Y))
        .Expose(View->Slot)[View->GetRoot()];
    View->SetShown(false);
    View->SetTwin(bTwin);
    if (ArtHud.bChipBrushes) View->SetTeamShapeBrushes(ArtHud.ChipCircleBrush, ArtHud.ChipHexBrush);
    ArtHud.PlateViews.Add(View);
  };
  auto AddIcon = [&](const TSharedRef<IS08ArtIconView>& View, bool bTwin) {
    Canvas->AddSlot()
        .Anchors(FAnchors(0.0f, 0.0f))
        .Alignment(FVector2D(0.0f, 0.0f))
        .AutoSize(false)
        .Offset(FMargin(0.0f, 0.0f, ArtHud.IconSize, ArtHud.IconSize))
        .Expose(View->Slot)[View->GetRoot()];
    View->SetIconBrush(ArtHud.IconBrush);
    View->SetShown(false);
    View->SetTwin(bTwin);
    ArtHud.IconViews.Add(View);
  };
  auto WidgetLine = [this](const TCHAR* What, UClass* Class, const TCHAR* Source, bool bParts,
                           const FString& Missing, bool bCodeDefault) {
    ArtHud.PendingTrace.Add(FString::Printf(
        TEXT("HUD art widget %s impl=umg source=%s class=%s parts=%d missing=%s codeDefaultTree=%d"), What, Source,
        Class ? *Class->GetPathName() : TEXT("none"), bParts ? 1 : 0, Missing.IsEmpty() ? TEXT("-") : *Missing,
        bCodeDefault ? 1 : 0));
  };
  // W5b-R D-1: screen tags FIRST (they paint under the plate, the icon and the damage number).
  if (World && !S08LegacyRender()) {
    UClass* TagClass = S08LoadArtHudWidgetClass(US08ArtTagWidget::WidgetBlueprintPath, US08ArtTagWidget::StaticClass());
    UClass* TagUse = TagClass ? TagClass : US08ArtTagWidget::StaticClass();
    int32 Made = 0;
    FString MissingAll;
    bool bCodeDefault = false;
    for (int32 I = 0; I < 8; ++I) {
      US08ArtTagWidget* Tag = CreateWidget<US08ArtTagWidget>(World, TagUse);
      if (!Tag) break;
      FString Missing;
      if (!Tag->HasAllParts(&Missing)) {
        MissingAll = Missing;
        break;
      }
      bCodeDefault = Tag->UsesCodeDefaultTree();
      ArtHudWidgets.Add(Tag);
      if (ArtHud.bChipBrushes) Tag->SetTeamShapeBrushes(ArtHud.ChipCircleBrush, ArtHud.ChipHexBrush);
      UmWorldLayer::SetupTag(*Tag);  // VS-4 HB-45: the H12 tag (rollback -S08SlateHud=tag)
      Tag->SetVisibility(ESlateVisibility::Collapsed);
      FS08ArtHudRuntime::FTagSlot TagSlot;
      TagSlot.Widget = Tag;
      Canvas->AddSlot()
          .Anchors(FAnchors(0.0f, 0.0f))
          .Alignment(FVector2D(0.0f, 0.0f))
          .AutoSize(true)
          .Offset(FMargin(0.0f, 0.0f, 0.0f, 0.0f))
          .Expose(TagSlot.Slot)[Tag->TakeWidget()];
      ArtHud.Tags.Add(TagSlot);
      ++Made;
    }
    ArtHud.bTagsEnabled = Made == 8;
    ArtHud.PendingTrace.Add(FString::Printf(
        TEXT("HUD art widget tag impl=umg source=%s class=%s count=%d missing=%s codeDefaultTree=%d"),
        TagClass ? US08ArtTagWidget::WidgetBlueprintPath : TEXT("code-default"), *TagUse->GetPathName(), Made,
        MissingAll.IsEmpty() ? TEXT("-") : *MissingAll, bCodeDefault ? 1 : 0));
  }
  bool bUmgPlate = false;
  bool bUmgIcon = false;
  if (bUmg && World) {
    // Plate: the designer's WBP when it is cooked, else the class's code
    // default tree (identical to the Slate plate by construction and test).
    UClass* PlateClass = S08LoadArtHudWidgetClass(US08ArtPlateWidget::WidgetBlueprintPath,
                                                  US08ArtPlateWidget::StaticClass());
    UClass* PlateUse = PlateClass ? PlateClass : US08ArtPlateWidget::StaticClass();
    if (US08ArtPlateWidget* Plate = CreateWidget<US08ArtPlateWidget>(World, PlateUse)) {
      FString Missing;
      const bool bParts = Plate->HasAllParts(&Missing);
      const TCHAR* Source = PlateClass ? US08ArtPlateWidget::WidgetBlueprintPath : TEXT("code-default");
      WidgetLine(TEXT("plate"), PlateUse, Source, bParts, Missing, Plate->UsesCodeDefaultTree());
      if (bParts) {
        ArtHudWidgets.Add(Plate);
        UmWorldLayer::SetupPlate(*Plate);  // VS-4 HB-46: the H12 plate (rollback -S08SlateHud=plate)
        AddPlate(S08MakeUmgPlateView(*Plate, Source), false);
        bUmgPlate = true;
      }
    }
    // HUD icon motion v3 (RD-1, ART-011 accepted by delegation 2026-10-03): the combat token is the animated
    // `action-attack-token` (appear, 1 Hz pulse, leave; S08AnimatedIconWidget.h) by default; -S08IconLegacy and the
    // -S08LegacyRender diagnostic keep the W5b-R token widget below.
    if (S08IconMotion::UseAnimatedCombatToken(FCommandLine::Get()) && !S08LegacyRender()) {
      if (US08AnimatedIconWidget* Motion = CreateWidget<US08AnimatedIconWidget>(World, US08AnimatedIconWidget::StaticClass())) {
        WidgetLine(TEXT("icon"), US08AnimatedIconWidget::StaticClass(), TEXT("icon-motion-v3"), true, FString(), true);
        // SHOT/ICON trace lines name the texture really drawn (qa010 reads `texture=`).
        ArtHud.IconTexturePath = S08IconMotion::TextureObjectPath(TEXT("action-attack-token"), 0, ArtHud.IconSize);
        ArtHudWidgets.Add(Motion);
        AddIcon(S08MakeAnimatedIconView(*Motion, ArtHud.IconSize), false);
        bUmgIcon = true;
      }
    }
    UClass* IconClass = bUmgIcon ? nullptr
                                 : S08LoadArtHudWidgetClass(US08ArtIconWidget::WidgetBlueprintPath,
                                                            US08ArtIconWidget::StaticClass());
    UClass* IconUse = IconClass ? IconClass : US08ArtIconWidget::StaticClass();
    if (US08ArtIconWidget* IconWidget = bUmgIcon ? nullptr : CreateWidget<US08ArtIconWidget>(World, IconUse)) {
      FString Missing;
      const bool bParts = IconWidget->HasAllParts(&Missing);
      const TCHAR* Source = IconClass ? US08ArtIconWidget::WidgetBlueprintPath : TEXT("code-default");
      WidgetLine(TEXT("icon"), IconUse, Source, bParts, Missing, IconWidget->UsesCodeDefaultTree());
      if (bParts) {
        ArtHudWidgets.Add(IconWidget);
        AddIcon(S08MakeUmgIconView(*IconWidget, Source), false);
        bUmgIcon = true;
      }
    }
  }
  // Slate: the transitional path, the compare twin, and the fallback when a
  // UMG widget could not be created (traced above with parts=0).
  if (bSlate || !bUmgPlate) {
    AddPlate(S08MakeSlatePlateView(FS08ArtHudPlateStyle()), bUmgPlate && bTwinSlate);
  }
  if (bSlate || !bUmgIcon) {
    AddIcon(S08MakeSlateIconView(), bUmgIcon && bTwinSlate);
  }
  // W5b-R D-1: the damage number LAST (above the tags, the plate and the icon).
  if (World && ArtHud.bTagsEnabled) {
    UClass* DamageClass =
        S08LoadArtHudWidgetClass(US08ArtDamageWidget::WidgetBlueprintPath, US08ArtDamageWidget::StaticClass());
    UClass* DamageUse = DamageClass ? DamageClass : US08ArtDamageWidget::StaticClass();
    US08ArtDamageWidget* Damage = CreateWidget<US08ArtDamageWidget>(World, DamageUse);
    FString Missing;
    if (Damage && Damage->HasAllParts(&Missing)) {
      ArtHudWidgets.Add(Damage);
      Damage->SetVisibility(ESlateVisibility::Collapsed);
      ArtHud.DamageWidget = Damage;
      Damage->SetV2(UmWorldDamage::DamageV2());  // VS-6 F2 FX-22: the «−N» / «+N» capsules (rollback -S08SlateHud=damage)
      Canvas->AddSlot()
          .Anchors(FAnchors(0.0f, 0.0f))
          .Alignment(FVector2D(0.0f, 0.0f))
          .AutoSize(true)
          .Offset(FMargin(0.0f, 0.0f, 0.0f, 0.0f))
          .Expose(ArtHud.DamageSlot)[Damage->TakeWidget()];
    }
    ArtHud.PendingTrace.Add(FString::Printf(
        TEXT("HUD art widget damage impl=umg source=%s class=%s parts=%d missing=%s codeDefaultTree=%d"),
        DamageClass ? US08ArtDamageWidget::WidgetBlueprintPath : TEXT("code-default"), *DamageUse->GetPathName(),
        ArtHud.DamageWidget ? 1 : 0, Missing.IsEmpty() ? TEXT("-") : *Missing,
        (Damage && Damage->UsesCodeDefaultTree()) ? 1 : 0));
  }
}

void AS08FlowGameMode::UpdateArtHud(float DeltaSeconds) {
  const bool bBoard = BoardActor && BoardActor->IsArtActive() && Flow.IsValid() &&
                      Flow->GetStage() == ES08Stage::Started;
  const bool bActive = ArtHud.bEnabled && bBoard && !IsResultScreenShown();
  if (bBoard && !ArtHud.bConfigTraced && BoardInput->CameraZoom.IsReady()) {
    ArtHud.bConfigTraced = true;
    FS08Trace::Write(FString::Printf(TEXT("HUD art layer plate=%d iconSize=%d iconTexture=%d iconProbe=%d plan=%d"),
                                     ArtHud.bEnabled ? 1 : 0, ArtHud.IconSize, ArtHud.bIconTextureReady ? 1 : 0,
                                     ArtHud.bIconProbe ? 1 : 0, ArtHud.Plan.Num()));
    // W4-C: which views draw the layer (shown first; compare adds the twin).
    TArray<FString> PlateViews, IconViews;
    for (const TSharedPtr<IS08ArtPlateView>& View : ArtHud.PlateViews) {
      PlateViews.Add(FString::Printf(TEXT("%s%s:%s"), View->ImplName(), View->bTwin ? TEXT("(twin)") : TEXT(""),
                                     *View->Source()));
    }
    for (const TSharedPtr<IS08ArtIconView>& View : ArtHud.IconViews) {
      IconViews.Add(FString::Printf(TEXT("%s%s:%s"), View->ImplName(), View->bTwin ? TEXT("(twin)") : TEXT(""),
                                    *View->Source()));
    }
    const TArray<FString> MissingKeys = S08ArtHudText::MissingKeys();
    FS08Trace::Write(FString::Printf(
        TEXT("HUD art impl=%s plateViews=%s iconViews=%s textTable=%s entries=%d missingKeys=%d%s%s"),
        S08ArtHudImplName(static_cast<ES08ArtHudImpl>(ArtHud.Impl)),
        PlateViews.Num() ? *FString::Join(PlateViews, TEXT(",")) : TEXT("none"),
        IconViews.Num() ? *FString::Join(IconViews, TEXT(",")) : TEXT("none"), *S08ArtHudText::TableId.ToString(),
        S08ArtHudText::NumEntries(), MissingKeys.Num(), MissingKeys.Num() ? TEXT(" missing=") : TEXT(""),
        *FString::Join(MissingKeys, TEXT(","))));
  }
  if (bBoard) {
    RunArtPreviewInputPlan();
    UpdateHover();
  }
  UpdatePlate(bActive);
  UpdateCombatIcon(bActive);
  // W4-C alternate mode: one view pair visible at a time, swapped every
  // AlternateSeconds while the plate is on screen (the same-process A/B of
  // the game-thread cost; PERF skips the first frames after each swap).
  ++ArtHud.FramesSinceSwap;
  if (static_cast<ES08ArtHudImpl>(ArtHud.Impl) == ES08ArtHudImpl::Alternate && ArtHud.bPlateVisible &&
      ArtHud.PlateViews.Num() > 1) {
    const bool bStart = !ArtHud.bAlternateStarted && Elapsed >= ArtHud.AlternateStartAt;
    if (bStart || (ArtHud.bAlternateStarted && Elapsed >= ArtHud.NextSwapAt)) {
      // Close the period that just ended: one line per period, so the A/B can
      // be paired period by period (robust to bursts of external CPU load).
      if (ArtHud.bAlternateStarted && S08GmInternal::ArtProbe().PeriodGameMs.Num() > 0) {
        FS08Trace::Write(FString::Printf(
            TEXT("HUD alternate period=%d impl=%s frames=%d gameAvg=%.3f gameP50=%.3f gameP95=%.3f gpuP95=%.3f"),
            ArtHud.Swaps, ArtHud.PlateViews[ArtHud.ActiveView]->ImplName(), S08GmInternal::ArtProbe().PeriodGameMs.Num(),
            S08GmInternal::PerfMean(S08GmInternal::ArtProbe().PeriodGameMs), S08GmInternal::PerfPercentile(S08GmInternal::ArtProbe().PeriodGameMs, 0.50f),
            S08GmInternal::PerfPercentile(S08GmInternal::ArtProbe().PeriodGameMs, 0.95f), S08GmInternal::PerfPercentile(S08GmInternal::ArtProbe().PeriodGpuMs, 0.95f)));
      }
      S08GmInternal::ArtProbe().PeriodGameMs.Reset();
      S08GmInternal::ArtProbe().PeriodGpuMs.Reset();
      ArtHud.ActiveView = bStart ? ArtHud.AlternateFirst : 1 - ArtHud.ActiveView;
      ArtHud.bAlternateStarted = true;
      ArtHud.NextSwapAt = Elapsed + ArtHud.AlternateSeconds;
      ArtHud.FramesSinceSwap = 0;
      ++ArtHud.Swaps;
      for (int32 Index = 0; Index < ArtHud.PlateViews.Num(); ++Index) {
        ArtHud.PlateViews[Index]->SetShown(ArtHud.IsViewShown(Index, true));
      }
      for (int32 Index = 0; Index < ArtHud.IconViews.Num() && ArtHud.bIconVisible; ++Index) {
        ArtHud.IconViews[Index]->SetShown(ArtHud.IsViewShown(Index, true));
      }
      ArtHud.PlateStableFrames = 0;  // the newly shown view paints next frame
      FS08Trace::Write(FString::Printf(TEXT("HUD alternate swap=%d active=%s elapsed=%.2f"), ArtHud.Swaps,
                                       ArtHud.PlateViews[ArtHud.ActiveView]->ImplName(), Elapsed));
    }
  }
  // W4-C compare mode: besides the SHOT blocks, a same-frame parity sample of
  // both views every 0.5 s while the plate stands still (camera tweens and
  // flag input plans move it between samples).
  if (static_cast<ES08ArtHudImpl>(ArtHud.Impl) == ES08ArtHudImpl::Compare && ArtHud.bPlateVisible &&
      ArtHud.PlateStableFrames >= 2 && Elapsed >= ArtHud.NextCompareSampleAt) {
    ArtHud.NextCompareSampleAt = Elapsed + 0.5f;
    ++ArtHud.CompareSamples;
    WriteArtHudWidgetLines(FString::Printf(TEXT("HUD sample=%d "), ArtHud.CompareSamples));
  }
  if (BoardActor) {
    BoardActor->SetLabelPresentation(bActive && ArtHud.bPlateVisible ? ArtHud.PlateFighterId : FString());
    // W5b-R D-1: the screen tag layer replaces the world TextRender labels / damage text on the art board.
    BoardActor->SetScreenLabelMode(ArtHud.bTagsEnabled && bBoard);
  }
}

void AS08FlowGameMode::UpdateCombatIcon(bool bActive) {
  if (ArtHud.IconViews.Num() == 0) return;
  FString Target;
  FString Source;
  if (bActive && BoardActor) {
    if (!BoardActor->GetCombatTargetId().IsEmpty()) {
      Target = BoardActor->GetCombatTargetId();
      Source = TEXT("combat");
    } else if (ArtHud.bIconProbe) {
      // Flag probe (src=flag): the nearest living enemy of the viewer's hero
      // carries the icon so K2 frames can measure it at 24/32/48 px without a
      // combat. It is not a server state and never sends a command.
      const FS08BoardFighter* OwnHero = nullptr;
      for (const FS08BoardFighter& F : MatchState.Fighters) {
        if (F.OwnerId == Flow->GetUserId() && F.bIsHero && F.IsAlive()) OwnHero = &F;
      }
      int32 BestDist = MAX_int32;
      for (const FS08BoardFighter& F : MatchState.Fighters) {
        if (!F.IsAlive() || F.OwnerId == Flow->GetUserId()) continue;
        // Spaces between (links on an original map, manhattan on a grid); an
        // unreachable enemy still ranks, after every reachable one.
        const int32 Dist = OwnHero ? FMath::Min(MatchState.BoardModel.GraphDistance(FIntPoint(OwnHero->X, OwnHero->Y),
                                                                         FIntPoint(F.X, F.Y)),
                                                MAX_int32 - 1)
                                   : 0;
        if (Dist < BestDist) {
          BestDist = Dist;
          Target = F.Id;
        }
      }
      Source = TEXT("flag");
    }
  }
  if (BoardActor) BoardActor->SetScreenIconMode(bActive && ArtHud.bIconTextureReady);
  const FString PrevIconFighter = ArtHud.IconFighterId;
  UpdateBoardLabels(bActive, Target, Source);
  if (!Target.IsEmpty() && Source == TEXT("flag") && PrevIconFighter != Target && ArtHud.bIconVisible) {
    FS08Trace::Write(FString::Printf(TEXT("ARTPREVIEW icon probe src=flag target=%s size=%d"), *Target,
                                     ArtHud.IconSize));
  }
}

void AS08FlowGameMode::UpdatePlate(bool bActive) {
  if (ArtHud.PlateViews.Num() == 0) return;
  const FString Id = bActive ? PlateFighterIdNow() : FString();
  const FS08BoardFighter* Fighter = FindShownFighter(Id);  // DE-018: the staged target's HP waits for contact + 80
  const float Ppu = HudPixelsPerUnit();
  FS08ScreenRect Anchor;
  if (!Fighter || !Fighter->IsAlive() || Ppu <= 0.0f || !FigureScreenRect(Id, Anchor)) {
    if (ArtHud.bPlateVisible) {
      for (const TSharedPtr<IS08ArtPlateView>& View : ArtHud.PlateViews) View->SetShown(false);
      ArtHud.bPlateVisible = false;
      FS08Trace::Write(FString::Printf(TEXT("PLATE hidden fighter=%s"), *ArtHud.PlateFighterId));
      ArtHud.PlateFighterId.Reset();
      ArtHud.PlateLastTraced.Reset();
      ArtHud.PlateSignature.Reset();
    }
    ArtHud.PlateStableFrames = 0;
    return;
  }
  // ---- content (rebuilt only when the data changes)
  const bool bOwn = Flow.IsValid() && Fighter->OwnerId == Flow->GetUserId();
  const FString AttackerId = CommandUi.Combat.bPresent ? CommandUi.Combat.AttackerId : CommandUi.AttackAttackerId;
  const FString TargetId = BoardActor ? BoardActor->GetCombatTargetId() : FString();
  TArray<FString> Statuses = S08PlateStatuses(Fighter->bIsHero, bOwn, Fighter->AttackType,
                                                    Fighter->Id == AttackerId, Fighter->Id == TargetId,
                                                    Fighter->Effects);
  FString Stance;
  const FS08Snapshot& Snapshot = EffectiveSnapshot();
  if (Fighter->HeroSlug == TEXT("muhammad-ali") && Fighter->bIsHero) {
    const TSharedPtr<FJsonObject> Meta = Snapshot.Metadata.IsValid() && Snapshot.Metadata->Type == EJson::Object
                                            ? Snapshot.Metadata->AsObject()
                                            : nullptr;
    const TSharedPtr<FJsonObject>* HeroStances = nullptr;
    if (Meta.IsValid() && Meta->TryGetObjectField(TEXT("heroStances"), HeroStances) && HeroStances->IsValid()) {
      (*HeroStances)->TryGetStringField(Fighter->OwnerId, Stance);
    }
    if (Stance.IsEmpty()) Stance = TEXT("float");
    Stance.ToUpperInline();
    Statuses.Add(Stance);
  }
  const FString PlateStatusLine = FString::Join(Statuses, TEXT("  |  "));
  const ES08TeamSlot PlateTeam = BoardActor ? BoardActor->TeamOfFighter(*Fighter) : ES08TeamSlot::P1;
  const ES08TeamSlot PlateLook =
      S08TeamLook(PlateTeam, bOwn, static_cast<ES08TeamColorMode>(ArtHud.TeamColorMode));
  const bool bPlateTarget = Fighter->Id == TargetId || Fighter->Id == CommandUi.AttackTargetId;  // VS-4 HB-46 «ЦЕЛЬ»
  const int32 MovePts = FS08BoardModel::FighterMovement(*Fighter);
  const FString ContentKey = FString::Printf(TEXT("%s|%s|%d|%d|%d|%d|%s|%d|%d"), *Fighter->Id, *Fighter->Label,
                                             Fighter->Health, Fighter->MaxHealth, MovePts, bOwn ? 1 : 0, *PlateStatusLine,
                                             static_cast<int32>(PlateLook), bPlateTarget ? 1 : 0);
  if (ContentKey != ArtHud.PlateContentKey) {
    ArtHud.PlateContentKey = ContentKey;
    // W4-C: the views show string-table text (S08ArtHudText); the trace
    // below keeps the English codes byte for byte.
    FS08PlateTexts Texts =
        S08ArtHudText::PlateTexts(Fighter->Label, Fighter->Health, Fighter->MaxHealth, bOwn, Statuses);
    Texts.TeamSlot = PlateLook == ES08TeamSlot::P1 ? 0 : 1;
    UmWorldLayer::FillPlateTexts(Texts, *Fighter, bOwn, bPlateTarget);  // VS-4 HB-46: name, role, side, «ЦЕЛЬ»
    const FString* Resource = Fighter->Effects.FindByPredicate([](const FString& Effect) {
      return Effect.StartsWith(TEXT("RAGE ")) || Effect.StartsWith(TEXT("BASKET ")) ||
             Effect.StartsWith(TEXT("DOUBLOONS ")) || Effect.StartsWith(TEXT("COILS ")) ||
             Effect == TEXT("HYPNORAY BLASTER") || Effect == TEXT("ULTRABIOTIC TONIC") ||
             Effect == TEXT("BIG") || Effect == TEXT("SMALL") ||
             Effect.StartsWith(TEXT("glamour-")) || Effect.StartsWith(TEXT("verse-")) || Effect.StartsWith(TEXT("brew-"));
    });
    const bool bRussianUi = UmCardMedia::PreferredLang() != TEXT("en");
    const FString Status = UmText::HeroStatusText(Resource ? *Resource : Stance, bRussianUi);
    if (!bBench && MovePts > 0) {
      const FString MoveStr =
          bRussianUi ? FString::Printf(TEXT(" · Ход %d"), MovePts) : FString::Printf(TEXT(" · Move %d"), MovePts);
      Texts.Role = FText::FromString(Texts.Role.ToString() + MoveStr);
    }
    if (!Status.IsEmpty()) Texts.Role = FText::FromString(Texts.Role.ToString() + TEXT(" · ") + Status);
    if (!bBench && Fighter->bIsHero) {
      const FString Ability = UmWorldLayer::AbilityTextOf(Fighter->Name);
      if (!Ability.IsEmpty()) Texts.Ability = FText::FromString(UmText::SanitizeDisplayGlyphs(Ability, bRussianUi));
    }
    for (const TSharedPtr<IS08ArtPlateView>& View : ArtHud.PlateViews) View->ApplyTexts(Texts);
    FS08Trace::Write(FString::Printf(
        TEXT("HUD plate content fighter=%s name=%s hp=%d/%d team=%s statuses=%s teamSlot=%s look=%s shape=%s chip=%s"),
        *Fighter->Id, *Fighter->Label, Fighter->Health, Fighter->MaxHealth, bOwn ? TEXT("own") : TEXT("enemy"),
        *PlateStatusLine, S08TeamSlotName(PlateTeam), S08TeamSlotName(PlateLook), S08TeamShapeName(PlateLook),
        PlateLook == ES08TeamSlot::P1 ? S08TeamPalette::P1ScreenHex : S08TeamPalette::P2ScreenHex));
  }
  // ---- placement: never over a destination cell of the current selection
  FString SelectedId;
  TSet<uint64> Legal;
  CurrentSelection(SelectedId, Legal);
  FIntPoint OwnCell(-1, -1);
  if (const FS08BoardFighter* Selected = FindFighter(SelectedId)) OwnCell = FIntPoint(Selected->X, Selected->Y);
  const TArray<FIntPoint> Destinations = S08ArtHud::DestinationCells(Legal, OwnCell);
  S08ArtHud::FPlacementInput In;
  FVector2D ViewportPx(0.0, 0.0);
  GEngine->GameViewport->GetViewportSize(ViewportPx);
  In.Viewport = ViewportPx;
  // Plate size from the shown view's Style tokens (a WBP may change it).
  const FVector2D PlateSizeSu = ArtHud.PlateViews[0]->SizeSu();
  In.PlateSize = FVector2D(FMath::RoundToFloat(PlateSizeSu.X * Ppu), FMath::RoundToFloat(PlateSizeSu.Y * Ppu));
  In.Anchor = Anchor;
  In.Forbidden = ProjectCells(Destinations);
  // Soft obstacles: every visible figure incl. the owner (W5b-R: the box includes the team ring) and the HUD panels.
  // W5b-R D-1: the screen tags, the icon and the damage number are placed AFTER the plate and avoid it as a hard
  // obstacle (a plate that also avoided them would chase them frame to frame).
  for (const FS08BoardFighter& F : MatchState.Fighters) {
    FS08ScreenRect R;
    if (F.IsAlive() && FigureScreenRect(F.Id, R)) {
      In.Soft.Add(R);
      if (F.Id != Id) In.BindOthers.Add(R);
    }
  }
  In.BindTarget = Anchor;  // W5b-R: the plate reads as its owner's (rect gap to the owner < gap to any other figure)
  if (!ArtHud.bTagsEnabled) {
    // pre-W5b behaviour (-S08LegacyRender): world labels, the icon and live damage numbers are soft obstacles too
    for (const FS08BoardFighter& F : MatchState.Fighters) {
      const AS08FighterActor* Actor = BoardActor ? BoardActor->FindFighterActor(F.Id) : nullptr;
      FBox Box;
      if (Actor && F.Id != Id && Actor->GetVisibleLabelBox(Box)) {
        TArray<FVector2D> Corners;
        for (int32 C = 0; C < 8; ++C) {
          FVector2D S;
          const FVector P((C & 1) ? Box.Max.X : Box.Min.X, (C & 2) ? Box.Max.Y : Box.Min.Y,
                          (C & 4) ? Box.Max.Z : Box.Min.Z);
          if (ProjectToViewport(P, S)) Corners.Add(S);
        }
        if (Corners.Num() == 8) In.Soft.Add(FS08ScreenRect::FromPoints(Corners));
      }
    }
    if (ArtHud.bIconVisible) In.Soft.Add(ArtHud.IconPlanned);
  }
  // run E review: the DE-023 portrait column and the DE-026 card slot are HUD panels for the plate too
  for (const TWeakPtr<SWidget>& Panel : {ArtHud.CommandPanel, ArtHud.SidePanel, ArtHud.HandPanel,
                                         TWeakPtr<SWidget>(TurnPortraitColumn), TWeakPtr<SWidget>(CardSlotBox),
                                         TWeakPtr<SWidget>(StaticCastSharedPtr<SWidget>(DeckPanelBorder))}) {
    FS08ScreenRect R;
    if (WidgetViewportRect(Panel.Pin(), R) && !R.IsEmpty()) In.Soft.Add(R);
  }
  In.Soft.Append(UmHudBlocksPx);  // VS-5 E4 (VS-4 «Открыто» п. 5): the drawn UMG blocks too (TickUmFeed)
  // The search only reruns when an input moved by a pixel (camera tween,
  // selection, figures, HUD panels); otherwise the last placement stands.
  FString Signature = FString::Printf(TEXT("%s|%s|%.0fx%.0f|%d|"), *Id, *S08ArtHud::FormatRect(Anchor),
                                      In.PlateSize.X, In.PlateSize.Y, In.Forbidden.Num());
  for (const FS08CellQuad& Q : In.Forbidden) {
    for (const FVector2D& P : Q.Screen) Signature += FString::Printf(TEXT("%.0f,%.0f;"), P.X, P.Y);
  }
  for (const FS08ScreenRect& R : In.Soft) Signature += S08ArtHud::FormatRect(R);
  if (Signature != ArtHud.PlateSignature || !ArtHud.bPlateVisible) {
    ArtHud.PlateSignature = Signature;
    ArtHud.PlateResult = S08ArtHud::ChoosePlateRect(In);
  }
  const S08ArtHud::FPlacementResult& Result = ArtHud.PlateResult;
  const FS08ScreenRect& Rect = Result.Rect;
  const bool bMoved = !ArtHud.bPlateVisible || ArtHud.PlateFighterId != Id ||
                      !FMath::IsNearlyEqual(ArtHud.PlatePlanned.X0, Rect.X0, 0.5f) ||
                      !FMath::IsNearlyEqual(ArtHud.PlatePlanned.Y0, Rect.Y0, 0.5f);
  // Every view (compare: the Slate twin too) gets the SAME slot geometry.
  const bool bAlternate = static_cast<ES08ArtHudImpl>(ArtHud.Impl) == ES08ArtHudImpl::Alternate;
  for (int32 Index = 0; Index < ArtHud.PlateViews.Num(); ++Index) {
    const TSharedPtr<IS08ArtPlateView>& View = ArtHud.PlateViews[Index];
    View->Slot->SetOffset(FMargin(Rect.X0 / Ppu, Rect.Y0 / Ppu, PlateSizeSu.X, PlateSizeSu.Y));
    if (!ArtHud.bPlateVisible) View->SetShown(ArtHud.IsViewShown(Index, bAlternate));
  }
  ArtHud.bPlateVisible = true;
  ArtHud.PlateFighterId = Id;
  ArtHud.PlatePlanned = Rect;
  ArtHud.PlateAnchor = Anchor;
  ArtHud.PlateCandidate = Result.Candidate;
  ArtHud.PlateForbiddenPlanned = Result.ForbiddenOverlaps;
  ArtHud.PlateStableFrames = bMoved ? 0 : ArtHud.PlateStableFrames + 1;
  // Standalone PLATE line (qa010 accepts it as the latest state): only once
  // the camera settled and the placement changed; the exact overlap uses the
  // un-grown rect, i.e. the same rule qa010 `plate` applies.
  if (BoardInput->CameraZoom.IsSettled()) {
    const int32 Overlap = S08ArtHud::CountOverlaps(Rect, In.Forbidden, S08ArtHud::OverlapEpsilonPx2);
    const FString Line = FString::Printf(
        TEXT("PLATE fighter=%s bbox=%s overlapReachable=%d placement=%s ring=%d gap=%.0f selection=%s destinations=%d clean=%d softPx2=%.0f tested=%d bound=%d"),
        *Id, *S08ArtHud::FormatRect(Rect), Overlap, *Result.Candidate, Result.Ring, S08GmInternal::RectGap(Rect, Anchor),
        SelectedId.IsEmpty() ? TEXT("none") : *SelectedId, Destinations.Num(), Result.bClean ? 1 : 0,
        Result.SoftArea, Result.Tested, Result.bBound ? 1 : 0);
    if (Line != ArtHud.PlateLastTraced) {
      ArtHud.PlateLastTraced = Line;
      FS08Trace::Write(Line);
    }
  }
}

void AS08FlowGameMode::UpdateBoardLabels(bool bActive, const FString& IconTarget, const FString& IconSource) {
  FVector2D ViewportPx(0.0, 0.0);
  if (GEngine && GEngine->GameViewport) GEngine->GameViewport->GetViewportSize(ViewportPx);
  const float Ppu = HudPixelsPerUnit();
  const bool bBoard = BoardActor && BoardActor->IsArtActive() && Flow.IsValid() &&
                      Flow->GetStage() == ES08Stage::Started && Ppu > 0.0f;
  const bool bTagsActive = ArtHud.bTagsEnabled && bBoard && !IsResultScreenShown();
  // ENV-MAPS P4: map-image boards whose profile has readability.labelPlates draw the tags on the board plate (dark
  // semi-opaque rounded plate, team-colour outline) and keep a hard gap between stacked tags; grids never do.
  const bool bBoardPlates = bTagsActive && BoardActor->UsesLabelPlates();
  const float TagHardPadPx = bBoardPlates ? S08ArtHudBoardPlate::TagHardPadPx : 0.0f;
  if (static_cast<int8>(bBoardPlates ? 1 : 0) != ArtHud.BoardPlateTraced && bTagsActive) {
    ArtHud.BoardPlateTraced = bBoardPlates ? 1 : 0;
    FS08Trace::Write(FString::Printf(TEXT("HUD tags boardPlate=%d hardPadPx=%.0f profile=%s"), bBoardPlates ? 1 : 0,
                                     TagHardPadPx, *BoardActor->GetArtProfileId()));
  }
  const TMap<FString, FS08ScreenRect> Figures = bBoard ? FigureScreenRects() : TMap<FString, FS08ScreenRect>();
  TArray<FS08ScreenRect> Panels;
  for (const TWeakPtr<SWidget>& Panel : {ArtHud.CommandPanel, ArtHud.SidePanel, ArtHud.HandPanel}) {
    FS08ScreenRect R;
    if (WidgetViewportRect(Panel.Pin(), R) && !R.IsEmpty()) Panels.Add(R);
  }
  Panels.Append(UmHudBlocksPx);  // VS-5 E4 (VS-4 «Открыто» п. 5): the tags never slide under a drawn UMG block
  const FString ViewerId = Flow.IsValid() ? Flow->GetUserId() : FString();
  const bool bK2 = BoardInput->CameraZoom.IsReady() &&
                   BoardInput->CameraZoom.ZoomOf(BoardInput->CameraZoom.Current) >= BoardInput->CameraZoom.Config.FollowFromZoom - 0.01f;
  FString SelectedId;
  TSet<uint64> Legal;
  CurrentSelection(SelectedId, Legal);
  TSet<FString> AttackCandidates;
  if (CommandUi.Mode == ES09CommandMode::AttackDraft && !CommandUi.AttackAttackerId.IsEmpty()) {
    AttackCandidates.Append(FS09CommandUi::LegalAttackTargets(MatchState.BoardModel, HudFighters(), CommandUi.AttackAttackerId));
  }

  // ---- tag content (pushed on change only, HUD-RULES P2)
  TArray<const FS08BoardFighter*> Alive;
  for (const FS08BoardFighter& F : HudFighters()) {  // DE-018: the staged target's HP waits for contact + 80
    if (F.IsAlive() && Figures.Contains(F.Id)) Alive.Add(&F);
  }
  FString Signature = FString::Printf(TEXT("%d|%d|%.0fx%.0f|%s|%s|%d|%d|"), bTagsActive ? 1 : 0, bActive ? 1 : 0,
                                      ViewportPx.X, ViewportPx.Y, *IconTarget, *IconSource, ArtHud.IconSize,
                                      bK2 ? 1 : 0);
  if (bBoardPlates) Signature += TEXT("plates|");
  for (int32 I = 0; I < ArtHud.Tags.Num(); ++I) {
    FS08ArtHudRuntime::FTagSlot& T = ArtHud.Tags[I];
    const FS08BoardFighter* F = (bTagsActive && I < Alive.Num()) ? Alive[I] : nullptr;
    if (!F) {
      T.FighterId.Reset();
      T.Planned = FS08ScreenRect();
      continue;
    }
    const AS08FighterActor* Actor = BoardActor->FindFighterActor(F->Id);
    // D-1 mode rule: the plate owner is hidden (the plate shows the same); -ArtPreviewTagNames=all -> full; K2 ->
    // compact; hover / selection -> full; a grey blockout (no art sculpt) -> full; the art sculpt -> compact.
    // W5b-R r3 (t53 revision 1, tags.mode): the plate owner is hidden only while the plate reads as the owner's
    // (ChoosePlateRect bound); a plate pushed away by K-2 (Cobble: reachable cells all around Medusa, the plate
    // lands next to Merlin) keeps a compact tag at the figure, so the HP stays next to it on both clients.
    // W7: ChoosePlateRect's on-owner fallback now keeps that Cobble plate bound (over the owner's head); an unbound
    // plate is left only when no forbidden-free bound place exists at all.
    ES08TagMode Mode = ES08TagMode::Compact;
    if (ArtHud.bPlateVisible && F->Id == ArtHud.PlateFighterId) {
      Mode = ArtHud.PlateResult.bBound ? ES08TagMode::Hidden : ES08TagMode::Compact;
    } else if (ArtHud.bTagNamesAll) {
      Mode = ES08TagMode::Full;
    } else if (bK2) {
      Mode = ES08TagMode::Compact;
    } else if (F->Id == ArtHud.HoveredFighterId || F->Id == SelectedId) {
      Mode = ES08TagMode::Full;
    } else if (!Actor || !Actor->HasArtSculpt()) {
      Mode = ES08TagMode::Full;
    }
    // HUD "Стол" (hud-redesign 03 §3.6, U-7): nothing permanent over the field - a tag only over a hurt fighter, the
    // hovered / selected one, the attack's target and the legal targets of the attack draft; the panels carry the
    // rest (rollback -S08HudTableLegacy: a tag over every fighter)
    if (S08ArtLook::HudTable() && Mode != ES08TagMode::Hidden && !ArtHud.bTagNamesAll) {
      const bool bHurt = F->MaxHealth > 0 && F->Health < F->MaxHealth;
      const bool bFocus = F->Id == ArtHud.HoveredFighterId || F->Id == SelectedId || F->Id == IconTarget ||
                          F->Id == CommandUi.AttackTargetId || AttackCandidates.Contains(F->Id);
      // slice 15 (blind review s14: «HP has to be looked up in the corners»): a compact HP chip stays over the heroes
      // slice 17 (blind review s16): every fighter with more than 1 HP keeps its chip (Merlin too); the one-hit
      // harpies show theirs on focus only
      if (!bHurt && !bFocus) Mode = (F->bIsHero || F->MaxHealth > 1) ? ES08TagMode::Compact : ES08TagMode::Hidden;
    }
    const ES08TeamSlot Team = BoardActor->TeamOfFighter(*F);
    const ES08TeamSlot Look =
        S08TeamLook(Team, F->OwnerId == ViewerId, static_cast<ES08TeamColorMode>(ArtHud.TeamColorMode));
    const FString Key = FString::Printf(TEXT("%s|%s|%d|%d|%d|%d"), *F->Id, *F->Label, F->Health, F->MaxHealth,
                                        static_cast<int32>(Mode), static_cast<int32>(Look));
    if (Key != T.ContentKey && T.Widget) {
      FS08TagTexts Texts;
      Texts.Name = FText::FromString(F->Label);  // fighter label: server data
      Texts.Hp = S08ArtHudText::HpLabel(F->Health, F->MaxHealth);
      Texts.HpFraction = F->MaxHealth > 0 ? static_cast<float>(F->Health) / F->MaxHealth : 0.0f;
      Texts.TeamSlot = Look == ES08TeamSlot::P1 ? 0 : 1;
      Texts.Mode = Mode;
      UmWorldLayer::FillTagTexts(Texts, *F);  // VS-4 HB-45: «{hp}/{max}» numbers, the harpy digit
      T.Widget->ApplyModel(Texts);
      T.ContentKey = Key;
    }
    if (T.Widget) T.Widget->SetBoardPlate(bBoardPlates);  // no-op while unchanged (grids: always off)
    T.FighterId = F->Id;
    T.Mode = static_cast<uint8>(Mode);
    T.TeamSlot = Look == ES08TeamSlot::P1 ? 0 : 1;
    T.Figure = Figures[F->Id];
    Signature += Key + S08ArtHud::FormatRect(T.Figure);
  }
  // ---- the live damage number (the latest seq)
  FString DamageId;
  int32 DamageSeq = -1, DamageAmount = 0;
  if (bTagsActive && ArtHud.DamageWidget) {
    for (const FString& Id : BoardActor->GetActiveDamageNumberIds()) {
      const int32 Seq = BoardActor->GetDamageNumberSeq(Id);
      if (Seq > DamageSeq) {
        DamageSeq = Seq;
        DamageId = Id;
        DamageAmount = BoardActor->GetDamageNumberAmount(Id);
      }
    }
  }
  Signature += FString::Printf(TEXT("|dmg=%s@%d|plate=%s|"), *DamageId, DamageSeq,
                               ArtHud.bPlateVisible ? *S08ArtHud::FormatRect(ArtHud.PlatePlanned) : TEXT("-"));
  for (const FS08ScreenRect& P : Panels) Signature += S08ArtHud::FormatRect(P);
  if (!IconTarget.IsEmpty() && Figures.Contains(IconTarget)) Signature += S08ArtHud::FormatRect(Figures[IconTarget]);

  const bool bRelayout = Signature != ArtHud.LabelSignature;
  if (!bRelayout) {
    if (ArtHud.bDamageVisible) ++ArtHud.DamageStableFrames;
    return;
  }
  ArtHud.LabelSignature = Signature;

  // ---- deterministic layout: plate (placed) -> priority tags -> icon -> damage number -> other tags (far first)
  TArray<FS08ScreenRect> Hard = Panels;
  if (ArtHud.bPlateVisible) Hard.Add(ArtHud.PlatePlanned);
  auto OthersOf = [&Figures](const FString& Id) {
    TArray<FS08ScreenRect> Out;
    for (const TPair<FString, FS08ScreenRect>& Pair : Figures) {
      if (Pair.Key != Id) Out.Add(Pair.Value);
    }
    return Out;
  };
  int32 Order = 0;
  auto PlaceTag = [&](FS08ArtHudRuntime::FTagSlot& T) {
    const FVector2D Desired = T.Widget ? S08ArtHudPrepassSize(*T.Widget) : FVector2D::ZeroVector;
    // W5b-R r3 (t53 revision 1, tags.binding): bound to the owner's figure, inset fallback, first two rings
    const S08ArtHud::FLabelPlacementInput In = S08ArtHud::MakeTagPlacementInput(
        ViewportPx, FVector2D(FMath::CeilToFloat(Desired.X * Ppu), FMath::CeilToFloat(Desired.Y * Ppu)), T.Figure,
        OthersOf(T.FighterId), Hard, TagHardPadPx, T.Widget && T.Widget->GetHarpyDigit() > 0);
    S08ArtHud::FLabelPlacementResult R = S08ArtHud::ChooseLabelRect(In);
    // slice 16 (blind review s15: «16/16 reads as the harpy's HP»): the table look's compact hero chip sits centred
    // right under its own figure's base when that place is free of the panels
    if (S08ArtLook::HudTable() && static_cast<ES08TagMode>(T.Mode) == ES08TagMode::Compact && !T.Figure.IsEmpty() &&
        Desired.X > 0.0) {
      const float W = FMath::CeilToFloat(Desired.X * Ppu);
      const float Hh = FMath::CeilToFloat(Desired.Y * Ppu);
      const float Cx = static_cast<float>(T.Figure.Center().X);
      // slice 18 (blind review s17: «the chips spill onto the next cells»): the chip rides the base's front edge
      const FS08ScreenRect Under(Cx - 0.5f * W, T.Figure.Y1 - 0.55f * Hh, Cx + 0.5f * W, T.Figure.Y1 + 0.45f * Hh);
      bool bFree = Under.X0 >= 0.0f && Under.Y1 <= static_cast<float>(ViewportPx.Y);
      for (const FS08ScreenRect& Hr : Hard) bFree = bFree && Under.IntersectionArea(Hr) <= 0.0;
      if (bFree) {
        R.Rect = Under;
        R.bBound = true;
      }
    }
    T.Planned = R.Rect;
    T.Candidate = R.Candidate;
    T.Ring = R.Ring;
    T.SoftArea = R.SoftArea;
    T.HardArea = R.HardArea;
    T.bBound = R.bBound;
    T.Order = Order++;
    if (!R.Rect.IsEmpty()) Hard.Add(R.Rect);
  };
  TSet<int32> Placed;
  auto SlotOf = [this](const FString& Id) -> int32 {
    for (int32 I = 0; I < ArtHud.Tags.Num(); ++I) {
      if (!Id.IsEmpty() && ArtHud.Tags[I].FighterId == Id &&
          static_cast<ES08TagMode>(ArtHud.Tags[I].Mode) != ES08TagMode::Hidden) {
        return I;
      }
    }
    return INDEX_NONE;
  };
  for (const FString& Priority : {IconTarget, DamageId}) {
    const int32 I = SlotOf(Priority);
    if (I != INDEX_NONE && !Placed.Contains(I)) {
      PlaceTag(ArtHud.Tags[I]);
      Placed.Add(I);
    }
  }
  // D-5 icon anchors: right / left / below / above, avoiding other figures (with rings), placed tags, plate, panels.
  FS08ScreenRect IconRect;
  if (bActive && !IconTarget.IsEmpty() && ArtHud.bIconTextureReady && Figures.Contains(IconTarget)) {
    S08ArtHud::FIconAnchorInput In;
    In.Viewport = ViewportPx;
    In.Size = static_cast<float>(ArtHud.IconSize);
    In.Target = Figures[IconTarget];
    In.Figures = OthersOf(IconTarget);
    In.Hard = Hard;
    const S08ArtHud::FIconAnchorResult R = S08ArtHud::ChooseIconAnchor(In);
    IconRect = R.Rect;
    ArtHud.IconAnchor = R.Anchor;
    ArtHud.bIconFallback = R.bFallback;
    ArtHud.IconOverlap = R.OverlapArea;
    if (!IconRect.IsEmpty()) Hard.Add(IconRect);
  }
  // D-1 damage number: right of the target's tag, above it, left; never over a tag, the icon, the plate or the
  // target's figure; priority over the tags of uninvolved fighters (placed below). W5b-R: bound to the target
  // (centre nearer the target's figure than any other figure; T5.2 r1 rehearsal: above Arthur's left tag it sat
  // nearer a harpy).
  FS08ScreenRect DamageRect;
  FString DamageCandidate = TEXT("none");
  if (!DamageId.IsEmpty() && ArtHud.DamageWidget) {
    S08FxShowNumber(*ArtHud.DamageWidget, DamageId, DamageAmount, DamageSeq);  // VS-6 F2 FX-22 (Fx/S08FlowGameModeCombatFx.cpp)
    const FVector2D Desired = S08ArtHudPrepassSize(*ArtHud.DamageWidget);
    const int32 TagIndex = SlotOf(DamageId);
    FS08ScreenRect Anchor = TagIndex != INDEX_NONE ? ArtHud.Tags[TagIndex].Planned : FS08ScreenRect();
    FS08ScreenRect TargetFigure;
    if (const FS08ScreenRect* Fig = Figures.Find(DamageId)) {
      TargetFigure = *Fig;
    } else if (const FS08BoardFighter* Dead = FindFighter(DamageId)) {
      // a fighter the damage defeated: its cell (a figure-sized box at the cell) is the anchor
      FVector2D C;
      if (Dead->X >= 0 && ProjectToViewport(MatchState.BoardModel.CellToWorld(Dead->X, Dead->Y), C)) {
        TargetFigure = FS08ScreenRect(C.X - 30.0f, C.Y - 60.0f, C.X + 30.0f, C.Y + 10.0f);
      }
    }
    if (Anchor.IsEmpty()) Anchor = TargetFigure;
    if (!Anchor.IsEmpty()) {
      S08ArtHud::FLabelPlacementInput In;
      In.Viewport = ViewportPx;
      In.Size = FVector2D(FMath::CeilToFloat(Desired.X * Ppu), FMath::CeilToFloat(Desired.Y * Ppu));
      In.Anchor = Anchor;
      In.Hard = Hard;
      if (!TargetFigure.IsEmpty()) In.Hard.Add(TargetFigure);
      In.Soft = OthersOf(DamageId);
      In.bRightFirst = true;
      // t53 damage.binding: the number reads as the target's - its centre nearer the target figure than any other
      In.BindTarget = TargetFigure;
      In.BindOthers = OthersOf(DamageId);
      // VS-6 F2 FX-22: above the figure (FigureScreenRect), else the W5b-R chooser
      if (ArtHud.DamageWidget->GetV2() && UmWorldDamage::AboveFigure(TargetFigure, In.Size, ViewportPx, Hard, DamageRect)) {
        DamageCandidate = TEXT("above-figure");
      } else {
        const S08ArtHud::FLabelPlacementResult R = S08ArtHud::ChooseLabelRect(In);
        DamageRect = R.Rect;
        DamageCandidate = R.Candidate + FString::Printf(TEXT(" ring=%d hardPx2=%.0f softPx2=%.0f"), R.Ring, R.HardArea,
                                                        R.SoftArea);
      }
      if (!DamageRect.IsEmpty()) Hard.Add(DamageRect);
    }
  }
  // the other tags, far (small screen Y) to near
  TArray<int32> Rest;
  for (int32 I = 0; I < ArtHud.Tags.Num(); ++I) {
    const FS08ArtHudRuntime::FTagSlot& T = ArtHud.Tags[I];
    if (!Placed.Contains(I) && !T.FighterId.IsEmpty() && static_cast<ES08TagMode>(T.Mode) != ES08TagMode::Hidden) {
      Rest.Add(I);
    }
  }
  Rest.Sort([this](int32 A, int32 B) {
    const FS08ArtHudRuntime::FTagSlot& TA = ArtHud.Tags[A];
    const FS08ArtHudRuntime::FTagSlot& TB = ArtHud.Tags[B];
    return TA.Figure.Y0 != TB.Figure.Y0 ? TA.Figure.Y0 < TB.Figure.Y0 : TA.FighterId < TB.FighterId;
  });
  for (const int32 I : Rest) PlaceTag(ArtHud.Tags[I]);

  // ---- apply: tags
  const bool bSettled = BoardInput->CameraZoom.IsSettled();
  for (FS08ArtHudRuntime::FTagSlot& T : ArtHud.Tags) {
    const bool bShow = !T.FighterId.IsEmpty() && static_cast<ES08TagMode>(T.Mode) != ES08TagMode::Hidden &&
                       !T.Planned.IsEmpty();
    if (T.Slot && bShow) T.Slot->SetOffset(FMargin(T.Planned.X0 / Ppu, T.Planned.Y0 / Ppu, 0.0f, 0.0f));
    if (T.Widget && bShow != T.bShown) {
      T.Widget->SetVisibility(bShow ? ESlateVisibility::HitTestInvisible : ESlateVisibility::Collapsed);
    }
    T.bShown = bShow;
    if (bShow && bSettled) {
      FS08Trace::Write(FString::Printf(
          TEXT("TAG fighter=%s bbox=%s mode=%s look=%s placement=%s ring=%d hardPx2=%.0f softPx2=%.0f order=%d bound=%d"),
          *T.FighterId, *S08ArtHud::FormatRect(T.Planned), S08TagModeName(static_cast<ES08TagMode>(T.Mode)),
          T.TeamSlot ? TEXT("P2") : TEXT("P1"), *T.Candidate, T.Ring, T.HardArea, T.SoftArea, T.Order,
          T.bBound ? 1 : 0));
    }
  }
  // ---- apply: icon (views keep the exact-size brush)
  if (IconRect.IsEmpty()) {
    if (ArtHud.bIconVisible) {
      for (const TSharedPtr<IS08ArtIconView>& View : ArtHud.IconViews) View->SetShown(false);
      ArtHud.bIconVisible = false;
      FS08Trace::Write(FString::Printf(TEXT("HUD icon hidden fighter=%s"), *ArtHud.IconFighterId));
      ArtHud.IconFighterId.Reset();
    }
  } else {
    const float N = static_cast<float>(ArtHud.IconSize);
    const FVector2D ImageSize(N / Ppu, N / Ppu);
    const bool bBrushChanged = !FMath::IsNearlyEqual(static_cast<double>(ArtHud.IconBrush.ImageSize.X), ImageSize.X, 1e-4) ||
                               !FMath::IsNearlyEqual(static_cast<double>(ArtHud.IconBrush.ImageSize.Y), ImageSize.Y, 1e-4);
    ArtHud.IconBrush.ImageSize = ImageSize;
    const bool bAlternate = static_cast<ES08ArtHudImpl>(ArtHud.Impl) == ES08ArtHudImpl::Alternate;
    for (int32 Index = 0; Index < ArtHud.IconViews.Num(); ++Index) {
      const TSharedPtr<IS08ArtIconView>& View = ArtHud.IconViews[Index];
      View->Slot->SetOffset(FMargin(IconRect.X0 / Ppu, IconRect.Y0 / Ppu, N / Ppu, N / Ppu));
      if (bBrushChanged) View->SetIconBrush(ArtHud.IconBrush);
      if (!ArtHud.bIconVisible) View->SetShown(ArtHud.IsViewShown(Index, bAlternate));
    }
    ArtHud.bIconVisible = true;
    ArtHud.IconFighterId = IconTarget;
    ArtHud.IconSource = IconSource;
    ArtHud.IconPlanned = IconRect;
    if (bSettled) {
      FS08Trace::Write(FString::Printf(
          TEXT("ICON fighter=%s bbox=%s size=%d src=%s anchor=%s fallback=%d overlapPx2=%.0f texture=%s"), *IconTarget,
          *S08ArtHud::FormatRect(IconRect), ArtHud.IconSize, *IconSource, *ArtHud.IconAnchor,
          ArtHud.bIconFallback ? 1 : 0, ArtHud.IconOverlap, *ArtHud.IconTexturePath));
    }
  }
  // ---- apply: damage number
  const bool bShowDamage = !DamageRect.IsEmpty();
  if (ArtHud.DamageWidget) {
    if (bShowDamage && ArtHud.DamageSlot) {
      ArtHud.DamageSlot->SetOffset(FMargin(DamageRect.X0 / Ppu, DamageRect.Y0 / Ppu, 0.0f, 0.0f));
    }
    if (bShowDamage != ArtHud.bDamageVisible) {
      ArtHud.DamageWidget->SetVisibility(bShowDamage ? ESlateVisibility::HitTestInvisible : ESlateVisibility::Collapsed);
    }
  }
  const bool bDamageMoved = bShowDamage != ArtHud.bDamageVisible || ArtHud.DamageFighterId != DamageId ||
                            ArtHud.DamageSeq != DamageSeq ||
                            !FMath::IsNearlyEqual(ArtHud.DamagePlanned.X0, DamageRect.X0, 0.5f) ||
                            !FMath::IsNearlyEqual(ArtHud.DamagePlanned.Y0, DamageRect.Y0, 0.5f);
  ArtHud.DamageStableFrames = bShowDamage ? (bDamageMoved ? 0 : ArtHud.DamageStableFrames + 1) : 0;
  if (bShowDamage && bDamageMoved) {
    FS08Trace::Write(FString::Printf(TEXT("DAMAGE fighter=%s bbox=%s amount=%d seq=%d placement=%s"), *DamageId,
                                     *S08ArtHud::FormatRect(DamageRect), DamageAmount, DamageSeq, *DamageCandidate));
  }
  ArtHud.bDamageVisible = bShowDamage;
  ArtHud.DamageFighterId = DamageId;
  ArtHud.DamageSeq = DamageSeq;
  ArtHud.DamageAmount = DamageAmount;
  ArtHud.DamagePlanned = DamageRect;
  ArtHud.DamageCandidate = DamageCandidate;
}
