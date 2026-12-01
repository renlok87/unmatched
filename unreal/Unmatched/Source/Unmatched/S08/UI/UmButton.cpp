// VS-2 HB-11: the HUD button of the UMG HUD - see UmButton.h.
#include "UmButton.h"
#include "../S08ArtLook.h"

#include "../S08AnimatedIconWidget.h"
#include "../S08IconMotion.h"
#include "UmHudScale.h"
#include "UmHudTheme.h"
#include "UmText.h"
#include "Blueprint/WidgetTree.h"
#include "Brushes/SlateRoundedBoxBrush.h"
#include "Components/Border.h"
#include "Components/GridPanel.h"
#include "Components/GridSlot.h"
#include "Components/Image.h"
#include "Components/Overlay.h"
#include "Components/OverlaySlot.h"
#include "Components/SizeBox.h"
#include "Components/TextBlock.h"
#include "Fonts/FontMeasure.h"
#include "Framework/Application/SlateApplication.h"
#include "HAL/PlatformTime.h"
#include "Rendering/SlateRenderer.h"
#include "Input/Events.h"
#include "InputCoreTypes.h"

const TCHAR* const UUmButton::WidgetBlueprintPath = TEXT("/Game/S08/UI/Common/WBP_UmButton");

const TCHAR* UmButtonVariantName(EUmButtonVariant Variant) {
  switch (Variant) {
    case EUmButtonVariant::Primary: return TEXT("primary");
    case EUmButtonVariant::Disc: return TEXT("disc");
    default: return TEXT("normal");
  }
}

const TCHAR* UmButtonStateName(EUmButtonState State) {
  switch (State) {
    case EUmButtonState::Hover: return TEXT("hover");
    case EUmButtonState::Pressed: return TEXT("pressed");
    case EUmButtonState::Disabled: return TEXT("disabled");
    case EUmButtonState::Focus: return TEXT("focus");
    case EUmButtonState::Selected: return TEXT("selected");
    case EUmButtonState::Busy: return TEXT("busy");
    default: return TEXT("normal");
  }
}

namespace UmButton {
FText StripKeyHint(const FText& Caption) {
  const FString S = Caption.ToString();
  int32 Open = INDEX_NONE;
  if (!S.EndsWith(TEXT(")")) || !S.FindLastChar(TEXT('('), Open) || Open < 1) return Caption;
  const FString Key = S.Mid(Open + 1, S.Len() - Open - 2);
  if (Key.IsEmpty() || Key.Len() > 6) return Caption;
  for (const TCHAR C : Key) {
    if (!FChar::IsAlpha(C)) return Caption;
  }
  return FText::FromString(S.Left(Open).TrimEnd());
}

EUmButtonState ResolveState(const FUmButtonModel& Model, bool bHovered, bool bPressed) {
  if (Model.bBusy) return EUmButtonState::Busy;
  if (!Model.bEnabled) return EUmButtonState::Disabled;
  if (bPressed) return EUmButtonState::Pressed;
  if (Model.bSelected && Model.Variant != EUmButtonVariant::Primary) return EUmButtonState::Selected;
  if (bHovered) return EUmButtonState::Hover;
  if (Model.bFocused) return EUmButtonState::Focus;
  return EUmButtonState::Normal;
}

FName SkinKey(EUmButtonVariant Variant, EUmButtonState State) {
  // VS-4 HB-43 (ВР-VS2-HB42-03): a disc is a normal cell - its look is the HB-08 skin of the state, like a Normal button
  const bool bPrimary = Variant == EUmButtonVariant::Primary;
  switch (State) {
    case EUmButtonState::Hover: return bPrimary ? FName(TEXT("btn.primary.hover")) : FName(TEXT("btn.hover"));
    case EUmButtonState::Pressed: return bPrimary ? FName(TEXT("btn.primary.pressed")) : FName(TEXT("btn.pressed"));
    case EUmButtonState::Disabled:
    case EUmButtonState::Busy: return bPrimary ? FName(TEXT("btn.primary.disabled")) : FName(TEXT("btn.disabled"));
    case EUmButtonState::Selected: return bPrimary ? FName(TEXT("btn.primary.normal")) : FName(TEXT("btn.selected"));
    default: return bPrimary ? FName(TEXT("btn.primary.normal")) : FName(TEXT("btn.normal"));
  }
}

FName TextColorToken(EUmButtonVariant Variant, EUmButtonState State) {
  const bool bOff = State == EUmButtonState::Disabled || State == EUmButtonState::Busy;
  if (Variant == EUmButtonVariant::Primary) {
    // ВР-VS2-HB08-01: the disabled primary body is #4E5457 - text.primary there (card.navy would be 2.4 : 1)
    return bOff ? FName(TEXT("text.primary")) : FName(TEXT("card.navy"));
  }
  if (bOff) return FName(TEXT("text.secondary"));  // 02 §4.3: a colour, never the 0.4 opacity (3.4 : 1)
  if (State == EUmButtonState::Selected) return FName(TEXT("card.glyph"));
  return FName(TEXT("text.primary"));
}

FName SkinKeyFor(const FUmButtonModel& Model, EUmButtonState State) {
  const bool bOff = State == EUmButtonState::Disabled || State == EUmButtonState::Busy;
  if (Model.Variant == EUmButtonVariant::Disc && Model.bDiscPrimary && !bOff) return SkinKey(EUmButtonVariant::Primary, State);
  return SkinKey(Model.Variant, State);
}

FName TextColorTokenFor(const FUmButtonModel& Model, EUmButtonState State) {
  const bool bOff = State == EUmButtonState::Disabled || State == EUmButtonState::Busy;
  if (Model.Variant == EUmButtonVariant::Disc && Model.bDiscPrimary && !bOff) return FName(TEXT("card.navy"));
  return TextColorToken(Model.Variant, State);
}

float TagAscentSu(float PxPerSu) {
  const float Scale = PxPerSu > 0.0f ? PxPerSu : 1.0f;
  const FSlateFontInfo Font = UUmHudTheme::Get().Font(TEXT("type.tag"));
  if (FSlateApplication::IsInitialized() && FSlateApplication::Get().GetRenderer()) {
    const TSharedRef<FSlateFontMeasure> M = FSlateApplication::Get().GetRenderer()->GetFontMeasureService();
    // the line's height minus its descender (GetBaseline is the negative descender) = the ascent
    const float Ascent = static_cast<float>(M->GetMaxCharacterHeight(Font, Scale) + M->GetBaseline(Font, Scale)) / Scale;
    if (Ascent > 1.0f) return Ascent;
  }
  return 14.0f * 1900.0f / 2048.0f;  // Roboto hhea ascender
}

FName DiscUnderlayToken(EUmButtonState State) {
  switch (State) {
    case EUmButtonState::Hover: return FName(TEXT("panel.bg.hover"));
    case EUmButtonState::Pressed: return FName(TEXT("panel.bg.pressed"));
    case EUmButtonState::Selected: return FName(TEXT("state.pending"));
    default: return NAME_None;
  }
}

float IconScale(EUmButtonVariant Variant, EUmButtonState State, bool bReduced) {
  if (bReduced || Variant == EUmButtonVariant::Normal) return 1.0f;
  if (State == EUmButtonState::Hover) return 1.06f;   // STYLE-v3 №9, 02 §4.3
  if (State == EUmButtonState::Pressed) return Variant == EUmButtonVariant::Disc ? 0.96f : 1.0f;
  return 1.0f;
}

float BodyScale(EUmButtonVariant Variant, EUmButtonState State, bool bReduced) {
  if (bReduced) return 1.0f;
  return Variant == EUmButtonVariant::Primary && State == EUmButtonState::Pressed ? 0.96f : 1.0f;
}

float DefaultHeightSu(EUmButtonVariant Variant) {
  switch (Variant) {
    case EUmButtonVariant::Primary: return 48.0f;
    case EUmButtonVariant::Disc: return 72.0f;
    default: return 40.0f;
  }
}

float MinWidthSu(EUmButtonVariant Variant) { return Variant == EUmButtonVariant::Disc ? 80.0f : 120.0f; }
}  // namespace UmButton

namespace {
template <typename T>
T* UmBtnMake(UWidgetTree& Tree, const TCHAR* Name) {
  return Tree.ConstructWidget<T>(T::StaticClass(), FName(Name));
}

template <typename T>
T* UmBtnFind(UWidgetTree* Tree, const TCHAR* Name) {
  return Tree ? Cast<T>(Tree->FindWidget(FName(Name))) : nullptr;
}

/** Disc variant: the icon 48 su and the caption under it; the others: icon (24) left, label, key chip right. */
constexpr float UmBtnDiscIconSu = 48.0f;
constexpr float UmBtnInlineIconSu = 24.0f;
// 2026-10-15 (fonts): under the HUD v2 marble cell skin (a texture btn.normal) the disc caption sat on the cell's bottom
// rim and «КОНЕЦ ХОДА» ran under the side rims - the disc 6 su smaller and 2 su lower, the caption baseline 5 su higher,
// the caption scaled down (to 75 % at most) to fit between the side rims
constexpr float UmBtnDiscV2RimSu = 5.0f;
constexpr float UmBtnDiscV2ShrinkSu = 6.0f;
constexpr float UmBtnDiscV2DropSu = 2.0f;

void UmBtnPlace(UWidget* Widget, int32 Row, int32 Column, const FMargin& Padding,
                EHorizontalAlignment H = HAlign_Center, EVerticalAlignment V = VAlign_Center) {
  if (!Widget) return;
  if (UGridSlot* GridSlot = Cast<UGridSlot>(Widget->Slot)) {
    GridSlot->SetRow(Row);
    GridSlot->SetColumn(Column);
    GridSlot->SetPadding(Padding);
    GridSlot->SetHorizontalAlignment(H);
    GridSlot->SetVerticalAlignment(V);
  }
}

FFormatNamedArguments UmBtnArgs(const FS09Reason& Reason) {
  FFormatNamedArguments Args;
  for (const TPair<FString, FString>& A : Reason.Args) Args.Add(A.Key, FText::FromString(A.Value));
  return Args;
}
}  // namespace

bool UUmButton::BuildDefaultTree(UWidgetTree& Tree, FS08AttachWidget Attach, FString* OutError) {
  auto Fail = [OutError](const TCHAR* What) {
    if (OutError) *OutError = FString::Printf(TEXT("attach failed: %s"), What);
    return false;
  };
  const UUmHudTheme& Theme = UUmHudTheme::Get();
  USizeBox* SizeBox = UmBtnMake<USizeBox>(Tree, TEXT("Box"));
  SizeBox->SetHeightOverride(UmButton::DefaultHeightSu(EUmButtonVariant::Normal));
  SizeBox->SetMinDesiredWidth(UmButton::MinWidthSu(EUmButtonVariant::Normal));
  if (!Attach(SizeBox, nullptr)) return Fail(TEXT("Box"));
  UOverlay* Stack = UmBtnMake<UOverlay>(Tree, TEXT("Stack"));
  if (!Attach(Stack, SizeBox)) return Fail(TEXT("Stack"));
  UBorder* BodyWidget = UmBtnMake<UBorder>(Tree, TEXT("Body"));
  if (const FSlateBrush* Skin = Theme.Skin(TEXT("btn.normal"))) BodyWidget->SetBrush(*Skin);
  BodyWidget->SetPadding(FMargin(Theme.SpaceSu(TEXT("space.m")), 0.0f));
  BodyWidget->SetHorizontalAlignment(HAlign_Center);
  BodyWidget->SetVerticalAlignment(VAlign_Center);
  if (!Attach(BodyWidget, Stack)) return Fail(TEXT("Body"));
  if (UOverlaySlot* BodySlot = Cast<UOverlaySlot>(BodyWidget->Slot)) {
    BodySlot->SetHorizontalAlignment(HAlign_Fill);
    BodySlot->SetVerticalAlignment(VAlign_Fill);
  }
  UGridPanel* Grid = UmBtnMake<UGridPanel>(Tree, TEXT("Content"));
  if (!Attach(Grid, BodyWidget)) return Fail(TEXT("Content"));
  US08AnimatedIconWidget* IconWidget = UmBtnMake<US08AnimatedIconWidget>(Tree, TEXT("Icon"));
  if (!Attach(IconWidget, Grid)) return Fail(TEXT("Icon"));
  UmBtnPlace(IconWidget, 0, 0, FMargin(0.0f));
  UTextBlock* LabelWidget = UmBtnMake<UTextBlock>(Tree, TEXT("Label"));
  LabelWidget->SetFont(Theme.Font(TEXT("type.button")));
  LabelWidget->SetColorAndOpacity(FSlateColor(Theme.Color(TEXT("text.primary"))));
  LabelWidget->SetShadowOffset(FVector2D::ZeroVector);
  LabelWidget->SetJustification(ETextJustify::Center);
  if (!Attach(LabelWidget, Grid)) return Fail(TEXT("Label"));
  UmBtnPlace(LabelWidget, 0, 1, FMargin(0.0f));
  UBorder* Chip = UmBtnMake<UBorder>(Tree, TEXT("KeyChip"));
  if (const FSlateBrush* Skin = Theme.Skin(TEXT("key.chip"))) Chip->SetBrush(*Skin);
  Chip->SetPadding(FMargin(Theme.SpaceSu(TEXT("tag.padding.x")), Theme.SpaceSu(TEXT("tag.padding.y"))));
  Chip->SetVisibility(ESlateVisibility::Collapsed);
  if (!Attach(Chip, Grid)) return Fail(TEXT("KeyChip"));
  UmBtnPlace(Chip, 0, 2, FMargin(Theme.SpaceSu(TEXT("tag.padding.x")), 0.0f, 0.0f, 0.0f));
  UTextBlock* Key = UmBtnMake<UTextBlock>(Tree, TEXT("KeyText"));
  Key->SetFont(Theme.Font(TEXT("type.tag")));
  Key->SetColorAndOpacity(FSlateColor(Theme.Color(TEXT("text.primary"))));
  Key->SetShadowOffset(FVector2D::ZeroVector);
  if (!Attach(Key, Chip)) return Fail(TEXT("KeyText"));
  UImage* Ring = UmBtnMake<UImage>(Tree, TEXT("FocusRing"));
  if (const FSlateBrush* Skin = Theme.Skin(TEXT("btn.focus"))) Ring->SetBrush(*Skin);
  Ring->SetVisibility(ESlateVisibility::Collapsed);
  if (!Attach(Ring, Stack)) return Fail(TEXT("FocusRing"));
  if (UOverlaySlot* RingSlot = Cast<UOverlaySlot>(Ring->Slot)) {
    // 02 §4.3: the ring 2 su outside with a 2 su gap - the focus skin carries the gap, it overhangs the body by 4 su
    // (ring 2 su + gap 2 su = two tag.padding.y steps)
    RingSlot->SetHorizontalAlignment(HAlign_Fill);
    RingSlot->SetVerticalAlignment(VAlign_Fill);
    RingSlot->SetPadding(FMargin(-2.0f * Theme.SpaceSu(TEXT("tag.padding.y"))));
  }
  return true;
}

bool UUmButton::Initialize() {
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
    if (!bCodeDefaultTree) UE_LOG(LogTemp, Error, TEXT("UMHUD button default tree: %s"), *Error);
    Box = UmBtnFind<USizeBox>(Tree, TEXT("Box"));
    Body = UmBtnFind<UBorder>(Tree, TEXT("Body"));
    Content = UmBtnFind<UGridPanel>(Tree, TEXT("Content"));
    Icon = UmBtnFind<US08AnimatedIconWidget>(Tree, TEXT("Icon"));
    Label = UmBtnFind<UTextBlock>(Tree, TEXT("Label"));
    KeyChip = UmBtnFind<UBorder>(Tree, TEXT("KeyChip"));
    KeyText = UmBtnFind<UTextBlock>(Tree, TEXT("KeyText"));
    FocusRing = UmBtnFind<UImage>(Tree, TEXT("FocusRing"));
  }
  if (bFirst) {
    // the press is decided on the button itself (Body / Label never take it)
    SetVisibility(ESlateVisibility::Visible);
    if (Content) Content->SetVisibility(ESlateVisibility::HitTestInvisible);
    if (FocusRing) FocusRing->SetVisibility(ESlateVisibility::Collapsed);
  }
  return bFirst;
}

bool UUmButton::HasAllParts(FString* OutMissing) const {
  TArray<FString> Missing;
  if (!Box) Missing.Add(TEXT("Box"));
  if (!Body) Missing.Add(TEXT("Body"));
  if (!Content) Missing.Add(TEXT("Content"));
  if (!Icon) Missing.Add(TEXT("Icon"));
  if (!Label) Missing.Add(TEXT("Label"));
  if (!KeyChip) Missing.Add(TEXT("KeyChip"));
  if (!KeyText) Missing.Add(TEXT("KeyText"));
  if (!FocusRing) Missing.Add(TEXT("FocusRing"));
  if (OutMissing) *OutMissing = FString::Join(Missing, TEXT(","));
  return Missing.Num() == 0;
}

double UUmButton::Now() const { return Clock ? Clock() : FPlatformTime::Seconds(); }

bool UUmButton::IsReduced() const {
  return ReducedOverride >= 0 ? ReducedOverride == 1 : S08IconMotion::IsReducedMotion();
}

void UUmButton::SetPress(FName InId, const TSharedPtr<FS09HudPressArbiter>& InArbiter,
                         const FS09OnHudPressOutcome& InOnOutcome) {
  PressId = InId;
  Arbiter = InArbiter;
  OnOutcome = InOnOutcome;
}

void UUmButton::ApplyModel(const FUmButtonModel& InModel) {
  const bool bSame = bHasModel && Model.Variant == InModel.Variant && Model.Label.EqualTo(InModel.Label) &&
                     Model.IconName == InModel.IconName && Model.bEnabled == InModel.bEnabled &&
                     Model.Reason.Key == InModel.Reason.Key && Model.Reason.Args.OrderIndependentCompareEqual(InModel.Reason.Args) &&
                     Model.bSelected == InModel.bSelected && Model.bBusy == InModel.bBusy &&
                     Model.KeyHint.EqualTo(InModel.KeyHint) && Model.bFocused == InModel.bFocused &&
                     Model.HeightSu == InModel.HeightSu && Model.MinWidthSu == InModel.MinWidthSu &&
                     Model.bFlat == InModel.bFlat && Model.PadXSu == InModel.PadXSu &&
                     Model.bDiscPrimary == InModel.bDiscPrimary && Model.DiscSu == InModel.DiscSu &&
                     Model.bOwnerTooltip == InModel.bOwnerTooltip && Model.bTableSlip == InModel.bTableSlip;
  if (bSame) return;
  const bool bWasSelected = bHasModel && Model.bSelected;
  Model = InModel;
  bHasModel = true;
  const UUmHudTheme& Theme = UUmHudTheme::Get();
  const bool bDisc = Model.Variant == EUmButtonVariant::Disc;
  if (Box) {
    Box->SetHeightOverride(Model.HeightSu > 0.0f ? Model.HeightSu : UmButton::DefaultHeightSu(Model.Variant));
    Box->SetMinDesiredWidth(Model.MinWidthSu > 0.0f ? Model.MinWidthSu : UmButton::MinWidthSu(Model.Variant));
  }
  // an icon-only button (no label: the TOP squares) centres its glyph without the side padding
  const bool bIconOnly = Model.Label.IsEmpty() && !Model.IconName.IsNone();
  const float PadX = Model.PadXSu > 0.0f ? Model.PadXSu : Theme.SpaceSu(TEXT("space.m"));
  if (Body) {
    Body->SetPadding(bDisc || bIconOnly ? FMargin(0.0f) : FMargin(PadX, 0.0f));
    // VS-4 HB-43: a disc cell lays its parts out from the cell's top edge across its whole width (HB-42 A2)
    Body->SetHorizontalAlignment(bDisc ? HAlign_Fill : HAlign_Center);
    Body->SetVerticalAlignment(bDisc ? VAlign_Fill : VAlign_Center);
  }
  if (Content) {
    Content->SetColumnFill(0, bDisc ? 1.0f : 0.0f);
    Content->SetRowFill(1, bDisc ? 1.0f : 0.0f);
  }
  // the text: type.button caps (disc: type.tag caps under the disc); busy reads "Отправлено…" (V-10)
  if (Label) {
    const FText Shown = S08ArtLook::HudTable() ? UmButton::StripKeyHint(Model.Label) : Model.Label;
    const FText Text = Model.bBusy ? UmText::Get(EUmTable::Hud, TEXT("hud.btn.sent")) : Shown;
    Label->SetText(Model.bBusy ? Text : Text.ToUpper());
    Label->SetFont(Theme.Font(bDisc ? TEXT("type.tag") : TEXT("type.button")));
    Label->SetVisibility(Text.IsEmpty() ? ESlateVisibility::Collapsed : ESlateVisibility::HitTestInvisible);
    FitWidthSu = -1.0f;  // the font is the theme's again: FitLabel measures it on the next tick
  }
  if (KeyChip && KeyText) {
    KeyText->SetText(Model.KeyHint);
    KeyChip->SetVisibility(Model.KeyHint.IsEmpty() ? ESlateVisibility::Collapsed : ESlateVisibility::HitTestInvisible);
  }
  // grid: disc = icon over its caption, the chip under; inline = icon, label, chip in a row
  const float Gap = Theme.SpaceSu(TEXT("tag.padding.x"));
  const float RimSu = bDisc && Theme.HasTextureSkin(TEXT("btn.normal")) ? UmBtnDiscV2RimSu : 0.0f;
  const float DiscSu = (Model.DiscSu > 0.0f ? Model.DiscSu : UmBtnDiscIconSu) - (RimSu > 0.0f ? UmBtnDiscV2ShrinkSu : 0.0f);
  const float DiscTopSu = UmButton::DiscTopSu + (RimSu > 0.0f ? UmBtnDiscV2DropSu : 0.0f);
  DiscRingSu = bDisc ? DiscSu : 0.0f;
  if (bDisc && Label && RimSu > 0.0f && !Label->GetText().IsEmpty() && FSlateApplication::IsInitialized() &&
      FSlateApplication::Get().GetRenderer()) {
    const float Scale = FMath::Max(0.1f, UmHudScale::Current().PxPerSu());
    FSlateFontInfo Font = Theme.Font(TEXT("type.tag"));
    const TSharedRef<FSlateFontMeasure> M = FSlateApplication::Get().GetRenderer()->GetFontMeasureService();
    const float TextW = static_cast<float>(M->Measure(Label->GetText(), Font, Scale).X) / Scale;
    const float Room = (Model.MinWidthSu > 0.0f ? Model.MinWidthSu : UmButton::MinWidthSu(Model.Variant)) - 2.0f * RimSu - 2.0f;
    if (TextW > Room && TextW > 1.0f) {
      Font.Size = FMath::Max(0.75f, Room / TextW) * Font.Size;
      Label->SetFont(Font);
    }
  }
  if (bDisc) {
    // VS-4 HB-43 (04 §2.14, ВР-VS2-HB42-12 / -13): the disc centred at y + 4; the caption box under it so that its
    // baseline lies at y + 67 su (every caption of the row on one line); the chip 20 x 20 su 2 su from the cell's
    // top-right corner, over the disc rim at most (ВР-VS2-HB42-08)
    const float CaptionTop = UmButton::DiscCaptionBaselineSu - RimSu - UmButton::TagAscentSu(UmHudScale::Current().PxPerSu());
    UmBtnPlace(Icon, 0, 0, FMargin(0.0f, DiscTopSu, 0.0f, 0.0f), HAlign_Center, VAlign_Top);
    UmBtnPlace(Label, 1, 0, FMargin(0.0f, FMath::Max(0.0f, CaptionTop - DiscTopSu - DiscSu), 0.0f, 0.0f), HAlign_Center,
               VAlign_Top);
    UmBtnPlace(KeyChip, 0, 0, FMargin(0.0f, UmButton::DiscChipInsetSu, UmButton::DiscChipInsetSu, 0.0f), HAlign_Right, VAlign_Top);
  } else {
    UmBtnPlace(Icon, 0, 0, FMargin(0.0f));
    UmBtnPlace(Label, 0, 1, FMargin(Model.IconName.IsNone() ? 0.0f : Gap * 2.0f, 0.0f, 0.0f, 0.0f));
    UmBtnPlace(KeyChip, 0, 2, FMargin(Gap * 2.0f, 0.0f, 0.0f, 0.0f));
  }
  if (KeyChip && KeyText) {
    // the disc chip is a 20 x 20 su square (KeyChip HB-08), its letter centred; the inline chip hugs its text
    const float LineSu = UmButton::TagAscentSu(UmHudScale::Current().PxPerSu()) * 2400.0f / 1900.0f;  // Roboto line / ascent
    KeyChip->SetPadding(bDisc ? FMargin(0.0f, FMath::Max(0.0f, 0.5f * (UmButton::DiscChipSu - LineSu))) :
                                FMargin(Theme.SpaceSu(TEXT("tag.padding.x")), Theme.SpaceSu(TEXT("tag.padding.y"))));
    KeyText->SetMinDesiredWidth(bDisc ? UmButton::DiscChipSu : 0.0f);
    KeyText->SetJustification(ETextJustify::Center);
    // a WBP keeps no theme font (the composite font is not saved): set it at run time like the label's
    KeyText->SetFont(Theme.Font(TEXT("type.tag")));
  }
  // the icon (HB-23: the side in su, the texture follows DPI x UI scale)
  if (Icon) {
    const float IconSu = bDisc ? DiscSu : UmBtnInlineIconSu;
    if (Model.IconName.IsNone()) {
      Icon->SetVisibility(ESlateVisibility::Collapsed);
    } else {
      bool bClamped = false;
      const int32 Px = S08IconMotion::ExportSizePx(IconSu, UmHudScale::Current().PxPerSu(), &bClamped);
      if (IconShown != Model.IconName || IconSizeShown != IconSu || IconPxShown != Px) {
        if (Icon->SetIcon(Model.IconName, IconSu, Px)) {
          Icon->SetDisplaySizeSu(IconSu);
          Icon->ShowAtRest();
          IconShown = Model.IconName;
          IconSizeShown = IconSu;
          IconPxShown = Px;
        }
      }
      Icon->SetVisibility(ESlateVisibility::HitTestInvisible);
    }
  }
  if (!bWasSelected && Model.bSelected && bDisc && !IsReduced()) PulseStart = Now();  // glyph 1.1 -> 1.0, 200 ms
  Restyle();
}

void UUmButton::ApplyDiscRing() {
  const UUmHudTheme& Theme = UUmHudTheme::Get();
  const TCHAR* StateKey = State == EUmButtonState::Hover     ? TEXT("hover")
                          : State == EUmButtonState::Pressed  ? TEXT("pressed")
                          : (State == EUmButtonState::Disabled || State == EUmButtonState::Busy) ? TEXT("disabled")
                          : State == EUmButtonState::Selected ? TEXT("active")
                                                              : TEXT("normal");
  const FName Key(*FString::Printf(TEXT("hud.action.ring.%s"), StateKey));
  const bool bShow = DiscRingSu > 0.0f && Content && WidgetTree && Theme.HasTextureSkin(Key) && !S08ArtLook::HudTable();
  if (!bShow) {
    if (DiscRing) DiscRing->SetVisibility(ESlateVisibility::Collapsed);
    return;
  }
  if (!DiscRing) {
    DiscRing = WidgetTree->ConstructWidget<UImage>(UImage::StaticClass(), FName(TEXT("DiscRingV2")));
    Content->AddChildToGrid(DiscRing, 0, 0);
  }
  if (const FSlateBrush* Brush = Theme.SkinFor(Key, UmHudScale::Current().PxPerSu())) DiscRing->SetBrush(*Brush);
  // the 72 su bezel of the kit around its 64 su disc: x1.125 of the drawn disc, centred on it
  const float RingSu = DiscRingSu * 1.125f;
  DiscRing->SetDesiredSizeOverride(FVector2D(RingSu, RingSu));
  const float DiscTopSu = UmButton::DiscTopSu + (Theme.HasTextureSkin(TEXT("btn.normal")) ? UmBtnDiscV2DropSu : 0.0f);
  UmBtnPlace(DiscRing, 0, 0, FMargin(0.0f, FMath::Max(0.0f, DiscTopSu - 0.5f * (RingSu - DiscRingSu)), 0.0f, 0.0f),
             HAlign_Center, VAlign_Top);
  DiscRing->SetVisibility(ESlateVisibility::HitTestInvisible);
}

void UUmButton::Restyle() {
  const UUmHudTheme& Theme = UUmHudTheme::Get();
  const EUmButtonState Old = State;
  State = UmButton::ResolveState(Model, bHovered, bPressedVisual);
  const float PxPerSu = UmHudScale::Current().PxPerSu();
  const bool bDisc = Model.Variant == EUmButtonVariant::Disc;
  const bool bOff = State == EUmButtonState::Disabled || State == EUmButtonState::Busy;
  if (Body) {
    if (Model.bFlat && Model.Variant == EUmButtonVariant::Normal &&
               (State == EUmButtonState::Normal || State == EUmButtonState::Focus)) {
      Body->SetBrush(FSlateNoResource());  // VS-2 HB-14: at rest the plate of the block shows through
    } else if (Model.bTableSlip && S08ArtLook::HudTable() &&
               (Theme.HasTextureSkin(TEXT("hud.table.card")) || Theme.HasTextureSkin(TEXT("hud.table.slip")))) {
      // slice 9: the pile chip is a small plate of the hero cards' marble (the paper slip only without it)
      const FName SlipKey = Theme.HasTextureSkin(TEXT("hud.table.card")) ? FName(TEXT("hud.table.card")) : FName(TEXT("hud.table.slip"));
      if (const FSlateBrush* Skin = Theme.SkinFor(SlipKey, PxPerSu)) {
        FSlateBrush Slip = *Skin;
        const bool bLit = State == EUmButtonState::Hover || State == EUmButtonState::Pressed || State == EUmButtonState::Selected;
        Slip.TintColor = FSlateColor(bLit ? FLinearColor::White : Theme.Color(TEXT("card.cream")));
        Body->SetBrush(Slip);
      }
    } else if (bDisc && S08ArtLook::HudTable()) {
      // HUD "Стол" (03 §3.5): a bare action disc with its caption - no square plate; hover / selected light a soft
      // round-cornered pad, the selected one with the P1 gold edge
      const bool bLit = State == EUmButtonState::Hover || State == EUmButtonState::Pressed;
      const bool bSel = State == EUmButtonState::Selected;
      if (bSel) {
        FLinearColor Pad = Theme.Color(TEXT("card.cream"));
        Pad.A = 0.10f;
        Body->SetBrush(FSlateRoundedBoxBrush(Pad, 10.0f, Theme.Color(TEXT("team.p1")), 2.0f));
      } else if (bLit) {
        FLinearColor Pad = Theme.Color(TEXT("card.cream"));
        Pad.A = 0.12f;
        Body->SetBrush(FSlateRoundedBoxBrush(Pad, 10.0f));
      } else {
        Body->SetBrush(FSlateNoResource());
      }
    } else if (const FSlateBrush* Skin = Theme.SkinFor(UmButton::SkinKeyFor(Model, State), PxPerSu)) {
      Body->SetBrush(*Skin);  // VS-4 HB-43: a disc cell too (its HB-08 skin, ВР-VS2-HB42-03)
    }
  }
  if (Label) Label->SetColorAndOpacity(FSlateColor(Theme.Color(UmButton::TextColorTokenFor(Model, State))));
  if (KeyText) KeyText->SetColorAndOpacity(FSlateColor(Theme.Color(bOff ? TEXT("text.secondary") : TEXT("text.primary"))));
  // slice 15 (blind review s14: «the gold M/A/G/E outshine the icons»): under the table look the key chip is quiet and
  // goes on a disabled command
  if (KeyChip && S08ArtLook::HudTable() && !Model.KeyHint.IsEmpty()) {
    KeyChip->SetRenderOpacity(0.55f);
    KeyChip->SetVisibility(bOff ? ESlateVisibility::Collapsed : ESlateVisibility::HitTestInvisible);
  }
  if (Icon) Icon->SetRenderOpacity(bOff ? Theme.Alpha(TEXT("state.disabled.opacity")) : 1.0f);
  ApplyDiscRing();
  // VS-2 HB-12 (04 §3.2): the pointer over a pressable button, "denied" over a disabled one (with its why.*); while a
  // command is in flight every registered cursor shows the hourglass anyway (UUmHudRoot::TickCursors)
  SetCursor(State == EUmButtonState::Disabled ? EMouseCursor::SlashedCircle : EMouseCursor::Hand);
  if (FocusRing) {
    const bool bRing = Model.bFocused;
    if (bRing) {
      const bool bPrimaryLook = Model.Variant == EUmButtonVariant::Primary || (Model.bDiscPrimary && !bOff);
      const FName RingKey = bPrimaryLook ? FName(TEXT("btn.primary.focus")) : FName(TEXT("btn.focus"));
      if (const FSlateBrush* Skin = Theme.SkinFor(RingKey, PxPerSu)) FocusRing->SetBrush(*Skin);
    }
    FocusRing->SetVisibility(bRing ? ESlateVisibility::HitTestInvisible : ESlateVisibility::Collapsed);
  }
  // Normal pressed: the text 1 su down (02 §4.3); reduced motion - colour only
  const bool bReduced = IsReduced();
  LabelOffsetSu = (!bReduced && Model.Variant == EUmButtonVariant::Normal && State == EUmButtonState::Pressed) ? 1.0f : 0.0f;
  if (Label) Label->SetRenderTranslation(FVector2D(0.0f, LabelOffsetSu));
  // scale targets; the move takes icon.press.ms into a press, hover.ms otherwise
  const float IconTo = UmButton::IconScale(Model.Variant, State, bReduced);
  const float BodyTo = UmButton::BodyScale(Model.Variant, State, bReduced);
  if (!FMath::IsNearlyEqual(IconTo, IconScaleTo) || !FMath::IsNearlyEqual(BodyTo, BodyScaleTo)) {
    IconScaleFrom = IconScaleNow;
    BodyScaleFrom = BodyScaleNow;
    IconScaleTo = IconTo;
    BodyScaleTo = BodyTo;
    AnimStart = Now();
    AnimMs = Theme.Ms(State == EUmButtonState::Pressed ? TEXT("icon.press.ms") : TEXT("hover.ms"));
    if (bReduced || AnimMs <= 0.0) {
      IconScaleNow = IconTo;
      BodyScaleNow = BodyTo;
      AnimMs = 0.0;
    }
  }
  // why.*: only while hovered over a disabled / busy button, after 300 ms (Step)
  if (!bOff || !bHovered) {
    if (bWhyShown && !Model.bOwnerTooltip) SetToolTipText(FText::GetEmpty());
    bWhyShown = false;
  }
  if (Old != State || AnimMs > 0.0) Step();
}

FText UUmButton::GetWhyText() const {
  const FS09Reason Reason = Model.Reason.IsSet() ? Model.Reason : FS09Reason::Make(TEXT("why.syncing"));
  return Reason.Args.Num() ? UmText::Format(EUmTable::Why, Reason.Key.ToString(), UmBtnArgs(Reason))
                           : UmText::Get(EUmTable::Why, Reason.Key.ToString());
}

void UUmButton::Step() {
  const double T = Now();
  if (AnimMs > 0.0) {
    const float A = FMath::Clamp(static_cast<float>((T - AnimStart) * 1000.0 / AnimMs), 0.0f, 1.0f);
    IconScaleNow = FMath::Lerp(IconScaleFrom, IconScaleTo, A);
    BodyScaleNow = FMath::Lerp(BodyScaleFrom, BodyScaleTo, A);
    if (A >= 1.0f) AnimMs = 0.0;
  }
  float Pulse = 1.0f;
  if (PulseStart >= 0.0) {
    const float P = FMath::Clamp(static_cast<float>((T - PulseStart) * 1000.0 / 200.0), 0.0f, 1.0f);
    Pulse = FMath::Lerp(1.1f, 1.0f, P);
    if (P >= 1.0f) PulseStart = -1.0;
  }
  if (Icon) {
    const FVector2D S(IconScaleNow * Pulse, IconScaleNow * Pulse);
    if (!Icon->GetRenderTransform().Scale.Equals(S, 1.0e-4)) Icon->SetRenderScale(S);
  }
  if (Box) {
    const FVector2D S(BodyScaleNow, BodyScaleNow);
    if (!Box->GetRenderTransform().Scale.Equals(S, 1.0e-4)) Box->SetRenderScale(S);
  }
  const bool bOff = State == EUmButtonState::Disabled || State == EUmButtonState::Busy;
  if (bHovered && bOff && !bWhyShown && HoverSince >= 0.0 && T - HoverSince >= 0.3) {
    bWhyShown = true;
    if (!Model.bOwnerTooltip) SetToolTipText(GetWhyText());  // VS-4 HB-43: ACTIONS draws its own HB-22 plate
  }
}

void UUmButton::FitLabel(float WidthSu) {
  if (!Label || !bHasModel || Model.Variant == EUmButtonVariant::Disc || WidthSu <= 1.0f) return;
  const FString Text = Label->GetText().ToString();
  if (FMath::Abs(WidthSu - FitWidthSu) < 0.5f && Text == FitText) return;
  FitWidthSu = WidthSu;
  FitText = Text;
  if (Text.IsEmpty() || !FSlateApplication::IsInitialized() || !FSlateApplication::Get().GetRenderer()) return;
  const UUmHudTheme& Theme = UUmHudTheme::Get();
  FSlateFontInfo Font = Theme.Font(TEXT("type.button"));
  const float Base = static_cast<float>(Font.Size);
  // measured at the real px per su: a glyph run at 1.125 px/su (720p, class S) is wider than at 1.0
  const float Scale = FMath::Max(0.1f, UmHudScale::Current().PxPerSu());
  const TSharedRef<FSlateFontMeasure> M = FSlateApplication::Get().GetRenderer()->GetFontMeasureService();
  const float TextW = static_cast<float>(M->Measure(Label->GetText(), Font, Scale).X) / Scale;
  const float PadX = Model.PadXSu > 0.0f ? Model.PadXSu : Theme.SpaceSu(TEXT("space.m"));
  const float Gap = Theme.SpaceSu(TEXT("tag.padding.x"));
  float Extra = 2.0f * PadX + 2.0f;
  if (Icon && !Model.IconName.IsNone() && Icon->GetVisibility() != ESlateVisibility::Collapsed) Extra += Icon->GetDesiredSize().X + 2.0f * Gap;
  if (KeyChip && KeyChip->GetVisibility() != ESlateVisibility::Collapsed) Extra += KeyChip->GetDesiredSize().X + 2.0f * Gap;
  const float Avail = WidthSu - Extra;
  float Size = Base;
  if (TextW > Avail && TextW > 0.0f && Avail > 0.0f) Size = FMath::Max(FMath::FloorToFloat(Base * Avail / TextW), FMath::CeilToFloat(0.7f * Base));
  if (!FMath::IsNearlyEqual(static_cast<float>(Label->GetFont().Size), Size)) {
    Font.Size = Size;
    Label->SetFont(Font);
  }
}

void UUmButton::NativeTick(const FGeometry& MyGeometry, float InDeltaTime) {
  Super::NativeTick(MyGeometry, InDeltaTime);
  FitLabel(static_cast<float>(MyGeometry.GetLocalSize().X));
  const bool bOff = State == EUmButtonState::Disabled || State == EUmButtonState::Busy;
  if (AnimMs > 0.0 || PulseStart >= 0.0 || (bHovered && bOff && !bWhyShown)) Step();
}

void UUmButton::SetPressedVisual(bool bOn) {
  if (bPressedVisual == bOn) return;
  bPressedVisual = bOn;
  Restyle();
}

void UUmButton::SimulateHover(bool bIn) {
  if (bHovered == bIn) return;
  bHovered = bIn;
  HoverSince = bIn ? Now() : -1.0;
  Restyle();
}

void UUmButton::SetPreviewPointer(bool bHover, bool bPressed) {
  bHovered = bHover;
  bPressedVisual = bPressed;
  HoverSince = bHover ? Now() : -1.0;
  Restyle();
  // the end pose of the state (a still sheet): no tween, no pulse
  IconScaleNow = IconScaleTo;
  BodyScaleNow = BodyScaleTo;
  AnimMs = 0.0;
  PulseStart = -1.0;
  Step();
}

void UUmButton::NativeOnMouseEnter(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent) {
  Super::NativeOnMouseEnter(InGeometry, InMouseEvent);
  SimulateHover(true);
}

void UUmButton::NativeOnMouseLeave(const FPointerEvent& InMouseEvent) {
  Super::NativeOnMouseLeave(InMouseEvent);
  SimulateHover(false);
}

FReply UUmButton::NativeOnMouseButtonDown(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent) {
  if (InMouseEvent.GetEffectingButton() != EKeys::LeftMouseButton || !Arbiter.IsValid()) return FReply::Unhandled();
  // DE-014: the press belongs to the logical id, the release decides (a disabled button takes it too: its answer is
  // the refusal with why.*, never silence)
  Arbiter->Press(PressId, Arbiter->Now());
  SetPressedVisual(true);
  FReply Reply = FReply::Handled();
  if (const TSharedPtr<SWidget> Cached = GetCachedWidget()) Reply.CaptureMouse(Cached.ToSharedRef());
  return Reply;
}

FReply UUmButton::NativeOnMouseButtonDoubleClick(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent) {
  return NativeOnMouseButtonDown(InGeometry, InMouseEvent);  // the second press of a fast double click is a press
}

FReply UUmButton::NativeOnMouseButtonUp(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent) {
  if (InMouseEvent.GetEffectingButton() != EKeys::LeftMouseButton || !Arbiter.IsValid()) return FReply::Unhandled();
  const bool bOver = InGeometry.IsUnderLocation(InMouseEvent.GetScreenSpacePosition());
  const FS09HudPressOutcome Outcome = Arbiter->Release(bOver ? PressId : NAME_None, Arbiter->Now());
  SetPressedVisual(false);
  FReply Reply = FReply::Handled().ReleaseMouseCapture();
  if (Outcome.Result == ES09HudPressResult::Act || Outcome.Result == ES09HudPressResult::Refused) {
    // UI-INP-011: the answer in the frame of the release - disabled / busy is a refusal with its reason (CUE-004)
    FS09Reason Blocked;
    if (Model.bBusy || !Model.bEnabled) {
      Blocked = Model.Reason.IsSet() ? Model.Reason : FS09Reason::Make(TEXT("why.syncing"));
    }
    OnOutcome.ExecuteIfBound(FS09HudPressArbiter::Decide(Outcome, Blocked));
  }
  return Reply;
}

void UUmButton::NativeOnMouseCaptureLost(const FCaptureLostEvent& CaptureLostEvent) {
  Super::NativeOnMouseCaptureLost(CaptureLostEvent);
  SetPressedVisual(false);
}

FString UUmButton::DescribeState() const {
  return FString::Printf(TEXT("variant=%s state=%s label=\"%s\" enabled=%d selected=%d busy=%d focus=%d why=%s"),
                         UmButtonVariantName(Model.Variant), UmButtonStateName(State), *Model.Label.ToString(),
                         Model.bEnabled ? 1 : 0, Model.bSelected ? 1 : 0, Model.bBusy ? 1 : 0,
                         Model.bFocused ? 1 : 0, Model.Reason.IsSet() ? *Model.Reason.Key.ToString() : TEXT("-"));
}
