/**
 * Canonical hero playability tier classification (TBUG-010 / TBUG-018 Option A "Clean 36 Roster").
 *
 * The 36 UE5_READY hero names are synchronized 1-to-1 with:
 * - `unreal/Unmatched/Config/Heroes/S08HeroesV2.json` (`isHero && !gameplayVariantOf`, using `gameplayAlias ?? fighterName`)
 * - `unreal/Unmatched/Source/Unmatched/S08/S08FlowGameModeUmRoom.cpp` (`UmRmRoster`)
 */
export const HERO_PLAYABLE_TIERS = [
  'UE5_READY',
  'BACKEND_ONLY',
  'UNPLAYABLE_STUB',
] as const;

export type HeroPlayableTier = (typeof HERO_PLAYABLE_TIERS)[number];

export const UE5_READY_HERO_NAMES = [
  'Achilles',
  'Alice',
  'Ancient Leshen',
  'Angel',
  'Annie Christmas',
  'Beowulf',
  'Bigfoot',
  'Blackbeard',
  'Bloody Mary',
  'Bruce Lee',
  'Chupacabra',
  'Dr. Jill Trent',
  'Dracula',
  'Golden Bat',
  'Hamlet',
  'Harry Houdini',
  'Invisible Man',
  'Jekyll & Hyde',
  'King Arthur',
  'Little Red',
  'Loki',
  'Medusa',
  'Muhammad Ali',
  'Nikola Tesla',
  'Oda Nobunaga',
  'Pandora',
  'Robin Hood',
  'Shakespeare',
  'Sherlock Holmes',
  'Sinbad',
  'Sun Wukong',
  'The Genie',
  'The Wayward Sisters',
  'Titania',
  'Tomoe Gozen',
  'Yennenga',
] as const;

export const UE5_READY_HERO_NAME_SET: ReadonlySet<string> = new Set(UE5_READY_HERO_NAMES);

const HERO_PLAYABLE_TIER_SET: ReadonlySet<string> = new Set(HERO_PLAYABLE_TIERS);

export function isHeroPlayableTier(value: string): value is HeroPlayableTier {
  return HERO_PLAYABLE_TIER_SET.has(value);
}

/**
 * Classifies a catalog hero into one of three playability tiers:
 * - `UNPLAYABLE_STUB`: 0 cards in DB (cannot start a match)
 * - `UE5_READY`: cards present AND in the canonical 36-hero UE5 production roster
 * - `BACKEND_ONLY`: cards present, but outside the 36-hero UE5 production roster (Tier-2)
 */
export function classifyHeroTier(name: string, cardCount: number): HeroPlayableTier {
  if (cardCount <= 0) {
    return 'UNPLAYABLE_STUB';
  }
  return UE5_READY_HERO_NAME_SET.has(name) ? 'UE5_READY' : 'BACKEND_ONLY';
}
