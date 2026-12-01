-- CreateEnum
CREATE TYPE "UserRole" AS ENUM ('USER', 'ADMIN', 'MODERATOR');

-- AlterTable
ALTER TABLE "AuthAuditLog" ADD COLUMN     "metadata" JSONB;

-- AlterTable
ALTER TABLE "Card" ADD COLUMN     "bannerName" TEXT,
ADD COLUMN     "effectAfter" TEXT,
ADD COLUMN     "effectBoost" TEXT,
ADD COLUMN     "effectDuring" TEXT,
ADD COLUMN     "effectImmediately" TEXT,
ADD COLUMN     "effectOngoing" TEXT,
ADD COLUMN     "imageUrl" TEXT,
ADD COLUMN     "imageUrlRu" TEXT;

-- AlterTable
ALTER TABLE "Game" ADD COLUMN     "code" TEXT,
ADD COLUMN     "idempotencyKey" TEXT;

-- AlterTable
ALTER TABLE "Hero" ADD COLUMN     "additionalMinis" JSONB,
ADD COLUMN     "characterCardUrl" TEXT,
ADD COLUMN     "color" TEXT,
ADD COLUMN     "hasTokens" BOOLEAN NOT NULL DEFAULT false,
ADD COLUMN     "miniModelUrl" TEXT,
ADD COLUMN     "movement" INTEGER NOT NULL DEFAULT 2,
ADD COLUMN     "sidekicks" JSONB;

-- AlterTable
ALTER TABLE "User" ADD COLUMN     "role" "UserRole" NOT NULL DEFAULT 'USER';

-- CreateTable
CREATE TABLE "GameReplay" (
    "id" TEXT NOT NULL,
    "gameId" TEXT NOT NULL,
    "data" BYTEA NOT NULL,
    "duration" INTEGER NOT NULL,
    "turnCount" INTEGER NOT NULL,
    "winnerId" TEXT,
    "isFavorite" BOOLEAN NOT NULL DEFAULT false,
    "expiresAt" TIMESTAMP(3),
    "createdAt" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT "GameReplay_pkey" PRIMARY KEY ("id")
);

-- CreateIndex
CREATE UNIQUE INDEX "GameReplay_gameId_key" ON "GameReplay"("gameId");

-- CreateIndex
CREATE INDEX "GameReplay_gameId_idx" ON "GameReplay"("gameId");

-- CreateIndex
CREATE INDEX "GameReplay_createdAt_idx" ON "GameReplay"("createdAt");

-- CreateIndex
CREATE INDEX "GameReplay_expiresAt_idx" ON "GameReplay"("expiresAt");

-- CreateIndex
CREATE UNIQUE INDEX "Game_code_key" ON "Game"("code");

-- CreateIndex
CREATE UNIQUE INDEX "Game_idempotencyKey_key" ON "Game"("idempotencyKey");

-- CreateIndex
CREATE INDEX "Game_hostId_idempotencyKey_idx" ON "Game"("hostId", "idempotencyKey");

-- CreateIndex
CREATE INDEX "User_role_idx" ON "User"("role");

-- AddForeignKey
ALTER TABLE "GameReplay" ADD CONSTRAINT "GameReplay_gameId_fkey" FOREIGN KEY ("gameId") REFERENCES "Game"("id") ON DELETE CASCADE ON UPDATE CASCADE;
