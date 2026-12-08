/**
 * Deck Management Service
 *
 * Управление всеми операциями с картами:
 * - Вытягивание карт
 * - Сброс карт
 * - Перетасовка колоды
 * - Проверка лимитов руки
 */

import { Injectable, Logger, NotFoundException, Optional } from '@nestjs/common';
import { GameState, GamePhase } from '../models/game-state.model';
import { applyTerminalState } from '../engine/terminal-state';
import { damageFighter } from '../engine/fighter-damage';
import { HeroAbilityRegistry } from '../abilities/hero-ability-registry';
import { Card, DeckState, HandZone } from '../models/card.model';
import { stateRandomInt, stateShuffle } from '../engine/rng';
import { addToCauldron, playerUsesCauldron } from '../engine/sisters';
import { offerTrickRecovery } from '../engine/loki';
import { selectQaDrawCards } from './qa-hand-refill.helper';

/**
 * Результат операции с колодой
 */
export interface DeckOperationResult {
  readonly success: boolean;
  readonly gameState: GameState;
  readonly drawnCards?: readonly Card[];
  readonly discardedCard?: Card;
  readonly error?: string;
}

@Injectable()
export class DeckManagementService {
  constructor(@Optional() private readonly abilityRegistry?: HeroAbilityRegistry) {}

  private readonly logger = new Logger(DeckManagementService.name);

  // initializeDeck/createHeroCards удалены (A8): были заглушками с
  // hardcoded-картами; реальные колоды раздаёт GameInitializationService
  // из карт героя в БД (hero.cards × count)

  /**
   * Вытягивание указанного количества карт. Лимит руки применяется только
   * в конце хода: он не отменяет добор или урон от истощения.
   * @param state Текущее состояние
   * @param userId ID пользователя
   * @param count Количество карт для вытягивания
   * @returns Обновленное состояние
   */
  async drawCards(
    state: GameState,
    userId: string,
    count: number,
  ): Promise<GameState> {
    state = applyTerminalState(state);
    if (state.phase === GamePhase.GAME_OVER) return state;
    this.logger.debug(`Drawing ${count} cards for user ${userId}`);

    const deck = state.decks[userId];
    const handZone = state.handZones[userId];

    if (!deck || !handZone) {
      throw new NotFoundException(`Deck or hand zone not found for user ${userId}`);
    }

    const qaSel = selectQaDrawCards(state, userId, count);
    const drawn = qaSel ? qaSel.drawn : deck.drawPile.slice(0, Math.max(0, count));
    const currentDrawPile = qaSel ? qaSel.nextDrawPile : deck.drawPile.slice(drawn.length);
    const currentHand = [...handZone.cards, ...drawn.map(card => ({ ...card, isVisible: true }))];

    // Обновляем состояние колоды
    const deckState: DeckState = {
      ...deck,
      drawPile: currentDrawPile,
      topCard: currentDrawPile[0],
    };

    // Обновляем зону руки
    const newHandZone: HandZone = {
      ...handZone,
      cards: currentHand,
    };

    let next: GameState = {
      ...state,
      decks: {
        ...state.decks,
        [userId]: deckState,
      },
      ...(qaSel
        ? {
            discardPiles: {
              ...state.discardPiles,
              [userId]: qaSel.nextDiscardPile,
            },
            metadata: {
              ...state.metadata,
              qaConfig: qaSel.nextQaConfig,
            },
          }
        : {}),
      handZones: {
        ...state.handZones,
        [userId]: newHandZone,
      },
    };
    for (let i = drawn.length; i < count; i++) {
      // Each missing draw damages the team simultaneously, then resolves
      // defeat reactions before the next draw. Already drawn cards are in hand.
      const damaged = {
        ...next,
        fighters: next.fighters.map(fighter => fighter.ownerId === userId ? damageFighter(fighter, 2) : fighter),
      };
      next = this.abilityRegistry
        ? await this.abilityRegistry.triggerNewDefeats(next, damaged)
        : applyTerminalState(damaged);
      if (next.phase === GamePhase.GAME_OVER) break;
    }
    return next;
  }

  /**
   * Сброс конкретной карты
   * @param state Текущее состояние
   * @param userId ID пользователя
   * @param cardInstanceId ID экземпляра карты
   * @returns Обновленное состояние
   */
  async discardCard(
    state: GameState,
    userId: string,
    cardInstanceId: string,
    causedBy?: string,
    committedCombatCard = false,
  ): Promise<GameState> {
    this.logger.debug(`Discarding card ${cardInstanceId} for user ${userId}`);

    const handZone = state.handZones[userId];
    if (!handZone) {
      throw new NotFoundException(`Hand zone not found for user ${userId}`);
    }

    // Находим карту в руке
    const cardIndex = handZone.cards.findIndex(c => c.id === cardInstanceId);
    if (cardIndex === -1) {
      throw new NotFoundException(`Card ${cardInstanceId} not found in hand`);
    }

    const card = handZone.cards[cardIndex];
    const newHand = handZone.cards.filter(c => c.id !== cardInstanceId);

    // Добавляем в сброс (скрыта от противника)
    const currentDiscard = state.discardPiles[userId] || [];
    const newDiscard = [
      ...currentDiscard,
      { ...card, isVisible: false },
    ];

    let discarded: GameState = {
      ...state,
      handZones: {
        ...state.handZones,
        [userId]: {
          ...handZone,
          cards: newHand,
        },
      },
      discardPiles: {
        ...state.discardPiles,
        [userId]: newDiscard,
      },
    };
    if (!committedCombatCard) {
      const returned = offerTrickRecovery(discarded, userId, card);
      if (returned) discarded = returned;
      else if (playerUsesCauldron(state, userId)) {
        discarded = addToCauldron({ ...discarded, discardPiles: state.discardPiles }, userId, card);
      }
    }
    return causedBy && causedBy !== userId && /^And the Beautiful Bess!$/i.test(card.nameEn ?? card.name)
      ? this.drawCards(discarded, userId, 1) : discarded;
  }

  /**
   * Сброс случайной карты (для действия Pass)
   * @param state Текущее состояние
   * @param userId ID пользователя
   * @returns Обновленное состояние с информацией о сброшенной карте
   */
  async discardRandomCard(
    state: GameState,
    userId: string,
    causedBy?: string,
  ): Promise<{ gameState: GameState; discardedCard: Card }> {
    this.logger.debug(`Discarding random card for user ${userId}`);

    const handZone = state.handZones[userId];
    if (!handZone || handZone.cards.length === 0) {
      throw new NotFoundException(`No cards in hand for user ${userId}`);
    }

    // Выбираем случайную карту (DET-1: генератор игры, а не Math.random)
    const drawn = stateRandomInt(state, handZone.cards.length);
    const card = handZone.cards[drawn.value];

    const newState = await this.discardCard(drawn.state, userId, card.id, causedBy);

    return {
      gameState: newState,
      discardedCard: card,
    };
  }

  /**
   * Перетасовка сброса в колоду
   * @param state Текущее состояние
   * @param userId ID пользователя
   * @returns Обновленное состояние
   */
  async recycleDeck(
    state: GameState,
    userId: string,
  ): Promise<GameState> {
    this.logger.debug(`Recycling deck for user ${userId}`);

    const discardPile = state.discardPiles[userId] || [];
    const deck = state.decks[userId];

    if (!deck) {
      throw new NotFoundException(`Deck not found for user ${userId}`);
    }

    if (discardPile.length === 0) {
      this.logger.debug('Discard pile is empty, nothing to recycle');
      return state;
    }

    // Перетасовываем сброс
    const shuffled = stateShuffle(state, discardPile);

    // Добавляем к текущей колоде
    const newDrawPile = [...shuffled.items, ...deck.drawPile];

    const newDeckState: DeckState = {
      ...deck,
      drawPile: newDrawPile,
      topCard: newDrawPile[0],
    };

    return {
      ...shuffled.state,
      decks: {
        ...state.decks,
        [userId]: newDeckState,
      },
      discardPiles: {
        ...state.discardPiles,
        [userId]: [],
      },
    };
  }

  /**
   * Проверка необходимости перетасовки
   * @param state Текущее состояние
   * @param userId ID пользователя
   * @returns true, если колода пуста
   */
  shouldRecycleDeck(state: GameState, userId: string): boolean {
    const deck = state.decks[userId];
    return deck ? deck.drawPile.length === 0 : false;
  }

  /**
   * Получение количества карт в руке
   */
  getHandSize(state: GameState, userId: string): number {
    const handZone = state.handZones[userId];
    return handZone ? handZone.cards.length : 0;
  }

  /**
   * Проверка возможности выполнить требуемый добор. Пустая колода
   * разрешена: drawCards применит истощение; полная рука не ограничивает добор.
   */
  canDrawCard(state: GameState, userId: string): boolean {
    return Boolean(state.handZones[userId] && state.decks[userId]) &&
      applyTerminalState(state).phase !== GamePhase.GAME_OVER;
  }

}
