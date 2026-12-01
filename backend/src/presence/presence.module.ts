import { Module } from '@nestjs/common';
import { PresenceService } from './presence.service';
import { PresenceCleanupService } from './presence-cleanup.service';
import { PresenceResolver } from './presence.resolver';

@Module({
  providers: [PresenceService, PresenceCleanupService, PresenceResolver],
  exports: [PresenceService],
})
export class PresenceModule {}
