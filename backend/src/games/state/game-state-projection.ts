import { cauldronIngredients } from '../../game-engine/engine/sisters';
import { shakespeareLine, shakespeareSyllableCount } from '../../game-engine/engine/shakespeare';
import { GamePhase } from '../dto';
import type { GameState, GameStateMetadata, Card } from '../../game-engine/models';
import { FighterType, CardType, getFighterMovement } from '../../game-engine/models';
import { LOKI_TRICK_RECOVERY_OPTIONS } from '../../game-engine/engine/loki';
import { abilityConfigFor, getManeuverMovement } from '../../game-engine/abilities/ability-rules';
import { effectiveAbilityAttackRange } from '../../game-engine/abilities/ability-config';
import { projectLastCombat } from '../../game-engine/effects/combat-effect-log';
import { basketSymbol, canDefendWithBasket, isLittleRed } from '../../game-engine/engine/little-red-basket';
import { getItemTokenMoveBonus } from '../board-mechanics';

/**
 * Отфильтровать приватные данные для конкретного игрока:
 * - Скрывает карты в руке соперника
 * - Скрывает порядок и верхнюю карту обеих колод, сохраняя их размеры
 * - Скрывает server-only очереди, RNG, face-down combat cards до reveal
 */
export function filterPrivateGameState(state: GameState, playerId: string): GameState {
  const hiddenCard = (_card: Card, index: number): Card => ({
    id: `hidden-${index}`,
    cardId: 'hidden',
    name: '???',
    nameEn: 'Hidden',
    nameRu: 'Скрыто',
    cardType: CardType.UNIVERSAL,
  });

  const handZones = Object.fromEntries(
    Object.entries(state.handZones).map(([userId, hand]) => {
      if (userId === playerId) {
        if (state.phase !== GamePhase.COMBAT || state.metadata.combatInfo?.defenderId !== playerId) {
          return [userId, hand] as const;
        }
        const cards = hand.cards.map((card) => canDefendWithBasket(state, userId, card)
          ? { ...card, cardType: CardType.VERSATILE, defenseValue: card.attackValue }
          : card);
        return [userId, { ...hand, cards }] as const;
      }
      return [
        userId,
        {
          ...hand,
          cards: hand.cards.map((card, index) => ({
            ...hiddenCard(card, index),
            isVisible: false,
          })),
        },
      ] as const;
    }),
  );

  const decks = Object.fromEntries(
    Object.entries(state.decks).map(([userId, deck]) =>
      [userId, {
        ...deck,
        cards: deck.cards.map(hiddenCard),
        drawPile: deck.drawPile.map(hiddenCard),
        topCard: undefined,
      }] as const,
    ),
  );

  const publicMetadata = { ...state.metadata };
  delete publicMetadata.combatEffectContinuation;
  delete publicMetadata.cauldronSpellOwner;
  delete publicMetadata.lineCompletions;
  delete publicMetadata.completedLinePlayerId;
  delete publicMetadata.shakespeareCompletions;
  delete publicMetadata.afterLoveManeuver;
  delete publicMetadata.glamours;
  delete publicMetadata.pandoraBoxes;
  delete publicMetadata.combatResolutionProgress;
  delete publicMetadata.rng;
  delete publicMetadata.qaConfig;
  delete publicMetadata.qaTrace;
  delete publicMetadata.qaStepEffects;

  if (publicMetadata.lastCombat) {
    publicMetadata.lastCombat = projectLastCombat(publicMetadata.lastCombat, playerId);
  }

  if (publicMetadata.pendingEffects) {
    publicMetadata.pendingEffects = publicMetadata.pendingEffects.map((effect) => {
      const { optionEffects, effectContext, card, declineChoice, damageChoiceAfterDiscard,
        lokiInspect, nextSchemeEffects, ...choice } = effect;
      if (choice.type === 'DISCARD_CARDS' && !choice.optional) {
        choice.value = Math.min(choice.value ?? 1, state.handZones[choice.playerId]?.cards.length ?? 0);
      }
      if (choice.playerId === playerId) {
        return choice.lokiRecoveryCardId ? { ...choice, options: LOKI_TRICK_RECOVERY_OPTIONS } : choice;
      }
      return {
        ...choice,
        options: undefined,
        ...(choice.sistersDeckTop && !choice.sistersDeckTop.combatBoost && { sistersDeckTop: undefined, text: undefined }),
        revealedCards: undefined,
        selectableCardIds: undefined,
        revealedCount: choice.cardChoice === 'DISCARD_OWN_AND_DAMAGE_HERO'
          ? undefined
          : choice.revealedCards?.length,
      };
    });
  }

  const combatInfo = publicMetadata.combatInfo;
  if (combatInfo?.followUpAttack) {
    const { followUpAttack, ...visibleCombat } = combatInfo;
    publicMetadata.combatInfo = visibleCombat;
  }
  const combatHidden =
    !!combatInfo &&
    !state.metadata.combatResolutionProgress &&
    (state.phase === GamePhase.COMBAT || state.phase === GamePhase.COMBAT_RESOLVE);

  let discardPiles = state.discardPiles;
  if (combatInfo && combatHidden) {
    const attackerOwner = state.fighters.find((f) => f.id === combatInfo.attackerId)?.ownerId;
    const committedByOwner = new Map<string, ReadonlySet<string>>();
    if (attackerOwner) {
      committedByOwner.set(
        attackerOwner,
        new Set(
          [
            ...(combatInfo.attackFaceUp ? [] : [combatInfo.attackerCardId]),
            combatInfo.cardBoostCardId,
            combatInfo.abilityBoostCardId,
          ].filter((id): id is string => !!id),
        ),
      );
    }
    if (combatInfo.defenderCardId && !combatInfo.defenseFaceUp) {
      const existing = committedByOwner.get(combatInfo.defenderId) ?? new Set<string>();
      committedByOwner.set(
        combatInfo.defenderId,
        new Set([...existing, combatInfo.defenderCardId]),
      );
    }
    discardPiles = Object.fromEntries(
      Object.entries(state.discardPiles).map(([owner, pile]) => {
        const committed = committedByOwner.get(owner);
        if (!committed || committed.size === 0 || owner === playerId) {
          return [owner, pile] as const;
        }
        return [
          owner,
          pile.map((card, index) => (committed.has(card.id) ? hiddenCard(card, index) : card)),
        ] as const;
      }),
    );

    if (combatInfo.boostValue !== undefined && attackerOwner !== playerId) {
      publicMetadata.combatInfo = {
        ...combatInfo,
        boostValue: undefined,
        cardBoostCardId: undefined,
        abilityBoostCardId: undefined,
      };
    }

    const projectedCombat = publicMetadata.combatInfo ?? combatInfo;
    const isAttackOwner = attackerOwner === playerId;
    const isDefender = combatInfo.defenderId === playerId;
    const hiddenCombat: Record<string, unknown> = { ...projectedCombat };
    delete hiddenCombat.followUpAttack;
    if (!isAttackOwner && !combatInfo.bonusAttackName && !combatInfo.attackFaceUp) {
      hiddenCombat.attackValue = undefined;
      hiddenCombat.attackerCardId = undefined;
    }
    if (!isDefender && combatInfo.defenderCardId && !combatInfo.defenseFaceUp) {
      hiddenCombat.defenseValue = undefined;
      hiddenCombat.defenderCardId = undefined;
    }
    publicMetadata.combatInfo = hiddenCombat as unknown as GameStateMetadata['combatInfo'];
  }

  const maneuver = publicMetadata.pendingManeuver;
  const fighters = state.fighters.map(fighter => {
    const config = abilityConfigFor(fighter.heroSlug ?? fighter.heroId);
    const attackRange = effectiveAbilityAttackRange(config, state.metadata.heroStances?.[fighter.ownerId]);
    const bridgeMoveBonus = fighter.effects.reduce(
      (sum, e) => (e.type === 'bridgeMoveBonus' ? sum + (e.value ?? 0) : sum),
      0,
    );
    const movement = maneuver?.playerId === playerId && fighter.ownerId === playerId
      ? getManeuverMovement(state, fighter) + getItemTokenMoveBonus(fighter) + bridgeMoveBonus
      : getFighterMovement(fighter);
    const basket = isLittleRed(fighter) ? basketSymbol(state, fighter.ownerId) : undefined;
    const slug = fighter.heroSlug ?? fighter.heroId;
    const isShakespeare = slug === 'shakespeare' && fighter.type === FighterType.HERO;
    const completedLines = isShakespeare ? state.metadata.shakespeareCompletions?.[fighter.ownerId] : undefined;
    const resource = basket ? `basket-${basket}`
      : isShakespeare
        ? `verse-${shakespeareSyllableCount(shakespeareLine(state, fighter.ownerId))}`
        : slug === 'the-wayward-sisters'
          ? `brew-${[...cauldronIngredients(state, fighter.ownerId)].sort().join(',')}` : undefined;
    return attackRange === undefined && movement === getFighterMovement(fighter) && !resource ? fighter : {
      ...fighter,
      ...(attackRange !== undefined && { attackRange }),
      ...(movement !== getFighterMovement(fighter) && { movement }),
      ...(resource && {
        effects: [
          ...fighter.effects,
          { type: resource, duration: 'permanent' as const },
          ...(completedLines ? [{ type: `sonnet-completed-${completedLines}`, duration: 'permanent' as const }] : []),
        ],
      }),
    };
  });

  return { ...state, fighters, handZones, decks, discardPiles, metadata: publicMetadata };
}

export function buildPublicDeckLists(state: GameState): Array<{
  playerId: string;
  total: number;
  cards: Array<{
    cardId: string;
    name: string;
    nameEn: string | null;
    nameRu: string | null;
    cardType: string;
    attackValue: number | null;
    defenseValue: number | null;
    boostValue: number | null;
    bannerName: string | null;
    text: string | null;
    textRu: string | null;
    count: number;
  }>;
}> {
  const typeOrder: Record<string, number> = {
    [CardType.ATTACK]: 0,
    [CardType.VERSATILE]: 1,
    [CardType.UNIVERSAL]: 1,
    [CardType.DEFENSE]: 2,
    [CardType.SCHEME]: 3,
  };
  const printedValue = (value: unknown): number | null =>
    typeof value === 'number' && Number.isFinite(value) ? Math.trunc(value) : null;
  const orderedPlayers = state.players.map((p) => p.userId);
  for (const userId of Object.keys(state.decks)) {
    if (!orderedPlayers.includes(userId)) orderedPlayers.push(userId);
  }
  return orderedPlayers
    .filter((userId) => !!state.decks[userId])
    .map((userId) => {
      const groups = new Map<string, { card: Card; count: number }>();
      for (const card of state.decks[userId].cards ?? []) {
        const key = card.cardId || card.id;
        const group = groups.get(key);
        if (group) group.count += 1;
        else groups.set(key, { card, count: 1 });
      }
      const cards = [...groups.entries()].map(([cardId, { card, count }]) => ({
        cardId,
        name: card.name,
        nameEn: card.nameEn ?? null,
        nameRu: card.nameRu ?? null,
        cardType: String(card.cardType),
        attackValue: printedValue(card.attackValue),
        defenseValue: printedValue(card.defenseValue),
        boostValue: printedValue(card.boostValue),
        bannerName: card.bannerName ?? null,
        text: card.text ?? null,
        textRu: card.textRu ?? null,
        count,
      }));
      cards.sort(
        (a, b) =>
          (typeOrder[a.cardType] ?? 9) - (typeOrder[b.cardType] ?? 9) ||
          a.name.localeCompare(b.name) ||
          a.cardId.localeCompare(b.cardId),
      );
      return { playerId: userId, total: cards.reduce((sum, c) => sum + c.count, 0), cards };
    });
}
