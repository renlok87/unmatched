import { buildMentionIndex, buildUeLayers, ueTreeFingerprint, type MentionIndex, type OverviewHelpers } from '../overview';
import type { UeLayersSection } from '../types';
import type { J, PageBuild } from './context';

export { buildMentionIndex, ueTreeFingerprint, type MentionIndex };

export function collectCharacterUeLayers(
  overviewHelpers: OverviewHelpers,
  b: PageBuild,
  clips: J[],
  mentions: MentionIndex,
): UeLayersSection | null {
  if (b.page.kind !== 'character' || !b.page.inRegistry) return null;
  return buildUeLayers(overviewHelpers, {
    assetId: b.page.id,
    shortName: b.page.shortName,
    entriesRaw: b.entries.map((e) => e.raw),
    layers: b.page.layers,
    clips,
    mentions,
  });
}
