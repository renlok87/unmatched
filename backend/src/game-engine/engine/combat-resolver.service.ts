/**
 * Combat Resolver Service
 *
 * Разрешает боевые столкновения в Unmatched.
 * Вычисляет урон, применения эффектов карт и способностей героев.
 */

import { Injectable, Logger } from '@nestjs/common';
import { MetricsService } from '../../metrics/metrics.service';
import { GamePhase, type GameState, type Fighter } from '../models';
import { applyTerminalState } from './terminal-state';
import { damageFighter } from './fighter-damage';
import { HeroAbilityRegistry, type ValueModifier } from '../abilities/hero-ability-registry';
import { isAdjacent as isBoardAdjacent } from './board-topology';
import {
  areFightersAdjacent,
  getHighGroundAttackBonus,
  getItemTokenCombatBonus,
} from '../../games/board-mechanics';

export interface CombatResult {
  /** Owner of the fighter that won this combat (not necessarily the duel). */
  readonly winnerId: string;
  readonly attackerDamage: number;
  readonly defenderDamage: number;
  readonly attackerEffectsApplied: readonly string[];
  readonly defenderEffectsApplied: readonly string[];
  readonly nextState: GameState;
}

@Injectable()
export class CombatResolverService {
  private readonly logger = new Logger(CombatResolverService.name);

  constructor(
    private readonly abilityRegistry: HeroAbilityRegistry,
    private readonly metrics: MetricsService,
  ) {}

  /**
   * Разрешить бой между атакующим и защитником
   */
  async resolveCombat(
    state: GameState,
    attackerId: string,
    defenderId: string,
    attackCardId: string,
    defenseCardId?: string,
    options: { preventDamageToDefender?: boolean } = {},
  ): Promise<CombatResult> {
    return this.metrics.measureServiceDuration('resolveCombat', 'CombatResolver', async () => {
      if (applyTerminalState(state).phase === GamePhase.GAME_OVER) {
        throw new Error('Game is over');
      }
      // Получаем бойцов
      const attacker = state.fighters.find((f) => f.id === attackerId);
      const defender = state.fighters.find((f) => f.id === defenderId);

      if (!attacker || !defender) {
        this.logger.error(`Combat failed: attacker or defender not found`, { attackerId, defenderId });
        throw new Error('Invalid combat: fighter not found');
      }

      // Получаем модификаторы от способностей героев с замером времени
      const registryCombatState = {
        attackerId,
        defenderId,
        attackCardId,
        defenseCardId,
      };

      // Handlers зарегистрированы по слагам ('daredevil'), heroId — Prisma cuid:
      // без heroSlug lookup никогда не находил handler (способности были мертвы)
      const attackerModifiers = await this.metrics.measureServiceDuration(
        'applyCombatModifiers',
        'HeroAbilityRegistry',
        () => Promise.resolve(
          this.abilityRegistry.applyCombatModifiers(
            attacker.heroSlug ?? attacker.heroId,
            registryCombatState,
            attacker,
            'attacker',
          ),
        ),
      );

      const defenderModifiers = await this.metrics.measureServiceDuration(
        'applyCombatModifiers',
        'HeroAbilityRegistry',
        () => Promise.resolve(
          this.abilityRegistry.applyCombatModifiers(
            defender.heroSlug ?? defender.heroId,
            registryCombatState,
            defender,
            'defender',
          ),
        ),
      );

      // Вычисляем итоговые значения с кэшированием поиска карт
      const [baseAttackValue, baseDefenseValue] = await Promise.all([
        this.getCardAttackValueOptimized(state, attackCardId),
        defenseCardId ? this.getCardDefenseValueOptimized(state, defenseCardId) : Promise.resolve(0),
      ]);

      const attackModifier = this.sumValueModifiers(attackerModifiers);
      const defenseModifier = this.sumValueModifiers(defenderModifiers);
      const highGroundBonus = areFightersAdjacent(
        state.boardState,
        attacker,
        defender,
        isBoardAdjacent,
      )
        ? getHighGroundAttackBonus(state.boardState, attacker, defender)
        : 0;
      const itemAttackBonus = getItemTokenCombatBonus(attacker);
      const itemDefenseBonus = defenseCardId ? getItemTokenCombatBonus(defender) : 0;

      // Значение карты с модификаторами не может уйти в минус
      const finalAttack = Math.max(0, baseAttackValue + attackModifier + highGroundBonus + itemAttackBonus);
      const finalDefense = Math.max(0, baseDefenseValue + defenseModifier + itemDefenseBonus);

      // Defense never inflicts counterdamage; only damage dealt by the attack wins combat.
      const attackerDamage = 0;
      const defenderDamage = options.preventDamageToDefender
        ? 0
        : Math.max(0, finalAttack - finalDefense);
      const winnerId = defenderDamage > 0 ? attacker.ownerId : defender.ownerId;

      // Структурированное логирование результата
      this.logger.debug(
        `Combat resolved: ${attacker.name} (${finalAttack}) vs ${defender.name} (${finalDefense}) -> ` +
          `Attacker DMG: ${attackerDamage}, Defender DMG: ${defenderDamage}`,
        {
          attackerId: attacker.id,
          defenderId: defender.id,
          attackerHero: attacker.heroId,
          defenderHero: defender.heroId,
          finalAttack,
          finalDefense,
          attackerDamage,
          defenderDamage,
        },
      );

      // Применяем урон к состоянию
      const nextState = this.applyDamage(state, attackerId, defenderId, attackerDamage, defenderDamage);

      return {
        winnerId,
        attackerDamage,
        defenderDamage,
        attackerEffectsApplied: attackerModifiers.map(m => m.source),
        defenderEffectsApplied: defenderModifiers.map(m => m.source),
        nextState,
      };
    });
  }

  /**
   * Суммарные модификаторы способностей героев для боя (для пайплайна
   * эффектов в executeResolveCombat — урон там применяется отдельно).
   * Lookup по heroSlug ?? heroId (см. A0).
   */
  getHeroCombatModifiers(
    attackerFighter: Fighter,
    defenderFighter: Fighter,
    registryCombatState: {
      attackerId: string;
      defenderId: string;
      attackCardId: string;
      defenseCardId?: string;
    },
  ): { attackModifier: number; defenseModifier: number } {
    const attackerModifiers = this.abilityRegistry.applyCombatModifiers(
      attackerFighter.heroSlug ?? attackerFighter.heroId,
      registryCombatState,
      attackerFighter,
      'attacker',
    );
    const defenderModifiers = this.abilityRegistry.applyCombatModifiers(
      defenderFighter.heroSlug ?? defenderFighter.heroId,
      registryCombatState,
      defenderFighter,
      'defender',
    );
    return {
      attackModifier: this.sumValueModifiers(attackerModifiers),
      defenseModifier: this.sumValueModifiers(defenderModifiers),
    };
  }

  /**
   * Применяет урон к бойцам и возвращает обновлённое состояние
   */
  private applyDamage(
    state: GameState,
    attackerId: string,
    defenderId: string,
    attackerDamage: number,
    defenderDamage: number,
  ): GameState {
    const updatedFighters = state.fighters.map(fighter => {
      if (fighter.id === attackerId) {
        const damaged = damageFighter(fighter, attackerDamage, true);
        return {
          ...damaged,
          isDefeated: damaged.health <= 0,
        };
      }
      if (fighter.id === defenderId) {
        const damaged = damageFighter(fighter, defenderDamage, true);
        return {
          ...damaged,
          isDefeated: damaged.health <= 0,
        };
      }
      return fighter;
    });

    return applyTerminalState({
      ...state,
      fighters: updatedFighters,
      sequenceNumber: state.sequenceNumber + 1,
      metadata: {
        ...state.metadata,
        lastActionAt: new Date(),
        lastActionBy: attackerId,
      },
    });
  }

  /**
   * Проверяет условие окончания игры
   */
  checkGameOver(state: GameState): { isOver: boolean; winnerId?: string } {
    const checked = applyTerminalState(state);
    if (checked.phase === GamePhase.GAME_OVER) {
      return { isOver: true, winnerId: checked.metadata.winnerId };
    }
    const alivePlayers = checked.players.filter(p => p.isAlive);

    if (alivePlayers.length <= 1) {
      return {
        isOver: true,
        winnerId: alivePlayers[0]?.userId,
      };
    }

    return { isOver: false };
  }

  /**
   * Получить базовую силу атаки карты (оптимизировано)
   */
  private getCardAttackValue(state: GameState, cardId: string): number {
    // Ищем карту среди всех рук игроков
    for (const playerId of Object.keys(state.handZones)) {
      const hand = state.handZones[playerId];
      const card = hand.cards.find(c => c.id === cardId);
      if (card && card.attackValue !== undefined) {
        return card.attackValue;
      }
    }
    // Ищем в колодах (полный список + стопка добора) и сбросах —
    // сыгранные карты боя уже лежат в discardPiles
    for (const playerId of Object.keys(state.decks)) {
      const deck = state.decks[playerId];
      const card =
        deck.cards.find(c => c.id === cardId) ??
        deck.drawPile.find(c => c.id === cardId) ??
        (state.discardPiles[playerId] ?? []).find(c => c.id === cardId);
      if (card && card.attackValue !== undefined) {
        return card.attackValue;
      }
    }
    return 0;
  }

  /**
   * Получить базовую силу защиты карты (оптимизировано)
   */
  private getCardDefenseValue(state: GameState, cardId: string): number {
    // Ищем карту среди всех рук игроков
    for (const playerId of Object.keys(state.handZones)) {
      const hand = state.handZones[playerId];
      const card = hand.cards.find(c => c.id === cardId);
      if (card && card.defenseValue !== undefined) {
        return card.defenseValue;
      }
    }
    // Ищем в колодах (полный список + стопка добора) и сбросах
    for (const playerId of Object.keys(state.decks)) {
      const deck = state.decks[playerId];
      const card =
        deck.cards.find(c => c.id === cardId) ??
        deck.drawPile.find(c => c.id === cardId) ??
        (state.discardPiles[playerId] ?? []).find(c => c.id === cardId);
      if (card && card.defenseValue !== undefined) {
        return card.defenseValue;
      }
    }
    return 0;
  }

  /**
   * Оптимизированный поиск значения атаки карты с кэшем
   * Кэширует найденные карты для быстрого повторного доступа
   */
  private cardValueCache = new Map<string, { attackValue?: number; defenseValue?: number; timestamp: number }>();
  private readonly CACHE_TTL = 1000; // 1 секунда
  private readonly MAX_CARD_CACHE_SIZE = 500;

  private cardCacheKey(state: GameState, cardId: string): string {
    return `${state.gameId}:${cardId}`;
  }

  private setCardValueCache(
    key: string,
    patch: { attackValue?: number; defenseValue?: number },
  ): void {
    if (this.cardValueCache.size >= this.MAX_CARD_CACHE_SIZE) {
      this.cleanupCardValueCache();
      while (this.cardValueCache.size >= this.MAX_CARD_CACHE_SIZE) {
        const oldest = this.cardValueCache.keys().next().value;
        if (oldest === undefined) break;
        this.cardValueCache.delete(oldest);
      }
    }
    const existing = this.cardValueCache.get(key);
    this.cardValueCache.set(key, {
      ...existing,
      ...patch,
      timestamp: Date.now(),
    });
  }

  private async getCardAttackValueOptimized(state: GameState, cardId: string): Promise<number> {
    const cacheKey = this.cardCacheKey(state, cardId);
    const cached = this.cardValueCache.get(cacheKey);
    if (cached && Date.now() - cached.timestamp < this.CACHE_TTL) {
      if (cached.attackValue !== undefined) {
        return cached.attackValue;
      }
    }

    const value = this.getCardAttackValue(state, cardId);
    this.setCardValueCache(cacheKey, { attackValue: value });
    return value;
  }

  /**
   * Оптимизированный поиск значения защиты карты с кэшем
   */
  private async getCardDefenseValueOptimized(state: GameState, cardId: string): Promise<number> {
    const cacheKey = this.cardCacheKey(state, cardId);
    const cached = this.cardValueCache.get(cacheKey);
    if (cached && Date.now() - cached.timestamp < this.CACHE_TTL) {
      if (cached.defenseValue !== undefined) {
        return cached.defenseValue;
      }
    }

    const value = this.getCardDefenseValue(state, cardId);
    this.setCardValueCache(cacheKey, { defenseValue: value });
    return value;
  }

  /**
   * Очистить кэш значений карт
   */
  clearCardValueCache(): void {
    this.cardValueCache.clear();
  }

  /**
   * Инвалидировать устаревшие записи кэша
   */
  private cleanupCardValueCache(): void {
    const now = Date.now();
    for (const [key, value] of this.cardValueCache.entries()) {
      if (now - value.timestamp > this.CACHE_TTL) {
        this.cardValueCache.delete(key);
      }
    }
  }

  /**
   * Суммировать модификаторы значений
   */
  private sumValueModifiers(modifiers: readonly ValueModifier[]): number {
    return modifiers.reduce((sum, m) => {
      if (m.type === 'ADD') {
        return sum + m.value;
      }
      return sum;
    }, 0);
  }
}
