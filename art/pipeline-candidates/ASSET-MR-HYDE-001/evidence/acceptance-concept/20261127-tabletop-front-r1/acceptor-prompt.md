# Independent concept acceptance · ASSET-MR-HYDE-001 · 1a · r1

Open art/imagegen/concept-mr-hyde-tabletop-metal-codex/design/mr-hyde-front.png in full. Read its automated check report, verification manifest, exact prompt art/imagegen/concept-mr-hyde-tabletop-metal-codex/prompts/mr-hyde-design-front-g1.txt and original asset brief art/pipeline-candidates/ASSET-MR-HYDE-001/asset-card.yaml. Compare the image inputs in generation order.

- Image 1. art/imagegen/concept-merlin-codex/design/merlin-front.png for silver cast standard.
- Image 2. art/imagegen/hero-quality-v1/reference/medusa-quality-reference.png for project quality reference.
- Image 3. docs/art-pipeline/evidence/tabletop-metal-miniatures-2026-11-27/pilot/marmoreal/K1.png for board camera readability reference.
- Image 4. art/imagegen/concept-dr-jekyll-codex/design/dr-jekyll-front.png for project original Dr. Jekyll form for family resemblance only.

Check a distinct Hyde silhouette with hunched back, broad torn coat, heavier brow, wild hair and two large empty fists that clear the torso. Compare Image 4 only for family likeness and shared garment vocabulary.

Use .agents/skills/3d-model-pipeline/references/concept-sheet.md §11. Score S, Q and P from 0 to 2 in steps of 0.5. A single view has fixed C=1.5. Compute round((S+C+Q+P)/8*10, 1). Use the checker verdict for G-CHECKS. A failed gate, a dimension below 1, or a score below 8 yields return_to_stage_1. Use profile Codex independent and your own session ID under the user's direction to continue without Opus.

- schema=unmatched.concept-acceptance/1, kind=concept, asset_id=ASSET-MR-HYDE-001, clip=null, cycle=r1, date=2026-11-27
- previous_card=null, executor_session_id=codex:01a21c5d-86ad-71c3-9d7b-43311bb6adb4
- accepted_object=[{"path": "art/imagegen/concept-mr-hyde-tabletop-metal-codex/design/mr-hyde-front.png", "sha256": "ed1c7c1f6243cc6d7c586a14ec5d9ae1864f707e1e1d37bad2af206e0d0a9779"}]
- frames.dir=art/imagegen/concept-mr-hyde-tabletop-metal-codex/design, frames.files=["mr-hyde-front.png", "checks-report.json"]
- reports=["art/imagegen/concept-mr-hyde-tabletop-metal-codex/design/checks-report.json", "art/imagegen/concept-mr-hyde-tabletop-metal-codex/generation-records.json", "art/imagegen/concept-mr-hyde-tabletop-metal-codex/verification.json"]
- G-CHECKS must cite art/imagegen/concept-mr-hyde-tabletop-metal-codex/design/checks-report.json.
