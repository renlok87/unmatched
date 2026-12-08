#include "UmScreenQaMenu.h"

#include "UmButton.h"
#include "UmHudScale.h"
#include "UmHudTheme.h"
#include "Blueprint/WidgetTree.h"
#include "Components/Border.h"
#include "Components/CanvasPanel.h"
#include "Components/CanvasPanelSlot.h"
#include "Components/NamedSlot.h"
#include "Components/ScrollBox.h"
#include "Components/TextBlock.h"
#include "Components/VerticalBox.h"
#include "Components/VerticalBoxSlot.h"
#include "Dom/JsonObject.h"
#include "Dom/JsonValue.h"
#include "Serialization/JsonSerializer.h"
#include "Serialization/JsonWriter.h"

namespace UmQaMenu {

const TCHAR* PolicyApiString(EUmQaRefillPolicy Policy) {
  switch (Policy) {
    case EUmQaRefillPolicy::CycleAllUnique: return TEXT("CYCLE_ALL_UNIQUE");
    case EUmQaRefillPolicy::OrderedDeck: return TEXT("ORDERED_DECK");
    case EUmQaRefillPolicy::ScriptedQueue: return TEXT("SCRIPTED_REFILL_QUEUE");
    default: return TEXT("NORMAL");
  }
}

const TCHAR* PolicyLabel(EUmQaRefillPolicy Policy) {
  switch (Policy) {
    case EUmQaRefillPolicy::CycleAllUnique: return TEXT("Все уникальные");
    case EUmQaRefillPolicy::OrderedDeck: return TEXT("Порядок колоды");
    case EUmQaRefillPolicy::ScriptedQueue: return TEXT("Очередь руки");
    default: return TEXT("Обычная");
  }
}

const TCHAR* ModeLabel(EUmQaMatchMode Mode) {
  switch (Mode) {
    case EUmQaMatchMode::OneVsAll: return TEXT("1 против всех (1×35)");
    case EUmQaMatchMode::AllVsAll: return TEXT("Все против всех (36×36)");
    default: return TEXT("1×1 QA-матч");
  }
}

FString HeroSlugOf(const FString& HeroName) {
  FString Out;
  bool bDash = false;
  for (const TCHAR Ch : HeroName.ToLower()) {
    if ((Ch >= TEXT('a') && Ch <= TEXT('z')) || (Ch >= TEXT('0') && Ch <= TEXT('9'))) {
      Out.AppendChar(Ch);
      bDash = false;
    } else if (!bDash && !Out.IsEmpty()) {
      Out.AppendChar(TEXT('-'));
      bDash = true;
    }
  }
  while (Out.EndsWith(TEXT("-"))) Out.LeftChopInline(1);
  return Out;
}

TArray<FUmQaBoardOption> DefaultRealBoards() {
  return {
      {TEXT("c121b47f8d6eb28daccb76d05"), TEXT("Marmoreal")},
      {TEXT("c7fa64a26c29a0835f2383e63"), TEXT("Sarpedon")},
      {TEXT("c925f5c36344a7239262d4c44"), TEXT("Baskerville Manor")},
      {TEXT("c21e8cafc978d16d3f55accd4"), TEXT("Sherwood Forest")},
      {TEXT("cc92745cc858c94223a24c9be"), TEXT("Soho")},
      {TEXT("cc955ce4da46ae88f3039fbf2"), TEXT("Heorot")},
      {TEXT("c71a64d31063a846ab0b4e4a7"), TEXT("Hanging Gardens")},
      {TEXT("c5f355ec51a65c6c012e8daee"), TEXT("Sanctum Sanctorum")},
  };
}

void FillQueueAllUnique(const TArray<FS08CatalogCardEntry>& Catalog, TArray<FString>& OutQueue) {
  OutQueue.Reset();
  TArray<FString> Atk, Def, Ver, Sch, Other;
  for (const FS08CatalogCardEntry& C : Catalog) {
    if (C.CardType == TEXT("ATTACK")) Atk.Add(C.Id);
    else if (C.CardType == TEXT("DEFENSE")) Def.Add(C.Id);
    else if (C.CardType == TEXT("VERSATILE")) Ver.Add(C.Id);
    else if (C.CardType == TEXT("SCHEME")) Sch.Add(C.Id);
    else Other.Add(C.Id);
  }
  int32 Ia = 0, Id = 0, Iv = 0, Is = 0;
  while (Ia < Atk.Num() || Id < Def.Num() || Iv < Ver.Num() || Is < Sch.Num()) {
    if (Ia < Atk.Num()) OutQueue.Add(Atk[Ia++]);
    if (Id < Def.Num()) OutQueue.Add(Def[Id++]);
    if (Iv < Ver.Num()) OutQueue.Add(Ver[Iv++]);
    if (Is < Sch.Num()) OutQueue.Add(Sch[Is++]);
  }
  OutQueue.Append(Other);
}

void FillQueueCombatFirst(const TArray<FS08CatalogCardEntry>& Catalog, TArray<FString>& OutQueue) {
  OutQueue.Reset();
  for (const FS08CatalogCardEntry& C : Catalog) {
    if (C.CardType != TEXT("SCHEME")) OutQueue.Add(C.Id);
  }
  for (const FS08CatalogCardEntry& C : Catalog) {
    if (C.CardType == TEXT("SCHEME")) OutQueue.Add(C.Id);
  }
}

void FillQueueSchemesFirst(const TArray<FS08CatalogCardEntry>& Catalog, TArray<FString>& OutQueue) {
  OutQueue.Reset();
  for (const FS08CatalogCardEntry& C : Catalog) {
    if (C.CardType == TEXT("SCHEME")) OutQueue.Add(C.Id);
  }
  for (const FS08CatalogCardEntry& C : Catalog) {
    if (C.CardType != TEXT("SCHEME")) OutQueue.Add(C.Id);
  }
}

static TSharedRef<FJsonObject> BuildSeatJson(const FUmQaMenuModel& Model, const TArray<FString>& Queue, bool bAllowExhaustion) {
  TSharedRef<FJsonObject> Seat = MakeShared<FJsonObject>();
  Seat->SetStringField(TEXT("policy"), PolicyApiString(Model.Policy));
  if (Queue.Num() > 0) {
    TArray<TSharedPtr<FJsonValue>> Arr;
    for (const FString& Id : Queue) Arr.Add(MakeShared<FJsonValueString>(Id));
    Seat->SetArrayField(TEXT("refillQueue"), Arr);
  }
  Seat->SetBoolField(TEXT("loopQueue"), Model.bLoopQueue);
  Seat->SetBoolField(TEXT("recycleFromDiscard"), Model.bRecycleDiscard && !bAllowExhaustion);
  Seat->SetBoolField(TEXT("allowExhaustion"), bAllowExhaustion);
  if (Model.bAutoRefillTo5 && !bAllowExhaustion) {
    Seat->SetNumberField(TEXT("autoRefillToSize"), 5);
  }
  return Seat;
}

static TSharedRef<FJsonObject> BuildQaConfigObject(const FUmQaMenuModel& Model, const TArray<FString>& HostQ, const TArray<FString>& JoinerQ) {
  TSharedRef<FJsonObject> Root = MakeShared<FJsonObject>();
  Root->SetBoolField(TEXT("enabled"), true);
  Root->SetBoolField(TEXT("recordTrace"), true);
  Root->SetStringField(TEXT("scenarioId"), TEXT("QA-MENU-CUSTOM"));

  TSharedRef<FJsonObject> Preset = MakeShared<FJsonObject>();
  if (Model.bAdjacentStart) Preset->SetBoolField(TEXT("adjacentStart"), true);
  if (Model.bBoostHp24) Preset->SetNumberField(TEXT("boostHeroHpTo"), 24);
  if (Model.bEmptyDeckHost) Preset->SetNumberField(TEXT("hostDrawPileSize"), 0);
  Root->SetObjectField(TEXT("preset"), Preset);

  Root->SetObjectField(TEXT("host"), BuildSeatJson(Model, HostQ, Model.bEmptyDeckHost));
  Root->SetObjectField(TEXT("joiner"), BuildSeatJson(Model, JoinerQ, false));
  return Root;
}

FString BuildQaConfigJson(const FUmQaMenuModel& Model) {
  FString Out;
  TSharedRef<FJsonObject> Obj = BuildQaConfigObject(Model, Model.HostQueue, Model.JoinerQueue);
  TSharedRef<TJsonWriter<TCHAR, TCondensedJsonPrintPolicy<TCHAR>>> Writer =
      TJsonWriterFactory<TCHAR, TCondensedJsonPrintPolicy<TCHAR>>::Create(&Out);
  FJsonSerializer::Serialize(Obj, Writer);
  return Out;
}

FString BuildOrchestratorExportJson(const FUmQaMenuModel& Model, int32* OutMatchCount) {
  const TArray<FUmQaBoardOption> Boards = Model.Boards.Num() > 0 ? Model.Boards : DefaultRealBoards();
  auto MakeHeroObj = [](const FS08HeroEntry& H) {
    TSharedRef<FJsonObject> O = MakeShared<FJsonObject>();
    O->SetStringField(TEXT("id"), H.Id);
    O->SetStringField(TEXT("name"), H.Name);
    O->SetStringField(TEXT("slug"), HeroSlugOf(H.Name));
    return O;
  };

  TArray<TSharedPtr<FJsonValue>> Matches;
  int32 MatchIdx = 0;

  if (Model.MatchMode == EUmQaMatchMode::SingleQaMatch) {
    const FS08HeroEntry* H = Model.SelectedHostHero();
    const FS08HeroEntry* J = Model.SelectedJoinerHero();
    const FUmQaBoardOption& B = Boards.IsValidIndex(Model.BoardIndex) ? Boards[Model.BoardIndex] : Boards[0];
    if (H && J) {
      TSharedRef<FJsonObject> M = MakeShared<FJsonObject>();
      M->SetNumberField(TEXT("matchIndex"), MatchIdx++);
      M->SetNumberField(TEXT("round"), 1);
      M->SetStringField(TEXT("boardId"), B.Id);
      M->SetStringField(TEXT("boardName"), B.Label);
      M->SetObjectField(TEXT("host"), MakeHeroObj(*H));
      M->SetObjectField(TEXT("joiner"), MakeHeroObj(*J));
      M->SetObjectField(TEXT("qaConfig"), BuildQaConfigObject(Model, Model.HostQueue, Model.JoinerQueue));
      Matches.Add(MakeShared<FJsonValueObject>(M));
    }
  } else if (Model.MatchMode == EUmQaMatchMode::OneVsAll) {
    const FS08HeroEntry* Focal = Model.SelectedHostHero();
    if (Focal) {
      for (int32 I = 0; I < Model.Heroes.Num(); ++I) {
        if (Model.Heroes[I].Id == Focal->Id) continue;
        const FUmQaBoardOption& B = Boards[MatchIdx % Boards.Num()];
        TSharedRef<FJsonObject> M = MakeShared<FJsonObject>();
        M->SetNumberField(TEXT("matchIndex"), MatchIdx);
        M->SetNumberField(TEXT("round"), 1);
        M->SetStringField(TEXT("boardId"), B.Id);
        M->SetStringField(TEXT("boardName"), B.Label);
        M->SetObjectField(TEXT("host"), MakeHeroObj(*Focal));
        M->SetObjectField(TEXT("joiner"), MakeHeroObj(Model.Heroes[I]));
        M->SetObjectField(TEXT("qaConfig"), BuildQaConfigObject(Model, Model.HostQueue, {}));
        Matches.Add(MakeShared<FJsonValueObject>(M));
        ++MatchIdx;
      }
    }
  } else {
    // All-vs-All unique unordered pairs across all loaded heroes
    for (int32 I = 0; I < Model.Heroes.Num(); ++I) {
      for (int32 J = I + 1; J < Model.Heroes.Num(); ++J) {
        const FUmQaBoardOption& B = Boards[MatchIdx % Boards.Num()];
        TSharedRef<FJsonObject> M = MakeShared<FJsonObject>();
        M->SetNumberField(TEXT("matchIndex"), MatchIdx);
        M->SetNumberField(TEXT("round"), 1 + (MatchIdx / FMath::Max(1, Model.Heroes.Num() / 2)));
        M->SetStringField(TEXT("boardId"), B.Id);
        M->SetStringField(TEXT("boardName"), B.Label);
        M->SetObjectField(TEXT("host"), MakeHeroObj(Model.Heroes[I]));
        M->SetObjectField(TEXT("joiner"), MakeHeroObj(Model.Heroes[J]));
        M->SetObjectField(TEXT("qaConfig"), BuildQaConfigObject(Model, {}, {}));
        Matches.Add(MakeShared<FJsonValueObject>(M));
        ++MatchIdx;
      }
    }
  }

  if (OutMatchCount) *OutMatchCount = Matches.Num();
  FString Out;
  TSharedRef<TJsonWriter<TCHAR, TPrettyJsonPrintPolicy<TCHAR>>> Writer =
      TJsonWriterFactory<TCHAR, TPrettyJsonPrintPolicy<TCHAR>>::Create(&Out);
  FJsonSerializer::Serialize(Matches, Writer);
  return Out;
}

}  // namespace UmQaMenu

// ================================================================================================ widget

namespace {
void QaPlace(UWidget* W, float X, float Y, float WSu, float HSu) {
  if (!W) return;
  if (UCanvasPanelSlot* S = Cast<UCanvasPanelSlot>(W->Slot)) {
    S->SetAnchors(FAnchors(0.0f, 0.0f, 0.0f, 0.0f));
    S->SetAlignment(FVector2D::ZeroVector);
    S->SetPosition(FVector2D(X, Y));
    S->SetSize(FVector2D(WSu, HSu));
    S->SetAutoSize(false);
  }
}

void QaStyleText(UTextBlock* T, const TCHAR* FontTok, const TCHAR* ColorTok) {
  if (!T) return;
  const UUmHudTheme& Theme = UUmHudTheme::Get();
  T->SetFont(Theme.Font(FontTok));
  T->SetColorAndOpacity(FSlateColor(Theme.Color(ColorTok)));
}
}  // namespace

bool UUmScreenQaMenu::Initialize() {
  SetIsFocusable(true);
  const bool bFirst = Super::Initialize();
  if (!bFirst || !WidgetTree) return bFirst;
  SetUiId(TEXT("UI-SCR-QA-MENU"));
  SetScreenState(FName(TEXT("ready")));
  Model.Boards = UmQaMenu::DefaultRealBoards();
  if (!bUiBuilt) BuildUiTree();
  RefreshVisuals();
  return bFirst;
}

void UUmScreenQaMenu::BuildContent() {
  if (!bUiBuilt) BuildUiTree();
}

UUmButton* UUmScreenQaMenu::MakeBtn(const FString& Name, FName PressId) {
  UUmButton* B = WidgetTree->ConstructWidget<UUmButton>(UUmButton::StaticClass(), FName(*Name));
  if (Content) Content->AddChild(B);
  if (Arbiter.IsValid()) {
    TWeakObjectPtr<UUmScreenQaMenu> Weak(this);
    B->SetPress(PressId, Arbiter, FS09OnHudPressOutcome::CreateLambda([Weak, PressId](const FS09HudPressOutcome& O) {
      if (UUmScreenQaMenu* Self = Weak.Get()) Self->OnPress(PressId, O);
    }));
  }
  return B;
}

UTextBlock* UUmScreenQaMenu::MakeTxt(const FString& Name, const TCHAR* StyleToken, const TCHAR* ColorToken) {
  UTextBlock* T = WidgetTree->ConstructWidget<UTextBlock>(UTextBlock::StaticClass(), FName(*Name));
  if (Content) Content->AddChild(T);
  QaStyleText(T, StyleToken, ColorToken);
  return T;
}

void UUmScreenQaMenu::BuildUiTree() {
  if (bUiBuilt || !WidgetTree || !Body) return;
  bUiBuilt = true;

  Content = WidgetTree->ConstructWidget<UCanvasPanel>(UCanvasPanel::StaticClass(), FName(TEXT("QaContent")));
  Body->SetContent(Content);

  const UUmHudTheme& Theme = UUmHudTheme::Get();
  const float ScalePx = UmHudScale::Current().PxPerSu();

  LeftPanel = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), FName(TEXT("LeftPanel")));
  RightPanel = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), FName(TEXT("RightPanel")));
  QueueBox = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), FName(TEXT("QueueBox")));
  Content->AddChild(LeftPanel);
  Content->AddChild(RightPanel);
  Content->AddChild(QueueBox);

  if (const FSlateBrush* PanelBrush = Theme.ScreenSkin(TEXT("panel"), ScalePx)) {
    LeftPanel->SetBrush(*PanelBrush);
    RightPanel->SetBrush(*PanelBrush);
    QueueBox->SetBrush(*PanelBrush);
  }
  LeftPanel->SetBrushColor(FLinearColor(0.08f, 0.09f, 0.12f, 0.85f));
  RightPanel->SetBrushColor(FLinearColor(0.08f, 0.09f, 0.12f, 0.85f));
  QueueBox->SetBrushColor(FLinearColor(0.05f, 0.06f, 0.08f, 0.92f));

  // Header
  TitleText = MakeTxt(TEXT("QaTitle"), TEXT("type.title"), TEXT("text.primary"));
  TitleText->SetText(FText::FromString(TEXT("QA MATCH LAB  ·  ДЕТЕРМИНИРОВАННАЯ РУКА")));
  ApiStatusText = MakeTxt(TEXT("QaApiStatus"), TEXT("type.body"), TEXT("text.secondary"));
  CloseButton = MakeBtn(TEXT("QaCloseBtn"), FName(TEXT("qa.close")));

  // Left column
  ModeHeader = MakeTxt(TEXT("ModeHeader"), TEXT("type.heading"), TEXT("text.primary"));
  ModeHeader->SetText(FText::FromString(TEXT("Режим матчей")));
  ModeSingleBtn = MakeBtn(TEXT("ModeSingleBtn"), FName(TEXT("qa.mode.single")));
  ModeOneVsAllBtn = MakeBtn(TEXT("ModeOneVsAllBtn"), FName(TEXT("qa.mode.onevsall")));
  ModeAllVsAllBtn = MakeBtn(TEXT("ModeAllVsAllBtn"), FName(TEXT("qa.mode.allvsall")));

  BoardLabel = MakeTxt(TEXT("BoardLabel"), TEXT("type.body"), TEXT("text.secondary"));
  BoardLabel->SetText(FText::FromString(TEXT("Реальная доска:")));
  BoardPrevBtn = MakeBtn(TEXT("BoardPrevBtn"), FName(TEXT("qa.board.prev")));
  BoardValueText = MakeTxt(TEXT("BoardValueText"), TEXT("type.heading"), TEXT("text.primary"));
  BoardNextBtn = MakeBtn(TEXT("BoardNextBtn"), FName(TEXT("qa.board.next")));

  HostHeroLabel = MakeTxt(TEXT("HostHeroLabel"), TEXT("type.body"), TEXT("text.secondary"));
  HostHeroLabel->SetText(FText::FromString(TEXT("Герой Хоста (P1):")));
  HostPrevBtn = MakeBtn(TEXT("HostPrevBtn"), FName(TEXT("qa.host.prev")));
  HostHeroText = MakeTxt(TEXT("HostHeroText"), TEXT("type.heading"), TEXT("text.primary"));
  HostNextBtn = MakeBtn(TEXT("HostNextBtn"), FName(TEXT("qa.host.next")));

  JoinerHeroLabel = MakeTxt(TEXT("JoinerHeroLabel"), TEXT("type.body"), TEXT("text.secondary"));
  JoinerHeroLabel->SetText(FText::FromString(TEXT("Герой Оппонента (P2):")));
  JoinerPrevBtn = MakeBtn(TEXT("JoinerPrevBtn"), FName(TEXT("qa.joiner.prev")));
  JoinerHeroText = MakeTxt(TEXT("JoinerHeroText"), TEXT("type.heading"), TEXT("text.primary"));
  JoinerNextBtn = MakeBtn(TEXT("JoinerNextBtn"), FName(TEXT("qa.joiner.next")));

  PolicyHeader = MakeTxt(TEXT("PolicyHeader"), TEXT("type.heading"), TEXT("text.primary"));
  PolicyHeader->SetText(FText::FromString(TEXT("Политика пополнения руки")));
  PolNormalBtn = MakeBtn(TEXT("PolNormalBtn"), FName(TEXT("qa.pol.normal")));
  PolUniqueBtn = MakeBtn(TEXT("PolUniqueBtn"), FName(TEXT("qa.pol.unique")));
  PolOrderedBtn = MakeBtn(TEXT("PolOrderedBtn"), FName(TEXT("qa.pol.ordered")));
  PolScriptedBtn = MakeBtn(TEXT("PolScriptedBtn"), FName(TEXT("qa.pol.scripted")));

  PresetsHeader = MakeTxt(TEXT("PresetsHeader"), TEXT("type.heading"), TEXT("text.primary"));
  PresetsHeader->SetText(FText::FromString(TEXT("Пресеты состояния и добора")));
  ToggleAutoRefillBtn = MakeBtn(TEXT("ToggleAutoRefillBtn"), FName(TEXT("qa.tog.autorefill")));
  ToggleRecycleBtn = MakeBtn(TEXT("ToggleRecycleBtn"), FName(TEXT("qa.tog.recycle")));
  ToggleLoopBtn = MakeBtn(TEXT("ToggleLoopBtn"), FName(TEXT("qa.tog.loop")));
  ToggleAdjacentBtn = MakeBtn(TEXT("ToggleAdjacentBtn"), FName(TEXT("qa.tog.adjacent")));
  ToggleHp24Btn = MakeBtn(TEXT("ToggleHp24Btn"), FName(TEXT("qa.tog.hp24")));
  ToggleEmptyDeckBtn = MakeBtn(TEXT("ToggleEmptyDeckBtn"), FName(TEXT("qa.tog.emptydeck")));

  SummaryText = MakeTxt(TEXT("SummaryText"), TEXT("type.body"), TEXT("text.secondary"));
  SummaryText->SetAutoWrapText(true);

  // Right column
  TabHostQueueBtn = MakeBtn(TEXT("TabHostQueueBtn"), FName(TEXT("qa.tab.host")));
  TabJoinerQueueBtn = MakeBtn(TEXT("TabJoinerQueueBtn"), FName(TEXT("qa.tab.joiner")));
  PresetAllUniqueBtn = MakeBtn(TEXT("PresetAllUniqueBtn"), FName(TEXT("qa.preset.unique")));
  PresetCombatBtn = MakeBtn(TEXT("PresetCombatBtn"), FName(TEXT("qa.preset.combat")));
  PresetSchemesBtn = MakeBtn(TEXT("PresetSchemesBtn"), FName(TEXT("qa.preset.schemes")));
  PresetClearBtn = MakeBtn(TEXT("PresetClearBtn"), FName(TEXT("qa.preset.clear")));
  PopLastCardBtn = MakeBtn(TEXT("PopLastCardBtn"), FName(TEXT("qa.queue.pop")));

  CatalogHeader = MakeTxt(TEXT("CatalogHeader"), TEXT("type.body"), TEXT("text.secondary"));
  CatalogHeader->SetText(FText::FromString(TEXT("Карты героя (клик — добавить в очередь руки):")));

  CatalogScroll = WidgetTree->ConstructWidget<UScrollBox>(UScrollBox::StaticClass(), FName(TEXT("CatalogScroll")));
  CatalogScroll->SetAllowOverscroll(false);
  Content->AddChild(CatalogScroll);
  CatalogList = WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), FName(TEXT("CatalogList")));
  CatalogScroll->AddChild(CatalogList);

  QueueHeader = MakeTxt(TEXT("QueueHeader"), TEXT("type.body"), TEXT("text.secondary"));
  QueueHeader->SetText(FText::FromString(TEXT("Очередь руки (1–5: стартовая рука, 6+: порядок добора):")));
  QueuePreviewText = WidgetTree->ConstructWidget<UTextBlock>(UTextBlock::StaticClass(), FName(TEXT("QueuePreviewText")));
  QaStyleText(QueuePreviewText, TEXT("type.body"), TEXT("text.primary"));
  QueuePreviewText->SetAutoWrapText(true);
  QueueBox->SetContent(QueuePreviewText);

  // Footer
  StatusText = MakeTxt(TEXT("StatusText"), TEXT("type.body"), TEXT("text.secondary"));
  CreateMatchBtn = MakeBtn(TEXT("CreateMatchBtn"), FName(TEXT("qa.action.create")));
  ApplyHandBtn = MakeBtn(TEXT("ApplyHandBtn"), FName(TEXT("qa.action.apply")));
  ExportJsonBtn = MakeBtn(TEXT("ExportJsonBtn"), FName(TEXT("qa.action.export")));

  SetFrameSize(FVector2D(ModalW, ModalH));
  Layout();
}

void UUmScreenQaMenu::SetInput(const TSharedPtr<FS09HudPressArbiter>& InArbiter, FInput InInput) {
  Arbiter = InArbiter;
  Input = MoveTemp(InInput);
  if (!bUiBuilt) BuildUiTree();

  auto Bind = [this](UUmButton* B, FName Id) {
    if (!B || !Arbiter.IsValid()) return;
    TWeakObjectPtr<UUmScreenQaMenu> Weak(this);
    B->SetPress(Id, Arbiter, FS09OnHudPressOutcome::CreateLambda([Weak, Id](const FS09HudPressOutcome& O) {
      if (UUmScreenQaMenu* Self = Weak.Get()) Self->OnPress(Id, O);
    }));
  };
  Bind(CloseButton, FName(TEXT("qa.close")));
  Bind(ModeSingleBtn, FName(TEXT("qa.mode.single")));
  Bind(ModeOneVsAllBtn, FName(TEXT("qa.mode.onevsall")));
  Bind(ModeAllVsAllBtn, FName(TEXT("qa.mode.allvsall")));
  Bind(BoardPrevBtn, FName(TEXT("qa.board.prev")));
  Bind(BoardNextBtn, FName(TEXT("qa.board.next")));
  Bind(HostPrevBtn, FName(TEXT("qa.host.prev")));
  Bind(HostNextBtn, FName(TEXT("qa.host.next")));
  Bind(JoinerPrevBtn, FName(TEXT("qa.joiner.prev")));
  Bind(JoinerNextBtn, FName(TEXT("qa.joiner.next")));
  Bind(PolNormalBtn, FName(TEXT("qa.pol.normal")));
  Bind(PolUniqueBtn, FName(TEXT("qa.pol.unique")));
  Bind(PolOrderedBtn, FName(TEXT("qa.pol.ordered")));
  Bind(PolScriptedBtn, FName(TEXT("qa.pol.scripted")));
  Bind(ToggleAutoRefillBtn, FName(TEXT("qa.tog.autorefill")));
  Bind(ToggleRecycleBtn, FName(TEXT("qa.tog.recycle")));
  Bind(ToggleLoopBtn, FName(TEXT("qa.tog.loop")));
  Bind(ToggleAdjacentBtn, FName(TEXT("qa.tog.adjacent")));
  Bind(ToggleHp24Btn, FName(TEXT("qa.tog.hp24")));
  Bind(ToggleEmptyDeckBtn, FName(TEXT("qa.tog.emptydeck")));
  Bind(TabHostQueueBtn, FName(TEXT("qa.tab.host")));
  Bind(TabJoinerQueueBtn, FName(TEXT("qa.tab.joiner")));
  Bind(PresetAllUniqueBtn, FName(TEXT("qa.preset.unique")));
  Bind(PresetCombatBtn, FName(TEXT("qa.preset.combat")));
  Bind(PresetSchemesBtn, FName(TEXT("qa.preset.schemes")));
  Bind(PresetClearBtn, FName(TEXT("qa.preset.clear")));
  Bind(PopLastCardBtn, FName(TEXT("qa.queue.pop")));
  Bind(CreateMatchBtn, FName(TEXT("qa.action.create")));
  Bind(ApplyHandBtn, FName(TEXT("qa.action.apply")));
  Bind(ExportJsonBtn, FName(TEXT("qa.action.export")));
  RebuildCatalogRows();
  RefreshVisuals();
}

void UUmScreenQaMenu::ApplyCanvas(const FVector2D& InCanvasSu, bool bInClassS, float InPxPerSu) {
  SetCanvas(InCanvasSu, bInClassS, InPxPerSu);
  const float Margin = GetSafeMarginSu();
  ModalW = FMath::Min(1160.0f, InCanvasSu.X - 2.0f * Margin);
  ModalH = FMath::Min(760.0f, InCanvasSu.Y - 2.0f * Margin);
  SetFrameSize(FVector2D(ModalW, ModalH));
  Layout();
}

void UUmScreenQaMenu::Layout() {
  if (!Content) return;
  const float W = ModalW;
  const float H = ModalH;
  const float Pad = 18.0f;
  const float HeaderH = 44.0f;
  const float FooterH = 54.0f;
  const float BodyY = Pad + HeaderH + 10.0f;
  const float BodyH = H - BodyY - FooterH - Pad - 8.0f;
  const float LeftW = FMath::Clamp(W * 0.43f, 410.0f, 490.0f);
  const float RightX = Pad + LeftW + 14.0f;
  const float RightW = W - RightX - Pad;

  // Header
  QaPlace(TitleText, Pad, Pad + 4.0f, W - 310.0f, 32.0f);
  QaPlace(ApiStatusText, W - 290.0f, Pad + 10.0f, 150.0f, 24.0f);
  QaPlace(CloseButton, W - Pad - 124.0f, Pad, 124.0f, 36.0f);

  // Panels
  QaPlace(LeftPanel, Pad, BodyY, LeftW, BodyH);
  QaPlace(RightPanel, RightX, BodyY, RightW, BodyH);

  // Left column contents
  const float LX = Pad + 14.0f;
  const float LW = LeftW - 28.0f;
  float Y = BodyY + 12.0f;

  QaPlace(ModeHeader, LX, Y, LW, 24.0f);
  Y += 28.0f;
  const float MBtnW = (LW - 12.0f) / 3.0f;
  QaPlace(ModeSingleBtn, LX, Y, MBtnW, 34.0f);
  QaPlace(ModeOneVsAllBtn, LX + MBtnW + 6.0f, Y, MBtnW, 34.0f);
  QaPlace(ModeAllVsAllBtn, LX + 2.0f * (MBtnW + 6.0f), Y, MBtnW, 34.0f);
  Y += 44.0f;

  auto LayoutStepper = [&](UTextBlock* Label, UUmButton* Prev, UTextBlock* Val, UUmButton* Next) {
    QaPlace(Label, LX, Y, LW, 20.0f);
    Y += 22.0f;
    QaPlace(Prev, LX, Y, 44.0f, 34.0f);
    QaPlace(Val, LX + 52.0f, Y + 5.0f, LW - 104.0f, 26.0f);
    QaPlace(Next, LX + LW - 44.0f, Y, 44.0f, 34.0f);
    Y += 42.0f;
  };
  LayoutStepper(BoardLabel, BoardPrevBtn, BoardValueText, BoardNextBtn);
  LayoutStepper(HostHeroLabel, HostPrevBtn, HostHeroText, HostNextBtn);
  LayoutStepper(JoinerHeroLabel, JoinerPrevBtn, JoinerHeroText, JoinerNextBtn);

  QaPlace(PolicyHeader, LX, Y, LW, 24.0f);
  Y += 28.0f;
  const float HalfW = (LW - 8.0f) * 0.5f;
  QaPlace(PolNormalBtn, LX, Y, HalfW, 32.0f);
  QaPlace(PolUniqueBtn, LX + HalfW + 8.0f, Y, HalfW, 32.0f);
  Y += 38.0f;
  QaPlace(PolOrderedBtn, LX, Y, HalfW, 32.0f);
  QaPlace(PolScriptedBtn, LX + HalfW + 8.0f, Y, HalfW, 32.0f);
  Y += 42.0f;

  QaPlace(PresetsHeader, LX, Y, LW, 24.0f);
  Y += 28.0f;
  QaPlace(ToggleAutoRefillBtn, LX, Y, HalfW, 30.0f);
  QaPlace(ToggleRecycleBtn, LX + HalfW + 8.0f, Y, HalfW, 30.0f);
  Y += 36.0f;
  QaPlace(ToggleLoopBtn, LX, Y, HalfW, 30.0f);
  QaPlace(ToggleAdjacentBtn, LX + HalfW + 8.0f, Y, HalfW, 30.0f);
  Y += 36.0f;
  QaPlace(ToggleHp24Btn, LX, Y, HalfW, 30.0f);
  QaPlace(ToggleEmptyDeckBtn, LX + HalfW + 8.0f, Y, HalfW, 30.0f);
  Y += 38.0f;

  QaPlace(SummaryText, LX, Y, LW, FMath::Max(44.0f, BodyY + BodyH - Y - 10.0f));

  // Right column contents
  const float RX = RightX + 14.0f;
  const float RW = RightW - 28.0f;
  float RY = BodyY + 12.0f;

  const float TabW = (RW - 8.0f) * 0.5f;
  QaPlace(TabHostQueueBtn, RX, RY, TabW, 34.0f);
  QaPlace(TabJoinerQueueBtn, RX + TabW + 8.0f, RY, TabW, 34.0f);
  RY += 42.0f;

  const float PBtnW = (RW - 24.0f) / 5.0f;
  QaPlace(PresetAllUniqueBtn, RX, RY, PBtnW, 30.0f);
  QaPlace(PresetCombatBtn, RX + (PBtnW + 6.0f), RY, PBtnW, 30.0f);
  QaPlace(PresetSchemesBtn, RX + 2.0f * (PBtnW + 6.0f), RY, PBtnW, 30.0f);
  QaPlace(PopLastCardBtn, RX + 3.0f * (PBtnW + 6.0f), RY, PBtnW, 30.0f);
  QaPlace(PresetClearBtn, RX + 4.0f * (PBtnW + 6.0f), RY, PBtnW, 30.0f);
  RY += 38.0f;

  QaPlace(CatalogHeader, RX, RY, RW, 20.0f);
  RY += 24.0f;
  const float QueueAreaH = 148.0f;
  const float ScrollH = FMath::Max(120.0f, BodyY + BodyH - RY - QueueAreaH - 36.0f);
  QaPlace(CatalogScroll, RX, RY, RW, ScrollH);
  RY += ScrollH + 10.0f;

  QaPlace(QueueHeader, RX, RY, RW, 20.0f);
  RY += 22.0f;
  QaPlace(QueueBox, RX, RY, RW, QueueAreaH);

  // Footer
  const float FY = H - FooterH - Pad + 6.0f;
  QaPlace(StatusText, Pad, FY + 12.0f, W - 590.0f, 26.0f);
  QaPlace(ExportJsonBtn, W - Pad - 564.0f, FY, 180.0f, 44.0f);
  QaPlace(ApplyHandBtn, W - Pad - 374.0f, FY, 180.0f, 44.0f);
  QaPlace(CreateMatchBtn, W - Pad - 184.0f, FY, 184.0f, 44.0f);
}

void UUmScreenQaMenu::RebuildCatalogRows() {
  if (!CatalogList || !WidgetTree) return;
  CatalogList->ClearChildren();
  CatalogRowButtons.Reset();
  const TArray<FS08CatalogCardEntry>& Cards = Model.ActiveCatalog();
  for (int32 I = 0; I < Cards.Num(); ++I) {
    const FS08CatalogCardEntry& C = Cards[I];
    const FName PressId(*FString::Printf(TEXT("qa.card.%d"), I));
    UUmButton* Btn = WidgetTree->ConstructWidget<UUmButton>(
        UUmButton::StaticClass(), FName(*FString::Printf(TEXT("QaCardRow_%d"), I)));
    if (UVerticalBoxSlot* RowSlot = CatalogList->AddChildToVerticalBox(Btn)) {
      RowSlot->SetPadding(FMargin(0.0f, 0.0f, 0.0f, 4.0f));
    }
    const FString ShortType = C.CardType.Left(3);
    const int32 Val = C.AttackValue >= 0 ? C.AttackValue : C.DefenseValue;
    const FString Label = FString::Printf(TEXT("[%s %s | B%s] %s  (+%d)"),
                                          *ShortType,
                                          Val >= 0 ? *FString::FromInt(Val) : TEXT("-"),
                                          C.BoostValue >= 0 ? *FString::FromInt(C.BoostValue) : TEXT("-"),
                                          *C.Name, C.Count);
    FUmButtonModel BM;
    BM.Label = FText::FromString(Label);
    BM.HeightSu = 30.0f;
    BM.MinWidthSu = 420.0f;
    BM.PadXSu = 10.0f;
    Btn->ApplyModel(BM);
    if (Arbiter.IsValid()) {
      TWeakObjectPtr<UUmScreenQaMenu> Weak(this);
      Btn->SetPress(PressId, Arbiter, FS09OnHudPressOutcome::CreateLambda([Weak, PressId](const FS09HudPressOutcome& O) {
        if (UUmScreenQaMenu* Self = Weak.Get()) Self->OnPress(PressId, O);
      }));
    }
    CatalogRowButtons.Add(Btn);
  }
}

void UUmScreenQaMenu::RefreshVisuals() {
  if (!bUiBuilt) return;
  auto SetBtn = [](UUmButton* B, const FString& Label, bool bSelected = false, bool bPrimary = false,
                   bool bEnabled = true, float H = 34.0f) {
    if (!B) return;
    FUmButtonModel M;
    M.Variant = bPrimary ? EUmButtonVariant::Primary : EUmButtonVariant::Normal;
    M.Label = FText::FromString(Label);
    M.bSelected = bSelected;
    M.bEnabled = bEnabled;
    M.HeightSu = H;
    M.MinWidthSu = 40.0f;
    M.PadXSu = 8.0f;
    B->ApplyModel(M);
  };

  if (ApiStatusText) {
    ApiStatusText->SetText(FText::FromString(Model.bServerQaEnabled ? TEXT("QA API: ON") : TEXT("QA API: OFF")));
    ApiStatusText->SetColorAndOpacity(FSlateColor(
        Model.bServerQaEnabled ? FLinearColor(0.35f, 0.90f, 0.45f, 1.0f) : FLinearColor(0.95f, 0.42f, 0.38f, 1.0f)));
  }
  SetBtn(CloseButton, TEXT("Закрыть (F9)"), false, false, true, 36.0f);

  SetBtn(ModeSingleBtn, TEXT("1×1 QA"), Model.MatchMode == EUmQaMatchMode::SingleQaMatch);
  SetBtn(ModeOneVsAllBtn, TEXT("1 против всех"), Model.MatchMode == EUmQaMatchMode::OneVsAll);
  SetBtn(ModeAllVsAllBtn, TEXT("Все против всех"), Model.MatchMode == EUmQaMatchMode::AllVsAll);

  SetBtn(BoardPrevBtn, TEXT("<"));
  SetBtn(BoardNextBtn, TEXT(">"));
  if (BoardValueText) {
    const FUmQaBoardOption* B = Model.SelectedBoard();
    BoardValueText->SetText(FText::FromString(B ? B->Label : TEXT("Marmoreal")));
  }

  SetBtn(HostPrevBtn, TEXT("<"));
  SetBtn(HostNextBtn, TEXT(">"));
  if (HostHeroText) {
    const FS08HeroEntry* H = Model.SelectedHostHero();
    HostHeroText->SetText(FText::FromString(H ? H->Name : TEXT("— (загрузка)")));
  }

  SetBtn(JoinerPrevBtn, TEXT("<"));
  SetBtn(JoinerNextBtn, TEXT(">"));
  if (JoinerHeroText) {
    const FS08HeroEntry* J = Model.SelectedJoinerHero();
    JoinerHeroText->SetText(FText::FromString(J ? J->Name : TEXT("— (загрузка)")));
  }

  SetBtn(PolNormalBtn, TEXT("Обычная"), Model.Policy == EUmQaRefillPolicy::Normal, false, true, 32.0f);
  SetBtn(PolUniqueBtn, TEXT("Все уникальные"), Model.Policy == EUmQaRefillPolicy::CycleAllUnique, false, true, 32.0f);
  SetBtn(PolOrderedBtn, TEXT("Порядок колоды"), Model.Policy == EUmQaRefillPolicy::OrderedDeck, false, true, 32.0f);
  SetBtn(PolScriptedBtn, TEXT("Очередь руки"), Model.Policy == EUmQaRefillPolicy::ScriptedQueue, false, true, 32.0f);

  SetBtn(ToggleAutoRefillBtn, Model.bAutoRefillTo5 ? TEXT("[✓] Авто-добор (5)") : TEXT("[ ] Авто-добор (5)"), Model.bAutoRefillTo5, false, true, 30.0f);
  SetBtn(ToggleRecycleBtn, Model.bRecycleDiscard ? TEXT("[✓] Рецикл сброса") : TEXT("[ ] Рецикл сброса"), Model.bRecycleDiscard, false, true, 30.0f);
  SetBtn(ToggleLoopBtn, Model.bLoopQueue ? TEXT("[✓] Цикл очереди") : TEXT("[ ] Цикл очереди"), Model.bLoopQueue, false, true, 30.0f);
  SetBtn(ToggleAdjacentBtn, Model.bAdjacentStart ? TEXT("[✓] Старт вплотную") : TEXT("[ ] Старт вплотную"), Model.bAdjacentStart, false, true, 30.0f);
  SetBtn(ToggleHp24Btn, Model.bBoostHp24 ? TEXT("[✓] HP 24 (полная)") : TEXT("[ ] HP 24 (полная)"), Model.bBoostHp24, false, true, 30.0f);
  SetBtn(ToggleEmptyDeckBtn, Model.bEmptyDeckHost ? TEXT("[✓] Пустая колода P1") : TEXT("[ ] Пустая колода P1"), Model.bEmptyDeckHost, false, true, 30.0f);

  if (SummaryText) {
    const int32 EstMatches = Model.MatchMode == EUmQaMatchMode::SingleQaMatch
                                 ? 1
                                 : (Model.MatchMode == EUmQaMatchMode::OneVsAll
                                        ? FMath::Max(0, Model.Heroes.Num() - 1)
                                        : (Model.Heroes.Num() * FMath::Max(0, Model.Heroes.Num() - 1)) / 2);
    SummaryText->SetText(FText::FromString(FString::Printf(
        TEXT("Режим: %s (%d матчей)\nПолитика: %s | P1 очередь: %d | P2 очередь: %d"),
        UmQaMenu::ModeLabel(Model.MatchMode), EstMatches, UmQaMenu::PolicyLabel(Model.Policy),
        Model.HostQueue.Num(), Model.JoinerQueue.Num())));
  }

  SetBtn(TabHostQueueBtn, FString::Printf(TEXT("Очередь Хоста (%d)"), Model.HostQueue.Num()),
         Model.ActiveSeat == EUmQaSeatTab::Host);
  SetBtn(TabJoinerQueueBtn, FString::Printf(TEXT("Очередь Оппонента (%d)"), Model.JoinerQueue.Num()),
         Model.ActiveSeat == EUmQaSeatTab::Joiner);

  SetBtn(PresetAllUniqueBtn, TEXT("+ Все уник."), false, false, true, 30.0f);
  SetBtn(PresetCombatBtn, TEXT("+ Бой"), false, false, true, 30.0f);
  SetBtn(PresetSchemesBtn, TEXT("+ Схемы"), false, false, true, 30.0f);
  SetBtn(PopLastCardBtn, TEXT("- Последняя"), false, false, Model.ActiveQueue().Num() > 0, 30.0f);
  SetBtn(PresetClearBtn, TEXT("Очистить"), false, false, Model.ActiveQueue().Num() > 0, 30.0f);

  if (QueuePreviewText) {
    const TArray<FString>& Q = Model.ActiveQueue();
    const TArray<FS08CatalogCardEntry>& Cat = Model.ActiveCatalog();
    TMap<FString, FString> IdToName;
    for (const FS08CatalogCardEntry& C : Cat) IdToName.Add(C.Id, C.Name);
    if (Q.IsEmpty()) {
      QueuePreviewText->SetText(FText::FromString(TEXT("Очередь пуста — нажмите «+ Все уник.» или выберите карты сверху.")));
    } else {
      FString Lines;
      for (int32 I = 0; I < Q.Num(); ++I) {
        const FString* Found = IdToName.Find(Q[I]);
        const FString Name = Found ? *Found : Q[I];
        Lines += FString::Printf(TEXT("%d.%s%s"), I + 1, *Name, (I + 1 < Q.Num()) ? TEXT("  →  ") : TEXT(""));
        if (I == 4 && Q.Num() > 5) Lines += TEXT("\n[Добор]: ");
      }
      QueuePreviewText->SetText(FText::FromString(Lines));
    }
  }

  if (StatusText) {
    StatusText->SetText(FText::FromString(Model.StatusLine.IsEmpty()
                                              ? TEXT("F9 — закрыть · настройте руки или пресет")
                                              : Model.StatusLine));
  }

  SetBtn(ExportJsonBtn, TEXT("Экспорт JSON"), false, false, Model.Heroes.Num() >= 2, 44.0f);
  SetBtn(ApplyHandBtn, TEXT("Применить руку"), false, false, Model.bInActiveMatch && Model.bServerQaEnabled, 44.0f);
  SetBtn(CreateMatchBtn, TEXT("Создать QA-матч"), false, true, !Model.bInActiveMatch && Model.bServerQaEnabled, 44.0f);
}

void UUmScreenQaMenu::OnPress(FName Id, const FS09HudPressOutcome& Outcome) {
  if (Outcome.Result != ES09HudPressResult::Act) return;
  if (Input.OnSound) Input.OnSound(FName(TEXT("UI-BTN-CLICK")));

  const FString Key = Id.ToString();
  if (Key == TEXT("qa.close")) {
    if (Input.OnClose) Input.OnClose();
    return;
  }
  if (Key == TEXT("qa.mode.single")) Model.MatchMode = EUmQaMatchMode::SingleQaMatch;
  else if (Key == TEXT("qa.mode.onevsall")) Model.MatchMode = EUmQaMatchMode::OneVsAll;
  else if (Key == TEXT("qa.mode.allvsall")) Model.MatchMode = EUmQaMatchMode::AllVsAll;
  else if (Key == TEXT("qa.board.prev") && Model.Boards.Num() > 0) {
    Model.BoardIndex = (Model.BoardIndex + Model.Boards.Num() - 1) % Model.Boards.Num();
  } else if (Key == TEXT("qa.board.next") && Model.Boards.Num() > 0) {
    Model.BoardIndex = (Model.BoardIndex + 1) % Model.Boards.Num();
  } else if ((Key == TEXT("qa.host.prev") || Key == TEXT("qa.host.next")) && Model.Heroes.Num() > 0) {
    const int32 Delta = Key == TEXT("qa.host.next") ? 1 : Model.Heroes.Num() - 1;
    Model.HostHeroIndex = (Model.HostHeroIndex + Delta) % Model.Heroes.Num();
    Model.HostQueue.Reset();
    if (Input.OnHeroChanged && Model.SelectedHostHero()) {
      Input.OnHeroChanged(EUmQaSeatTab::Host, Model.SelectedHostHero()->Id);
    }
  } else if ((Key == TEXT("qa.joiner.prev") || Key == TEXT("qa.joiner.next")) && Model.Heroes.Num() > 0) {
    const int32 Delta = Key == TEXT("qa.joiner.next") ? 1 : Model.Heroes.Num() - 1;
    Model.JoinerHeroIndex = (Model.JoinerHeroIndex + Delta) % Model.Heroes.Num();
    Model.JoinerQueue.Reset();
    if (Input.OnHeroChanged && Model.SelectedJoinerHero()) {
      Input.OnHeroChanged(EUmQaSeatTab::Joiner, Model.SelectedJoinerHero()->Id);
    }
  } else if (Key == TEXT("qa.pol.normal")) Model.Policy = EUmQaRefillPolicy::Normal;
  else if (Key == TEXT("qa.pol.unique")) Model.Policy = EUmQaRefillPolicy::CycleAllUnique;
  else if (Key == TEXT("qa.pol.ordered")) Model.Policy = EUmQaRefillPolicy::OrderedDeck;
  else if (Key == TEXT("qa.pol.scripted")) Model.Policy = EUmQaRefillPolicy::ScriptedQueue;
  else if (Key == TEXT("qa.tog.autorefill")) Model.bAutoRefillTo5 = !Model.bAutoRefillTo5;
  else if (Key == TEXT("qa.tog.recycle")) Model.bRecycleDiscard = !Model.bRecycleDiscard;
  else if (Key == TEXT("qa.tog.loop")) Model.bLoopQueue = !Model.bLoopQueue;
  else if (Key == TEXT("qa.tog.adjacent")) Model.bAdjacentStart = !Model.bAdjacentStart;
  else if (Key == TEXT("qa.tog.hp24")) Model.bBoostHp24 = !Model.bBoostHp24;
  else if (Key == TEXT("qa.tog.emptydeck")) Model.bEmptyDeckHost = !Model.bEmptyDeckHost;
  else if (Key == TEXT("qa.tab.host")) {
    Model.ActiveSeat = EUmQaSeatTab::Host;
    RebuildCatalogRows();
  } else if (Key == TEXT("qa.tab.joiner")) {
    Model.ActiveSeat = EUmQaSeatTab::Joiner;
    RebuildCatalogRows();
  } else if (Key == TEXT("qa.preset.unique")) {
    UmQaMenu::FillQueueAllUnique(Model.ActiveCatalog(), Model.ActiveQueue());
  } else if (Key == TEXT("qa.preset.combat")) {
    UmQaMenu::FillQueueCombatFirst(Model.ActiveCatalog(), Model.ActiveQueue());
  } else if (Key == TEXT("qa.preset.schemes")) {
    UmQaMenu::FillQueueSchemesFirst(Model.ActiveCatalog(), Model.ActiveQueue());
  } else if (Key == TEXT("qa.preset.clear")) {
    Model.ActiveQueue().Reset();
  } else if (Key == TEXT("qa.queue.pop")) {
    if (Model.ActiveQueue().Num() > 0) Model.ActiveQueue().Pop();
  } else if (Key.StartsWith(TEXT("qa.card."))) {
    const int32 Idx = FCString::Atoi(*Key.Mid(8));
    const TArray<FS08CatalogCardEntry>& Cat = Model.ActiveCatalog();
    if (Cat.IsValidIndex(Idx)) {
      Model.ActiveQueue().Add(Cat[Idx].Id);
      Model.Policy = EUmQaRefillPolicy::ScriptedQueue;
    }
  } else if (Key == TEXT("qa.action.create")) {
    if (Input.OnCreateQaMatch) Input.OnCreateQaMatch(Model);
  } else if (Key == TEXT("qa.action.apply")) {
    if (Input.OnApplyHandNow) Input.OnApplyHandNow(Model);
  } else if (Key == TEXT("qa.action.export")) {
    if (Input.OnExportScenario) Input.OnExportScenario(Model);
  }

  RefreshVisuals();
}

void UUmScreenQaMenu::SetServerQaEnabled(bool bEnabled) {
  Model.bServerQaEnabled = bEnabled;
  RefreshVisuals();
}

void UUmScreenQaMenu::SetInActiveMatch(bool bInMatch) {
  Model.bInActiveMatch = bInMatch;
  RefreshVisuals();
}

void UUmScreenQaMenu::SetHeroes(const TArray<FS08HeroEntry>& InHeroes) {
  Model.Heroes.Reset();
  for (const FS08HeroEntry& H : InHeroes) {
    if (H.PlayableTier.IsEmpty() || H.PlayableTier == TEXT("UE5_READY")) {
      Model.Heroes.Add(H);
    }
  }
  if (Model.Heroes.IsEmpty()) Model.Heroes = InHeroes;
  Model.Heroes.Sort([](const FS08HeroEntry& A, const FS08HeroEntry& B) { return A.Name < B.Name; });
  Model.HostHeroIndex = FMath::Clamp(Model.HostHeroIndex, 0, FMath::Max(0, Model.Heroes.Num() - 1));
  Model.JoinerHeroIndex = Model.Heroes.Num() > 1 ? 1 : 0;
  RefreshVisuals();
}

void UUmScreenQaMenu::SetHeroCatalogCards(EUmQaSeatTab Seat, const TArray<FS08CatalogCardEntry>& InCards) {
  if (Seat == EUmQaSeatTab::Host) {
    Model.HostCatalogCards = InCards;
    if (Model.HostQueue.IsEmpty() && InCards.Num() > 0) {
      UmQaMenu::FillQueueAllUnique(InCards, Model.HostQueue);
    }
  } else {
    Model.JoinerCatalogCards = InCards;
    if (Model.JoinerQueue.IsEmpty() && InCards.Num() > 0) {
      UmQaMenu::FillQueueAllUnique(InCards, Model.JoinerQueue);
    }
  }
  if (Model.ActiveSeat == Seat) RebuildCatalogRows();
  RefreshVisuals();
}

void UUmScreenQaMenu::SetStatusLine(const FString& InStatus) {
  Model.StatusLine = InStatus;
  RefreshVisuals();
}

bool UUmScreenQaMenu::HandleEscape() {
  if (!IsShown()) return false;
  if (Input.OnClose) Input.OnClose();
  return true;
}

void UUmScreenQaMenu::OnVeilClick() {
  if (Input.OnClose) Input.OnClose();
}
