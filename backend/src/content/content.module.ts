import { Module } from '@nestjs/common';
import { RedisModule } from '../redis';
import { PrismaModule } from '../database';
import { ContentDbService } from './content-db.service';
import {
  ContentResolver,
  HeroResolver,
  CardResolver,
  BoardResolver,
  BoardSpaceResolver,
} from './content.resolver';
import { CatalogResolver } from './catalog.resolver';
import { ContentMapper } from './mappers/content.mapper';

@Module({
  imports: [RedisModule, PrismaModule],
  providers: [
    ContentDbService,
    ContentMapper,
    ContentResolver,
    CatalogResolver,
    HeroResolver,
    CardResolver,
    BoardResolver,
    BoardSpaceResolver,
  ],
  exports: [ContentDbService, ContentMapper],
})
export class ContentModule {}
