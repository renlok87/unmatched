import { ExecutionContext, Injectable } from '@nestjs/common';
import { AuthGuard } from '@nestjs/passport';
import { GqlExecutionContext } from '@nestjs/graphql';

/**
 * Optional JWT guard for public queries that personalize output when authenticated
 * (e.g. letting a user view their own profile/stats even when profileVisible=false).
 */
@Injectable()
export class OptionalGqlAuthGuard extends AuthGuard('jwt') {
  getRequest(context: ExecutionContext) {
    const ctx = GqlExecutionContext.create(context);
    return ctx.getContext().req;
  }

  handleRequest(_err: any, user: any) {
    return user || null;
  }
}
