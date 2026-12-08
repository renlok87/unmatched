import { CanActivate, ExecutionContext, ForbiddenException, Injectable } from '@nestjs/common';
import { isQaMenuEnabled } from '../../game-engine/models/qa-config.model';

/**
 * Strictly gates Developer / QA Match Lab GraphQL mutations & inspection queries.
 * Always rejects in production unless UNMATCHED_QA_MENU_ENABLED=1 is explicitly set.
 */
@Injectable()
export class QaEnabledGuard implements CanActivate {
  canActivate(_context: ExecutionContext): boolean {
    if (!isQaMenuEnabled()) {
      throw new ForbiddenException('QA Match Lab is disabled on this server (set UNMATCHED_QA_MENU_ENABLED=1)');
    }
    return true;
  }
}
