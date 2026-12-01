import type { FighterState, GameCard, GameMutationResult, GameState } from '../../types/graphql';
import {
  ABORT_GAME,
  ATTACK,
  BEGIN_MANEUVER,
  DECLINE_PENDING_EFFECT,
  DISCARD_TO_LIMIT,
  END_TURN,
  MANEUVER,
  PLAY_DEFENSE,
  PLAY_SCHEME,
  RESOLVE_COMBAT,
  RESOLVE_PENDING_EFFECT,
  TOGGLE_DOOR,
  gqlRequest,
  type AbortGamePayload,
  type GameActionMutationKey,
  type GameActionPayload,
} from './api';
import { buildPendingResolve } from './pendingCommand';
import { cardLabel, resolveCardRef, resolveFighterRef } from './stateFormat';
import { parseManeuverCompletion } from './turn-resource-commands';
import { HELP_TEXT, type LogEntry, type PlayerKey, type PlayerSlot } from './types';

export interface CommandRunnerContext {
  gameId: string;
  getState: () => GameState | null;
  getHands: () => Record<PlayerKey, GameCard[]>;
  ensureP1: () => PlayerSlot;
  resolveActor: (action: string) => PlayerSlot;
  refreshState: (silent?: boolean) => Promise<void>;
  push: (src: LogEntry['src'], kind: LogEntry['kind'], text: string) => void;
  sys: (text: string) => void;
  err: (src: LogEntry['src'], text: string) => void;
  step: <T>(src: LogEntry['src'], title: string, fn: () => Promise<T>) => Promise<T>;
  runAction: <K extends GameActionMutationKey>(
    slot: PlayerSlot,
    title: string,
    mutation: string,
    variables: Record<string, unknown>,
    resultKey: K,
  ) => Promise<GameMutationResult>;
  clearGame: () => void;
}

export async function executeTesterCommand(parts: string[], ctx: CommandRunnerContext): Promise<void> {
  const command = parts[0]?.toLowerCase();
  if (!command) return;

  const resolveFighter = (ref: string): FighterState =>
    resolveFighterRef(ctx.getState()?.fighters ?? [], ref);

  const resolveCard = (slot: PlayerSlot, ref: string): GameCard =>
    resolveCardRef(ctx.getHands()[slot.key] ?? [], slot.key, ref);

  switch (command) {
    case 'help': {
      ctx.push('SYS', 'block', HELP_TEXT);
      return;
    }
    case 'state': {
      if (parts[1] === 'raw') {
        await ctx.refreshState(true);
        ctx.push('SYS', 'block', JSON.stringify(ctx.getState(), null, 2));
      } else {
        await ctx.refreshState();
      }
      return;
    }
    case 'hand': {
      await ctx.refreshState(true);
      const keys: PlayerKey[] =
        parts[1]?.toLowerCase() === 'p1'
          ? ['P1']
          : parts[1]?.toLowerCase() === 'p2'
            ? ['P2']
            : ['P1', 'P2'];
      for (const k of keys) {
        const hand = ctx.getHands()[k] ?? [];
        const lines = hand.length
          ? hand.map((c, i) => `  ${cardLabel(c, i)}`).join('\n')
          : '  (пусто)';
        ctx.push('SYS', 'block', `Рука ${k}:\n${lines}`);
      }
      return;
    }
    case 'move':
      throw new Error('Начните maneuver, затем выберите путь через maneuver done <c|-> f0 x,y ...');
    case 'maneuver': {
      const slot = ctx.resolveActor('maneuver');
      if (parts.length === 1) {
        const state = ctx.getState();
        if (!state) throw new Error('Сначала загрузите state');
        await ctx.runAction(
          slot,
          'beginManeuver',
          BEGIN_MANEUVER,
          { input: { gameId: ctx.gameId, expectedSequenceNumber: state.sequenceNumber } },
          'beginManeuver',
        );
        const cards = ctx.getHands()[slot.key] ?? [];
        ctx.push(
          slot.key,
          'block',
          `Рука после добора:\n${cards.map((card, index) => `  ${cardLabel(card, index)}`).join('\n')}`,
        );
        return;
      }
      if (parts[1]?.toLowerCase() !== 'done') {
        throw new Error('Сначала maneuver, затем maneuver done <c|-> [f0 x,y ... ; f1 x,y ...]');
      }
      const pending = ctx.getState()?.metadata?.pendingManeuver;
      if (!pending || pending.playerId !== slot.userId) {
        throw new Error('Нет начатого манёвра этого игрока');
      }
      const choice = parseManeuverCompletion(parts.slice(2).join(' '));
      const boostCard = choice.boostRef ? resolveCard(slot, choice.boostRef) : null;
      const moves = choice.moves.map((move) => ({
        fighterId: resolveFighter(move.fighterRef).id,
        path: move.path,
      }));
      await ctx.runAction(
        slot,
        `maneuver complete (${moves.length} бойцов, BOOST ${boostCard?.name ?? 'нет'})`,
        MANEUVER,
        { input: { gameId: ctx.gameId, maneuverId: pending.id, boostCardId: boostCard?.id ?? null, moves } },
        'maneuver',
      );
      return;
    }
    case 'discard': {
      const slot = ctx.resolveActor('discard');
      const pending = ctx.getState()?.metadata?.pendingHandDiscard;
      if (!pending || pending.playerId !== slot.userId) {
        throw new Error('Нет ожидающего сброса этого игрока');
      }
      const cardIds = parts.slice(1).map((ref) => resolveCard(slot, ref).id);
      if (cardIds.length !== pending.count || new Set(cardIds).size !== pending.count) {
        throw new Error(`Выберите ровно ${pending.count} разных экземпляров карт`);
      }
      await ctx.runAction(
        slot,
        'discardToLimit',
        DISCARD_TO_LIMIT,
        { input: { gameId: ctx.gameId, pendingId: pending.id, cardIds } },
        'discardToLimit',
      );
      return;
    }
    case 'attack': {
      const [, aRef, tRef, cRef, abRef] = parts;
      if (!aRef || !tRef || !cRef) {
        throw new Error('attack <f-атакующий> <f-цель> <c> [<abilityBoostCard>]');
      }
      const slot = ctx.resolveActor('attack');
      const attacker = resolveFighter(aRef);
      const target = resolveFighter(tRef);
      const card = resolveCard(slot, cRef);
      const abilityBoost = abRef ? resolveCard(slot, abRef) : null;
      const boosts = [abilityBoost && `ability-BOOST ${abilityBoost.name}`].filter(Boolean).join(' + ');
      const label = `attack(${attacker.name} → ${target.name}, ${card.name}${boosts ? ` + ${boosts}` : ''})`;
      await ctx.runAction(
        slot,
        label,
        ATTACK,
        {
          input: {
            gameId: ctx.gameId,
            attackerId: attacker.id,
            targetId: target.id,
            cardId: card.id,
            abilityBoostCardId: abilityBoost?.id ?? null,
          },
        },
        'attack',
      );
      return;
    }
    case 'defense': {
      const [, cRef] = parts;
      if (!cRef) throw new Error('defense <c>');
      const slot = ctx.resolveActor('defense');
      const card = resolveCard(slot, cRef);
      await ctx.runAction(
        slot,
        `playDefense(${card.name})`,
        PLAY_DEFENSE,
        { input: { gameId: ctx.gameId, cardId: card.id } },
        'playDefense',
      );
      return;
    }
    case 'scheme': {
      const [, cRef] = parts;
      if (!cRef) throw new Error('scheme <c>');
      const slot = ctx.resolveActor('scheme');
      const card = resolveCard(slot, cRef);
      await ctx.runAction(
        slot,
        `playScheme(${card.name})`,
        PLAY_SCHEME,
        { input: { gameId: ctx.gameId, cardId: card.id } },
        'playScheme',
      );
      return;
    }
    case 'resolve': {
      const slot = ctx.resolveActor('resolve');
      await ctx.runAction(
        slot,
        'resolveCombat',
        RESOLVE_COMBAT,
        { input: { gameId: ctx.gameId } },
        'resolveCombat',
      );
      return;
    }
    case 'pending': {
      const metadata = ctx.getState()?.metadata;
      const pend = metadata?.pendingEffects ?? [];
      if (metadata?.pendingManeuver) {
        ctx.sys(`Манёвр: ${metadata.pendingManeuver.id}. Завершение: maneuver done <c|-> [пути]`);
      }
      if (metadata?.pendingHandDiscard) {
        ctx.sys(`Сбросьте ${metadata.pendingHandDiscard.count} карт: discard <c> [...]`);
      }
      if (pend.length === 0 && !metadata?.pendingManeuver && !metadata?.pendingHandDiscard) {
        ctx.sys('Отложенных эффектов нет');
      } else {
        pend.forEach((p) => {
          const revealed = p.revealedCards?.length
            ? ` · revealed: ${p.revealedCards.map((c, i) => `c${i}=${c.name ?? c.id}`).join(', ')}`
            : p.revealedCount
              ? ` · revealed: ${p.revealedCount} карт (скрыты)`
              : '';
          ctx.sys(
            `⏳ ${p.id} [${p.type}${p.value ? ` ${p.value}` : ''}${p.optional ? ' optional' : ''}] ${p.text ?? ''}${revealed}`,
          );
        });
      }
      return;
    }
    case 'peffect': {
      const slot = ctx.resolveActor('peffect');
      const built = buildPendingResolve(parts, {
        pendingEffects: ctx.getState()?.metadata?.pendingEffects ?? [],
        resolveCard: (ref) => resolveCard(slot, ref),
        resolveFighter,
      });
      await ctx.runAction(
        slot,
        built.label,
        RESOLVE_PENDING_EFFECT,
        { input: { gameId: ctx.gameId, ...built.input } },
        'resolvePendingEffect',
      );
      return;
    }
    case 'pdecline': {
      const [, effId] = parts;
      if (!effId) throw new Error('pdecline <effectId>');
      const slot = ctx.resolveActor('pdecline');
      await ctx.runAction(
        slot,
        `declinePendingEffect(${effId})`,
        DECLINE_PENDING_EFFECT,
        { input: { gameId: ctx.gameId, effectId: effId } },
        'declinePendingEffect',
      );
      return;
    }
    case 'end': {
      const metadata = ctx.getState()?.metadata;
      if (
        (metadata?.actionsRemaining ?? 2) > 0 ||
        metadata?.pendingManeuver ||
        metadata?.pendingHandDiscard ||
        metadata?.pendingEffects?.length
      ) {
        throw new Error('Сначала выполните все действия и ожидающие выборы');
      }
      const slot = ctx.resolveActor('end');
      await ctx.runAction(
        slot,
        'endTurn',
        END_TURN,
        { input: { gameId: ctx.gameId } },
        'endTurn',
      );
      return;
    }
    case 'door': {
      const [, x, y] = parts;
      if (x == null || y == null) throw new Error('door <x> <y>');
      const slot = ctx.resolveActor('door');
      await ctx.runAction(
        slot,
        `toggleDoor(${x},${y})`,
        TOGGLE_DOOR,
        { input: { gameId: ctx.gameId, x: Number(x), y: Number(y) } },
        'toggleDoor',
      );
      return;
    }
    case 'abort': {
      const p1 = ctx.ensureP1();
      await ctx.step('P1', 'abortGame', () =>
        gqlRequest<AbortGamePayload>(ABORT_GAME, { gameId: ctx.gameId }, p1.token),
      );
      ctx.push('P1', 'ok', '✔ Игра прервана');
      ctx.clearGame();
      return;
    }
    default:
      ctx.err('SYS', `Неизвестная команда «${command}». help — список команд`);
  }
}

export async function runTypedGameAction<K extends GameActionMutationKey>(
  slot: PlayerSlot,
  title: string,
  mutation: string,
  variables: Record<string, unknown>,
  resultKey: K,
  callbacks: {
    step: <T>(src: LogEntry['src'], title: string, fn: () => Promise<T>) => Promise<T>;
    push: (src: LogEntry['src'], kind: LogEntry['kind'], text: string) => void;
    acceptState: (rawState: string | null, viewer: PlayerKey) => void;
  },
): Promise<GameMutationResult> {
  return callbacks.step(slot.key, title, async () => {
    const data = await gqlRequest<GameActionPayload<K>>(mutation, variables, slot.token);
    const result = data[resultKey];
    callbacks.push(slot.key, 'ok', `✔ ${title} (seq ${result.sequenceNumber}, фаза ${result.phase})`);
    callbacks.acceptState(result.state, slot.key);
    return result;
  });
}
