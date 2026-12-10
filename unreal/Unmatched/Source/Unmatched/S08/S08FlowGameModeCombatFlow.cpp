// Combat result tracking, DE-018 combat staging, combat edge/outcome HUD, and combat/scheme commands.
#include "S08FlowGameMode.h"
#include "S08BoardActor.h"
#include "S08FighterActor.h"
#include "S08HeroesV2.h"
#include "S08IconMotion.h"
#include "S08AnimatedIconWidget.h"
#include "S08TraceLog.h"
#include "S08BoardInputComponent.h"
#include "UI/UmCardMedia.h"
#include "UI/UmWorldDamage.h"
#include "../S09/S09CombatEffectLog.h"
#include "Blueprint/UserWidget.h"
#include "Dom/JsonValue.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "InputCoreTypes.h"
#include "Styling/CoreStyle.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/Text/STextBlock.h"

void AS08FlowGameMode::TrackCombatResult(const FS08Snapshot& Snapshot,
                                         ES08SeqDecision Decision) {
  // Combat close = an APPLIED transition from a combat phase to a non-combat
  // phase (same-seq merges must not re-freeze the result - ACC-011).
  const bool bPrevCombat = MatchPresentation->bHasPrevApplied &&
                           (MatchPresentation->PrevApplied.Phase == TEXT("COMBAT") ||
                            MatchPresentation->PrevApplied.Phase == TEXT("COMBAT_RESOLVE"));
  const bool bNowCombat =
      Snapshot.Phase == TEXT("COMBAT") || Snapshot.Phase == TEXT("COMBAT_RESOLVE");
  const FS08Snapshot Baseline = MatchPresentation->PrevApplied; // copy before the bookkeeping
  FS08CombatInfo OpeningCombat;
  const bool bHasOpening = bNowCombat && FS08Contracts::CombatInfo(Snapshot, OpeningCombat);
  FS09LastCombat Resolved;
  const bool bHasResolved = FS09LastCombat::Read(Snapshot, Resolved);
  const bool bFollowUp = bPrevCombat && bHasOpening && Snapshot.Phase == TEXT("COMBAT") &&
                         !OpeningCombat.BonusAttackName.IsEmpty() && bHasResolved &&
                         Resolved.Seq == Snapshot.SequenceNumber;
  // DE-018 (01 F-03): the attacker's LungeAttack no longer starts at COMBAT_RESOLVE - the combat staging plays it
  // on the result snapshot, after the slam and the 300 ms pause. Here only the CUE lines of the open combat:
  // CUE-008 (attack declared: aim ring + direction flash, no clip) and CUE-009 (defense played, face down).
  if (Decision == ES08SeqDecision::Apply && bNowCombat) {
    FS08CombatInfo Open;
    if (FS08Contracts::CombatInfo(Snapshot, Open)) {
      TickCombatStage();  // staging lines first: the CUE trace time never runs backwards (G9)
      TArray<FString> Lines;
      if ((!bPrevCombat || bFollowUp) && MatchPresentation->bHasPrevApplied && Snapshot.Phase == TEXT("COMBAT") && !Open.AttackerId.IsEmpty()) {
        MatchPresentation->CueDispatcher.Feed(TEXT("CUE-008"), Open.AttackerId, Snapshot.SequenceNumber, NowMs(), Lines);
        S08FxAttackDeclared(Open.AttackerId, Open.TargetFighterId, Snapshot.SequenceNumber);  // VS-6 FX-16 chevrons
        AudioOnAttackDeclared(Open.AttackerId, Snapshot.SequenceNumber, Open.bHasAbilityBoostCardId);  // AU-S4/S5
      }
      if (MatchPresentation->bHasPrevApplied && MatchPresentation->PrevApplied.Phase == TEXT("COMBAT") && Snapshot.Phase == TEXT("COMBAT_RESOLVE") &&
          !Open.TargetFighterId.IsEmpty()) {
        MatchPresentation->CueDispatcher.Feed(TEXT("CUE-009"), Open.TargetFighterId, Snapshot.SequenceNumber, NowMs(), Lines);
        S08FxDefensePlayed(Open.TargetFighterId);  // Z-2 FX-17: the cream rim pulse on the defender (ВР-23)
        AudioOnDefensePlayed(Open.TargetFighterId, Snapshot.SequenceNumber);  // AU-S4
      }
      WriteCueLines(Lines);
    }
  }
  if (Decision == ES08SeqDecision::Apply && !bPrevCombat && bNowCombat) {
    MatchPresentation->bCombatDamageShownEarly = false;
    MatchPresentation->CombatStartTargetId.Reset();
    MatchPresentation->CombatStartFighterHealth.Reset();
    TArray<FS08BoardFighter> OpeningFighters;
    // A client can first subscribe after ATTACK opened COMBAT. That initial
    // COMBAT snapshot is still pre-resolution, so its target HP is a valid
    // starting observation; COMBAT_RESOLVE alone is not (damage may exist).
    const TSharedPtr<FJsonValue>& OpeningSource = MatchPresentation->bHasPrevApplied
        ? Baseline.Fighters : Snapshot.Fighters;
    if ((MatchPresentation->bHasPrevApplied || Snapshot.Phase == TEXT("COMBAT")) &&
        bHasOpening &&
        FS08BoardModel::DecodeFighters(OpeningSource, OpeningFighters)) {
      MatchPresentation->CombatStartTargetId = OpeningCombat.TargetFighterId;
      for (const FS08BoardFighter& Fighter : OpeningFighters) {
        MatchPresentation->CombatStartFighterHealth.Add(Fighter.Id, Fighter.Health);
      }
    }
  }
  if (Decision == ES08SeqDecision::Apply) {
    MatchPresentation->PrevApplied = Snapshot;
    MatchPresentation->bHasPrevApplied = true;
  }
  if (!(Decision == ES08SeqDecision::Apply && bPrevCombat && (!bNowCombat || bFollowUp))) return;

  FS08CombatInfo PrevCombat;
  const bool bHadCombat = FS08Contracts::CombatInfo(Baseline, PrevCombat);
  if (!bHadCombat) {
    MatchPresentation->CombatStartTargetId.Reset();
    MatchPresentation->CombatStartFighterHealth.Reset();
    return;
  }

  const bool bRedirected = bHasResolved && !MatchPresentation->CombatStartTargetId.IsEmpty() &&
      Resolved.Seq > Baseline.SequenceNumber && Resolved.Seq <= Snapshot.SequenceNumber &&
      Resolved.AttackerFighterId == PrevCombat.AttackerId && Resolved.DefenderPlayerId == PrevCombat.DefenderId &&
      Resolved.TargetFighterId != MatchPresentation->CombatStartTargetId;
  const bool bRedirectedOnClose = bRedirected && Resolved.TargetFighterId != PrevCombat.TargetFighterId;
  if (bRedirected) PrevCombat.TargetFighterId = Resolved.TargetFighterId;

  // Damage can be applied on an earlier COMBAT_RESOLVE event. Compare the
  // public target HP at combat opening with the first non-combat snapshot,
  // not just the closing transition. Reconnects without an opening baseline
  // remain unknown rather than being falsely reported as zero.
  TArray<FS08BoardFighter> NewFighters;
  FS08BoardModel::DecodeFighters(Snapshot.Fighters, NewFighters);
  const int32* OpeningHealth = MatchPresentation->CombatStartFighterHealth.Find(PrevCombat.TargetFighterId);
  const int32 StageHpBefore = OpeningHealth ? *OpeningHealth : -1;
  int32 Damage = -1;
  const FS08BoardFighter* Target = nullptr;
  for (const FS08BoardFighter& New : NewFighters) {
    if (New.Id != PrevCombat.TargetFighterId) continue;
    Target = &New;
    if (bRedirected) {
      // The score reports the damage attempted. The figure loses at most its available HP.
      Damage = StageHpBefore >= 0 ? FMath::Min(Resolved.DefenderDamage, StageHpBefore) : Resolved.DefenderDamage;
    } else if (MatchPresentation->CombatStartTargetId == New.Id && StageHpBefore >= 0) {
      Damage = FMath::Max(0, StageHpBefore - New.Health);
    }
    break;
  }
  MatchPresentation->CombatStartTargetId.Reset();
  MatchPresentation->CombatStartFighterHealth.Reset();
  MatchPresentation->LastCombatResult = FS09CombatResult();
  MatchPresentation->LastCombatResult.bValid = true;
  MatchPresentation->LastCombatResult.SequenceNumber = Snapshot.SequenceNumber;
  MatchPresentation->LastCombatResult.Damage = Damage;
  MatchPresentation->LastCombatResult.TargetFighterId = PrevCombat.TargetFighterId;
  const FString ViewerId = Flow.IsValid() ? Flow->GetUserId() : FString();
  MatchPresentation->LastCombatResult.bViewerWasDefender = PrevCombat.DefenderId == ViewerId;
  MatchPresentation->LastCombatResult.bViewerWasAttacker = !MatchPresentation->LastCombatResult.bViewerWasDefender;
  if (MatchPresentation->LastCombatResult.bViewerWasDefender && PrevCombat.bHasDefenseValue) {
    MatchPresentation->LastCombatResult.OwnCommittedValue = PrevCombat.DefenseValue;
  } else if (MatchPresentation->LastCombatResult.bViewerWasAttacker && PrevCombat.bHasAttackValue) {
    MatchPresentation->LastCombatResult.OwnCommittedValue = PrevCombat.AttackValue + PrevCombat.BoostValue;
  }
  const TCHAR* ResultRole = MatchPresentation->LastCombatResult.bViewerWasDefender ? TEXT("defended") : TEXT("attacked");
  MatchPresentation->LastCombatResult.OutcomeLine = FString::Printf(
      TEXT("COMBAT OVER (seq %d): you %s%s - %s"),
      Snapshot.SequenceNumber, ResultRole,
      MatchPresentation->LastCombatResult.OwnCommittedValue >= 0
          ? *FString::Printf(TEXT(" with value %d"), MatchPresentation->LastCombatResult.OwnCommittedValue)
          : TEXT(""),
      Damage >= 0
          ? *FString::Printf(TEXT("%s took %d damage"),
                            Target ? *Target->Label : TEXT("the target"), Damage)
          : TEXT("damage unavailable after reconnect"));
  MatchPresentation->LastCombatResult.ShownAt = Elapsed;
  FS08Trace::Write(FString::Printf(TEXT("COMBAT-RESULT seq=%d damage=%d role=%s"),
                                   Snapshot.SequenceNumber, MatchPresentation->LastCombatResult.Damage, ResultRole));
  {
    const FS08BoardFighter* Attacker = NewFighters.FindByPredicate(
        [&PrevCombat](const FS08BoardFighter& F) { return F.Id == PrevCombat.AttackerId; });
    FS09LastCombat CombatLog;
    const bool bOwnCombatLog =
        FS09LastCombat::Read(Snapshot, CombatLog) &&
        CombatLog.Matches(Baseline.SequenceNumber, Snapshot.SequenceNumber, PrevCombat.AttackerId,
                          PrevCombat.TargetFighterId);
    const FS09CombatReveal LogReveal =
        FS09CombatReveal::Derive(PrevCombat, Attacker ? Attacker->OwnerId : FString(), Baseline.DiscardPiles,
                                 Snapshot.DiscardPiles, bOwnCombatLog ? &CombatLog : nullptr);
    const bool bRu = UmCardMedia::PreferredLang() != TEXT("en");
    const FString CardTitle = LogReveal.bAttackKnown
                                  ? (bRu && !LogReveal.Attack.NameRu.IsEmpty() ? LogReveal.Attack.NameRu : LogReveal.Attack.Name)
                                  : FString();
    const FString CardId = LogReveal.bAttackKnown ? LogReveal.Attack.CardId : FString();
    const int32 FinalAtk = bOwnCombatLog && CombatLog.FinalAttack >= 0 ? CombatLog.FinalAttack : LogReveal.AttackValue;
    const int32 FinalDef = bOwnCombatLog && CombatLog.FinalDefense >= 0 ? CombatLog.FinalDefense : LogReveal.DefenseValue;
    UmHudLogCombat(PrevCombat.AttackerId, Attacker ? Attacker->OwnerId : FString(), PrevCombat.TargetFighterId, Damage,
                   Snapshot.SequenceNumber, CardTitle, CardId, FinalAtk, FinalDef);
    // Record live match telemetry for the Game Over statistics strip.
    const FString CurrentGameId = Flow.IsValid() ? Flow->GetRoom().GameId : FString();
    MatchStats.ResetFor(CurrentGameId);
    if (!ViewerId.IsEmpty() && Damage >= 0) {
      const bool bViewerAtk = Attacker && Attacker->OwnerId == ViewerId;
      const bool bViewerDef = Target && Target->OwnerId == ViewerId;
      if (bViewerAtk || bViewerDef) {
        ++MatchStats.CombatsTotal;
        if (bViewerAtk) {
          MatchStats.DamageDealt += Damage;
          if (Damage > MatchStats.MaxHit) MatchStats.MaxHit = Damage;
          if (Damage > 0) ++MatchStats.CombatsWon;
        }
        if (bViewerDef) {
          MatchStats.DamageTaken += Damage;
          if (Damage == 0) ++MatchStats.CombatsWon;
        }
      }
    }
  }
  // DE-018: the result is applied; its presentation is the combat staging (a reconnect without the opening HP has
  // no known damage and no staging: the snapshot shows the final state, CUE on_reconnect = skip).
  // VS-6 FX-36 (D4): a combat that closed while the link was lost lands as the final state, no staging
  if (Damage >= 0 && Target && !S08FxStale(Snapshot.SequenceNumber, TEXT("staging"))) {
    StartCombatStage(Snapshot, Baseline, PrevCombat, Damage, StageHpBefore, bRedirectedOnClose);
  }
  if (bFollowUp) {
    MatchPresentation->bCombatDamageShownEarly = false;
    MatchPresentation->CombatStartTargetId = OpeningCombat.TargetFighterId;
    for (const FS08BoardFighter& Fighter : NewFighters) {
      MatchPresentation->CombatStartFighterHealth.Add(Fighter.Id, Fighter.Health);
    }
  }
  // W5b-R: a combat whose damage CUE arrived before its combat state (reconnect / merged snapshots): take the combat
  // damage frame if the target's number is still alive and belongs to this combat (<= 2 snapshots before the result).
  if (BoardActor && BoardActor->IsArtActive() && ArtHud.bTagsEnabled && !bS09ShotDamageCombat &&
      DamageCombatShotAtElapsed < 0.0f && !S09ShotDir.IsEmpty()) {
    const int32 NumberSeq = BoardActor->GetDamageNumberSeq(MatchPresentation->LastCombatResult.TargetFighterId);
    if (NumberSeq >= 0 && NumberSeq >= Snapshot.SequenceNumber - 2) {
      DamageCombatShotAtElapsed = Elapsed + 0.2f;
      DamageCombatShotDeadline = Elapsed + 0.8f;
      FS08Trace::Write(FString::Printf(
          TEXT("S09AUTO damage-combat scheduled fighter=%s seq=%d resultSeq=%d source=combat-result"),
          *MatchPresentation->LastCombatResult.TargetFighterId, NumberSeq, Snapshot.SequenceNumber));
    }
  }
  // ENV-MAPS P5a opt-in plan token 'ownresult' (run-combat-demo -JoinerAttack host plan): the combat-result evidence
  // shot waits for a combat THIS seat attacked. As a defender the host's result panel can be replaced in the very
  // next frame by its own post-combat pending choice (Medusa TARGET_FIGHTER), which the result gate rejects.
  const bool bResultShotRoleOk = !S09CombatPlan.Contains(TEXT("ownresult")) || MatchPresentation->LastCombatResult.bViewerWasAttacker;
  if (!S09ShotDir.IsEmpty() && !bS09ShotResult && bResultShotRoleOk) {
    bS09ShotResult = true;
    S09ShotResultPath = S09ShotDir / TEXT("s09-combat-result.png");
    ShotResultAtElapsed = Elapsed;
    FS08Trace::Write(TEXT("S09AUTO combat-result shot"));
    TakeEvidenceShot(S09ShotResultPath);
  }
  RefreshHud();
}

// ---- DE-018 combat staging ------------------------------------------------

void AS08FlowGameMode::StartCombatStage(const FS08Snapshot& Closing, const FS08Snapshot& Baseline,
                                        const FS08CombatInfo& Combat, int32 Damage, int32 HpBefore,
                                        bool bRedirectedOnClose) {
  TArray<FS08BoardFighter> Before, After;
  FS08BoardModel::DecodeFighters(Baseline.Fighters, Before);
  FS08BoardModel::DecodeFighters(Closing.Fighters, After);
  auto Find = [](const TArray<FS08BoardFighter>& List, const FString& Id) -> const FS08BoardFighter* {
    return List.FindByPredicate([&Id](const FS08BoardFighter& F) { return F.Id == Id; });
  };
  const FS08BoardFighter* Attacker = Find(After, Combat.AttackerId);
  if (!Attacker) Attacker = Find(Before, Combat.AttackerId);
  const FS08BoardFighter* TargetBefore = Find(Before, Combat.TargetFighterId);
  const FS08BoardFighter* TargetAfter = Find(After, Combat.TargetFighterId);
  if (!Attacker || !TargetAfter) return;
  FS09CombatStageInput In;
  In.Seq = Closing.SequenceNumber;
  In.AttackerId = Combat.AttackerId;
  In.TargetId = Combat.TargetFighterId;
  In.AttackerLabel = Attacker->Label;
  In.TargetLabel = TargetAfter->Label;
  // R-02 (F-01): the fired effect lines come from the server's public combat log (metadata.lastCombat, R-01) of
  // this combat - resolved after the baseline, no later than the closing snapshot, between the same fighters. No
  // record (an older server) or a record of another combat gives 0 lines; `hidden` is never read.
  FS09LastCombat Log;
  const bool bHasLog = FS09LastCombat::Read(Closing, Log);
  const bool bOwnLog = bHasLog && Log.Matches(Baseline.SequenceNumber, Closing.SequenceNumber, Combat.AttackerId,
                                              Combat.TargetFighterId);
  In.Reveal = FS09CombatReveal::Derive(Combat, Attacker->OwnerId, Baseline.DiscardPiles, Closing.DiscardPiles,
                                      bOwnLog ? &Log : nullptr);
  if (bOwnLog) {
    In.Effects = S09CombatEffectLog::Lines(Log);
    In.AuraAttackBonus = Log.AuraAttackBonus;
    In.AuraDefenseBonus = Log.AuraDefenseBonus;
    In.AbilityAttackBonus = Log.AbilityAttackBonus;
    In.AbilityAttackName = Log.AbilityAttackName;
    const auto AddAuraLine = [&In](int32 Bonus, bool bAttacker) {
      if (Bonus <= 0) return;
      FS09CombatEffectLine& Line = In.Effects.AddDefaulted_GetRef();
      Line.bAttackerSide = bAttacker;
      Line.Kind = TEXT("MODIFY_VALUE");
      Line.Outcome = TEXT("APPLIED");
      Line.CardName = UmCardMedia::PreferredLang() == TEXT("en") ? TEXT("Master Strategist") : TEXT("Великий стратег");
      Line.Text = FString::Printf(TEXT("%s +%d"), *Line.CardName, Bonus);
      Line.bPrintedText = true;
    };
    AddAuraLine(In.AuraAttackBonus, true);
    AddAuraLine(In.AuraDefenseBonus, false);
    if (In.AbilityAttackBonus > 0) {
      FS09CombatEffectLine& Line = In.Effects.AddDefaulted_GetRef();
      Line.bAttackerSide = true;
      Line.Kind = TEXT("MODIFY_VALUE");
      Line.Outcome = TEXT("APPLIED");
      const bool bEn = UmCardMedia::PreferredLang() == TEXT("en");
      FString Label = In.AbilityAttackName;
      if (!bEn && Label.Equals(TEXT("Heart of the Forest"), ESearchCase::IgnoreCase)) {
        Label = TEXT("Сердце леса");
      } else if (Label.IsEmpty()) {
        Label = bEn ? TEXT("Hero Ability") : TEXT("Способность героя");
      }
      Line.CardName = Label;
      Line.Text = FString::Printf(TEXT("%s +%d"), *Line.CardName, In.AbilityAttackBonus);
      Line.bPrintedText = true;
    }
  }
  // 2026-10-21 playtest F9 (Sarpedon seq 91): the AI's BOOST_CHOICE resolved in the closing step - the baseline's
  // combatInfo had no cardBoostCardId, the centre showed 2 : 3 with the attacker winning. The new boost face of the
  // attacker's pile is the boost; the score is the server's (finalAttack / finalDefense of lastCombat).
  {
    TArray<FS08PendingEffect> BasePending;
    FS08Contracts::PendingEffects(Baseline, BasePending);
    const bool bBoostChoiceOpen = BasePending.ContainsByPredicate([&Attacker](const FS08PendingEffect& P) {
      return P.Type == TEXT("BOOST_CHOICE") && (P.PlayerId.IsEmpty() || P.PlayerId == Attacker->OwnerId);
    });
    const bool bLateBoost = (!bOwnLog || !Log.bHasAttackerBoostCardIds) && bBoostChoiceOpen &&
                            In.Reveal.AddClosingBoosts(Attacker->OwnerId, Baseline.DiscardPiles, Closing.DiscardPiles);
    const int32 DerivedA = In.Reveal.AttackValue, DerivedD = In.Reveal.DefenseValue;
    if (bOwnLog) In.Reveal.ApplyFinalValues(Log.FinalAttack, Log.FinalDefense);
    if (bLateBoost || In.Reveal.AttackValue != DerivedA || In.Reveal.DefenseValue != DerivedD) {
      FS08Trace::Write(FString::Printf(TEXT("COMBAT-SCORE seq=%d derived=%d:%d final=%d:%d lateBoost=%d"), Closing.SequenceNumber,
                                       DerivedA, DerivedD, In.Reveal.AttackValue, In.Reveal.DefenseValue, bLateBoost ? 1 : 0));
    }
  }
  In.EffectLines = In.Effects.Num();
  In.bAttackCardCancelled = bOwnLog && Log.bAttackerCardCancelled;  // VS-3 HB-33: the centre's X line
  FS08Trace::Write(S09CombatEffectLog::TraceLine(Closing.SequenceNumber, bHasLog ? &Log : nullptr,
                                                 bOwnLog ? TEXT("log") : bHasLog ? TEXT("other") : TEXT("none"),
                                                 In.EffectLines));
  // A fired line means the revealed card carried an effect: its read hold applies even when the reveal could not
  // name the card (a reconnect between the baseline and the result).
  In.bHasEffectText = In.Reveal.HasEffectText() || In.EffectLines > 0;
  // AU-S5: the attack card was cancelled with Arthur's boost on it - the boost fizzles at the slam
  const bool bBoostFizzle = bOwnLog && Log.bAttackerCardCancelled && In.Reveal.Boosts.Num() > 0 &&
                            AudioKeyOf(Combat.AttackerId) == TEXT("ARTHUR");
  if (AudioDirector) AudioDirector->bAudioBoostFizzle = bBoostFizzle;
  FS08Trace::Write(FString::Printf(TEXT("AUDIO combat seq=%d boosts=%d cancelled=%d own=%d fizzle=%d"),
                                   Closing.SequenceNumber, In.Reveal.Boosts.Num(), Log.bAttackerCardCancelled ? 1 : 0,
                                   bOwnLog ? 1 : 0, bBoostFizzle ? 1 : 0));
  In.Damage = Damage;
  In.HpBefore = HpBefore;
  In.HpAfter = TargetAfter->Health;
  In.bLethal = Damage > 0 && !TargetAfter->IsAlive();
  In.bDamageShown = MatchPresentation->bCombatDamageShownEarly;
  const FS08BoardFighter* TargetPose = bRedirectedOnClose ? TargetAfter : TargetBefore;
  if (TargetPose) {
    In.TargetX = TargetPose->X;
    In.TargetY = TargetPose->Y;
  }
  FString Source;
  const int32 Contact = BoardActor ? BoardActor->GetFighterContactMs(Combat.AttackerId, Source) : -1;
  In.ContactMs = Contact >= 0 ? Contact : FS09CombatTiming::DefaultContactMs;
  In.ContactSource = Contact >= 0 ? Source : FString(TEXT("default"));
  In.SpeedMul = CombatSpeedMul();  // DE-025: UI-ACC-013 (saved value or -S08AnimSpeed)
  In.bAbilityBoost = S08AbilityFx::IsArthurAbilityBoost(Attacker->Name, In.Reveal.Boosts.Num());  // VS-6 FX-28 ВР-FX10
  TickCombatStage();
  TArray<FString> Lines;
  TArray<FS09CombatStageEvent> Events;
  const bool bReduced = S08IconMotion::IsReducedMotion();
  if (bReduced != MatchPresentation->CueDispatcher.IsReducedMotion()) MatchPresentation->CueDispatcher.SetReducedMotion(bReduced, NowMs(), Lines);
  MatchPresentation->bCombatOutcomeShown = false;
  MatchPresentation->CombatStage.Start(In, NowMs(), MatchPresentation->CueDispatcher, Lines, Events);
  WriteCueLines(Lines);
  RunCombatEvents(Events);
}

void AS08FlowGameMode::TickCombatStage() {
  TArray<FString> Lines;
  TArray<FS09CombatStageEvent> Events;
  const bool bWasActive = MatchPresentation->CombatStage.IsActive();
  MatchPresentation->CombatStage.Tick(NowMs(), MatchPresentation->CueDispatcher, Lines, Events);
  MatchPresentation->CueDispatcher.Advance(NowMs(), Lines);
  WriteCueLines(Lines);
  RunCombatEvents(Events);
  // The outcome label appears with the slam (F-01): one HUD rebuild at that boundary.
  if (bWasActive && MatchPresentation->CombatStage.IsActive() && !MatchPresentation->bCombatOutcomeShown && MatchPresentation->CombatStage.ShowsOutcome(NowMs())) {
    MatchPresentation->bCombatOutcomeShown = true;
    RefreshHud();
  }
  // R-02: one HUD rebuild when an effect line appears or its highlight ends.
  if (MatchPresentation->CombatStage.IsActive() && MatchPresentation->CombatStage.GetInput().Effects.Num() > 0) {
    const int32 Key = MatchPresentation->CombatStage.EffectLinesShown(NowMs()) * 64 + MatchPresentation->CombatStage.HighlightedEffectLine(NowMs()) + 1;
    if (Key != MatchPresentation->CombatEffectHudKey) {
      MatchPresentation->CombatEffectHudKey = Key;
      RefreshHud();
    }
  } else {
    MatchPresentation->CombatEffectHudKey = -1;
  }
  RunPresentationCatchup(nullptr);  // R-03: the lag rule on the game clock
}

void AS08FlowGameMode::RunPresentationCatchup(const FS08Snapshot* Applied) {
  const int64 Now = NowMs();
  MatchPresentation->PresentationCatchup.Track(MatchPresentation->CombatStage.IsActive() ? MatchPresentation->CombatStage.GetSeq() : -1, Now);
  if (MatchPresentation->PresentationCatchup.GetStagedSeq() < 0) return;
  FS09CatchupDecision Decision;
  if (Applied) {
    const bool bCombatOpen = Applied->Phase == TEXT("COMBAT") || Applied->Phase == TEXT("COMBAT_RESOLVE");
    Decision = MatchPresentation->PresentationCatchup.OnApplied(Applied->SequenceNumber, Now, Applied->Phase == TEXT("GAME_OVER"),
                                             bCombatOpen);
  } else {
    Decision = MatchPresentation->PresentationCatchup.Tick(Now);
  }
  if (!Decision.IsSet()) return;
  TArray<FString> Lines;
  TArray<FS09CombatStageEvent> Events;
  bool bApplied = false;
  if (Decision.Action == ES09CatchupAction::Cut) {
    // The instant result (the same Cut as a replacing result): the held HP / fall are released now.
    bApplied = MatchPresentation->CombatStage.IsActive();
    MatchPresentation->CombatStage.Cut(Now, TEXT("catchup"), MatchPresentation->CueDispatcher, Lines, Events);
  } else {
    // The short version: the remaining holds go like a player's skip (F-01); the blow still plays.
    bApplied = MatchPresentation->CombatStage.Skip(Now, TEXT("catchup"), MatchPresentation->CueDispatcher, Lines, Events);
  }
  WriteCueLines(Lines);
  FS08Trace::Write(Decision.TraceLine(Now, bApplied));
  RunCombatEvents(Events);
  if (MatchPresentation->CombatStage.IsActive() && MatchPresentation->CombatStage.ShowsOutcome(Now) && !MatchPresentation->bCombatOutcomeShown) {
    MatchPresentation->bCombatOutcomeShown = true;
    RefreshHud();
  }
}

bool AS08FlowGameMode::TryCombatSkip() {
  // The result screen owns L / Enter (GD-036): a staging behind it plays out without a skip. DE-019: until the
  // screen shows (the hero's death plays out first) the staging of the killing blow can still be skipped.
  if (!MatchPresentation->CombatStage.IsSkippable(NowMs()) || IsResultScreenShown()) return false;
  auto* PC = GetWorld() ? GetWorld()->GetFirstPlayerController() : nullptr;
  if (!PC || ArtView.IsValid()) return false;
  // 01 F-01: a click on the field, Space or Enter zero the remaining holds; HUD buttons keep their own action
  // (a press on a HUD element never reaches the viewport keys).
  const TCHAR* Source = nullptr;
  if (PC->WasInputKeyJustPressed(EKeys::LeftMouseButton) && ViewportHasFocus() && !HudPress->IsPressed()) {
    Source = TEXT("click");
  } else if (PC->WasInputKeyJustPressed(EKeys::SpaceBar)) {
    Source = TEXT("space");
  } else if (PC->WasInputKeyJustPressed(EKeys::Enter)) {
    Source = TEXT("enter");
  }
  if (!Source) return false;
  TArray<FString> Lines;
  TArray<FS09CombatStageEvent> Events;
  const bool bSkipped = MatchPresentation->CombatStage.Skip(NowMs(), Source, MatchPresentation->CueDispatcher, Lines, Events);
  WriteCueLines(Lines);
  RunCombatEvents(Events);
  if (bSkipped) {
    MatchPresentation->CombatSkipFrame = GFrameCounter;
    FS08Trace::Write(FString::Printf(TEXT("INPUT combat-skip src=%s seq=%d"), Source, MatchPresentation->CombatStage.GetSeq()));
    if (MatchPresentation->CombatStage.ShowsOutcome(NowMs()) && !MatchPresentation->bCombatOutcomeShown) {
      MatchPresentation->bCombatOutcomeShown = true;
      RefreshHud();
    }
  }
  return bSkipped;
}

void AS08FlowGameMode::RunCombatEvents(const TArray<FS09CombatStageEvent>& Events) {
  const FS09CombatStageInput& In = MatchPresentation->CombatStage.GetInput();
  for (const FS09CombatStageEvent& Event : Events) {
    AudioOnCombatEvent(Event);  // AU-S4: flips, effect bells, slam, lunge whoosh, block, combat end
    FiguresOnCombatEvent(Event);  // AN-24 / AN-25 (ВР-06): face, the deferred snap, the no-clip return
    S08FxAbilityOnCombatEvent(Event);  // VS-6 FX-28 / FX-32: Arthur's boost - CUE-014 + the arc at the flip
    const bool bAllowKinetic = !bBench && !S08IconMotion::IsReducedMotion() && CombatSpeedMul() > 0.0f;
    auto AttackWorldDir = [this, &In]() -> FVector {
      if (!BoardActor) return FVector(1.0f, 0.0f, 0.0f);
      const AS08FighterActor* A = BoardActor->FindFighterActor(In.AttackerId);
      const AS08FighterActor* T = BoardActor->FindFighterActor(In.TargetId);
      if (A && T) {
        const FVector D = (T->GetActorLocation() - A->GetActorLocation()).GetSafeNormal2D();
        if (!D.IsNearlyZero()) return D;
      }
      return FVector(1.0f, 0.0f, 0.0f);
    };
    switch (Event.Type) {
      case ES09CombatEvent::Lunge:
        // CUE-011 intro: the attacker's LungeAttack after the slam + the pause "score" (01 F-03). DE-025 (SD-49): at
        // the animation speed (play rate 1 / speed); speed "none" plays no clip - the contact is this frame.
        if (BoardActor && MatchPresentation->CombatStage.LungePlayRate() > 0.0f) {
          BoardActor->NotifyFighterAnimEvent(In.AttackerId, S08HeroesV2::EEvent::Attack, In.Seq,
                                             MatchPresentation->CombatStage.LungePlayRate());
          if (bAllowKinetic) {
            BoardActor->PlayFighterKineticImpulse(In.AttackerId, AttackWorldDir(), 10.0f, 0.18f);
          }
        }
        break;
      case ES09CombatEvent::HitReact:
        PresentHit(In.TargetId, In.Seq, MatchPresentation->CombatStage.GetHitTintMs(), Event.AtMs);
        if (bAllowKinetic) {
          const FVector Dir = AttackWorldDir();
          if (BoardActor) {
            const float RecoilUU = (In.bLethal || In.Damage >= 5) ? 26.0f : (In.Damage >= 3 ? 20.0f : 13.0f);
            BoardActor->PlayFighterKineticImpulse(In.TargetId, Dir, RecoilUU, 0.26f);
          }
          if (BoardInput) {
            const float ShakeAmp = (In.bLethal || In.Damage >= 5) ? 18.0f : (In.Damage >= 3 ? 11.0f : 5.0f);
            const float ShakeDur = (In.bLethal || In.Damage >= 5) ? 0.40f : (In.Damage >= 3 ? 0.28f : 0.18f);
            BoardInput->TriggerImpactShake(ShakeAmp, ShakeDur, FVector2D(Dir.X, Dir.Y));
          }
        }
        break;
      case ES09CombatEvent::Minus:
        PresentDamageNumber(In.TargetId, In.Damage, In.Seq, MatchPresentation->CombatStage.MinusLifeMs() / 1000.0f);
        break;
      case ES09CombatEvent::Hp:
        RefreshShownFighters(true);
        break;
      case ES09CombatEvent::Fall:
        // DE-019: the figure falls now (contact + 450); NoteBoardDeaths stages its death under the combat's seq. A
        // fall released by a cut (Cut: the staging is already over, no `stage=fall` line) is a death at the snapshot.
        MatchPresentation->FallSeq = MatchPresentation->CombatStage.IsActive() ? In.Seq : -1;
        RefreshShownFighters(true);
        MatchPresentation->FallSeq = -1;
        break;
      case ES09CombatEvent::Block:
        S08FxBlock(In.TargetId, In.Seq);  // VS-6 F2 FX-23 (ВР-FX05): damage 0 - the cream rim of the target only
        if (BoardActor) {
          BoardActor->NotifyFighterAnimEvent(In.TargetId, S08HeroesV2::EEvent::Blocked, In.Seq, 1.0f);
          if (!bBench) {
            BoardActor->ShowDamageNumber(In.TargetId, UmWorldDamage::BlockSentinel, In.Seq,
                                         MatchPresentation->CombatStage.MinusLifeMs() / 1000.0f);
          }
          if (bAllowKinetic) {
            const FVector Dir = AttackWorldDir();
            BoardActor->PlayFighterKineticImpulse(In.TargetId, Dir, 5.0f, 0.13f);
            if (BoardInput) BoardInput->TriggerImpactShake(3.5f, 0.14f, FVector2D(Dir.X, Dir.Y));
          }
        }
        break;
      case ES09CombatEvent::End:
        S08FxCombatEnd(In.Seq);  // VS-6 F2 FX-25 (ВР-FX13): the heal of this combat shows at its end
        RefreshShownFighters(true);
        MatchPresentation->bCombatOutcomeShown = false;
        RefreshHud();
        break;
      default:  // AU-S4 sound-only events
        break;
    }
  }
}

void AS08FlowGameMode::BuildCombatStageHud() {
  if (!CombatEdgeLeft.IsValid() || !CombatEdgeRight.IsValid() || !CombatOutcomeBox.IsValid()) return;
  CombatEdgeLeft->ClearChildren();
  CombatEdgeRight->ClearChildren();
  CombatOutcomeBox->ClearChildren();
  RefreshUmCombat();  // VS-3 HB-30...HB-33: the UMG edges and centre (rollback -S08SlateHud=combat | combatcenter)
  if (UmCombatOnUmg() && UmCombatCenterOnUmg()) return;
  const int64 Now = NowMs();
  if (!Hud.bValid || IsResultScreenShown() || !MatchPresentation->CombatStage.ShowsCards(Now)) return;
  const FS09CombatStageInput& In = MatchPresentation->CombatStage.GetInput();
  const FS09CombatReveal& R = In.Reveal;
  // One card face: role, name, value, banner and the effect text (public after the reveal, 02 §4.5 / SD-27).
  auto CardPanel = [](const FString& Header, const FS09CardView* Card, const FString& ValueLine,
                      const FLinearColor& Accent) -> TSharedRef<SWidget> {
    TSharedRef<SVerticalBox> Box = SNew(SVerticalBox);
    Box->AddSlot().AutoHeight().Padding(0, 0, 0, 4)
        [SNew(STextBlock).Text(FText::FromString(Header))
             .Font(FCoreStyle::GetDefaultFontStyle("Bold", 13))
             .ColorAndOpacity(FSlateColor(Accent))];
    if (Card) {
      Box->AddSlot().AutoHeight()
          [SNew(STextBlock).Text(FText::FromString(Card->Name))
               .Font(FCoreStyle::GetDefaultFontStyle("Bold", 18))
               .WrapTextAt(236.0f)];
      Box->AddSlot().AutoHeight().Padding(0, 2)
          [SNew(STextBlock).Text(FText::FromString(ValueLine))
               .Font(FCoreStyle::GetDefaultFontStyle("Bold", 16))
               .ColorAndOpacity(FSlateColor(Accent))];
      if (!Card->BannerName.IsEmpty()) {
        Box->AddSlot().AutoHeight()
            [SNew(STextBlock).Text(FText::FromString(Card->BannerName))
                 .Font(FCoreStyle::GetDefaultFontStyle("Regular", 12))
                 .ColorAndOpacity(FSlateColor(FLinearColor(0.75f, 0.75f, 0.8f, 1.0f)))];
      }
      if (!Card->Text.IsEmpty()) {
        Box->AddSlot().AutoHeight().Padding(0, 6, 0, 0)
            [SNew(STextBlock).Text(FText::FromString(Card->Text))
                 .Font(FCoreStyle::GetDefaultFontStyle("Regular", 12))
                 .WrapTextAt(236.0f)];
      }
    } else {
      Box->AddSlot().AutoHeight()
          [SNew(STextBlock).Text(FText::FromString(TEXT("face-down card")))
               .Font(FCoreStyle::GetDefaultFontStyle("Italic", 14))];
    }
    return SNew(SBorder)
        .BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush"))
        .BorderBackgroundColor(FSlateColor(FLinearColor(0.02f, 0.025f, 0.05f, 0.92f)))
        .Padding(12.0f)
        [SNew(SBox).WidthOverride(260.0f)[Box]];
  };
  const FLinearColor AttackAccent(1.0f, 0.62f, 0.2f, 1.0f);
  const FLinearColor DefenseAccent(0.45f, 0.75f, 1.0f, 1.0f);
  const FLinearColor CrossRed(0.92f, 0.12f, 0.1f, 1.0f);
  const int32 Boost = R.AttackValue >= 0 && R.bAttackKnown ? R.AttackValue - R.Attack.AttackValue : 0;
  const FString AttackValue = R.bAttackKnown
                                  ? FString::Printf(TEXT("ATTACK %d%s"), R.Attack.AttackValue,
                                                    Boost > 0 ? *FString::Printf(TEXT(" + boost %d"), Boost) : TEXT(""))
                                  : FString();
  CombatEdgeLeft->AddSlot().AutoHeight()
      [CardPanel(FString::Printf(TEXT("ATTACK - %s"), *In.AttackerLabel), R.bAttackKnown ? &R.Attack : nullptr,
                 AttackValue, AttackAccent)];
  if (R.bNoDefense) {
    // SD-04: the red cross stamp of "no defense" comes with the reveal. Run I (AB-8): the accepted marker-x-stamp
    // (appear: the X stamps in 0 -> 1.08 -> 1, 200 ms) once per combat on one persistent widget - RefreshHud rebuilds
    // this panel; -S08CrossLegacy and the grey board keep the text X.
    TSharedRef<SWidget> Stamp = SNew(STextBlock).Text(FText::FromString(TEXT("X")))
                                    .Font(FCoreStyle::GetDefaultFontStyle("Bold", 54))
                                    .ColorAndOpacity(FSlateColor(CrossRed));
    if (OwnPortrait && TurnHudLook.bCrossGlyphs && GetWorld()) {
      if (!NoDefenseStamp) {
        NoDefenseStamp = CreateWidget<US08AnimatedIconWidget>(GetWorld(), US08AnimatedIconWidget::StaticClass());
        if (NoDefenseStamp && !NoDefenseStamp->SetIcon(FS08TurnHudLook::NoDefenseStampIcon, 64.0f, 64)) {
          NoDefenseStamp = nullptr;
        }
        if (NoDefenseStamp) NoDefenseStamp->SetVisibility(ESlateVisibility::HitTestInvisible);
      }
      if (NoDefenseStamp) {
        const FString Key = FString::Printf(TEXT("%d|%s"), In.Seq, *In.TargetId);
        if (Key != NoDefenseStampKey) {
          NoDefenseStampKey = Key;
          NoDefenseStamp->PlayAnim(TEXT("appear"));
          FS08Trace::Write(FString::Printf(TEXT("HUD-STAMP no-defense seq=%d target=%s icon=%s"), In.Seq,
                                           *In.TargetId, FS08TurnHudLook::NoDefenseStampIcon));
          // run I acceptance: the auto client frames the first stamp once its 200 ms appear has landed
          if (bAutoS09 && !S09ShotDir.IsEmpty() && ShotStampAtElapsed < 0.0f) ShotStampAtElapsed = Elapsed + 0.25f;
        }
        Stamp = NoDefenseStamp->TakeWidget();
      }
    }
    CombatEdgeRight->AddSlot().AutoHeight()
        [SNew(SBorder)
             .BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush"))
             .BorderBackgroundColor(FSlateColor(FLinearColor(0.02f, 0.025f, 0.05f, 0.92f)))
             .Padding(12.0f)
             [SNew(SBox).WidthOverride(260.0f)
                  [SNew(SVerticalBox) +
                   SVerticalBox::Slot().AutoHeight()
                       [SNew(STextBlock).Text(FText::FromString(FString::Printf(TEXT("DEFENSE - %s"), *In.TargetLabel)))
                            .Font(FCoreStyle::GetDefaultFontStyle("Bold", 13))
                            .ColorAndOpacity(FSlateColor(DefenseAccent))] +
                   SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(0, 4)[Stamp] +
                   SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center)
                       [SNew(STextBlock).Text(FText::FromString(TEXT("NO DEFENSE")))
                            .Font(FCoreStyle::GetDefaultFontStyle("Bold", 16))
                            .ColorAndOpacity(FSlateColor(CrossRed))]]]];
  } else {
    const bool bFace = R.bDefenseKnown;  // both cards turn within the first 320 ms of the flip
    CombatEdgeRight->AddSlot().AutoHeight()
        [CardPanel(FString::Printf(TEXT("DEFENSE - %s"), *In.TargetLabel), bFace ? &R.Defense : nullptr,
                   bFace ? FString::Printf(TEXT("DEFENSE %d"), R.Defense.DefenseValue) : FString(), DefenseAccent)];
  }
  // R-02 (F-01): the fired effect lines under the card that carries them - each appears with its 600 ms step and is
  // highlighted for its first 400 ms (x speed); the lines stay until the staging ends. Public on both seats.
  const int32 ShownLines = FMath::Min(MatchPresentation->CombatStage.EffectLinesShown(Now), In.Effects.Num());
  const int32 Highlighted = MatchPresentation->CombatStage.HighlightedEffectLine(Now);
  auto AddEffectLines = [&](const TSharedPtr<SVerticalBox>& Edge, bool bAttackerSide, const FLinearColor& Accent) {
    TSharedRef<SVerticalBox> Box = SNew(SVerticalBox);
    int32 Count = 0;
    for (int32 K = 0; K < ShownLines; ++K) {
      const FS09CombatEffectLine& Line = In.Effects[K];
      if (Line.bAttackerSide != bAttackerSide) continue;
      const bool bLit = K == Highlighted;
      const FString Label = Line.CardName.IsEmpty() ? Line.Text : FString::Printf(TEXT("%s: %s"), *Line.CardName,
                                                                                  *Line.Text);
      Box->AddSlot().AutoHeight().Padding(0, Count > 0 ? 4 : 0, 0, 0)
          [SNew(STextBlock).Text(FText::FromString(Label))
               .Font(FCoreStyle::GetDefaultFontStyle(bLit ? "Bold" : "Regular", 12))
               .ColorAndOpacity(FSlateColor(bLit ? Accent : FLinearColor(0.9f, 0.9f, 0.92f, 1.0f)))
               .WrapTextAt(236.0f)];
      ++Count;
    }
    if (Count == 0) return;
    Edge->AddSlot().AutoHeight().Padding(0, 6, 0, 0)
        [SNew(SBorder)
             .BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush"))
             .BorderBackgroundColor(FSlateColor(FLinearColor(0.02f, 0.025f, 0.05f, 0.92f)))
             .Padding(12.0f)
             [SNew(SBox).WidthOverride(260.0f)
                  [SNew(SVerticalBox) +
                   SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 4)
                       [SNew(STextBlock).Text(FText::FromString(TEXT("EFFECTS")))
                            .Font(FCoreStyle::GetDefaultFontStyle("Bold", 11))
                            .ColorAndOpacity(FSlateColor(Accent))] +
                   SVerticalBox::Slot().AutoHeight()[Box]]]];
  };
  AddEffectLines(CombatEdgeLeft, true, AttackAccent);
  AddEffectLines(CombatEdgeRight, false, DefenseAccent);
  if (UmCombatOnUmg()) {  // VS-3: -S08SlateHud=combatcenter keeps only the Slate outcome box
    CombatEdgeLeft->ClearChildren();
    CombatEdgeRight->ClearChildren();
  }
  if (!MatchPresentation->CombatStage.ShowsOutcome(Now)) return;
  // F-01: the slam "A vs D" and the outcome label from the slam to the end of CUE-011 (~1.5 s).
  const FString Score = FString::Printf(TEXT("%s  vs  %s"),
                                        R.AttackValue >= 0 ? *FString::Printf(TEXT("A %d"), R.AttackValue) : TEXT("A ?"),
                                        R.DefenseValue >= 0 ? *FString::Printf(TEXT("D %d"), R.DefenseValue) : TEXT("D ?"));
  const FString Outcome = MatchPresentation->CombatStage.AttackerWins()
                              ? FString::Printf(TEXT("%s WINS - %s -%d"), *In.AttackerLabel, *In.TargetLabel, In.Damage)
                              : FString(TEXT("DEFENSE HOLDS"));
  CombatOutcomeBox->AddSlot().AutoHeight()
      [SNew(SBorder)
           .BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush"))
           .BorderBackgroundColor(FSlateColor(FLinearColor(0.02f, 0.025f, 0.05f, 0.9f)))
           .Padding(FMargin(18.0f, 8.0f))
           [SNew(SVerticalBox) +
            SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center)
                [SNew(STextBlock).Text(FText::FromString(Score))
                     .Font(FCoreStyle::GetDefaultFontStyle("Bold", 22))] +
            SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center)
                [SNew(STextBlock).Text(FText::FromString(Outcome))
                     .Font(FCoreStyle::GetDefaultFontStyle("Bold", 18))
                     .ColorAndOpacity(FSlateColor(MatchPresentation->CombatStage.AttackerWins() ? AttackAccent : DefenseAccent))]]];
}

// ---- GD-034 combat commands -------------------------------------------------

void AS08FlowGameMode::BeginAttackDraft() {
  if (!Flow.IsValid()) return;
  FString Reason;
  if (!CommandUi.CanOpenAttackDraft(EffectiveSnapshot(), Reason)) {
    Toast = TEXT("attack draft blocked: ") + Reason;
    ToastUntil = Elapsed + 3.0f;
    RefreshHud();
    return;
  }
  CommandUi.CloseAttackAbilityPrompt();
  CommandUi.Mode = ES09CommandMode::AttackDraft;
  CommandUi.AttackAttackerId.Reset();
  CommandUi.AttackTargetId.Reset();
  CommandUi.AttackCardId.Reset();
  Toast = TEXT("attack draft open: click an own fighter with an enemy in range, pick a card (1-9)");
  ToastUntil = Elapsed + 4.0f;
  RefreshHud();
}

void AS08FlowGameMode::NoDefenseCommand() {
  if (!Flow.IsValid()) return;
  if (CommandUi.Mode != ES09CommandMode::CombatDefense) {
    Toast = TEXT("'no defense' is only legal while the defense window is yours");
    ToastUntil = Elapsed + 3.0f;
    RefreshHud();
    return;
  }
  // AUD-P0-23: server is authoritative for defense deadline; never hard-block locally on client OS clock skew.
  if (Flow->ResolveCombat()) {
    FS08Trace::Write(TEXT("NO-DEFENSE sent (defender closes the window)"));
    Toast = TEXT("no defense - resolving");
  } else {
    Toast = TEXT("no defense not sent - command gate blocked it (see trace)");
  }
  ToastUntil = Elapsed + 3.0f;
  RefreshHud();
}

void AS08FlowGameMode::ResolveCombatCommand() {
  if (!Flow.IsValid()) return;
  FString Reason;
  if (!CommandUi.CanResolveCombat(EffectiveSnapshot(), Reason)) {
    Toast = TEXT("resolve blocked: ") + Reason;
    ToastUntil = Elapsed + 3.0f;
    RefreshHud();
    return;
  }
  if (Flow->ResolveCombat()) {
    FS08Trace::Write(TEXT("RESOLVE sent"));
    Toast = TEXT("resolve sent");
  } else {
    Toast = TEXT("resolve not sent - command gate blocked it (see trace)");
  }
  ToastUntil = Elapsed + 3.0f;
  RefreshHud();
}

void AS08FlowGameMode::AfterAttackPick(ES09InputSource Source) {
  // SD-56 (02-ux-ui-spec §4.5, §5 S3->S5): the last pick of attacker / target / card IS the commit - the attack
  // goes without a separate confirm. Only an attacker whose hero ability boosts the attack (King Arthur) first
  // answers "add a BOOST?" - a deferred choice in the pending widget, without a timer.
  if (!Flow.IsValid() || CommandUi.Mode != ES09CommandMode::AttackDraft || CommandUi.IsAttackAbilityPromptOpen()) {
    return;
  }
  const FS08Snapshot& Snap = EffectiveSnapshot();
  FS09AttackCommand Command;
  FString Reason;
  if (!CommandUi.ConfirmAttack(Snap, MatchState.BoardModel, MatchState.Fighters, Command, Reason)) return; // not complete yet
  const TCHAR* Src = Source == ES09InputSource::Key ? TEXT("key") : TEXT("click");
  if (CommandUi.AttackAbilityAvailable(Snap, MatchState.Fighters)) {
    CommandUi.OpenAttackAbilityPrompt();
    FString AttackerName;
    for (const FS08BoardFighter& Entry : MatchState.Fighters) {
      if (Entry.Id == CommandUi.AttackAttackerId) AttackerName = Entry.Label;
    }
    FS08Trace::Write(FString::Printf(TEXT("ATTACK ability.prompt attacker=%s cards=%d timer=none src=%s"),
                                     *CommandUi.AttackAttackerId, CommandUi.AttackAbilityBoostCards(Snap).Num(), Src));
    Toast = FS09Reason::Make(TEXT("ms.ability.boost")).Arg(TEXT("fighterName"), AttackerName).Text();
    ToastUntil = Elapsed + 4.0f;
    RefreshHud();
    return;
  }
  FS08Trace::Write(FString::Printf(TEXT("ATTACK auto src=%s confirm=none"), Src));
  ConfirmCombat();
}

void AS08FlowGameMode::AttackWithoutAbilityBoostCommand() {
  if (!CommandUi.IsAttackAbilityPromptOpen()) return;
  CommandUi.AttackAbilityBoostCardId.Reset();
  FS08Trace::Write(TEXT("ATTACK ability.declined"));
  ConfirmCombat();
}

void AS08FlowGameMode::PlaySchemeCommand() {
  if (!Flow.IsValid()) return;
  // G toggles: an open picker closes WITHOUT sending anything (the manual
  // command NEVER auto-sends a card - the pre-fix behavior spent the first
  // playable scheme, i.e. the WRONG card when two were legal).
  if (CommandUi.Mode == ES09CommandMode::SchemeChoice) {
    CommandUi.CancelSchemeChoice();
    FS08Trace::Write(TEXT("SCHEME-DRAFT cancelled (G/Esc)"));
    Toast = TEXT("scheme choice cancelled");
    ToastUntil = Elapsed + 3.0f;
    RefreshHud();
    return;
  }
  const FS08Snapshot& Snap = EffectiveSnapshot();
  FString Reason;
  if (!CommandUi.CanOpenSchemeChoice(Snap, Reason)) {
    Toast = Reason;
    ToastUntil = Elapsed + 3.0f;
    RefreshHud();
    return;
  }
  const int32 Playable = CommandUi.CountPlayableSchemes(Snap, MatchState.Fighters);
  if (Playable <= 0) {
    Toast = TEXT("no playable scheme card in hand");
    ToastUntil = Elapsed + 3.0f;
    RefreshHud();
    return;
  }
  CommandUi.OpenSchemeChoice();
  FS08Trace::Write(FString::Printf(TEXT("SCHEME-DRAFT open (playable schemes: %d)"), Playable));
  Toast = TEXT("scheme choice: click or 1-9 picks the EXACT card; Enter plays it; G/Esc cancels");
  ToastUntil = Elapsed + 4.0f;
  RefreshHud();
}

void AS08FlowGameMode::ConfirmSchemeCommand() {
  if (!Flow.IsValid()) return;
  const FS08Snapshot& Snap = EffectiveSnapshot();
  FString InstanceId;
  FString Reason;
  if (!CommandUi.ConfirmScheme(Snap, MatchState.Fighters, InstanceId, Reason)) {
    // Stale/dead selection: report, clear the pick, KEEP the picker open so
    // the next pick is another explicit choice. A different card is NEVER
    // auto-sent (the review's wrong-card spend bug).
    CommandUi.SchemeCardId.Reset();
    FS08Trace::Write(TEXT("SCHEME-DRAFT rejected: ") + Reason);
    Toast = TEXT("scheme rejected: ") + Reason;
    ToastUntil = Elapsed + 4.0f;
    RefreshHud();
    return;
  }
  if (Flow->PlayScheme(InstanceId)) {
    FS08Trace::Write(TEXT("SCHEME sent"));
    NoteActionChosen(TEXT("scheme"));  // DE-023 (01 F-12): the slot stays marked until the server's answer
    CommandUi.Mode = ES09CommandMode::None;
    CommandUi.SchemeCardId.Reset();
    Toast = TEXT("scheme sent");
  } else {
    // Keep the picker open with the pick intact: the command was NOT sent, so
    // closing would silently eat the player's choice.
    Toast = TEXT("scheme not sent - command gate blocked it (see trace)");
  }
  ToastUntil = Elapsed + 3.0f;
  RefreshHud();
}

bool AS08FlowGameMode::ConfirmCombat() {
  if (!Flow.IsValid()) return false;
  const FS08Snapshot& Snap = EffectiveSnapshot();
  FString Reason;
  if (CommandUi.Mode == ES09CommandMode::AttackDraft) {
    FS09AttackCommand Command;
    if (!CommandUi.ConfirmAttack(Snap, MatchState.BoardModel, MatchState.Fighters, Command, Reason)) {
      Toast = TEXT("attack rejected: ") + Reason;
      ToastUntil = Elapsed + 3.0f;
      RefreshHud();
      return false;
    }
    // P1 regression (packaged run 2026-09-27): "ATTACK sent" must mean the
    // controller actually dispatched it - a gate-blocked attack used to log
    // "sent", flip the mode and stall the seat forever at seq1.
    const bool bSent = Flow->Attack(Command.AttackerFighterId, Command.CardInstanceId,
                                    Command.TargetFighterId, Command.AbilityBoostCardId);
    if (bSent) {
      // DE-020 (SD-56): ability= says whether the hero ability boost rode along (never the card identity).
      FS08Trace::Write(FString::Printf(TEXT("ATTACK sent ability=%s"),
                                       Command.AbilityBoostCardId.IsEmpty() ? TEXT("none") : TEXT("card")));
      NoteActionChosen(TEXT("attack"));  // DE-023 (01 F-12): the slot stays marked until the server's answer
      CommandUi.CloseAttackAbilityPrompt();
      Toast = TEXT("attack sent");
    } else {
      Toast = TEXT("attack not sent - command gate blocked it (see trace)");
    }
    ToastUntil = Elapsed + 3.0f;
    RefreshHud();
    return bSent;
  }
  if (CommandUi.Mode == ES09CommandMode::CombatDefense) {
    FS09DefenseCommand Command;
    if (!CommandUi.ConfirmDefense(Snap, MatchState.Fighters, Command, Reason)) {
      Toast = TEXT("defense rejected: ") + Reason;
      ToastUntil = Elapsed + 3.0f;
      RefreshHud();
      return false;
    }
    const bool bSent = Flow->PlayDefense(Command.CardInstanceId);
    if (bSent) {
      FS08Trace::Write(TEXT("DEFENSE sent"));
      Toast = TEXT("defense sent");
    } else {
      Toast = TEXT("defense not sent - command gate blocked it (see trace)");
    }
    ToastUntil = Elapsed + 3.0f;
    RefreshHud();
    return bSent;
  }
  if (CommandUi.Mode == ES09CommandMode::PendingChoice) {
    FS09PendingChoiceCommand Command;
    if (!CommandUi.ConfirmPendingChoice(Snap, false, Command, Reason)) {
      Toast = TEXT("choice rejected: ") + Reason;
      ToastUntil = Elapsed + 3.0f;
      RefreshHud();
      return false;
    }
    const bool bSent = Flow->ResolvePendingEffect(
        Command.EffectId, Command.FighterId, Command.bHasCell, Command.CellX, Command.CellY,
        Command.OptionIndex >= 0, Command.OptionIndex, Command.CardIds);
    if (bSent) {
      FS08Trace::Write(FString::Printf(TEXT("PEND-RESOLVE sent type=%s stage=%d id=%s"),
                                       *CommandUi.PendingChoice.Type,
                                       CommandUi.PendingChoice.Stage, *Command.EffectId));
      // DE-020 (SD-19): the answer is what the compact / toast form of this trigger pre-selects next time.
      PendingPresenter.Remember(CommandUi.PendingChoice, FS09PendingVariant::FromCommand(Command));
      AudioOnPendingAnswered(CommandUi.PendingChoice.Id, Command.FighterId, true, CommandUi.PendingChoice.Type);  // AU-S5
      Toast = TEXT("choice sent");
    } else {
      Toast = TEXT("choice not sent - command gate blocked it (see trace)");
    }
    ToastUntil = Elapsed + 3.0f;
    RefreshHud();
    return bSent;
  }
  if (CommandUi.Mode == ES09CommandMode::CombatResolve) {
    ResolveCombatCommand();
  }
  if (CommandUi.Mode == ES09CommandMode::SchemeChoice) {
    ConfirmSchemeCommand();
  }
  return false;
}
