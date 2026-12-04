// VS-7 SC-09: one board tile of the LOBBY - see UmBoardChip.h.
#include "UmBoardChip.h"

#include "UmButton.h"
#include "UmScreenLobby.h"
#include "UmTextFit.h"
#include "UmGameHud.h"
#include "UmHudTheme.h"
#include "Blueprint/WidgetTree.h"
#include "Components/CanvasPanel.h"
#include "Components/CanvasPanelSlot.h"
#include "Components/Image.h"
#include "Components/TextBlock.h"
#include "Engine/Texture2D.h"
#include "HAL/PlatformProperties.h"
#include "Misc/PackageName.h"

namespace UmBoardChip {
FString ThumbPath(const FString& BoardId) {
  if (BoardId == UmLobby::SohoId) return TEXT("/Game/S08/UI/Boards/T_BoardThumb_soho");
  // Each playable board has a full-field thumbnail (dedicated Wave-1 thumbs, else EnvMaps 4K/BC textures).
  if (BoardId == UmLobby::MarmorealId) return TEXT("/Game/S08/UI/Boards/T_BoardThumb_marmoreal.T_BoardThumb_marmoreal");
  if (BoardId == UmLobby::SarpedonId) return TEXT("/Game/S08/UI/Boards/T_BoardThumb_sarpedon.T_BoardThumb_sarpedon");
  if (BoardId == UmLobby::BaskervilleId)
    return TEXT("/Game/S08/UI/Boards/T_BoardThumb_baskerville_manor");
  if (BoardId == UmLobby::SherwoodId)
    return TEXT("/Game/S08/UI/Boards/T_BoardThumb_sherwood_forest");
  if (const UmLobby::FBoardCatalogEntry* Entry = UmLobby::FindCatalogEntry(BoardId)) {
    if (!Entry->ThumbTexturePath.IsEmpty()) return Entry->ThumbTexturePath;
    if (!Entry->BaseColorPath.IsEmpty()) return Entry->BaseColorPath;
    if (!Entry->ShortBaseColorPath.IsEmpty()) return Entry->ShortBaseColorPath;
  }
  return FString();
}

TArray<FString> ThumbCandidatePaths(const FString& BoardId) {
  TArray<FString> Out;
  auto AddUniqueNonEmpty = [&Out](const FString& P) {
    if (!P.IsEmpty() && !Out.Contains(P)) Out.Add(P);
  };
  AddUniqueNonEmpty(ThumbPath(BoardId));
  if (const UmLobby::FBoardCatalogEntry* Entry = UmLobby::FindCatalogEntry(BoardId)) {
    if (!Entry->Key.IsEmpty()) {
      AddUniqueNonEmpty(FString::Printf(TEXT("/Game/S08/UI/Boards/T_BoardThumb_%s"), *Entry->Key));
    }
    AddUniqueNonEmpty(Entry->BaseColorPath);
    AddUniqueNonEmpty(Entry->ShortBaseColorPath);
  }
  return Out;
}

UTexture2D* LoadThumbTexture(const FString& BoardId, FString* OutResolvedPath) {
  if (OutResolvedPath) OutResolvedPath->Reset();
  for (const FString& Candidate : ThumbCandidatePaths(BoardId)) {
    int32 Dot = INDEX_NONE;
    const FString PackagePath = Candidate.FindChar(TEXT('.'), Dot) ? Candidate.Left(Dot) : Candidate;
    if (!FPlatformProperties::RequiresCookedData() && !FPackageName::DoesPackageExist(PackagePath)) {
      continue;
    }
    const FString FullPath =
        Dot != INDEX_NONE ? Candidate : FString::Printf(TEXT("%s.%s"), *PackagePath, *FPackageName::GetShortName(PackagePath));
    if (UTexture2D* Tex = LoadObject<UTexture2D>(nullptr, *FullPath, nullptr, LOAD_NoWarn | LOAD_Quiet)) {
      if (OutResolvedPath) *OutResolvedPath = Candidate;
      return Tex;
    }
  }
  return nullptr;
}

FBox2D ImageRect(const FVector2D& TileSu, const FVector2D& SrcPx) {
  const FVector2D Area(FMath::Max(0.0, TileSu.X - 2.0 * InsetSu), FMath::Max(0.0, TileSu.Y - 2.0 * InsetSu - NameRowSu));
  if (SrcPx.X <= 0.0 || SrcPx.Y <= 0.0 || Area.X <= 0.0 || Area.Y <= 0.0) return FBox2D(FVector2D(InsetSu), FVector2D(InsetSu));
  const double S = FMath::Min(Area.X / SrcPx.X, Area.Y / SrcPx.Y);
  const FVector2D Size = SrcPx * S;
  const FVector2D Min = FVector2D(InsetSu) + 0.5 * (Area - Size);
  return FBox2D(Min, Min + Size);
}
}  // namespace UmBoardChip

namespace {
void UmBcPlace(UWidget* W, const FVector2D& Pos, const FVector2D& Size) {
  if (UCanvasPanelSlot* S = W ? Cast<UCanvasPanelSlot>(W->Slot) : nullptr) {
    S->SetAnchors(FAnchors(0.0f, 0.0f));
    S->SetAlignment(FVector2D::ZeroVector);
    S->SetAutoSize(false);
    S->SetPosition(Pos);
    S->SetSize(Size);
  }
}
}  // namespace

bool UUmBoardChip::Initialize() {
  const bool bFirst = Super::Initialize();
  if (!bFirst || !WidgetTree) return bFirst;
  if (!WidgetTree->RootWidget) {
    UCanvasPanel* Canvas = WidgetTree->ConstructWidget<UCanvasPanel>(UCanvasPanel::StaticClass(), FName(TEXT("Canvas")));
    WidgetTree->RootWidget = Canvas;
    UClass* ButtonClass = UmGameHudSlots::WbpOrNative(UUmButton::StaticClass(), UUmButton::WidgetBlueprintPath);
    Button = WidgetTree->ConstructWidget<UUmButton>(ButtonClass, FName(TEXT("Button")));
    Canvas->AddChild(Button);
    Thumb = WidgetTree->ConstructWidget<UImage>(UImage::StaticClass(), FName(TEXT("Thumb")));
    Thumb->SetVisibility(ESlateVisibility::HitTestInvisible);
    Canvas->AddChild(Thumb);
    NameText = WidgetTree->ConstructWidget<UTextBlock>(UTextBlock::StaticClass(), FName(TEXT("NameText")));
    NameText->SetVisibility(ESlateVisibility::HitTestInvisible);
    NameText->SetJustification(ETextJustify::Center);
    NameText->SetWrappingPolicy(ETextWrappingPolicy::AllowPerCharacterWrapping);
    NameText->SetClipping(EWidgetClipping::ClipToBounds);

    Canvas->AddChild(NameText);
    BadgeText = WidgetTree->ConstructWidget<UTextBlock>(UTextBlock::StaticClass(), FName(TEXT("BadgeText")));
    BadgeText->SetVisibility(ESlateVisibility::HitTestInvisible);
    BadgeText->SetJustification(ETextJustify::Right);
    BadgeText->SetClipping(EWidgetClipping::ClipToBounds);
    Canvas->AddChild(BadgeText);
  }
  const UUmHudTheme& Theme = UUmHudTheme::Get();
  if (NameText) {
    NameText->SetFont(Theme.Font(TEXT("type.body")));
    NameText->SetShadowOffset(FVector2D::ZeroVector);
  }
  if (BadgeText) {
    BadgeText->SetFont(Theme.Font(TEXT("type.caption")));
    BadgeText->SetShadowOffset(FVector2D(1.0f, 1.0f));
  }
  return bFirst;
}

void UUmBoardChip::Setup(const FString& InBoardId, const FText& InName) {
  BoardId = InBoardId;
  if (NameText) NameText->SetText(InName);
  const UmLobby::FBoardCatalogEntry* Entry = UmLobby::FindCatalogEntry(BoardId);
  if (BadgeText) {
    BadgeText->SetText(Entry ? FText::FromString(UmLobby::BoardBadgeText(*Entry)) : FText::GetEmpty());
  }
  if (Entry) {
    SetToolTipText(FText::FromString(UmLobby::BoardMetaText(*Entry)));
  } else {
    SetToolTipText(FText::GetEmpty());
  }
  FString ResolvedPath;
  ThumbTexture = UmBoardChip::LoadThumbTexture(BoardId, &ResolvedPath);
  if (!ThumbTexture) {
    const FString Path = UmBoardChip::ThumbPath(BoardId);
    UE_LOG(LogTemp, Log, TEXT("BOARDTHUMB missing=%s board=%s"), Path.IsEmpty() ? TEXT("-") : *Path, *BoardId);
  }
  if (Thumb) {
    if (ThumbTexture) Thumb->SetBrushFromTexture(ThumbTexture, false);
    Thumb->SetVisibility(ThumbTexture ? ESlateVisibility::HitTestInvisible : ESlateVisibility::Collapsed);
  }
  Apply(SizeSu, bSelected, false, true);
}

void UUmBoardChip::SetPress(FName Id, const TSharedPtr<FS09HudPressArbiter>& Arbiter, const FS09OnHudPressOutcome& OnOutcome) {
  if (Button) Button->SetPress(Id, Arbiter, OnOutcome);
}

bool UUmBoardChip::HasThumb() const { return ThumbTexture != nullptr; }
FString UUmBoardChip::GetNameText() const { return NameText ? NameText->GetText().ToString() : FString(); }
FString UUmBoardChip::GetBadgeText() const { return BadgeText ? BadgeText->GetText().ToString() : FString(); }

void UUmBoardChip::Apply(const FVector2D& InSizeSu, bool bInSelected, bool bInFocused, bool bInEnabled) {
  SizeSu = InSizeSu;
  bSelected = bInSelected;
  if (Button) {
    FUmButtonModel B;
    B.Variant = EUmButtonVariant::Normal;
    B.HeightSu = SizeSu.Y;
    B.MinWidthSu = SizeSu.X;
    B.bSelected = bSelected;
    B.bFocused = bInFocused;
    B.bEnabled = bInEnabled;
    if (!bInEnabled) B.Reason.Key = FName(TEXT("why.syncing"));
    Button->ApplyModel(B);
  }
  UmBcPlace(Button, FVector2D::ZeroVector, SizeSu);
  const FVector2D Src = ThumbTexture ? FVector2D(ThumbTexture->GetSizeX(), ThumbTexture->GetSizeY()) : FVector2D(1337.0, 866.0);
  constexpr float NameHeight = 32.0f;
  constexpr float CaptionGap = 4.0f;
  const float CaptionTop = SizeSu.Y - NameHeight - 2.0f * UmBoardChip::InsetSu;
  const float ThumbTileHeight = CaptionTop + UmBoardChip::NameRowSu + UmBoardChip::InsetSu - CaptionGap;
  const FBox2D Img = UmBoardChip::ImageRect(FVector2D(SizeSu.X, ThumbTileHeight), Src);
  UmBcPlace(Thumb, Img.Min, Img.GetSize());
  if (Thumb && ThumbTexture) Thumb->SetDesiredSizeOverride(Img.GetSize());
  if (NameText) {
    const UUmHudTheme& Theme = UUmHudTheme::Get();
    FSlateFontInfo Font = Theme.Font(TEXT("type.body"));
    const float Width = UmTextFit::WidthSu(NameText->GetText(), TEXT("type.body"));
    const float Available = FMath::Max(1.0, SizeSu.X - 2.0 * UmBoardChip::InsetSu);
    const float MinFontSize = UmHudTheme::PointsFromSu(12.0f);
    if (Width > Available) Font.Size = FMath::Max(MinFontSize, Font.Size * Available / Width);
    const float NameY = ThumbTexture ? CaptionTop : 0.5f * (SizeSu.Y - NameHeight);
    UmBcPlace(NameText, FVector2D(UmBoardChip::InsetSu, NameY), FVector2D(Available, NameHeight));
    NameText->SetWrapTextAt(Available);
    NameText->SetFont(Font);
    NameText->SetColorAndOpacity(FSlateColor(Theme.Color(bSelected ? TEXT("card.glyph") : TEXT("text.primary"))));
  }
  if (BadgeText) {
    const UUmHudTheme& Theme = UUmHudTheme::Get();
    const bool bShowBadge = !BadgeText->GetText().IsEmpty() && SizeSu.X >= 96.0;
    BadgeText->SetVisibility(bShowBadge ? ESlateVisibility::HitTestInvisible : ESlateVisibility::Collapsed);
    if (bShowBadge) {
      const UmLobby::FBoardCatalogEntry* Entry = UmLobby::FindCatalogEntry(BoardId);
      const float BadgeW = FMath::Min(96.0f, static_cast<float>(SizeSu.X) - 2.0f * UmBoardChip::InsetSu);
      UmBcPlace(BadgeText, FVector2D(SizeSu.X - UmBoardChip::InsetSu - BadgeW, UmBoardChip::InsetSu),
                FVector2D(BadgeW, 18.0f));
      BadgeText->SetColorAndOpacity(FSlateColor(Theme.Color(
          (Entry && Entry->bIsCoop) ? TEXT("state.pending") : (bSelected ? TEXT("card.glyph") : TEXT("text.secondary")))));
    }
  }
}
