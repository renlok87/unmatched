import { Injectable } from '@nestjs/common';
import type { GameState, Fighter, Card, PendingEffect, Position } from '../models';
import { CardType, EffectType, GamePhase, getActionsRemaining, getFighterMovement } from '../models';
import { AdjacencyService } from '../engine/adjacency.service';
import { LOKI_TRICK_RECOVERY_OPTIONS } from '../engine/loki';
import { distanceField, isAdjacent, posKey } from '../engine/board-topology';
import { fogChoiceCells, movementNeighbours } from '../engine/invisible-man';
import { canDefendWithBasket } from '../engine/little-red-basket';
import { isCellPassable } from '../movement/traversal';
import { bannerAllows, bannerVerdict } from '../validators/game-rules.validator';
import { fighterNameMatches } from '../effects/card-effect-executor.service';
import { firstPendingPlacement, pendingDiscardSelection } from '../effects/pending-targets';
import { getManeuverMovement } from '../abilities/ability-rules';
import { getHighGroundAttackBonusForPositions } from '../../games/board-mechanics';

/**
 * Тактический ИИ-оппонент (VS_AI). Чистая детерминированная эвристика без
 * сайд-эффектов: по GameState + id бота возвращает следующее действие либо null
 * («боту нечего делать — ход за человеком»). Исполняет действие AiTurnService.
 *
 * Умеет:
 *  - разыгрывать схемы (урон, хил, добор, доп. действия, призыв, сброс врага);
 *  - оценивать летал и эффективность карт атаки/защиты (сохраняет Feint для защиты,
 *    не тратит Экскалибур в 1-HP миньона, использует способность усиления Короля Артура);
 *  - кайтить дальниками (держать дистанцию >= 2 в той же зоне) и искать возвышенность;
 *  - осознанно бустить манёвр картой, когда это открывает прямую атаку в тот же ход;
 *  - умно сбрасывать/выбирать карты (discardToLimit, DECK_TOP_PICK, DISCARD_CARDS)
 *    с детерминированным тай-брейком по индексу в руке.
 */
export type AiAction =
  | { kind: 'resolveChoose'; effectId: string; optionIndex: number }
  | { kind: 'resolveMove'; effectId: string; fighterId: string; x: number; y: number }
  | { kind: 'resolveTarget'; effectId: string; fighterId: string }
  | { kind: 'resolveDiscard'; effectId: string; cardIds: string[] }
  | { kind: 'resolveBoost'; effectId: string; cardIds: string[] }
  | { kind: 'resolveSpace'; effectId: string; x: number; y: number }
  | { kind: 'resolveDeckPick'; effectId: string; cardIds: string[] }
  | { kind: 'declinePending'; effectId: string }
  | { kind: 'defense'; cardId: string }
  | { kind: 'resolveCombat' }
  | { kind: 'attack'; attackerId: string; targetId: string; cardId: string; abilityBoostCardId?: string }
  | { kind: 'scheme'; cardId: string }
  | { kind: 'beginManeuver'; expectedSequenceNumber: number }
  | { kind: 'maneuver'; maneuverId: string; moves: Array<{ fighterId: string; path: Position[] }>; boostCardId?: string }
  | { kind: 'discardToLimit'; pendingId: string; cardIds: string[] }
  | { kind: 'endTurn' };

@Injectable()
export class AiDecisionService {
  constructor(private readonly adjacency: AdjacencyService) {}

  decide(state: GameState, aiUserId: string): AiAction | null {
    if (state.phase === GamePhase.GAME_OVER) return null;

    const discard = state.metadata.pendingHandDiscard;
    if (discard) {
      if (discard.playerId !== aiUserId) return null;
      const hand = this.hand(state, aiUserId);
      const ranked = hand
        .map((card, index) => ({ card, index, value: this.cardStrategicValue(state, aiUserId, card) }))
        .sort((a, b) => a.value - b.value || a.index - b.index);
      return {
        kind: 'discardToLimit',
        pendingId: discard.id,
        cardIds: ranked.slice(0, discard.count).map(({ card }) => card.id),
      };
    }
    const maneuver = state.metadata.pendingManeuver;
    if (maneuver) {
      if (maneuver.playerId !== aiUserId) return null;
      return this.decidePendingManeuver(state, aiUserId, maneuver.id);
    }

    // 1. GD-018: голова ГЛОБАЛЬНОЙ очереди выборов — строго по порядку;
    // чужой выбор бот не скипает (null = ждём человека). Свой optional-выбор
    // без полезного решения бот отклоняет; mandatory должен быть резолвнут.
    const queue = state.metadata.pendingEffects ?? [];
    if (queue.length > 0) {
      const head = queue[0];
      if (head.playerId !== aiUserId) return null;
      const dec = this.decidePending(state, aiUserId, head);
      if (dec) return dec;
      if (head.optional) return { kind: 'declinePending', effectId: head.id };
      return null;
    }

    // 2. Бой
    if (state.phase === GamePhase.COMBAT || state.phase === GamePhase.COMBAT_RESOLVE) {
      const ci = state.metadata.combatInfo as any;
      if (!ci) return null;
      if (state.phase === GamePhase.COMBAT_RESOLVE) return { kind: 'resolveCombat' };
      // бот-защитник: один раз играем лучшую защиту, затем резолвим
      if (ci.defenderId === aiUserId) {
        if (ci.defenderCardId) return { kind: 'resolveCombat' };
        // баннер защиты проверяется по АТАКОВАННОМУ бойцу (атака по сайдкику
        // ранит его) — герой бота здесь незаконен, executor отвергнет карту
        const def = this.bestDefenseCard(state, aiUserId, ci.targetFighterId);
        return def ? { kind: 'defense', cardId: def.id } : { kind: 'resolveCombat' };
      }
      // бот-атакующий: резолвим, как только человек сыграл защиту (иначе ждём)
      const attackerFighter = state.fighters.find((f) => f.id === ci.attackerId);
      if (attackerFighter?.ownerId === aiUserId && ci.defenderCardId) {
        return { kind: 'resolveCombat' };
      }
      return null;
    }

    // 3. Ход бота
    if (state.currentTurnPlayerId !== aiUserId) return null;
    if (state.phase !== GamePhase.ACTION_MANEUVER && state.phase !== GamePhase.ACTION_ATTACK) return null;
    if (getActionsRemaining(state) <= 0) return { kind: 'endTurn' };

    const ownFighters = this.aiFighters(state, aiUserId);
    if (ownFighters.length === 0) return null;
    const enemies = this.living(state).filter((f) => f.ownerId !== aiUserId);
    if (enemies.length === 0) return null;

    // 3a. Оценка лучшей атаки любым живым бойцом бота (героем или сайдкиком)
    const bestAttack = this.findBestAttack(state, aiUserId, ownFighters, enemies);

    // 3b. Оценка лучшей схемы в руке (урон, лечение, добор, комбо, призыв)
    const bestScheme = this.findBestScheme(state, aiUserId, ownFighters, enemies);

    // Приоритеты: летальная атака > сильная/летальная схема > обычная атака > полезная схема > манёвр
    if (bestAttack && bestAttack.isLethalHero) {
      return this.buildAttackAction(state, aiUserId, bestAttack);
    }
    if (bestScheme && (!bestAttack || bestScheme.score > bestAttack.score)) {
      return { kind: 'scheme', cardId: bestScheme.card.id };
    }
    if (bestAttack) {
      return this.buildAttackAction(state, aiUserId, bestAttack);
    }

    return { kind: 'beginManeuver', expectedSequenceNumber: state.sequenceNumber };
  }

  // ---------- Отложенные эффекты ----------

  private decidePending(state: GameState, aiUserId: string, p: PendingEffect): AiAction | null {
    if (p.type === 'CHOOSE_ONE') {
      const opts = p.lokiRecoveryCardId ? LOKI_TRICK_RECOVERY_OPTIONS : (p.options ?? []);
      if (opts.length === 0) return null;
      // выгодная опция: HEAL > DRAW_CARD > GAIN_ACTION > первая.
      // Добор, которого не хватает колоде, — истощение (2 урона каждому своему
      // бойцу за карту): хуже отказа (опция без эффектов, «You may draw»).
      const deckLeft = state.decks[aiUserId]?.drawPile?.length ?? 0;
      const rank = (i: number): number => {
        const effs = p.optionEffects?.[i] ?? [];
        const draws = effs
          .filter((e) => e.type === 'DRAW_CARD')
          .reduce((sum, e) => sum + (e.value || 1), 0);
        if (draws > deckLeft) return -1;
        if (effs.some((e) => e.type === 'HEAL')) return 3;
        if (draws > 0) return 2;
        if (effs.some((e) => e.type === 'GAIN_ACTION')) return 1;
        return 0;
      };
      let best = opts[0];
      for (const o of opts) if (rank(o.index) > rank(best.index)) best = o;
      return { kind: 'resolveChoose', effectId: p.id, optionIndex: best.index };
    }

    // TARGET_FIGHTER (S05): прямая цель урона (A Momentary Glance / Medusa).
    // Ревалидация: живые цели из p.targetFighterIds; выгоднее добить слабого
    // (min HP). Нет живых целей у optional → null (decline); mandatory → первая.
    if (p.type === 'TARGET_FIGHTER') {
      const alive = (p.targetFighterIds ?? [])
        .map((id) => state.fighters.find((f) => f.id === id))
        .filter((f): f is Fighter => !!f && f.health > 0 && !f.isDefeated);
      // Цели могут включать своих (Dracula: любой смежный боец) — optional-выбор
      // бьёт только врага, а добор после урона с пустой колоды (истощение) не берёт
      const enemies = alive.filter((f) => f.ownerId !== aiUserId);
      if (p.optional) {
        const deckLeft = state.decks[aiUserId]?.drawPile?.length ?? 0;
        if (enemies.length === 0 || (p.drawAfterDamage ?? 0) > deckLeft) return null;
      }
      const pool = enemies.length > 0 ? enemies : alive;
      if (pool.length === 0) return null;
      const target = pool.reduce((a, b) => (a.health <= b.health ? a : b));
      return { kind: 'resolveTarget', effectId: p.id, fighterId: target.id };
    }

    // DISCARD_CARDS (S05, Hiss and Slither / Clutching Claws): сбрасывающий
    // выбирает карту сам (печатный текст без «random»). Эвристика — сбросить
    // наименее ценную: минимальный boostValue, при равенстве — раньше в руке.
    if (p.type === 'DISCARD_CARDS') {
      const { cards, count } = pendingDiscardSelection(this.hand(state, aiUserId), p);
      if (count === 0 || cards.length < count) return null;
      const worst = cards
        .map((card, index) => ({ card, index }))
        .sort((a, b) => (a.card.boostValue ?? 0) - (b.card.boostValue ?? 0) || a.index - b.index)
        .slice(0, count)
        .map(({ card }) => card.id);
      return { kind: 'resolveDiscard', effectId: p.id, cardIds: worst };
    }

    // BOOST_CHOICE (S05, Second Shot / Noble Sacrifice): optional буст боя
    // ПОСЛЕ reveal. Значения уже открыты: бустим МИНИмальной картой, которая
    // меняет исход (атаке нужно суммарно > защиты; защите достаточно >=).
    // Исход уже благоприятен или подходящей карты нет → null (decline).
    if (p.type === 'BOOST_CHOICE') {
      const ci = state.metadata.combatInfo;
      if (!ci) return null;
      const hand = this.hand(state, aiUserId);
      if (hand.length === 0) return null;
      const attackerOwner = state.fighters.find((f) => f.id === ci.attackerId)?.ownerId;
      const isAttackerSide = attackerOwner === aiUserId;
      const attackTotal = ci.attackValue + (ci.boostValue ?? 0);
      const need = isAttackerSide
        ? ci.defenseValue - attackTotal + 1
        : attackTotal - ci.defenseValue;
      if (need <= 0) return null;
      const candidates = hand
        .map((card, index) => ({ card, index }))
        .filter(({ card }) => (card.boostValue ?? 0) >= need)
        .sort((a, b) => (a.card.boostValue ?? 0) - (b.card.boostValue ?? 0) || a.index - b.index);
      if (candidates.length === 0) return null;
      return { kind: 'resolveBoost', effectId: p.id, cardIds: [candidates[0].card.id] };
    }

    // CHOOSE_SPACE: fogChoice (Invisible Man туман/возврат, Ancient Leshen Vanish)
    // и Restless Spirits (stage 1 — клетка в зоне, stage 2 — смежная с anchor).
    if (p.type === 'CHOOSE_SPACE') {
      if (p.fogChoice) {
        const cells = fogChoiceCells(state, p.fogChoice);
        if (cells.length === 0) return null;
        let pick = cells[0];
        if (p.fogChoice.mode === 'return' || p.fogChoice.mode === 'teleport') {
          const oppHero = this.living(state).find((f) => f.ownerId !== aiUserId && f.type === 'HERO')
            ?? this.living(state).find((f) => f.ownerId !== aiUserId);
          if (oppHero) {
            const dist = distanceField(state.boardState, oppHero.position);
            pick = cells.reduce((bestCell, cell) => (dist(cell) < dist(bestCell) ? cell : bestCell), cells[0]);
          }
        }
        return { kind: 'resolveSpace', effectId: p.id, x: pick.x, y: pick.y };
      }
      const enemies = (pos: { x: number; y: number }) =>
        this.living(state).filter(
          (f) => f.ownerId !== aiUserId && f.position.x === pos.x && f.position.y === pos.y,
        ).length;
      const passable = (x: number, y: number) => isCellPassable(state.boardState.cells[y]?.[x]);
      let best: { x: number; y: number; score: number } | null = null;
      if (p.stage !== 2) {
        const anchor = p.zoneFighterName
          ? state.fighters.find((f) => fighterNameMatches(f.name, p.zoneFighterName!))
          : null;
        if (!anchor) return null;
        for (let y = 0; y < state.boardState.height; y++) {
          for (let x = 0; x < state.boardState.width; x++) {
            if (!passable(x, y)) continue;
            if (!this.adjacency.isInSameZone(state, anchor.position, { x, y })) continue;
            const score = enemies({ x, y });
            if (!best || score > best.score) best = { x, y, score };
          }
        }
      } else {
        const anchor = p.anchor!;
        for (const cell of this.adjacency.getAdjacentCells(state.boardState, anchor)) {
          const { x, y } = cell.position;
          if (!isCellPassable(state.boardState.cells[y]?.[x])) continue;
          const score = enemies(cell.position) + enemies(anchor);
          if (!best || score > best.score) best = { x, y, score };
        }
      }
      if (!best) return null;
      return { kind: 'resolveSpace', effectId: p.id, x: best.x, y: best.y };
    }

    // DECK_TOP_PICK (S06, Prophecy): PICK — первые value открытых карт
    // (детерминированно); ORDER — исходный порядок возврата как есть.
    if (p.type === 'REVEALED_CARD_CHOICE' && p.cardChoice === 'REVEAL_MATCHING_PAIR') {
      if (p.cardOwnerId !== aiUserId) return null;
      const revealedIds = new Set(p.revealedCards?.map(card => card.id));
      const firstByTitle = new Map<string, string>();
      for (const card of this.hand(state, aiUserId)) {
        if (!revealedIds.has(card.id) || (p.selectableCardIds && !p.selectableCardIds.includes(card.id))) continue;
        const title = card.nameEn || card.name;
        if (!title) continue;
        const first = firstByTitle.get(title);
        if (first && first !== card.id) {
          return { kind: 'resolveDeckPick', effectId: p.id, cardIds: [first, card.id] };
        }
        firstByTitle.set(title, card.id);
      }
      return null;
    }

    if (p.type === 'DECK_TOP_PICK' || p.type === 'REVEALED_CARD_CHOICE') {
      const revealed = (p.revealedCards ?? []).filter(card =>
        !p.selectableCardIds || p.selectableCardIds.includes(card.id));
      if (revealed.length === 0) return null;
      const mode = p.mode ?? 'PICK';
      const count = mode === 'PICK' ? Math.min(p.value ?? 2, revealed.length) : revealed.length;
      // Выбираем/упорядочиваем по стратегической ценности с сохранением исходного порядка при равенстве
      const ranked = revealed
        .map((card, index) => ({ card, index, value: this.cardStrategicValue(state, aiUserId, card) }))
        .sort((a, b) => b.value - a.value || a.index - b.index);
      return { kind: 'resolveDeckPick', effectId: p.id, cardIds: ranked.slice(0, count).map((x) => x.card.id) };
    }

    if (p.type === 'PLACE') {
      const choice = firstPendingPlacement(state, p, this.adjacency);
      return choice ? { kind: 'resolveMove', effectId: p.id, ...choice } : null;
    }

    // MOVE/PLACE: боец обязан проходить валидацию executor'а (fighterIds,
    // ownership по targetsOpponent/anyOwner, fighterName) — иначе mandatory-выбор
    // strand'ит очередь и матч виснет. Кандидаты фильтруются теми же правилами.
    const candidates = this.movableFighters(state, aiUserId, p);
    if (candidates.length === 0) return null;
    const fighter = this.pickMovableFighter(state, aiUserId, candidates);
    if (!fighter) return null;

    if (p.targetsOpponent === true) {
      // Отталкиваем врага только если он непосредственно угрожает нашему герою (смежен),
      // иначе оставляем на месте (нейтральный резолв для дальних врагов).
      const myHero = this.aiHero(state, aiUserId);
      const maxCost = typeof p.value === 'number' && p.value > 0 ? p.value : getFighterMovement(fighter);
      if (myHero && isAdjacent(state.boardState, fighter.position, myHero.position) &&
          (myHero.attackType === 'ranged' || myHero.health <= Math.ceil(myHero.maxHealth * 0.5))) {
        const pushDest = this.stepAway(state, fighter, myHero, maxCost);
        if (pushDest) {
          return { kind: 'resolveMove', effectId: p.id, fighterId: fighter.id, x: pushDest.x, y: pushDest.y };
        }
      }
      return { kind: 'resolveMove', effectId: p.id, fighterId: fighter.id, x: fighter.position.x, y: fighter.position.y };
    }
    const enemy = this.nearestEnemy(state, aiUserId, fighter);
    // не дальше pending.value (если задан); иначе — полный movement бойца
    const maxCost = typeof p.value === 'number' && p.value > 0 ? p.value : getFighterMovement(fighter);
    const step = enemy ? this.stepToward(state, fighter, enemy, maxCost) : null;
    if (step) {
      return { kind: 'resolveMove', effectId: p.id, fighterId: fighter.id, x: step.x, y: step.y };
    }
    // Улучшающего шага нет (враг смежен / бот заперт). Optional-эфект отклоняем
    // (null → declinePending в decide); mandatory резолвим нулевым шагом —
    // «up to N» включает 0, очередь не strand'ится.
    if (p.optional) return null;
    return {
      kind: 'resolveMove', effectId: p.id, fighterId: fighter.id,
      x: fighter.position.x, y: fighter.position.y,
    };
  }

  // ---------- Тактика хода: атаки, схемы, манёвр ----------

  private findBestAttack(
    state: GameState,
    aiUserId: string,
    ownFighters: Fighter[],
    enemies: Fighter[],
  ): { attacker: Fighter; target: Fighter; card: Card; score: number; isLethalHero: boolean } | null {
    const hand = this.hand(state, aiUserId);
    const deckLeft = state.decks[aiUserId]?.drawPile?.length ?? 0;
    const turnStartPositions = state.metadata.turnStartPositions;
    const movedThisTurn = (f: Fighter): boolean => {
      const start = turnStartPositions?.[f.id];
      return Boolean(start && (start.x !== f.position.x || start.y !== f.position.y));
    };
    let best: { attacker: Fighter; target: Fighter; card: Card; score: number; isLethalHero: boolean } | null = null;

    for (const attacker of ownFighters) {
      const legalCards = hand.filter(
        (c) => (c.cardType === CardType.ATTACK || c.cardType === CardType.VERSATILE) && this.bannerOk(state, c, attacker),
      );
      if (legalCards.length === 0) continue;

      for (const target of enemies) {
        const adjacent = isAdjacent(state.boardState, attacker.position, target.position);
        const reach =
          adjacent || (attacker.attackType === 'ranged' && this.shareZone(state, attacker, target));
        if (!reach) continue;

        const hgBonus = getHighGroundAttackBonusForPositions(state.boardState, attacker.position, target.position);
        const isHeroTarget = target.type === ('HERO' as Fighter['type']);
        const isHeroAttacker = attacker.type === ('HERO' as Fighter['type']);
        const oppHandCount = state.handZones[target.ownerId]?.cards?.length ?? 0;

        for (const c of legalCards) {
          // Учитываем ограничение «only target adjacent» (напр. Witness My Last Battle)
          if (!adjacent && this.requiresAdjacentTarget(c)) continue;

          const baseVal = (c.attackValue ?? 0) + hgBonus;
          const effectVal = this.attackEffectBonus(c, attacker, target, movedThisTurn(attacker), deckLeft);
          const effectivePower = baseVal + effectVal.expectedValueBonus;
          const isLethalHero = isHeroTarget && oppHandCount === 0 && effectivePower >= target.health;
          const isLikelyKill = effectivePower >= target.health;

          // Базовый скор сохраняет доминирование более сильной атаки + приоритет ATTACK над VERSATILE
          let score = baseVal * 100 + effectVal.scoreBonus;
          if (c.cardType === CardType.ATTACK) score += 8;
          if (isHeroTarget) score += 25;
          if (isHeroAttacker) score += 2;
          if (isLethalHero) score += 4000;
          else if (isHeroTarget && isLikelyKill) score += 250;

          // Не тратим драгоценный Feint (отмена эффектов) в атаку, если есть другая приличная атака
          if (this.hasEffect(c, EffectType.CANCEL_EFFECTS) && legalCards.length > 1 && !isLethalHero) {
            score -= 140;
          }

          // Против 1-HP миньона не сжигаем сильную карту (5-6), когда достаточно дешёвой атаки
          if (!isHeroTarget && target.health <= 2 && baseVal > target.health + 2 && legalCards.length > 1) {
            score -= (baseVal - target.health) * 35;
          }

          if (!best || score > best.score) {
            best = { attacker, target, card: c, score, isLethalHero };
          }
        }
      }
    }
    return best;
  }

  private buildAttackAction(
    state: GameState,
    aiUserId: string,
    pick: { attacker: Fighter; target: Fighter; card: Card; isLethalHero: boolean },
  ): AiAction {
    const abilityBoostCardId = this.chooseAttackAbilityBoost(state, aiUserId, pick.attacker, pick.target, pick.card);
    return abilityBoostCardId
      ? {
          kind: 'attack',
          attackerId: pick.attacker.id,
          targetId: pick.target.id,
          cardId: pick.card.id,
          abilityBoostCardId,
        }
      : {
          kind: 'attack',
          attackerId: pick.attacker.id,
          targetId: pick.target.id,
          cardId: pick.card.id,
        };
  }

  /** King Arthur (и герои с pre-combat boost): добавляем face-down boost-карту
   *  при атаке по вражескому герою, если рука >= 4 или это может добить врага. */
  private chooseAttackAbilityBoost(
    state: GameState,
    aiUserId: string,
    attacker: Fighter,
    target: Fighter,
    attackCard: Card,
  ): string | undefined {
    const isArthur = attacker.type === ('HERO' as Fighter['type']) &&
      (attacker.heroSlug === 'king-arthur' || fighterNameMatches(attacker.name, 'King Arthur'));
    if (!isArthur) return undefined;
    if (target.type !== ('HERO' as Fighter['type'])) return undefined;

    const hand = this.hand(state, aiUserId).filter((c) => c.id !== attackCard.id);
    if (hand.length < 3 && target.health > (attackCard.attackValue ?? 0) + 3) return undefined;

    const candidates = hand
      .filter((c) => (c.boostValue ?? 0) >= 2 && !this.hasEffect(c, EffectType.CANCEL_EFFECTS))
      .map((card, index) => ({
        card,
        index,
        boost: card.boostValue ?? 0,
        keepCost: this.cardStrategicValue(state, aiUserId, card),
      }))
      .sort((a, b) => (b.boost * 12 - b.keepCost) - (a.boost * 12 - a.keepCost) || a.index - b.index);

    return candidates[0]?.card.id;
  }

  private findBestScheme(
    state: GameState,
    aiUserId: string,
    ownFighters: Fighter[],
    enemies: Fighter[],
  ): { card: Card; score: number } | null {
    const hand = this.hand(state, aiUserId);
    const schemes = hand.filter(
      (c) => c.cardType === CardType.SCHEME && ownFighters.some((f) => this.bannerOk(state, c, f)),
    );
    if (schemes.length === 0) return null;

    const myHero = this.aiHero(state, aiUserId);
    const enemyHero = enemies.find((f) => f.type === ('HERO' as Fighter['type'])) ?? enemies[0];
    const deckLeft = state.decks[aiUserId]?.drawPile?.length ?? 0;
    const oppHandCount = enemyHero ? (state.handZones[enemyHero.ownerId]?.cards?.length ?? 0) : 0;
    const hasDefeatedMinion = state.fighters.some((f) => f.ownerId === aiUserId && f.isDefeated);

    let best: { card: Card; score: number } | null = null;
    for (const card of schemes) {
      const score = this.evaluateScheme(
        state,
        card,
        ownFighters,
        enemies,
        myHero,
        enemyHero,
        hand.length,
        deckLeft,
        oppHandCount,
        hasDefeatedMinion,
      );
      if (score > 0 && (!best || score > best.score)) {
        best = { card, score };
      }
    }
    return best;
  }

  private evaluateScheme(
    state: GameState,
    card: Card,
    ownFighters: Fighter[],
    enemies: Fighter[],
    myHero: Fighter | null,
    enemyHero: Fighter | undefined,
    handSize: number,
    deckLeft: number,
    oppHandCount: number,
    hasDefeatedMinion: boolean,
  ): number {
    const effects = card.effects ?? [];
    if (effects.length === 0) return 0;

    let score = 0;
    let totalDraws = 0;
    const bannerFighters = ownFighters.filter((f) => this.bannerOk(state, card, f));
    const sharesZoneWithEnemy = bannerFighters.some((f) => enemies.some((e) => this.shareZone(state, f, e)));
    const adjacentToEnemy = bannerFighters.some((f) => enemies.some((e) => isAdjacent(state.boardState, f.position, e.position)));

    for (const eff of effects) {
      switch (eff.type) {
        case EffectType.DAMAGE:
        case EffectType.ZONE_AREA_DAMAGE: {
          const dmg = eff.value ?? 1;
          const text = (eff.text ?? card.text ?? '').toLowerCase();
          const needsZone = text.includes('zone') || eff.type === EffectType.ZONE_AREA_DAMAGE;
          const needsAdj = text.includes('adjacent');
          if (needsAdj && !adjacentToEnemy) break;
          if (needsZone && !sharesZoneWithEnemy) break;
          if (enemyHero && dmg >= enemyHero.health) score += 2200;
          else score += 260 + dmg * 90;
          break;
        }
        case EffectType.HEAL:
        case EffectType.SET_HEALTH: {
          const missing = myHero ? Math.max(0, myHero.maxHealth - myHero.health) : 0;
          if (missing >= 2) {
            const urgency = myHero && myHero.health <= Math.ceil(myHero.maxHealth * 0.5) ? 240 : 80;
            score += 220 + Math.min(missing, eff.value ?? 2) * 85 + urgency;
          }
          break;
        }
        case EffectType.DRAW_CARD: {
          const drawN = eff.value ?? 1;
          totalDraws += drawN;
          if (handSize <= 5) {
            score += 170 + Math.max(0, 6 - handSize) * 45 + drawN * 35;
          }
          break;
        }
        case EffectType.GAIN_ACTION:
          score += 210;
          break;
        case EffectType.OPPONENT_DISCARD:
        case EffectType.OPPONENTS_CHOOSE_DISCARD:
          if (oppHandCount > 0) score += 230 + Math.min(3, oppHandCount) * 40;
          break;
        case EffectType.RETURN_DEFEATED:
          if (hasDefeatedMinion) score += 340;
          break;
        case EffectType.PLACE:
        case EffectType.MOVE:
          if (!adjacentToEnemy) score += 165;
          break;
        default:
          // Прочие полезные схемы (баффы, разведка, ongoing, токены)
          score += 130;
          break;
      }
    }

    // Никогда не играем схему на добор, если она вызывает урон от истощения колоды
    if (totalDraws > 0 && deckLeft < totalDraws) {
      return 0;
    }

    return score;
  }

  private decidePendingManeuver(state: GameState, aiUserId: string, maneuverId: string): AiAction {
    const ownFighters = this.aiFighters(state, aiUserId);
    const enemies = this.living(state).filter((f) => f.ownerId !== aiUserId);
    const hand = this.hand(state, aiUserId);

    // Определяем, стоит ли бустить манёвр картой ради прямой атаки в этот же ход
    let boostCardId: string | undefined;
    let boostValue = 0;
    if (getActionsRemaining(state) >= 1 && enemies.length > 0 && hand.length >= 3) {
      const primary = ownFighters[0];
      const enemyHero = enemies.find((f) => f.type === ('HERO' as Fighter['type'])) ?? enemies[0];
      if (primary && enemyHero && !primary.effects.some((e) => e.type === 'immobilized')) {
        const atk = this.bestAttackCard(state, aiUserId, primary);
        const alreadyInRange =
          isAdjacent(state.boardState, primary.position, enemyHero.position) ||
          (primary.attackType === 'ranged' && this.shareZone(state, primary, enemyHero));
        if (atk && (atk.attackValue ?? 0) >= 3 && !alreadyInRange) {
          const baseMove = getManeuverMovement(state, primary);
          const basePath = this.tacticalPath(state, aiUserId, primary, enemyHero, baseMove);
          const baseEnd = basePath.length > 0 ? basePath[basePath.length - 1] : primary.position;
          const baseReaches =
            isAdjacent(state.boardState, baseEnd, enemyHero.position) ||
            (primary.attackType === 'ranged' && this.adjacency.isInSameZone(state, baseEnd, enemyHero.position));

          if (!baseReaches) {
            const boostCandidates = hand
              .filter((c) => c.id !== atk.id && (c.boostValue ?? 0) >= 1 && !this.hasEffect(c, EffectType.CANCEL_EFFECTS))
              .map((card, index) => ({
                card,
                index,
                boost: card.boostValue ?? 0,
                keepCost: this.cardStrategicValue(state, aiUserId, card),
              }))
              .sort((a, b) => a.keepCost - b.keepCost || b.boost - a.boost || a.index - b.index);

            for (const cand of boostCandidates) {
              const boostedPath = this.tacticalPath(state, aiUserId, primary, enemyHero, baseMove + cand.boost);
              if (boostedPath.length <= baseMove) continue;
              const endPos = boostedPath[boostedPath.length - 1];
              const boostedReaches =
                isAdjacent(state.boardState, endPos, enemyHero.position) ||
                (primary.attackType === 'ranged' && this.adjacency.isInSameZone(state, endPos, enemyHero.position));
              if (boostedReaches) {
                boostCardId = cand.card.id;
                boostValue = cand.boost;
                break;
              }
            }
          }
        }
      }
    }

    const moves: Array<{ fighterId: string; path: Position[] }> = [];
    let workState: GameState = state;
    for (const fighter of ownFighters) {
      if (fighter.effects.some((effect) => effect.type === 'immobilized')) continue;
      const currentFighter = workState.fighters.find((f) => f.id === fighter.id) ?? fighter;
      const enemy = this.nearestEnemy(workState, aiUserId, currentFighter);
      if (!enemy) continue;
      const movePoints = getManeuverMovement(workState, currentFighter) + boostValue;
      const path = this.tacticalPath(workState, aiUserId, currentFighter, enemy, movePoints);
      if (path.length > 0) {
        moves.push({ fighterId: currentFighter.id, path });
        const dest = path[path.length - 1];
        workState = {
          ...workState,
          fighters: workState.fighters.map((f) =>
            f.id === currentFighter.id ? { ...f, position: dest } : f,
          ),
        };
      }
    }
    return boostCardId
      ? { kind: 'maneuver', maneuverId, moves, boostCardId }
      : { kind: 'maneuver', maneuverId, moves };
  }

  // ---------- Карты ----------

  private hand(state: GameState, uid: string): readonly Card[] {
    return state.handZones[uid]?.cards ?? [];
  }

  /** То же правило банера, что у человека (validateBanner): неизвестный банер
   *  (опечатка в данных) не запрещает карту, иначе бот теряет всю колоду. */
  private bannerOk(state: GameState, card: Card, fighter: Fighter): boolean {
    return bannerVerdict(state.fighters, card.bannerName, fighter) !== 'denied';
  }

  private hasEffect(card: Card, type: EffectType): boolean {
    return Boolean(card.effects?.some((e) => e.type === type));
  }

  private requiresAdjacentTarget(card: Card): boolean {
    const text = [card.text ?? '', ...(card.effects?.map((e) => e.text ?? '') ?? [])].join(' ');
    return /only target a fighter adjacent/i.test(text) || /^witness my last battle$/i.test(card.name ?? '');
  }

  private attackEffectBonus(
    card: Card,
    attacker: Fighter,
    target: Fighter,
    attackerMoved: boolean,
    deckLeft: number,
  ): { expectedValueBonus: number; scoreBonus: number } {
    let expectedValueBonus = 0;
    let scoreBonus = 0;
    const effects = card.effects ?? [];
    for (const e of effects) {
      if (e.type === EffectType.DAMAGE) scoreBonus += 35 * (e.value ?? 1);
      else if (e.type === EffectType.HEAL && attacker.health < attacker.maxHealth) scoreBonus += 30 * (e.value ?? 1);
      else if (e.type === EffectType.DRAW_CARD && deckLeft >= (e.value ?? 1) + 2) scoreBonus += 20 * (e.value ?? 1);
      else if (e.type === EffectType.GAIN_ACTION) scoreBonus += 45;
      else if (e.type === EffectType.MODIFY_VALUE || e.type === EffectType.MODIFY_ATTACK) {
        const text = (e.text ?? card.text ?? '').toLowerCase();
        if (text.includes('started this turn in a different space') || text.includes('moved')) {
          if (attackerMoved) {
            expectedValueBonus += e.value ?? 2;
            scoreBonus += (e.value ?? 2) * 85;
          }
        } else if ((e.value ?? 0) > 0) {
          scoreBonus += (e.value ?? 1) * 25;
        }
      }
    }
    if (target.health <= (card.attackValue ?? 0) + expectedValueBonus) {
      scoreBonus += 15;
    }
    return { expectedValueBonus, scoreBonus };
  }

  /** Стратегическая ценность карты в руке (для discardToLimit, DECK_TOP_PICK, boost-жертвы).
   *  На идентичных картах даёт строго одинаковый результат → сохраняет стабильность тай-брейков. */
  private cardStrategicValue(state: GameState, uid: string, card: Card): number {
    const own = this.aiFighters(state, uid);
    const playable = own.length === 0 || own.some((f) => this.bannerOk(state, card, f));
    if (!playable) return -50 + (card.boostValue ?? 0);

    const combatVal = Math.max(card.attackValue ?? 0, card.defenseValue ?? 0);
    let score = combatVal * 10 + (card.boostValue ?? 0) * 2;
    if (card.cardType === CardType.VERSATILE) score += 6;
    if (this.hasEffect(card, EffectType.CANCEL_EFFECTS)) score += 28;
    if (this.hasEffect(card, EffectType.PREVENT_DAMAGE)) score += 22;
    if (this.hasEffect(card, EffectType.GAIN_ACTION)) score += 20;
    if (this.hasEffect(card, EffectType.HEAL)) score += 14;
    if (this.hasEffect(card, EffectType.DAMAGE)) score += 12;
    if (this.hasEffect(card, EffectType.DRAW_CARD)) score += 10;
    return score;
  }

  private bestAttackCard(state: GameState, uid: string, fighter: Fighter): Card | null {
    const cards = this.hand(state, uid).filter(
      (c) => (c.cardType === CardType.ATTACK || c.cardType === CardType.VERSATILE) && this.bannerOk(state, c, fighter),
    );
    // При равном attackValue предпочитаем ATTACK над VERSATILE — не тратим
    // универсальную карту, когда есть чистая атака той же силы.
    return cards.reduce<Card | null>((best, c) => {
      if (best === null) return c;
      const cv = c.attackValue ?? 0;
      const bv = best.attackValue ?? 0;
      if (cv > bv) return c;
      if (cv === bv && c.cardType === CardType.ATTACK && best.cardType !== CardType.ATTACK) return c;
      return best;
    }, null);
  }

  private bestDefenseCard(state: GameState, uid: string, targetFighterId?: string): Card | null {
    // targetFighterId (combatInfo) — атакованный боец-защитник; фолбэк на
    // героя бота для состояний без явного таргета
    const fighter =
      (targetFighterId && state.fighters.find((f) => f.id === targetFighterId)) ||
      this.aiHero(state, uid);
    const effectiveDefenseValue = (c: Card): number =>
      canDefendWithBasket(state, uid, c) ? (c.attackValue ?? 0) : (c.defenseValue ?? 0);
    const cards = this.hand(state, uid).filter(
      (c) =>
        (c.cardType === CardType.DEFENSE ||
          c.cardType === CardType.VERSATILE ||
          canDefendWithBasket(state, uid, c)) &&
        (!fighter || this.bannerOk(state, c, fighter)),
    );
    if (cards.length === 0) return null;

    const isMinion = fighter && fighter.type !== ('HERO' as Fighter['type']) && fighter.health <= 1;
    const scoreDef = (c: Card): number => {
      const val = effectiveDefenseValue(c);
      let s = val * 100;
      if (c.cardType === CardType.DEFENSE) s += 12;
      // Защищая героя, ценим отмену эффектов (Feint) и предотвращение урона
      if (!isMinion) {
        if (this.hasEffect(c, EffectType.CANCEL_EFFECTS)) s += 160;
        if (this.hasEffect(c, EffectType.PREVENT_DAMAGE)) s += 140;
        if (this.hasEffect(c, EffectType.HEAL) && fighter && fighter.health < fighter.maxHealth) s += 55;
      } else {
        // Не тратим Feint / супер-защиту на 1-HP миньона, если есть простая альтернатива
        if (this.hasEffect(c, EffectType.CANCEL_EFFECTS)) s -= 120;
      }
      return s;
    };

    return cards.reduce<Card | null>((best, c) => {
      if (best === null) return c;
      return scoreDef(c) > scoreDef(best) ? c : best;
    }, null);
  }

  // ---------- Бойцы / геометрия ----------

  /** Кандидаты MOVE/PLACE: живые бойцы из fighterIds (или все живые),
   *  проходящие ownership (targetsOpponent/anyOwner) и fighterName-банер. */
  private movableFighters(state: GameState, uid: string, p: PendingEffect): Fighter[] {
    const pool = p.fighterIds
      ? p.fighterIds
          .map((id) => state.fighters.find((f) => f.id === id))
          .filter((f): f is Fighter => !!f)
      : this.living(state);
    return pool.filter((f) => {
      if (f.health <= 0 || f.isDefeated) return false;
      if (!p.anyOwner) {
        const allowedOwner = p.targetsOpponent === true ? f.ownerId !== uid : f.ownerId === uid;
        if (!allowedOwner) return false;
      }
      if (p.fighterName && !bannerAllows(p.fighterName, f) && !fighterNameMatches(f.name, p.fighterName)) return false;
      return true;
    });
  }

  /** Детерминированный выбор: свой герой → свой другой боец → ближайший к
   *  своему бойцу кандидат (targetsOpponent/anyOwner без своих бойцов в списке). */
  private pickMovableFighter(state: GameState, uid: string, candidates: Fighter[]): Fighter | null {
    const own = candidates.filter((f) => f.ownerId === uid);
    if (own.length > 0) {
      return own.find((f) => f.type === ('HERO' as Fighter['type'])) ?? own[0];
    }
    const anchor =
      this.aiHero(state, uid) ?? this.living(state).find((f) => f.ownerId === uid) ?? state.fighters[0];
    if (!anchor) return candidates[0] ?? null;
    const dist = distanceField(state.boardState, anchor.position);
    return candidates.reduce((a, b) => (dist(a.position) <= dist(b.position) ? a : b));
  }

  private living(state: GameState): Fighter[] {
    return state.fighters.filter((f) => f.health > 0 && !f.isDefeated);
  }

  private aiHero(state: GameState, uid: string): Fighter | null {
    const mine = this.living(state).filter((f) => f.ownerId === uid);
    return mine.find((f) => f.type === ('HERO' as Fighter['type'])) ?? mine[0] ?? null;
  }

  private aiFighters(state: GameState, uid: string): Fighter[] {
    const mine = this.living(state).filter((f) => f.ownerId === uid);
    return [
      ...mine.filter((f) => f.type === ('HERO' as Fighter['type'])),
      ...mine.filter((f) => f.type !== ('HERO' as Fighter['type'])),
    ];
  }

  private nearestEnemy(state: GameState, uid: string, from: Fighter): Fighter | null {
    const enemies = this.living(state).filter((f) => f.ownerId !== uid);
    if (enemies.length === 0) return null;
    const heroes = enemies.filter((f) => f.type === ('HERO' as Fighter['type']));
    const pool = heroes.length > 0 ? heroes : enemies;
    // Дистанция — board-topology (сетка: манхэттен; топология: по линиям)
    const dist = distanceField(state.boardState, from.position);
    return pool.reduce((a, b) => (dist(a.position) <= dist(b.position) ? a : b));
  }

  private shareZone(state: GameState, a: Fighter, b: Fighter): boolean {
    return this.adjacency.isInSameZone(state, a.position, b.position);
  }

  /** Тактический выбор пути манёвра:
   *  - Дальник (ranged): ищет клетку в одной зоне с врагом на безопасной дистанции >= 2 (кайтит милишников!),
   *    а если одна зона недостижима — приближается к врагу.
   *  - Милишник (melee): приближается к врагу, предпочитая возвышенность (High Ground) при равной дистанции. */
  private tacticalPath(
    state: GameState,
    aiUserId: string,
    mine: Fighter,
    enemy: Fighter,
    maxCost: number,
  ): Position[] {
    if (maxCost < 1) return [];
    if (mine.attackType !== 'ranged') {
      return this.pathToward(state, mine, enemy, maxCost);
    }

    const blockedPositions = new Set(
      this.living(state)
        .filter((f) => f.id !== mine.id && f.ownerId !== mine.ownerId)
        .map((f) => `${f.position.x}:${f.position.y}`),
    );
    const livingPositions = new Set(
      this.living(state).map((f) => `${f.position.x}:${f.position.y}`),
    );
    const meleeEnemies = this.living(state).filter(
      (f) => f.ownerId !== aiUserId && f.attackType !== 'ranged',
    );
    const distToEnemy = distanceField(state.boardState, enemy.position);

    const scoreRangedCell = (pos: Position): number => {
      const sameZone = this.adjacency.isInSameZone(state, pos, enemy.position);
      const d = distToEnemy(pos);
      const adjMelee = meleeEnemies.some((e) => isAdjacent(state.boardState, pos, e.position));
      const hg = getHighGroundAttackBonusForPositions(state.boardState, pos, enemy.position);
      let score = -d * 10;
      if (sameZone) score += 120;
      if (sameZone && !adjMelee && d >= 2) score += 85;
      if (adjMelee) score -= 70;
      score += hg * 25;
      return score;
    };

    const queue: Array<{ position: Position; path: Position[] }> = [{ position: mine.position, path: [] }];
    const visited = new Set([posKey(mine.position)]);
    let best: Position[] = [];
    let bestScore = scoreRangedCell(mine.position);

    for (let index = 0; index < queue.length; index++) {
      const current = queue[index];
      if (current.path.length >= maxCost) continue;
      for (const nextPos of movementNeighbours(state.boardState, mine, current.position)) {
        const cell = state.boardState.cells[nextPos.y]?.[nextPos.x];
        const key = `${nextPos.x}:${nextPos.y}`;
        if (!isCellPassable(cell) || blockedPositions.has(key) || visited.has(key)) continue;
        visited.add(key);
        const path = [...current.path, nextPos];
        queue.push({ position: nextPos, path });
        if (!livingPositions.has(key)) {
          const score = scoreRangedCell(nextPos);
          if (score > bestScore) {
            bestScore = score;
            best = path;
          }
        }
      }
    }
    return best;
  }

  /** Отталкивание врага подальше от нашего героя (для targetsOpponent MOVE). */
  private stepAway(
    state: GameState,
    target: Fighter,
    awayFrom: Fighter,
    maxCost: number,
  ): Position | null {
    if (maxCost < 1) return null;
    const blockedPositions = new Set(
      this.living(state)
        .filter((f) => f.id !== target.id && f.ownerId !== target.ownerId)
        .map((f) => `${f.position.x}:${f.position.y}`),
    );
    const livingPositions = new Set(
      this.living(state).map((f) => `${f.position.x}:${f.position.y}`),
    );
    const distFromAnchor = distanceField(state.boardState, awayFrom.position);
    const queue: Array<{ position: Position; steps: number }> = [{ position: target.position, steps: 0 }];
    const visited = new Set([posKey(target.position)]);
    let bestPos: Position | null = null;
    let bestDist = distFromAnchor(target.position);

    for (let index = 0; index < queue.length; index++) {
      const current = queue[index];
      if (current.steps >= maxCost) continue;
      for (const nextPos of movementNeighbours(state.boardState, target, current.position)) {
        const cell = state.boardState.cells[nextPos.y]?.[nextPos.x];
        const key = `${nextPos.x}:${nextPos.y}`;
        if (!isCellPassable(cell) || blockedPositions.has(key) || visited.has(key)) continue;
        visited.add(key);
        queue.push({ position: nextPos, steps: current.steps + 1 });
        const d = distFromAnchor(nextPos);
        if (d > bestDist && !livingPositions.has(key)) {
          bestDist = d;
          bestPos = nextPos;
        }
      }
    }
    return bestPos;
  }

  /**
   * BFS-путь до maxCost очков, СТРОГО приближающий к врагу по дистанции
   * доски (board-topology: манхэттен на сетке, graph distance по линиям на
   * топологической доске). Живые враги блокируют прохождение
   * (blockedPositions), живые союзники проходимы насквозь, но путь не может
   * ЗАКАНЧИВАТЬСЯ на занятой клетке; побеждённые бойцы никого не блокируют
   * (GD-015). Среди достижимых выбираем свободную клетку с минимальной
   * дистанцией до врага (при равенстве — возвышенность).
   */
  private stepToward(
    state: GameState,
    mine: Fighter,
    enemy: Fighter,
    maxCost: number,
  ): { x: number; y: number } | null {
    const path = this.pathToward(state, mine, enemy, maxCost);
    return path.length ? path[path.length - 1] : null;
  }

  private pathToward(state: GameState, mine: Fighter, enemy: Fighter, maxCost: number): Position[] {
    if (maxCost < 1) return [];

    // Прохождение блокируют только живые ВРАГИ; союзники проходимы насквозь
    const blockedPositions = new Set(
      this.living(state)
        .filter((f) => f.id !== mine.id && f.ownerId !== mine.ownerId)
        .map((f) => `${f.position.x}:${f.position.y}`),
    );
    const livingPositions = new Set(
      this.living(state).map((f) => `${f.position.x}:${f.position.y}`),
    );

    const distToEnemy = distanceField(state.boardState, enemy.position);
    const queue: Array<{ position: Position; path: Position[] }> = [{ position: mine.position, path: [] }];
    const visited = new Set([posKey(mine.position)]);
    let best: Position[] = [];
    let bestDist = distToEnemy(mine.position);
    let bestHg = getHighGroundAttackBonusForPositions(state.boardState, mine.position, enemy.position);
    for (let index = 0; index < queue.length; index++) {
      const current = queue[index];
      if (current.path.length >= maxCost) continue;
      // Используем movementNeighbours (включает переходы между жетонами тумана Invisible Man)
      for (const nextPos of movementNeighbours(state.boardState, mine, current.position)) {
        const cell = state.boardState.cells[nextPos.y]?.[nextPos.x];
        const key = `${nextPos.x}:${nextPos.y}`;
        if (!isCellPassable(cell) || blockedPositions.has(key) || visited.has(key)) continue;
        visited.add(key);
        const path = [...current.path, nextPos];
        queue.push({ position: nextPos, path });
        const distance = distToEnemy(nextPos);
        const hg = getHighGroundAttackBonusForPositions(state.boardState, nextPos, enemy.position);
        // Финал пути — только на свободной клетке (не на живом бойце)
        if (!livingPositions.has(key) && (distance < bestDist || (distance === bestDist && best.length > 0 && hg > bestHg))) {
          bestDist = distance;
          bestHg = hg;
          best = path;
        }
      }
    }

    return best;
  }
}
