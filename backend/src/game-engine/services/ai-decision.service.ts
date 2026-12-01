import { Injectable } from '@nestjs/common';
import type { GameState, Fighter, Card, PendingEffect, Position } from '../models';
import { CardType, GamePhase, getActionsRemaining, getFighterMovement } from '../models';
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

/**
 * Решение ИИ-оппонента (VS_AI). Чистая greedy-эвристика без сайд-эффектов:
 * по GameState + id бота возвращает следующее действие либо null («боту нечего
 * делать — ход за человеком»). Исполняет действие AiTurnService.
 *
 * Сначала завершает серверные выборы. Манёвр начинается добором; путь выбирается
 * по сохранённому состоянию после добора и содержит все соседние шаги BFS.
 * Если двигаться некуда, завершает манёвр без движения.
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
  | { kind: 'attack'; attackerId: string; targetId: string; cardId: string }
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
      return { kind: 'discardToLimit', pendingId: discard.id,
        cardIds: this.hand(state, aiUserId).slice(0, discard.count).map(card => card.id) };
    }
    const maneuver = state.metadata.pendingManeuver;
    if (maneuver) {
      if (maneuver.playerId !== aiUserId) return null;
      const ownFighters = this.aiFighters(state, aiUserId);
      const moves: Array<{ fighterId: string; path: Position[] }> = [];
      let workState: GameState = state;
      for (const fighter of ownFighters) {
        if (fighter.effects.some((effect) => effect.type === 'immobilized')) continue;
        const currentFighter = workState.fighters.find((f) => f.id === fighter.id) ?? fighter;
        const enemy = this.nearestEnemy(workState, aiUserId, currentFighter);
        if (!enemy) continue;
        const path = this.pathToward(
          workState,
          currentFighter,
          enemy,
          getManeuverMovement(workState, currentFighter),
        );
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
      return { kind: 'maneuver', maneuverId: maneuver.id, moves };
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

    // Атака любым живым бойцом бота (героем или сайдкиком) при досягаемости:
    // melee — смежно, ranged — смежно или одна зона.
    let bestAttack: { attackerId: string; targetId: string; cardId: string; score: number } | null = null;
    for (const attacker of ownFighters) {
      const atk = this.bestAttackCard(state, aiUserId, attacker);
      if (!atk) continue;
      for (const target of enemies) {
        const adjacent = isAdjacent(state.boardState, attacker.position, target.position);
        const reach =
          adjacent || (attacker.attackType === 'ranged' && this.shareZone(state, attacker, target));
        if (!reach) continue;
        const heroBonus = target.type === ('HERO' as Fighter['type']) ? 10 : 0;
        const attackerHeroBonus = attacker.type === ('HERO' as Fighter['type']) ? 1 : 0;
        const score = (atk.attackValue ?? 0) * 100 + heroBonus + attackerHeroBonus;
        if (!bestAttack || score > bestAttack.score) {
          bestAttack = { attackerId: attacker.id, targetId: target.id, cardId: atk.id, score };
        }
      }
    }
    if (bestAttack) {
      return {
        kind: 'attack',
        attackerId: bestAttack.attackerId,
        targetId: bestAttack.targetId,
        cardId: bestAttack.cardId,
      };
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
      const count = (p.mode ?? 'PICK') === 'PICK' ? Math.min(p.value ?? 2, revealed.length) : revealed.length;
      return { kind: 'resolveDeckPick', effectId: p.id, cardIds: revealed.slice(0, count).map((c) => c.id) };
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
      // двигаем врага — на месте (нейтрально), лишь бы очистить pending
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

  // ---------- Карты ----------

  private hand(state: GameState, uid: string): readonly Card[] {
    return state.handZones[uid]?.cards ?? [];
  }

  /** То же правило банера, что у человека (validateBanner): неизвестный банер
   *  (опечатка в данных) не запрещает карту, иначе бот теряет всю колоду. */
  private bannerOk(state: GameState, card: Card, fighter: Fighter): boolean {
    return bannerVerdict(state.fighters, card.bannerName, fighter) !== 'denied';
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
    // Учитываем и 0-защиты (Feint/эффекты), и защиту корзинкой Little Red;
    // при равном значении предпочитаем чистую DEFENSE над VERSATILE/корзинкой.
    return cards.reduce<Card | null>((best, c) => {
      if (best === null) return c;
      const cv = effectiveDefenseValue(c);
      const bv = effectiveDefenseValue(best);
      if (cv > bv) return c;
      if (cv === bv && c.cardType === CardType.DEFENSE && best.cardType !== CardType.DEFENSE) return c;
      return best;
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
      if (p.fighterName && !bannerAllows(p.fighterName, f)) return false;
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

  /**
   * BFS-путь до maxCost очков, СТРОГО приближающий к врагу по дистанции
   * доски (board-topology: манхэттен на сетке, graph distance по линиям на
   * топологической доске). Живые враги блокируют прохождение
   * (blockedPositions), живые союзники проходимы насквозь, но путь не может
   * ЗАКАНЧИВАТЬСЯ на занятой клетке; побеждённые бойцы никого не блокируют
   * (GD-015). Среди достижимых выбираем свободную клетку с минимальной
   * дистанцией до врага.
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
        // Финал пути — только на свободной клетке (не на живом бойце)
        if (distance < bestDist && !livingPositions.has(key)) {
          bestDist = distance;
          best = path;
        }
      }
    }

    return best;
  }
}
