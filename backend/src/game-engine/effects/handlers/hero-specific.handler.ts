import type { PendingEffect } from '../../models';
import { FighterType } from '../../models';
import { CardEffect, EffectTarget, EffectType } from '../../models/card.model';
import { beowulfRage, changeRage, playerBeowulf } from '../../engine/fighter-damage';
import { HYDE, JEKYLL, setJekyllForm } from '../../engine/jekyll-hyde';
import { isCellPassable, isFreeEndpoint } from '../../movement/traversal';
import { toggleHeroStance } from '../../abilities/ability-rules';
import { availableClone, WUKONG_SLUG } from '../../engine/wukong';
import { offerSistersSpell } from '../../engine/sisters';
import { setShakespeareLine, shakespeareLine } from '../../engine/shakespeare';
import { discardGlamour } from '../../engine/titania';
import { changeExpansionCounter, expansionCounterFor } from '../../engine/expansion-abilities';
import { isTrick, trickOwner } from '../../engine/loki';
import {
  type ApplyOutcome,
  type EffectRunContext,
  applyHeal,
  opponentPlayerId,
} from './effect-handler.types';

export async function handleHeroSpecificEffect(ctx: EffectRunContext): Promise<ApplyOutcome | null> {
  const { state, effect, context, value, ok, noTargets, deps, applySubEffect } = ctx;

  switch (effect.type) {
    case EffectType.HAMLET_CYCLE: {
      const hand = state.handZones[context.playerId]?.cards ?? [];
      const count = hand.filter(card => card.id !== context.card.id).length;
      if (!count) return applySubEffect(state, { ...effect, type: EffectType.GAIN_ACTION, value: 1 }, context);
      const queue = state.metadata.pendingEffects ?? [];
      const pending: PendingEffect = {
        id: `${effect.id}-${state.sequenceNumber}`, type: 'CHOOSE_ONE',
        playerId: context.playerId, hamletCycle: 'BOTTOM_COUNT',
        options: Array.from({ length: count + 1 }, (_, index) => ({ index, label: String(index) })),
        text: 'Сколько карт положить под колоду?',
      };
      return { state: { ...state, metadata: { ...state.metadata, pendingEffects: [...queue, pending] } }, result: ok({}) };
    }

    case EffectType.HAMLET_RANDOM_DISCARD: {
      const opponent = opponentPlayerId(state, context);
      if (!opponent || !state.handZones[opponent]?.cards.length) return noTargets();
      const { discardedCard, gameState } = await deps.deckManagement.discardRandomCard(state, opponent, context.playerId);
      const fighter = state.fighters.find(item => item.ownerId === context.playerId && item.type === FighterType.HERO &&
        (item.heroSlug ?? item.heroId) === 'hamlet' && !item.isDefeated && item.health > 0);
      const heal = context.wonCombat && fighter ? discardedCard.boostValue ?? 0 : 0;
      return {
        state: heal && fighter ? applyHeal(gameState, fighter.id, heal) : gameState,
        result: ok({ targetIds: [opponent], valueApplied: heal }),
      };
    }

    case EffectType.HAMLET_RECOVER_TOP: {
      const { playerId } = context;
      const pile = state.discardPiles[playerId] ?? [];
      const found = state.metadata.combatInfo?.spentBoostCardIds?.[playerId]?.at(-1);
      const card = pile.find(item => item.id === found);
      const hand = state.handZones[playerId];
      if (!card || !hand) return noTargets();
      return {
        state: {
          ...state,
          discardPiles: { ...state.discardPiles, [playerId]: pile.filter(item => item.id !== card.id) },
          handZones: { ...state.handZones, [playerId]: { ...hand, cards: [...hand.cards, { ...card, isVisible: false }] } },
        },
        result: ok({ targetIds: [playerId] }),
      };
    }

    case EffectType.SISTERS_CAST:
      return { state: offerSistersSpell(state, context.playerId, 2), result: ok({}) };

    case EffectType.SISTERS_CAULDRON: {
      const { playerId } = context;
      const operation = effect.cauldronOperation;
      if (!operation) return noTargets();
      const queue = state.metadata.pendingEffects ?? [];
      const combat = state.metadata.combatInfo;
      const cards = operation === 'RECOVER' || operation === 'REMEDY' ? state.metadata.cauldrons?.[playerId] ?? [] : operation === 'REFILL'
        ? (state.discardPiles[playerId] ?? []).filter(card => card.id !== combat?.attackerCardId && card.id !== combat?.defenderCardId)
        : (state.decks[playerId]?.drawPile ?? []).slice(0, 1);
      if (!cards.length) return noTargets();
      const choicePlayer = operation === 'REVEAL_TOP_FOR_BOOST' ? opponentPlayerId(state, context) : playerId;
      if (!choicePlayer) return noTargets();
      const pending: PendingEffect = operation === 'DECK_TOP' || operation === 'REVEAL_TOP_FOR_BOOST' ? {
        id: `${effect.id}-${state.sequenceNumber}`, type: 'CHOOSE_ONE', playerId: choicePlayer,
        options: [{ index: 0, label: 'Взять в руку' }, { index: 1, label: 'Положить в котёл' }],
        sistersDeckTop: { cardId: cards[0].id, ownerId: playerId, combatBoost: operation === 'REVEAL_TOP_FOR_BOOST' },
        text: cards[0].nameRu ?? cards[0].name,
      } : operation === 'REMEDY' ? {
        id: `${effect.id}-${state.sequenceNumber}`, type: 'CHOOSE_ONE', playerId, cauldronRemedy: true,
        options: Array.from({ length: 1 + Math.min(cards.length, 3) }, (_, index) => ({ index, label: String(index) })),
        text: 'Сколько карт сбросить из котла?',
      } : {
        id: `${effect.id}-${state.sequenceNumber}`, type: 'REVEALED_CARD_CHOICE', playerId, cardOwnerId: playerId,
        value: 1,
        revealedCards: cards, cardChoice: operation === 'RECOVER' ? 'RECOVER_CAULDRON' : 'MOVE_DISCARD_TO_CAULDRON',
        text: operation === 'RECOVER' ? 'Возьмите карту из котла' : 'Переложите карту из сброса в котёл',
      };
      return { state: { ...state, metadata: { ...state.metadata, pendingEffects: [...queue, pending] } }, result: ok({}) };
    }

    case EffectType.SHAKESPEARE_LINE_CARD: {
      const { playerId } = context;
      const line = shakespeareLine(state, playerId);
      const card = value ? line.find(item => item.id === context.card.id) : line[0];
      const hand = state.handZones[playerId];
      if (!card || !hand) return noTargets();
      if (effect.optional) {
        const queue = state.metadata.pendingEffects ?? [];
        const pending: PendingEffect = {
          id: `${effect.id}-${state.sequenceNumber}`, type: 'CHOOSE_ONE', playerId,
          options: [{ index: 0, label: `Вернуть «${card.nameRu ?? card.name}»` }],
          optionEffects: [[{ ...effect, optional: false }]], effectContext: context, optional: true,
        };
        return { state: { ...state, metadata: { ...state.metadata, pendingEffects: [...queue, pending] } }, result: ok({}) };
      }
      return {
        state: setShakespeareLine({
          ...state,
          handZones: { ...state.handZones, [playerId]: { ...hand, cards: [...hand.cards, { ...card, isVisible: false }] } },
        }, playerId, line.filter(item => item.id !== card.id)),
        result: ok({ targetIds: [playerId] }),
      };
    }

    case EffectType.TITANIA_GLAMOUR: {
      const { playerId } = context;
      const operation = effect.glamourOperation;
      if (!operation) return noTargets();
      const glamour = state.metadata.glamours?.[playerId];
      const queue = state.metadata.pendingEffects ?? [];
      if (operation === 'RECOVER') {
        if (!glamour?.discard.length) return noTargets();
        const pending: PendingEffect = {
          id: `${effect.id}-${state.sequenceNumber}`, type: 'CHOOSE_ONE', playerId,
          glamourChoices: glamour.discard, options: glamour.discard.map((label, index) => ({ index, label })),
          text: 'Верните сброшенный гламур под колоду',
        };
        return { state: { ...state, metadata: { ...state.metadata, pendingEffects: [...queue, pending] } }, result: ok({}) };
      }
      if (!glamour?.active) return operation === 'DRAW'
        ? applySubEffect(state, { ...effect, type: EffectType.DRAW_CARD, value: 1 }, context) : noTargets();
      if (effect.optional !== false) {
        const pending: PendingEffect = {
          id: `${effect.id}-${state.sequenceNumber}`, type: 'CHOOSE_ONE', playerId,
          options: [{ index: 0, label: 'Сбросить гламур' }], effectContext: context,
          optionEffects: [[{ ...effect, optional: false }]], optional: true,
          declineDraw: operation === 'DRAW' ? { playerId, count: 1 } : undefined,
        };
        return { state: { ...state, metadata: { ...state.metadata, pendingEffects: [...queue, pending] } }, result: ok({}) };
      }
      const nextState = discardGlamour(state, playerId);
      if (operation === 'CANCEL') return applySubEffect(nextState, { ...effect, type: EffectType.CANCEL_EFFECTS }, context);
      if (operation === 'SET_VALUE') return { state: nextState, result: ok({ valueApplied: 5 }), setValue: 5 };
      if (operation === 'PLACE') return applySubEffect(nextState, { ...effect, type: EffectType.PLACE, target: EffectTarget.SELF }, context);
      return applySubEffect(nextState, { ...effect, type: EffectType.DRAW_CARD, value: 2 }, context);
    }

    case EffectType.CHANGE_EXPANSION_COUNTER: {
      if (!effect.expansionCounter) return noTargets();
      const next = changeExpansionCounter(state, context.playerId, effect.expansionCounter, value);
      return next ? { state: next, result: ok({ valueApplied: value }) } : noTargets();
    }

    case EffectType.BLACKBEARD_RANSOM: {
      const playerId = opponentPlayerId(state, context);
      if (!playerId) return noTargets();
      const treasury = 3 - expansionCounterFor(state, context.playerId, 'doubloons');
      const cost = effect.ransomCost;
      const after = effect.afterRansom ?? [];
      const pay = (amount: number): CardEffect => ({
        id: `${effect.id}:pay:${amount}`, type: EffectType.CHANGE_EXPANSION_COUNTER,
        timing: effect.timing, expansionCounter: 'doubloons', value: amount,
      });
      let options: { label: string; effects: readonly CardEffect[] }[];
      if (cost !== undefined && effect.ransomEffect) {
        if (treasury < cost && after.length === 0) {
          return applySubEffect(state, effect.ransomEffect, context);
        }
        options = [{ label: 'Принять эффект', effects: [effect.ransomEffect, ...after] }];
        if (treasury >= cost) options.push({ label: `Заплатить дублоны (${cost})`, effects: [pay(cost), ...after] });
      } else {
        if (treasury === 0) return noTargets();
        options = Array.from({ length: treasury + 1 }, (_, amount) => ({
          label: amount === 0 ? 'Сохранить дублоны' : `Заплатить дублоны (${amount})`,
          effects: amount === 0 ? [] : [pay(amount), {
            id: `${effect.id}:penalty:${amount}`, timing: effect.timing, type: EffectType.MODIFY_VALUE, value: -2 * amount,
          }],
        }));
      }
      const pending: PendingEffect = {
        id: `${effect.id}:ransom:${state.sequenceNumber}`, type: 'CHOOSE_ONE', playerId, effectContext: context,
        text: effect.text ?? 'Выкуп Чёрной Бороды',
        options: options.map(({ label }, index) => ({ label, index })),
        optionEffects: options.map(option => option.effects),
      };
      return {
        state: {
          ...state,
          metadata: {
            ...state.metadata,
            pendingEffects: [...(state.metadata.pendingEffects ?? []), pending],
          },
        },
        result: ok({}),
      };
    }

    case EffectType.LOKI_TRICK: {
      const playerId = context.playerId;
      const opponentId = opponentPlayerId(state, context);
      const ownerId = trickOwner(state, context.card.id);
      switch (effect.trickOperation) {
        case 'SWAP_VALUES': {
          const own = context.currentCardValue ?? 0;
          const opposing = context.currentOpposingValue ?? 0;
          return {
            state, result: ok({ valueApplied: opposing }), setValue: opposing,
            opposingValue: { value: own - opposing, locked: false },
          };
        }
        case 'SINDRI_BET': {
          if (!opponentId) return noTargets();
          const delta = -Math.min(context.currentOpposingValue ?? 0, 3);
          if (!state.handZones[opponentId]?.cards.length) {
            return { state, result: ok({ valueApplied: delta }), opposingValue: { value: delta, locked: false } };
          }
          const queue = state.metadata.pendingEffects ?? [];
          const pending: PendingEffect = {
            id: `${effect.id}:discard:${state.sequenceNumber}`, type: 'DISCARD_CARDS', playerId: opponentId,
            value: 1, optional: true, declineOpposingValue: { playerId, delta },
            text: 'Сбросьте карту или уменьшите значение своей карты на 3',
          };
          return { state: { ...state, metadata: { ...state.metadata, pendingEffects: [...queue, pending] } }, result: ok({}) };
        }
        case 'RECOVER_OWNER_DISCARD': {
          const pile = ownerId ? state.discardPiles[ownerId] ?? [] : [];
          const card = pile.at(-1);
          const hand = ownerId && state.handZones[ownerId];
          if (!ownerId || !card || !hand) return noTargets();
          return {
            state: {
              ...state,
              discardPiles: { ...state.discardPiles, [ownerId]: pile.slice(0, -1) },
              handZones: { ...state.handZones, [ownerId]: { ...hand, cards: [...hand.cards, { ...card, isVisible: false }] } },
            },
            result: ok({ targetIds: [ownerId] }),
          };
        }
        case 'HEAL_OWNER':
          return ownerId ? applySubEffect(state, {
            ...effect, type: EffectType.HEAL, value: 3, target: EffectTarget.OWN_HERO,
          }, { ...context, playerId: ownerId }) : noTargets();
        case 'REVEAL_HAND':
        case 'DISCARD_BORROWER': {
          const discard = effect.trickOperation === 'DISCARD_BORROWER';
          const source = discard ? playerId : opponentId;
          const chooser = discard ? ownerId : playerId;
          const cards = source ? state.handZones[source]?.cards.filter(card => card.id !== context.card.id) : [];
          if (!source || !chooser || !cards?.length) return noTargets();
          const pending: PendingEffect = {
            id: `${effect.id}:inspect:${state.sequenceNumber}`, playerId: chooser, type: 'CHOOSE_ONE',
            options: cards.map((card, index) => ({ index, label: `${isTrick(card) ? 'Трюк' : 'Карта'} ${index + 1}` })),
            lokiInspect: { ownerId: source, cards: cards.map(card => card.id), mode: discard ? 'DISCARD' : 'BOOST' },
            effectContext: context, text: 'Выберите закрытую карту',
          };
          return {
            state: {
              ...state,
              metadata: {
                ...state.metadata,
                pendingEffects: [...(state.metadata.pendingEffects ?? []), pending],
              },
            },
            result: ok({}),
          };
        }
        default: return noTargets();
      }
    }

    case EffectType.JILL_GADGET: {
      if (effect.gadgetOperation !== 'CANCEL' &&
          (!context.combat || context.fighterId !== context.combat.attackerFighterId)) return noTargets();
      const jill = state.fighters.find(fighter => fighter.ownerId === context.playerId &&
        fighter.type === FighterType.HERO && fighter.heroSlug === 'dr-jill-trent' && fighter.health > 0);
      const gadget = jill?.effects.find(status => status.type === 'jillGadget')?.value;
      const printedAttack = context.card.attackValue ?? 0;
      const opposingPrinted = context.opposingPrintedValue ?? 0;
      if (effect.gadgetOperation === 'CANCEL' && gadget === 0) {
        return applySubEffect(state, { ...effect, type: EffectType.CANCEL_EFFECTS }, context);
      }
      if (effect.gadgetOperation === 'BOOST' && gadget === 0 && printedAttack < opposingPrinted) {
        const owner = opponentPlayerId(state, context);
        const top = owner ? state.decks[owner]?.drawPile[0] : undefined;
        const boost = top?.boostValue ?? 0;
        return { state, result: ok({ valueApplied: boost, message: top?.nameRu || top?.name }), valueDelta: boost };
      }
      if (effect.gadgetOperation === 'HEAL' && gadget === 1 && printedAttack > opposingPrinted) {
        return applySubEffect(state, {
          ...effect, type: EffectType.HEAL, value: 1,
          target: EffectTarget.NAMED_FIGHTER, fighterName: 'Jill Trent',
        }, context);
      }
      return { state, result: ok({ valueApplied: 0 }) };
    }

    case EffectType.TRANSFORM_JEKYLL: {
      if (!context.fighterId) return noTargets();
      const form = value === 1 ? HYDE : JEKYLL;
      return { state: setJekyllForm(state, context.fighterId, form), result: ok({ targetIds: [context.fighterId], message: form }) };
    }

    case EffectType.CHANGE_SIZE: {
      const next = toggleHeroStance(state, context.playerId);
      const stance = next.metadata.heroStances?.[context.playerId];
      return {
        state: next,
        result: ok({
          targetIds: [context.playerId],
          message: next === state ? 'У героя нет стоек — размер не меняется' : `Размер: ${stance}`,
        }),
      };
    }

    case EffectType.HOUDINI_DEFEAT_RECOVERY:
      return noTargets();
    case EffectType.HOUDINI_HAND_SHIELD:
      return noTargets();

    case EffectType.SWAP_HOUDINI_COMBATANTS: {
      const combat = state.metadata.combatInfo;
      const chain = state.metadata.combatEffectContinuation;
      if (!combat || !context.combat || !context.fighterId) return noTargets();
      const allies = state.fighters.filter(fighter => fighter.ownerId === context.playerId &&
        fighter.heroSlug === 'harry-houdini' && !fighter.isDefeated && fighter.health > 0);
      const fighter = allies.find(candidate => candidate.id === context.fighterId);
      const reserve = allies.find(candidate => candidate.id !== context.fighterId);
      if (!fighter || !reserve || [fighter, reserve].some(candidate =>
        candidate.effects.some(status => status.type === 'immobilized'))) return noTargets();
      if (effect.optional) {
        const queue = state.metadata.pendingEffects ?? [];
        const pending: PendingEffect = {
          id: `${effect.id}-s${state.sequenceNumber}-p${queue.length}`,
          type: 'CHOOSE_ONE', playerId: context.playerId, card: context.card, effectContext: context,
          options: [{ index: 0, label: 'Поменять Гудини и Бесс местами' }],
          optionEffects: [[{ ...effect, optional: false }]], optional: true, text: effect.text,
        };
        return { state: { ...state, metadata: { ...state.metadata, pendingEffects: [...queue, pending] } }, result: ok({}) };
      }
      if (chain?.stage !== 'ON_REVEAL') return noTargets();
      const afterSwap = combat.attackerId === fighter.id
        ? { ...combat, attackerId: reserve.id }
        : { ...combat, targetFighterId: reserve.id };
      const remaining = chain.remaining.map(item => ({
        ...item,
        context: {
          ...item.context,
          fighterId: item.context.fighterId === fighter.id ? reserve.id : item.context.fighterId,
          opposingFighterId: item.context.opposingFighterId === fighter.id ? reserve.id : item.context.opposingFighterId,
          ...(item.context.combat && {
            combat: {
              ...item.context.combat,
              attackerFighterId: afterSwap.attackerId, targetFighterId: afterSwap.targetFighterId!,
            },
          }),
        },
      }));
      return {
        state: {
          ...state,
          fighters: state.fighters.map(candidate => candidate.id === fighter.id ? { ...candidate, position: reserve.position }
            : candidate.id === reserve.id ? { ...candidate, position: fighter.position } : candidate),
          metadata: { ...state.metadata, combatInfo: afterSwap, combatEffectContinuation: { ...chain, remaining } },
        },
        result: ok({ targetIds: [fighter.id, reserve.id] }),
      };
    }

    case EffectType.WUKONG_CLONE_SWAP: {
      const hero = state.fighters.find(fighter => fighter.id === context.fighterId && fighter.heroSlug === WUKONG_SLUG &&
        fighter.type === FighterType.HERO && !fighter.isDefeated && fighter.health > 0);
      if (!hero || hero.effects.some(status => status.type === 'immobilized')) return noTargets();
      const clone = availableClone(state, hero);
      if (!clone) return noTargets();
      const zone = hero.position;
      const allowedCells = state.boardState.cells.flatMap((row, y) => row.flatMap((cell, x) =>
        isCellPassable(cell) && isFreeEndpoint(state, clone.id, { x, y }) &&
        deps.adjacencyService.isInSameZone(state, zone, { x, y }) ? [{ x, y }] : []));
      if (!allowedCells.length) return noTargets();
      const queue = state.metadata.pendingEffects ?? [];
      const pending: PendingEffect = {
        id: `${effect.id}-s${state.sequenceNumber}-p${queue.length}`,
        type: 'PLACE', playerId: hero.ownerId, fighterIds: [hero.id], allowedCells,
        wukongSummon: { heroId: hero.id, cloneId: clone.id, replacesHero: true }, text: effect.text,
      };
      return { state: { ...state, metadata: { ...state.metadata, pendingEffects: [...queue, pending] } }, result: ok({}) };
    }

    case EffectType.MODIFY_RAGE: {
      const beowulf = playerBeowulf(state, context.playerId);
      if (!beowulf || beowulfRage(beowulf) + value < 0) return noTargets();
      return {
        state: changeRage(state, context.playerId, value),
        result: ok({ targetIds: [beowulf.id], valueApplied: Math.min(value, 3 - beowulfRage(beowulf)) }),
      };
    }

    case EffectType.RAGE_FROM_OPPONENT_DISCARD: {
      const opponentId = opponentPlayerId(state, context);
      const beowulf = playerBeowulf(state, context.playerId);
      if (!beowulf || !opponentId || !state.handZones[opponentId]?.cards.length) return noTargets();
      const discard = await deps.deckManagement.discardRandomCard(state, opponentId, context.playerId);
      const boost = discard.discardedCard?.boostValue ?? 0;
      return {
        state: changeRage(discard.gameState, context.playerId, boost),
        result: ok({ targetIds: [opponentId, beowulf.id], valueApplied: Math.min(boost, 3 - beowulfRage(beowulf)) }),
      };
    }

    default:
      return null;
  }
}
