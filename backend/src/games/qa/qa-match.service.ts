import { BadRequestException, Injectable, NotFoundException } from '@nestjs/common';
import { PrismaService } from '../../database/prisma.service';
import { GameService } from '../game.service';
import { GameStateService } from '../game-state.service';
import { GameStatus } from '../dto';
import type { Card, GameState, HandCard } from '../../game-engine/models';
import {
  isQaMenuEnabled,
  type QaMatchConfig,
  type QaPlayerHandConfig,
  type QaStatePreset,
} from '../../game-engine/models/qa-config.model';
import { applyQaStatePreset } from '../../game-engine/services/qa-hand-refill.helper';

export interface QaCapabilitiesInfo {
  enabled: boolean;
  policies: string[];
  modes: string[];
}

@Injectable()
export class QaMatchService {
  constructor(
    private readonly prisma: PrismaService,
    private readonly gameService: GameService,
    private readonly gameStateService: GameStateService,
  ) {}

  getCapabilities(): QaCapabilitiesInfo {
    return {
      enabled: isQaMenuEnabled(),
      policies: ['NORMAL', 'CYCLE_ALL_UNIQUE', 'ORDERED_DECK', 'SCRIPTED_REFILL_QUEUE'],
      modes: ['SINGLE_QA_MATCH', 'ONE_VS_ALL', 'ALL_VS_ALL'],
    };
  }

  /**
   * Attaches or updates QaMatchConfig on a LOBBY or IN_PROGRESS game.
   * In LOBBY: persisted on Game.boardState.__qaConfig (zero schema migration).
   * In IN_PROGRESS: updates GameState.metadata.qaConfig and publishes snapshot.
   */
  async configureMatch(gameId: string, userId: string, rawConfigJson: string): Promise<string> {
    await this.gameService.requireParticipation(gameId, userId);

    let parsed: QaMatchConfig;
    try {
      parsed = JSON.parse(rawConfigJson) as QaMatchConfig;
    } catch {
      throw new BadRequestException('Invalid QA config JSON');
    }
    if (!parsed || typeof parsed !== 'object') {
      throw new BadRequestException('QA config must be a JSON object');
    }

    const normalized: QaMatchConfig = {
      enabled: parsed.enabled !== false,
      recordTrace: parsed.recordTrace !== false,
      ...(parsed.scenarioId ? { scenarioId: parsed.scenarioId } : {}),
      ...(parsed.preset ? { preset: parsed.preset } : {}),
      ...(parsed.host ? { host: parsed.host } : {}),
      ...(parsed.joiner ? { joiner: parsed.joiner } : {}),
      ...(parsed.players ? { players: parsed.players } : {}),
    };

    const game = await this.prisma.game.findUnique({
      where: { id: gameId },
      include: { players: { orderBy: { seatOrder: 'asc' } } },
    });
    if (!game) throw new NotFoundException('Игра не найдена');

    if (game.status === GameStatus.LOBBY || game.status === GameStatus.PENDING) {
      const prevBoardState =
        game.boardState && typeof game.boardState === 'object' && !Array.isArray(game.boardState)
          ? (game.boardState as Record<string, unknown>)
          : {};
      await this.prisma.game.update({
        where: { id: gameId },
        data: {
          boardState: {
            ...prevBoardState,
            __qaConfig: normalized,
          } as any,
        },
      });
      return JSON.stringify({ status: 'STAGED_IN_LOBBY', gameId, qaConfig: normalized });
    }

    if (game.status !== GameStatus.IN_PROGRESS) {
      throw new BadRequestException(`Cannot configure QA match in status ${game.status}`);
    }

    const state = await this.gameStateService.loadState(gameId);
    const hostUid = game.players[0]?.userId ?? game.hostId;
    const joinerUid = game.players[1]?.userId ?? game.opponentId ?? '';
    const mergedPlayers: Record<string, QaPlayerHandConfig> = {
      ...(state.metadata.qaConfig?.players ?? {}),
      ...(normalized.players ?? {}),
    };
    if (normalized.host && hostUid) mergedPlayers[hostUid] = normalized.host;
    if (normalized.joiner && joinerUid) mergedPlayers[joinerUid] = normalized.joiner;

    const updated: GameState = {
      ...state,
      sequenceNumber: state.sequenceNumber + 1,
      metadata: {
        ...state.metadata,
        qaConfig: {
          ...normalized,
          players: mergedPlayers,
          recycleSeq: state.metadata.qaConfig?.recycleSeq ?? 0,
        },
        lastActionAt: new Date(),
        lastActionBy: userId,
      },
    };
    await this.gameStateService.saveState(gameId, updated);
    return JSON.stringify({ status: 'APPLIED_LIVE', gameId, seq: updated.sequenceNumber, qaConfig: updated.metadata.qaConfig });
  }

  /**
   * Immediately builds targetUserId's hand from the exact list of catalog cardIds (in-match QA tool).
   */
  async setPlayerHand(
    gameId: string,
    callerUserId: string,
    targetUserId: string,
    cardIds: readonly string[],
  ): Promise<string> {
    await this.gameService.requireParticipation(gameId, callerUserId);
    const state = await this.gameStateService.loadState(gameId);
    const uid = targetUserId || callerUserId;
    const deck = state.decks[uid];
    const handZone = state.handZones[uid];
    if (!deck || !handZone) {
      throw new BadRequestException(`Player ${uid} has no active deck/hand in game ${gameId}`);
    }

    const drawPile = [...deck.drawPile];
    const discardPile = [...(state.discardPiles[uid] ?? [])];
    const prevHand = [...handZone.cards];
    const newHand: HandCard[] = [];
    let recycleSeq = state.metadata.qaConfig?.recycleSeq ?? 0;

    for (const catalogId of cardIds) {
      let picked: Card | undefined;
      const hIdx = prevHand.findIndex((c) => c.cardId === catalogId);
      if (hIdx !== -1) {
        picked = prevHand.splice(hIdx, 1)[0];
      } else {
        const dIdx = drawPile.findIndex((c) => c.cardId === catalogId);
        if (dIdx !== -1) {
          picked = drawPile.splice(dIdx, 1)[0];
        } else {
          const disIdx = discardPile.findIndex((c) => c.cardId === catalogId);
          if (disIdx !== -1) {
            picked = discardPile.splice(disIdx, 1)[0];
          } else {
            const tpl = deck.cards.find((c) => c.cardId === catalogId);
            if (tpl) {
              recycleSeq += 1;
              picked = { ...tpl, id: `qa::${tpl.cardId}::${recycleSeq}` };
            }
          }
        }
      }
      if (picked) {
        newHand.push({ ...picked, isVisible: true });
      }
    }

    // Return unpicked old hand cards to bottom of drawPile so deck total stays consistent.
    const nextDrawPile = [...drawPile, ...prevHand.map(({ isVisible: _v, ...rest }) => rest as Card)];

    const nextState: GameState = {
      ...state,
      sequenceNumber: state.sequenceNumber + 1,
      decks: {
        ...state.decks,
        [uid]: { ...deck, drawPile: nextDrawPile, topCard: nextDrawPile[0] },
      },
      discardPiles: {
        ...state.discardPiles,
        [uid]: discardPile,
      },
      handZones: {
        ...state.handZones,
        [uid]: { ...handZone, cards: newHand },
      },
      metadata: {
        ...state.metadata,
        qaConfig: {
          enabled: true,
          recordTrace: true,
          ...(state.metadata.qaConfig ?? {}),
          recycleSeq,
        },
        lastActionAt: new Date(),
        lastActionBy: callerUserId,
      },
    };

    await this.gameStateService.saveState(gameId, nextState);
    return JSON.stringify({
      status: 'HAND_UPDATED',
      gameId,
      targetUserId: uid,
      seq: nextState.sequenceNumber,
      hand: newHand.map((c) => ({ id: c.id, cardId: c.cardId, name: c.nameEn ?? c.name })),
    });
  }

  /**
   * Applies a QaStatePreset live to an IN_PROGRESS game (HP, adjacency, fog, rage, deck trim).
   */
  async applyLivePreset(gameId: string, callerUserId: string, presetJson: string): Promise<string> {
    await this.gameService.requireParticipation(gameId, callerUserId);
    let preset: QaStatePreset;
    try {
      preset = JSON.parse(presetJson) as QaStatePreset;
    } catch {
      throw new BadRequestException('Invalid QA preset JSON');
    }

    const state = await this.gameStateService.loadState(gameId);
    const hostUid = state.players[0]?.userId ?? callerUserId;
    const joinerUid = state.players[1]?.userId ?? '';
    const updated = applyQaStatePreset(state, preset, hostUid, joinerUid);
    const nextState: GameState = {
      ...updated,
      sequenceNumber: state.sequenceNumber + 1,
      metadata: {
        ...updated.metadata,
        lastActionAt: new Date(),
        lastActionBy: callerUserId,
      },
    };
    await this.gameStateService.saveState(gameId, nextState);
    return JSON.stringify({
      status: 'PRESET_APPLIED',
      gameId,
      seq: nextState.sequenceNumber,
      fighters: nextState.fighters.map((f) => ({
        id: f.id,
        name: f.name,
        hp: f.health,
        maxHp: f.maxHealth,
        pos: f.position,
        effects: f.effects,
      })),
    });
  }

  /**
   * Returns full authoritative QA inspection dump (qaTrace + hands + decks + counters)
   * for automated mechanic verification. Strictly guarded by QaEnabledGuard.
   */
  async inspectMatchQa(gameId: string, callerUserId: string): Promise<string> {
    await this.gameService.requireParticipation(gameId, callerUserId);
    const state = await this.gameStateService.loadState(gameId);
    return JSON.stringify({
      gameId: state.gameId,
      seq: state.sequenceNumber,
      phase: state.phase,
      turnCount: state.turnCount,
      currentTurnPlayerId: state.currentTurnPlayerId,
      winnerId: state.metadata.winnerId ?? null,
      qaConfig: state.metadata.qaConfig ?? null,
      qaTrace: state.metadata.qaTrace ?? [],
      heroStances: state.metadata.heroStances ?? {},
      ongoingSchemes: Object.fromEntries(
        Object.entries(state.metadata.ongoingSchemes ?? {}).map(([k, v]) => [k, v.map((c) => c.cardId)]),
      ),
      shakespeareCompletions: state.metadata.shakespeareCompletions ?? {},
      cauldrons: Object.fromEntries(
        Object.entries(state.metadata.cauldrons ?? {}).map(([k, v]) => [k, v.map((c) => c.cardId)]),
      ),
      glamours: state.metadata.glamours ?? {},
      fogCells: Object.keys(state.boardState.fog ?? {}).filter((k) => state.boardState.fog[k]),
      fighters: state.fighters.map((f) => ({
        id: f.id,
        ownerId: f.ownerId,
        heroSlug: f.heroSlug,
        name: f.name,
        type: f.type,
        hp: f.health,
        maxHp: f.maxHealth,
        defeated: !!f.isDefeated,
        pos: f.position,
        effects: f.effects,
      })),
      hands: Object.fromEntries(
        Object.entries(state.handZones).map(([uid, hz]) => [
          uid,
          hz.cards.map((c) => ({ id: c.id, cardId: c.cardId, name: c.nameEn ?? c.name, type: c.cardType })),
        ]),
      ),
      deckSizes: Object.fromEntries(
        Object.entries(state.decks).map(([uid, dk]) => [uid, dk.drawPile.length]),
      ),
      discardCounts: Object.fromEntries(
        Object.entries(state.discardPiles).map(([uid, dp]) => [uid, dp.length]),
      ),
      skippedEffects: state.metadata.skippedEffects ?? [],
      lastCombat: state.metadata.lastCombat ?? null,
      lastEffect: state.metadata.lastEffect ?? null,
    });
  }
}
