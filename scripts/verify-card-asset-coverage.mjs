import fs from 'node:fs';
import path from 'node:path';
import process from 'node:process';
import {
  IMAGE_EXTENSIONS,
  ensureScrapedHeroesDir,
  parseHeroCards,
} from './lib/card-assets-parser.mjs';

const ROOT = process.cwd();
const API_DIR = path.join(ROOT, 'scraped-data', 'api', 'heroes');
const PUBLIC_DECK_DIR = path.join(ROOT, 'public', 'assets', 'decks');

const TARGET_HEROES = [
  'blackbeard',
  'chupacabra',
  'ciri',
  'deadpool',
  'donatello',
  'eredin',
  'krang',
  'leonardo',
  'loki',
  'michelangelo',
  'muhammad-ali',
  'pandora',
  'philippa',
  'raphael',
  'shredder',
  'yennefer-triss',
  'daredevil',
  'ms-marvel',
];

function hasCardAsset(heroSlug, cardSlug, localized) {
  const dir = localized
    ? path.join(PUBLIC_DECK_DIR, heroSlug, 'ru')
    : path.join(PUBLIC_DECK_DIR, heroSlug);
  const suffix = localized ? '-ru' : '';

  return IMAGE_EXTENSIONS.some((ext) => fs.existsSync(path.join(dir, `${cardSlug}${suffix}${ext}`)));
}

function main() {
  try {
    ensureScrapedHeroesDir(API_DIR, ROOT);
  } catch (err) {
    console.error(`ERROR: ${err instanceof Error ? err.message : String(err)}`);
    process.exit(2);
  }

  const failures = [];
  const summary = {};

  for (const heroSlug of TARGET_HEROES) {
    const { cards } = parseHeroCards(heroSlug, API_DIR, ROOT);
    let en = 0;
    let ru = 0;

    for (const card of cards) {
      if (hasCardAsset(heroSlug, card.id, false)) en += 1;
      else failures.push(`${heroSlug}/${card.id}: missing EN asset`);

      if (hasCardAsset(heroSlug, card.id, true)) ru += 1;
      else failures.push(`${heroSlug}/${card.id}: missing RU asset`);
    }

    summary[heroSlug] = { en, ru, total: cards.length };
  }

  console.log(JSON.stringify(summary, null, 2));

  if (failures.length) {
    console.error(`\nMissing assets (${failures.length}):`);
    for (const line of failures) console.error(`- ${line}`);
    process.exit(1);
  }

  console.log('\nAll target card assets have EN and RU variants.');
}

main();
