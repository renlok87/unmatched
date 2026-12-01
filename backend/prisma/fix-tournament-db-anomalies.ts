/**
 * Идемпотентный скрипт исправления аномалий БД по результатам турнира Unmatched
 * (TBUG-011, TBUG-012, TBUG-013, TBUG-014).
 *
 * Что делает (повторный запуск даёт 0 изменений):
 * 1. TBUG-012 (Ms. Marvel, Krang):
 *    - Ms. Marvel: properties.hasSidekick = false, sidekickCount = 0, sidekicks = []
 *    - Krang:      properties.hasSidekick = false, sidekickCount = 0, sidekicks = []
 *                  (удаляет невалидную заглушку {"name":"Unknown","health":0,"movement":0})
 * 2. TBUG-013 (23 соло-героя со stale sidekicks JSON):
 *    - Для всех героев с properties.hasSidekick === false очищает sidekicks = []
 *      и выставляет properties.sidekickCount = 0.
 * 3. TBUG-014 (81 строковый health/movement в Hero.sidekicks):
 *    - Преобразует все строковые health/movement/count/quantity в Hero.sidekicks
 *      в строгие положительные целые JSON-числа и отбрасывает заглушки "Unknown".
 * 4. TBUG-011 (Black Widow starting mission metadata + Elektra canonical 20 check):
 *    - Помечает Black Widow «The Moscow Protocol» как subType = 'STARTING_MISSION'
 *      (карта стартовой миссии вне 30-карточной колоды добора; сама строка в БД сохраняется).
 *    - Проверяет канонический размер колоды Elektra = 20 (Hell's Kitchen, 10×2, не меняет).
 *
 * Запуск (из backend/):
 *   npx ts-node --transpile-only prisma/fix-tournament-db-anomalies.ts
 * Dry-run:
 *   npx ts-node --transpile-only prisma/fix-tournament-db-anomalies.ts --dry-run
 */

import { Prisma, PrismaClient } from '@prisma/client';

export interface RawSidekickRecord {
  name?: unknown;
  health?: unknown;
  movement?: unknown;
  count?: unknown;
  quantity?: unknown;
  attackType?: unknown;
  avatarUrl?: unknown;
  [key: string]: unknown;
}

export interface NormalizedSidekick {
  name: string;
  health: number;
  movement: number;
  attackType: string;
  avatarUrl: string | null;
  count?: number;
  quantity?: number;
  [key: string]: unknown;
}

const SOLO_METADATA_OVERRIDES = new Set(['Ms. Marvel', 'Krang']);

export function toPositiveInt(raw: unknown): number | null {
  if (typeof raw === 'number') {
    return Number.isInteger(raw) && raw > 0 ? raw : null;
  }
  if (typeof raw === 'string') {
    const trimmed = raw.trim();
    if (/^\d+$/.test(trimmed)) {
      const parsed = Number(trimmed);
      return Number.isInteger(parsed) && parsed > 0 ? parsed : null;
    }
  }
  return null;
}

function asObject(value: unknown): Record<string, unknown> {
  if (value && typeof value === 'object' && !Array.isArray(value)) {
    return { ...(value as Record<string, unknown>) };
  }
  return {};
}

function parseSidekicksArray(raw: unknown): unknown[] | null {
  if (raw === null || raw === undefined) return null;
  if (Array.isArray(raw)) return raw;
  if (typeof raw === 'string') {
    try {
      const parsed = JSON.parse(raw);
      return Array.isArray(parsed) ? parsed : null;
    } catch {
      return null;
    }
  }
  return null;
}

export function normalizeSidekickEntry(raw: unknown): NormalizedSidekick | null {
  if (!raw || typeof raw !== 'object' || Array.isArray(raw)) return null;
  const entry = raw as RawSidekickRecord;
  const name = typeof entry.name === 'string' ? entry.name.trim() : '';
  if (!name || name.toLowerCase() === 'unknown') return null;

  const health = toPositiveInt(entry.health);
  const movement = toPositiveInt(entry.movement);
  if (health === null || movement === null) return null;

  const { count: rawCount, quantity: rawQuantity, ...rest } = entry;

  const normalized: NormalizedSidekick = {
    ...rest,
    name,
    health,
    movement,
    attackType:
      typeof entry.attackType === 'string' && entry.attackType.trim()
        ? entry.attackType.trim()
        : 'melee',
    avatarUrl:
      typeof entry.avatarUrl === 'string' && entry.avatarUrl.trim() ? entry.avatarUrl : null,
  };

  if (rawCount !== undefined) {
    const count = toPositiveInt(rawCount);
    if (count !== null) normalized.count = count;
  }
  if (rawQuantity !== undefined) {
    const quantity = toPositiveInt(rawQuantity);
    if (quantity !== null) normalized.quantity = quantity;
  }

  return normalized;
}

export interface HeroPatch {
  properties?: Record<string, unknown>;
  sidekicks?: NormalizedSidekick[];
  reasons: string[];
}

/**
 * Чистая функция расчёта идемпотентного патча для одной строки Hero.
 * Возвращает null, если строка уже полностью чиста.
 */
export function computeHeroAnomalyPatch(hero: {
  name: string;
  properties: unknown;
  sidekicks: unknown;
}): HeroPatch | null {
  const originalProps = asObject(hero.properties);
  const nextProps: Record<string, unknown> = { ...originalProps };
  const reasons: string[] = [];

  // 1. Явные правки метаданных TBUG-012 (Ms. Marvel, Krang)
  if (SOLO_METADATA_OVERRIDES.has(hero.name)) {
    if (nextProps.hasSidekick !== false) {
      nextProps.hasSidekick = false;
      reasons.push('TBUG-012:hasSidekick=false');
    }
    if (nextProps.sidekickCount !== 0) {
      nextProps.sidekickCount = 0;
      reasons.push('TBUG-012:sidekickCount=0');
    }
  }

  const hasSidekick = nextProps.hasSidekick;
  const parsedSidekicks = parseSidekicksArray(hero.sidekicks);
  let nextSidekicks: NormalizedSidekick[] | undefined;

  // 2. TBUG-013: соло-герои (hasSidekick === false) не должны хранить sidekicks
  if (hasSidekick === false) {
    if (nextProps.sidekickCount !== undefined && nextProps.sidekickCount !== 0) {
      nextProps.sidekickCount = 0;
      reasons.push('TBUG-013:sidekickCount=0');
    }
    if (SOLO_METADATA_OVERRIDES.has(hero.name) && nextProps.sidekickCount !== 0) {
      nextProps.sidekickCount = 0;
    }
    const alreadyEmptyArray = Array.isArray(hero.sidekicks) && hero.sidekicks.length === 0;
    const isNullAndNotOverride =
      hero.sidekicks === null && !SOLO_METADATA_OVERRIDES.has(hero.name);
    if (!alreadyEmptyArray && !isNullAndNotOverride) {
      nextSidekicks = [];
      reasons.push('TBUG-013:clear-solo-sidekicks');
    }
  } else if (parsedSidekicks !== null) {
    // 3. TBUG-014: строковые health/movement → строгие целые числа; удалить Unknown/<=0
    const normalized = parsedSidekicks
      .map(normalizeSidekickEntry)
      .filter((entry): entry is NormalizedSidekick => entry !== null);

    const changed =
      typeof hero.sidekicks === 'string' ||
      JSON.stringify(parsedSidekicks) !== JSON.stringify(normalized);
    if (changed) {
      nextSidekicks = normalized;
      reasons.push('TBUG-014:normalize-sidekicks-numerics');
    }
  }

  const propsChanged = JSON.stringify(originalProps) !== JSON.stringify(nextProps);
  if (!propsChanged && nextSidekicks === undefined) {
    return null;
  }

  return {
    ...(propsChanged ? { properties: nextProps } : {}),
    ...(nextSidekicks !== undefined ? { sidekicks: nextSidekicks } : {}),
    reasons,
  };
}

export interface AnomalyAuditSummary {
  totalHeroes: number;
  stringHealthCount: number;
  stringMovementCount: number;
  staleSoloSidekickHeroes: number;
  unknownOrInvalidSidekickEntries: number;
  msMarvelClean: boolean;
  krangClean: boolean;
  elektraCopies: number;
  blackWidowStartingMissionTagged: boolean;
}

export async function auditDbAnomalies(prisma: PrismaClient): Promise<AnomalyAuditSummary> {
  const heroes = await prisma.hero.findMany({
    include: { cards: { select: { name: true, count: true, subType: true } } },
    orderBy: { name: 'asc' },
  });

  let stringHealthCount = 0;
  let stringMovementCount = 0;
  let staleSoloSidekickHeroes = 0;
  let unknownOrInvalidSidekickEntries = 0;
  let msMarvelClean = false;
  let krangClean = false;
  let elektraCopies = 0;
  let blackWidowStartingMissionTagged = false;

  for (const hero of heroes) {
    const props = asObject(hero.properties);
    const sks = parseSidekicksArray(hero.sidekicks);

    if (props.hasSidekick === false && Array.isArray(sks) && sks.length > 0) {
      staleSoloSidekickHeroes++;
    }

    if (Array.isArray(sks)) {
      for (const raw of sks) {
        const sk = raw as RawSidekickRecord;
        if (typeof sk?.health === 'string') stringHealthCount++;
        if (typeof sk?.movement === 'string') stringMovementCount++;
        const name = typeof sk?.name === 'string' ? sk.name.trim() : '';
        if (
          !name ||
          name.toLowerCase() === 'unknown' ||
          typeof sk?.health !== 'number' ||
          !Number.isInteger(sk.health) ||
          sk.health <= 0 ||
          typeof sk?.movement !== 'number' ||
          !Number.isInteger(sk.movement) ||
          sk.movement <= 0
        ) {
          unknownOrInvalidSidekickEntries++;
        }
      }
    }

    if (hero.name === 'Ms. Marvel') {
      msMarvelClean =
        props.hasSidekick === false &&
        props.sidekickCount === 0 &&
        Array.isArray(hero.sidekicks) &&
        hero.sidekicks.length === 0;
    }
    if (hero.name === 'Krang') {
      krangClean =
        props.hasSidekick === false &&
        props.sidekickCount === 0 &&
        Array.isArray(hero.sidekicks) &&
        hero.sidekicks.length === 0;
    }
    if (hero.name === 'Elektra') {
      elektraCopies = hero.cards.reduce((sum, card) => sum + card.count, 0);
    }
    if (hero.name === 'Black Widow') {
      const moscow = hero.cards.find(
        (card) => card.name.trim().toLowerCase() === 'the moscow protocol',
      );
      blackWidowStartingMissionTagged = moscow?.subType === 'STARTING_MISSION';
    }
  }

  return {
    totalHeroes: heroes.length,
    stringHealthCount,
    stringMovementCount,
    staleSoloSidekickHeroes,
    unknownOrInvalidSidekickEntries,
    msMarvelClean,
    krangClean,
    elektraCopies,
    blackWidowStartingMissionTagged,
  };
}

export async function runFixTournamentDbAnomalies(
  prisma: PrismaClient,
  options: { dryRun?: boolean } = {},
): Promise<{ heroesUpdated: number; cardsUpdated: number; postAudit: AnomalyAuditSummary }> {
  const dryRun = Boolean(options.dryRun);
  const heroes = await prisma.hero.findMany({ orderBy: { name: 'asc' } });

  let heroesUpdated = 0;
  let cardsUpdated = 0;

  for (const hero of heroes) {
    const patch = computeHeroAnomalyPatch(hero);
    if (!patch) continue;

    heroesUpdated++;
    const tag = dryRun ? '[dry-run]' : '✅';
    console.log(`   ${tag} ${hero.name}: ${patch.reasons.join(', ')}`);

    if (!dryRun) {
      await prisma.hero.update({
        where: { id: hero.id },
        data: {
          ...(patch.properties !== undefined
            ? { properties: patch.properties as Prisma.InputJsonValue }
            : {}),
          ...(patch.sidekicks !== undefined
            ? { sidekicks: patch.sidekicks as Prisma.InputJsonValue }
            : {}),
        },
      });
    }
  }

  // TBUG-011: пометить стартовую миссию Black Widow («The Moscow Protocol»)
  const blackWidow = await prisma.hero.findUnique({ where: { name: 'Black Widow' } });
  if (blackWidow) {
    const moscowCards = await prisma.card.findMany({
      where: { heroId: blackWidow.id, name: 'The Moscow Protocol' },
      select: { id: true, subType: true },
    });
    for (const card of moscowCards) {
      if (card.subType !== 'STARTING_MISSION') {
        cardsUpdated++;
        const tag = dryRun ? '[dry-run]' : '✅';
        console.log(`   ${tag} Black Widow / The Moscow Protocol: subType → STARTING_MISSION`);
        if (!dryRun) {
          await prisma.card.update({
            where: { id: card.id },
            data: { subType: 'STARTING_MISSION' },
          });
        }
      }
    }
  }

  const postAudit = await auditDbAnomalies(prisma);
  return { heroesUpdated, cardsUpdated, postAudit };
}

async function main() {
  const dryRun = process.argv.includes('--dry-run') || process.env.FIX_DRY_RUN === '1';
  const prisma = new PrismaClient();

  try {
    console.log(
      `🔧 Исправление аномалий БД турнира (TBUG-011..014)${dryRun ? ' [DRY-RUN]' : ''}...\n`,
    );

    const result = await runFixTournamentDbAnomalies(prisma, { dryRun });

    console.log(
      `\n📊 Обновлено героев: ${result.heroesUpdated}, обновлено карт: ${result.cardsUpdated}`,
    );
    console.log('📋 Пост-проверка БД:', JSON.stringify(result.postAudit, null, 2));

    if (!dryRun) {
      const a = result.postAudit;
      if (
        a.stringHealthCount !== 0 ||
        a.stringMovementCount !== 0 ||
        a.staleSoloSidekickHeroes !== 0 ||
        a.unknownOrInvalidSidekickEntries !== 0 ||
        !a.msMarvelClean ||
        !a.krangClean ||
        a.elektraCopies !== 20 ||
        !a.blackWidowStartingMissionTagged
      ) {
        console.error('❌ Пост-проверка БД не прошла!');
        process.exitCode = 1;
      } else {
        console.log('✅ Все инварианты пост-проверки БД пройдены!');
      }
    }
  } finally {
    await prisma.$disconnect();
  }
}

if (require.main === module) {
  main().catch((err) => {
    console.error('❌ Ошибка:', err);
    process.exit(1);
  });
}
