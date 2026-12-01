import { ExecutionContext, Injectable } from '@nestjs/common';
import { GUARDS_METADATA } from '@nestjs/common/constants';
import { GqlExecutionContext } from '@nestjs/graphql';
import { ThrottlerGuard } from '@nestjs/throttler';
import { GqlAuthGuard } from '../../auth/guards/gql-auth.guard';

const THROTTLER_CHECKED_KEYS = Symbol('gqlThrottlerCheckedKeys');

type GqlPathNode = {
  key?: string | number;
  prev?: GqlPathNode;
};

function resolveGqlFieldPath(info: unknown): string | null {
  let cur = (info as { path?: GqlPathNode } | undefined)?.path;
  if (!cur) return null;
  const parts: string[] = [];
  while (cur) {
    if (cur.key !== undefined) {
      parts.push(String(cur.key));
    }
    cur = cur.prev;
  }
  return parts.length > 0 ? parts.reverse().join('.') : null;
}

/** Минимальный структурный вид GQL-контекста, из которого throttler берёт req/res. */
type GqlContext = {
  req?: Record<string, unknown>;
  res?: Record<string, unknown>;
};

/** Поля Express-запроса, участвующие в вычислении трекера. */
type GqlThrottlerRequest = {
  user?: { id?: string };
  ip?: string;
  headers?: Record<string, string | undefined>;
  [THROTTLER_CHECKED_KEYS]?: Set<string>;
};

/**
 * GraphQL-aware ThrottlerGuard.
 *
 * Базовый ThrottlerGuard достаёт req/res через switchToHttp — для GraphQL
 * ExecutionContext это заглушка (req === undefined), поэтому @Throttle на
 * резолвере без этого guard'а не просто не работает, а упал бы с TypeError.
 * Здесь запрос берётся из GQL-контекста, трекер — per-user (JWT), чтобы
 * клиенты за одним NAT/localhost не блокировали друг друга.
 */
@Injectable()
export class GqlThrottlerGuard extends ThrottlerGuard {
  async canActivate(context: ExecutionContext): Promise<boolean> {
    const isGraphql = context.getType<string>() === 'graphql';
    let gqlFieldPath: string | null = null;

    if (isGraphql) {
      const gqlCtx = GqlExecutionContext.create(context);
      const info = gqlCtx.getInfo<{ operation?: { operation?: string }; path?: GqlPathNode }>();
      // GraphQL WebSocket subscriptions do not have an HTTP req/res pair.
      if (info?.operation?.operation === 'subscription') {
        return true;
      }
      const ctx = gqlCtx.getContext<GqlContext>();
      if (!ctx?.req) {
        return true;
      }
      gqlFieldPath = resolveGqlFieldPath(info);
    }

    const { req } = this.getRequestResponse(context);
    const gqlReq = req as GqlThrottlerRequest;
    const handler = context.getHandler();
    const cls = context.getClass();
    const methodGuards: unknown[] = handler
      ? Reflect.getMetadata(GUARDS_METADATA, handler) ?? []
      : [];
    const classGuards: unknown[] = cls
      ? Reflect.getMetadata(GUARDS_METADATA, cls) ?? []
      : [];
    const allGuards = [...classGuards, ...methodGuards];
    const hasLocalThrottleGuard = allGuards.includes(GqlThrottlerGuard);

    // If APP_GUARD runs before method-level @UseGuards(GqlAuthGuard, GqlThrottlerGuard),
    // defer to the post-auth method guard so throttling uses the per-user JWT tracker
    // instead of prematurely consuming an IP bucket.
    if (!gqlReq?.user?.id && hasLocalThrottleGuard && allGuards.includes(GqlAuthGuard)) {
      return true;
    }

    // Only deduplicate when the handler/class ALSO declares a local GqlThrottlerGuard
    // (alongside global APP_GUARD), and scope the key by the exact GraphQL execution
    // path (e.g. alias c1 vs c2) so GraphQL alias batching NEVER collapses distinct
    // field calls into a single throttle hit. Fail closed (no dedup) if path is absent.
    if (hasLocalThrottleGuard && gqlReq && typeof gqlReq === 'object' && (!isGraphql || gqlFieldPath !== null)) {
      const tracker = await this.getTracker(gqlReq);
      const fieldScope = isGraphql ? gqlFieldPath : 'http';
      const dedupKey = `${cls?.name ?? 'anon'}:${handler?.name ?? 'anon'}:${fieldScope}:${tracker}`;
      let checked = gqlReq[THROTTLER_CHECKED_KEYS];
      if (!checked) {
        checked = new Set<string>();
        gqlReq[THROTTLER_CHECKED_KEYS] = checked;
      }
      if (checked.has(dedupKey)) {
        return true;
      }
      checked.add(dedupKey);
    }

    return super.canActivate(context);
  }

  protected getRequestResponse(context: ExecutionContext): {
    req: Record<string, any>;
    res: Record<string, any>;
  } {
    if (context.getType<string>() === 'http') {
      const http = context.switchToHttp();
      return {
        req: http.getRequest<Record<string, any>>() ?? {},
        res: http.getResponse<Record<string, any>>() ?? {},
      };
    }
    const ctx = GqlExecutionContext.create(context).getContext<GqlContext>();
    const req = (ctx?.req as Record<string, any> | undefined) ?? (ctx as Record<string, any>) ?? {};
    const res = (ctx?.res as Record<string, any> | undefined) ?? (ctx as Record<string, any>) ?? {};
    return { req, res };
  }

  protected getTracker(req: Record<string, any>): Promise<string> {
    const gqlReq = req as GqlThrottlerRequest;
    const forwarded = gqlReq?.headers?.['x-forwarded-for'];
    const firstForwarded = typeof forwarded === 'string' ? forwarded.split(',')[0]?.trim() : undefined;
    return Promise.resolve(
      gqlReq?.user?.id ?? gqlReq?.ip ?? firstForwarded ?? 'anonymous',
    );
  }
}
