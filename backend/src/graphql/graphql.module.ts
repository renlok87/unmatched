import { Module } from '@nestjs/common';
import { GraphQLModule } from '@nestjs/graphql';
import { ApolloDriver, ApolloDriverConfig } from '@nestjs/apollo';
import { ConfigService } from '@nestjs/config';
import { DateTimeScalar, JSONScalar } from './scalars';
import { createComplexityLimitRule } from 'graphql-validation-complexity';
import depthLimit from 'graphql-depth-limit';

@Module({
  imports: [
    GraphQLModule.forRootAsync({
      driver: ApolloDriver,
      useFactory: (configService: ConfigService): ApolloDriverConfig => {
        const isProd =
          (configService.get<string>('nodeEnv') || process.env.NODE_ENV) === 'production';
        return {
          autoSchemaFile: true,
          sortSchema: true,
          playground: !isProd,
          csrfPrevention: isProd,
          // WebSocket Subscriptions для real-time игры
          subscriptions: {
            'graphql-ws': true,
          },
          context: (ctx: any) => {
            // graphql-ws вызывает context-фабрику с { connectionParams, extra, ... },
            // а не с legacy { connection } из subscriptions-transport-ws
            if (ctx?.connectionParams || ctx?.extra?.request) {
              const p = ctx.connectionParams || {};
              const raw = p.authorization || p.Authorization || p.token;
              const authorization =
                raw && !String(raw).startsWith('Bearer') ? `Bearer ${raw}` : raw;
              // Форма req.headers.authorization — её ждут GqlAuthGuard + passport-jwt
              return { req: { headers: { authorization } }, isSubscription: true };
            }
            // Обычный HTTP-запрос
            return { req: ctx.req, isSubscription: false };
          },
          // Validation rules для безопасности
          validationRules: [
            // Ограничение сложности запроса (защита от DOS)
            createComplexityLimitRule({
              maximumComplexity: 1000,
              variables: {},
              // Колбэк для логирования сложных запросов
              onComplete: (complexity: number) => {
                if (complexity > 500) {
                  console.warn(`High complexity query: ${complexity}`);
                }
              },
              createError: (complexity: number) => {
                return new Error(
                  `Query is too complex: ${complexity}. Maximum allowed complexity is 1000.`,
                );
              },
            }),
            // Ограничение глубины запроса (защита от глубокой вложенности)
            depthLimit(7, {
              ignore: ['_entities', '_service'], // Для Apollo Federation
            }),
          ],
          // Санитайзация ошибок в production
          formatError: formatGraphqlError,
          // Plugin для логирования запросов
          plugins: [
            {
              requestDidStart: () =>
                ({
                  didEncounterErrors: (ctx: any) => {
                    if (ctx.errors) {
                      ctx.errors.forEach((error: any) => {
                        // Санитайзируем чувствительные данные в логах
                        const sanitizedMessage = sanitizeErrorMessage(error.message);
                        console.error('GraphQL execution error:', sanitizedMessage);
                      });
                    }
                  },
                }) as any,
            },
          ],
        };
      },
      inject: [ConfigService],
    }),
  ],
  providers: [DateTimeScalar, JSONScalar],
  exports: [],
})
export class GraphqlModule {}

const CLIENT_SAFE_ERROR_CODES = new Set([
  'BAD_REQUEST',
  'BAD_USER_INPUT',
  'GRAPHQL_VALIDATION_FAILED',
  'UNAUTHENTICATED',
  'FORBIDDEN',
  'NOT_FOUND',
  'CONFLICT',
  'TOO_MANY_REQUESTS',
]);

function resolveCanonicalErrorCode(error: any): string {
  const ext = error?.extensions ?? {};
  const existingCode = typeof ext.code === 'string' ? ext.code : undefined;

  if (existingCode === 'BAD_USER_INPUT' || existingCode === 'GRAPHQL_VALIDATION_FAILED') {
    return existingCode;
  }

  const status: number | undefined =
    ext.originalError?.statusCode ??
    ext.response?.statusCode ??
    ext.status ??
    error?.status;

  switch (status) {
    case 400:
      return 'BAD_REQUEST';
    case 401:
      return 'UNAUTHENTICATED';
    case 403:
      return 'FORBIDDEN';
    case 404:
      return 'NOT_FOUND';
    case 409:
      return 'CONFLICT';
    case 429:
      return 'TOO_MANY_REQUESTS';
    default:
      break;
  }

  if (existingCode && CLIENT_SAFE_ERROR_CODES.has(existingCode)) {
    return existingCode;
  }

  const msg = String(error?.message ?? '').toLowerCase();
  if (msg.includes('throttlerexception') || msg.includes('too many requests')) {
    return 'TOO_MANY_REQUESTS';
  }
  if (msg.includes('not found') || msg.includes('не найден')) {
    return 'NOT_FOUND';
  }
  if (msg.includes('unauthorized') || msg.includes('неавториз')) {
    return 'UNAUTHENTICATED';
  }
  if (msg.includes('forbidden') || msg.includes('доступ запрещ')) {
    return 'FORBIDDEN';
  }

  return 'INTERNAL_SERVER_ERROR';
}

/**
 * Apollo formatError (the first argument is the formatted error).
 * Contract 2.2: maps NestJS HTTP exceptions to canonical extensions.code
 * (BAD_REQUEST / UNAUTHENTICATED / FORBIDDEN / NOT_FOUND / CONFLICT /
 * TOO_MANY_REQUESTS / INTERNAL_SERVER_ERROR), keeps extensions.ruleCode in
 * both dev and prod, and redacts sensitive fields from logs.
 */
export function formatGraphqlError(error: any): any {
  const code = resolveCanonicalErrorCode(error);
  const rawRuleCode: unknown =
    error?.extensions?.ruleCode ?? error?.extensions?.originalError?.ruleCode;
  const ruleCode =
    typeof rawRuleCode === 'string' && rawRuleCode.length > 0 ? rawRuleCode : undefined;
  const sanitizedMessage = sanitizeErrorMessage(String(error?.message ?? ''));

  // Логируем только санитайзированные детали
  console.error('GraphQL Error:', {
    message: sanitizedMessage,
    code,
    path: error?.path,
    ...(ruleCode ? { ruleCode } : {}),
  });

  const isProd = process.env.NODE_ENV === 'production';

  if (isProd) {
    const isClientSafe = CLIENT_SAFE_ERROR_CODES.has(code);
    if (isClientSafe) {
      return {
        message: sanitizedMessage,
        code,
        path: error?.path,
        extensions: {
          code,
          ...(ruleCode ? { ruleCode } : {}),
        },
      };
    }

    return {
      message: 'Internal server error',
      code: 'INTERNAL_SERVER_ERROR',
      extensions: {
        code: 'INTERNAL_SERVER_ERROR',
        ...(ruleCode ? { ruleCode } : {}),
      },
    };
  }

  // В development возвращаем полную информацию + канонический extensions.code
  return {
    message: error?.message,
    code,
    path: error?.path,
    locations: error?.locations,
    extensions: {
      ...(error?.extensions ?? {}),
      code,
      ...(ruleCode ? { ruleCode } : {}),
    },
  };
}

/**
 * Санитайзация сообщений об ошибках
 * Удаляет пароли, токены и коды комнат из логов
 */
export function sanitizeErrorMessage(message: string): string {
  if (!message) return message;

  return message
    .replace(/password['":\s=]*['"]?[^'"\s,}]+/gi, 'password:***')
    .replace(/refreshToken['":\s=]*['"]?[^'"\s,}]+/gi, 'refreshToken:***')
    .replace(/Bearer\s+[A-Za-z0-9\-._~+/]+=*/gi, 'Bearer ***')
    .replace(/\beyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\b/g, '[JWT_REDACTED]')
    .replace(
      /\b(room\s*code|invite\s*code|code)(['"]?\s*[:=]\s*['"]?)([A-Z0-9]{4,12})\b/gi,
      (match, label: string, _sep: string, value: string) =>
        /^[A-Z0-9]{4,12}$/.test(value) ? `${label}:***` : match,
    );
}
