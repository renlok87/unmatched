// HUD keyboard shortcuts, hand/discard card clicks, card inspector, and DE-014 Slate HUD press arbitration.
#include "S08FlowGameMode.h"
#include "S08BoardActor.h"
#include "S08ArtLook.h"
#include "S08TraceLog.h"
#include "UI/UmHudScale.h"
#include "UI/UmHudTheme.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "InputCoreTypes.h"
#include "Styling/SlateTypes.h"

// ---- GD-033 command handlers ---------------------------------------------

void AS08FlowGameMode::HandleHandCardClick(int32 HandIndex, ES09InputSource Source) {
  const FS09PlayerPanel* Own = Hud.ViewerPanel();
  if (!Own || !Own->Cards.IsValidIndex(HandIndex) || !Flow.IsValid()) return;
  const FS09CardView& Card = Own->Cards[HandIndex];
  if (CommandUi.Mode == ES09CommandMode::AttackDraft) {
    FString Reason;
    if (CommandUi.IsAttackAbilityPromptOpen()) {
      // DE-020 (SD-56): in the ability prompt the hand picks the hero ability BOOST card, not the attack card.
      if (CommandUi.ToggleAttackAbilityBoost(Card.InstanceId, EffectiveSnapshot(), Reason)) {
        const bool bSet = CommandUi.AttackAbilityBoostCardId == Card.InstanceId;
        Toast = bSet ? TEXT("ability boost card set - Enter attacks") : TEXT("ability boost card cleared");
        FS08Trace::Write(FString::Printf(TEXT("ATTACK ability.boost card=%s src=%s"), bSet ? TEXT("set") : TEXT("cleared"),
                                         Source == ES09InputSource::Key ? TEXT("key") : TEXT("click")));
      } else {
        Toast = TEXT("ability boost card rejected: ") + Reason;
      }
      ToastUntil = Elapsed + 3.0f;
      RefreshHud();
      return;
    }
    const bool bPicked = CommandUi.ToggleAttackCard(Card.InstanceId, EffectiveSnapshot(), MatchState.Fighters, Reason);
    if (bPicked) {
      Toast = FString::Printf(TEXT("attack card %s"),
                              CommandUi.AttackCardId == Card.InstanceId ? TEXT("set") : TEXT("cleared"));
    } else {
      Toast = TEXT("attack card rejected: ") + Reason;
    }
    ToastUntil = Elapsed + 3.0f;
    RefreshHud();
    if (bPicked) AfterAttackPick(Source); // DE-020 (SD-56): a complete draft goes at once
    return;
  }
  if (CommandUi.Mode == ES09CommandMode::CombatDefense) {
    FString Reason;
    if (CommandUi.ToggleDefenseCard(Card.InstanceId, EffectiveSnapshot(), MatchState.Fighters, Reason)) {
      Toast = FString::Printf(TEXT("defense card %s"),
                              CommandUi.DefenseCardId == Card.InstanceId ? TEXT("set") : TEXT("cleared"));
    } else {
      Toast = TEXT("defense card rejected: ") + Reason;
    }
    ToastUntil = Elapsed + 3.0f;
    RefreshHud();
    return;
  }
  if (CommandUi.Mode == ES09CommandMode::PendingChoice) {
    FString Reason;
    if (CommandUi.TogglePendingCard(Card.InstanceId, EffectiveSnapshot(), Reason)) {
      Toast = FString::Printf(TEXT("pending pick %s"),
                              CommandUi.PendingCardIds.Contains(Card.InstanceId)
                                  ? TEXT("set") : TEXT("cleared"));
    } else {
      Toast = TEXT("pending pick rejected: ") + Reason;
    }
    ToastUntil = Elapsed + 3.0f;
    RefreshHud();
    return;
  }
  if (CommandUi.Mode == ES09CommandMode::ManeuverDraft) {
    if (CommandUi.bCommandInFlight || Flow->IsManeuverInFlight()) {
      ShowReason(FS09Reason::Make(TEXT("why.syncing")), 3.0f); // MS-S-09: frozen, never silent (DE-014)
      RefreshHud();
      return;
    }
    FString Reason;
    // MS-T-07: the live model (5-argument form); src= click (hand strip) / key (1-9).
    const ES09InputSource PreviousSource = CommandUi.DraftSource;
    CommandUi.DraftSource = Source;
    const bool bToggled = CommandUi.ToggleBoostCard(Card.InstanceId, EffectiveSnapshot(), MatchState.BoardModel, MatchState.Fighters, Reason);
    CommandUi.DraftSource = PreviousSource;
    if (bToggled) {
      BoardInput->MoveInput.bBoostPanelOpen = false; // a pick closes MS-S-08
      Toast = FString::Printf(TEXT("boost %s: %s"),
                              CommandUi.BoostCardId == Card.InstanceId ? TEXT("set") : TEXT("cleared"),
                              *Card.InstanceId);
    } else {
      Toast = TEXT("boost rejected: ") + Reason;
    }
    ToastUntil = Elapsed + 3.0f;
    RefreshHud();
    return;
  }
  if (CommandUi.Mode == ES09CommandMode::DiscardDraft) {
    FString Reason;
    if (CommandUi.ToggleDiscardCard(Card.InstanceId, EffectiveSnapshot(), Reason)) {
      Toast = FString::Printf(TEXT("discard pick %d/%d"), CommandUi.DiscardSelection.Num(),
                              CommandUi.PendingDiscard.Count);
    } else {
      Toast = TEXT("discard rejected: ") + Reason;
    }
    ToastUntil = Elapsed + 3.0f;
    RefreshHud();
    return;
  }
  if (CommandUi.Mode == ES09CommandMode::SchemeChoice) {
    // Click (SButton OnClicked) and 1-9 (HandleHudKeys) both land here: the
    // EXACT clicked instance is toggled - dead-banner/non-scheme cards are
    // rejected with a reason instead of falling through to another card.
    FString Reason;
    if (CommandUi.ToggleSchemeCard(Card.InstanceId, EffectiveSnapshot(), MatchState.Fighters, Reason)) {
      Toast = FString::Printf(TEXT("scheme pick %s - Enter plays THIS card"),
                              CommandUi.SchemeCardId == Card.InstanceId ? TEXT("set") : TEXT("cleared"));
    } else {
      Toast = TEXT("scheme pick rejected: ") + Reason;
    }
    ToastUntil = Elapsed + 3.0f;
    RefreshHud();
    return;
  }
  InspectCard(Card);
  InspectedHandIndex = HandIndex;
  DiscardBrowserIndex = -1; // one selection at a time: drop the pile highlight
  InspectedSource = 0;
  RefreshHud();
}

void AS08FlowGameMode::InspectCard(const FS09CardView& Card) {
  InspectedCard = Card;
  bInspecting = true;
}

void AS08FlowGameMode::HandleDiscardCardClick(int32 PileIndex, int32 CardIndex) {
  const FS09PlayerPanel* Panel =
      PileIndex == 0 ? Hud.ViewerPanel() : Hud.OpponentPanel();
  if (!Panel || !Panel->Discard.IsValidIndex(CardIndex)) return;
  DiscardBrowserPile = PileIndex;
  DiscardBrowserIndex = CardIndex;
  InspectedHandIndex = -1; // one selection at a time: drop the hand highlight
  InspectedSource = PileIndex == 0 ? 1 : 2;
  InspectCard(Panel->Discard[CardIndex]);
  RefreshHud();
}

void AS08FlowGameMode::StepDiscardBrowserSelection(bool bSwitchPile,
                                                   int32 Direction) {
  if (!bDiscardBrowserOpen) return;
  if (bSwitchPile) DiscardBrowserPile = 1 - DiscardBrowserPile;
  const FS09PlayerPanel* Panel =
      DiscardBrowserPile == 0 ? Hud.ViewerPanel() : Hud.OpponentPanel();
  if (!Panel || Panel->Discard.Num() == 0) {
    DiscardBrowserIndex = -1;
    return;
  }
  const int32 Count = Panel->Discard.Num();
  if (DiscardBrowserIndex < 0) {
    DiscardBrowserIndex = Direction >= 0 ? 0 : Count - 1;
  } else {
    DiscardBrowserIndex = (DiscardBrowserIndex + Direction + Count) % Count;
  }
  HandleDiscardCardClick(DiscardBrowserPile, DiscardBrowserIndex);
}

void AS08FlowGameMode::BuildInspectorLines(const FS09CardView& Card,
                                           TArray<FString>& OutLines) {
  if (Card.bHidden) {
    // Placeholder: identity fields were stripped at decode time; this line is
    // the ONLY render path, so a face can never leak through the inspector.
    OutLines.Add(TEXT("hidden card - no face is available to this viewer"));
    return;
  }
  FString Title = FString::Printf(TEXT("%s [%s]"), *Card.Name, *Card.CardType);
  if (!Card.BannerName.IsEmpty()) {
    Title += FString::Printf(TEXT(" (%s)"), *Card.BannerName);
  }
  OutLines.Add(Title);
  OutLines.Add(FString::Printf(TEXT("instance: %s   card: %s"), *Card.InstanceId,
                               Card.CardId.IsEmpty() ? TEXT("-") : *Card.CardId));
  OutLines.Add(FString::Printf(TEXT("attack %d   defense %d   boost %d"),
                               Card.AttackValue, Card.DefenseValue, Card.BoostValue));
  OutLines.Add(Card.NameRu.IsEmpty() ? TEXT("ru: -")
                                     : FString::Printf(TEXT("ru: %s"), *Card.NameRu));
  OutLines.Add(Card.Text.IsEmpty() ? TEXT("text: (none printed)")
                                   : TEXT("text: ") + Card.Text);
}

bool AS08FlowGameMode::TerminalScreenOwnsKeys(ES08Stage Stage, bool bGameOver,
                                              bool bRoomAborted) {
  return Stage == ES08Stage::Started && (bGameOver || bRoomAborted);
}

TSharedRef<SWidget> AS08FlowGameMode::MakeHudPress(FName Id, TFunction<FS09Reason()> Blocked, TFunction<void()> Action,
                                                  const FMargin& Padding, const FLinearColor& Tint,
                                                  const TSharedRef<SWidget>& Label) {
  // The look of the old SButton, dimmed when the element is blocked now; the
  // decision itself is taken again on the click (the state may change first).
  const bool bDimmed = Blocked && Blocked().IsSet();
  // AUD-P0-20: per-scale immutable FButtonStyle owned by this GameMode (never mutate a shared static).
  const FButtonStyle* Style = nullptr;
  {
    const UUmHudTheme& Theme = UUmHudTheme::Get();
    if (Theme.HasTextureSkin(TEXT("hud.status.banner")) && Theme.HasTextureSkin(TEXT("btn.normal"))) {
      const float Px = UmHudScale::Current().PxPerSu();
      const int32 ScaleKey = FMath::RoundToInt(Px * 100.0f);
      TSharedPtr<FButtonStyle>& CachedStyle = HudPressStylesByPx.FindOrAdd(ScaleKey);
      if (!CachedStyle.IsValid()) {
        CachedStyle = MakeShared<FButtonStyle>();
        if (const FSlateBrush* B = Theme.SkinFor(TEXT("btn.normal"), Px)) CachedStyle->SetNormal(*B);
        if (const FSlateBrush* B = Theme.SkinFor(TEXT("btn.hover"), Px)) CachedStyle->SetHovered(*B);
        if (const FSlateBrush* B = Theme.SkinFor(TEXT("btn.pressed"), Px)) CachedStyle->SetPressed(*B);
        if (const FSlateBrush* B = Theme.SkinFor(TEXT("btn.disabled"), Px)) CachedStyle->SetDisabled(*B);
        CachedStyle->SetNormalPadding(FMargin(0.0f)).SetPressedPadding(FMargin(0.0f, 1.0f, 0.0f, 0.0f));
      }
      Style = CachedStyle.Get();
    }
  }
  TWeakObjectPtr<AS08FlowGameMode> WeakSelf(this);
  TSharedRef<SS09HudPress> Element = SS09HudPress::MakeButton(
      Id, HudPress, FS09OnHudPressOutcome::CreateLambda([WeakSelf, Blocked, Action](const FS09HudPressOutcome& Outcome) {
        if (AS08FlowGameMode* Self = WeakSelf.Get()) {
          Self->HandleHudPressOutcome(Outcome, Blocked, Action);
        }
      }),
      Padding, Tint, bDimmed, Label, Style);
  // VS-2 HB-12: the pointer over a pressable element, "denied" over a blocked one (04 §3.2; -S08SlateHud=cursor: none)
  if (!UmHudBlockOnSlate(TEXT("cursor"))) Element->SetCursor(TOptional<EMouseCursor::Type>(bDimmed ? EMouseCursor::SlashedCircle : EMouseCursor::Hand));
  HudPressWidgets.Add(Id, Element); // the newest instance of the id (flag step 'hudendturn')
  return Element;
}

void AS08FlowGameMode::HandleHudPressOutcome(const FS09HudPressOutcome& Outcome, const TFunction<FS09Reason()>& Blocked,
                                             const TFunction<void()>& Action) {
  // UI-INP-011: in the frame of the release - the action with its response,
  // or CUE-004 (the toast by key, "TOAST why=" in the trace). Never silent.
  const FS09HudPressOutcome Traced = FS09HudPressArbiter::Decide(
      Outcome, Outcome.Result == ES09HudPressResult::Act && Blocked ? Blocked() : FS09Reason());
  FS08Trace::Write(FS09HudPressArbiter::TraceLine(Traced));
  const FString TurnFirst =
      TurnInputWatch.NoteInput(TEXT("hud"), Traced.PressedId.IsNone() ? FString() : Traced.PressedId.ToString(),
                               Traced.Result == ES09HudPressResult::Act, Traced.Reason, GFrameCounter);
  if (!TurnFirst.IsEmpty()) FS08Trace::Write(TurnFirst);
  const FString PressedId = Traced.PressedId.IsNone() ? FString() : Traced.PressedId.ToString();
  if (Traced.Result == ES09HudPressResult::Act) {
    PlayUiSound(TEXT("CUE-003"), PressedId);  // DE-032: in the frame of the response (UI-INP-011, SD-51 p. 1)
    if (Action) Action();
    return;
  }
  if (Traced.Result == ES09HudPressResult::Refused) {
    PlayUiSound(TEXT("CUE-004"), PressedId);
    UmHudRefusePress(Traced.PressedId);  // VS-4 HB-40: badge-refuse next to the button (350 ms)
    ShowReason(Traced.Reason, 3.0f); // CUE-004
    RefreshHud();
  }
}

FS09Reason AS08FlowGameMode::HudBusyReason() const {
  const bool bInFlight = CommandUi.bCommandInFlight || (Flow.IsValid() && Flow->IsManeuverInFlight());
  return bInFlight ? FS09Reason::Make(TEXT("why.syncing")) : FS09Reason();
}

void AS08FlowGameMode::HandleHudKeys() {
  auto* PC = GetWorld() ? GetWorld()->GetFirstPlayerController() : nullptr;
  if (!PC || !Flow.IsValid() ||
      (!bS09Probe && Flow->GetStage() != ES08Stage::Started)) {
    return;
  }

  // Art Tuner: Shift+F10 is the tuner panel (ArtTunerTick), F10 alone the debug overlay
  const bool bTunerKey = bArtTunerFlag && (PC->IsInputKeyDown(EKeys::LeftShift) || PC->IsInputKeyDown(EKeys::RightShift));
  if (PC->WasInputKeyJustPressed(EKeys::F10) && !bTunerKey && S08ArtLook::S08Markers()) {  // HB-02: -S09Markers only
    // Operator-only debug overlay (login/lobby/trace panel) during gameplay.
    bDebugPanelForced = !bDebugPanelForced;
    RefreshUi();
    return;
  }

  // GD-036 + S10/GD-040: a terminal screen owns the keyboard - the result
  // panel (GAME_OVER) AND the interrupted-room panel (authoritative ABORTED
  // row): every gameplay binding is dead there; L/Enter is the only live
  // action (lobby return), exactly as both panels promise.
  if (!bS09Probe && TerminalScreenOwnsKeys(Flow->GetStage(), Hud.bGameOver,
                                           Flow->IsRoomAborted())) {
    // DE-019: while the hero's death plays out the panel is not up yet - L / Enter wait for it.
    // DE-029 (02 §2.9): the result screen routes Enter / Esc / L / V itself (Esc on the board = back to the results).
    if (IsResultScreenShown()) {
      HandleResultKeys(PC);
    } else if (Flow->IsRoomAborted() &&
               (PC->WasInputKeyJustPressed(EKeys::L) || PC->WasInputKeyJustPressed(EKeys::Enter))) {
      ReturnToLobbyCommand();
    }
    return;
  }

  // DE-030 (01 F-05): K / Shift+K open the deck side panel; Esc closes it before any draft step
  if (!bS09Probe && HandleDeckPanelKeys(PC)) return;

  // ---- MS-T-07: move-selection keys (03 §3.2) ahead of the older chain:
  // Ctrl+Up/Down before the discard-browser arrows (MS-E-98), Esc by steps with
  // D / I first, Backspace / Ctrl+Z undo, Delete, Tab, B and the MS-S-08
  // arrows. A key FS09MoveInput leaves unhandled falls through.
  // MS-T-12 (MS-S-12): Esc steps back in an own pending MOVE / PLACE - the
  // target, then the fighter; with nothing to clear the older chain keeps it.
  if (!bS09Probe && FS09MoveInput::RoutesPendingBoard(CommandUi) && PC->WasInputKeyJustPressed(EKeys::Escape) &&
      !bDiscardBrowserOpen && !bInspecting) {
    const FS09InputResult Back = BoardInput->MoveInput.PendingStepBack(CommandUi, MatchState.Fighters);
    if (Back.bHandled) {
      ApplyMoveInput(Back);
      return;
    }
  }
  if (!bS09Probe && FS09MoveInput::RoutesMoveSelection(CommandUi.Mode, bLegacyQuickMove)) {
    const bool bCtrl = PC->IsInputKeyDown(EKeys::LeftControl) || PC->IsInputKeyDown(EKeys::RightControl);
    const bool bShift = PC->IsInputKeyDown(EKeys::LeftShift) || PC->IsInputKeyDown(EKeys::RightShift);
    TOptional<ES09MoveKey> Key;
    if (bCtrl && PC->WasInputKeyJustPressed(EKeys::Up)) {
      Key = ES09MoveKey::CtrlUp;
    } else if (bCtrl && PC->WasInputKeyJustPressed(EKeys::Down)) {
      Key = ES09MoveKey::CtrlDown;
    } else if (bCtrl && PC->WasInputKeyJustPressed(EKeys::Z)) {
      Key = ES09MoveKey::CtrlZ;
    } else if (PC->WasInputKeyJustPressed(EKeys::M)) {
      Key = ES09MoveKey::M;
    } else if (PC->WasInputKeyJustPressed(EKeys::Enter)) {
      Key = ES09MoveKey::Enter;
    } else if (PC->WasInputKeyJustPressed(EKeys::Escape)) {
      Key = ES09MoveKey::Escape;
    } else if (PC->WasInputKeyJustPressed(EKeys::BackSpace)) {
      Key = ES09MoveKey::Backspace;
    } else if (PC->WasInputKeyJustPressed(EKeys::Delete)) {
      Key = ES09MoveKey::Delete;
    } else if (PC->WasInputKeyJustPressed(EKeys::Tab)) {
      Key = bShift ? ES09MoveKey::ShiftTab : ES09MoveKey::Tab;
    } else if (PC->WasInputKeyJustPressed(EKeys::B)) {
      Key = ES09MoveKey::B;
    } else if (!bCtrl && PC->WasInputKeyJustPressed(EKeys::Left)) {
      Key = ES09MoveKey::Left;
    } else if (!bCtrl && PC->WasInputKeyJustPressed(EKeys::Right)) {
      Key = ES09MoveKey::Right;
    } else if (PC->WasInputKeyJustPressed(EKeys::E)) {
      Key = ES09MoveKey::E;
    }
    const bool bInFlight = CommandUi.bCommandInFlight || Flow->IsManeuverInFlight();
    if (Key.IsSet() && bInFlight) {
      // MS-S-05 / MS-S-09: nothing edits the pre-draft or the draft while a
      // command is in flight; only the D / I overlays keep Esc and the arrows.
      if (Key.GetValue() == ES09MoveKey::Escape && (bDiscardBrowserOpen || bInspecting)) {
        FS09InputResult Close;
        Close.bHandled = true;
        Close.bCloseDiscardBrowser = bDiscardBrowserOpen;
        Close.bCloseInspector = bInspecting;
        ApplyMoveInput(Close);
        return;
      }
      const bool bBrowserArrow = bDiscardBrowserOpen &&
                                 (Key.GetValue() == ES09MoveKey::Left || Key.GetValue() == ES09MoveKey::Right);
      if (!bBrowserArrow) {
        ShowReason(FS09Reason::Make(TEXT("why.syncing")), 3.0f); // DE-014: a key in flight is answered, not dropped
        return;
      }
    } else if (Key.IsSet()) {
      const FS09InputResult Result =
          BoardInput->MoveInput.OnKey(Key.GetValue(), CommandUi, EffectiveSnapshot(), MatchState.BoardModel, MatchState.Fighters, MoveInputView());
      if (Result.bHandled) {
        ApplyMoveInput(Result);
        return;
      }
    }
  }

  if (PC->WasInputKeyJustPressed(EKeys::M)) {
    BeginManeuverCommand();
  } else if (PC->WasInputKeyJustPressed(EKeys::E)) {
    EndTurnCommand();
  } else if (PC->WasInputKeyJustPressed(EKeys::A)) {
    if (CommandUi.Mode == ES09CommandMode::AttackDraft) {
      CancelDraft(); // A toggles the draft closed
    } else {
      BeginAttackDraft();
    }
  } else if (PC->WasInputKeyJustPressed(EKeys::N)) {
    if (CommandUi.IsAttackAbilityPromptOpen()) {
      AttackWithoutAbilityBoostCommand(); // DE-020 (SD-56): "Attack without BOOST"
    } else {
      NoDefenseCommand();
    }
  } else if (PC->WasInputKeyJustPressed(EKeys::C) && CommandUi.Mode == ES09CommandMode::PendingChoice) {
    TogglePendingCollapseCommand(); // DE-020 (02-ux-ui-spec §4.6 п. 1): collapse / expand, never cancels
  } else if (PC->WasInputKeyJustPressed(EKeys::R)) {
    ResolveCombatCommand();
  } else if (PC->WasInputKeyJustPressed(EKeys::G)) {
    PressUmActionKey(2);  // VS-4 HB-43 (ВР-VS4-41): PlaySchemeCommand; a local attack draft closes first
  } else if (PC->WasInputKeyJustPressed(EKeys::X)) {
    DeclinePendingChoiceCommand();
  } else if (PC->WasInputKeyJustPressed(EKeys::D)) {
    // GD-032: public discard browser toggle (read-only browsing - safe while
    // any draft is open; the panels box is separate from the command panel).
    // VS-3 HB-28: the browser lives in the UMG deck panel - «Только сброс» (-S08SlateHud=deckpanel: the Slate one)
    if (UmDeckPanelOnUmg()) {
      OpenUmDeckDiscard(TEXT("key"));
    } else {
      bDiscardBrowserOpen = !bDiscardBrowserOpen;
      DiscardBrowserIndex = -1;
      RefreshHud();
    }
  } else if (bDiscardBrowserOpen &&
             (PC->WasInputKeyJustPressed(EKeys::Left) ||
              PC->WasInputKeyJustPressed(EKeys::Right) ||
              PC->WasInputKeyJustPressed(EKeys::Up) ||
              PC->WasInputKeyJustPressed(EKeys::Down))) {
    StepDiscardBrowserSelection(
        PC->WasInputKeyJustPressed(EKeys::Up) ||
            PC->WasInputKeyJustPressed(EKeys::Down),
        PC->WasInputKeyJustPressed(EKeys::Left)
            ? -1
            : (PC->WasInputKeyJustPressed(EKeys::Right) ? 1 : 0));
  } else if (PC->WasInputKeyJustPressed(EKeys::Enter)) {
    if (CommandUi.Mode == ES09CommandMode::ManeuverDraft ||
        CommandUi.Mode == ES09CommandMode::DiscardDraft) {
      ConfirmDraft();
    } else if (CommandUi.Mode != ES09CommandMode::None) {
      ConfirmCombat();
    }
  } else if (PC->WasInputKeyJustPressed(EKeys::Escape) && UmPendingEscape()) {
    // VS-4 HB-35: the UMG choice answered Esc («Назад» or why.choice.required)
  } else if (PC->WasInputKeyJustPressed(EKeys::Escape)) {
    if (CommandUi.Mode == ES09CommandMode::ManeuverDraft ||
        CommandUi.Mode == ES09CommandMode::AttackDraft) {
      CancelDraft();
    } else if (CommandUi.Mode == ES09CommandMode::SchemeChoice) {
      CommandUi.CancelSchemeChoice();
      FS08Trace::Write(TEXT("SCHEME-DRAFT cancelled (G/Esc)"));
      RefreshHud();
    } else if (bDiscardBrowserOpen) {
      // Read-only overlay closes before the broader selection clear.
      bDiscardBrowserOpen = false;
      DiscardBrowserIndex = -1;
      RefreshHud();
    } else {
      SelectedFighterId.Reset();
      ReachableCells.Reset();
      bInspecting = false;
      InspectedHandIndex = -1;
      if (BoardActor) BoardActor->ClearSelection();
      RefreshHud();
    }
  } else if (PC->WasInputKeyJustPressed(EKeys::I)) {
    bInspecting = !bInspecting;
    RefreshHud();
  } else {
    static const FKey NumberKeys[9] = {EKeys::One, EKeys::Two, EKeys::Three, EKeys::Four,
                                       EKeys::Five, EKeys::Six, EKeys::Seven, EKeys::Eight,
                                       EKeys::Nine};
    for (int32 I = 0; I < 9; ++I) {
      if (PC->WasInputKeyJustPressed(NumberKeys[I])) {
        if (bS09Probe) {
          // Route split: attribute the handler run to whichever key source is
          // armed (1 = real Slate event, 2 = direct InputKey fallback).
          if (S09KeyRouteArmed == 1) {
            ++S09SlateKeySeen;
          } else if (S09KeyRouteArmed == 2) {
            ++S09DirectKeySeen;
          }
          ++S09KeyProbeSeen;
        }
        if (CommandUi.Mode == ES09CommandMode::PendingChoice &&
            CommandUi.PendingChoice.Type == TEXT("CHOOSE_ONE")) {
          // GD-035: number keys pick labeled options, not hand cards.
          FString Reason;
          if (CommandUi.SelectPendingOption(I, Reason)) {
            Toast = TEXT("option selected - Enter confirms");
          } else {
            Toast = TEXT("option rejected: ") + Reason;
          }
          ToastUntil = Elapsed + 3.0f;
          RefreshHud();
        } else {
          HandleHandCardClick(I, ES09InputSource::Key);
        }
        break;
      }
    }
  }
}
