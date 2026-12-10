import type {
  GameState,
  GameStateMetadata,
  CombatState,
  Fighter,
  Card,
  DeckState,
  HandZone,
  BoardLayoutFrame,
} from '../../game-engine/models';
import { FighterType, createEmptyBoardState } from '../../game-engine/models';
import { isRngState } from '../../game-engine/engine/rng';
import type {
  BoardMechanicsConfig,
  BoardMechanicsRuntimeState,
} from '../board-mechanics';
import type { GamePhase } from '../dto';

/* eslint-disable @typescript-eslint/no-unsafe-assignment */
/* eslint-disable @typescript-eslint/no-unsafe-member-access */
/* eslint-disable @typescript-eslint/no-unsafe-call */
/* eslint-disable @typescript-eslint/no-redundant-type-constituents */
/* eslint-disable @typescript-eslint/no-unsafe-argument */

export interface SerializedGameState {
  v: number;
  g: string;
  s: number;
  p: GamePhase;
  t: number;
  c: string;
  pl: SerializedPlayer[];
  f: SerializedFighter[];
  d: Record<string, SerializedDeck>;
  dp?: Readonly<Record<string, readonly Card[]>>;
  h: Record<string, SerializedHand>;
  b: SerializedBoard;
  m: {
    la: string;
    lb: string;
    v: number;
    ar?: number;
    act?: number;
    sf?: boolean;
    ftv?: GameState['metadata']['fixedTurnCardValue'];
    lhs?: GameState['metadata']['lastHandShield'];
    ci?: SerializedCombatInfo;
    cc?: GameStateMetadata['combatEffectContinuation'];
    cp?: GameStateMetadata['combatResolutionProgress'];
    gl?: GameStateMetadata['glamours'];
    pb?: GameStateMetadata['pandoraBoxes'];
    og?: GameStateMetadata['ongoingSchemes'];
    vrd?: GameStateMetadata['vanishedReturnDraw'];
    ea?: GameStateMetadata['lastExpansionAbility'];
    am?: GameStateMetadata['afterLoveManeuver'];
    sc?: GameStateMetadata['cauldrons'];
    so?: string;
    sl?: GameStateMetadata['shakespeareLines'];
    sn?: GameStateMetadata['shakespeareCompletions'];
    sq?: GameStateMetadata['lineCompletions'];
    sp?: GameStateMetadata['completedLinePlayerId'];
    pc?: number;
    wi?: string;
    tsp?: Record<string, { x: number; y: number }>;
    pe?: readonly unknown[];
    pm?: GameStateMetadata['pendingManeuver'];
    ps?: string;
    phd?: GameStateMetadata['pendingHandDiscard'];
    mt?: boolean;
    at?: boolean;
    atf?: GameStateMetadata['attackedFighterIdsThisTurn'];
    lc?: boolean;
    wc?: boolean;
    cd?: number;
    hs?: Record<string, string>;
    fp?: string;
    pte?: GameStateMetadata['pendingTurnEnd'];
    lm?: GameStateMetadata['lastMovement'];
    se?: GameStateMetadata['skippedEffects'];
    lcr?: GameStateMetadata['lastCombat'];
    le?: GameStateMetadata['lastEffect'];
    rs?: GameStateMetadata['rng'];
    qa?: GameStateMetadata['qaConfig'];
    qt?: GameStateMetadata['qaTrace'];
  };
}

export interface SerializedPlayer {
  uid: string;
  hid: string;
  hp: number;
  mhp: number;
  fid: readonly string[];
  alv: boolean;
}

export interface SerializedFighter {
  id: string;
  oid: string;
  hid: string;
  n: string;
  ty: FighterType;
  hp: number;
  mhp: number;
  pos: { x: number; y: number };
  e: readonly any[];
  hs: boolean;
  si?: readonly string[];
  df?: boolean;
  mv?: number;
  at?: string;
  sl?: string;
  lg?: boolean;
  sp?: { x: number; y: number };
}

export interface SerializedCombatInfo {
  aid: string;
  did: string;
  tf?: string;
  ac: string;
  dc?: string;
  av: number;
  bv?: number;
  cbc?: string;
  rab?: number;
  rdb?: number;
  sbi?: CombatState['spentBoostCardIds'];
  rai?: CombatState['replacedOwnAttackIds'];
  abc?: string;
  dv: number;
  pv?: number;
  df?: boolean;
  bn?: string;
  bb?: number;
  fu?: CombatState['followUpAttack'];
  sa: string;
  ta?: string;
}

export interface SerializedDeck {
  c: number;
  tc?: Card;
  cards?: readonly Card[];
  pile?: readonly Card[];
}

export interface SerializedHand {
  c: SerializedHandCard[];
  ms: number;
}

export interface SerializedHandCard extends Card {
  v: boolean;
}

export interface SerializedBoard {
  dr: Record<string, boolean>;
  fg: Record<string, boolean>;
  tk: Record<string, any>;
  cells?: readonly (readonly any[])[];
  w?: number;
  h?: number;
  lf?: BoardLayoutFrame;
  mc?: BoardMechanicsConfig;
  ms?: BoardMechanicsRuntimeState;
}

const SERIALIZATION_VERSION = 1;

export function serializeGameState(state: GameState): SerializedGameState {
  return {
    v: SERIALIZATION_VERSION,
    g: state.gameId,
    s: state.sequenceNumber,
    p: state.phase,
    t: state.turnCount,
    c: state.currentTurnPlayerId,
    pl: state.players.map((p) => ({
      uid: p.userId,
      hid: p.heroId,
      hp: p.health,
      mhp: p.maxHealth,
      fid: p.fighterIds,
      alv: p.isAlive,
    })),
    f: state.fighters.map((f) => ({
      id: f.id,
      oid: f.ownerId,
      hid: f.heroId,
      n: f.name,
      ty: f.type,
      hp: f.health,
      mhp: f.maxHealth,
      pos: f.position,
      e: f.effects,
      hs: f.hasSidekick,
      si: f.sidekickIds,
      df: f.isDefeated,
      mv: f.movement,
      at: f.attackType,
      sl: f.heroSlug,
      ...(f.isLarge ? { lg: true } : {}),
      ...(f.secondaryPosition ? { sp: f.secondaryPosition } : {}),
    })),
    d: Object.entries(state.decks).reduce(
      (acc, [userId, deck]) => {
        acc[userId] = {
          c: deck.drawPile.length,
          tc: deck.topCard,
          cards: deck.cards,
          pile: deck.drawPile,
        };
        return acc;
      },
      {} as Record<string, SerializedDeck>,
    ),
    dp: state.discardPiles,
    h: Object.entries(state.handZones).reduce(
      (acc, [userId, hand]) => {
        acc[userId] = {
          c: hand.cards.map((card) => ({
            ...card,
            v: card.isVisible,
          })),
          ms: hand.maxSize,
        };
        return acc;
      },
      {} as Record<string, SerializedHand>,
    ),
    b: {
      dr: state.boardState.doors,
      fg: state.boardState.fog,
      tk: state.boardState.tokens,
      cells: state.boardState.cells,
      w: state.boardState.width,
      h: state.boardState.height,
      ...(state.boardState.layoutFrame ? { lf: state.boardState.layoutFrame } : {}),
      ...(state.boardState.mechanics ? { mc: state.boardState.mechanics } : {}),
      ...(state.boardState.mechanicsState ? { ms: state.boardState.mechanicsState } : {}),
    },
    m: {
      la: state.metadata.lastActionAt.toISOString(),
      lb: state.metadata.lastActionBy,
      v: state.metadata.version,
      ar: state.metadata.actionsRemaining,
      act: state.metadata.actionsTakenThisTurn,
      sf: state.metadata.startedOnFog,
      ftv: state.metadata.fixedTurnCardValue,
      lhs: state.metadata.lastHandShield,
      ci: state.metadata.combatInfo
        ? {
            aid: state.metadata.combatInfo.attackerId,
            did: state.metadata.combatInfo.defenderId,
            tf: state.metadata.combatInfo.targetFighterId,
            ac: state.metadata.combatInfo.attackerCardId,
            dc: state.metadata.combatInfo.defenderCardId,
            av: state.metadata.combatInfo.attackValue,
            bv: state.metadata.combatInfo.boostValue,
            cbc: state.metadata.combatInfo.cardBoostCardId,
            rab: state.metadata.combatInfo.revealedAttackBoost,
            rdb: state.metadata.combatInfo.revealedDefenseBoost,
            sbi: state.metadata.combatInfo.spentBoostCardIds,
            rai: state.metadata.combatInfo.replacedOwnAttackIds,
            abc: state.metadata.combatInfo.abilityBoostCardId,
            dv: state.metadata.combatInfo.defenseValue,
            pv: state.metadata.combatInfo.predictedAttackValue,
            df: state.metadata.combatInfo.defenseFaceUp,
            bn: state.metadata.combatInfo.bonusAttackName,
            bb: state.metadata.combatInfo.bonusAttackBoost,
            fu: state.metadata.combatInfo.followUpAttack,
            sa: new Date(state.metadata.combatInfo.startedAt).toISOString(),
            ta: state.metadata.combatInfo.timeoutAt
              ? new Date(state.metadata.combatInfo.timeoutAt).toISOString()
              : undefined,
          }
        : undefined,
      pc: state.metadata.passCount,
      wi: state.metadata.winnerId,
      tsp: state.metadata.turnStartPositions as Record<string, { x: number; y: number }> | undefined,
      pe: state.metadata.pendingEffects,
      gl: state.metadata.glamours,
      pb: state.metadata.pandoraBoxes,
      og: state.metadata.ongoingSchemes,
      vrd: state.metadata.vanishedReturnDraw,
      ea: state.metadata.lastExpansionAbility,
      am: state.metadata.afterLoveManeuver,
      sc: state.metadata.cauldrons,
      so: state.metadata.cauldronSpellOwner,
      sl: state.metadata.shakespeareLines,
      sn: state.metadata.shakespeareCompletions,
      sq: state.metadata.lineCompletions,
      sp: state.metadata.completedLinePlayerId,
      pm: state.metadata.pendingManeuver,
      ps: state.metadata.pendingSchemeCardId,
      phd: state.metadata.pendingHandDiscard,
      cc: state.metadata.combatEffectContinuation,
      cp: state.metadata.combatResolutionProgress,
      mt: state.metadata.maneuveredThisTurn,
      at: state.metadata.attackedThisTurn,
      atf: state.metadata.attackedFighterIdsThisTurn,
      lc: state.metadata.lostCombatThisTurn,
      wc: state.metadata.wonCombatThisTurn,
      cd: state.metadata.combatDamageThisTurn,
      hs: state.metadata.heroStances as Record<string, string> | undefined,
      fp: state.metadata.firstPlayerId,
      pte: state.metadata.pendingTurnEnd,
      lm: state.metadata.lastMovement,
      se: state.metadata.skippedEffects,
      lcr: state.metadata.lastCombat,
      le: state.metadata.lastEffect,
      rs: state.metadata.rng,
      ...(state.metadata.qaConfig ? { qa: state.metadata.qaConfig } : {}),
      ...(state.metadata.qaTrace?.length ? { qt: state.metadata.qaTrace } : {}),
    },
  };
}

export function deserializeGameState(data: SerializedGameState | any): GameState {
  if (!data.v || !data.g) {
    return data as GameState;
  }

  const hasCells = Array.isArray(data.b?.cells) && data.b.cells.length > 0;
  const fallbackBoard = hasCells ? null : createEmptyBoardState(20, 20);

  return {
    gameId: data.g,
    sequenceNumber: data.s,
    phase: data.p,
    turnCount: data.t,
    currentTurnPlayerId: data.c,
    players: data.pl.map((p: SerializedPlayer) => ({
      userId: p.uid,
      heroId: p.hid,
      health: p.hp,
      maxHealth: p.mhp,
      fighterIds: p.fid,
      isAlive: p.alv,
    })),
    fighters: data.f.map((f: SerializedFighter) => ({
      id: f.id,
      ownerId: f.oid,
      heroId: f.hid,
      name: f.n,
      type: f.ty,
      health: f.hp,
      maxHealth: f.mhp,
      position: f.pos,
      effects: f.e,
      hasSidekick: f.hs,
      sidekickIds: f.si,
      isDefeated: f.df,
      movement: f.mv,
      attackType: f.at as Fighter['attackType'],
      heroSlug: f.sl,
      ...(f.lg ? { isLarge: true } : {}),
      ...(f.sp ? { secondaryPosition: f.sp } : {}),
    })),
    decks: Object.entries(data.d).reduce(
      (acc, [userId, deck]: [string, any]) => {
        acc[userId] = {
          cards: deck.cards ?? [],
          drawPile: deck.pile ?? [],
          topCard: deck.tc,
        };
        return acc;
      },
      {} as Record<string, DeckState>,
    ),
    discardPiles: data.dp ?? {},
    handZones: Object.entries(data.h).reduce(
      (acc, [userId, hand]: [string, any]) => {
        acc[userId] = {
          cards: hand.c.map(({ v, ...card }: SerializedHandCard) => ({
            ...card,
            isVisible: v,
          })),
          maxSize: hand.ms,
        };
        return acc;
      },
      {} as Record<string, HandZone>,
    ),
    boardState: {
      doors: data.b.dr,
      fog: data.b.fg,
      tokens: data.b.tk,
      cells: hasCells ? data.b.cells : fallbackBoard.cells,
      width: data.b.w ?? 20,
      height: data.b.h ?? 20,
      ...(data.b.lf ? { layoutFrame: data.b.lf } : {}),
      ...(data.b.mc ? { mechanics: data.b.mc } : {}),
      ...(data.b.ms ? { mechanicsState: data.b.ms } : {}),
    },
    metadata: {
      lastActionAt: new Date(data.m.la),
      lastActionBy: data.m.lb,
      version: data.m.v,
      actionsRemaining: data.m.ar,
      actionsTakenThisTurn: data.m.act,
      startedOnFog: data.m.sf,
      fixedTurnCardValue: data.m.ftv,
      lastHandShield: data.m.lhs,
      combatInfo: data.m.ci
        ? {
            attackerId: data.m.ci.aid,
            defenderId: data.m.ci.did,
            targetFighterId: data.m.ci.tf,
            attackerCardId: data.m.ci.ac,
            defenderCardId: data.m.ci.dc,
            attackValue: data.m.ci.av,
            boostValue: data.m.ci.bv,
            cardBoostCardId: data.m.ci.cbc,
            revealedAttackBoost: data.m.ci.rab,
            revealedDefenseBoost: data.m.ci.rdb,
            spentBoostCardIds: data.m.ci.sbi,
            replacedOwnAttackIds: data.m.ci.rai,
            abilityBoostCardId: data.m.ci.abc,
            defenseValue: data.m.ci.dv,
            predictedAttackValue: data.m.ci.pv,
            defenseFaceUp: data.m.ci.df,
            bonusAttackName: data.m.ci.bn,
            bonusAttackBoost: data.m.ci.bb,
            followUpAttack: data.m.ci.fu,
            startedAt: new Date(data.m.ci.sa),
            timeoutAt: data.m.ci.ta ? new Date(data.m.ci.ta) : undefined,
          }
        : undefined,
      passCount: data.m.pc,
      winnerId: data.m.wi,
      turnStartPositions: data.m.tsp,
      pendingEffects: data.m.pe,
      glamours: data.m.gl,
      pandoraBoxes: data.m.pb,
      ongoingSchemes: data.m.og,
      vanishedReturnDraw: data.m.vrd,
      lastExpansionAbility: data.m.ea,
      afterLoveManeuver: data.m.am,
      cauldrons: data.m.sc,
      cauldronSpellOwner: data.m.so,
      shakespeareLines: data.m.sl,
      shakespeareCompletions: data.m.sn,
      lineCompletions: data.m.sq,
      completedLinePlayerId: data.m.sp,
      pendingManeuver: data.m.pm,
      pendingSchemeCardId: data.m.ps,
      pendingHandDiscard: data.m.phd,
      combatEffectContinuation: data.m.cc,
      combatResolutionProgress: data.m.cp,
      maneuveredThisTurn: data.m.mt,
      attackedThisTurn: data.m.at,
      attackedFighterIdsThisTurn: data.m.atf,
      lostCombatThisTurn: data.m.lc,
      wonCombatThisTurn: data.m.wc,
      combatDamageThisTurn: data.m.cd,
      heroStances: data.m.hs,
      firstPlayerId: data.m.fp,
      pendingTurnEnd: data.m.pte,
      lastMovement: data.m.lm,
      skippedEffects: data.m.se,
      lastCombat: data.m.lcr,
      lastEffect: data.m.le,
      rng: isRngState(data.m.rs) ? data.m.rs : undefined,
      ...(data.m.qa ? { qaConfig: data.m.qa } : {}),
      ...(data.m.qt ? { qaTrace: data.m.qt } : {}),
    },
  };
}

export function reviveCachedGameState(cached: GameState): GameState {
  const ci = cached.metadata?.combatInfo;
  return {
    ...cached,
    metadata: {
      ...cached.metadata,
      lastActionAt: new Date(cached.metadata.lastActionAt),
      combatInfo: ci
        ? {
            ...ci,
            startedAt: new Date(ci.startedAt),
            ...(ci.timeoutAt ? { timeoutAt: new Date(ci.timeoutAt) } : {}),
          }
        : undefined,
    },
  };
}
