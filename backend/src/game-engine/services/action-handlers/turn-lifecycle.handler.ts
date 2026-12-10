import type { GameState, Card, LastMovementMove } from '../../models';
import {
  GamePhase,
  EffectTiming,
  EffectType,
  FighterType,
  ACTIONS_PER_TURN,
  getActionsRemaining,
} from '../../models';
import type { AfterCombatContext } from '../../abilities/hero-ability-registry';
import { fighterNameMatches } from '../../effects/card-effect-executor.service';
import { isLivingFighter } from '../../movement/traversal';
import { fogPending, hasFog, isInvisibleMan, isOffBoard } from '../../engine/invisible-man';
import { applyTerminalState } from '../../engine/terminal-state';
import { openJekyllTurnChoice } from '../../engine/jekyll-hyde';
import { openWukongTurnChoice, WUKONG_SLUG } from '../../engine/wukong';
import { openGenieTurnChoice } from '../../engine/genie';
import { openHamletTurnChoice } from '../../engine/hamlet';
import { optionalDrawPending } from '../../effects/optional-draw';
import { hasGlamour, startTitaniaTurn } from '../../engine/titania';
import { endExpansionTurn, startExpansionTurn } from '../../engine/expansion-abilities';
import { finishCauldronSpell } from '../../engine/sisters';
import { flushShakespeareLine, shakespeareCompletionEffects } from '../../engine/shakespeare';
import { pruneHeadPendingsWithoutTargets } from '../../effects/pending-targets';
import { applyConveyorBeltShift } from '../../../games/board-mechanics';
import { applyQaAutoRefill } from '../qa-hand-refill.helper';
import type { EndTurnDto, PassDto } from '../../../games/dto/gameplay.dto';
import {
  type ActionContext,
  type ActionExecutorDeps,
  type ActionResult,
  type TurnLifecyclePort,
  finishPlayedCardDiscard,
  getMaxHandSize,
  nextActionCount,
} from './action-handler.types';

export class TurnLifecycleHandler implements TurnLifecyclePort {
  constructor(private readonly deps: ActionExecutorDeps) {}

  private deferTurnEnd(
    state: GameState,
    incrementSeq: boolean,
    endEffectsApplied: boolean,
  ): GameState {
    return {
      ...state,
      sequenceNumber: state.sequenceNumber + (incrementSeq ? 1 : 0),
      metadata: {
        ...state.metadata,
        actionsRemaining: 0,
        pendingTurnEnd: { playerId: state.currentTurnPlayerId, endEffectsApplied },
      },
    };
  }

  async drainAfterChoice(
    resolvedChoice: GameState,
    context: ActionContext,
  ): Promise<GameState> {
    const { userId, gameId, currentState, now } = context;
    if (resolvedChoice.phase === GamePhase.GAME_OVER) return finishCauldronSpell(resolvedChoice);
    const previous = currentState.metadata.pendingEffects?.[0];
    let resolved = resolvedChoice;
    if (previous?.card && previous.nextSchemeEffects &&
        !resolved.metadata.pendingEffects?.some(choice => choice.id === previous.id)) {
      resolved = (await this.deps.cardEffectExecutor.executeOnPlayEffects(
        resolved, previous.card, previous.playerId, previous.nextSchemeEffects,
      )).state;
    }
    resolved = pruneHeadPendingsWithoutTargets(resolved, this.deps.adjacencyService);
    if ((resolved.metadata.pendingEffects?.length ?? 0) > 0) return resolved;
    resolved = finishCauldronSpell(resolved);
    if (resolved.metadata.pendingSchemeCardId) {
      resolved = finishPlayedCardDiscard(
        resolved, resolved.currentTurnPlayerId, resolved.metadata.pendingSchemeCardId,
      );
      resolved = { ...resolved, metadata: { ...resolved.metadata, pendingSchemeCardId: undefined } };
    }
    if (resolved.metadata.combatResolutionProgress) {
      const resumed = await this.deps.resolveCombat({ gameId }, {
        userId, gameId, now, currentState: { ...resolved, sequenceNumber: currentState.sequenceNumber },
      });
      return resumed.success ? resumed.gameState! : resolved;
    }
    resolved = await this.resolveCompletedLines(resolved);
    if ((resolved.metadata.pendingEffects?.length ?? 0) > 0 || resolved.phase === GamePhase.GAME_OVER) return resolved;
    if (resolved.metadata.afterLoveManeuver) {
      const pendingManeuver = resolved.metadata.afterLoveManeuver;
      return { ...resolved, metadata: { ...resolved.metadata, pendingManeuver, afterLoveManeuver: undefined } };
    }
    if (resolved.metadata.pendingTurnEnd) {
      return this.advanceTurn(resolved, userId, false, resolved.metadata.pendingTurnEnd.endEffectsApplied ?? true);
    }
    return resolved;
  }

  async resolveCompletedLines(state: GameState): Promise<GameState> {
    while (!(state.metadata.pendingEffects?.length)) {
      if (state.metadata.completedLinePlayerId) {
        state = flushShakespeareLine(state, state.metadata.completedLinePlayerId);
        state = { ...state, metadata: { ...state.metadata, completedLinePlayerId: undefined } };
      }
      const [line, ...remaining] = state.metadata.lineCompletions ?? [];
      if (!line) return state;
      const effects = shakespeareCompletionEffects(state, line);
      state = { ...state, metadata: { ...state.metadata, lineCompletions: remaining, completedLinePlayerId: line.playerId } };
      state = (await this.deps.cardEffectExecutor.executeChosenEffects(state, effects, line.playerId, line.card, line)).state;
    }
    return state;
  }

  private startOngoingSchemes(state: GameState, playerId: string): GameState {
    const cards = state.metadata.ongoingSchemes?.[playerId];
    if (!cards?.length) return state;
    let next = state;
    for (const card of cards) {
      const hasLeshenHeal = card.effects?.some(
        e => e.type === EffectType.ONGOING_SCHEME && e.ongoingKind === 'LESHEN_STRENGTH_OF_THE_PACK',
      );
      if (!hasLeshenHeal) continue;
      next = {
        ...next,
        fighters: next.fighters.map(f =>
          f.ownerId === playerId && !f.isDefeated && f.health > 0 && fighterNameMatches(f.name, 'Ancient Leshen')
            ? { ...f, health: Math.min(f.maxHealth, f.health + 1) }
            : f,
        ),
      };
    }
    return next;
  }

  private endOngoingSchemes(state: GameState, playerId: string): GameState {
    const cards = state.metadata.ongoingSchemes?.[playerId];
    if (!cards?.length) return state;
    const kept: Card[] = [];
    const discarded: Card[] = [];
    for (const card of cards) {
      const isLeshenPack = card.effects?.some(
        e => e.type === EffectType.ONGOING_SCHEME && e.ongoingKind === 'LESHEN_STRENGTH_OF_THE_PACK',
      );
      if (!isLeshenPack) {
        kept.push(card);
        continue;
      }
      const leshen = state.fighters.find(
        f => f.ownerId === playerId && !f.isDefeated && f.health > 0 && !isOffBoard(f) &&
          fighterNameMatches(f.name, 'Ancient Leshen'),
      );
      const hasWolfInZone = Boolean(
        leshen &&
        state.fighters.some(
          f => f.ownerId === playerId && !f.isDefeated && f.health > 0 && !isOffBoard(f) &&
            fighterNameMatches(f.name, 'Wolf') &&
            this.deps.adjacencyService.isInSameZone(state, leshen.position, f.position),
        ),
      );
      if (hasWolfInZone) kept.push(card);
      else discarded.push(card);
    }
    if (!discarded.length) return state;
    const nextOngoing = { ...(state.metadata.ongoingSchemes ?? {}) };
    if (kept.length) nextOngoing[playerId] = kept;
    else delete nextOngoing[playerId];
    return {
      ...state,
      discardPiles: {
        ...state.discardPiles,
        [playerId]: [...(state.discardPiles[playerId] ?? []), ...discarded],
      },
      metadata: {
        ...state.metadata,
        ongoingSchemes: Object.keys(nextOngoing).length ? nextOngoing : undefined,
      },
    };
  }

  async advanceTurn(
    state: GameState,
    userId: string,
    incrementSeq = true,
    endEffectsApplied = false,
  ): Promise<GameState> {
    if ((state.metadata.pendingEffects?.length ?? 0) > 0) {
      return this.deferTurnEnd(state, incrementSeq, false);
    }

    const endingPlayerId = state.currentTurnPlayerId;
    if (!endEffectsApplied) {
      state = endExpansionTurn(await this.triggerHeroTurnEnd(state, endingPlayerId));
      state = this.endOngoingSchemes(state, endingPlayerId);
      if (state.boardState.mechanics?.conveyorTrack?.length) {
        state = applyConveyorBeltShift(state).state;
      }
    }
    state = applyTerminalState(state);
    if (state.phase === GamePhase.GAME_OVER) {
      return { ...state, sequenceNumber: state.sequenceNumber + (incrementSeq ? 1 : 0) };
    }

    if ((state.metadata.pendingEffects?.length ?? 0) > 0) {
      return this.deferTurnEnd(state, incrementSeq, true);
    }

    const maxHand = getMaxHandSize(state, endingPlayerId);
    const excess = (state.handZones[endingPlayerId]?.cards.length ?? 0) - maxHand;
    if (excess > 0) {
      return {
        ...state,
        phase: GamePhase.TURN_END,
        sequenceNumber: state.sequenceNumber + (incrementSeq ? 1 : 0),
        metadata: {
          ...state.metadata,
          actionsRemaining: 0,
          pendingHandDiscard: { id: `discard:${state.turnCount}:${state.sequenceNumber}`, playerId: endingPlayerId, count: excess },
          lastActionAt: new Date(),
          lastActionBy: userId,
        },
      };
    }

    const currentPlayerIndex = state.players.findIndex(
      (p) => p.userId === state.currentTurnPlayerId,
    );

    let nextPlayerIndex = (currentPlayerIndex + 1) % state.players.length;
    let attempts = 0;

    while (!state.players[nextPlayerIndex].isAlive && attempts < state.players.length) {
      nextPlayerIndex = (nextPlayerIndex + 1) % state.players.length;
      attempts++;
    }

    const nextPlayerId = state.players[nextPlayerIndex].userId;
    const isSamePlayer = nextPlayerId === state.currentTurnPlayerId;
    const next = state;

    const fightersCleaned = next.fighters.map((f) =>
      f.effects.some((e) => e.duration === 'turn')
        ? { ...f, effects: f.effects.filter((e) => e.duration !== 'turn') }
        : f,
    );

    const turnStartPositions = Object.fromEntries(
      fightersCleaned.map((f) => [f.id, { x: f.position.x, y: f.position.y }]),
    );
    const invisible = fightersCleaned.find(fighter => fighter.ownerId === nextPlayerId && isInvisibleMan(fighter));

    let started: GameState = {
      ...next,
      fighters: fightersCleaned,
      phase: GamePhase.ACTION_MANEUVER,
      currentTurnPlayerId: nextPlayerId,
      turnCount: isSamePlayer ? state.turnCount : state.turnCount + 1,
      sequenceNumber: incrementSeq ? state.sequenceNumber + 1 : state.sequenceNumber,
      metadata: {
        ...next.metadata,
        lastActionAt: new Date(),
        lastActionBy: userId,
        actionsRemaining: ACTIONS_PER_TURN,
        actionsTakenThisTurn: undefined,
        startedOnFog: invisible ? hasFog(next.boardState, invisible.position) : undefined,
        pendingManeuver: undefined,
        pendingHandDiscard: undefined,
        turnStartPositions,
        maneuveredThisTurn: false,
        fixedTurnCardValue: undefined,
        attackedThisTurn: false,
        attackedFighterIdsThisTurn: undefined,
        lostCombatThisTurn: false,
        wonCombatThisTurn: false,
        combatDamageThisTurn: 0,
        pendingTurnEnd: undefined,
      },
    };

    if (started.phase !== GamePhase.GAME_OVER && started.metadata.qaConfig?.enabled) {
      started = applyQaAutoRefill(started, nextPlayerId);
    }
    started = await this.triggerHeroTurnStart(started, nextPlayerId);
    started = this.startOngoingSchemes(started, nextPlayerId);
    started = openWukongTurnChoice(openJekyllTurnChoice(started));
    started = openGenieTurnChoice(started);
    started = startExpansionTurn(startTitaniaTurn(openHamletTurnChoice(started)));
    const vanished = started.fighters.filter(
      fighter => fighter.ownerId === nextPlayerId && !fighter.isDefeated && fighter.health > 0 && isOffBoard(fighter),
    );
    for (const fighter of vanished) {
      const drawAfterReturn = started.metadata.vanishedReturnDraw?.[fighter.id];
      const pending = fogPending(started, `fog-return:${fighter.id}:${started.turnCount}`, nextPlayerId,
        { mode: 'return', fighterId: fighter.id, ...(drawAfterReturn ? { drawAfterReturn } : {}) });
      if (pending) {
        const restDraw = started.metadata.vanishedReturnDraw
          ? Object.fromEntries(Object.entries(started.metadata.vanishedReturnDraw).filter(([id]) => id !== fighter.id))
          : undefined;
        started = {
          ...started,
          metadata: {
            ...started.metadata,
            pendingEffects: [pending, ...(started.metadata.pendingEffects ?? [])],
            ...(restDraw !== undefined
              ? { vanishedReturnDraw: Object.keys(restDraw).length ? restDraw : undefined }
              : {}),
          },
        };
      }
    }

    started = this.checkAndApplyGameOver(started);
    return started;
  }

  async consumeAction(state: GameState, userId: string): Promise<GameState> {
    state = applyTerminalState(state);
    if (state.phase === GamePhase.GAME_OVER) return state;
    const remaining = getActionsRemaining(state) - 1;
    const metadata = { ...state.metadata, actionsTakenThisTurn: nextActionCount(state) };
    if (remaining <= 0) {
      return this.advanceTurn(
        { ...state, metadata: { ...metadata, actionsRemaining: 0 } },
        userId,
        false,
      );
    }
    return { ...state, metadata: { ...metadata, actionsRemaining: remaining } };
  }

  private pruneOpenedChoice(after: GameState): GameState {
    if (applyTerminalState(after).phase === GamePhase.GAME_OVER) return after;
    return pruneHeadPendingsWithoutTargets(after, this.deps.adjacencyService);
  }

  private async triggerHeroTurnStart(state: GameState, playerId: string): Promise<GameState> {
    const heroFighter = state.fighters.find((f) => f.ownerId === playerId);
    if (!heroFighter) return state;
    const slug = heroFighter.heroSlug ?? heroFighter.heroId;
    return this.pruneOpenedChoice(
      await this.deps.abilityRegistry.triggerOnTurnStartExtended(slug, state, playerId));
  }

  private async triggerHeroTurnEnd(state: GameState, playerId: string): Promise<GameState> {
    const heroFighter = state.fighters.find((f) => f.ownerId === playerId);
    if (!heroFighter) return state;
    const slug = heroFighter.heroSlug ?? heroFighter.heroId;
    if (hasGlamour(heroFighter, 'greed')) {
      const draw = optionalDrawPending({
        id: `glamour-greed:${state.sequenceNumber}`, playerId, count: 1,
        text: 'Гламур жадности: можно взять карту',
      });
      return { ...state, metadata: { ...state.metadata, pendingEffects: [...(state.metadata.pendingEffects ?? []), draw] } };
    }
    return this.pruneOpenedChoice(
      await this.deps.abilityRegistry.triggerOnTurnEndExtended(slug, state, playerId));
  }

  async triggerHeroAfterScheme(state: GameState, playerId: string): Promise<GameState> {
    const heroFighter = state.fighters.find(
      (f) => f.ownerId === playerId && f.type === FighterType.HERO,
    );
    if (!heroFighter) return state;
    const slug = heroFighter.heroSlug ?? heroFighter.heroId;
    if (hasGlamour(heroFighter, 'rhyme')) {
      return { ...state, metadata: { ...state.metadata, actionsRemaining: getActionsRemaining(state) + 1 } };
    }
    return this.pruneOpenedChoice(
      await this.deps.abilityRegistry.triggerOnAfterScheme(slug, state, playerId));
  }

  async triggerHeroAfterCombat(state: GameState, ctx: AfterCombatContext): Promise<GameState> {
    const attackerFighter = state.fighters.find((f) => f.id === ctx.attackerFighterId);
    if (!attackerFighter) return state;
    const slug = attackerFighter.heroSlug ?? attackerFighter.heroId;
    return this.pruneOpenedChoice(await this.deps.abilityRegistry.triggerOnAfterCombat(slug, state, {
      ...ctx, trigger: 'after-attack',
    }));
  }

  async triggerHeroAfterDefense(state: GameState, ctx: AfterCombatContext): Promise<GameState> {
    const defenderFighter = state.fighters.find((f) => f.id === ctx.defenderFighterId);
    if (!defenderFighter) return state;
    const slug = defenderFighter.heroSlug ?? defenderFighter.heroId;
    return this.pruneOpenedChoice(await this.deps.abilityRegistry.triggerOnAfterCombat(slug, state, {
      ...ctx, trigger: 'after-defense',
    }));
  }

  async applyMoveReactions(
    stateBefore: GameState,
    stateAfter: GameState,
    trails: LastMovementMove[] = [],
  ): Promise<GameState> {
    const beforePos = new Map(
      stateBefore.fighters.map((f) => [f.id, { x: f.position.x, y: f.position.y }]),
    );

    let next = stateAfter;
    const movedIds = stateAfter.fighters
      .filter((f) => {
        const from = beforePos.get(f.id);
        if (!from) return false;
        if (f.isDefeated) return false;
        if (f.heroSlug === WUKONG_SLUG && f.type === FighterType.MINION &&
            stateBefore.fighters.some(before => before.id === f.id && !isLivingFighter(before))) return false;
        return from.x !== f.position.x || from.y !== f.position.y;
      })
      .map((f) => f.id);

    for (const id of new Set([...trails.map(trail => trail.fighterId), ...movedIds])) {
      next = applyTerminalState(next);
      if (next.phase === GamePhase.GAME_OVER) break;
      let from = beforePos.get(id);
      const destination = next.fighters.find(f => f.id === id)?.position;
      if (!from || !destination) continue;
      const trailIndex = trails.findIndex(trail => trail.fighterId === id);
      const route = trails[trailIndex]?.path ?? [destination];
      for (const [index, to] of route.entries()) {
        const moved = next.fighters.find(f => f.id === id);
        if (!moved || !isLivingFighter(moved)) break;
        next = await this.deps.abilityRegistry.triggerOnFighterMoved(next, moved, from, to);
        const after = next.fighters.find(f => f.id === id);
        if (after && !isLivingFighter(after)) {
          next = { ...next, fighters: next.fighters.map(f => f.id === id ? { ...f, position: to } : f) };
          if (trailIndex >= 0) trails[trailIndex] = { ...trails[trailIndex], path: route.slice(0, index + 1) };
          break;
        }
        if (next.phase === GamePhase.GAME_OVER) break;
        from = to;
      }
    }

    return this.deps.abilityRegistry.triggerNewDefeats(stateBefore, next);
  }

  async applyBoostedCard(state: GameState, card: Card, playerId: string): Promise<GameState> {
    const effects = card.effects?.filter(effect => effect.timing === EffectTiming.ON_BOOST) ?? [];
    if (!effects.length) return state;
    return (await this.deps.cardEffectExecutor.executeChosenEffects(state, effects, playerId, card)).state;
  }

  checkAndApplyGameOver(state: GameState): GameState {
    return applyTerminalState(state);
  }

  async executeDiscardToLimit(
    dto: { gameId: string; pendingId: string; cardIds: string[] },
    context: ActionContext,
  ): Promise<ActionResult> {
    const { currentState: state, userId } = context;
    const pending = state.metadata.pendingHandDiscard;
    if (state.phase !== GamePhase.TURN_END || !pending || pending.id !== dto.pendingId ||
        pending.playerId !== userId || state.currentTurnPlayerId !== userId) {
      return { success: false, error: 'No matching discard choice for this player' };
    }
    const cards = state.handZones[userId]?.cards ?? [];
    const maxHand = getMaxHandSize(state, userId);
    if (!Array.isArray(dto.cardIds) || dto.cardIds.length !== pending.count ||
        new Set(dto.cardIds).size !== pending.count || cards.length - maxHand !== pending.count ||
        dto.cardIds.some(id => !cards.some(c => c.id === id))) {
      return { success: false, error: 'Choose exactly the excess card instances from your hand' };
    }
    let next = state;
    for (const id of dto.cardIds) next = await this.deps.deckManagement.discardCard(next, userId, id);
    next = { ...next, metadata: { ...next.metadata, pendingHandDiscard: undefined } };
    return { success: true, gameState: await this.advanceTurn(next, userId, true, true) };
  }

  async executeEndTurn(dto: EndTurnDto, context: ActionContext): Promise<ActionResult> {
    if (context.currentState.metadata.pendingManeuver || context.currentState.metadata.pendingHandDiscard) {
      return { success: false, error: 'Resolve the pending resource choice first' };
    }
    if ((context.currentState.metadata.pendingEffects?.length ?? 0) > 0) {
      return { success: false, error: 'Resolve the pending choice first' };
    }
    if (context.currentState.metadata.combatResolutionProgress) {
      return { success: false, error: 'Resolve the pending combat effect first' };
    }
    if (applyTerminalState(context.currentState).phase === GamePhase.GAME_OVER) {
      return { success: false, error: 'Game is already over' };
    }
    try {
      const { userId, currentState } = context;
      const validation = this.deps.rulesValidator.validateEndTurn(currentState, userId);
      if (!validation.valid) {
        return { success: false, error: validation.error || 'End turn validation failed' };
      }

      const newState = await this.advanceTurn(currentState, userId);
      return {
        success: true,
        gameState: newState,
        metadata: {
          action: 'endTurn',
          performedAt: new Date(),
          performedBy: userId,
          sequenceNumber: newState.sequenceNumber,
        },
      };
    } catch (error) {
      this.deps.logger.error(`Ошибка при завершении хода: ${error}`);
      return {
        success: false,
        error: error instanceof Error ? error.message : 'Unknown error',
      };
    }
  }

  async executePass(_dto: PassDto, context: ActionContext): Promise<ActionResult> {
    if (applyTerminalState(context.currentState).phase === GamePhase.GAME_OVER) {
      return { success: false, error: 'Game is already over' };
    }
    return { success: false, error: 'Passing is not a legal action; use maneuver even without movement' };
  }
}
