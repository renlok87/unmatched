import type {
  GameState,
  PendingEffect,
  LastMovementMove,
  Position,
} from '../../models';
import {
  GamePhase,
  EffectTiming,
  EffectType,
  FighterType,
  getActionsRemaining,
} from '../../models';
import { fighterNameMatches } from '../../effects/card-effect-executor.service';
import { bannerAllows } from '../../validators/game-rules.validator';
import { isCellPassable, isLivingFighter } from '../../movement/traversal';
import { canonicalPath, computeReach, reachDistance } from '../../movement/canonical-path';
import { fogChoiceCells, fogPending, resolveFogSelection } from '../../engine/invisible-man';
import { applyTerminalState } from '../../engine/terminal-state';
import { applyDamagePacket, beowulfRage, changeRage, damageFighter, damageOrOfferArchers, playerBeowulf } from '../../engine/fighter-damage';
import { HYDE, JEKYLL, setJekyllForm } from '../../engine/jekyll-hyde';
import { reviveClone, WUKONG_SLUG } from '../../engine/wukong';
import { answerHamletQuestion } from '../../engine/hamlet';
import { hasGlamour, recoverGlamour } from '../../engine/titania';
import { resolveExpansionTurnChoice } from '../../engine/expansion-abilities';
import { isTrick, LOKI_TRICK_RECOVERY_OPTIONS, resolveTrickRecovery } from '../../engine/loki';
import { resolvePandoraChoice } from '../../engine/pandora';
import { addToCauldron, offerSistersSpell, queueSistersSpellTarget, sistersSpellEffects } from '../../engine/sisters';
import { validArcherDamage, yennengaDamagePending } from '../../engine/yennenga';
import { firstPendingPlacement, pendingDiscardSelection } from '../../effects/pending-targets';
import {
  type ActionContext,
  type ActionExecutorDeps,
  type ActionResult,
  type TurnLifecyclePort,
  actionNow,
  nextChoiceStepId,
  staleChoiceAnswer,
  withLastEffect,
  withLastMovement,
} from './action-handler.types';
import { resolveDeckTopPick, resolveRevealedCardChoice } from './pending-card-choices.handler';

export class PendingChoiceHandler {
  constructor(
    private readonly deps: ActionExecutorDeps,
    private readonly lifecycle: TurnLifecyclePort,
  ) {}

  async executeResolvePendingEffect(
    dto: {
      gameId: string;
      effectId: string;
      fighterId?: string;
      x?: number;
      y?: number;
      optionIndex?: number;
      cardIds?: string[];
      expectedSequenceNumber?: number;
    },
    context: ActionContext,
  ): Promise<ActionResult> {
    const stale = staleChoiceAnswer(dto.expectedSequenceNumber, context.currentState);
    if (stale) return stale;
    if (context.currentState.metadata.pendingManeuver || context.currentState.metadata.pendingHandDiscard) {
      return { success: false, error: 'Resolve the pending resource choice first', code: 'PENDING_CHOICE_OPEN' };
    }
    if (applyTerminalState(context.currentState).phase === GamePhase.GAME_OVER) {
      return { success: false, error: 'Game is already over', code: 'GAME_OVER' };
    }
    try {
      const { userId, currentState } = context;
      const pending = (currentState.metadata.pendingEffects ?? []).find(
        (p) => p.id === dto.effectId,
      );
      if (!pending) {
        return {
          success: false,
          error: 'Отложенный эффект не найден (протух или уже резолвлен)',
          code: 'STATE_CHANGED',
        };
      }
      if (currentState.metadata.pendingEffects?.[0]?.id !== pending.id) {
        return { success: false, error: 'Resolve the first pending choice first', code: 'STATE_CHANGED' };
      }
      if (pending.playerId !== userId) {
        return { success: false, error: 'Этот выбор принадлежит другому игроку' };
      }

      if (pending.type === 'CHOOSE_ONE') {
        return this.resolveChooseOne(pending, dto.optionIndex, context);
      }
      if (pending.type === 'TARGET_FIGHTER') {
        return this.resolveTargetFighter(pending, dto.fighterId, context);
      }
      if (pending.type === 'DISCARD_CARDS') {
        return this.resolveDiscardCards(pending, dto.cardIds, context);
      }
      if (pending.type === 'BOOST_CHOICE') {
        return this.resolveBoostChoice(pending, dto.cardIds, context);
      }
      if (pending.type === 'CHOOSE_SPACE') {
        return this.resolveChooseSpace(pending, dto.x, dto.y, context);
      }
      if (pending.type === 'DECK_TOP_PICK') {
        return resolveDeckTopPick(pending, dto.cardIds, context, this.lifecycle);
      }
      if (pending.type === 'REVEALED_CARD_CHOICE') {
        return resolveRevealedCardChoice(pending, dto.cardIds ?? [], context, this.deps, this.lifecycle);
      }

      if (!dto.fighterId || dto.x === undefined || dto.y === undefined) {
        return { success: false, error: 'MOVE/PLACE требует fighterId, x, y' };
      }

      const fighter = currentState.fighters.find((f) => f.id === dto.fighterId);
      if (pending.fighterIds && !pending.fighterIds.includes(dto.fighterId)) {
        return {
          success: false,
          error: 'This fighter is not a target of the pending effect',
          code: 'PENDING_WRONG_FIGHTER',
        };
      }
      if (!fighter || (fighter.health <= 0 && pending.restoreFullHealth !== true) || (fighter.isDefeated && pending.restoreFullHealth !== true)) {
        return {
          success: false,
          error: 'Боец не найден или повержен',
          code: fighter ? 'FIGHTER_DEFEATED' : 'FIGHTER_NOT_FOUND',
        };
      }

      if (!pending.anyOwner &&
          (pending.targetsOpponent ? fighter.ownerId === userId : fighter.ownerId !== userId)) {
        return { success: false, error: 'Эффект двигает не этого бойца', code: 'PENDING_WRONG_FIGHTER' };
      }

      if (pending.fighterName && !bannerAllows(pending.fighterName, fighter) && !fighterNameMatches(fighter.name, pending.fighterName)) {
        return {
          success: false,
          error: `Эффект двигает только «${pending.fighterName}» (выбран ${fighter.name})`,
          code: 'PENDING_WRONG_FIGHTER',
        };
      }

      const target = { x: dto.x, y: dto.y };
      if (
        target.x < 0 ||
        target.y < 0 ||
        target.x >= currentState.boardState.width ||
        target.y >= currentState.boardState.height
      ) {
        return { success: false, error: 'Клетка вне доски', code: 'INVALID_POSITION' };
      }
      const cell = currentState.boardState.cells[target.y]?.[target.x];
      if (!isCellPassable(cell)) {
        return { success: false, error: 'Клетка непроходима', code: 'INVALID_POSITION' };
      }
      const occupied = currentState.fighters.some(
        (f) => f.id !== fighter.id && isLivingFighter(f) && f.position.x === target.x && f.position.y === target.y,
      );
      if (occupied) {
        return { success: false, error: 'Клетка занята', code: 'POSITION_OCCUPIED' };
      }
      if (pending.type === 'PLACE' && pending.anchor &&
          !await this.deps.adjacencyService.isAdjacent(currentState, pending.anchor, target)) {
        return { success: false, error: 'Клетка должна быть смежной', code: 'PLACE_NOT_ADJACENT' };
      }

      const from = { x: fighter.position.x, y: fighter.position.y };
      const staysInPlace = target.x === from.x && target.y === from.y;
      if (!staysInPlace && fighter.effects.some(effect => effect.type === 'immobilized')) {
        return { success: false, error: 'Боец обездвижен до конца хода', code: 'FIGHTER_IMMOBILIZED' };
      }
      let trailPath: Position[] = [];
      if (pending.type === 'PLACE' && !staysInPlace) trailPath = [{ x: target.x, y: target.y }];

      if (pending.type === 'MOVE') {
        if (!staysInPlace) {
          const allowance = pending.value ?? 1;
          const reach = computeReach(currentState, fighter.id, allowance, {
            passThroughEnemies: Boolean(pending.canPassThroughEnemies),
            passThroughEnemySidekicks: pending.canPassThroughEnemySidekicks,
          });
          if (reachDistance(reach, target) === undefined) {
            return {
              success: false,
              error: `До клетки (${target.x}, ${target.y}) не добраться за ${allowance} шаг(ов)`,
              code: 'NOT_ENOUGH_MOVEMENT',
            };
          }
          trailPath = canonicalPath(reach, currentState, target) ?? [];
        }
      }
      if (pending.zoneFighterId || pending.zoneFighterName) {
        const zoneAnchor = pending.zoneFighterId
          ? currentState.fighters.find((f) => f.id === pending.zoneFighterId)
          : currentState.fighters.find((f) =>
              (pending.type !== 'PLACE' || f.ownerId === pending.playerId) && fighterNameMatches(f.name, pending.zoneFighterName!),
            );
        if (!zoneAnchor || !this.deps.adjacencyService.isInSameZone(currentState, zoneAnchor.position, target)) {
          return {
            success: false,
            error: `Клетка должна быть в зоне «${pending.zoneFighterName ?? zoneAnchor?.name ?? ''}»`,
            code: 'PLACE_OUTSIDE_ZONE',
          };
        }
      }
      if (pending.allowedCells && !pending.allowedCells.some(c => c.x === target.x && c.y === target.y)) {
        return { success: false, error: 'Эта клетка не входит в допустимые цели', code: 'PLACE_OUTSIDE_ZONE' };
      }
      const combat = currentState.metadata.combatInfo;
      if (pending.reviveAsAttacker && (!combat || !fighter.isDefeated)) {
        return { success: false, error: 'Возвращение лучника больше недоступно', code: 'STATE_CHANGED' };
      }
      const summon = pending.wukongSummon;
      const replacesHero = summon?.replacesHero === true;
      if (summon) {
        const hero = currentState.fighters.find(candidate => candidate.id === summon.heroId);
        const clone = currentState.fighters.find(candidate => candidate.id === summon.cloneId);
        const valid = hero && hero.ownerId === userId && hero.heroSlug === WUKONG_SLUG &&
          hero.type === FighterType.HERO && isLivingFighter(hero) &&
          clone && clone.ownerId === userId && clone.heroSlug === WUKONG_SLUG &&
          clone.type === FighterType.MINION && !isLivingFighter(clone) &&
          (replacesHero ? fighter.id === hero.id && !staysInPlace &&
            this.deps.adjacencyService.isInSameZone(currentState, hero.position, target)
            : fighter.id === clone.id && currentState.currentTurnPlayerId === userId &&
              await this.deps.adjacencyService.isAdjacent(currentState, hero.position, target));
        if (!valid) {
          return { success: false, error: 'Призыв клона больше недоступен', code: 'STATE_CHANGED' };
        }
      }

      let newState: GameState = {
        ...currentState,
        sequenceNumber: currentState.sequenceNumber + 1,
        fighters: currentState.fighters.map((f) =>
          f.id === fighter.id
            ? summon && !replacesHero ? reviveClone(f, target)
            : pending.restoreFullHealth === true && f.isDefeated
              ? { ...f, position: target, health: f.maxHealth, isDefeated: false }
              : {
                  ...f, position: target, ...(pending.immobilizeAfterPlace && {
                    effects: [...f.effects, { type: 'immobilized', duration: 'turn' as const }],
                  }),
                }
            : replacesHero && f.id === summon?.cloneId ? reviveClone(f, from) : f,
        ),
        metadata: {
          ...currentState.metadata,
          ...(pending.reviveAsAttacker && combat && { combatInfo: { ...combat, attackerId: fighter.id } }),
          lastActionAt: new Date(),
          lastActionBy: userId,
          pendingEffects: (currentState.metadata.pendingEffects ?? []).filter(
            (p) => p.id !== pending.id,
          ),
        },
      };

      if (summon && !replacesHero) newState = applyDamagePacket(newState, summon.heroId, 1);

      if (pending.damagePerAdjacentAlly && !staysInPlace) {
        const adjacent = await Promise.all(newState.fighters.filter(candidate => candidate.id !== fighter.id &&
          candidate.ownerId === userId && isLivingFighter(candidate) &&
          fighterNameMatches(candidate.name, pending.damagePerAdjacentAlly!))
          .map(candidate => this.deps.adjacencyService.isAdjacent(newState, candidate.position, target)));
        const damage = adjacent.filter(Boolean).length;
        if (damage) newState = damageOrOfferArchers(newState, fighter.id, damage);
      }
      if (pending.damagePassed && !staysInPlace) {
        for (const candidate of newState.fighters) {
          if (candidate.ownerId !== userId && isLivingFighter(candidate) &&
              trailPath.some(c => c.x === candidate.position.x && c.y === candidate.position.y)) {
            newState = damageOrOfferArchers(newState, candidate.id, pending.damagePassed);
          }
        }
      }
      if (pending.damageAdjacentAfterPlace) {
        for (const candidate of newState.fighters) {
          if (candidate.id !== fighter.id && isLivingFighter(candidate) &&
              await this.deps.adjacencyService.isAdjacent(newState, target, candidate.position)) {
            newState = damageOrOfferArchers(newState, candidate.id, pending.damageAdjacentAfterPlace);
          }
        }
      }

      const trails: LastMovementMove[] = trailPath.length && (!summon || replacesHero)
        ? [{ order: 0, fighterId: fighter.id, kind: pending.type === 'PLACE' ? 'PLACE' : 'MOVE', from, path: trailPath }]
        : [];
      newState = await this.lifecycle.applyMoveReactions(currentState, newState, trails);
      newState = await this.lifecycle.drainAfterChoice(newState, context);
      if (!summon || replacesHero) {
        newState = withLastMovement(newState, {
          playerId: userId,
          source: 'EFFECT',
          sourceRef: pending.id,
          boost: null,
          moves: trails,
        });
      }

      return {
        success: true,
        gameState: newState,
        metadata: {
          action: 'resolvePendingEffect',
          performedAt: new Date(),
          performedBy: userId,
          sequenceNumber: newState.sequenceNumber,
          effectText: pending.text,
        },
      };
    } catch (error) {
      this.deps.logger.error(`Ошибка resolvePendingEffect: ${error}`);
      return {
        success: false,
        error: error instanceof Error ? error.message : 'Unknown error',
      };
    }
  }

  async executeDeclinePendingEffect(
    dto: { gameId: string; effectId: string; expectedSequenceNumber?: number },
    context: ActionContext,
  ): Promise<ActionResult> {
    const { currentState, userId } = context;
    const stale = staleChoiceAnswer(dto.expectedSequenceNumber, currentState);
    if (stale) return stale;
    if (currentState.metadata.pendingManeuver || currentState.metadata.pendingHandDiscard) {
      return { success: false, error: 'Resolve the pending resource choice first' };
    }
    if (applyTerminalState(currentState).phase === GamePhase.GAME_OVER) {
      return { success: false, error: 'Game is already over' };
    }
    const pending = (currentState.metadata.pendingEffects ?? []).find(
      (p) => p.id === dto.effectId,
    );
    if (!pending) {
      return {
        success: false,
        error: 'Отложенный эффект не найден (протух или уже резолвлен)',
        code: 'STATE_CHANGED',
      };
    }
    if (currentState.metadata.pendingEffects?.[0]?.id !== pending.id) {
      return { success: false, error: 'Resolve the first pending choice first', code: 'STATE_CHANGED' };
    }
    if (pending.playerId !== userId) {
      return { success: false, error: 'Этот выбор принадлежит другому игроку' };
    }
    if (!pending.optional) {
      return { success: false, error: 'Этот выбор обязателен — его нельзя отклонить' };
    }

    let newState: GameState = {
      ...currentState,
      sequenceNumber: currentState.sequenceNumber + 1,
      metadata: {
        ...currentState.metadata,
        lastActionAt: new Date(),
        lastActionBy: userId,
        pendingEffects: (currentState.metadata.pendingEffects ?? []).filter(
          (p) => p.id !== pending.id,
        ),
      },
    };
    if (pending.declineDraw) {
      newState = await this.deps.deckManagement.drawCards(newState, pending.declineDraw.playerId, pending.declineDraw.count);
    }
    if (pending.declineFogPlayerId && pending.effectContext?.fighterId) {
      const fog = fogPending(newState, `${pending.id}-fog`, pending.declineFogPlayerId,
        { mode: 'source', fighterId: pending.effectContext.fighterId, all: true }, true);
      if (fog) {
        newState = {
          ...newState,
          metadata: { ...newState.metadata, pendingEffects: [fog, ...(newState.metadata.pendingEffects ?? [])] },
        };
      }
    }
    if (pending.declineChoice) {
      newState = {
        ...newState,
        metadata: {
          ...newState.metadata,
          pendingEffects: [pending.declineChoice, ...(newState.metadata.pendingEffects ?? [])],
        },
      };
    }
    if (pending.ignoreDefenseOnDecline) {
      const chain = currentState.metadata.combatEffectContinuation;
      if (chain?.stage !== 'ON_REVEAL') return { success: false, error: 'Бой больше не ждёт сброса', code: 'STATE_CHANGED' };
      newState = {
        ...newState,
        metadata: {
          ...newState.metadata,
          combatEffectContinuation: { ...chain, finalDefense: 0, defenseValueLocked: true, ignoreDefense: true },
        },
      };
    }
    if (pending.declineOpposingValue) {
      const chain = currentState.metadata.combatEffectContinuation;
      const combat = currentState.metadata.combatInfo;
      if (!chain || !combat) return { success: false, error: 'Выбор больше недоступен', code: 'STATE_CHANGED' };
      const delta = pending.declineOpposingValue.delta;
      const isDefender = combat.defenderId === userId;
      const continuation = isDefender ? {
        ...chain, finalDefense: chain.defenseValueLocked
          ? chain.finalDefense : Math.max(0, chain.finalDefense + delta),
      } : {
        ...chain, finalAttack: chain.attackValueLocked ? chain.finalAttack : Math.max(0, chain.finalAttack + delta),
      };
      newState = { ...newState, metadata: { ...newState.metadata, combatEffectContinuation: continuation } };
    }
    if (pending.reviveAsAttacker) {
      newState = { ...newState, metadata: { ...newState.metadata, actionsRemaining: getActionsRemaining(newState) + 1 } };
    }
    if (pending.cardChoice === 'DISCARD_SELECTED_OR_DAMAGE') {
      const card = pending.revealedCards?.[0];
      const stillInHand = card && currentState.handZones[userId]?.cards.some(candidate => candidate.id === card.id);
      if (stillInHand && pending.cardOwnerId === userId) {
        const fighters = newState.fighters.map(fighter => fighter.ownerId === userId &&
          [FighterType.HERO, FighterType.HUGE].includes(fighter.type) ? damageFighter(fighter, card.boostValue ?? 0) : fighter);
        newState = await this.deps.abilityRegistry.triggerNewDefeats(newState, { ...newState, fighters });
      }
    }
    newState = await this.lifecycle.drainAfterChoice(newState, context);

    return {
      success: true,
      gameState: newState,
      metadata: {
        action: 'declinePendingEffect',
        performedAt: new Date(),
        performedBy: userId,
        sequenceNumber: newState.sequenceNumber,
        effectText: pending.text,
      },
    };
  }

  async buildSystemPendingFallback(
    pending: PendingEffect,
    state: GameState,
  ): Promise<{
    fighterId?: string;
    x?: number;
    y?: number;
    optionIndex?: number;
    cardIds?: string[];
  } | null> {
    switch (pending.type) {
      case 'CHOOSE_ONE': {
        if (pending.lokiRecoveryCardId) return { optionIndex: LOKI_TRICK_RECOVERY_OPTIONS[0].index };
        if (!(pending.options?.length)) return null;
        return { optionIndex: 0 };
      }
      case 'TARGET_FIGHTER': {
        const candidates = pending.targetFighterIds
          ? state.fighters.filter((f) => pending.targetFighterIds!.includes(f.id))
          : [...state.fighters];
        const target = candidates.find((f) => isLivingFighter(f));
        return target ? { fighterId: target.id } : null;
      }
      case 'DISCARD_CARDS': {
        const hand = state.handZones[pending.playerId]?.cards ?? [];
        const { cards, count } = pendingDiscardSelection(hand, pending);
        if ((pending.discardForValue && count === 0) || cards.length < count) return null;
        return { cardIds: cards.slice(0, count).map(card => card.id) };
      }
      case 'BOOST_CHOICE': {
        return null;
      }
      case 'DECK_TOP_PICK': {
        const revealed = pending.revealedCards ?? [];
        if ((pending.mode ?? 'PICK') === 'PICK') {
          const need = pending.value ?? 2;
          if (revealed.length < need) return null;
          return { cardIds: revealed.slice(0, need).map((c) => c.id) };
        }
        return { cardIds: revealed.map((c) => c.id) };
      }
      case 'REVEALED_CARD_CHOICE': {
        const handIds =
          (pending.cardChoice === 'STACK_FROM_HAND' || pending.cardChoice === 'BOTTOM_AND_DRAW') &&
          pending.cardOwnerId
            ? new Set((state.handZones[pending.cardOwnerId]?.cards ?? []).map((card) => card.id))
            : undefined;
        const revealed = (pending.revealedCards ?? []).filter(
          (card) =>
            (!pending.selectableCardIds || pending.selectableCardIds.includes(card.id)) &&
            (!handIds || handIds.has(card.id)),
        );
        const count = pending.value ?? 1;
        if (revealed.length < count) return null;
        return { cardIds: revealed.slice(0, count).map((card) => card.id) };
      }
      case 'CHOOSE_SPACE': {
        if (pending.fogChoice) return fogChoiceCells(state, pending.fogChoice)[0] ?? null;
        if (pending.stage !== 2) {
          const anchor = state.fighters.find((f) =>
            fighterNameMatches(f.name, pending.zoneFighterName ?? ''),
          );
          if (!anchor) return null;
          const cell = await this.firstFreePassableCell(state, (pos) =>
            this.deps.adjacencyService.isInSameZone(state, anchor.position, pos),
          );
          return cell ? { x: cell.x, y: cell.y } : null;
        }
        const anchor = pending.anchor!;
        const cell = await this.firstFreePassableCell(state, (pos) =>
          this.deps.adjacencyService.isAdjacent(state, anchor, pos),
        );
        return cell ? { x: cell.x, y: cell.y } : null;
      }
      case 'PLACE':
        return firstPendingPlacement(state, pending, this.deps.adjacencyService);
      case 'MOVE': {
        const fighter = this.pickFallbackFighter(pending, state);
        if (!fighter) return null;
        return { fighterId: fighter.id, x: fighter.position.x, y: fighter.position.y };
      }
      default:
        return null;
    }
  }

  private pickFallbackFighter(pending: PendingEffect, state: GameState) {
    const candidates = pending.fighterIds
      ? state.fighters.filter((f) => pending.fighterIds!.includes(f.id))
      : [...state.fighters];
    for (const f of candidates) {
      const dead = f.health <= 0 || f.isDefeated;
      if (dead && pending.restoreFullHealth !== true) continue;
      if (
        !pending.anyOwner &&
        (pending.targetsOpponent ? f.ownerId === pending.playerId : f.ownerId !== pending.playerId)
      ) {
        continue;
      }
      if (pending.fighterName && !bannerAllows(pending.fighterName, f) && !fighterNameMatches(f.name, pending.fighterName)) continue;
      return f;
    }
    return undefined;
  }

  private async firstFreePassableCell(
    state: GameState,
    predicate: (pos: { x: number; y: number }) => boolean | Promise<boolean>,
  ): Promise<{ x: number; y: number } | null> {
    for (let y = 0; y < state.boardState.height; y++) {
      for (let x = 0; x < state.boardState.width; x++) {
        const cell = state.boardState.cells[y]?.[x];
        if (!isCellPassable(cell)) continue;
        const occupied = state.fighters.some(
          (f) => isLivingFighter(f) && f.position.x === x && f.position.y === y,
        );
        if (occupied) continue;
        if (!(await predicate({ x, y }))) continue;
        return { x, y };
      }
    }
    return null;
  }

  private async resolveChooseOne(
    pending: PendingEffect,
    optionIndex: number | undefined,
    context: ActionContext,
  ): Promise<ActionResult> {
    const { userId, currentState } = context;
    if (pending.lokiRecoveryCardId) {
      const selected = LOKI_TRICK_RECOVERY_OPTIONS.find((option) => option.index === optionIndex);
      if (!selected) return { success: false, error: 'Выберите руку или верх колоды' };
      return this.resolveRosterChoice(pending, selected.index, context);
    }
    const options = pending.options ?? [];
    if (optionIndex === undefined || !Number.isInteger(optionIndex) || optionIndex < 0 || optionIndex >= options.length) {
      return {
        success: false,
        error: `Нужен валидный optionIndex (0..${Math.max(0, options.length - 1)})`,
      };
    }
    if (pending.numberChoice) {
      return this.resolveCardValueChoice(pending, optionIndex, context);
    }
    if (pending.jekyllFighterId || pending.yennengaDamage || pending.hamletQuestion || pending.sistersSpell
        || pending.hamletCycle || pending.glamourChoices || pending.sistersDeckTop || pending.cauldronRemedy
        || pending.expansionTurnChoice || pending.lokiInspect || pending.pandoraChoice) {
      return this.resolveRosterChoice(pending, optionIndex, context);
    }

    const chosenEffects = pending.optionEffects?.[optionIndex] ?? [];
    const applied = await this.deps.cardEffectExecutor.executeChosenEffects(
      currentState,
      chosenEffects,
      userId,
      pending.card,
      pending.effectContext,
      pending.id,
    );

    const remainingCount = (pending.chooseCount ?? 1) - 1;
    const restPending: PendingEffect[] =
      remainingCount > 0
        ? [
            {
              ...pending,
              id: nextChoiceStepId(pending.id),
              chooseCount: remainingCount,
              options: options
                .filter((_, i) => i !== optionIndex)
                .map((o, i) => ({ index: i, label: o.label })),
              optionEffects: (pending.optionEffects ?? []).filter((_, i) => i !== optionIndex),
            },
          ]
        : [];

    let newState: GameState = {
      ...applied.state,
      sequenceNumber: currentState.sequenceNumber + 1,
      metadata: {
        ...applied.state.metadata,
        lastActionAt: new Date(),
        lastActionBy: userId,
        pendingEffects: applied.state.phase === GamePhase.GAME_OVER ? [] : [
          ...(applied.state.metadata.pendingEffects ?? []).filter((p) => p.id !== pending.id),
          ...restPending,
        ],
      },
    };

    const combatProgress = newState.metadata.combatResolutionProgress;
    const stage = newState.metadata.combatEffectContinuation?.stage;
    if (combatProgress && stage) {
      const field = stage === 'ON_REVEAL' ? 'reveal' : stage === 'DURING_COMBAT' ? 'calculation' : 'after';
      const saved = combatProgress[field];
      if (saved) {
        newState = {
          ...newState,
          metadata: {
            ...newState.metadata,
            combatResolutionProgress: {
              ...combatProgress,
              [field]: {
                ...saved,
                appliedEffects: [...saved.appliedEffects, ...applied.appliedEffects],
                manualEffects: [...saved.manualEffects, ...applied.manualEffects],
              },
            },
          },
        };
      }
    }

    if (chosenEffects.some(effect => effect.type === EffectType.SWAP_HOUDINI_COMBATANTS)) {
      newState = await this.lifecycle.applyMoveReactions(currentState, newState);
    }
    newState = await this.lifecycle.drainAfterChoice(newState, context);

    return {
      success: true,
      gameState: newState,
      metadata: {
        action: 'resolvePendingEffect',
        performedAt: new Date(),
        performedBy: userId,
        sequenceNumber: newState.sequenceNumber,
        effectText: options[optionIndex].label,
        appliedEffects: applied.appliedEffects,
        manualEffects: applied.manualEffects,
      },
    };
  }

  private async resolveRosterChoice(pending: PendingEffect, index: number, context: ActionContext): Promise<ActionResult> {
    const { currentState: state, userId } = context;
    let changed: GameState = {
      ...state, sequenceNumber: state.sequenceNumber + 1,
      metadata: {
        ...state.metadata, lastActionAt: actionNow(context), lastActionBy: userId,
        pendingEffects: (state.metadata.pendingEffects ?? []).slice(1),
      },
    };
    if (pending.lokiInspect) {
      const { ownerId, cards, mode } = pending.lokiInspect;
      const hand = changed.handZones[ownerId];
      const picked = hand?.cards.find(card => card.id === cards[index] && card.id !== pending.effectContext?.card.id);
      if (!picked) return { success: false, error: 'Выбранной карты больше нет в руке', code: 'STATE_CHANGED' };
      if (mode === 'DISCARD') {
        changed = await this.deps.deckManagement.discardCard(changed, ownerId, picked.id, userId);
      } else {
        const effectContext = pending.effectContext;
        const chooserHand = changed.handZones[userId];
        if (!effectContext?.combat || !chooserHand) return { success: false, error: 'Бой завершён', code: 'STATE_CHANGED' };
        if (isTrick(picked)) {
          changed = {
            ...changed,
            handZones: {
              ...changed.handZones,
              [ownerId]: { ...hand, cards: hand.cards.filter(card => card.id !== picked.id) },
              [userId]: { ...chooserHand, cards: [...chooserHand.cards, { ...picked, isVisible: false }] },
            },
          };
        }
        changed = (await this.deps.cardEffectExecutor.executeChosenEffects(changed, [{
          id: `${pending.id}:boost`, timing: EffectTiming.DURING_COMBAT, type: EffectType.MODIFY_VALUE,
          value: picked.boostValue ?? 0, text: picked.nameRu || picked.name,
        }], userId, effectContext.card, effectContext)).state;
      }
    } else if (pending.pandoraChoice) {
      const reveal = resolvePandoraChoice(changed, userId, pending.pandoraChoice, index);
      if (!reveal) return { success: false, error: 'Выбор ящика Пандоры уже завершён', code: 'STATE_CHANGED' };
      changed = (await this.deps.cardEffectExecutor.executeChosenEffects(reveal.state, reveal.effects, userId)).state;
      if (reveal.prompt && changed.phase !== GamePhase.GAME_OVER) {
        changed = {
          ...changed,
          metadata: {
            ...changed.metadata,
            pendingEffects: [...(changed.metadata.pendingEffects ?? []), reveal.prompt],
          },
        };
      }
    } else if (pending.lokiRecoveryCardId) {
      const answer = resolveTrickRecovery(changed, userId, pending.lokiRecoveryCardId, index);
      if (!answer) return { success: false, error: 'Карта уже недоступна', code: 'STATE_CHANGED' };
      changed = answer;
    } else if (pending.expansionTurnChoice) {
      const answer = resolveExpansionTurnChoice(changed, userId, pending.expansionTurnChoice, index);
      if (!answer) return { success: false, error: 'Выбор больше недоступен', code: 'STATE_CHANGED' };
      changed = answer;
    } else if (pending.cauldronRemedy) {
      if (index) {
        const cauldron = state.metadata.cauldrons?.[userId] ?? [];
        if (cauldron.length < index) return { success: false, error: 'В котле недостаточно карт', code: 'STATE_CHANGED' };
        changed = {
          ...changed,
          metadata: {
            ...changed.metadata,
            pendingEffects: [{
              id: `${pending.id}-cards`, type: 'REVEALED_CARD_CHOICE', playerId: userId, cardOwnerId: userId,
              cardChoice: 'DISCARD_FROM_CAULDRON', value: index, revealedCards: cauldron, text: 'Выберите карты для сброса из котла',
            }, ...(changed.metadata.pendingEffects ?? [])],
          },
        };
      }
    } else if (pending.sistersDeckTop) {
      const { ownerId, cardId, combatBoost } = pending.sistersDeckTop;
      const deck = changed.decks[ownerId];
      const card = deck?.drawPile[0];
      if (!card || card.id !== cardId) return { success: false, error: 'Верхняя карта изменилась', code: 'STATE_CHANGED' };
      if (!index) {
        changed = await this.deps.deckManagement.drawCards(changed, ownerId, 1);
      } else {
        changed = addToCauldron({
          ...changed,
          decks: {
            ...changed.decks,
            [ownerId]: { ...deck, drawPile: deck.drawPile.slice(1), topCard: deck.drawPile[1] },
          },
        }, ownerId, card);
        const chain = changed.metadata.combatEffectContinuation;
        if (combatBoost && chain?.stage === 'DURING_COMBAT') {
          const field = changed.metadata.combatInfo?.defenderId === ownerId ? 'finalDefense' : 'finalAttack';
          const locked = field === 'finalDefense' ? chain.defenseValueLocked : chain.attackValueLocked;
          if (!locked) {
            changed = {
              ...changed,
              metadata: {
                ...changed.metadata,
                combatEffectContinuation: { ...chain, [field]: chain[field] + (card.boostValue ?? 0) },
              },
            };
          }
        }
      }
    } else if (pending.glamourChoices) {
      const glamour = pending.glamourChoices[index];
      if (!glamour || !state.metadata.glamours?.[userId]?.discard.includes(glamour)) {
        return { success: false, error: 'Гламур больше недоступен', code: 'STATE_CHANGED' };
      }
      changed = recoverGlamour(changed, userId, glamour);
    } else if (pending.hamletCycle) {
      if (pending.hamletCycle === 'BOTTOM_COUNT' && index > 0) {
        const hand = changed.handZones[userId]?.cards ?? [];
        if (hand.length < index) return { success: false, error: 'В руке недостаточно карт', code: 'STATE_CHANGED' };
        changed = {
          ...changed,
          metadata: {
            ...changed.metadata,
            pendingEffects: [{
              id: `${pending.id}-cards`, type: 'REVEALED_CARD_CHOICE', playerId: userId, cardOwnerId: userId,
              cardChoice: 'BOTTOM_AND_DRAW', revealedCards: hand, value: index, text: 'Положите выбранные карты под колоду',
            }, ...(changed.metadata.pendingEffects ?? [])],
          },
        };
      } else {
        if (pending.hamletCycle === 'DRAW_COUNT') changed = await this.deps.deckManagement.drawCards(changed, userId, index);
        changed = { ...changed, metadata: { ...changed.metadata, actionsRemaining: getActionsRemaining(changed) + 1 } };
      }
    } else if (pending.sistersSpell) {
      const spell = pending.sistersSpell.indexes[index];
      if (!pending.sistersSpell.free) changed = { ...changed, metadata: { ...changed.metadata, cauldronSpellOwner: userId } };
      changed = (await this.deps.cardEffectExecutor.executeChosenEffects(changed, sistersSpellEffects(spell), userId)).state;
      if (changed.phase !== GamePhase.GAME_OVER) {
        changed = queueSistersSpellTarget(changed, userId, spell);
        if (pending.sistersSpell.left === 2) changed = offerSistersSpell(changed, userId, 1, spell);
      }
    } else if (pending.hamletQuestion) {
      const answer = answerHamletQuestion(changed, userId, index === 1);
      if (!answer) return { success: false, error: 'Выбор Гамлета больше недоступен', code: 'STATE_CHANGED' };
      changed = answer;
    } else if (pending.jekyllFighterId) {
      const form = pending.options?.[index]?.label;
      if ((form !== JEKYLL && form !== HYDE) || state.currentTurnPlayerId !== userId) {
        return { success: false, error: 'Form choice is no longer available', code: 'STATE_CHANGED' };
      }
      changed = setJekyllForm(changed, pending.jekyllFighterId, form);
    } else if (pending.yennengaDamage) {
      const packet = pending.yennengaDamage;
      const archerId = pending.damageArcherId;
      if (!archerId) return { success: false, error: 'Damage target is missing', code: 'STATE_CHANGED' };
      // UIBUG-007: if an intervening effect reduced the archer's HP or moved it out of zone after queuing,
      // clamp the requested allocation to the maximum still legal for this archer instead of rejecting with STATE_CHANGED.
      let allocation = index ? { ...packet.assigned, [archerId]: index } : (packet.assigned ?? {});
      if (!validArcherDamage(state, packet, allocation)) {
        let clamped = packet.assigned ?? {};
        for (let tryAmt = index - 1; tryAmt >= 1; --tryAmt) {
          const cand = { ...packet.assigned, [archerId]: tryAmt };
          if (validArcherDamage(state, packet, cand)) {
            clamped = cand;
            break;
          }
        }
        allocation = validArcherDamage(state, packet, clamped) ? clamped : {};
      }
      const next = yennengaDamagePending(changed, { ...packet, assigned: allocation, visited: [...(packet.visited ?? []), archerId] });
      if (next) {
        changed = { ...changed, metadata: { ...changed.metadata, pendingEffects: [next, ...(changed.metadata.pendingEffects ?? [])] } };
      } else if (packet.combat) {
        const progress = state.metadata.combatResolutionProgress;
        if (!progress || progress.damage) return { success: false, error: 'Combat damage was already assigned', code: 'STATE_CHANGED' };
        changed = {
          ...changed,
          metadata: {
            ...changed.metadata,
            combatResolutionProgress: { ...progress, archerDamage: allocation },
          },
        };
      } else {
        changed = await this.deps.abilityRegistry.triggerNewDefeats(state,
          applyDamagePacket(changed, packet.fighterId, packet.amount, allocation));
      }
    }
    const drained = await this.lifecycle.drainAfterChoice(changed, context);
    const abilityHero = pending.pandoraChoice === 'OPEN' ? 'pandora'
      : pending.expansionTurnChoice === 'blackbeard-action' && index === 1 ? 'blackbeard' : undefined;
    const gameState: GameState = abilityHero ? {
      ...drained,
      metadata: {
        ...drained.metadata,
        lastExpansionAbility: {
          heroSlug: abilityHero, playerId: userId, sequenceNumber: drained.sequenceNumber,
        },
      },
    } : drained;
    return {
      success: true, gameState, metadata: {
        action: 'resolvePendingEffect', performedAt: actionNow(context), performedBy: userId,
        sequenceNumber: gameState.sequenceNumber, effectText: pending.options?.[index]?.label,
      },
    };
  }

  private async resolveCardValueChoice(
    pending: PendingEffect,
    value: number,
    context: ActionContext,
  ): Promise<ActionResult> {
    const { userId, currentState: state } = context;
    let combat = state.metadata.combatInfo;
    let queue = (state.metadata.pendingEffects ?? []).slice(1);
    if (pending.numberChoice === 'PREDICT_ATTACK') {
      if (!combat?.defenseFaceUp || userId !== combat.defenderId || state.metadata.combatResolutionProgress) {
        return { success: false, error: 'Окно прогноза закрыто', code: 'STATE_CHANGED' };
      }
      combat = { ...combat, predictedAttackValue: value };
    } else {
      const opponent = pending.cardOwnerId;
      const hand = opponent ? state.handZones[opponent] : undefined;
      if (!opponent || !hand) return { success: false, error: 'Рука соперника недоступна', code: 'STATE_CHANGED' };
      const matching = hand.cards.filter(card => card.attackValue === value || card.defenseValue === value);
      const matched = matching.length > 0;
      if (hand.cards.length > 0) {
        queue = [{
          id: nextChoiceStepId(pending.id),
          type: 'REVEALED_CARD_CHOICE',
          playerId: matched ? opponent : userId,
          cardOwnerId: opponent,
          cardChoice: matched ? 'DISCARD_OWN_AND_DAMAGE_HERO' : 'INSPECT_OPPONENT_HAND',
          value: matched ? 1 : 0,
          revealedCards: matched ? matching : hand.cards,
          text: matched ? `Сбросьте карту со значением ${value}` : `В руке соперника нет карт со значением ${value}`,
        }, ...queue];
      }
    }
    const next = await this.lifecycle.drainAfterChoice({
      ...state,
      sequenceNumber: state.sequenceNumber + 1,
      metadata: {
        ...state.metadata, combatInfo: combat, pendingEffects: queue, lastActionAt: new Date(), lastActionBy: userId,
      },
    }, context);
    return {
      success: true,
      gameState: next,
      metadata: {
        action: 'resolvePendingEffect', performedAt: new Date(), performedBy: userId,
        sequenceNumber: next.sequenceNumber, effectText: pending.text,
      },
    };
  }

  private async resolveTargetFighter(
    pending: PendingEffect,
    fighterId: string | undefined,
    context: ActionContext,
  ): Promise<ActionResult> {
    const { userId, currentState } = context;
    if (!fighterId) {
      return { success: false, error: 'Нужен fighterId — цель урона' };
    }
    if (pending.targetFighterIds && !pending.targetFighterIds.includes(fighterId)) {
      return { success: false, error: 'Боец не входит в допустимые цели' };
    }
    const target = currentState.fighters.find((f) => f.id === fighterId);
    if (!target || !isLivingFighter(target)) {
      return { success: false, error: 'Цель не найдена или повержена' };
    }
    if (pending.swap) {
      const swap = pending.swap;
      const source = currentState.fighters.find(f => f.id === swap.fighterId && f.ownerId === userId);
      const combat = currentState.metadata.combatInfo;
      if (!source || !isLivingFighter(source) || source.id === target.id ||
          (swap.allyOnly && target.ownerId !== userId) ||
          (swap.redirectDefense && combat?.targetFighterId !== source.id) ||
          [source, target].some(f => f.effects.some(effect => effect.type === 'immobilized')) ||
          (swap.fromGlamour ? !hasGlamour(source, 'jealousy') || !hasGlamour(target, 'jealousy')
            : !await this.deps.adjacencyService.isAdjacent(currentState, source.position, target.position))) {
        return { success: false, error: 'Боец недоступен для обмена', code: 'STATE_CHANGED' };
      }
      const swapped: GameState = {
        ...currentState,
        sequenceNumber: currentState.sequenceNumber + 1,
        fighters: currentState.fighters.map(fighter => fighter.id === source.id
          ? { ...fighter, position: target.position }
          : fighter.id === target.id ? { ...fighter, position: source.position } : fighter),
        metadata: {
          ...currentState.metadata,
          lastActionAt: actionNow(context),
          lastActionBy: userId,
          pendingEffects: (currentState.metadata.pendingEffects ?? []).filter(effect => effect.id !== pending.id),
          ...(swap.redirectDefense && combat && { combatInfo: { ...combat, targetFighterId: target.id } }),
        },
      };
      const reacted = await this.lifecycle.applyMoveReactions(currentState, swapped);
      return { success: true, gameState: await this.lifecycle.drainAfterChoice(reacted, context) };
    }
    const damage = pending.damage ?? 0;
    const healed = (pending.heal ?? 0) > 0;
    const owner = pending.playerId;
    const pile = currentState.discardPiles[owner] ?? [];
    const hand = currentState.handZones[owner];
    let newState = damageOrOfferArchers({
      ...currentState,
      fighters: healed ? currentState.fighters.map(fighter => fighter.id === target.id
        ? { ...fighter, health: Math.min(fighter.maxHealth, fighter.health + pending.heal!) }
        : fighter) : currentState.fighters,
      sequenceNumber: currentState.sequenceNumber + 1,
      metadata: {
        ...currentState.metadata,
        lastActionAt: new Date(),
        lastActionBy: userId,
        pendingEffects: (currentState.metadata.pendingEffects ?? []).filter(
          (p) => p.id !== pending.id,
        ),
      },
    }, fighterId, damage);
    if (pending.healAttackerOnDamageId && newState.fighters.some(fighter => fighter.id === fighterId && fighter.health < target.health)) {
      newState = {
        ...newState,
        fighters: newState.fighters.map(fighter => fighter.id === pending.healAttackerOnDamageId && isLivingFighter(fighter)
          ? { ...fighter, health: Math.min(fighter.maxHealth, fighter.health + 1) } : fighter),
      };
    }
    const remainingTargets = (pending.targetFighterIds ?? []).filter(id => id !== fighterId);
    if ((pending.damageTargetsRemaining ?? 0) > 1 && remainingTargets.length) {
      newState = {
        ...newState,
        metadata: {
          ...newState.metadata,
          pendingEffects: [
            ...(newState.metadata.pendingEffects ?? []),
            {
              ...pending, id: `${pending.id}-${newState.sequenceNumber}`,
              targetFighterIds: remainingTargets, damageTargetsRemaining: pending.damageTargetsRemaining! - 1,
            },
          ],
        },
      };
    }
    const recovered = pending.recoverCardOnDefeatId && newState.fighters.find(f => f.id === fighterId)?.health === 0
      ? pile.find(card => card.id === pending.recoverCardOnDefeatId) : undefined;
    if (recovered && hand) {
      newState = {
        ...newState,
        handZones: {
          ...newState.handZones,
          [owner]: { ...hand, cards: [...hand.cards, { ...recovered, isVisible: true }] },
        },
        discardPiles: { ...newState.discardPiles, [owner]: pile.filter(card => card.id !== recovered.id) },
      };
    }

    newState = await this.deps.abilityRegistry.triggerNewDefeats(currentState, newState);
    const drawn = pending.drawAfterDamage ?? 0;
    if (drawn > 0 && newState.phase !== GamePhase.GAME_OVER) {
      newState = applyTerminalState(await this.deps.deckManagement.drawCards(newState, pending.playerId, drawn));
    }

    newState = await this.lifecycle.drainAfterChoice(newState, context);

    return {
      success: true,
      gameState: newState,
      metadata: {
        action: 'resolvePendingEffect',
        performedAt: new Date(),
        performedBy: userId,
        sequenceNumber: newState.sequenceNumber,
        effectText: pending.text,
        appliedEffects: [
          {
            success: true,
            effectId: pending.id,
            targetIds: [fighterId],
            valueApplied: damage,
            message: `DAMAGE ${damage} → ${target.name}`,
          },
          ...(drawn > 0
            ? [{
                success: true,
                effectId: `${pending.id}-draw`,
                targetIds: [pending.playerId],
                valueApplied: drawn,
                message: `DRAW ${drawn}`,
              }]
            : []),
        ],
      },
    };
  }

  private async resolveDiscardCards(
    pending: PendingEffect,
    cardIds: string[] | undefined,
    context: ActionContext,
  ): Promise<ActionResult> {
    const { userId, currentState } = context;
    const hand = currentState.handZones[userId]?.cards ?? [];
    const selected = cardIds ?? [];
    const requested = pending.value ?? 1;
    const limit = pending.optional ? requested : Math.min(requested, hand.length);
    const count = pending.discardForValue ? selected.length : limit;
    const recovered = pending.recoverCardAfterDiscardId
      ? (currentState.discardPiles[userId] ?? []).find(card => card.id === pending.recoverCardAfterDiscardId)
      : undefined;
    if (pending.recoverCardAfterDiscardId && !recovered) {
      return { success: false, error: 'Карта для возврата больше недоступна', code: 'STATE_CHANGED' };
    }
    if (
      !Array.isArray(selected) ||
      (pending.discardForValue && (count < 1 || count > limit)) ||
      selected.length !== count ||
      new Set(selected).size !== count ||
      selected.some(id => pending.selectableCardIds && !pending.selectableCardIds.includes(id)) ||
      selected.some((id) => !hand.some((c) => c.id === id))
    ) {
      return {
        success: false,
        error: `Выберите ровно ${count} карты (по instance id) из своей руки`,
      };
    }

    let next = currentState;
    for (const id of selected) {
      next = await this.deps.deckManagement.discardCard(next, userId, id, pending.discardCausedBy);
    }
    if (recovered) {
      const ownerHand = next.handZones[userId];
      next = {
        ...next,
        discardPiles: { ...next.discardPiles, [userId]: (next.discardPiles[userId] ?? []).filter(card => card.id !== recovered.id) },
        handZones: { ...next.handZones, [userId]: { ...ownerHand, cards: [...ownerHand.cards, { ...recovered, isVisible: true }] } },
      };
    }
    const gain = pending.gainActionsOnDiscard;
    if (gain) {
      if (next.currentTurnPlayerId !== userId) {
        return { success: false, error: 'Дополнительное действие больше недоступно', code: 'STATE_CHANGED' };
      }
      next = { ...next, metadata: { ...next.metadata, actionsRemaining: getActionsRemaining(next) + gain } };
    }
    if (pending.damageChoiceAfterDiscard) {
      next = {
        ...next,
        metadata: {
          ...next.metadata,
          pendingEffects: [pending.damageChoiceAfterDiscard, ...(next.metadata.pendingEffects ?? [])],
        },
      };
    }
    if (pending.discardForValue) {
      const chain = next.metadata.combatEffectContinuation;
      if (!chain || chain.stage !== 'DURING_COMBAT') return { success: false, error: 'Бой больше не ждёт сброса', code: 'STATE_CHANGED' };
      const attackSide = next.fighters.some(fighter => fighter.id === next.metadata.combatInfo?.attackerId && fighter.ownerId === userId);
      const field = attackSide ? 'finalAttack' : 'finalDefense';
      const locked = attackSide ? chain.attackValueLocked : chain.defenseValueLocked;
      next = {
        ...next,
        metadata: {
          ...next.metadata,
          combatEffectContinuation: { ...chain, [field]: chain[field] + (locked ? 0 : count * (pending.discardValuePerCard ?? 1)) },
        },
      };
    }

    let newState: GameState = {
      ...next,
      sequenceNumber: currentState.sequenceNumber + 1,
      metadata: {
        ...next.metadata,
        lastActionAt: new Date(),
        lastActionBy: userId,
        pendingEffects: (next.metadata.pendingEffects ?? []).filter(
          (p) => p.id !== pending.id,
        ),
      },
    };

    newState = await this.lifecycle.drainAfterChoice(newState, context);

    return {
      success: true,
      gameState: newState,
      metadata: {
        action: 'resolvePendingEffect',
        performedAt: new Date(),
        performedBy: userId,
        sequenceNumber: newState.sequenceNumber,
        effectText: pending.text,
        appliedEffects: [
          {
            success: true,
            effectId: pending.id,
            targetIds: [userId],
            valueApplied: count,
            message: `DISCARD ${count} (выбор сбрасывающего)`,
          },
        ],
      },
    };
  }

  private async resolveBoostChoice(
    pending: PendingEffect,
    cardIds: string[] | undefined,
    context: ActionContext,
  ): Promise<ActionResult> {
    const { userId, currentState } = context;
    const combatInfo = currentState.metadata.combatInfo;
    const continuation = currentState.metadata.combatEffectContinuation;
    if (!combatInfo || !continuation) {
      return { success: false, error: 'Нет боя — BOOST-выбор протух' };
    }
    const hand = currentState.handZones[userId]?.cards ?? [];
    if (
      !Array.isArray(cardIds) ||
      cardIds.length !== 1 ||
      new Set(cardIds).size !== 1 ||
      !hand.some((c) => c.id === cardIds[0])
    ) {
      return { success: false, error: 'Выберите ровно одну карту (instance id) из своей руки' };
    }
    const card = hand.find((c) => c.id === cardIds[0])!;
    if (isTrick(card)) return { success: false, error: 'Карты TRICK нельзя использовать для усиления' };
    const boost = card.boostValue ?? 0;
    const rageCost = pending.rageCost ?? 0;
    const beowulf = rageCost ? playerBeowulf(currentState, userId) : undefined;
    if (rageCost && (!beowulf || beowulfRage(beowulf) < rageCost)) {
      return { success: false, error: 'Недостаточно ярости для усиления' };
    }

    let next = await this.deps.deckManagement.discardCard(currentState, userId, card.id);
    if (rageCost) next = changeRage(next, userId, -rageCost);

    const attackerOwner = currentState.fighters.find((f) => f.id === combatInfo.attackerId)?.ownerId;
    const isAttackerSide = attackerOwner === userId;

    const field = isAttackerSide ? 'finalAttack' : 'finalDefense';
    const locked = isAttackerSide ? continuation.attackValueLocked : continuation.defenseValueLocked;
    next = {
      ...next,
      metadata: {
        ...next.metadata,
        combatEffectContinuation: {
          ...continuation,
          [field]: continuation[field] + (locked ? 0 : boost),
        },
      },
    };

    next = {
      ...next,
      metadata: {
        ...next.metadata,
        combatInfo: {
          ...next.metadata.combatInfo!,
          ...(continuation.stage === 'ON_REVEAL'
            ? isAttackerSide
              ? { revealedAttackBoost: (combatInfo.revealedAttackBoost ?? 0) + boost }
              : { revealedDefenseBoost: (combatInfo.revealedDefenseBoost ?? 0) + boost }
            : { boostValue: (combatInfo.boostValue ?? 0) + boost }),
          cardBoostCardId: card.id,
          spentBoostCardIds: {
            ...combatInfo.spentBoostCardIds,
            [userId]: [...(combatInfo.spentBoostCardIds?.[userId] ?? []), card.id],
          },
        },
      },
    };

    let newState: GameState = {
      ...next,
      sequenceNumber: currentState.sequenceNumber + 1,
      metadata: {
        ...next.metadata,
        lastActionAt: new Date(),
        lastActionBy: userId,
        pendingEffects: (next.metadata.pendingEffects ?? []).filter(
          (p) => p.id !== pending.id,
        ),
      },
    };

    newState = await this.lifecycle.applyBoostedCard(newState, card, userId);
    newState = await this.lifecycle.drainAfterChoice(newState, context);

    return {
      success: true,
      gameState: newState,
      metadata: {
        action: 'resolvePendingEffect',
        performedAt: new Date(),
        performedBy: userId,
        sequenceNumber: newState.sequenceNumber,
        effectText: pending.text,
        appliedEffects: [
          {
            success: true,
            effectId: pending.id,
            targetIds: [userId],
            valueApplied: boost,
            message: `BOOST +${boost} («${card.name}» ${isAttackerSide ? '→ атака' : 'защита'})`,
          },
        ],
      },
    };
  }

  private async resolveChooseSpace(
    pending: PendingEffect,
    x: number | undefined,
    y: number | undefined,
    context: ActionContext,
  ): Promise<ActionResult> {
    const { userId, currentState } = context;
    if (x === undefined || y === undefined) {
      return { success: false, error: 'CHOOSE_SPACE требует x, y' };
    }
    const target = { x, y };
    if (pending.fogChoice) {
      let resolved = resolveFogSelection(currentState, pending, target);
      if (!resolved) return { success: false, error: 'Эта клетка недоступна для эффекта тумана', code: 'INVALID_POSITION' };
      if (pending.fogChoice.mode === 'return' && pending.fogChoice.drawAfterReturn) {
        resolved = await this.deps.deckManagement.drawCards(resolved, userId, pending.fogChoice.drawAfterReturn);
      }
      const applied = await this.lifecycle.applyMoveReactions(currentState, {
        ...resolved, sequenceNumber: currentState.sequenceNumber + 1,
        metadata: { ...resolved.metadata, lastActionAt: new Date(), lastActionBy: userId },
      });
      const gameState = await this.lifecycle.drainAfterChoice(applied, context);
      return {
        success: true, gameState, metadata: {
          action: 'resolvePendingEffect', performedAt: new Date(), performedBy: userId,
          sequenceNumber: gameState.sequenceNumber, effectText: pending.text,
        },
      };
    }
    if (
      target.x < 0 || target.y < 0 ||
      target.x >= currentState.boardState.width || target.y >= currentState.boardState.height
    ) {
      return { success: false, error: 'Клетка вне доски' };
    }
    const cell = currentState.boardState.cells[target.y]?.[target.x];
    if (!isCellPassable(cell)) {
      return { success: false, error: 'Клетка непроходима' };
    }

    if (pending.stage !== 2) {
      const zoneAnchor = currentState.fighters.find((f) =>
        fighterNameMatches(f.name, pending.zoneFighterName ?? ''),
      );
      if (!zoneAnchor || !this.deps.adjacencyService.isInSameZone(currentState, zoneAnchor.position, target)) {
        return { success: false, error: `Клетка должна быть в зоне «${pending.zoneFighterName}»` };
      }
      const nextPending: PendingEffect = {
        ...pending,
        id: nextChoiceStepId(pending.id),
        stage: 2,
        anchor: target,
        zoneFighterName: undefined,
        text: `${pending.text} — теперь выберите смежную клетку`,
      };
      const newState: GameState = {
        ...currentState,
        sequenceNumber: currentState.sequenceNumber + 1,
        metadata: {
          ...currentState.metadata,
          lastActionAt: new Date(),
          lastActionBy: userId,
          pendingEffects: [
            nextPending,
            ...(currentState.metadata.pendingEffects ?? []).slice(1),
          ],
        },
      };
      return {
        success: true,
        gameState: newState,
        metadata: {
          action: 'resolvePendingEffect',
          performedAt: new Date(),
          performedBy: userId,
          sequenceNumber: newState.sequenceNumber,
          effectText: pending.text,
          appliedEffects: [{
            success: true, effectId: pending.id, targetIds: [userId],
            message: `Выбрана клетка (${target.x}, ${target.y})`,
          }],
        },
      };
    }

    const anchor = pending.anchor!;
    if (!await this.deps.adjacencyService.isAdjacent(currentState, anchor, target)) {
      return { success: false, error: 'Клетка должна быть смежной с выбранной ранее' };
    }
    const damage = pending.damage ?? 0;
    const cells = new Set([`${anchor.x}:${anchor.y}`, `${target.x}:${target.y}`]);
    const targets = currentState.fighters.filter(
      (f) =>
        f.ownerId !== userId && !f.isDefeated && f.health > 0 &&
        cells.has(`${f.position.x}:${f.position.y}`),
    );

    const defeatedBefore = new Set(
      currentState.fighters.filter((f) => f.isDefeated).map((f) => f.id),
    );
    let nextState: GameState = applyTerminalState({
      ...currentState,
      sequenceNumber: currentState.sequenceNumber + 1,
      fighters: currentState.fighters.map((f) =>
        targets.some(t => t.id === f.id) ? damageFighter(f, damage) : f,
      ),
      metadata: {
        ...currentState.metadata,
        lastActionAt: new Date(),
        lastActionBy: userId,
        pendingEffects: (currentState.metadata.pendingEffects ?? []).filter(
          (p) => p.id !== pending.id,
        ),
      },
    });
    const defeatedByEffect = nextState.fighters.some(
      (f) => !defeatedBefore.has(f.id) && f.isDefeated && targets.some((t) => t.id === f.id),
    );
    const applied = [{
      success: true, effectId: pending.id,
      targetIds: targets.map((t) => t.id),
      valueApplied: damage,
      message: targets.length
        ? `ZONE_AREA_DAMAGE ${damage} → ${targets.map((t) => t.name).join(', ')}`
        : 'В выбранных клетках нет вражеских бойцов',
    }];
    nextState = await this.deps.abilityRegistry.triggerNewDefeats(currentState, nextState);
    const drawn = defeatedByEffect ? (pending.drawIfDefeated ?? 0) : 0;
    if (defeatedByEffect && (pending.drawIfDefeated ?? 0) > 0) {
      nextState = await this.deps.deckManagement.drawCards(nextState, userId, pending.drawIfDefeated ?? 1);
      applied.push({
        success: true, effectId: `${pending.id}-draw`, targetIds: [userId],
        valueApplied: pending.drawIfDefeated,
        message: `Повержен боец — добор ${pending.drawIfDefeated}`,
      });
    }
    nextState = await this.lifecycle.drainAfterChoice(nextState, context);
    const defeatedIds = nextState.fighters
      .filter((f) => !defeatedBefore.has(f.id) && f.isDefeated && targets.some((t) => t.id === f.id))
      .map((f) => f.id);
    nextState = withLastEffect(nextState, currentState, {
      playerId: userId,
      sourceRef: pending.id.replace(/#\d+$/, ''),
      kind: 'ZONE_AREA_DAMAGE',
      cells: [{ x: anchor.x, y: anchor.y }, { x: target.x, y: target.y }],
      targets: targets.map((t) => t.id),
      damage,
      defeated: defeatedIds,
      drawn,
    });

    return {
      success: true,
      gameState: nextState,
      metadata: {
        action: 'resolvePendingEffect',
        performedAt: new Date(),
        performedBy: userId,
        sequenceNumber: nextState.sequenceNumber,
        effectText: pending.text,
        appliedEffects: applied,
      },
    };
  }
}
