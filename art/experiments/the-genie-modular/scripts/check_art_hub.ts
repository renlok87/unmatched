/** Check TheGenie through the same collector as the Next Level panel. */
import assert from 'node:assert/strict';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { aggregate } from '../../../../admin/art-hub/aggregate';

const repoRoot = fileURLToPath(new URL('../../../../', import.meta.url));
const snapshot = aggregate(repoRoot);
const records = snapshot.nextLevel.models.filter((model) => model.id === 'the-genie-modular');
assert.equal(records.length, 1);
const genie = records[0]!;
assert.equal(genie.role, 'hero');
assert.equal(genie.assetId, 'ASSET-THE-GENIE-001');
assert.equal(genie.fighterKey, 'TheGenie');
assert.equal(genie.heroKey, 'the-genie');
assert.equal(genie.pageId, genie.assetId);
assert.equal(genie.reviewStatus, 'approved');
assert.equal(genie.inGameWired, true);
assert.equal(genie.validated, true);
assert.equal(genie.eligibleForNextLevel, true);
assert.equal(genie.blendAudit.boneCount, 69);
assert.equal(genie.ue5Audit.socketCount, 2);
assert.deepEqual(genie.problems, []);
assert.deepEqual(snapshot.warnings.filter((s) => s.includes(genie.id)), []);
assert.deepEqual(genie.skins, ['Lamp Sovereign', 'Moonlit Vizier', 'Ember Unbound']);
assert.equal(genie.thumb?.servable, true);
assert.equal(path.posix.basename(genie.thumb!.path), '05_ue5_classic_full_hero.png');
assert.equal(genie.ue5Renders.length, 7);
assert(genie.ue5Renders.every((ref) => ref.exists && ref.servable));
if (process.argv.includes('--local')) {
  assert.equal(genie.masterBlend?.exists, true);
  assert.equal(genie.fbxCount, 26);
}
console.log('PASS Art Hub', genie.id, genie.reviewStatus, genie.skins, genie.ue5Renders.length, 'images');
