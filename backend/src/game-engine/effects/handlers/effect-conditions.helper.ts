import type { GameState, EffectContext } from '../../models';
import { CardType, FighterType } from '../../models';
import { CardEffect, EffectCondition, EffectTarget } from '../../models/card.model';
import { getCellZones } from '../../models/board.model';
import { beowulfRage, playerBeowulf } from '../../engine/fighter-damage';
import { basketSymbol } from '../../engine/little-red-basket';
import { abilityConfigOfPlayer } from '../../abilities/ability-rules';
import { hasFog, isOffBoard } from '../../engine/invisible-man';
import { cauldronIngredients } from '../../engine/sisters';
import { shakespeareLine } from '../../engine/shakespeare';
import { isTrick, trickOwner } from '../../engine/loki';
import { fighterNameMatches } from '../fighter-name';
import {
  type EffectExecutorDeps,
  isFlanked,
  opponentPlayerId,
} from './effect-handler.types';

export async function passesWhen(
  state: GameState,
  effect: CardEffect,
  context: EffectContext,
  deps: EffectExecutorDeps,
): Promise<boolean> {
  if (effect.whenStance) {
    const stances = abilityConfigOfPlayer(state, context.playerId)?.stances;
    const stance = state.metadata.heroStances?.[context.playerId] ?? stances?.find(s => s.default)?.id ?? stances?.[0]?.id;
    if (stance !== effect.whenStance) return false;
  }
  if (effect.condition && !evaluateLegacyCondition(state, effect.condition, context)) {
    return false;
  }
  if (!effect.when) return true;
  return evaluateWhen(state, effect.when, context, deps);
}

function evaluateLegacyCondition(
  state: GameState,
  condition: string,
  context: EffectContext,
): boolean {
  if (condition === 'low_health' && context.fighterId) {
    const fighter = state.fighters.find((f) => f.id === context.fighterId);
    return fighter ? fighter.health < fighter.maxHealth * 0.5 : false;
  }
  return true;
}

export async function evaluateWhen(
  state: GameState,
  when: EffectCondition,
  context: EffectContext,
  deps: EffectExecutorDeps,
): Promise<boolean> {
  const name = when.fighterName;
  const namedFighter = name?.trim().toLowerCase() === 'your fighter' ? undefined : name;
  const conditionFighter = () => state.fighters.find(fighter => namedFighter
    ? fighter.ownerId === context.playerId && fighterNameMatches(fighter.name, namedFighter)
    : fighter.id === context.fighterId);
  switch (when.kind) {
    case 'IS_OWN_TURN':
      return state.currentTurnPlayerId === context.playerId;
    case 'OPPONENT_PLAYED_DEFENSE':
      return context.combat?.attackerPlayerId === context.playerId && !!context.combat.defenseCardId;
    case 'OPPONENT_PLAYED_TRICK': {
      const id = context.combat?.attackerPlayerId === context.playerId
        ? context.combat?.defenseCardId : context.combat?.attackCardId;
      const played = id !== undefined && trickOwner(state, id) !== undefined;
      return when.negate ? !played : played;
    }
    case 'IS_TRICK_OWNER': {
      const owner = trickOwner(state, context.card.id);
      return Boolean(owner) && (when.negate ? owner !== context.playerId : owner === context.playerId);
    }
    case 'OPPONENT_HAS_MORE_CARDS': {
      const opponent = opponentPlayerId(state, context);
      const size = (owner: string) => state.handZones[owner]?.cards.length ?? 0;
      return !!opponent && size(opponent) > size(context.playerId);
    }
    case 'OPPONENT_PLAYED_VERSATILE':
      return context.opposingCardType === CardType.VERSATILE || context.opposingCardType === CardType.UNIVERSAL;
    case 'OPPONENT_IS_FLANKED':
      return !!context.opposingFighterId && isFlanked(state, context.playerId, context.opposingFighterId, deps.adjacencyService);
    case 'BASKET_SYMBOL': {
      const symbol = basketSymbol(state, context.playerId);
      const matches = symbol === when.basketSymbol || (symbol === 'WILD' && when.allowWildBasket === true);
      return when.negate ? !matches : matches;
    }
    case 'FIGHTER_ALIVE': {
      const fighter = conditionFighter();
      return !!fighter && fighter.health > 0 && !fighter.isDefeated;
    }
    case 'RAGE_AT_LEAST': {
      const beowulf = playerBeowulf(state, context.playerId);
      return !!beowulf && beowulfRage(beowulf) >= (when.value ?? 0);
    }
    case 'WON_ATTACK_AGAINST_SIDEKICK':
      return context.wonCombat === true && context.combat?.attackerPlayerId === context.playerId &&
        state.fighters.some(fighter => fighter.id === context.opposingFighterId &&
          fighter.type === FighterType.MINION && fighter.health > 0 && !fighter.isDefeated);
    case 'HAMLET_DAMAGED':
      return state.fighters.some(fighter => fighter.ownerId === context.playerId && fighter.effects.some(effect => effect.type === 'hamletDamagedThisTurn'));
    case 'WON_COMBAT':
      return context.wonCombat === true;
    case 'LOST_COMBAT':
      return context.wonCombat === false;
    case 'PREDICTED_ATTACK_VALUE':
      return state.metadata.combatInfo?.predictedAttackValue !== undefined &&
        state.metadata.combatInfo.predictedAttackValue === context.opposingPrintedValue;
    case 'FIRST_ACTION':
      return context.playerId === state.currentTurnPlayerId && !state.metadata.actionsTakenThisTurn;
    case 'THIRD_ACTION':
      return context.playerId === state.currentTurnPlayerId && state.metadata.actionsTakenThisTurn === 3;
    case 'ON_FOG': {
      const fighter = conditionFighter();
      if (!fighter) return false;
      const standingOnFog = hasFog(state.boardState, fighter.position);
      return when.negate ? !standingOnFog : standingOnFog;
    }
    case 'STARTED_ON_FOG':
      return context.playerId === state.currentTurnPlayerId && state.metadata.startedOnFog === true;
    case 'LEFT_START_ZONE': {
      const fighter = conditionFighter();
      const start = fighter ? state.metadata.turnStartPositions?.[fighter.id] : undefined;
      if (!fighter || !start || (start.x === fighter.position.x && start.y === fighter.position.y)) return false;
      return !deps.adjacencyService.isInSameZone(state, start, fighter.position);
    }
    case 'MATCHED_COMBAT_VALUES':
      return context.matchedCombatValues === true && context.opposingPrintedValue !== undefined;
    case 'WON_COMBAT_THIS_TURN':
      return context.playerId === state.currentTurnPlayerId && (state.metadata.wonCombatThisTurn === true || context.wonCombat === true);
    case 'COMBAT_DAMAGE_THIS_TURN_AT_LEAST':
      return context.playerId === state.currentTurnPlayerId &&
        (state.metadata.combatDamageThisTurn ?? 0) + (context.damageDealt ?? 0) >= (when.value ?? 0);
    case 'IS_ATTACKING':
      return context.combat?.attackerPlayerId === context.playerId && (!when.fighterName || conditionFighter()?.id === context.fighterId);
    case 'IS_DEFENDING':
      return context.combat?.defenderPlayerId === context.playerId && (!when.fighterName || conditionFighter()?.id === context.fighterId);
    case 'DECK_EMPTY': {
      const deck = state.decks[context.playerId];
      const empty = !deck || deck.drawPile.length === 0;
      return when.negate ? !empty : empty;
    }
    case 'HAND_COUNT_AT_MOST': {
      const hand = state.handZones[context.playerId];
      return (hand?.cards.length ?? 0) <= (when.value ?? 0);
    }
    case 'HAND_COUNT_AT_LEAST': {
      const hand = state.handZones[context.playerId];
      return (hand?.cards.length ?? 0) >= (when.value ?? 0);
    }
    case 'HEALTH_AT_MOST': {
      const fighter = conditionFighter();
      return fighter != null && fighter.health <= (when.value ?? 0);
    }
    case 'IS_FIGHTER_NAMED': {
      const fighter = state.fighters.find(item => item.id === context.fighterId);
      return Boolean(fighter && when.fighterName && fighterNameMatches(fighter.name, when.fighterName));
    }
    case 'HAS_ENEMY_IN_ZONE': {
      const fighter = conditionFighter();
      return fighter != null && state.fighters.some(other => other.ownerId !== context.playerId &&
        !other.isDefeated && other.health > 0 && !isOffBoard(other) &&
        deps.adjacencyService.isInSameZone(state, fighter.position, other.position));
    }
    case 'ADJACENT_TO_OPPONENT':
    case 'NOT_ADJACENT_TO_OPPONENT': {
      const self = conditionFighter();
      const opp = state.fighters.find((f) => f.id === context.opposingFighterId && !f.isDefeated && f.health > 0);
      if (!self || self.isDefeated || self.health <= 0 || !opp) return when.kind === 'NOT_ADJACENT_TO_OPPONENT';
      const adjacent = await deps.adjacencyService.isAdjacent(
        state,
        self.position,
        opp.position,
      );
      return when.kind === 'ADJACENT_TO_OPPONENT' ? adjacent : !adjacent;
    }
    case 'NAMED_ALLIES_ADJACENT': {
      if (!when.allyNames) return false;
      const allies = state.fighters.filter(f => f.ownerId === context.playerId && !f.isDefeated && f.health > 0);
      const [firstName, secondName] = when.allyNames;
      const first = allies.find(f => fighterNameMatches(f.name, firstName));
      const second = allies.find(f => fighterNameMatches(f.name, secondName));
      return first && second && first.id !== second.id
        ? deps.adjacencyService.isAdjacent(state, first.position, second.position)
        : false;
    }
    case 'SHARES_ZONE_WITH_OPPONENT':
    case 'NOT_SHARES_ZONE_WITH_OPPONENT': {
      const self = conditionFighter();
      const opp = state.fighters.find((f) => f.id === context.opposingFighterId && !f.isDefeated && f.health > 0);
      if (!self || self.isDefeated || self.health <= 0 || !opp) return when.kind === 'NOT_SHARES_ZONE_WITH_OPPONENT';
      const shares = deps.adjacencyService.isInSameZone(state, self.position, opp.position);
      return when.kind === 'SHARES_ZONE_WITH_OPPONENT' ? shares : !shares;
    }
    case 'SHARES_ZONE_WITH_ALLY': {
      const fighter = state.fighters.find(f => f.id === context.fighterId);
      const ally = conditionFighter();
      if (!ally || !fighter) return false;
      const shares = deps.adjacencyService.isInSameZone(state, fighter.position, ally.position);
      return when.negate ? !shares : shares;
    }
    case 'MOVED_THIS_TURN': {
      const startPositions = (state.metadata as { turnStartPositions?: Record<string, { x: number; y: number }> })
        .turnStartPositions;
      const fighter = state.fighters.find((f) => f.id === context.fighterId);
      if (!fighter) return false;
      const start = startPositions?.[fighter.id];
      const moved = start != null && (start.x !== fighter.position.x || start.y !== fighter.position.y);
      return when.negate ? !moved : moved;
    }
    case 'OPPONENT_IS_HERO': {
      const opp = state.fighters.find((f) => f.id === context.opposingFighterId && !f.isDefeated && f.health > 0);
      return opp?.type === 'HERO';
    }
    default:
      deps.logger.warn(`Unknown when.kind: ${(when as { kind: string }).kind}`);
      return false;
  }
}

export async function computeCount(
  state: GameState,
  effect: CardEffect,
  context: EffectContext,
  deps: EffectExecutorDeps,
): Promise<number> {
  const spec = effect.count;
  if (!spec) return 0;
  switch (spec.source) {
    case 'RAGE': {
      const beowulf = playerBeowulf(state, context.playerId);
      return beowulf ? beowulfRage(beowulf) : 0;
    }
    case 'CARDS_IN_HAND':
      return state.handZones[context.playerId]?.cards.length ?? 0;
    case 'OPPONENT_HAND_SIZE': {
      const opponent = opponentPlayerId(state, context);
      return opponent ? state.handZones[opponent]?.cards.length ?? 0 : 0;
    }
    case 'LIVING_CLONES':
      return state.fighters.filter(fighter => fighter.ownerId === context.playerId && fighter.heroSlug === 'sun-wukong' &&
        fighter.type === FighterType.MINION && !fighter.isDefeated && fighter.health > 0).length;
    case 'ALLIES_ADJACENT_TO_OPPONENT':
    case 'FRIENDLY_ADJACENT_TO_OPPONENT': {
      const opp = state.fighters.find((f) => f.id === context.opposingFighterId && !f.isDefeated && f.health > 0);
      if (!opp) return 0;
      let count = 0;
      for (const f of state.fighters) {
        if (f.ownerId !== context.playerId || f.isDefeated || f.health <= 0) continue;
        if (spec.source === 'FRIENDLY_ADJACENT_TO_OPPONENT' && f.id === context.fighterId) continue;
        if (await deps.adjacencyService.isAdjacent(state, f.position, opp.position)) count++;
      }
      return count;
    }
    case 'NAMED_ALLIES_IN_OPPONENT_ZONE': {
      const opponent = state.fighters.find(fighter => fighter.id === context.opposingFighterId);
      if (!opponent) return 0;
      return state.fighters.filter(fighter => fighter.ownerId === context.playerId && !fighter.isDefeated && fighter.health > 0 &&
        fighterNameMatches(fighter.name, spec.namePrefix ?? '') &&
        deps.adjacencyService.isInSameZone(state, fighter.position, opponent.position)).length;
    }
    case 'DISCARD_NAME_PREFIX': {
      const prefix = (spec.namePrefix ?? '').toLowerCase();
      if (!prefix) return 0;
      const pile = state.discardPiles[context.playerId] ?? [];
      return pile.filter(
        (c) =>
          c.id !== context.card.id &&
          (c.nameEn ?? c.name ?? '').toLowerCase().startsWith(prefix),
      ).length;
    }
    case 'DAMAGE_DEALT':
      return context.damageDealt ?? 0;
    case 'CAULDRON_INGREDIENTS': return cauldronIngredients(state, context.playerId).size;
    case 'GLAMOUR_DISCARD': return state.metadata.glamours?.[context.playerId]?.discard.length ?? 0;
    case 'PANDORA_REVEALED_MISERIES': return state.metadata.pandoraBoxes?.[context.playerId]?.revealed.length ?? 0;
    case 'TRICKS_IN_OPPONENT_HAND': {
      const opponentId = opponentPlayerId(state, context);
      return opponentId ? state.handZones[opponentId]?.cards.filter(isTrick).length ?? 0 : 0;
    }
    case 'HORROR_IN_LINE': return shakespeareLine(state, context.playerId).filter(card => (card.nameEn ?? card.name).toLowerCase() === 'horror').length;
    case 'FRIENDLY_ZONES': return new Set(state.fighters.filter(fighter => fighter.ownerId === context.playerId && !fighter.isDefeated && fighter.health > 0)
      .flatMap(fighter => getCellZones(state.boardState.cells[fighter.position.y]?.[fighter.position.x]))).size;
    case 'OPPONENT_ZONES': {
      const fighter = state.fighters.find(f => f.id === context.opposingFighterId);
      return fighter ? getCellZones(state.boardState.cells[fighter.position.y]?.[fighter.position.x]).length : 0;
    }
    case 'DAMAGE_TAKEN':
      return context.damageTaken ?? 0;
    default:
      return 0;
  }
}

export async function resolveTargets(
  state: GameState,
  effect: CardEffect,
  context: EffectContext,
  deps: EffectExecutorDeps,
): Promise<string[]> {
  const target = effect.target ?? EffectTarget.SELF;
  const liveTarget = (id?: string): string[] =>
    state.fighters.some((f) => f.id === id && !f.isDefeated && f.health > 0) ? [id!] : [];

  switch (target) {
    case EffectTarget.SELF: {
      if (context.fighterId) return liveTarget(context.fighterId);
      const fighter = state.fighters.find(
        (f) => f.ownerId === context.playerId && !f.isDefeated && f.health > 0,
      );
      return fighter ? [fighter.id] : [];
    }

    case EffectTarget.OPPOSING_FIGHTER:
      return liveTarget(context.opposingFighterId);

    case EffectTarget.OPPONENT_HERO: {
      const ownerId = opponentPlayerId(state, context);
      return liveTarget(state.fighters.find(fighter => fighter.ownerId === ownerId &&
        fighter.type === FighterType.HERO && !isOffBoard(fighter))?.id);
    }
    case EffectTarget.OWN_HERO:
      return liveTarget(state.fighters.find(fighter => fighter.ownerId === context.playerId &&
        fighter.type === FighterType.HERO && !isOffBoard(fighter))?.id);
    case EffectTarget.OPPONENT_FIGHTERS_IN_ZONE: {
      const anchor = state.fighters.find(fighter => fighter.ownerId === context.playerId &&
        !fighter.isDefeated && fighter.health > 0 && (effect.zoneFighterName
          ? fighterNameMatches(fighter.name, effect.zoneFighterName) : fighter.id === context.fighterId));
      return anchor ? state.fighters.filter(fighter => fighter.ownerId !== context.playerId &&
        !fighter.isDefeated && fighter.health > 0 &&
        deps.adjacencyService.isInSameZone(state, anchor.position, fighter.position)).map(fighter => fighter.id) : [];
    }
    case EffectTarget.ATTACKER:
      return liveTarget(context.combat?.attackerFighterId);

    case EffectTarget.DEFENDER:
      return liveTarget(context.combat?.targetFighterId);

    case EffectTarget.FLANKED_ENEMIES: {
      const targets: string[] = [];
      for (const fighter of state.fighters) {
        if (await isFlanked(state, context.playerId, fighter.id, deps.adjacencyService)) targets.push(fighter.id);
      }
      return targets;
    }

    case EffectTarget.ENEMIES_ON_FOG:
    case EffectTarget.ALL_ENEMIES:
      return state.fighters
        .filter((f) => f.ownerId !== context.playerId && !f.isDefeated && f.health > 0 && !isOffBoard(f) &&
          (target !== EffectTarget.ENEMIES_ON_FOG || hasFog(state.boardState, f.position)))
        .map((f) => f.id);

    case EffectTarget.ALL_ALLIES:
    case EffectTarget.OTHER_ALLIES:
      return state.fighters
        .filter((f) => f.ownerId === context.playerId && !f.isDefeated && f.health > 0 &&
          (target !== EffectTarget.OTHER_ALLIES || f.id !== context.fighterId))
        .map((f) => f.id);

    case EffectTarget.SELF_AND_ADJACENT_ALLIES:
    case EffectTarget.ENEMIES_ADJACENT_TO_SELF:
    case EffectTarget.FIGHTERS_ADJACENT_TO_SELF: {
      const self = effect.fighterName
        ? state.fighters.find((f) => f.ownerId === context.playerId && !f.isDefeated && f.health > 0 &&
            fighterNameMatches(f.name, effect.fighterName!))
        : state.fighters.find((f) => f.id === context.fighterId && !f.isDefeated && f.health > 0);
      if (!self) return [];
      const result: string[] = [];
      for (const f of state.fighters) {
        if (f.id === self.id || f.isDefeated || f.health <= 0 ||
            (target === EffectTarget.SELF_AND_ADJACENT_ALLIES && f.ownerId !== context.playerId) ||
            (effect.target === EffectTarget.ENEMIES_ADJACENT_TO_SELF && f.ownerId === context.playerId)) continue;
        if (await deps.adjacencyService.isAdjacent(state, self.position, f.position)) {
          result.push(f.id);
        }
      }
      return target === EffectTarget.SELF_AND_ADJACENT_ALLIES && result.length ? [self.id, ...result] : result;
    }

    case EffectTarget.ADJACENT_ENEMY: {
      const anchor = effect.fighterName
        ? state.fighters.find(
            (f) =>
              f.ownerId === context.playerId &&
              !f.isDefeated && f.health > 0 &&
              fighterNameMatches(f.name, effect.fighterName!),
          )
        : state.fighters.find((f) => f.id === context.fighterId && !f.isDefeated && f.health > 0);
      if (!anchor) return [];
      const candidates: string[] = [];
      for (const f of state.fighters) {
        if (f.ownerId === context.playerId || f.isDefeated || f.health <= 0) continue;
        if (await deps.adjacencyService.isAdjacent(state, anchor.position, f.position)) {
          candidates.push(f.id);
        }
      }
      if (effect.chooseTarget) {
        return candidates;
      }
      if (candidates.length > 1) {
        deps.logger.warn(
          `ADJACENT_ENEMY: ${candidates.length} кандидатов, выбран первый (MVP)`,
          { effectId: effect.id },
        );
      }
      return candidates.slice(0, 1);
    }

    case EffectTarget.NAMED_FIGHTER: {
      const name = effect.fighterName ?? '';
      return state.fighters
        .filter(
          (f) =>
            f.ownerId === context.playerId &&
            !f.isDefeated &&
            f.health > 0 &&
            fighterNameMatches(f.name, name),
        )
        .map((f) => f.id);
    }

    case EffectTarget.OTHERS_IN_FIGHTER_ZONE: {
      const source = state.fighters.find(fighter => fighter.id === context.fighterId);
      return source ? state.fighters.filter(fighter => fighter.id !== source.id && !fighter.isDefeated && fighter.health > 0 &&
        deps.adjacencyService.isInSameZone(state, source.position, fighter.position)).map(fighter => fighter.id) : [];
    }
    case EffectTarget.EACH_OWN_FIGHTER: {
      return state.fighters
        .filter((f) => f.ownerId === context.playerId && !f.isDefeated && f.health > 0)
        .map((f) => f.id);
    }

    case EffectTarget.ANY_FIGHTER:
    case EffectTarget.EACH_FIGHTER: {
      return state.fighters
        .filter((f) => !f.isDefeated && f.health > 0 && !isOffBoard(f))
        .map((f) => f.id);
    }

    case EffectTarget.COMBAT_FIGHTER: {
      if (!context.combat) return [];
      return [context.combat.attackerFighterId, context.combat.targetFighterId]
        .filter((id) => state.fighters.some((f) => f.id === id && !f.isDefeated && f.health > 0));
    }

    case EffectTarget.OPPONENT_PLAYER: {
      const opp = opponentPlayerId(state, context);
      return opp ? [opp] : [];
    }

    default:
      return [];
  }
}
