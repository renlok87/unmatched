import type { GameState, PendingEffect } from '../../models';
import { EffectTarget, EffectTiming, EffectType } from '../../models/card.model';
import { beowulfRage, damageOrOfferArchers, playerBeowulf } from '../../engine/fighter-damage';
import { expansionCounterFor } from '../../engine/expansion-abilities';
import { fighterNameMatches } from '../fighter-name';
import {
  type ApplyOutcome,
  type EffectRunContext,
  applyHeal,
  fightersInZoneOf,
  opponentPlayerId,
} from './effect-handler.types';
import { computeCount, resolveTargets } from './effect-conditions.helper';

export async function handleDamageHealEffect(ctx: EffectRunContext): Promise<ApplyOutcome | null> {
  const { state, effect, context, value, ok, noTargets, deps } = ctx;

  switch (effect.type) {
    case EffectType.DEFEAT_FIGHTER: {
      const targets = await resolveTargets(state, effect, context, deps);
      if (!targets.length) return noTargets();
      const next = {
        ...state,
        fighters: state.fighters.map(fighter =>
          targets.includes(fighter.id) ? { ...fighter, health: 0 } : fighter),
      };
      const resolved = deps.abilityRegistry ? await deps.abilityRegistry.triggerNewDefeats(state, next) : next;
      return { state: resolved, result: ok({ targetIds: targets }) };
    }

    case EffectType.DAMAGE: {
      const top = effect.damageFromTopBoost ? state.decks[context.playerId]?.drawPile[0] : undefined;
      if (effect.damageFromTopBoost && !top) return noTargets();
      const damage = top ? top.boostValue ?? 0 : effect.opposingCardValue === 'printed' ? context.opposingPrintedValue ?? 0 : value;
      if (effect.target === EffectTarget.ANY_FIGHTER && effect.timing === EffectTiming.ON_BOOST) {
        const targets = state.fighters.filter(fighter => !fighter.isDefeated && fighter.health > 0).map(fighter => fighter.id);
        if (!targets.length) return noTargets();
        const queue = state.metadata.pendingEffects ?? [];
        const pending: PendingEffect = {
          id: `${effect.id}-s${state.sequenceNumber}-p${queue.length}`,
          type: 'TARGET_FIGHTER', playerId: context.playerId, targetFighterIds: targets, damage, text: effect.text,
        };
        return { state: { ...state, metadata: { ...state.metadata, pendingEffects: [...queue, pending] } }, result: ok({}) };
      }
      if (effect.target === EffectTarget.ANY_ADJACENT_FIGHTER) {
        const anchor = effect.fighterName
          ? state.fighters.find(fighter =>
              fighter.ownerId === context.playerId &&
              !fighter.isDefeated && fighter.health > 0 &&
              fighterNameMatches(fighter.name, effect.fighterName!))
          : state.fighters.find(fighter => fighter.id === context.fighterId && !fighter.isDefeated && fighter.health > 0);
        if (!anchor) return noTargets();
        const targets: string[] = [];
        for (const fighter of state.fighters) {
          if (fighter.id !== anchor.id && !fighter.isDefeated && fighter.health > 0 &&
              await deps.adjacencyService.isAdjacent(state, anchor.position, fighter.position)) {
            targets.push(fighter.id);
          }
        }
        if (targets.length === 0) {
          if (!top) return noTargets();
          return { state: await deps.deckManagement.drawCards(state, context.playerId, 1), result: ok({ valueApplied: 1 }) };
        }
        const queue = state.metadata.pendingEffects ?? [];
        const pending: PendingEffect = {
          id: `${effect.id}-s${state.sequenceNumber}-p${queue.length}`,
          type: 'TARGET_FIGHTER', playerId: context.playerId, targetFighterIds: targets, damage,
          optional: effect.optional,
          damageTargetsRemaining: effect.maxTargets,
          healAttackerOnDamageId: effect.healPerDamage ? context.fighterId : undefined,
          recoverCardOnDefeatId: effect.recoverSourceOnDefeat ? context.card.id : undefined,
          drawAfterDamage: top ? 1 : undefined,
          text: top ? `${top.nameRu ?? top.name}: выберите соседнюю цель (${damage} урона)` : effect.text,
        };
        return {
          state: { ...state, metadata: { ...state.metadata, pendingEffects: [...queue, pending] } },
          result: ok({ targetIds: targets, valueApplied: damage, message: 'Ожидает выбора соседнего бойца' }),
        };
      }
      if (effect.target === EffectTarget.ANY_FIGHTER_IN_ZONE) {
        const zoneTargets = fightersInZoneOf(state, effect.fighterName ?? '', deps.adjacencyService);
        if (zoneTargets.length === 0) {
          return noTargets();
        }
        const pending = {
          id: `${effect.id}-p${state.metadata.pendingEffects?.length ?? 0}`,
          type: 'TARGET_FIGHTER' as const,
          playerId: context.playerId,
          targetFighterIds: zoneTargets,
          damage,
          text: effect.text ?? `Deal ${value} damage to any one fighter in ${effect.fighterName}'s zone`,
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
          result: ok({ targetIds: zoneTargets, message: `Ожидает выбора цели: ${pending.text}` }),
        };
      }
      const targets = await resolveTargets(state, effect, context, deps);
      if (targets.length === 0) {
        return noTargets();
      }
      if (effect.optional && !effect.chooseTarget) {
        const queue = state.metadata.pendingEffects ?? [];
        const pending: PendingEffect = {
          id: `${effect.id}-${state.sequenceNumber}`, type: 'CHOOSE_ONE', playerId: context.playerId,
          options: [{ index: 0, label: `Нанести ${damage} урона каждому` }], effectContext: context,
          optionEffects: [[{ ...effect, optional: false }]], optional: true,
        };
        return { state: { ...state, metadata: { ...state.metadata, pendingEffects: [...queue, pending] } }, result: ok({}) };
      }
      if (effect.chooseTarget) {
        const queue = state.metadata.pendingEffects ?? [];
        const pending: PendingEffect = {
          id: `${effect.id}-s${state.sequenceNumber}-p${queue.length}`,
          type: 'TARGET_FIGHTER', playerId: context.playerId, targetFighterIds: targets,
          damage, optional: effect.optional, text: effect.text,
        };
        return {
          state: { ...state, metadata: { ...state.metadata, pendingEffects: [...queue, pending] } },
          result: ok({ targetIds: targets, valueApplied: damage, message: 'Ожидает выбора бойца' }),
        };
      }
      let next = state;
      for (const t of targets) next = damageOrOfferArchers(next, t, damage);
      if (effect.healPerDamage && context.fighterId) {
        const dealt = targets.reduce((sum, id) => sum + Math.max(0,
          (state.fighters.find(fighter => fighter.id === id)?.health ?? 0) -
          (next.fighters.find(fighter => fighter.id === id)?.health ?? 0)), 0);
        next = applyHeal(next, context.fighterId, dealt);
      }
      if (deps.abilityRegistry) next = await deps.abilityRegistry.triggerNewDefeats(state, next);
      return { state: next, result: ok({ targetIds: targets, valueApplied: damage }) };
    }

    case EffectType.HEAL: {
      const targets = await resolveTargets(state, effect, context, deps);
      if (targets.length === 0) {
        return noTargets();
      }
      let next = state;
      const amount = effect.count ? await computeCount(state, effect, context, deps) : value;
      for (const t of targets) next = applyHeal(next, t, amount);
      return { state: next, result: ok({ targetIds: targets, valueApplied: amount }) };
    }

    case EffectType.SET_HEALTH: {
      const target = state.fighters.find((f) =>
        fighterNameMatches(f.name, effect.fighterName ?? ''),
      );
      if (!target) {
        return { state, result: { success: false, effectId: effect.id, targetIds: [], message: `Боец «${effect.fighterName}» не найден` } };
      }
      const threshold = effect.threshold ?? 0;
      if (target.isDefeated || target.health <= 0) {
        return { state, result: ok({ targetIds: [target.id], message: `«${target.name}» повержён — здоровье не устанавливается` }) };
      }
      if (target.health > threshold) {
        return { state, result: ok({ targetIds: [target.id], valueApplied: 0, message: `HP ${target.health} > ${threshold} — без изменений` }) };
      }
      const next: GameState = {
        ...state,
        fighters: state.fighters.map((f) =>
          f.id === target.id ? { ...f, health: value } : f,
        ),
      };
      return { state: next, result: ok({ targetIds: [target.id], valueApplied: value, message: `HP установлен: ${value}` }) };
    }

    case EffectType.ZONE_AREA_DAMAGE: {
      const anchor = state.fighters.find((f) =>
        fighterNameMatches(f.name, effect.zoneFighterName ?? ''),
      );
      if (!anchor) {
        return { state, result: { success: false, effectId: effect.id, targetIds: [], message: `Боец «${effect.zoneFighterName}» не на доске — зона не определена` } };
      }
      const pending: PendingEffect = {
        id: `${effect.id}-p${state.metadata.pendingEffects?.length ?? 0}`,
        type: 'CHOOSE_SPACE',
        stage: 1,
        playerId: context.playerId,
        zoneFighterName: effect.zoneFighterName,
        damage: value,
        drawIfDefeated: effect.drawIfDefeated,
        text: effect.text ?? `Choose any space in ${effect.zoneFighterName}'s zone`,
      };
      const next: GameState = {
        ...state,
        metadata: {
          ...state.metadata,
          pendingEffects: [...(state.metadata.pendingEffects ?? []), pending],
        },
      };
      return { state: next, result: ok({ targetIds: [context.playerId], message: `Ожидает выбора: ${pending.text}` }) };
    }

    case EffectType.IMMOBILIZE: {
      const targets = await resolveTargets(state, effect, context, deps);
      let next = state;
      for (const t of targets) {
        next = {
          ...next,
          fighters: next.fighters.map((f) =>
            f.id === t
              ? {
                  ...f,
                  effects: [
                    ...f.effects,
                    { type: 'immobilized', duration: 'turn' as const, source: effect.id },
                  ],
                }
              : f,
          ),
        };
      }
      return { state: next, result: ok({ targetIds: targets }) };
    }

    case EffectType.GAIN_ACTION: {
      if (effect.target === EffectTarget.OPPONENT_PLAYER &&
        opponentPlayerId(state, context) !== state.currentTurnPlayerId) return noTargets();
      const next: GameState = {
        ...state,
        metadata: {
          ...state.metadata,
          actionsRemaining: (state.metadata.actionsRemaining ?? 0) + (value || 1),
        },
      };
      return { state: next, result: ok({ valueApplied: value || 1 }) };
    }

    case EffectType.END_TURN: {
      const next: GameState = {
        ...state,
        metadata: { ...state.metadata, actionsRemaining: 0 },
      };
      return { state: next, result: ok({ message: 'Ход завершается' }) };
    }

    case EffectType.ONGOING_SCHEME: {
      const current = state.metadata.ongoingSchemes?.[context.playerId] ?? [];
      if (current.some(card => card.id === context.card.id)) {
        return { state, result: ok({ message: 'Постоянная схема уже активна' }) };
      }
      const next: GameState = {
        ...state,
        metadata: {
          ...state.metadata,
          ongoingSchemes: {
            ...(state.metadata.ongoingSchemes ?? {}),
            [context.playerId]: [...current, context.card],
          },
        },
      };
      return { state: next, result: ok({ message: `Постоянная схема «${context.card.name}» активна` }) };
    }

    case EffectType.CHOOSE_ONE: {
      const beowulf = playerBeowulf(state, context.playerId);
      const options = (effect.options ?? []).filter(option =>
        (option.requiredRage === undefined || (beowulf && beowulfRage(beowulf) >= option.requiredRage)) &&
        (option.requiredCoils === undefined ||
          expansionCounterFor(state, context.playerId, 'teslaCoils') >= option.requiredCoils));
      const text = effect.text ?? 'Choose one';
      if (options.length === 0) {
        if (effect.options?.length) return noTargets();
        return {
          state,
          result: { success: false, effectId: effect.id, targetIds: [], manual: true, message: text },
          manual: text,
        };
      }
      const pending = {
        id: `${effect.id}-p${state.metadata.pendingEffects?.length ?? 0}`,
        type: 'CHOOSE_ONE' as const,
        playerId: context.playerId,
        chooseCount: effect.chooseCount ?? 1,
        options: options.map((o, i) => ({ index: i, label: o.label })),
        optionEffects: options.map((o) => o.effects),
        card: context.card,
        effectContext: context,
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
        result: ok({ message: `Ожидает выбора: ${text}` }),
      };
    }

    default:
      return null;
  }
}
