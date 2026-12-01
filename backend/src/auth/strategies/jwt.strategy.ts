import { ForbiddenException, Injectable, UnauthorizedException } from '@nestjs/common';
import { PassportStrategy } from '@nestjs/passport';
import { ExtractJwt, Strategy, StrategyOptionsWithRequest } from 'passport-jwt';
import { ConfigService } from '@nestjs/config';
import { PrismaService } from '../../database/prisma.service';
import { RedisService } from '../../redis/redis.service';

@Injectable()
export class JwtStrategy extends PassportStrategy(Strategy, 'jwt') {
  constructor(
    private prisma: PrismaService,
    private redis: RedisService,
    private configService: ConfigService,
  ) {
    const options: StrategyOptionsWithRequest = {
      jwtFromRequest: ExtractJwt.fromAuthHeaderAsBearerToken(),
      ignoreExpiration: false,
      secretOrKey: configService.get<string>('jwt.secret') || 'default-secret-key',
      passReqToCallback: true, // Передаём request для получения токена
    };
    super(options);
  }

  async validate(req: any, payload: any) {
    // Получаем токен из заголовка
    const token = ExtractJwt.fromAuthHeaderAsBearerToken()(req);

    // Проверяем blacklist (по сырому токену и по jti)
    if (token && (await this.redis.isBlacklisted(token))) {
      throw new UnauthorizedException('Token revoked');
    }
    if (payload?.jti && (await this.redis.isBlacklisted(`jti:${payload.jti}`))) {
      throw new UnauthorizedException('Token revoked');
    }

    // Проверяем мгновенную блокировку пользователя в Redis (banUser / deleteAccount)
    if (typeof this.redis.getUserBannedAt === 'function') {
      const bannedAt = await this.redis.getUserBannedAt(payload.sub);
      if (bannedAt !== null) {
        throw new ForbiddenException('Аккаунт заблокирован');
      }
    }

    // 1. Проверяем кеш (передаём сырой sub — getUserFromCache сам добавляет префикс user:)
    const cached = await this.redis.getUserFromCache(payload.sub);
    if (cached && !cached.deletedAt) {
      return cached;
    }

    // 2. Загружаем из БД
    const user = await this.prisma.user.findUnique({
      where: { id: payload.sub },
      select: {
        id: true,
        email: true,
        username: true,
        avatar: true,
        role: true,
        createdAt: true,
        emailVerified: true,
        deletedAt: true,
      },
    });

    if (!user) {
      throw new UnauthorizedException('Пользователь не найден');
    }

    if (user.deletedAt) {
      throw new ForbiddenException('Аккаунт заблокирован');
    }

    const { deletedAt: _deletedAt, ...safeUser } = user;

    // 3. Сохраняем в кеш на 5 минут
    await this.redis.cacheUser(payload.sub, safeUser, 300);

    return safeUser;
  }
}
