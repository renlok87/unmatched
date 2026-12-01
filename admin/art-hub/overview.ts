/**
 * Overview sections of the art hub that are not tied to a single registry
 * entry: plan status, look-dev + concepts, material library, decision logs,
 * and per-hero UE layers (/Game/PipelineCandidates/<Folder>/<Layer>).
 *
 * Thin facade over domain section builders under `./overview/`.
 */
export {
  OVERVIEW_SOURCES,
  STANDARD_UE_LAYERS,
  docView,
  heroSlug,
  latestLayerOf,
  newestDate,
  refOrText,
  type OverviewHelpers,
} from './overview/shared';
export { buildPlan } from './overview/plan';
export { buildDecisions } from './overview/decisions';
export { buildMaterials } from './overview/materials';
export { buildAcceptanceCards, buildConceptPackages } from './overview/concepts';
export { buildLookdev, readHeroLinks } from './overview/lookdev';
export { buildMentionIndex, buildUeLayers, ueTreeFingerprint, type MentionIndex } from './overview/ue-layers';
