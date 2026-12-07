// Legacy Slate HUD command panel builder (RefreshHudCommandPanel: drafts, combat, pending, idle actions).
#include "S08FlowGameMode.h"
#include "S08FlowGameModeInternal.h"
#include "S08ArtLook.h"
#include "S08TraceLog.h"
#include "S08WhyText.h"
#include "UI/UmButton.h"
#include "UI/UmCardMedia.h"
#include "UI/UmHudPending.h"
#include "UI/UmHudTheme.h"
#include "UI/UmText.h"
#include "Styling/CoreStyle.h"
#include "Widgets/Colors/SColorBlock.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/SNullWidget.h"
#include "Widgets/Text/STextBlock.h"

void AS08FlowGameMode::RefreshHudCommandPanel() {
  const FS09PlayerPanel* Own = Hud.ViewerPanel();
  // ---- command panel (GD-033). Fonts >= 12pt (16px @96DPI) and button
  // targets >= 32px tall: P1 acceptance for 1280x720 readability. ----
  const bool bDraft = CommandUi.Mode == ES09CommandMode::ManeuverDraft;
  const bool bDiscard = CommandUi.Mode == ES09CommandMode::DiscardDraft;
  // VS-4 HB-35 (ВР-VS4-02): with the UMG choice the panel keeps no line of the attack draft / the resolve window (only
  // their buttons, until H6) and draws no choice, discard, ability or wait block; -S09Markers keeps it whole (gates)
  const bool bUmPending = UmPendingOwnsCommandPanel();
  bool bQuietLines = false;
  auto AddMarker = [this](const FLinearColor& Color) {
    if (!S08ArtLook::S08Markers()) return;  // HB-02 (VR-35): the pixel gate markers only with -S09Markers
    CommandBox->AddSlot().AutoHeight().Padding(0, 0, 0, 4)
        [SNew(SBox).WidthOverride(220).HeightOverride(14)
             [SNew(SColorBlock).Color(Color)]];
  };
  auto AddHeader = [this, &bQuietLines](const FString& Text, const FLinearColor& Tint) {
    if (bQuietLines) return;
    CommandBox->AddSlot().AutoHeight().Padding(0, 0, 0, 2)
        [SNew(STextBlock).Text(FText::FromString(Text))
             .Font(FCoreStyle::GetDefaultFontStyle("Bold", 16))
             .ColorAndOpacity(FSlateColor(Tint))];
  };
  auto AddLine = [this, &bQuietLines](const FString& Text) {
    if (bQuietLines) return;
    CommandBox->AddSlot().AutoHeight()
        [SNew(STextBlock).Text(FText::FromString(Text))
             .Font(FCoreStyle::GetDefaultFontStyle("Regular", 14))];
  };
  auto AddBigLine = [this, &bQuietLines](const FString& Text, const FLinearColor& Tint) {
    if (bQuietLines) return;
    CommandBox->AddSlot().AutoHeight().Padding(0, 2)
        [SNew(STextBlock).Text(FText::FromString(Text))
             .Font(FCoreStyle::GetDefaultFontStyle("Bold", 14))
             .ColorAndOpacity(FSlateColor(Tint))];
  };

  // ---- GD-034: combat result summary (privacy-safe: own values + damage) ----
  // Only while NO command panel is open: the 20s result window outlives combat,
  // and a later draft (e.g. the next turn's attack draft) owns the marker frame.
  if (MatchPresentation->LastCombatResult.bValid && MatchPresentation->LastCombatResult.ShownAt >= 0.0f &&
      Elapsed - MatchPresentation->LastCombatResult.ShownAt < 20.0f &&
      CommandUi.Mode == ES09CommandMode::None &&
      (S08ArtLook::S08Markers() || !UmCombatCenterOnUmg())) {  // VS-3 HB-33: the UMG centre says it (VS-2 open item 9)
    AddMarker(S08GmMarkers::ResultMarker);
    AddHeader(TEXT("COMBAT RESULT"), FLinearColor(0.25f, 1.0f, 0.5f, 1.0f));
    AddBigLine(MatchPresentation->LastCombatResult.OutcomeLine, FLinearColor(1.0f, 1.0f, 1.0f, 1.0f));
  }

  if (bDraft) {
    AddMarker(S08GmMarkers::ManeuverMarker);
    // The UMG status line already says what to do (ms.status.*); the English developer lines stay for the -S09Markers
    // gates only. The two buttons stay - the mouse path to confirm / reset - with the ms.btn.* texts of ST_Ms.
    const bool bDraftLines = S08ArtLook::S08Markers() || UmHudBlockOnSlate(TEXT("status"));
    if (bDraftLines) {
      AddHeader(TEXT("MANEUVER DRAFT - MOVE FIGHTERS"), FLinearColor(1.0f, 0.6f, 1.0f, 1.0f));
      AddLine(FString::Printf(TEXT("moves drafted: %d   boost: %s"), CommandUi.Moves.Num(),
                              CommandUi.BoostCardId.IsEmpty() ? TEXT("none") : TEXT("card")));
      AddLine(TEXT("click an own fighter, then a highlighted space; 1-9 boost card; Enter confirm; Esc cancel"));
    }
    FText ConfirmText;
    {
      const FS09CardView* Boost = nullptr;
      if (const FS09PlayerPanel* Viewer = Hud.ViewerPanel(); Viewer && !CommandUi.BoostCardId.IsEmpty()) {
        Boost = Viewer->Cards.FindByPredicate(
            [this](const FS09CardView& C) { return C.InstanceId == CommandUi.BoostCardId; });
      }
      FFormatNamedArguments Args;
      Args.Add(TEXT("n"), CommandUi.Moves.Num());
      if (Boost) {
        Args.Add(TEXT("b"), Boost->BoostValue);
        // 2026-10-21 playtest F3b: the card name in the interface language (the INT-018 rule of the card face)
        const bool bRu = UmCardMedia::PreferredLang() != TEXT("en");
        const bool bRuMissing = Boost->NameRu.IsEmpty() || Boost->NameRu == Boost->Name;
        Args.Add(TEXT("cardName"), FText::FromString(bRu && !bRuMissing ? Boost->NameRu : Boost->Name));
      }
      const TCHAR* Key = CommandUi.Moves.Num() == 0
                             ? (Boost ? TEXT("ms.btn.confirm.zero.boost") : TEXT("ms.btn.confirm.zero"))
                             : (Boost ? TEXT("ms.btn.confirm") : TEXT("ms.btn.confirm.noboost"));
      ConfirmText = UmText::Format(EUmTable::Ms, Key, Args);
      if (S08ArtLook::HudTable()) ConfirmText = UmButton::StripKeyHint(ConfirmText);  // ВР-39: the key in the tooltip
    }
    CommandBox->AddSlot().AutoHeight().Padding(0, 6, 0, 0)
        [SNew(SHorizontalBox) +
         SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 8, 0)
             [MakeHudPress(
                  FName(TEXT("hud.maneuver.confirm")),
                  [this]() { return HudBusyReason(); },
                  [this]() {
                    ConfirmDraft();
                  },
                  FMargin(14, 8), FLinearColor::White,
                  // 2026-10-15 (fonts): the HUD's button face (type.button, Roboto Bold Condensed), not Slate Bold 14
                  SNew(STextBlock).Text(bDraftLines ? FText::FromString(TEXT("CONFIRM MANEUVER (Enter)")) : ConfirmText)
                       .Font(UUmHudTheme::Get().Font(TEXT("type.button"))))] +
         SHorizontalBox::Slot().AutoWidth()
             [MakeHudPress(
                  FName(TEXT("hud.maneuver.clear")),
                  nullptr,
                  [this]() {
                    CancelDraft();
                  },
                  FMargin(14, 8), FLinearColor::White,
                  SNew(STextBlock).Text(bDraftLines ? FText::FromString(TEXT("CLEAR DRAFT (Esc)"))
                                                    : S08ArtLook::HudTable()
                                                        ? UmButton::StripKeyHint(UmText::Get(EUmTable::Ms, TEXT("ms.btn.reset")))
                                                        : UmText::Get(EUmTable::Ms, TEXT("ms.btn.reset")))
                       .Font(UUmHudTheme::Get().Font(TEXT("type.button"))))]];
  } else if (bUmPending && (bDiscard || CommandUi.Mode == ES09CommandMode::PendingChoice ||
                            (CommandUi.Mode == ES09CommandMode::AttackDraft && CommandUi.IsAttackAbilityPromptOpen()) ||
                            (CommandUi.Mode == ES09CommandMode::None && CommandUi.bHasPendingChoice))) {
    // VS-4 HB-35: UUmHudPending draws the hand-limit discard, the choice, King Arthur's BOOST and the opponent's choice
  } else if (bDiscard) {
    const int32 Need = CommandUi.PendingDiscard.Count;
    const int32 Have = CommandUi.DiscardSelection.Num();
    AddMarker(S08GmMarkers::DiscardMarker);
    AddHeader(TEXT("MANDATORY DISCARD - HAND OVER LIMIT"),
              FLinearColor(0.6f, 1.0f, 1.0f, 1.0f));
    // DE-024 (SD-43 п. 3): the pick lines are FS09DiscardPick's - the same for an effect's DISCARD_CARDS
    AddBigLine(FS09DiscardPick::From(CommandUi).PickLine(), FLinearColor(1.0f, 1.0f, 1.0f, 1.0f));
    AddLine(TEXT("click the lit cards or press 1-9 to toggle [DROP]; Enter confirms - no cancel, the turn then passes"));
    CommandBox->AddSlot().AutoHeight().Padding(0, 6, 0, 0)
        [MakeHudPress(
             FName(TEXT("hud.discard.confirm")),
             [this]() {
               if (HudBusyReason().IsSet()) return HudBusyReason();
               const int32 Need = CommandUi.PendingDiscard.Count;
               const int32 Have = CommandUi.DiscardSelection.Num();
               if (Have == Need) return FS09Reason();
               return FS09Reason::Make(TEXT("why.discard.count")).Arg(TEXT("need"), Need).Arg(TEXT("have"), Have);
             },
             [this]() {
               ConfirmDraft();
             },
             FMargin(14, 8), FLinearColor::White,
             SNew(STextBlock)
                  .Text(FText::FromString(FString::Printf(
                      TEXT("CONFIRM DISCARD %d/%d (Enter)"), Have, Need)))
                  .Font(FCoreStyle::GetDefaultFontStyle("Bold", 14)))];
  } else if (CommandUi.Mode == ES09CommandMode::AttackDraft && CommandUi.IsAttackAbilityPromptOpen()) {
    // DE-020 (SD-56; 02-ux-ui-spec §4.5, §4.6): the hero ability prompt - a deferred choice without a timer in
    // the pending widget. 1-9 picks the BOOST card, Enter attacks with it, N attacks without, Esc closes the draft.
    FString AttackerName = TEXT("-");
    FString TargetName = TEXT("-");
    for (const FS08BoardFighter& Entry : MatchState.Fighters) {
      if (Entry.Id == CommandUi.AttackAttackerId) AttackerName = Entry.Label;
      if (Entry.Id == CommandUi.AttackTargetId) TargetName = Entry.Label;
    }
    FString BoostName = TEXT("-");
    const TArray<FS09CardView> BoostCards = CommandUi.AttackAbilityBoostCards(EffectiveSnapshot());
    for (const FS09CardView& Card : BoostCards) {
      if (Card.InstanceId == CommandUi.AttackAbilityBoostCardId) {
        BoostName = FString::Printf(TEXT("%s (BOOST %d)"), *Card.Name, Card.BoostValue);
      }
    }
    AddMarker(S08GmMarkers::AttackMarker);
    AddHeader(TEXT("ABILITY - ") + FS09Reason::Make(TEXT("ms.ability.boost")).Arg(TEXT("fighterName"), AttackerName).Text(),
              FLinearColor(1.0f, 0.85f, 0.35f, 1.0f));
    AddLine(FString::Printf(TEXT("attack: %s -> %s   ability boost: %s"), *AttackerName, *TargetName, *BoostName));
    AddLine(FString::Printf(TEXT("no time limit - 1-9 picks one of %d boost card(s); Enter attacks; N attacks without; Esc closes"),
                            BoostCards.Num()));
    CommandBox->AddSlot().AutoHeight().Padding(0, 6, 0, 0)
        [SNew(SHorizontalBox) +
         SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 8, 0)
             [MakeHudPress(
                  FName(TEXT("hud.attack.confirm")),
                  [this]() { return HudBusyReason(); },
                  [this]() { ConfirmCombat(); },
                  FMargin(14, 8), FLinearColor::White,
                  SNew(STextBlock)
                      .Text(FText::FromString(CommandUi.AttackAbilityBoostCardId.IsEmpty()
                                                  ? FString(TEXT("ATTACK (Enter)"))
                                                  : S08WhyText::En(FName(TEXT("ms.btn.boost.attack"))).ToUpper()))
                      .Font(FCoreStyle::GetDefaultFontStyle("Bold", 14)))] +
         SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 8, 0)
             [MakeHudPress(
                  FName(TEXT("hud.attack.noboost")),
                  [this]() { return HudBusyReason(); },
                  [this]() { AttackWithoutAbilityBoostCommand(); },
                  FMargin(14, 8), FLinearColor::White,
                  SNew(STextBlock)
                      .Text(FText::FromString(S08WhyText::En(FName(TEXT("ms.btn.noboost"))).ToUpper()))
                      .Font(FCoreStyle::GetDefaultFontStyle("Regular", 14)))] +
         SHorizontalBox::Slot().AutoWidth()
             [MakeHudPress(
                  FName(TEXT("hud.attack.close")),
                  nullptr,
                  [this]() { CancelDraft(); },
                  FMargin(14, 8), FLinearColor::White,
                  SNew(STextBlock).Text(FText::FromString(TEXT("CLOSE DRAFT (Esc)")))
                       .Font(FCoreStyle::GetDefaultFontStyle("Regular", 14)))]];
  } else if (CommandUi.Mode == ES09CommandMode::AttackDraft) {
    auto FighterLabel = [this](const FString& Id) {
      for (const FS08BoardFighter& Entry : MatchState.Fighters) {
        if (Entry.Id == Id) return Entry.Label;
      }
      return FString(TEXT("-"));
    };
    AddMarker(S08GmMarkers::AttackMarker);
    bQuietLines = bUmPending;  // VS-4 (VS-3 item 3): only the buttons stay
    AddHeader(TEXT("ATTACK DRAFT - PICK ATTACKER, TARGET, CARD"),
              FLinearColor(1.0f, 0.6f, 0.2f, 1.0f));
    AddLine(FString::Printf(TEXT("attacker: %s   target: %s   card: %s"),
                            *FighterLabel(CommandUi.AttackAttackerId),
                            *FighterLabel(CommandUi.AttackTargetId),
                            CommandUi.AttackCardId.IsEmpty() ? TEXT("-") : TEXT("picked")));
    if (!CommandUi.AttackAttackerId.IsEmpty()) {
      // ENV-O6 / GAP-023: exactly the set SelectTarget/ConfirmAttack accept.
      const FS08BoardFighter* Attacker = FindFighter(CommandUi.AttackAttackerId);
      FString InRange;
      for (const FString& TargetId :
           FS09CommandUi::LegalAttackTargets(MatchState.BoardModel, MatchState.Fighters, CommandUi.AttackAttackerId)) {
        const FS08BoardFighter* Target = FindFighter(TargetId);
        if (!Attacker || !Target) continue;
        InRange += FString::Printf(
            TEXT("%s%s (%s)"), InRange.IsEmpty() ? TEXT("") : TEXT(", "), *Target->Label,
            FS09CommandUi::IsZoneOnlyTarget(MatchState.BoardModel, *Attacker, *Target) ? TEXT("same zone")
                                                                            : TEXT("adjacent"));
      }
      AddLine(FString::Printf(TEXT("targets in range: %s"), InRange.IsEmpty() ? TEXT("-") : *InRange));
    }
    AddLine(TEXT("click an own fighter with an enemy in range (melee: adjacent; ranged: adjacent or same zone), click the enemy, pick 1-9; the attack goes with the last pick; A/Esc closes"));
    if (!UmHudOwnsSlateBlock(TEXT("draft")))  // VS-5 E4: ACTIONS «Атака» / Esc close it, the attack goes by itself
    CommandBox->AddSlot().AutoHeight().Padding(0, 6, 0, 0)
        [SNew(SHorizontalBox) +
         SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 8, 0)
             [MakeHudPress(
                  FName(TEXT("hud.attack.confirm")),
                  [this]() { return HudBusyReason(); },
                  [this]() {
                    ConfirmCombat();
                  },
                  FMargin(14, 8), FLinearColor::White,
                  SNew(STextBlock).Text(FText::FromString(TEXT("ATTACK (Enter)")))
                       .Font(FCoreStyle::GetDefaultFontStyle("Bold", 14)))] +
         SHorizontalBox::Slot().AutoWidth()
             [MakeHudPress(
                  FName(TEXT("hud.attack.close")),
                  nullptr,
                  [this]() {
                    CancelDraft();
                  },
                  FMargin(14, 8), FLinearColor::White,
                  SNew(STextBlock).Text(FText::FromString(TEXT("CLOSE DRAFT (Esc)")))
                       .Font(FCoreStyle::GetDefaultFontStyle("Regular", 14)))]];
  } else if (CommandUi.Mode == ES09CommandMode::SchemeChoice) {
    // S09 UX: the explicit picker. The selected EXACT card is spelled out -
    // legibility requirement from the wrong-card-spend review.
    FString Selected = TEXT("-");
    if (Own && !CommandUi.SchemeCardId.IsEmpty()) {
      for (const FS09CardView& Card : Own->Cards) {
        if (Card.InstanceId == CommandUi.SchemeCardId) {
          Selected = FString::Printf(TEXT("%s [%s]"), *Card.Name,
                                     Card.BannerName.IsEmpty() ? TEXT("any") : *Card.BannerName);
        }
      }
      if (Selected == TEXT("-")) Selected = TEXT("(selection stale - pick again)");
    }
    AddMarker(S08GmMarkers::SchemeMarker);
    bQuietLines = UmHudOwnsSlateBlock(TEXT("scheme"));  // VS-5 E4: the UMG hand, ACTIONS «Схема» and STATUS say it
    AddHeader(TEXT("SCHEME CHOICE - PLAY ONE SCHEME CARD"),
              FLinearColor(0.72f, 0.35f, 1.0f, 1.0f));
    AddBigLine(FString::Printf(TEXT("selected: %s"), *Selected),
               FLinearColor(1.0f, 1.0f, 1.0f, 1.0f));
    AddLine(TEXT("click a scheme card or press 1-9; Enter plays THAT EXACT card; G or Esc cancels"));
    if (!bQuietLines)
    CommandBox->AddSlot().AutoHeight().Padding(0, 6, 0, 0)
        [SNew(SHorizontalBox) +
         SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 8, 0)
             [MakeHudPress(
                  FName(TEXT("hud.scheme.play")),
                  [this]() {
                    if (HudBusyReason().IsSet()) return HudBusyReason();
                    return CommandUi.SchemeCardId.IsEmpty() ? FS09Reason::Make(TEXT("why.scheme.none")) : FS09Reason();
                  },
                  [this]() {
                    ConfirmSchemeCommand();
                  },
                  FMargin(14, 8), FLinearColor::White,
                  SNew(STextBlock).Text(FText::FromString(TEXT("PLAY SELECTED SCHEME (Enter)")))
                       .Font(FCoreStyle::GetDefaultFontStyle("Bold", 14)))] +
         SHorizontalBox::Slot().AutoWidth()
             [MakeHudPress(
                  FName(TEXT("hud.scheme.cancel")),
                  nullptr,
                  [this]() {
                    PlaySchemeCommand(); // G semantics: close without sending
                  },
                  FMargin(14, 8), FLinearColor::White,
                  SNew(STextBlock).Text(FText::FromString(TEXT("CANCEL (G/Esc)")))
                       .Font(FCoreStyle::GetDefaultFontStyle("Regular", 14)))]];
  } else if (CommandUi.Mode == ES09CommandMode::CombatDefense && !UmCombatOwnsDefenseWindow()) {  // VS-3 HB-30
    const double Left = CommandUi.Combat.bHasTimeoutAt
                            ? CommandUi.Combat.SecondsUntilDeadline() : -1.0;
    AddMarker(S08GmMarkers::DefenseMarker);
    AddHeader(TEXT("YOU ARE ATTACKED - DEFENSE WINDOW"),
              FLinearColor(1.0f, 0.4f, 0.4f, 1.0f));
    AddBigLine(FString::Printf(TEXT("server deadline: %s"),
                               Left > 0.0 ? *FString::Printf(TEXT("%.0fs left"), Left)
                                          : TEXT("EXPIRED - the server resolves")),
               FLinearColor(1.0f, 1.0f, 1.0f, 1.0f));
    // Own committed view only: never the attacker's card/value pre-reveal.
    // DE-018 (SD-04): the slot in its three states - shield (nothing chosen) / card back (chosen).
    const ES09DefenseSlot Slot =
        S09DefenseSlotState(Hud.Phase, true, !CommandUi.DefenseCardId.IsEmpty(), false);
    AddLine(FString::Printf(TEXT("defense slot: %s"), Slot == ES09DefenseSlot::CardBack
                                                          ? TEXT("[card back] defense card chosen")
                                                          : TEXT("[shield] no card chosen")));
    if (Flow.IsValid() && !CommandUi.HasLegalDefenseCard(Flow->GetAppliedSnapshot(), MatchState.Fighters)) {
      AddBigLine(FS09Reason::Make(TEXT("why.defense.none")).Text(), FLinearColor(1.0f, 0.55f, 0.35f, 1.0f));
    }
    AddLine(TEXT("1-9 picks a defense card; Enter defends; N = NO DEFENSE"));
    TWeakObjectPtr<AS08FlowGameMode> WeakSelfDef(this);
    CommandBox->AddSlot().AutoHeight().Padding(0, 6, 0, 0)
        [SNew(SHorizontalBox) +
         SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 8, 0)
             [MakeHudPress(
                  FName(TEXT("hud.defense.play")),
                  [WeakSelfDef]() {
                    // AUD-P0-23: server is authoritative for defense deadline; never lock out by local clock.
                    const AS08FlowGameMode* Self = WeakSelfDef.Get();
                    return Self ? Self->HudBusyReason() : FS09Reason();
                  },
                  [WeakSelfDef]() {
                    if (AS08FlowGameMode* Self = WeakSelfDef.Get()) Self->ConfirmCombat();
                  },
                  FMargin(14, 8), FLinearColor::White,
                  SNew(STextBlock).Text(FText::FromString(TEXT("PLAY DEFENSE (Enter)")))
                       .Font(FCoreStyle::GetDefaultFontStyle("Bold", 14)))] +
         SHorizontalBox::Slot().AutoWidth()
             [MakeHudPress(
                  FName(TEXT("hud.defense.none")),
                  [WeakSelfDef]() {
                    const AS08FlowGameMode* Self = WeakSelfDef.Get();
                    return Self ? Self->HudBusyReason() : FS09Reason();
                  },
                  [WeakSelfDef]() {
                    if (AS08FlowGameMode* Self = WeakSelfDef.Get()) Self->NoDefenseCommand();
                  },
                  FMargin(14, 8), FLinearColor::White,
                  SNew(STextBlock).Text(FText::FromString(TEXT("NO DEFENSE (N)")))
                       .Font(FCoreStyle::GetDefaultFontStyle("Bold", 14)))]];
  } else if (CommandUi.Mode == ES09CommandMode::CombatResolve) {
    const double Left = CommandUi.Combat.bHasTimeoutAt
                            ? CommandUi.Combat.SecondsUntilDeadline() : -1.0;
    AddMarker(S08GmMarkers::ResolveMarker);
    bQuietLines = bUmPending;  // VS-4 (VS-3 item 3): the window covered the own combat card in class S - only R stays
    AddHeader(TEXT("COMBAT RESOLVE WINDOW"), FLinearColor(0.4f, 1.0f, 0.4f, 1.0f));
    AddBigLine(FString::Printf(TEXT("server deadline: %s"),
                               Left > 0.0 ? *FString::Printf(TEXT("%.0fs left"), Left)
                                          : TEXT("EXPIRED - the server resolves")),
               FLinearColor(1.0f, 1.0f, 1.0f, 1.0f));
    // Reveal state: bRevealed is derived from THIS body's visible fields.
    // Rendering is strictly flag-driven (privacy contract, S08Contracts):
    // pre-reveal the server strips the opponent's card id AND value from
    // this body, so only the OWN committed card can ever render; post-reveal
    // both committed identities + printed values are public.
    {
      const FS08CombatInfo& Combat = CommandUi.Combat;
      const FString AttackLine = FString::Printf(
          TEXT("attack: %s  A%d%s"),
          *CommittedCardLabel(Combat.AttackerCardId),
          Combat.AttackValue,
          Combat.bHasBoostValue
              ? *FString::Printf(TEXT(" + boost %d"), Combat.BoostValue)
              : TEXT(""));
      const FString DefenseLine =
          Combat.bHasDefenderCard
              ? FString::Printf(TEXT("defense: %s  D%d"),
                                *CommittedCardLabel(Combat.DefenderCardId),
                                Combat.DefenseValue)
              // DE-018 (SD-04): COMBAT_RESOLVE exists only after playDefense - for the attacker the defense card
              // is committed face down (the "no defense" resolve closes the combat straight from COMBAT).
              : Hud.Phase == TEXT("COMBAT_RESOLVE")
                    ? FString(TEXT("defense: [card back] committed face down"))
                    : FString(TEXT("defense: [shield] the defender has not responded yet"));
      if (Combat.bRevealed) {
        AddMarker(S08GmMarkers::RevealText); // pixel-exact #7CFC00 block: the reveal gate
        AddBigLine(TEXT("REVEALED - both committed cards:"), S08GmMarkers::RevealText);
        AddBigLine(AttackLine, S08GmMarkers::RevealText);
        AddBigLine(DefenseLine, S08GmMarkers::RevealText);
        // Values are public after the reveal - trace once per combat so the
        // published log proves the panel rendered them (rate-limited: the
        // combat panels re-render on the 0.25s deadline tick).
        const FString TraceKey = FString::Printf(
            TEXT("%s:%d"), *Combat.TargetFighterId, Flow->GetAppliedSnapshot().SequenceNumber);
        if (TraceKey != S09RevealTraceKey) {
          S09RevealTraceKey = TraceKey;
          FS08Trace::Write(FString::Printf(
              TEXT("RESOLVE panel revealed: A%d%s vs %s"),
              Combat.AttackValue,
              Combat.bHasBoostValue ? *FString::Printf(TEXT("+B%d"), Combat.BoostValue) : TEXT(""),
              Combat.bHasDefenderCard ? *FString::Printf(TEXT("D%d"), Combat.DefenseValue)
                                      : TEXT("no-defense")));
        }
      } else {
        if (Combat.bHasAttackerCard) {
          AddLine(FString::Printf(TEXT("your attack committed: %s (A%d%s)"),
                                  *CommittedCardLabel(Combat.AttackerCardId),
                                  Combat.AttackValue,
                                  Combat.bHasBoostValue
                                      ? *FString::Printf(TEXT(" + boost %d"), Combat.BoostValue)
                                      : TEXT("")));
        } else if (Combat.bHasDefenderCard) {
          AddLine(FString::Printf(TEXT("your defense committed: %s (D%d)"),
                                  *CommittedCardLabel(Combat.DefenderCardId),
                                  Combat.DefenseValue));
        }
        AddLine(TEXT("the opponent's committed card (if any) stays hidden until the reveal"));
      }
    }
    // A non-empty pending queue blocks resolve on BOTH seats (server gate:
    // 'Resolve the pending choice first') - mirror that in the button state
    // instead of rendering an enabled control that only toasts a rejection.
    const bool bPendingBlocksResolve = CommandUi.PendingQueue.Num() > 0;
    if (bPendingBlocksResolve) {
      AddMarker(S08GmMarkers::ResolveBlockedMarker); // pixel-exact #FF40B0: the block gate
      AddBigLine(FString::Printf(
                      TEXT("RESOLVE blocked - a pending choice (%s) must be answered first"),
                      *CommandUi.PendingQueue[0].Type),
                  S08GmMarkers::ResolveBlockedMarker);
      // Trace once per blocking head (the panels re-render every 0.25s tick):
      // the published log proves the non-owning seat rendered the block.
      const FString BlockedTraceKey =
          FString::Printf(TEXT("blk:%s"), *CommandUi.PendingQueue[0].Id);
      if (BlockedTraceKey != S09ResolveBlockedTraceKey) {
        S09ResolveBlockedTraceKey = BlockedTraceKey;
        FS08Trace::Write(FString::Printf(
            TEXT("RESOLVE panel blocked by pending (type=%s id=%s)"),
            *CommandUi.PendingQueue[0].Type, *CommandUi.PendingQueue[0].Id));
      }
    } else {
      AddLine(TEXT("R resolves the combat (any participant); the attacker cannot close the defense window"));
    }
    if (!UmHudOwnsSlateBlock(TEXT("resolve")))  // VS-5 E4: the own combat edge's «Завершить бой» (R / Enter)
    CommandBox->AddSlot().AutoHeight().Padding(0, 6, 0, 0)
        [MakeHudPress(
             FName(TEXT("hud.combat.resolve")),
             [this]() {
               if (HudBusyReason().IsSet()) return HudBusyReason();
               return CommandUi.PendingQueue.Num() > 0 ? FS09Reason::Make(TEXT("why.wait.opponent.choice"))
                                                       : FS09Reason();
             },
             [this]() {
               ResolveCombatCommand();
             },
             FMargin(14, 8), FLinearColor::White,
             SNew(STextBlock).Text(FText::FromString(TEXT("RESOLVE COMBAT (R)")))
                  .Font(FCoreStyle::GetDefaultFontStyle("Bold", 14)))];
  } else if (CommandUi.Mode == ES09CommandMode::PendingChoice && MatchPresentation->CombatStage.IsActive()) {
    // DE-018 (07 S11c, CUE-014): an AFTER COMBAT choice opens when the combat staging ends (<= ~4 s, skippable).
    AddMarker(S08GmMarkers::PendingMarker);
    if (UmHudBlockOnSlate(TEXT("status"))) AddHeader(TEXT("AFTER COMBAT"), FLinearColor(0.75f, 0.8f, 1.0f, 1.0f));  // VS-2 HB-15
    AddLine(FString::Printf(TEXT("next: %s - opens when the combat ends (click / Space / Enter skips)"),
                            *CommandUi.PendingChoice.Type));
  } else if (CommandUi.Mode == ES09CommandMode::PendingChoice && PendingPresenter.IsOpen() &&
             (PendingPresenter.bCollapsed || PendingPresenter.Present == ES09PendingPresent::Toast)) {
    // DE-020 (02-ux-ui-spec §4.6 п. 1, п. 6; SD-19, SD-28): the collapsed plate (the board stays visible, a click
    // or C expands, the choice is NOT cancelled) and the toast of a repeating optional trigger (one row instead
    // of the modal: Enter uses it with last time's answer pre-selected, X skips, C shows the full choice).
    const FS08PendingEffect& Pending = CommandUi.PendingChoice;
    const FString Choice = Pending.Text.IsEmpty() ? Pending.Type : Pending.Text.Left(80);
    AddMarker(S08GmMarkers::PendingMarker);
    if (PendingPresenter.bCollapsed) {
      CommandBox->AddSlot().AutoHeight().Padding(0, 2)
          [MakeHudPress(
               FName(TEXT("hud.pending.expand")),
               nullptr,
               [this]() { TogglePendingCollapseCommand(); },
               FMargin(12, 6), FLinearColor(1.0f, 0.85f, 0.4f, 1.0f),
               SNew(STextBlock)
                   .Text(FText::FromString(FS09Reason::Make(TEXT("ms.pending.collapsed")).Arg(TEXT("choice"), Pending.Type).Text() +
                                           TEXT("   ") + S08WhyText::En(FName(TEXT("ms.btn.expand"))).ToUpper()))
                   .Font(FCoreStyle::GetDefaultFontStyle("Bold", 13)))];
    } else {
      AddBigLine(FS09Reason::Make(TEXT("ms.pending.again")).Arg(TEXT("choice"), Choice).Text(),
                 FLinearColor(1.0f, 1.0f, 0.55f, 1.0f));
      if (const FS09PendingVariant* Last = PendingPresenter.Remembered()) {
        AddLine(FS09Reason::Make(TEXT("ms.pending.remembered")).Arg(TEXT("choice"), Last->Describe()).Text());
      }
      CommandBox->AddSlot().AutoHeight().Padding(0, 4, 0, 0)
          [SNew(SHorizontalBox) +
           SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 8, 0)
               [MakeHudPress(
                    FName(TEXT("hud.pending.confirm")),
                    [this]() { return HudBusyReason(); },
                    [this]() { ConfirmCombat(); },
                    FMargin(12, 6), FLinearColor::White,
                    SNew(STextBlock).Text(FText::FromString(TEXT("CONFIRM (Enter)")))
                        .Font(FCoreStyle::GetDefaultFontStyle("Bold", 13)))] +
           SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 8, 0)
               [MakeHudPress(
                    FName(TEXT("hud.pending.decline")),
                    [this]() {
                      if (HudBusyReason().IsSet()) return HudBusyReason();
                      return CommandUi.PendingChoice.bOptional ? FS09Reason()
                                                               : FS09Reason::Make(TEXT("why.choice.required"));
                    },
                    [this]() { DeclinePendingChoiceCommand(); },
                    FMargin(12, 6), FLinearColor::White,
                    SNew(STextBlock).Text(FText::FromString(TEXT("DECLINE (X)")))
                        .Font(FCoreStyle::GetDefaultFontStyle("Regular", 13)))] +
           SHorizontalBox::Slot().AutoWidth()
               [MakeHudPress(
                    FName(TEXT("hud.pending.expand")),
                    nullptr,
                    [this]() { TogglePendingCollapseCommand(); },
                    FMargin(12, 6), FLinearColor::White,
                    SNew(STextBlock).Text(FText::FromString(S08WhyText::En(FName(TEXT("ms.btn.expand"))).ToUpper()))
                        .Font(FCoreStyle::GetDefaultFontStyle("Regular", 13)))]];
    }
  } else if (CommandUi.Mode == ES09CommandMode::PendingChoice) {
    // GD-035: the server waits on THIS viewer's queue head. A MANDATORY
    // choice renders louder (red header) than any normal HUD/inspector line.
    const FS08PendingEffect& Pending = CommandUi.PendingChoice;
    // DE-020 (SD-19): a mandatory choice that comes back every turn is compact - no text / queue lines, last
    // time's answer pre-selected (FeedPendingPresentation) and named.
    const bool bCompact = PendingPresenter.IsOpen() && PendingPresenter.Present == ES09PendingPresent::Compact;
    AddMarker(S08GmMarkers::PendingMarker);
    AddHeader(FString::Printf(TEXT("PENDING CHOICE - %s  [%s]"), *Pending.Type,
                              Pending.bOptional ? TEXT("optional - X declines")
                              : bCompact        ? TEXT("MANDATORY - every turn")
                                                : TEXT("MANDATORY")),
              Pending.bOptional ? FLinearColor(1.0f, 1.0f, 0.4f, 1.0f)
                                : FLinearColor(1.0f, 0.35f, 0.35f, 1.0f));
    if (bCompact) {
      if (const FS09PendingVariant* Last = PendingPresenter.Remembered()) {
        AddLine(FS09Reason::Make(TEXT("ms.pending.remembered")).Arg(TEXT("choice"), Last->Describe()).Text() +
                TEXT(" - Enter repeats"));
      }
    } else {
      if (!Pending.Text.IsEmpty()) AddLine(Pending.Text);
      if (CommandUi.PendingQueue.Num() > 1) {
        AddLine(FString::Printf(TEXT("queue: %d choices (this one first)"),
                                CommandUi.PendingQueue.Num()));
      }
    }
    // DE-020 (MS-R-77; 03 §7 п. 4): "object -> target (up to N)", also in the opponent's turn.
    if (Flow.IsValid()) {
      const FS08Snapshot& StepSnap = EffectiveSnapshot();
      const FS09PendingStep Step = S09DescribePendingStep(CommandUi, StepSnap, MatchState.BoardModel, MatchState.Fighters);
      if (Step.bValid) {
        if (Step.bOpponentTurn) {
          AddBigLine(S08WhyText::En(FName(TEXT("ms.pending.opp.turn"))), FLinearColor(1.0f, 0.7f, 0.4f, 1.0f));
        }
        AddBigLine(FString::Printf(TEXT("step %d/%d: %s"), Step.Step, Step.Steps, *Step.Prompt.Text()),
                   FLinearColor(0.8f, 0.88f, 1.0f, 1.0f));
        const FString StepKey = FString::Printf(TEXT("%s:%d"), *Pending.Id, Step.Step);
        if (StepKey != PendingStepTraceKey) {
          PendingStepTraceKey = StepKey;
          FS08Trace::Write(FString::Printf(TEXT("MS-PENDING step=%s %d/%d n=%d turn=%s id=%s"), Step.StepName(),
                                           Step.Step, Step.Steps, Step.N, Step.bOpponentTurn ? TEXT("opponent") : TEXT("own"),
                                           *Pending.Id));
        }
      }
      // D-DE-11 (SD-10, SD-16): no silent wait - nothing to pick is named (MOVE / PLACE: ms.place.no.space below).
      if (Pending.Type != TEXT("MOVE") && Pending.Type != TEXT("PLACE") &&
          S09PendingHasNoTargets(CommandUi, StepSnap, MatchState.BoardModel, MatchState.Fighters)) {
        AddBigLine(FS09Reason::Make(TEXT("why.effect.no.targets")).Text() + TEXT(" - waiting for the server"),
                   FLinearColor(1.0f, 0.55f, 0.35f, 1.0f));
      }
    }
    // Post-reveal pause (e.g. the owner's BOOST_CHOICE): the committed
    // identities/values are already PUBLIC (both seats render them in the
    // resolve window) - mirror them here so the choosing seat sees the combat
    // it is deciding about. Pre-reveal NOTHING renders: the flag-driven
    // privacy contract strips the opponent data before it can reach this UI.
    if (CommandUi.Combat.bRevealed) {
      const FS08CombatInfo& Combat = CommandUi.Combat;
      AddMarker(S08GmMarkers::RevealLineMarker); // pixel-exact #8040FF: the owner line gate
      AddBigLine(
          FString::Printf(
              TEXT("REVEALED combat: attack %s A%d%s vs %s"),
              *CommittedCardLabel(Combat.AttackerCardId), Combat.AttackValue,
              Combat.bHasBoostValue
                  ? *FString::Printf(TEXT("+B%d"), Combat.BoostValue) : TEXT(""),
              Combat.bHasDefenderCard
                  ? *FString::Printf(TEXT("defense %s D%d"),
                                     *CommittedCardLabel(Combat.DefenderCardId),
                                     Combat.DefenseValue)
                  : TEXT("no defense")),
          S08GmMarkers::RevealLineMarker);
      // Trace once per combat: proves the owner pending panel rendered the
      // already-public values (rate-limited against the 0.25s deadline tick).
      const FString PendingRevealKey = FString::Printf(
          TEXT("pnd:%s:%d"), *Combat.TargetFighterId,
          Flow->GetAppliedSnapshot().SequenceNumber);
      if (PendingRevealKey != S09PendingRevealTraceKey) {
        S09PendingRevealTraceKey = PendingRevealKey;
        FS08Trace::Write(FString::Printf(
            TEXT("PENDING panel revealed: attack A%d%s vs %s"),
            Combat.AttackValue,
            Combat.bHasBoostValue
                ? *FString::Printf(TEXT("+B%d"), Combat.BoostValue) : TEXT(""),
            Combat.bHasDefenderCard
                ? *FString::Printf(TEXT("D%d"), Combat.DefenseValue)
                : TEXT("no-defense")));
      }
    }
    const FString& PendingType = Pending.Type;
    if (PendingType == TEXT("MOVE") || PendingType == TEXT("PLACE")) {
      // MS-T-12 (MS-S-12, MS-R-25): whose choice it is (always the viewer's
      // here) and whose fighter moves (MS-E-59), the allowance (`value`
      // absent -> 1, 0 -> 0: MS-E-57 / MS-E-76), "Stay in place" / "Decline"
      // and the no-space case (MS-E-61) - the same data the plates show.
      const FS09PendingMovePrompt Prompt = CommandUi.DescribePendingMovePlace(MatchState.BoardModel, MatchState.Fighters);
      AddBigLine(TEXT("YOUR CHOICE: ") + Prompt.Prompt.Text(), FLinearColor(0.8f, 0.88f, 1.0f, 1.0f));
      const bool bStayTarget = CommandUi.bPendingCellSet && !Prompt.bPlace && [&]() {
        for (const FS08BoardFighter& Entry : MatchState.Fighters) {
          if (Entry.Id == Prompt.FighterId) return Entry.X == CommandUi.PendingCellX && Entry.Y == CommandUi.PendingCellY;
        }
        return false;
      }();
      AddLine(FString::Printf(TEXT("fighter: %s   %s: %s"), Prompt.FighterLabel.IsEmpty() ? TEXT("-") : *Prompt.FighterLabel,
                              Prompt.bPlace ? TEXT("space") : TEXT("destination"),
                              bStayTarget                  ? TEXT("stays in place")
                              : CommandUi.bPendingCellSet ? *MatchState.BoardModel.CellLabel(CommandUi.PendingCellX, CommandUi.PendingCellY)
                                                          : TEXT("-")));
      if (Prompt.bNoSpace) {
        AddLine(S08WhyText::En(FName(TEXT("ms.place.no.space"))));
      } else if (Prompt.FighterId.IsEmpty()) {
        AddLine(TEXT("click one of the effect's fighters (step 1 above)"));
      } else if (!Prompt.bPlace && Prompt.Allowance == 0) {
        AddLine(TEXT("no steps allowed - Stay in place confirms"));
      } else if (!Prompt.bPlace) {
        AddLine(FString::Printf(TEXT("click a highlighted space (%d legal, up to %d step(s)) or Stay in place; Enter confirms"),
                                Prompt.Targets, Prompt.Allowance));
      } else {
        AddLine(FString::Printf(TEXT("%s - click a highlighted space (%d legal); Enter confirms"),
                                Pending.bRestoreFullHealth ? TEXT("the defeated fighter returns at full health")
                                                           : TEXT("place ignores the movement rules"),
                                Prompt.Targets));
        if (!Pending.ZoneFighterName.IsEmpty()) {
          AddLine(FString::Printf(TEXT("restricted to %s's zone (highlighted spaces)"),
                                  *Pending.ZoneFighterName));
        }
      }
    } else if (PendingType == TEXT("CHOOSE_SPACE")) {
      AddLine(FString::Printf(TEXT("stage %d - %s   cell: %s"), Pending.Stage,
                              Pending.Stage == 2 ? TEXT("adjacent to the first pick")
                                                 : TEXT("inside the zone"),
                              CommandUi.bPendingCellSet
                                  ? *MatchState.BoardModel.CellLabel(CommandUi.PendingCellX, CommandUi.PendingCellY)
                                  : TEXT("-")));
      if (Pending.Stage == 2 && Pending.bHasAnchor) {
        AddLine(FString::Printf(TEXT("anchor: %s - highlighted spaces are the legal picks"),
                                *MatchState.BoardModel.CellLabel(Pending.AnchorX, Pending.AnchorY)));
      } else if (!Pending.ZoneFighterName.IsEmpty()) {
        AddLine(FString::Printf(TEXT("pick any highlighted space in %s's zone"), *Pending.ZoneFighterName));
      }
      if (Pending.bHasDamage) {
        AddLine(FString::Printf(TEXT("then %d damage to every enemy on both cells"), Pending.Damage));
      }
    } else if (PendingType == TEXT("TARGET_FIGHTER")) {
      FString FighterLabel;
      for (const FS08BoardFighter& Entry : MatchState.Fighters) {
        if (Entry.Id == CommandUi.PendingFighterId) FighterLabel = Entry.Label;
      }
      AddLine(FString::Printf(TEXT("target: %s%s"), *FighterLabel,
                              Pending.bHasDamage
                                  ? *FString::Printf(TEXT("  (%d damage)"), Pending.Damage)
                                  : TEXT("")));
      AddLine(TEXT("click a highlighted fighter; Enter confirms"));
    } else if (PendingType == TEXT("CHOOSE_ONE")) {
      AddLine(FString::Printf(TEXT("choose %d option(s) - keys 1-%d or click"),
                              Pending.ChooseCount, Pending.Options.Num()));
      for (int32 OptionIdx = 0; OptionIdx < Pending.Options.Num(); OptionIdx++) {
        const int32 StableIndex = Pending.Options[OptionIdx].Index;
        CommandBox->AddSlot().AutoHeight().Padding(6, 2)
            [MakeHudPress(
                 FName(*FString::Printf(TEXT("pending.option.%d"), OptionIdx)),
                 nullptr,
                 [this, OptionIdx]() {
                   FString Reason;
                   if (CommandUi.SelectPendingOption(OptionIdx, Reason)) {
                     Toast = TEXT("option selected - Enter confirms");
                   } else {
                     Toast = TEXT("option rejected: ") + Reason;
                   }
                   ToastUntil = Elapsed + 3.0f;
                   RefreshHud();
                 },
                 FMargin(10, 6), FLinearColor(
                     CommandUi.PendingOptionIndex == OptionIdx ? 0.45f : 0.22f,
                     CommandUi.PendingOptionIndex == OptionIdx ? 0.45f : 0.22f,
                     CommandUi.PendingOptionIndex == OptionIdx ? 0.45f : 0.22f, 1.0f),
                 SNew(STextBlock)
                      .Text(FText::FromString(FString::Printf(
                          TEXT("%d. %s%s"), OptionIdx + 1,
                          *UmHudPending::ChoiceLabel(Pending, Pending.Options[OptionIdx], UmCardMedia::PreferredLang() != TEXT("en")),
                          CommandUi.PendingOptionIndex == OptionIdx ? TEXT("  [SELECTED]")
                                                                    : TEXT(""))))
                      .Font(FCoreStyle::GetDefaultFontStyle("Regular", 14)))];
        (void)StableIndex;
      }
    } else if (PendingType == TEXT("DISCARD_CARDS")) {
      // DE-024 (SD-43 п. 3): the same pick lines and hand highlight as the end-of-turn discard to the limit
      const FS09DiscardPick Pick = FS09DiscardPick::From(CommandUi);
      AddBigLine(Pick.PickLine(), FLinearColor(1.0f, 1.0f, 1.0f, 1.0f));
      AddLine(TEXT("click the lit cards or press 1-9 to toggle [PICK]; Enter confirms"));
    } else if (PendingType == TEXT("BOOST_CHOICE")) {
      AddLine(FString::Printf(TEXT("boost with exactly 1 hand card (%d chosen) - 1-9 toggles"),
                              CommandUi.PendingCardIds.Num()));
    } else if (Pending.IsRevealedCardChoice()) {
      TArray<FS09CardView> Revealed;
      if (CommandUi.PendingRevealedCards(Revealed)) {
        const bool bOrder = Pending.Mode == TEXT("ORDER");
        const int32 Need = bOrder ? Revealed.Num()
                                  : (Pending.bHasValue ? Pending.Value : 2);
        AddLine(Need == 0 ? TEXT("review the cards and confirm") : bOrder
            ? FString::Printf(
                  TEXT("return order: click ALL %d revealed (pick sequence = top to bottom)"), Need)
            : FString::Printf(
                  TEXT("choose exactly %d of the revealed cards"), Need));
        for (const FS09CardView& Card : Revealed) {
          const int32 PickIndex = CommandUi.PendingCardIds.IndexOfByKey(Card.InstanceId);
          CommandBox->AddSlot().AutoHeight().Padding(6, 2)
              [MakeHudPress(
                   FName(*(TEXT("pending.reveal.") + Card.InstanceId)),
                   nullptr,
                   [this, InstanceId = Card.InstanceId]() {
                     FString Reason;
                     if (CommandUi.TogglePendingCard(InstanceId, EffectiveSnapshot(), Reason)) {
                       Toast = TEXT("revealed pick toggled");
                     } else {
                       Toast = TEXT("pick rejected: ") + Reason;
                     }
                     ToastUntil = Elapsed + 3.0f;
                     RefreshHud();
                   },
                   FMargin(10, 6), FLinearColor(
                       PickIndex >= 0 ? 0.45f : 0.22f, PickIndex >= 0 ? 0.45f : 0.22f,
                       PickIndex >= 0 ? 0.45f : 0.22f, 1.0f),
                   SNew(STextBlock)
                        .Text(FText::FromString(FString::Printf(
                            TEXT("%s%s"), *Card.Name,
                            PickIndex >= 0 ? *FString::Printf(TEXT("  [#%d]"), PickIndex + 1)
                                           : TEXT(""))))
                        .Font(FCoreStyle::GetDefaultFontStyle("Regular", 14)))];
        }
      } else {
        AddLine(TEXT("revealed cards are hidden from this seat"));
      }
    }
    CommandBox->AddSlot().AutoHeight().Padding(0, 6, 0, 0)
        [SNew(SHorizontalBox) +
         SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 8, 0)
             [MakeHudPress(
                  FName(TEXT("hud.pending.confirm")),
                  [this]() { return HudBusyReason(); },
                  [this]() {
                    ConfirmCombat();
                  },
                  FMargin(14, 8), FLinearColor::White,
                  SNew(STextBlock).Text(FText::FromString(TEXT("CONFIRM (Enter)")))
                       .Font(FCoreStyle::GetDefaultFontStyle("Bold", 14)))] +
         SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 8, 0)
             [CommandUi.DescribePendingMovePlace(MatchState.BoardModel, MatchState.Fighters).bCanStay
                  // MS-T-12 (ms.btn.stay, MS-E-58 / MS-E-76): the zero-step resolve in one press - shown once a
                  // MOVE fighter is picked (the only legal one is picked by the snapshot), so it never refuses
                  // with anything but the HUD's own why.* (DE-014)
                  ? MakeHudPress(
                        FName(TEXT("hud.pending.stay")),
                        [this]() { return HudBusyReason(); },
                        [this]() { StayPendingInPlaceCommand(); },
                        FMargin(14, 8), FLinearColor::White,
                        SNew(STextBlock)
                            .Text(FText::FromString(S08WhyText::En(FName(TEXT("ms.btn.stay"))).ToUpper()))
                            .Font(FCoreStyle::GetDefaultFontStyle("Regular", 14)))
                  : SNullWidget::NullWidget] +
         SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 8, 0)
             [MakeHudPress(
                  FName(TEXT("hud.pending.decline")),
                  [this]() {
                    if (HudBusyReason().IsSet()) return HudBusyReason();
                    return CommandUi.PendingChoice.bOptional ? FS09Reason()
                                                             : FS09Reason::Make(TEXT("why.choice.required"));
                  },
                  [this]() {
                    DeclinePendingChoiceCommand();
                  },
                  FMargin(14, 8), FLinearColor::White,
                  SNew(STextBlock).Text(FText::FromString(TEXT("DECLINE (X)")))
                       .Font(FCoreStyle::GetDefaultFontStyle("Regular", 14)))] +
         SHorizontalBox::Slot().AutoWidth()
             // DE-020 (02-ux-ui-spec §4.6 п. 1, SD-28): collapse to a plate - the board stays visible, the choice
             // stays open (C / the plate expands it again).
             [MakeHudPress(
                  FName(TEXT("hud.pending.collapse")),
                  nullptr,
                  [this]() { TogglePendingCollapseCommand(); },
                  FMargin(14, 8), FLinearColor::White,
                  SNew(STextBlock).Text(FText::FromString(S08WhyText::En(FName(TEXT("ms.btn.collapse"))).ToUpper()))
                       .Font(FCoreStyle::GetDefaultFontStyle("Regular", 14)))]];
  } else if (CommandUi.bHasPendingChoice) {
    // GD-035: the head belongs to the OPPONENT - their choice, never ours.
    AddHeader(FString::Printf(TEXT("WAITING - opponent's choice (%s)"),
                              *CommandUi.PendingChoice.Type),
              FLinearColor(1.0f, 0.7f, 0.4f, 1.0f));
    if (CommandUi.PendingChoice.IsRevealedCardChoice() &&
        CommandUi.PendingChoice.bHasRevealedCount) {
      AddLine(FString::Printf(TEXT("%d card(s) revealed to them (faces hidden)"),
                              CommandUi.PendingChoice.RevealedCount));
    }
    AddLine(TEXT("the server blocks further actions until the queue drains"));
  } else if (Hud.bViewerTurn) {
    if (UmHudBlockOnSlate(TEXT("status"))) {  // VS-2 ВР-VS2-74: the UMG STATUS and PANEL-LOC say it (as HB-15)
      AddHeader(TEXT("YOUR TURN"), FLinearColor(0.7f, 1.0f, 0.7f, 1.0f));
      AddLine(FString::Printf(TEXT("actions left: %d   phase: %s"), FMath::Max(0, Hud.ActionsRemaining), *Hud.Phase));
      AddLine(TEXT("M begin maneuver  |  A attack draft  |  G scheme picker  |  E end turn"));
    }
    // VS-4 HB-43: the UMG ACTIONS cells replace these; the Slate pair only on -S08SlateHud=actions or the gate layer
    if (!UmActionsOnUmg() || S08ArtLook::S08Markers())
    CommandBox->AddSlot().AutoHeight().Padding(0, 6, 0, 0)
        [SNew(SHorizontalBox) +
         SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 8, 0)
             [MakeHudPress(
                  FName(TEXT("hud.begin.maneuver")),
                  [this]() {
                    if (HudBusyReason().IsSet()) return HudBusyReason();
                    return Hud.ActionsRemaining > 0 ? FS09Reason() : FS09Reason::Make(TEXT("why.no.actions"));
                  },
                  [this]() {
                    BeginManeuverCommand();
                  },
                  FMargin(14, 8), FLinearColor::White,
                  SNew(STextBlock).Text(FText::FromString(TEXT("BEGIN MANEUVER (M)")))
                       .Font(FCoreStyle::GetDefaultFontStyle("Bold", 14)))] +
         SHorizontalBox::Slot().AutoWidth()
             [MakeHudPress(
                  FName(TEXT("hud.end.turn")),
                  [this]() {
                    // DE-015: the same answer as the E key (EndTurnCommand).
                    if (HudBusyReason().IsSet()) return HudBusyReason();
                    return CommandUi.EndTurnReason(EffectiveSnapshot());
                  },
                  [this]() {
                    EndTurnCommand();
                  },
                  FMargin(14, 8), FLinearColor::White,
                  SNew(STextBlock).Text(FText::FromString(TEXT("END TURN (E)")))
                       .Font(FCoreStyle::GetDefaultFontStyle("Regular", 14)))]];
  } else {
    if (UmHudBlockOnSlate(TEXT("status"))) AddHeader(TEXT("OPPONENT'S TURN"), FLinearColor(1.0f, 0.8f, 0.6f, 1.0f));  // VS-2 HB-15
    // VS-4 review (HB-49 Slate remnant): the UMG PANEL-OPP says «ИИ ДУМАЕТ» - the English line only on the Slate
    // panels (-S08SlateHud[=panels]) or the gate layer (-S09Markers)
    if (Flow.IsValid() && Flow->IsBotActing() && (UmHudBlockOnSlate(TEXT("panels")) || S08ArtLook::S08Markers())) {
      // S10/GD-039: the waiting indicator follows the AUTHORITATIVE turn
      // owner (applied snapshot), never a fixed timer.
      AddLine(TEXT("VS_AI: the server bot is acting - waiting for its move"));
    }
    if (S08ArtLook::S08Markers()) {  // HB-02: the seq= line only with -S09Markers
      AddLine(FString::Printf(TEXT("seq=%d - waiting for the authoritative stream"), Hud.SequenceNumber));
    }
  }

  // UIBUG-010 / UIBUG-018: Heorot portable door controls stacked vertically & right-aligned so multiple
  // adjacent doorways never overflow past the right screen edge.
  const TArray<FHeorotDoorOption> DoorOpts = AvailableHeorotDoorActions();
  if (DoorOpts.Num() > 0) {
    TSharedRef<SVerticalBox> DoorCol = SNew(SVerticalBox);
    for (int32 I = 0; I < DoorOpts.Num(); ++I) {
      const FHeorotDoorOption Opt = DoorOpts[I];
      DoorCol->AddSlot().AutoHeight().HAlign(HAlign_Right).Padding(0, I > 0 ? 4 : 0, 0, 0)
          [MakeHudPress(
               FName(*FString::Printf(TEXT("hud.door.%s"), *Opt.DoorwayId)),
               [this]() { return HudBusyReason(); },
               [this, Opt]() { ToggleHeorotDoorCommand(Opt); },
               FMargin(12, 6), FLinearColor::White,
               SNew(STextBlock).Text(FText::FromString(Opt.Label))
                    .Font(UUmHudTheme::Get().Font(TEXT("type.button"))))];
    }
    CommandBox->AddSlot().AutoHeight().HAlign(HAlign_Right).Padding(0, 6, 0, 0)[DoorCol];
  }
}
