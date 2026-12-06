/**
 * Русские названия и тексты карт ростера всех 36 игровых героев UE-клиента — идемпотентно.
 *
 * - Все 36 игровых героев UE-клиента: полные nameRu + textRu (без сырых SMP-эмодзи
 *   и англицизмов; у Красной Шапочки — канонические [Шкура]/[Аконит]/[Нож]/[Корзинка],
 *   при этом Card.name/nameEn/text/effect* не изменяются ради парсера корзинки).
 * - Заодно обновляет Hero.nameRu для всех 36 игровых героев в соответствии с
 *   unreal/Unmatched/Config/Cards/S08FighterNames.json и печатными RU-картами.
 *
 * Источник данных: prisma/data/roster-cards-ru.json
 * (ключ <hero-slug>:<card-slug>, slug = nameEn в kebab-case).
 *
 * Запуск (из каталога backend/):
 *   npx ts-node --transpile-only prisma/fix-roster-ru.ts
 */

import { PrismaClient } from '@prisma/client';
import * as fs from 'fs';
import * as path from 'path';

const prisma = new PrismaClient();

interface CardRu {
  key: string;
  nameRu: string;
  textRu?: string;
}

export const HERO_RU: Record<string, string> = {
  Achilles: 'Ахиллес',
  Alice: 'Алиса',
  'Ancient Leshen': 'Древний леший',
  Angel: 'Ангел',
  'Annie Christmas': 'Энни Кристмас',
  Beowulf: 'Беовульф',
  Bigfoot: 'Бигфут',
  Blackbeard: 'Чёрная Борода',
  'Bloody Mary': 'Кровавая Мэри',
  'Bruce Lee': 'Брюс Ли',
  Chupacabra: 'Чупакабра',
  'Dr. Jill Trent': 'Доктор Джилл Трент',
  Dracula: 'Дракула',
  'Golden Bat': 'Золотой Крылан',
  Hamlet: 'Гамлет',
  'Harry Houdini': 'Гарри Гудини',
  'Invisible Man': 'Человек-невидимка',
  'Jekyll & Hyde': 'Джекилл и Хайд',
  'King Arthur': 'Король Артур',
  'Little Red': 'Красная Шапочка',
  Loki: 'Локи',
  Medusa: 'Медуза',
  'Muhammad Ali': 'Мухаммед Али',
  'Nikola Tesla': 'Никола Тесла',
  'Oda Nobunaga': 'Ода Нобунага',
  Pandora: 'Пандора',
  'Robin Hood': 'Робин Гуд',
  Shakespeare: 'Уильям Шекспир',
  'Sherlock Holmes': 'Шерлок Холмс',
  Sinbad: 'Синдбад',
  'Sun Wukong': 'Сунь Укун',
  'The Genie': 'Джинн',
  'The Wayward Sisters': 'Вещие сёстры',
  Titania: 'Титания',
  'Tomoe Gozen': 'Томоэ Годзэн',
  Yennenga: 'Йенненга',
};

const slug = (s: string) =>
  s
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-|-$/g, '');

async function main() {
  const rows: CardRu[] = JSON.parse(
    fs.readFileSync(path.join(__dirname, 'data/roster-cards-ru.json'), 'utf-8'),
  );
  const byKey = new Map(rows.map((r) => [r.key, r]));
  let cards = 0;
  let heroes = 0;
  let missing = 0;
  for (const [heroName, heroRu] of Object.entries(HERO_RU)) {
    const hero = await prisma.hero.findUnique({ where: { name: heroName }, include: { cards: true } });
    if (!hero) {
      console.warn(`нет героя ${heroName}`);
      continue;
    }
    if (hero.nameRu !== heroRu) {
      await prisma.hero.update({ where: { id: hero.id }, data: { nameRu: heroRu } });
      heroes++;
    }
    for (const card of hero.cards) {
      const ru = byKey.get(`${slug(heroName)}:${slug(card.nameEn || card.name)}`);
      if (!ru) {
        console.warn(`нет перевода: ${heroName} / ${card.nameEn}`);
        missing++;
        continue;
      }
      const hasTextRu = ru.textRu !== undefined;
      const nextTextRu = hasTextRu ? ru.textRu || null : card.textRu;
      if (card.nameRu === ru.nameRu && card.textRu === nextTextRu) continue;
      await prisma.card.update({
        where: { id: card.id },
        data: hasTextRu ? { nameRu: ru.nameRu, textRu: nextTextRu } : { nameRu: ru.nameRu },
      });
      cards++;
    }
  }
  console.log(`fix-roster-ru: героев ${heroes}, карт ${cards}, без перевода ${missing}`);
  if (missing > 0) {
    process.exitCode = 1;
  }
}

if (require.main === module) {
  main()
    .catch((e) => {
      console.error(e);
      process.exitCode = 1;
    })
    .finally(() => prisma.$disconnect());
}
