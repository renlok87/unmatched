// SEL select-screen tile - see UmSelectTile.h.
#include "UmSelectTile.h"

#include "UmHeroCard.h"
#include "UmHudScale.h"
#include "UmHudTheme.h"
#include "UmTextFit.h"
#include "Blueprint/WidgetTree.h"
#include "Brushes/SlateRoundedBoxBrush.h"
#include "Components/Border.h"
#include "Components/CanvasPanel.h"
#include "Components/Image.h"
#include "Components/TextBlock.h"
#include "Engine/Texture2D.h"

using namespace UmRoomUi;

namespace {
constexpr float TileHoverRiseSu = 6.0f;
constexpr float TileFrameSu = 3.0f;
constexpr float TileBandSu = 30.0f;
constexpr float TileBadgeSu = 30.0f;
constexpr float TileInsetSu = 6.0f;
constexpr float TileCaptionPaddingSu = 4.0f;

FLinearColor TeamColor(ES08TeamSlot Slot, float Alpha = 1.0f) {
  FLinearColor C = FLinearColor(S08TeamPalette::ChipColor(Slot));  // the on-screen team colour (HUD chips)
  C.A = Alpha;
  return C;
}
}  // namespace

bool UUmSelectTile::Initialize() {
  const bool bFirst = Super::Initialize();
  if (!bFirst || !WidgetTree) return bFirst;
  if (!WidgetTree->RootWidget) {
    Canvas = WidgetTree->ConstructWidget<UCanvasPanel>(UCanvasPanel::StaticClass(), FName(TEXT("Canvas")));
    WidgetTree->RootWidget = Canvas;
    auto Border = [this](const TCHAR* Name) {
      UBorder* B = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), FName(Name));
      B->SetVisibility(ESlateVisibility::HitTestInvisible);
      B->SetPadding(FMargin(0.0f));
      B->SetHorizontalAlignment(HAlign_Center);
      B->SetVerticalAlignment(VAlign_Center);
      B->SetBrush(FSlateNoResource());
      Canvas->AddChild(B);
      return B;
    };
    auto Text = [this](const TCHAR* Name) {
      UTextBlock* T = WidgetTree->ConstructWidget<UTextBlock>(UTextBlock::StaticClass(), FName(Name));
      T->SetVisibility(ESlateVisibility::HitTestInvisible);
      Canvas->AddChild(T);
      return T;
    };
    Plate = Border(TEXT("Plate"));
    Picture = WidgetTree->ConstructWidget<UImage>(UImage::StaticClass(), FName(TEXT("Picture")));
    Picture->SetVisibility(ESlateVisibility::HitTestInvisible);
    Canvas->AddChild(Picture);
    Glyph = Text(TEXT("Glyph"));
    Band = Border(TEXT("Band"));
    Caption = Text(TEXT("Caption"));
    Frame = Border(TEXT("Frame"));
    Badge = Border(TEXT("Badge"));
    BadgeText = WidgetTree->ConstructWidget<UTextBlock>(UTextBlock::StaticClass(), FName(TEXT("BadgeText")));
    BadgeText->SetVisibility(ESlateVisibility::HitTestInvisible);
    Badge->SetContent(BadgeText);
  }
  Style(Caption, TEXT("type.caption"), TEXT("text.primary"));
  Style(Glyph, TEXT("type.display"), TEXT("text.primary"));
  Style(BadgeText, TEXT("type.caption"), TEXT("text.primary"));
  if (Caption) {
    Caption->SetJustification(ETextJustify::Center);
    Caption->SetTextOverflowPolicy(ETextOverflowPolicy::Ellipsis);
    Caption->SetClipping(EWidgetClipping::ClipToBounds);
  }
  if (Glyph) {
    Glyph->SetJustification(ETextJustify::Center);
    Glyph->SetText(FText::FromString(TEXT("?")));
  }
  if (BadgeText) BadgeText->SetJustification(ETextJustify::Center);
  SetVisibility(ESlateVisibility::Visible);
  return bFirst;
}

void UUmSelectTile::Apply(const FUmSelectTileModel& InModel, const FVector2D& InSizeSu, ES08TeamSlot InViewerLook) {
  Model = InModel;
  SizeSu = InSizeSu;
  ViewerLook = InViewerLook;
  const UUmHudTheme& Theme = UUmHudTheme::Get();
  const float Px = UmHudScale::Current().PxPerSu();
  if (Plate) {
    if (const FSlateBrush* Skin = Theme.SkinFor(TEXT("hud.table.card"), Px)) {
      Plate->SetBrush(*Skin);
    } else {
      Plate->SetBrush(FSlateRoundedBoxBrush(Theme.Color(TEXT("card.navy")), 8.0f, Theme.Color(TEXT("panel.edge")), 2.0f));
    }
  }
  if (Picture) {
    if (Model.Image) {
      FSlateBrush B;
      B.SetResourceObject(Model.Image);
      B.ImageSize = FVector2D(Model.Image->GetSizeX(), Model.Image->GetSizeY());
      B.DrawAs = ESlateBrushDrawType::Image;
      B.SetUVRegion(Model.Region);
      Picture->SetBrush(B);
    }
    Picture->SetVisibility(Model.Image ? ESlateVisibility::HitTestInvisible : ESlateVisibility::Collapsed);
  }
  if (Glyph) Glyph->SetVisibility(Model.Image ? ESlateVisibility::Collapsed : ESlateVisibility::HitTestInvisible);
  if (Band) {
    FLinearColor Ink = Theme.Color(TEXT("card.navy"));
    Ink.A = 0.86f;
    Band->SetBrush(FSlateRoundedBoxBrush(Ink, FVector4(0.0f, 0.0f, 6.0f, 6.0f)));
  }
  const bool bCompact = SizeSu.X < 96.0f;
  const float Inset = bCompact ? 2.5f : TileInsetSu;
  const float CapPad = bCompact ? 2.0f : TileCaptionPaddingSu;
  if (Caption) {
    const FName CaptionToken(TEXT("type.caption"));
    FSlateFontInfo Font = Theme.Font(CaptionToken);
    const float BaseSize = FMath::Max(1.0f, static_cast<float>(Font.Size));
    FString Label = Model.Label;
    const float Available = FMath::Max(8.0f, SizeSu.X - 2.0f * (Inset + CapPad));
    const float FitWidth = Available * (bCompact ? 0.88f : 0.94f);  // margin for DPI rounding at 720p
    const float MaxFont = bCompact ? 8.5f : 11.0f;
    const float MinFont = bCompact ? 6.5f : 7.0f;
    const float Natural = UmTextFit::WidthSu(FText::FromString(Label), CaptionToken);
    float WidestAtBase = Natural;
    if (Natural > FitWidth) {
      const float SingleLineSize = FMath::FloorToFloat(BaseSize * FitWidth / Natural);
      int32 SplitAt = INDEX_NONE;
      const bool bAtSpace = Label.FindChar(TEXT(' '), SplitAt);
      const bool bAtHyphen = !bAtSpace && Label.FindChar(TEXT('-'), SplitAt);
      if (SingleLineSize < (bCompact ? 8.5f : 10.0f) && (bAtSpace || bAtHyphen)) {
        const FString First = Label.Left(bAtSpace ? SplitAt : SplitAt + 1);
        const FString Rest = Label.Mid(SplitAt + 1);
        const float FirstW = UmTextFit::WidthSu(FText::FromString(First), CaptionToken);
        const float RestW = UmTextFit::WidthSu(FText::FromString(Rest), CaptionToken);
        WidestAtBase = FMath::Max(FirstW, RestW);
        Font.Size = FMath::Clamp(FMath::FloorToFloat(BaseSize * FitWidth / FMath::Max(1.0f, WidestAtBase)), MinFont, MaxFont);
        if (bAtSpace) Label[SplitAt] = TEXT('\n');
        else Label.InsertAt(SplitAt + 1, TEXT('\n'));
      } else {
        Font.Size = FMath::Clamp(SingleLineSize, MinFont, MaxFont);
      }
    } else if (bCompact) {
      Font.Size = FMath::Min(static_cast<float>(Font.Size), MaxFont);
    }
    // Never let centered text clip its first characters on the left: switch to left-aligned ellipsis if still wider.
    const float EstW = WidestAtBase * (static_cast<float>(Font.Size) / BaseSize);
    Caption->SetJustification(EstW > Available ? ETextJustify::Left : ETextJustify::Center);
    Caption->SetFont(Font);
    Caption->SetText(FText::FromString(Label));
  }
  if (Glyph) {
    FSlateFontInfo GFont = Theme.Font(TEXT("type.display"));
    if (bCompact) GFont.Size = 22.0f;
    Glyph->SetFont(GFont);
  }
  if (Badge && BadgeText) {
    const float BadgeDim = bCompact ? 20.0f : TileBadgeSu;
    FSlateFontInfo BFont = Theme.Font(TEXT("type.caption"));
    if (bCompact) BFont.Size = 9.0f;
    BadgeText->SetFont(BFont);
    Badge->SetBrush(FSlateRoundedBoxBrush(TeamColor(Model.BadgeLook), 0.5f * BadgeDim, S08TeamPalette::Keyline(), 2.0f));
    BadgeText->SetText(FText::AsNumber(Model.BadgeDigit));
    BadgeText->SetColorAndOpacity(FSlateColor(Theme.Color(TEXT("card.navy"))));
  }
  Layout();
}

void UUmSelectTile::Layout() {
  const UUmHudTheme& Theme = UUmHudTheme::Get();
  const float Rise = bHover && IsClickable() ? TileHoverRiseSu : 0.0f;
  const float W = SizeSu.X, H = SizeSu.Y;
  const bool bCompact = W < 96.0f;
  const float Y0 = -Rise;
  const bool bTwoLines = Caption && Caption->GetText().ToString().Contains(TEXT("\n"));
  const float BandBase = bCompact ? 18.0f : TileBandSu;
  const float BandHeight = bTwoLines ? BandBase + (bCompact ? 13.0f : 8.0f) : BandBase;
  Place(Plate, FVector2D(0.0f, Y0), FVector2D(W, H));
  const float Inset = bCompact ? 2.5f : TileInsetSu;
  const float PicH = FMath::Max(8.0f, H - 2.0f * Inset - BandHeight);
  Place(Picture, FVector2D(Inset, Y0 + Inset), FVector2D(W - 2.0f * Inset, PicH));
  const float GlyphH = bCompact ? 32.0f : 64.0f;
  Place(Glyph, FVector2D(Inset, Y0 + Inset + 0.5f * (PicH - GlyphH)), FVector2D(W - 2.0f * Inset, GlyphH));
  Place(Band, FVector2D(Inset, Y0 + H - Inset - BandHeight), FVector2D(W - 2.0f * Inset, BandHeight));
  const float CaptionInset = Inset + (bCompact ? 2.0f : TileCaptionPaddingSu);
  const float CaptionPadY = bTwoLines ? (bCompact ? 0.0f : 1.0f) : (bCompact ? 1.5f : 5.0f);
  Place(Caption, FVector2D(CaptionInset, Y0 + H - Inset - BandHeight + CaptionPadY),
        FVector2D(W - 2.0f * CaptionInset, BandHeight - 2.0f * CaptionPadY));
  // the frame: the viewer's team colour on hover / selected, the bronze edge otherwise
  if (Frame) {
    const bool bLit = (bHover && IsClickable()) || Model.bSelected;
    const FLinearColor Edge = bLit ? TeamColor(Model.bSelected && !bHover ? Model.BadgeLook : ViewerLook)
                                   : Theme.Color(TEXT("panel.edge"));
    Frame->SetBrush(FSlateRoundedBoxBrush(FLinearColor::Transparent, 8.0f, Edge, bLit ? TileFrameSu : 1.0f));
  }
  Place(Frame, FVector2D(-1.0f, Y0 - 1.0f), FVector2D(W + 2.0f, H + 2.0f));
  const float BadgeDim = bCompact ? 20.0f : TileBadgeSu;
  const float BadgeOut = bCompact ? 4.0f : 6.0f;
  Place(Badge, FVector2D(W - BadgeDim + BadgeOut, Y0 - BadgeOut), FVector2D(BadgeDim, BadgeDim));
  if (Badge) Badge->SetVisibility(Model.bBadge ? ESlateVisibility::HitTestInvisible : ESlateVisibility::Collapsed);
  const float Opacity = Model.State == EUmTileState::Taken ? 0.5f : Model.State == EUmTileState::Disabled ? 0.7f : 1.0f;
  // dimmed below the badge: the badge of the other side stays readable on a taken tile
  for (UWidget* Part : {static_cast<UWidget*>(Plate), static_cast<UWidget*>(Picture), static_cast<UWidget*>(Glyph),
                        static_cast<UWidget*>(Band), static_cast<UWidget*>(Caption)}) {
    if (Part) Part->SetRenderOpacity(Opacity);
  }
}

void UUmSelectTile::NativeOnMouseEnter(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent) {
  Super::NativeOnMouseEnter(InGeometry, InMouseEvent);
  bHover = true;
  Layout();
  if (OnHover) OnHover(true);
}

void UUmSelectTile::NativeOnMouseLeave(const FPointerEvent& InMouseEvent) {
  Super::NativeOnMouseLeave(InMouseEvent);
  bHover = false;
  bDown = false;
  Layout();
  if (OnHover) OnHover(false);
}

FReply UUmSelectTile::NativeOnMouseButtonDown(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent) {
  if (InMouseEvent.GetEffectingButton() != EKeys::LeftMouseButton) return FReply::Unhandled();
  bDown = true;
  return FReply::Handled();
}

FReply UUmSelectTile::NativeOnMouseButtonUp(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent) {
  if (InMouseEvent.GetEffectingButton() != EKeys::LeftMouseButton || !bDown) return FReply::Unhandled();
  bDown = false;
  if (IsClickable() && OnClick) OnClick();
  return FReply::Handled();
}
