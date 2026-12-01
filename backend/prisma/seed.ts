/**
 * Prisma Seed - Создание тестовых данных
 *
 * Запуск:
 * npx prisma db seed
 * или
 * npm run prisma:seed
 *
 * Тестовые аккаунты:
 * - test1@unmatched.com / password123
 * - test2@unmatched.com / password123
 */

import { PrismaClient } from '@prisma/client';
import * as bcrypt from 'bcrypt';
import * as crypto from 'crypto';
import { seedAiUser } from './seed-ai';
import {
  fixtureFiles,
  loadTopologyFixture,
  topologyBoardRow,
} from './seed-env-map-boards';

const prisma = new PrismaClient();

const DEFAULT_SEED_USER_PASSWORD = process.env.SEED_USER_PASSWORD || 'password123';

const TEST_USERS = [
  {
    email: 'test1@unmatched.com',
    username: 'TestPlayer1',
    password: DEFAULT_SEED_USER_PASSWORD,
  },
  {
    email: 'test2@unmatched.com',
    username: 'TestPlayer2',
    password: DEFAULT_SEED_USER_PASSWORD,
  },
  {
    email: 'pro@unmatched.com',
    username: 'ProGamer',
    password: DEFAULT_SEED_USER_PASSWORD,
  },
  {
    email: 'newbie@unmatched.com',
    username: 'NewPlayer',
    password: DEFAULT_SEED_USER_PASSWORD,
  },
  {
    email: 'veteran@unmatched.com',
    username: 'Veteran',
    password: DEFAULT_SEED_USER_PASSWORD,
  },
];

const HEROES = [
  {
    name: 'Ms. Marvel',
    nameEn: 'Ms. Marvel',
    nameRu: 'Мисс Марвел',
    set: 'Teen Spirit',
    health: 14,
    movement: 2,
    fighterType: 'HERO',
    ability: {
      type: 'EMBIGGEN',
      timing: 'START_OF_TURN',
      effect:
        'At the start of your turn, you may move Ms. Marvel 1 space. Ms. Marvel may attack from up to 2 spaces away (ignoring zones).',
      description:
        'At the start of your turn, you may move Ms. Marvel 1 space. Ms. Marvel may attack from up to 2 spaces away (ignoring zones).',
    },
    deckCards: [],
    properties: {
      hasSidekick: false,
      attackType: 'melee',
    },
    imageUrl: 'https://yptpnirqgfmxphjvsdjz.supabase.co/storage/v1/object/public/heroes/avatars/M61_bBineukElgyyqqSFu.webp',
    avatarUrl: 'https://yptpnirqgfmxphjvsdjz.supabase.co/storage/v1/object/public/heroes/avatars/M61_bBineukElgyyqqSFu.webp',
  },
  {
    name: 'Daredevil',
    nameEn: 'Daredevil',
    nameRu: 'Сорвиголова',
    set: 'Hell\'s Kitchen',
    health: 17,
    movement: 3,
    fighterType: 'HERO',
    ability: {
      type: 'BLIND_BOOST',
      timing: 'DURING_COMBAT',
      effect:
        'DURING COMBAT: If you have 2 or fewer cards in your hand, you may BLIND BOOST your attack or defense.',
      description:
        'DURING COMBAT: If you have 2 or fewer cards in your hand, you may BLIND BOOST your attack or defense.',
    },
    deckCards: [],
    properties: {
      hasSidekick: false,
      attackType: 'melee',
    },
    imageUrl: 'https://yptpnirqgfmxphjvsdjz.supabase.co/storage/v1/object/public/heroes/avatars/kZQUve8tqIcvmVUC-bGge.webp',
    avatarUrl: 'https://yptpnirqgfmxphjvsdjz.supabase.co/storage/v1/object/public/heroes/avatars/kZQUve8tqIcvmVUC-bGge.webp',
  },
];

const CARDS = [
  {
    name: 'Punch',
    nameEn: 'Punch',
    nameRu: 'Удар',
    cardType: 'ATTACK',
    subType: null,
    attackValue: 3,
    defenseValue: null,
    boostValue: 1,
    effects: [],
    text: 'Basic attack',
    textEn: 'Basic attack',
    textRu: 'Базовая атака',
    heroName: 'Ms. Marvel',
    count: 3,
  },
  {
    name: 'Dodge',
    nameEn: 'Dodge',
    nameRu: 'Уклонение',
    cardType: 'DEFENSE',
    subType: null,
    attackValue: null,
    defenseValue: 4,
    boostValue: 2,
    effects: [],
    text: 'Basic defense',
    textEn: 'Basic defense',
    textRu: 'Базовая защита',
    heroName: 'Ms. Marvel',
    count: 3,
  },
  {
    name: 'Embiggen',
    nameEn: 'Embiggen',
    nameRu: 'Увеличение',
    cardType: 'SCHEME',
    subType: 'Growth',
    attackValue: null,
    defenseValue: null,
    boostValue: 2,
    effects: [],
    text: 'Boost your next attack by +2',
    textEn: 'Boost your next attack by +2',
    textRu: 'Усильте следующую атаку на +2',
    heroName: 'Ms. Marvel',
    count: 2,
  },
  {
    name: 'Photon Blast',
    nameEn: 'Photon Blast',
    nameRu: 'Фотонный взрыв',
    cardType: 'ATTACK',
    subType: 'Energy',
    attackValue: 5,
    defenseValue: null,
    boostValue: 3,
    effects: [],
    text: 'Powerful energy attack',
    textEn: 'Powerful energy attack',
    textRu: 'Мощная энергетическая атака',
    heroName: 'Ms. Marvel',
    count: 2,
  },
  {
    name: 'Stretch Swing',
    nameEn: 'Stretch Swing',
    nameRu: 'Гибкий бросок',
    cardType: 'VERSATILE',
    subType: 'Movement',
    attackValue: 3,
    defenseValue: 3,
    boostValue: 2,
    effects: [],
    text: 'AFTER COMBAT: Move Ms. Marvel up to 2 spaces.',
    textEn: 'AFTER COMBAT: Move Ms. Marvel up to 2 spaces.',
    textRu: 'ПОСЛЕ БОЯ: Переместите Мисс Марвел до 2 клеток.',
    heroName: 'Ms. Marvel',
    count: 2,
  },
  {
    name: 'Billy Club Strike',
    nameEn: 'Billy Club Strike',
    nameRu: 'Удар дубинкой',
    cardType: 'ATTACK',
    subType: 'Melee',
    attackValue: 4,
    defenseValue: null,
    boostValue: 2,
    effects: [],
    text: 'Quick melee attack',
    textEn: 'Quick melee attack',
    textRu: 'Быстрая ближняя атака',
    heroName: 'Daredevil',
    count: 3,
  },
  {
    name: 'Radar Sense',
    nameEn: 'Radar Sense',
    nameRu: 'Радар-чувства',
    cardType: 'DEFENSE',
    subType: 'Special',
    attackValue: null,
    defenseValue: 5,
    boostValue: 2,
    effects: [],
    text: 'Enhanced defense',
    textEn: 'Enhanced defense',
    textRu: 'Улучшенная защита',
    heroName: 'Daredevil',
    count: 2,
  },
  {
    name: 'Acrobatics',
    nameEn: 'Acrobatics',
    nameRu: 'Акробатика',
    cardType: 'VERSATILE',
    subType: 'Movement',
    attackValue: 2,
    defenseValue: 2,
    boostValue: 3,
    effects: [],
    text: 'AFTER COMBAT: Move Daredevil up to 3 spaces.',
    textEn: 'AFTER COMBAT: Move Daredevil up to 3 spaces.',
    textRu: 'ПОСЛЕ БОЯ: Переместите Сорвиголову до 3 клеток.',
    heroName: 'Daredevil',
    count: 2,
  },
  {
    name: 'Devil\'s Due',
    nameEn: 'Devil\'s Due',
    nameRu: 'Долг дьявола',
    cardType: 'ATTACK',
    subType: 'Special',
    attackValue: 6,
    defenseValue: null,
    boostValue: 3,
    effects: [],
    text: 'Powerful attack with drawback',
    textEn: 'Powerful attack with drawback',
    textRu: 'Мощная атака с недостатком',
    heroName: 'Daredevil',
    count: 1,
  },
  {
    name: 'Daredevil Defense',
    nameEn: 'Daredevil Defense',
    nameRu: 'Защита Сорвиголовы',
    cardType: 'DEFENSE',
    subType: 'Special',
    attackValue: null,
    defenseValue: 3,
    boostValue: 1,
    effects: [],
    text: 'Basic defense',
    textEn: 'Basic defense',
    textRu: 'Базовая защита',
    heroName: 'Daredevil',
    count: 3,
  },
];

async function main() {
  if (process.env.NODE_ENV === 'production') {
    throw new Error('Refusing to run dev seed in production (NODE_ENV=production)');
  }

  console.log('🌱 Seed: Создание тестовых данных...\n');

  for (const userData of TEST_USERS) {
    try {
      const existingUser = await prisma.user.findFirst({
        where: {
          OR: [{ email: userData.email }, { username: userData.username }],
        },
      });

      if (existingUser) {
        console.log(`⏭️  Пропуск: ${userData.email} (уже существует)`);
        continue;
      }

      const hashedPassword = await bcrypt.hash(userData.password, 10);
      const emailVerifiedToken = crypto.randomBytes(32).toString('hex');

      await prisma.$transaction(async (tx) => {
        const user = await tx.user.create({
          data: {
            email: userData.email,
            username: userData.username,
            password: hashedPassword,
            emailVerified: new Date(),
            emailVerifiedToken,
          },
        });

        await tx.userSettings.create({
          data: { userId: user.id },
        });

        await tx.userStats.create({
          data: { userId: user.id },
        });

        await tx.authAuditLog.create({
          data: {
            userId: user.id,
            action: 'USER_REGISTERED',
            success: true,
          },
        });

        return user;
      });

      console.log(`✅ Создан пользователь: ${userData.email}`);
    } catch (error) {
      console.error(`❌ Ошибка при создании ${userData.email}:`, error);
    }
  }

  // Системный AI-юзер для режима VS_AI (идемпотентный upsert).
  try {
    await seedAiUser();
  } catch (error) {
    console.error('❌ Ошибка при создании AI-юзера:', error);
  }

  console.log('\n🗺️  Создание канонических досок...');
  for (const file of fixtureFiles(undefined, false)) {
    try {
      const { fixture, sha256 } = loadTopologyFixture(file);
      const row = topologyBoardRow(fixture, sha256, file);
      const { id, ...data } = row;
      await prisma.board.upsert({
        where: { id },
        create: row,
        update: data,
      });
      console.log(`✅ Доска готова: ${row.name} (${row.id})`);
    } catch (error) {
      console.error(`❌ Ошибка при создании доски из ${file}:`, error);
    }
  }

  console.log('\n🦸 Создание героев...');
  for (const heroData of HEROES) {
    try {
      const existingHero = await prisma.hero.findUnique({
        where: { name: heroData.name },
      });

      if (existingHero) {
        console.log(`⏭️  Пропуск героя: ${heroData.name} (уже существует)`);
        continue;
      }

      const hero = await prisma.hero.create({
        data: heroData,
      });

      console.log(`✅ Создан герой: ${hero.name}`);
    } catch (error) {
      console.error(`❌ Ошибка при создании героя ${heroData.name}:`, error);
    }
  }

  console.log('\n🃏 Создание карт...');
  for (const cardData of CARDS) {
    try {
      const hero = await prisma.hero.findUnique({
        where: { name: cardData.heroName },
      });

      if (!hero) {
        console.log(`⚠️  Пропуск карты ${cardData.name}: герой не найден`);
        continue;
      }

      const existingCard = await prisma.card.findFirst({
        where: {
          name: cardData.name,
          heroId: hero.id,
        },
      });

      if (existingCard) {
        console.log(`⏭️  Пропуск карты: ${cardData.name} (уже существует)`);
        continue;
      }

      const { heroName, ...cardInput } = cardData;
      const card = await prisma.card.create({
        data: {
          ...cardInput,
          heroId: hero.id,
        },
      });

      console.log(`✅ Создана карта: ${card.name} (${hero.name})`);
    } catch (error) {
      console.error(`❌ Ошибка при создании карты ${cardData.name}:`, error);
    }
  }

  console.log('\n📋 Тестовые аккаунты (пароль задан через SEED_USER_PASSWORD или dev-default):');
  TEST_USERS.forEach((u) => {
    console.log(`   - ${u.email} (${u.username})`);
  });

  console.log('\n🎮 Содержимое БД:');
  const heroCount = await prisma.hero.count();
  const cardCount = await prisma.card.count();
  const boardCount = await prisma.board.count();
  const userCount = await prisma.user.count();

  console.log(`   👥 Пользователей: ${userCount}`);
  console.log(`   🦸 Героев: ${heroCount}`);
  console.log(`   🃏 Карт: ${cardCount}`);
  console.log(`   🗺️  Досок: ${boardCount}`);
}

main()
  .catch((e) => {
    console.error('❌ Seed error:', e);
    process.exit(1);
  })
  .finally(async () => {
    await prisma.$disconnect();
  });
