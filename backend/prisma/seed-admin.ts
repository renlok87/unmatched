import { PrismaClient, UserRole } from '@prisma/client';
import * as bcrypt from 'bcrypt';

const prisma = new PrismaClient();

async function seedAdmin() {
  console.log('🌱 Seeding admin user...');

  const isProd = process.env.NODE_ENV === 'production';
  const rawPassword = process.env.SEED_ADMIN_PASSWORD || (isProd ? '' : 'Admin123!');
  if (!rawPassword || (isProd && rawPassword.length < 12)) {
    throw new Error('SEED_ADMIN_PASSWORD must be explicitly configured (>= 12 chars) in production');
  }

  const hashedPassword = await bcrypt.hash(rawPassword, 10);

  const admin = await prisma.user.upsert({
    where: { email: 'admin@unmached.local' },
    update: {},
    create: {
      email: 'admin@unmached.local',
      username: 'admin',
      password: hashedPassword,
      role: UserRole.ADMIN,
      emailVerified: new Date(),
    },
  });

  console.log('✅ Admin user ready:', admin.email, '/', admin.username, `(${admin.role})`);
}

async function seedModerator() {
  console.log('🌱 Seeding moderator user...');

  const isProd = process.env.NODE_ENV === 'production';
  const rawPassword = process.env.SEED_MODERATOR_PASSWORD || (isProd ? '' : 'Moderator123!');
  if (!rawPassword || (isProd && rawPassword.length < 12)) {
    throw new Error('SEED_MODERATOR_PASSWORD must be explicitly configured (>= 12 chars) in production');
  }

  const hashedPassword = await bcrypt.hash(rawPassword, 10);

  const moderator = await prisma.user.upsert({
    where: { email: 'moderator@unmached.local' },
    update: {},
    create: {
      email: 'moderator@unmached.local',
      username: 'moderator',
      password: hashedPassword,
      role: UserRole.MODERATOR,
      emailVerified: new Date(),
    },
  });

  console.log('✅ Moderator user ready:', moderator.email, '/', moderator.username, `(${moderator.role})`);
}

async function main() {
  if (process.env.NODE_ENV === 'production' && process.env.ALLOW_PROD_ADMIN_SEED !== 'true') {
    throw new Error('Refusing to run admin seed in production without ALLOW_PROD_ADMIN_SEED=true');
  }

  try {
    await seedAdmin();
    await seedModerator();
    console.log('\n🎉 Seed completed successfully!');
  } catch (error) {
    console.error('❌ Seed failed:', error);
    process.exit(1);
  } finally {
    await prisma.$disconnect();
  }
}

main();
