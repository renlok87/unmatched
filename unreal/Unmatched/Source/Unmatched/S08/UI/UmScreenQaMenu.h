// Developer / QA Match Lab overlay (non-Shipping builds only at runtime).
// Lets a developer or QA engineer configure 1x1 QA matches, 1-vs-All (1x35) gauntlets,
// and All-vs-All (36x36) matrices with deterministic hand/deck refill policies,
// inspect & compose exact scripted card queues per seat from live catalogCards(heroId),
// apply live hand overrides mid-match, or export a ready-to-run orchestrator JSON.
#pragma once

#include "CoreMinimal.h"
#include "../S08FlowController.h"
#include "../../S09/S09HudPress.h"
#include "UmScreenBase.h"
#include "UmScreenQaMenu.generated.h"

class UBorder;
class UCanvasPanel;
class UScrollBox;
class UTextBlock;
class UUmButton;
class UVerticalBox;

enum class EUmQaMatchMode : uint8 {
  SingleQaMatch = 0,
  OneVsAll,
  AllVsAll,
};

enum class EUmQaRefillPolicy : uint8 {
  Normal = 0,
  CycleAllUnique,
  OrderedDeck,
  ScriptedQueue,
};

enum class EUmQaSeatTab : uint8 {
  Host = 0,
  Joiner,
};

struct UNMATCHED_API FUmQaBoardOption {
  FString Id;
  FString Label;
};

struct UNMATCHED_API FUmQaMenuModel {
  bool bServerQaEnabled = false;
  bool bInActiveMatch = false;
  EUmQaMatchMode MatchMode = EUmQaMatchMode::SingleQaMatch;
  EUmQaRefillPolicy Policy = EUmQaRefillPolicy::ScriptedQueue;
  EUmQaSeatTab ActiveSeat = EUmQaSeatTab::Host;

  TArray<FUmQaBoardOption> Boards;
  int32 BoardIndex = 0;

  TArray<FS08HeroEntry> Heroes;
  int32 HostHeroIndex = 0;
  int32 JoinerHeroIndex = 1;

  bool bAutoRefillTo5 = true;
  bool bRecycleDiscard = true;
  bool bLoopQueue = true;
  bool bAdjacentStart = true;
  bool bBoostHp24 = false;
  bool bEmptyDeckHost = false;

  TArray<FS08CatalogCardEntry> HostCatalogCards;
  TArray<FS08CatalogCardEntry> JoinerCatalogCards;
  TArray<FString> HostQueue;    // catalog card IDs
  TArray<FString> JoinerQueue;  // catalog card IDs

  FString StatusLine;

  const FUmQaBoardOption* SelectedBoard() const {
    return Boards.IsValidIndex(BoardIndex) ? &Boards[BoardIndex] : nullptr;
  }
  const FS08HeroEntry* SelectedHostHero() const {
    return Heroes.IsValidIndex(HostHeroIndex) ? &Heroes[HostHeroIndex] : nullptr;
  }
  const FS08HeroEntry* SelectedJoinerHero() const {
    return Heroes.IsValidIndex(JoinerHeroIndex) ? &Heroes[JoinerHeroIndex] : nullptr;
  }
  TArray<FString>& ActiveQueue() { return ActiveSeat == EUmQaSeatTab::Host ? HostQueue : JoinerQueue; }
  const TArray<FString>& ActiveQueue() const { return ActiveSeat == EUmQaSeatTab::Host ? HostQueue : JoinerQueue; }
  const TArray<FS08CatalogCardEntry>& ActiveCatalog() const {
    return ActiveSeat == EUmQaSeatTab::Host ? HostCatalogCards : JoinerCatalogCards;
  }
};

namespace UmQaMenu {
UNMATCHED_API const TCHAR* PolicyApiString(EUmQaRefillPolicy Policy);
UNMATCHED_API const TCHAR* PolicyLabel(EUmQaRefillPolicy Policy);
UNMATCHED_API const TCHAR* ModeLabel(EUmQaMatchMode Mode);
UNMATCHED_API FString HeroSlugOf(const FString& HeroName);
UNMATCHED_API TArray<FUmQaBoardOption> DefaultRealBoards();
/** Fills Queue with every unique catalog card interleaved (ATK -> DEF -> VER -> SCH). */
UNMATCHED_API void FillQueueAllUnique(const TArray<FS08CatalogCardEntry>& Catalog, TArray<FString>& OutQueue);
/** Fills Queue with combat cards first (ATTACK / DEFENSE / VERSATILE). */
UNMATCHED_API void FillQueueCombatFirst(const TArray<FS08CatalogCardEntry>& Catalog, TArray<FString>& OutQueue);
/** Fills Queue with SCHEME cards first, followed by remaining unique cards. */
UNMATCHED_API void FillQueueSchemesFirst(const TArray<FS08CatalogCardEntry>& Catalog, TArray<FString>& OutQueue);
/** Serializes backend-compatible QaMatchConfig JSON for qaConfigureMatch(gameId, configJson). */
UNMATCHED_API FString BuildQaConfigJson(const FUmQaMenuModel& Model);
/** Serializes a ready-to-run orchestrator JSON array (1x1, 1-vs-All 35 matches, or All-vs-All 630 matches). */
UNMATCHED_API FString BuildOrchestratorExportJson(const FUmQaMenuModel& Model, int32* OutMatchCount = nullptr);
}  // namespace UmQaMenu

UCLASS(Blueprintable, BlueprintType)
class UNMATCHED_API UUmScreenQaMenu : public UUmModalBase {
  GENERATED_BODY()

 public:
  virtual bool Initialize() override;
  void ApplyCanvas(const FVector2D& InCanvasSu, bool bInClassS, float InPxPerSu);

  struct FInput {
    TFunction<void()> OnClose;
    TFunction<void(const FUmQaMenuModel& Model)> OnCreateQaMatch;
    TFunction<void(const FUmQaMenuModel& Model)> OnApplyHandNow;
    TFunction<void(const FUmQaMenuModel& Model)> OnExportScenario;
    TFunction<void(EUmQaSeatTab Seat, const FString& HeroId)> OnHeroChanged;
    TFunction<void(FName BankId)> OnSound;
  };
  void SetInput(const TSharedPtr<FS09HudPressArbiter>& InArbiter, FInput InInput);

  void SetServerQaEnabled(bool bEnabled);
  void SetInActiveMatch(bool bInMatch);
  void SetHeroes(const TArray<FS08HeroEntry>& InHeroes);
  void SetHeroCatalogCards(EUmQaSeatTab Seat, const TArray<FS08CatalogCardEntry>& InCards);
  void SetStatusLine(const FString& InStatus);
  const FUmQaMenuModel& GetModel() const { return Model; }
  bool HandleEscape();

 protected:
  virtual void BuildContent() override;
  virtual void OnVeilClick() override;

 private:
  void BuildUiTree();
  void RebuildCatalogRows();
  void RefreshVisuals();
  void Layout();
  void OnPress(FName Id, const FS09HudPressOutcome& Outcome);
  UUmButton* MakeBtn(const FString& Name, FName PressId);
  UTextBlock* MakeTxt(const FString& Name, const TCHAR* StyleToken, const TCHAR* ColorToken);

  UPROPERTY() TObjectPtr<UCanvasPanel> Content;
  UPROPERTY() TObjectPtr<UTextBlock> TitleText;
  UPROPERTY() TObjectPtr<UTextBlock> ApiStatusText;
  UPROPERTY() TObjectPtr<UUmButton> CloseButton;
  UPROPERTY() TObjectPtr<UBorder> LeftPanel;
  UPROPERTY() TObjectPtr<UBorder> RightPanel;

  // Left column controls
  UPROPERTY() TObjectPtr<UTextBlock> ModeHeader;
  UPROPERTY() TObjectPtr<UUmButton> ModeSingleBtn;
  UPROPERTY() TObjectPtr<UUmButton> ModeOneVsAllBtn;
  UPROPERTY() TObjectPtr<UUmButton> ModeAllVsAllBtn;

  UPROPERTY() TObjectPtr<UTextBlock> BoardLabel;
  UPROPERTY() TObjectPtr<UUmButton> BoardPrevBtn;
  UPROPERTY() TObjectPtr<UTextBlock> BoardValueText;
  UPROPERTY() TObjectPtr<UUmButton> BoardNextBtn;

  UPROPERTY() TObjectPtr<UTextBlock> HostHeroLabel;
  UPROPERTY() TObjectPtr<UUmButton> HostPrevBtn;
  UPROPERTY() TObjectPtr<UTextBlock> HostHeroText;
  UPROPERTY() TObjectPtr<UUmButton> HostNextBtn;

  UPROPERTY() TObjectPtr<UTextBlock> JoinerHeroLabel;
  UPROPERTY() TObjectPtr<UUmButton> JoinerPrevBtn;
  UPROPERTY() TObjectPtr<UTextBlock> JoinerHeroText;
  UPROPERTY() TObjectPtr<UUmButton> JoinerNextBtn;

  UPROPERTY() TObjectPtr<UTextBlock> PolicyHeader;
  UPROPERTY() TObjectPtr<UUmButton> PolNormalBtn;
  UPROPERTY() TObjectPtr<UUmButton> PolUniqueBtn;
  UPROPERTY() TObjectPtr<UUmButton> PolOrderedBtn;
  UPROPERTY() TObjectPtr<UUmButton> PolScriptedBtn;

  UPROPERTY() TObjectPtr<UTextBlock> PresetsHeader;
  UPROPERTY() TObjectPtr<UUmButton> ToggleAutoRefillBtn;
  UPROPERTY() TObjectPtr<UUmButton> ToggleRecycleBtn;
  UPROPERTY() TObjectPtr<UUmButton> ToggleLoopBtn;
  UPROPERTY() TObjectPtr<UUmButton> ToggleAdjacentBtn;
  UPROPERTY() TObjectPtr<UUmButton> ToggleHp24Btn;
  UPROPERTY() TObjectPtr<UUmButton> ToggleEmptyDeckBtn;

  UPROPERTY() TObjectPtr<UTextBlock> SummaryText;

  // Right column controls (hand & refill queue builder)
  UPROPERTY() TObjectPtr<UUmButton> TabHostQueueBtn;
  UPROPERTY() TObjectPtr<UUmButton> TabJoinerQueueBtn;
  UPROPERTY() TObjectPtr<UUmButton> PresetAllUniqueBtn;
  UPROPERTY() TObjectPtr<UUmButton> PresetCombatBtn;
  UPROPERTY() TObjectPtr<UUmButton> PresetSchemesBtn;
  UPROPERTY() TObjectPtr<UUmButton> PresetClearBtn;
  UPROPERTY() TObjectPtr<UUmButton> PopLastCardBtn;

  UPROPERTY() TObjectPtr<UTextBlock> CatalogHeader;
  UPROPERTY() TObjectPtr<UScrollBox> CatalogScroll;
  UPROPERTY() TObjectPtr<UVerticalBox> CatalogList;
  UPROPERTY() TArray<TObjectPtr<UUmButton>> CatalogRowButtons;

  UPROPERTY() TObjectPtr<UTextBlock> QueueHeader;
  UPROPERTY() TObjectPtr<UBorder> QueueBox;
  UPROPERTY() TObjectPtr<UTextBlock> QueuePreviewText;

  // Footer
  UPROPERTY() TObjectPtr<UTextBlock> StatusText;
  UPROPERTY() TObjectPtr<UUmButton> CreateMatchBtn;
  UPROPERTY() TObjectPtr<UUmButton> ApplyHandBtn;
  UPROPERTY() TObjectPtr<UUmButton> ExportJsonBtn;

  FUmQaMenuModel Model;
  TSharedPtr<FS09HudPressArbiter> Arbiter;
  FInput Input;
  bool bUiBuilt = false;
  float ModalW = 1080.0f;
  float ModalH = 720.0f;
};
