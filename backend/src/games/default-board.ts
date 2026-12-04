/**
 * Default board of a new game (decision НД-1,
 * docs/game-design/decisions/2026-10-04-real-boards-only.md): Marmoreal · original map.
 *
 * All 29 official Unmatched maps with verified gameplay topology are unlocked in the
 * lobby (`REAL_BOARD_IDS`) and seeded deterministically by `prisma/seed-env-map-boards.ts`.
 * `default-board.spec.ts` and `env-maps-board-seed.spec.ts` keep this catalog in sync
 * with `backend/prisma/fixtures/boards/*.topology.json`.
 */

import type { BoardSizeInfo, TrayPreset } from './board-mechanics';

export type BoardWave = 'wave-1' | 'wave-2' | 'wave-3' | 'wave-4';

export interface BoardCatalogMeta {
  readonly id: string;
  readonly slug: string;
  readonly name: string;
  readonly nameEn: string;
  readonly nameRu: string;
  readonly set: string;
  readonly maxPlayers: 2 | 4;
  readonly wave: BoardWave;
  readonly trayPreset: TrayPreset;
  readonly boardSize: BoardSizeInfo;
  readonly mechanicsSummary: string;
  readonly isCoop: boolean;
  readonly authored: boolean;
}

const STD_SIZE: BoardSizeInfo = { widthPx: 1337, heightPx: 866, sizeClass: 'std' };
const COMPACT_SIZE: BoardSizeInfo = { widthPx: 1337, heightPx: 742, sizeClass: 'compact' };
const LG_SIZE: BoardSizeInfo = { widthPx: 1637, heightPx: 1131, sizeClass: 'lg' };

export const DEFAULT_BOARD_ID = 'c121b47f8d6eb28daccb76d05';
export const DEFAULT_BOARD_NAME = 'Marmoreal · original map';

export const SARPEDON_BOARD_ID = 'c7fa64a26c29a0835f2383e63';
export const SOHO_BOARD_ID = 'cc92745cc858c94223a24c9be';

/**
 * Canonical catalog of all 29 official Unmatched boards (2 original BoL Vol. 1 maps +
 * 27 authored maps spanning Waves 1-4, including both 1637x1131 T2-LG co-op boards).
 */
export const BOARD_CATALOG: readonly BoardCatalogMeta[] = [
  // Wave 1 (5) — 2 original + 3 authored
  {
    id: DEFAULT_BOARD_ID,
    slug: 'marmoreal',
    name: DEFAULT_BOARD_NAME,
    nameEn: 'Marmoreal',
    nameRu: 'Мармореаль',
    set: 'battle-of-legends-volume-one',
    maxPlayers: 4,
    wave: 'wave-1',
    trayPreset: 'T2',
    boardSize: STD_SIZE,
    mechanicsSummary: 'standard',
    isCoop: false,
    authored: false,
  },
  {
    id: SARPEDON_BOARD_ID,
    slug: 'sarpedon',
    name: 'Sarpedon · original map',
    nameEn: 'Sarpedon',
    nameRu: 'Сарпедон',
    set: 'battle-of-legends-volume-one',
    maxPlayers: 4,
    wave: 'wave-1',
    trayPreset: 'T2',
    boardSize: STD_SIZE,
    mechanicsSummary: 'standard',
    isCoop: false,
    authored: false,
  },
  {
    id: 'c925f5c36344a7239262d4c44',
    slug: 'baskerville-manor',
    name: 'Baskerville Manor · authored map',
    nameEn: 'Baskerville Manor',
    nameRu: 'Баскервиль-холл',
    set: 'cobble-and-fog',
    maxPlayers: 2,
    wave: 'wave-1',
    trayPreset: 'T2',
    boardSize: STD_SIZE,
    mechanicsSummary: 'secret-passages',
    isCoop: false,
    authored: true,
  },
  {
    id: 'c21e8cafc978d16d3f55accd4',
    slug: 'sherwood-forest',
    name: 'Sherwood Forest · authored map',
    nameEn: 'Sherwood Forest',
    nameRu: 'Шервудский лес',
    set: 'robin-hood-vs-bigfoot',
    maxPlayers: 2,
    wave: 'wave-1',
    trayPreset: 'T2',
    boardSize: STD_SIZE,
    mechanicsSummary: 'standard',
    isCoop: false,
    authored: true,
  },
  {
    id: SOHO_BOARD_ID,
    slug: 'soho',
    name: 'Soho · authored map',
    nameEn: 'Soho',
    nameRu: 'Сохо',
    set: 'cobble-and-fog',
    maxPlayers: 2,
    wave: 'wave-1',
    trayPreset: 'T2',
    boardSize: STD_SIZE,
    mechanicsSummary: 'secret-passages',
    isCoop: false,
    authored: true,
  },
  // Wave 2 (5)
  {
    id: 'c35694c90dad4a499f4bfa0bd',
    slug: 'azuchi-castle',
    name: 'Azuchi Castle · authored map',
    nameEn: 'Azuchi Castle',
    nameRu: 'Замок Адзути',
    set: 'suns-origin',
    maxPlayers: 2,
    wave: 'wave-2',
    trayPreset: 'T2',
    boardSize: COMPACT_SIZE,
    mechanicsSummary: 'standard',
    isCoop: false,
    authored: true,
  },
  {
    id: 'c30f1a914a8bd6df3a8f3d780',
    slug: 'venice',
    name: 'Venice · authored map',
    nameEn: 'Venice',
    nameRu: 'Венеция',
    set: 'battle-of-legends-volume-three',
    maxPlayers: 4,
    wave: 'wave-2',
    trayPreset: 'T2',
    boardSize: STD_SIZE,
    mechanicsSummary: 'standard',
    isCoop: false,
    authored: true,
  },
  {
    id: 'c4afddd6965bc7dae56265d0b',
    slug: 'globe-theatre',
    name: 'Globe Theatre · authored map',
    nameEn: 'Globe Theatre',
    nameRu: 'Театр «Глобус»',
    set: 'slings-and-arrows',
    maxPlayers: 4,
    wave: 'wave-2',
    trayPreset: 'T2',
    boardSize: STD_SIZE,
    mechanicsSummary: 'standard',
    isCoop: false,
    authored: true,
  },
  {
    id: 'c1cd2a658e5097ee3f0775de4',
    slug: 'yukon',
    name: 'Yukon · authored map',
    nameEn: 'Yukon',
    nameRu: 'Юкон',
    set: 'robin-hood-vs-bigfoot',
    maxPlayers: 2,
    wave: 'wave-2',
    trayPreset: 'T2',
    boardSize: COMPACT_SIZE,
    mechanicsSummary: 'standard',
    isCoop: false,
    authored: true,
  },
  {
    id: 'c2ed90f6e580748190b8cc8c9',
    slug: 'yukon-1900',
    name: 'Yukon 1900 · authored map',
    nameEn: 'Yukon 1900',
    nameRu: 'Юкон 1900',
    set: 'robin-hood-vs-bigfoot',
    maxPlayers: 2,
    wave: 'wave-2',
    trayPreset: 'T2',
    boardSize: COMPACT_SIZE,
    mechanicsSummary: 'standard',
    isCoop: false,
    authored: true,
  },
  // Wave 3 (17)
  {
    id: 'cc955ce4da46ae88f3039fbf2',
    slug: 'heorot',
    name: 'Heorot · authored map',
    nameEn: 'Heorot',
    nameRu: 'Хеорот',
    set: 'little-red-riding-hood-vs-beowulf',
    maxPlayers: 2,
    wave: 'wave-3',
    trayPreset: 'T2',
    boardSize: COMPACT_SIZE,
    mechanicsSummary: 'doors',
    isCoop: false,
    authored: true,
  },
  {
    id: 'c71a64d31063a846ab0b4e4a7',
    slug: 'hanging-gardens',
    name: 'Hanging Gardens · authored map',
    nameEn: 'Hanging Gardens',
    nameRu: 'Висячие сады',
    set: 'battle-of-legends-volume-two',
    maxPlayers: 4,
    wave: 'wave-3',
    trayPreset: 'T2',
    boardSize: STD_SIZE,
    mechanicsSummary: 'high-ground',
    isCoop: false,
    authored: true,
  },
  {
    id: 'cdbb1c285d98a45bf18b1ae53',
    slug: 'king-solomons-mine',
    name: "King Solomon's Mine · authored map",
    nameEn: "King Solomon's Mine",
    nameRu: 'Копи царя Соломона',
    set: 'houdini-vs-the-genie',
    maxPlayers: 2,
    wave: 'wave-3',
    trayPreset: 'T2',
    boardSize: COMPACT_SIZE,
    mechanicsSummary: 'secret-passages',
    isCoop: false,
    authored: true,
  },
  {
    id: 'c9c017740c89004fde863e5a0',
    slug: 'raptor-paddock',
    name: 'Raptor Paddock · authored map',
    nameEn: 'Raptor Paddock',
    nameRu: 'Загон велоцирапторов',
    set: 'jurassic-park-ingen-vs-raptors',
    maxPlayers: 2,
    wave: 'wave-3',
    trayPreset: 'T2',
    boardSize: COMPACT_SIZE,
    mechanicsSummary: 'one-way-paths',
    isCoop: false,
    authored: true,
  },
  {
    id: 'c08f2d63bf8cee05f2fa22fed',
    slug: 't-rex-paddock',
    name: 'T. Rex Paddock · authored map',
    nameEn: 'T. Rex Paddock',
    nameRu: 'Загон тираннозавра',
    set: 'jurassic-park-sattler-vs-trex',
    maxPlayers: 2,
    wave: 'wave-3',
    trayPreset: 'T2',
    boardSize: COMPACT_SIZE,
    mechanicsSummary: 'large-fighter',
    isCoop: false,
    authored: true,
  },
  {
    id: 'cf2494bfb947a045ba63da0fb',
    slug: 'hells-kitchen',
    name: "Hell's Kitchen · authored map",
    nameEn: "Hell's Kitchen",
    nameRu: 'Адская кухня',
    set: 'hells-kitchen',
    maxPlayers: 4,
    wave: 'wave-3',
    trayPreset: 'T2',
    boardSize: STD_SIZE,
    mechanicsSummary: 'item-tokens',
    isCoop: false,
    authored: true,
  },
  {
    id: 'c6a9f821ebd88d63ba48511b4',
    slug: 'helicarrier',
    name: 'Helicarrier · authored map',
    nameEn: 'Helicarrier',
    nameRu: 'Геликарриер',
    set: 'for-king-and-country',
    maxPlayers: 4,
    wave: 'wave-3',
    trayPreset: 'T2',
    boardSize: STD_SIZE,
    mechanicsSummary: 'item-tokens',
    isCoop: false,
    authored: true,
  },
  {
    id: 'cccb4750967948a67d0844af4',
    slug: 'navy-pier',
    name: 'Navy Pier · authored map',
    nameEn: 'Navy Pier',
    nameRu: 'Военно-морской пирс',
    set: 'teen-spirit',
    maxPlayers: 4,
    wave: 'wave-3',
    trayPreset: 'T2',
    boardSize: STD_SIZE,
    mechanicsSummary: 'item-tokens',
    isCoop: false,
    authored: true,
  },
  {
    id: 'c5f355ec51a65c6c012e8daee',
    slug: 'sanctum-sanctorum',
    name: 'Sanctum Sanctorum · authored map',
    nameEn: 'Sanctum Sanctorum',
    nameRu: 'Санктум Санкторум',
    set: 'brains-and-brawn',
    maxPlayers: 4,
    wave: 'wave-3',
    trayPreset: 'T2',
    boardSize: STD_SIZE,
    mechanicsSummary: 'item-tokens',
    isCoop: false,
    authored: true,
  },
  {
    id: 'c4e1586a7f743bbaa9b917586',
    slug: 'the-raft',
    name: 'The Raft · authored map',
    nameEn: 'The Raft',
    nameRu: 'Рафт',
    set: 'redemption-row',
    maxPlayers: 4,
    wave: 'wave-3',
    trayPreset: 'T2',
    boardSize: STD_SIZE,
    mechanicsSummary: 'item-tokens',
    isCoop: false,
    authored: true,
  },
  {
    id: 'c58b0368b09b9e53427c6b709',
    slug: 'kaer-morhen',
    name: 'Kaer Morhen · authored map',
    nameEn: 'Kaer Morhen',
    nameRu: 'Каэр Морхен',
    set: 'the-witcher-steel-silver',
    maxPlayers: 4,
    wave: 'wave-3',
    trayPreset: 'T2',
    boardSize: STD_SIZE,
    mechanicsSummary: 'one-way-paths',
    isCoop: false,
    authored: true,
  },
  {
    id: 'c917ff772c37a085a5235d04a',
    slug: 'fayrlund-forest',
    name: 'Fayrlund Forest · authored map',
    nameEn: 'Fayrlund Forest',
    nameRu: 'Лес Фэйрлунд',
    set: 'the-witcher-steel-silver',
    maxPlayers: 4,
    wave: 'wave-3',
    trayPreset: 'T2',
    boardSize: STD_SIZE,
    mechanicsSummary: 'standard',
    isCoop: false,
    authored: true,
  },
  {
    id: 'c8c3eb8fb826f1c042ce76a22',
    slug: 'streets-of-novigrad',
    name: 'Streets of Novigrad · authored map',
    nameEn: 'Streets of Novigrad',
    nameRu: 'Улицы Новиграда',
    set: 'the-witcher-realms-fall',
    maxPlayers: 4,
    wave: 'wave-3',
    trayPreset: 'T2',
    boardSize: STD_SIZE,
    mechanicsSummary: 'standard',
    isCoop: false,
    authored: true,
  },
  {
    id: 'cea338b5e92a4fa19aed7d846',
    slug: 'naglfar',
    name: 'Naglfar · authored map',
    nameEn: 'Naglfar',
    nameRu: 'Нагльфар',
    set: 'the-witcher-realms-fall',
    maxPlayers: 4,
    wave: 'wave-3',
    trayPreset: 'T2',
    boardSize: STD_SIZE,
    mechanicsSummary: 'deck-connectors',
    isCoop: false,
    authored: true,
  },
  {
    id: 'cad1925510ba0beb4756ec753',
    slug: 'sunnydale-high',
    name: 'Sunnydale High · authored map',
    nameEn: 'Sunnydale High',
    nameRu: 'Школа Саннидейла',
    set: 'buffy-the-vampire-slayer',
    maxPlayers: 4,
    wave: 'wave-3',
    trayPreset: 'T2',
    boardSize: STD_SIZE,
    mechanicsSummary: 'standard',
    isCoop: false,
    authored: true,
  },
  {
    id: 'c1926fd99bb119fadc0db4fe1',
    slug: 'the-bronze',
    name: 'The Bronze · authored map',
    nameEn: 'The Bronze',
    nameRu: 'Клуб «Бронза»',
    set: 'buffy-the-vampire-slayer',
    maxPlayers: 4,
    wave: 'wave-3',
    trayPreset: 'T2',
    boardSize: STD_SIZE,
    mechanicsSummary: 'standard',
    isCoop: false,
    authored: true,
  },
  {
    id: 'cd8d9dcf2c7165fa066ea4cc9',
    slug: 'santas-workshop',
    name: "Santa's Workshop · authored map",
    nameEn: "Santa's Workshop",
    nameRu: 'Мастерская Санты',
    set: 'battle-of-legends-volume-three',
    maxPlayers: 4,
    wave: 'wave-3',
    trayPreset: 'T2',
    boardSize: STD_SIZE,
    mechanicsSummary: 'conveyor-belt+one-way-paths',
    isCoop: false,
    authored: true,
  },
  // Wave 4 (2) — Large Co-op Tales to Amaze (1637x1131 T2-LG)
  {
    id: 'cb5918857c5d81b6533a7651a',
    slug: 'mcminnville-or',
    name: 'McMinnville OR · authored map',
    nameEn: 'McMinnville OR',
    nameRu: 'Макминнвилл, Орегон',
    set: 'adventures-tales-to-amaze',
    maxPlayers: 4,
    wave: 'wave-4',
    trayPreset: 'T2-LG',
    boardSize: LG_SIZE,
    mechanicsSummary: 'coop-alien-fields',
    isCoop: true,
    authored: true,
  },
  {
    id: 'c5456e3876d2148c836d1fc1a',
    slug: 'point-pleasant',
    name: 'Point Pleasant · authored map',
    nameEn: 'Point Pleasant',
    nameRu: 'Пойнт-Плезант',
    set: 'adventures-tales-to-amaze',
    maxPlayers: 4,
    wave: 'wave-4',
    trayPreset: 'T2-LG',
    boardSize: LG_SIZE,
    mechanicsSummary: 'coop-mothman-bridges',
    isCoop: true,
    authored: true,
  },
];

const BOARD_BY_ID = new Map<string, BoardCatalogMeta>(BOARD_CATALOG.map((b) => [b.id, b]));
const BOARD_BY_SLUG = new Map<string, BoardCatalogMeta>(BOARD_CATALOG.map((b) => [b.slug, b]));

export function getBoardCatalogMeta(slugOrId: string): BoardCatalogMeta | undefined {
  return BOARD_BY_ID.get(slugOrId) ?? BOARD_BY_SLUG.get(slugOrId);
}

/**
 * The real game maps a room may switch to (selectBoard, docs/game-design/select-screens/02-DESIGN.md §2):
 * all 29 boards with verified gameplay topology, keyed separately from imported admin entries.
 */
export const AUTHORED_BOARD_IDS: readonly string[] = BOARD_CATALOG.filter((b) => b.authored).map(
  (b) => b.id,
);

export const REAL_BOARD_IDS: readonly string[] = BOARD_CATALOG.map((b) => b.id);

export const SOHO_TEST_BOARD_ID = SOHO_BOARD_ID;

/** Soho was promoted from test-only to a released authored board; kept for caller compatibility. */
export function isSohoTestBoardEnabled(_env = process.env): boolean {
  return true;
}

export function isSohoTestBoardDisabled(_boardId: string): boolean {
  return false;
}

/** A row for one of the authored maps can predate approval of its topology. */
export function hasApprovedBoardTopology(boardId: string, features: unknown): boolean {
  return (
    !AUTHORED_BOARD_IDS.includes(boardId) ||
    (features !== null &&
      typeof features === 'object' &&
      'status' in features &&
      features.status === 'authored' &&
      'topology' in features &&
      features.topology === true)
  );
}
