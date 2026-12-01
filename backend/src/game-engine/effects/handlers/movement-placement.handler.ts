import type { GameState, PendingEffect } from '../../models';
import { FighterType } from '../../models';
import { EffectTarget, EffectType } from '../../models/card.model';
import { isCellPassable, isFreeEndpoint } from '../../movement/traversal';
import { fogPending, isOffBoard } from '../../engine/invisible-man';
import { fighterNameMatches } from '../fighter-name';
import {
  type ApplyOutcome,
  type EffectRunContext,
  opponentPlayerId,
} from './effect-handler.types';
import { resolveTargets } from './effect-conditions.helper';

export async function handleMovementPlacementEffect(ctx: EffectRunContext): Promise<ApplyOutcome | null> {
  const { state, effect, context, value, ok, noTargets, deps, applySubEffect } = ctx;

  switch (effect.type) {
    case EffectType.VANISH_FIGHTER: {
      const targetFighter = effect.fighterName
        ? state.fighters.find(fighter =>
            fighter.ownerId === context.playerId &&
            !fighter.isDefeated && fighter.health > 0 &&
            fighterNameMatches(fighter.name, effect.fighterName!))
        : state.fighters.find(fighter => fighter.id === context.fighterId && !fighter.isDefeated && fighter.health > 0);
      if (!targetFighter) return noTargets();
      const vanishedReturnDraw = effect.drawAfterReturn
        ? { ...(state.metadata.vanishedReturnDraw ?? {}), [targetFighter.id]: effect.drawAfterReturn }
        : state.metadata.vanishedReturnDraw;
      const next: GameState = {
        ...state,
        fighters: state.fighters.map(fighter => fighter.id === targetFighter.id
          ? { ...fighter, position: { x: -1, y: -1 } } : fighter),
        ...(effect.drawAfterReturn ? { metadata: { ...state.metadata, vanishedReturnDraw } } : {}),
      };
      return { state: next, result: ok({ targetIds: [targetFighter.id] }) };
    }

    case EffectType.MOVE_FOG:
    case EffectType.PLACE_ON_FOG: {
      const fighter = state.fighters.find(candidate => candidate.id === context.fighterId);
      const move = effect.fogMove;
      const opponent = move?.opponent || move?.different ? opponentPlayerId(state, context) : undefined;
      if (!fighter || ((move?.opponent || move?.different) && !opponent)) return noTargets();
      const queue = state.metadata.pendingEffects ?? [];
      const pending = fogPending(state, `${effect.id}-p${queue.length}`, move?.opponent ? opponent! : context.playerId, {
        mode: effect.type === EffectType.PLACE_ON_FOG ? 'teleport' : move?.fromFighter ? 'destination' : 'source',
        fighterId: fighter.id,
        ...(move?.fromFighter && { source: fighter.position }),
        distance: move?.distance, bringFighter: move?.bringFighter, all: move?.all,
        ...(move?.different && { opponentNext: opponent }),
      }, effect.optional);
      if (!pending) return noTargets();
      return { state: { ...state, metadata: { ...state.metadata, pendingEffects: [...queue, pending] } }, result: ok({}) };
    }

    case EffectType.SWAP_SPACES: {
      if (effect.target === EffectTarget.ADJACENT_ALLY || effect.target === EffectTarget.ANY_ADJACENT_FIGHTER) {
        const actor = state.fighters.find(fighter => fighter.ownerId === context.playerId &&
          fighter.id === context.fighterId && (!effect.fighterName || fighterNameMatches(fighter.name, effect.fighterName)));
        if (!actor || actor.isDefeated || actor.health <= 0 || actor.effects.some(active => active.type === 'immobilized')) {
          return noTargets();
        }
        const allyOnly = effect.target === EffectTarget.ADJACENT_ALLY;
        const candidates: string[] = [];
        for (const fighter of state.fighters) {
          if (fighter.id === actor.id || fighter.isDefeated || fighter.health <= 0 ||
              isOffBoard(fighter) || (allyOnly && fighter.ownerId !== context.playerId) ||
              fighter.effects.some(active => active.type === 'immobilized')) continue;
          if (await deps.adjacencyService.isAdjacent(state, actor.position, fighter.position)) candidates.push(fighter.id);
        }
        if (!candidates.length) return noTargets();
        const queue = state.metadata.pendingEffects ?? [];
        const pending: PendingEffect = {
          id: `${effect.id}-s${state.sequenceNumber}-p${queue.length}`,
          type: 'TARGET_FIGHTER',
          playerId: context.playerId,
          targetFighterIds: candidates,
          swap: { fighterId: actor.id, allyOnly, redirectDefense: Boolean(effect.replaceDefenderOnSwap) },
          optional: effect.optional,
          text: effect.text,
        };
        return { state: { ...state, metadata: { ...state.metadata, pendingEffects: [...queue, pending] } }, result: ok({}) };
      }
      const [targetId] = await resolveTargets(state, effect, context, deps);
      const target = state.fighters.find(fighter => fighter.id === targetId);
      const actor = state.fighters.find(fighter =>
        fighter.ownerId === context.playerId && (!effect.fighterName || effect.target === EffectTarget.NAMED_FIGHTER
          ? fighter.id === context.fighterId : fighterNameMatches(fighter.name, effect.fighterName)));
      if (!actor || actor.isDefeated || actor.health <= 0 || !target ||
          [actor, target].some(fighter => fighter.effects.some(active => active.type === 'immobilized'))) {
        return noTargets();
      }
      const combat = state.metadata.combatInfo;
      if (effect.replaceDefenderOnSwap && combat?.targetFighterId !== actor.id) return noTargets();
      return {
        state: {
          ...state,
          ...(effect.replaceDefenderOnSwap && combat ? {
            metadata: { ...state.metadata, combatInfo: { ...combat, targetFighterId: target.id } },
          } : {}),
          fighters: state.fighters.map(fighter => fighter.id === actor.id
            ? { ...fighter, position: target.position }
            : fighter.id === target.id ? { ...fighter, position: actor.position } : fighter),
        },
        result: ok({ targetIds: [actor.id, target.id] }),
      };
    }

    case EffectType.MOVE:
    case EffectType.PLACE: {
      const anchor = effect.placeAdjacentToOpponent
        ? state.fighters.find(fighter => fighter.id === context.opposingFighterId)
        : effect.placeAdjacentTo
          ? state.fighters.find(fighter => fighter.ownerId === context.playerId &&
              fighterNameMatches(fighter.name, effect.placeAdjacentTo!))
          : undefined;
      if ((effect.placeAdjacentTo || effect.placeAdjacentToOpponent) &&
          (!anchor || anchor.isDefeated || anchor.health <= 0)) return noTargets();
      const opposingZone = effect.target === EffectTarget.OPPONENT_FIGHTERS_IN_ZONE;
      const fighterIds = opposingZone && anchor
        ? state.fighters.filter(fighter => fighter.ownerId !== context.playerId &&
            !fighter.isDefeated && fighter.health > 0 &&
            deps.adjacencyService.isInSameZone(state, anchor.position, fighter.position)).map(fighter => fighter.id)
        : await resolveTargets(state, effect, context, deps);
      if ((effect.type === EffectType.MOVE || anchor) && fighterIds.length === 0) {
        return noTargets();
      }
      const text = effect.text ?? `${effect.type} ${value || ''}`.trim();

      const isEach =
        (effect.type === EffectType.MOVE || effect.target === EffectTarget.EACH_OWN_FIGHTER) &&
        (effect.target === EffectTarget.EACH_OWN_FIGHTER ||
          effect.target === EffectTarget.EACH_FIGHTER ||
          (effect.type === EffectType.MOVE && effect.target === EffectTarget.ALL_ENEMIES && !effect.chooseTarget) ||
          (effect.target === EffectTarget.NAMED_FIGHTER && Boolean(effect.fighterName)));
      if (isEach && fighterIds.length > 0) {
        const pendings = fighterIds.map((fid, i) => {
          const fighter = state.fighters.find((f) => f.id === fid);
          return {
            id: `${effect.id}-p${(state.metadata.pendingEffects?.length ?? 0) + i}`,
            type: effect.type === EffectType.PLACE ? 'PLACE' as const : 'MOVE' as const,
            playerId: context.playerId,
            fighterIds: [fid],
            value: value || undefined,
            fighterName: effect.target === EffectTarget.NAMED_FIGHTER ? effect.fighterName : undefined,
            targetsOpponent: fighter ? fighter.ownerId !== context.playerId : false,
            optional: effect.target === EffectTarget.EACH_FIGHTER ? true : effect.optional,
            canPassThroughEnemies: effect.canPassThroughEnemies === true,
            canPassThroughEnemySidekicks: effect.canPassThroughEnemySidekicks,
            text,
          };
        });
        const next: GameState = {
          ...state,
          metadata: {
            ...state.metadata,
            pendingEffects: [...(state.metadata.pendingEffects ?? []), ...pendings],
          },
        };
        return {
          state: next,
          result: ok({ targetIds: fighterIds, message: `Ожидает выбора: ${text} (×${pendings.length})` }),
        };
      }

      if (effect.type === EffectType.MOVE && (effect.target === EffectTarget.COMBAT_FIGHTER || effect.target === EffectTarget.ANY_FIGHTER)) {
        const participants = effect.target === EffectTarget.ANY_FIGHTER ? fighterIds : context.combat
          ? [context.combat.attackerFighterId, context.combat.targetFighterId]
          : [];
        const living = participants.filter((id) =>
          state.fighters.some((f) => f.id === id && !f.isDefeated && f.health > 0),
        );
        if (living.length === 0) {
          return { state, result: { success: false, effectId: effect.id, targetIds: [], message: 'Нет живых участников боя' } };
        }
        const pending = {
          id: `${effect.id}-p${(state.metadata.pendingEffects?.length ?? 0)}`,
          type: 'MOVE' as const,
          playerId: context.playerId,
          fighterIds: living,
          value: value || undefined,
          anyOwner: true,
          damagePerAdjacentAlly: effect.damagePerAdjacentAlly,
          optional: effect.optional,
          text,
        };
        const next: GameState = {
          ...state,
          metadata: {
            ...state.metadata,
            pendingEffects: [...(state.metadata.pendingEffects ?? []), pending],
          },
        };
        return {
          state: next,
          result: ok({ targetIds: living, message: `Ожидает выбора: ${text}` }),
        };
      }

      const excluded = effect.excludeZonesOfFighterName ? state.fighters.filter(fighter =>
        fighter.ownerId === context.playerId && fighterNameMatches(fighter.name, effect.excludeZonesOfFighterName!) &&
        !fighter.isDefeated && fighter.health > 0) : undefined;
      const allowedCells = excluded ? state.boardState.cells.flat().filter(cell =>
        isCellPassable(cell) && isFreeEndpoint(state, '', cell) && excluded.every(fighter =>
          !deps.adjacencyService.isInSameZone(state, fighter.position, cell))).map(({ x, y }) => ({ x, y })) : undefined;
      if (allowedCells?.length === 0 || (effect.target === EffectTarget.COMBAT_FIGHTER && fighterIds.length === 0)) return noTargets();
      const zoneSelfFighter = effect.zoneSelf
        ? state.fighters.find(fighter => fighter.id === context.fighterId && !fighter.isDefeated && fighter.health > 0)
        : undefined;
      if (effect.zoneSelf && !zoneSelfFighter) return noTargets();
      const pending = {
        id: `${effect.id}-p${(state.metadata.pendingEffects?.length ?? 0)}`,
        type: effect.type === EffectType.MOVE ? ('MOVE' as const) : ('PLACE' as const),
        playerId: context.playerId,
        fighterIds: zoneSelfFighter
          ? [zoneSelfFighter.id]
          : (context.combat || anchor || effect.zoneFighterName || effect.chooseTarget) && fighterIds.length
            ? fighterIds : undefined,
        value: value || undefined,
        fighterName: effect.fighterName,
        zoneFighterName: zoneSelfFighter ? zoneSelfFighter.name : effect.zoneFighterName,
        zoneFighterId: zoneSelfFighter?.id,
        targetsOpponent: opposingZone || effect.target === EffectTarget.OPPOSING_FIGHTER || effect.target === EffectTarget.ALL_ENEMIES,
        anchor: anchor?.position,
        allowedCells,
        anyOwner: effect.target === EffectTarget.COMBAT_FIGHTER,
        immobilizeAfterPlace: effect.immobilizeAfterPlace,
        optional: effect.optional,
        canPassThroughEnemies: effect.canPassThroughEnemies === true,
        canPassThroughEnemySidekicks: effect.canPassThroughEnemySidekicks,
        damagePassed: effect.damagePassed,
        damageAdjacentAfterPlace: effect.damageAdjacentAfterPlace,
        text,
      };
      const next: GameState = {
        ...state,
        metadata: {
          ...state.metadata,
          pendingEffects: [...(state.metadata.pendingEffects ?? []), pending],
        },
      };
      return {
        state: next,
        result: ok({ message: `Ожидает выбора: ${text}` }),
      };
    }

    case EffectType.RETURN_DEFEATED: {
      const matchingSidekicks = state.fighters.filter(
        (f) =>
          f.ownerId === context.playerId &&
          (f.isDefeated === true || (effect.repositionIfAllAlive && f.type === FighterType.MINION && f.health > 0)) &&
          fighterNameMatches(f.name, effect.fighterName ?? ''),
      );
      const reserves = matchingSidekicks.filter(fighter => fighter.isDefeated);
      const candidates = reserves.length > 0 ? reserves : matchingSidekicks;
      const opponent = effect.reviveAsAttacker ? state.fighters.find(fighter => fighter.id === context.opposingFighterId) : undefined;
      const allowedCells = opponent && state.boardState.cells.flat().filter(cell =>
        isCellPassable(cell) && isFreeEndpoint(state, '', cell) &&
        deps.adjacencyService.isInSameZone(state, opponent.position, cell)).map(({ x, y }) => ({ x, y }));
      if (effect.reviveAsAttacker && (!candidates.length || !allowedCells?.length)) {
        return applySubEffect(state, { ...effect, type: EffectType.GAIN_ACTION, value: 1 }, context);
      }
      if (candidates.length === 0) {
        return { state, result: ok({ message: 'Нет поверженных бойцов для возврата' }) };
      }
      const fallbackText = reserves.length ? 'Верните поверженного помощника' : 'Переместите помощника';
      const text = effect.text ?? (effect.repositionIfAllAlive ? fallbackText : `Return a defeated ${effect.fighterName}`);
      const ids = value > 1 ? candidates.map(fighter => [fighter.id]) : [candidates.map(fighter => fighter.id)];
      const pendings: PendingEffect[] = ids.map((fighterIds, index) => ({
        id: `${effect.id}-p${(state.metadata.pendingEffects?.length ?? 0) + index}`,
        type: 'PLACE', playerId: context.playerId, fighterIds, zoneFighterName: effect.zoneFighterName,
        allowedCells, reviveAsAttacker: effect.reviveAsAttacker, restoreFullHealth: reserves.length > 0,
        optional: effect.optional ?? value <= 1, text,
      }));
      const next: GameState = {
        ...state,
        metadata: {
          ...state.metadata,
          pendingEffects: [...(state.metadata.pendingEffects ?? []), ...pendings],
        },
      };
      return {
        state: next,
        result: ok({ message: `Ожидает выбора: ${text}` }),
      };
    }

    default:
      return null;
  }
}
