// VS-2 HB-06: the GAME screen of the UMG HUD - see UmGameHud.h.
#include "UmGameHud.h"
#include "UmHudLayout.h"
#include "UmHudTheme.h"
#include "Brushes/SlateRoundedBoxBrush.h"
#include "Components/Image.h"
#include "../S08ArtLook.h"

#include "UmHudLog.h"

#include "Blueprint/WidgetTree.h"
#include "Components/CanvasPanel.h"
#include "Components/CanvasPanelSlot.h"
#include "Components/SizeBox.h"
#include "Misc/PackageName.h"

const TCHAR* const UUmGameHud::WidgetBlueprintPath = TEXT("/Game/S08/UI/Hud/WBP_UI_SCR_GAME");

namespace UmGameHudSlots {
const TCHAR* SlotName(EUmGameSlot Slot) {
  switch (Slot) {
    case EUmGameSlot::Top: return TEXT("Top");
    case EUmGameSlot::Status: return TEXT("Status");
    case EUmGameSlot::PanelLoc: return TEXT("PanelLoc");
    case EUmGameSlot::PanelOpp: return TEXT("PanelOpp");
    case EUmGameSlot::OppHand: return TEXT("OppHand");
    case EUmGameSlot::Hand: return TEXT("Hand");
    case EUmGameSlot::Decks: return TEXT("Decks");
    case EUmGameSlot::DeckPanel: return TEXT("DeckPanel");
    case EUmGameSlot::Actions: return TEXT("Actions");
    case EUmGameSlot::CombatCenter: return TEXT("CombatCenter");
    case EUmGameSlot::CombatEdgeL: return TEXT("CombatEdgeL");
    case EUmGameSlot::CombatEdgeR: return TEXT("CombatEdgeR");
    case EUmGameSlot::Pending: return TEXT("Pending");
    case EUmGameSlot::SourceSlot: return TEXT("SourceSlot");
    case EUmGameSlot::Log: return TEXT("Log");
    case EUmGameSlot::Banner: return TEXT("Banner");
    case EUmGameSlot::Toast: return TEXT("Toast");
    case EUmGameSlot::Sub: return TEXT("Sub");
    case EUmGameSlot::TurnStrip: return TEXT("TurnStrip");
    default: return TEXT("?");
  }
}

FBox2D SlotRect(const FUmHudLayout& Layout, EUmGameSlot Slot) {
  switch (Slot) {
    case EUmGameSlot::Top: return Layout.Rect(EUmHudBlock::Top);
    case EUmGameSlot::Status: return Layout.Rect(EUmHudBlock::Status);
    case EUmGameSlot::PanelLoc: return Layout.Rect(EUmHudBlock::PanelLoc);
    case EUmGameSlot::PanelOpp: return Layout.Rect(EUmHudBlock::PanelOpp);
    case EUmGameSlot::OppHand: return Layout.Rect(EUmHudBlock::OppHand);
    case EUmGameSlot::Hand: {
      FBox2D Row = Layout.Rect(EUmHudBlock::Hand);
      const FBox2D& Caption = Layout.Rect(EUmHudBlock::HandCaption);
      if (Row.bIsValid && Caption.bIsValid) Row += Caption;
      return Row;
    }
    case EUmGameSlot::Decks: return Layout.Rect(EUmHudBlock::Decks);
    case EUmGameSlot::DeckPanel: return Layout.Rect(EUmHudBlock::DeckPanel);
    case EUmGameSlot::Actions: return Layout.Rect(EUmHudBlock::Actions);
    case EUmGameSlot::Pending:
      // VS-4 HB-35: the whole canvas - the block places its forms itself (the modal at CENTER, the class S compact in the
      // band SLOT ... PANEL-OPP, the toast over the hand caption); its root lets every other pointer through
      return FBox2D(FVector2D::ZeroVector, Layout.CanvasSu);
    case EUmGameSlot::CombatCenter: {
      // VS-3 HB-33 (04 §2.7): the combat centre - centred, y 80 (S 64, 72 under a shown STATUS), 560 (S 480) x <= 160
      const float W = Layout.bClassS ? 480.0f : 560.0f;
      const float Y = Layout.bClassS ? 64.0f : 80.0f;
      const float X = 0.5f * (static_cast<float>(Layout.CanvasSu.X) - W);
      return FBox2D(FVector2D(X, Y), FVector2D(X + W, Y + 168.0f));
    }
    case EUmGameSlot::CombatEdgeL:
    case EUmGameSlot::CombatEdgeR: {
      // VS-3 HB-30: the edge column - the «Карта выбрана» plate 28 su over the card, the card, the ribbon; the left one
      // also the defender's buttons (under the ribbon at 1080p, at the top left on the short canvas and in class S)
      FBox2D R = Layout.Rect(Slot == EUmGameSlot::CombatEdgeL ? EUmHudBlock::CombatL : EUmHudBlock::CombatR);
      if (!R.bIsValid) return R;
      R.Min.Y -= 28.0;
      if (Slot == EUmGameSlot::CombatEdgeL && Layout.Rect(EUmHudBlock::Defend).bIsValid) R += Layout.Rect(EUmHudBlock::Defend);
      return R;
    }
    case EUmGameSlot::SourceSlot: {
      // VS-4 HB-37: the card and its ribbon under it (4 + up to 40 su, + the 2 + 4 su hold bar; the S BOOST ribbon is
      // 190 su wide - HB-34 delta 04); the card flies in from outside it (painted beyond the slot, never hit-tested)
      FBox2D R = Layout.Rect(EUmHudBlock::SourceSlot);
      if (!R.bIsValid) return R;
      R.Max.Y += 56.0;
      R.Max.X = FMath::Max(R.Max.X, R.Min.X + 190.0);
      return R;
    }
    case EUmGameSlot::Log:
      // VS-4 HB-39: class S has no column - the slot is the list under TOP (360 x 320, open from «Журнал», ВР-H07)
      return Layout.bClassS ? UmHudLog::ListRectSu(Layout.Rect(EUmHudBlock::Top)) : Layout.Rect(EUmHudBlock::Log);
    case EUmGameSlot::Banner: return Layout.Rect(EUmHudBlock::Banner);
    case EUmGameSlot::TurnStrip: return Layout.Rect(EUmHudBlock::TurnStrip);
    case EUmGameSlot::Toast:
    case EUmGameSlot::Sub:
      // VS-4 HB-40 / HB-41: the whole canvas - the stack and the capsule place themselves by the chain of 04 §2.12
      // (their roots let every other pointer through)
      return FBox2D(FVector2D::ZeroVector, Layout.CanvasSu);
    default: return FBox2D(ForceInit);
  }
}

FName SlotKey(EUmGameSlot Slot) {
  switch (Slot) {
    case EUmGameSlot::Top: return FName(TEXT("top"));
    case EUmGameSlot::Status: return FName(TEXT("status"));
    case EUmGameSlot::PanelLoc:
    case EUmGameSlot::PanelOpp: return FName(TEXT("panels"));
    case EUmGameSlot::OppHand: return FName(TEXT("opphand"));
    case EUmGameSlot::Hand: return FName(TEXT("hand"));
    case EUmGameSlot::Decks: return FName(TEXT("decks"));
    case EUmGameSlot::DeckPanel: return FName(TEXT("deckpanel"));
    case EUmGameSlot::Actions: return FName(TEXT("actions"));
    case EUmGameSlot::CombatCenter:
    case EUmGameSlot::CombatEdgeL:
    case EUmGameSlot::CombatEdgeR: return FName(TEXT("combat"));
    case EUmGameSlot::Pending: return FName(TEXT("pending"));
    case EUmGameSlot::SourceSlot: return FName(TEXT("slot"));
    case EUmGameSlot::Log: return FName(TEXT("log"));
    case EUmGameSlot::Banner: return FName(TEXT("banner"));
    case EUmGameSlot::Toast: return FName(TEXT("toast"));
    case EUmGameSlot::Sub: return FName(TEXT("sub"));
    case EUmGameSlot::TurnStrip: return FName(TEXT("turnstrip"));
    default: return NAME_None;
  }
}

UClass* WbpOrNative(UClass* Native, const TCHAR* Package) {
  const FString Path(Package);
  if (Native && FPackageName::DoesPackageExist(Path)) {
    const FString ClassPath = Path + TEXT(".") + FPackageName::GetShortName(Path) + TEXT("_C");
    if (UClass* Wbp = LoadClass<UObject>(nullptr, *ClassPath, nullptr, LOAD_NoWarn | LOAD_Quiet)) {
      if (Wbp->IsChildOf(Native)) return Wbp;
    }
  }
  return Native;
}

bool HeightFollowsBlock(EUmGameSlot Slot) { return Slot == EUmGameSlot::Status; }

bool ShownByProperty(const UWidget* Widget) {
  if (!Widget || Widget->GetRenderOpacity() <= 0.0f) return false;
  const ESlateVisibility V = Widget->GetVisibility();
  return V == ESlateVisibility::Visible || V == ESlateVisibility::HitTestInvisible ||
         V == ESlateVisibility::SelfHitTestInvisible;
}
}  // namespace UmGameHudSlots

bool UUmGameHud::BuildDefaultTree(UWidgetTree& Tree, FS08AttachWidget Attach, FString* OutError) {
  UCanvasPanel* Root = Tree.ConstructWidget<UCanvasPanel>(UCanvasPanel::StaticClass(), FName(TEXT("Canvas")));
  Root->SetVisibility(ESlateVisibility::SelfHitTestInvisible);
  if (!Attach(Root, nullptr)) {
    if (OutError) *OutError = TEXT("attach failed: Canvas");
    return false;
  }
  for (int32 I = 0; I < UmGameSlotCount; ++I) {
    const TCHAR* Name = UmGameHudSlots::SlotName(static_cast<EUmGameSlot>(I));
    USizeBox* Box = Tree.ConstructWidget<USizeBox>(USizeBox::StaticClass(), FName(Name));
    // empty until its block moves in: no hit test, no paint
    Box->SetVisibility(ESlateVisibility::HitTestInvisible);
    if (!Attach(Box, Root)) {
      if (OutError) *OutError = FString::Printf(TEXT("attach failed: %s"), Name);
      return false;
    }
    if (UCanvasPanelSlot* CanvasSlot = Cast<UCanvasPanelSlot>(Box->Slot)) {
      CanvasSlot->SetAnchors(FAnchors(0.0f, 0.0f));
      CanvasSlot->SetAlignment(FVector2D::ZeroVector);
      CanvasSlot->SetAutoSize(false);
    }
  }
  return true;
}

bool UUmGameHud::Initialize() {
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
    if (!bCodeDefaultTree) UE_LOG(LogTemp, Error, TEXT("UMHUD game default tree: %s"), *Error);
    BindSlotsFromTree();
  }
  if (bFirst) EnsureSlots();
  if (bFirst) SetVisibility(ESlateVisibility::SelfHitTestInvisible);
  return bFirst;
}

void UUmGameHud::EnsureSlots() {
  if (!WidgetTree || !Canvas) return;
  if (!TurnStrip) {
    USizeBox* Box = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), FName(TEXT("TurnStrip")));
    Box->SetVisibility(ESlateVisibility::HitTestInvisible);
    if (UCanvasPanelSlot* CanvasSlot = Canvas->AddChildToCanvas(Box)) {
      CanvasSlot->SetAnchors(FAnchors(0.0f, 0.0f));
      CanvasSlot->SetAlignment(FVector2D::ZeroVector);
      CanvasSlot->SetAutoSize(false);
      TurnStrip = Box;
    }
  }
}

void UUmGameHud::BindSlotsFromTree() {
  UWidgetTree* Tree = WidgetTree;
  if (!Tree) return;
  Canvas = Cast<UCanvasPanel>(Tree->FindWidget(FName(TEXT("Canvas"))));
  TObjectPtr<USizeBox>* Slots[UmGameSlotCount] = {&Top,          &Status,      &PanelLoc,    &PanelOpp,   &OppHand,
                                                  &Hand,         &Decks,       &DeckPanel,   &Actions,    &CombatCenter,
                                                  &CombatEdgeL,  &CombatEdgeR, &Pending,     &SourceSlot, &Log,
                                                  &Banner,       &Toast,       &Sub,         &TurnStrip};
  for (int32 I = 0; I < UmGameSlotCount; ++I) {
    *Slots[I] = Cast<USizeBox>(Tree->FindWidget(FName(UmGameHudSlots::SlotName(static_cast<EUmGameSlot>(I)))));
  }
}

USizeBox* UUmGameHud::GetSlot(EUmGameSlot Which) const {
  const TObjectPtr<USizeBox> Slots[UmGameSlotCount] = {Top,         Status,      PanelLoc, PanelOpp,   OppHand, Hand,
                                                       Decks,       DeckPanel,   Actions,  CombatCenter, CombatEdgeL,
                                                       CombatEdgeR, Pending,     SourceSlot, Log,      Banner,  Toast,
                                                       Sub,         TurnStrip};
  const int32 I = static_cast<int32>(Which);
  return I >= 0 && I < UmGameSlotCount ? Slots[I].Get() : nullptr;
}

bool UUmGameHud::SetBlock(EUmGameSlot Which, UWidget* Block) {
  USizeBox* Box = GetSlot(Which);
  if (!Box || !Block) return false;
  if (Box->GetContent() == Block) return true;
  Box->SetContent(Block);
  return Box->GetContent() == Block;
}

bool UUmGameHud::HasAllParts(FString* OutMissing) const {
  TArray<FString> Missing;
  if (!Canvas) Missing.Add(TEXT("Canvas"));
  for (int32 I = 0; I < UmGameSlotCount; ++I) {
    if (!GetSlot(static_cast<EUmGameSlot>(I))) Missing.Add(UmGameHudSlots::SlotName(static_cast<EUmGameSlot>(I)));
  }
  if (OutMissing) *OutMissing = FString::Join(Missing, TEXT(","));
  return Missing.Num() == 0;
}

void UUmGameHud::ApplyLayout(const FUmHudLayout& InLayout, const TArray<FName>& SlateKeys, bool bAllSlate) {
  Layout = InLayout;
  ApplyTableDepth(InLayout);
  for (int32 I = 0; I < UmGameSlotCount; ++I) {
    const EUmGameSlot Which = static_cast<EUmGameSlot>(I);
    USizeBox* Box = GetSlot(Which);
    if (!Box) continue;
    const FBox2D Rect = UmGameHudSlots::SlotRect(InLayout, Which);
    const bool bSlate = bAllSlate || SlateKeys.Contains(UmGameHudSlots::SlotKey(Which));
    if (!Rect.bIsValid || bSlate) {
      Box->SetVisibility(ESlateVisibility::Collapsed);
      continue;
    }
    const FVector2D Size = Rect.Max - Rect.Min;
    // VS-2 HB-15: STATUS keeps the rect's width (it centres its capsule) and takes the capsule's height (48 / 78 su)
    const bool bAutoHeight = Box->GetContent() && UmGameHudSlots::HeightFollowsBlock(Which);
    Box->SetWidthOverride(static_cast<float>(Size.X));
    if (bAutoHeight) {
      Box->ClearHeightOverride();
    } else {
      Box->SetHeightOverride(static_cast<float>(Size.Y));
    }
    // an empty slot never takes the mouse; a block that moves in sets its own visibility on its content
    Box->SetVisibility(Box->GetContent() ? ESlateVisibility::SelfHitTestInvisible : ESlateVisibility::HitTestInvisible);
    if (UCanvasPanelSlot* CanvasSlot = Cast<UCanvasPanelSlot>(Box->Slot)) {
      CanvasSlot->SetAnchors(FAnchors(0.0f, 0.0f));
      CanvasSlot->SetAlignment(FVector2D::ZeroVector);
      CanvasSlot->SetAutoSize(bAutoHeight);
      CanvasSlot->SetPosition(Rect.Min);
      CanvasSlot->SetSize(Size);
      // slice 12: under the table look the actions' tray is the control panel's plate - it lies under the prompt and
      // the stage strip that stand on it
      if (Which == EUmGameSlot::Actions || Which == EUmGameSlot::OppHand) {
        // 2026-10-21 playtest F10: in class S (no panel plate) the actions' why tip stands over the DECKS chips right
        // above the row - the actions draw over them there, the tip is never cut by the chips
        const bool bSActions = Which == EUmGameSlot::Actions && InLayout.bClassS;
        CanvasSlot->SetZOrder(bSActions ? 1 : S08ArtLook::HudTable() ? -1 : 0);
      }
    }
  }
}

void UUmGameHud::CollectShotLines(TArray<FString>& Out, const FIntPoint& WindowPx) const {
  const FString Source = bCodeDefaultTree ? FString(TEXT("code-default")) : GetClass()->GetPathName();
  const bool bVisible = IsVisible() && WindowPx.X > 0 && WindowPx.Y > 0;
  Out.Add(FString::Printf(
      TEXT("SHOT widget id=UI-SCR-GAME impl=umg state=%s fighter=none bbox=0,0,%d,%d geom=painted visible=%d twin=0 "
           "source=%s slots=%d"),
      *ScreenState, WindowPx.X, WindowPx.Y, bVisible ? 1 : 0, *Source, UmGameSlotCount));
}

void UUmGameHud::SyncTableDecor() {
  const USizeBox* Owners[4] = {PanelLoc, PanelOpp, Actions, Decks};
  uint8 Mask = 0;
  for (int32 P = 0; P < 4; ++P) {
    const UWidget* Content = Owners[P] ? Owners[P]->GetContent() : nullptr;
    if (Content && UmGameHudSlots::ShownByProperty(Owners[P]) && UmGameHudSlots::ShownByProperty(Content)) Mask |= 1 << P;
  }
  if (Mask == TableDecorMask) return;
  TableDecorMask = Mask;
  ApplyTableDepth(Layout);
}

void UUmGameHud::ApplyTableDepth(const FUmHudLayout& L) {
  // HUD "Стол" slice 15 (blind review s14: «the marble plates read as a flat UI texture»): a soft two-layer contact
  // shadow under each plate lying on the table (class L) - the hero cards, the opponent's plate, the control panel and
  // the piles tray
  if (!WidgetTree || !Canvas) return;
  const bool bOn = S08ArtLook::HudTable() && L.bTable && !L.bClassS;
  TArray<FBox2D> Plates;
  if (bOn) {
    Plates.Add(L.Rect(EUmHudBlock::PanelLoc));
    FBox2D Opp = L.Rect(EUmHudBlock::PanelOpp);
    if (L.HasRect(EUmHudBlock::OppHand)) Opp += L.Rect(EUmHudBlock::OppHand);
    Plates.Add(Opp);
    FBox2D Panel = L.Rect(EUmHudBlock::Actions);
    if (L.HasRect(EUmHudBlock::Status)) Panel += L.Rect(EUmHudBlock::Status);
    if (L.HasRect(EUmHudBlock::TurnStrip)) Panel += L.Rect(EUmHudBlock::TurnStrip);  // slice 19: the stage row
    Panel.Min.X = FMath::Min(Panel.Min.X, Panel.Max.X - 360.0 - 8.0);
    Panel = FBox2D(Panel.Min - FVector2D(0.0, UmHudLayout::TableTrayPadSu), Panel.Max + FVector2D(0.0, UmHudLayout::TableTrayPadSu));
    Plates.Add(Panel);
    const FBox2D PilesR = L.Rect(EUmHudBlock::Decks);
    Plates.Add(FBox2D(PilesR.Min - FVector2D(0.0, UmHudLayout::TableTrayPadSu), PilesR.Max + FVector2D(0.0, UmHudLayout::TableTrayPadSu)));
  }
  // slice 17 (blind reviews s15 / s16: «a bevel and an inner light rim»): a faint warm line 4 su inside each plate
  for (int32 P = 0; P < 4; ++P) {
    const FName Name(*FString::Printf(TEXT("TableRim%d"), P));
    UImage* Img = Cast<UImage>(WidgetTree->FindWidget(Name));
    const bool bShow = bOn && Plates.IsValidIndex(P) && Plates[P].bIsValid && (TableDecorMask & (1 << P));
    if (!Img && bShow) {
      Img = WidgetTree->ConstructWidget<UImage>(UImage::StaticClass(), Name);
      Canvas->AddChildToCanvas(Img);
    }
    if (!Img) continue;
    Img->SetVisibility(bShow ? ESlateVisibility::HitTestInvisible : ESlateVisibility::Collapsed);
    if (!bShow) continue;
    FLinearColor RimTint = UUmHudTheme::Get().Color(TEXT("light.key"));
    RimTint.A = 0.13f;
    Img->SetBrush(FSlateRoundedBoxBrush(FLinearColor::Transparent, 8.0f, RimTint, 1.0f));
    if (UCanvasPanelSlot* S = Cast<UCanvasPanelSlot>(Img->Slot)) {
      S->SetAnchors(FAnchors(0.0f, 0.0f));
      S->SetAlignment(FVector2D::ZeroVector);
      S->SetAutoSize(false);
      S->SetPosition(Plates[P].Min + FVector2D(4.0));
      S->SetSize(Plates[P].GetSize() - FVector2D(8.0));
      S->SetZOrder(5);
    }
  }
  // slice 19 (blind review s18: «flat plates - a bevel and highlights»): a 2 su light line under the top edge and a
  // shade line over the bottom edge of each plate
  const UUmHudTheme& Theme = UUmHudTheme::Get();
  FLinearColor TopHighlight = Theme.Color(TEXT("light.key"));
  TopHighlight.A = 0.16f;
  FLinearColor BottomShade = Theme.Color(TEXT("panel.veil"));
  BottomShade.A = 0.35f;
  for (int32 B = 0; B < 8; ++B) {
    const int32 P = B / 2;
    const bool bTopLine = (B % 2) == 0;
    const FName Name(*FString::Printf(TEXT("TableBevel%d"), B));
    UImage* Img = Cast<UImage>(WidgetTree->FindWidget(Name));
    const bool bShow = bOn && Plates.IsValidIndex(P) && Plates[P].bIsValid && (TableDecorMask & (1 << P));
    if (!Img && bShow) {
      Img = WidgetTree->ConstructWidget<UImage>(UImage::StaticClass(), Name);
      Canvas->AddChildToCanvas(Img);
    }
    if (!Img) continue;
    Img->SetVisibility(bShow ? ESlateVisibility::HitTestInvisible : ESlateVisibility::Collapsed);
    if (!bShow) continue;
    Img->SetBrush(FSlateRoundedBoxBrush(bTopLine ? TopHighlight : BottomShade, 1.0f));
    if (UCanvasPanelSlot* S = Cast<UCanvasPanelSlot>(Img->Slot)) {
      const FBox2D& R = Plates[P];
      S->SetAnchors(FAnchors(0.0f, 0.0f));
      S->SetAlignment(FVector2D::ZeroVector);
      S->SetAutoSize(false);
      S->SetPosition(FVector2D(R.Min.X + 14.0, bTopLine ? R.Min.Y + 2.0 : R.Max.Y - 4.0));
      S->SetSize(FVector2D(R.GetSize().X - 28.0, 2.0));
      S->SetZOrder(6);
    }
  }
  for (int32 I = 0; I < 8; ++I) {
    const int32 Plate = I / 2;
    const bool bOuter = (I % 2) == 1;
    const FName Name(*FString::Printf(TEXT("TableDepth%d"), I));
    UImage* Img = Cast<UImage>(WidgetTree->FindWidget(Name));
    const bool bShow = bOn && Plates.IsValidIndex(Plate) && Plates[Plate].bIsValid && (TableDecorMask & (1 << Plate));
    if (!Img && bShow) {
      Img = WidgetTree->ConstructWidget<UImage>(UImage::StaticClass(), Name);
      Canvas->AddChildToCanvas(Img);
    }
    if (!Img) continue;
    Img->SetVisibility(bShow ? ESlateVisibility::HitTestInvisible : ESlateVisibility::Collapsed);
    if (!bShow) continue;
    const float Grow = bOuter ? 7.0f : 2.0f;
    const FVector2D Drop(0.0, bOuter ? 9.0 : 4.0);
    FLinearColor DepthShade = Theme.Color(TEXT("panel.veil"));
    DepthShade.A = bOuter ? 0.22f : 0.45f;
    Img->SetBrush(FSlateRoundedBoxBrush(DepthShade, bOuter ? 18.0f : 12.0f));
    if (UCanvasPanelSlot* S = Cast<UCanvasPanelSlot>(Img->Slot)) {
      S->SetAnchors(FAnchors(0.0f, 0.0f));
      S->SetAlignment(FVector2D::ZeroVector);
      S->SetAutoSize(false);
      S->SetPosition(Plates[Plate].Min - FVector2D(Grow) + Drop);
      S->SetSize(Plates[Plate].GetSize() + FVector2D(2.0f * Grow));
      S->SetZOrder(-3);
    }
  }
}
