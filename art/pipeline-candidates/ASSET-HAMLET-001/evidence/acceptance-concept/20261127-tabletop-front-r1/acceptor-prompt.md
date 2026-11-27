# Independent concept acceptance · ASSET-HAMLET-001 · 1a · r1

Open art/imagegen/concept-hamlet-tabletop-metal-codex/design/hamlet-front.png in full. Read its automated checks report, verification manifest, exact prompt art/imagegen/concept-hamlet-tabletop-metal-codex/prompts/hamlet-design-front-g1.txt and original asset brief art/pipeline-candidates/ASSET-HAMLET-001/asset-card.yaml. Compare the image inputs in generation order.

- Image 1. art/imagegen/concept-merlin-codex/design/merlin-front.png for silver cast standard.
- Image 2. art/imagegen/hero-quality-v1/reference/medusa-quality-reference.png for project quality reference.
- Image 3. docs/art-pipeline/evidence/tabletop-metal-miniatures-2026-11-27/pilot/marmoreal/K1.png for board camera readability reference.
- Image 4. art/imagegen/concept-hamlet-codex/design/hamlet-front.png for project original design identity reference.

Confirm the low rapier in his own right hand, shoulder-height skull in his own left, visible finger contacts, both boots, pleated ruff and asymmetric cloak. Inspect separation of the blade and skull from the rest of the figure.

Use .agents/skills/3d-model-pipeline/references/concept-sheet.md §11. Score S, Q and P from 0 to 2 in steps of 0.5. A single view has fixed C=1.5. Compute round((S+C+Q+P)/8*10, 1). Use the checker verdict for G-CHECKS. A failed gate, a dimension below 1, or a score below 8 yields return_to_stage_1. Use profile Codex independent and your distinct session ID under the user's instruction to continue without Opus.

- schema=unmatched.concept-acceptance/1, kind=concept, asset_id=ASSET-HAMLET-001, clip=null, cycle=r1, date=2026-11-27
- previous_card=null, executor_session_id=codex:01a21c5d-86ad-71c3-9d7b-43311bb6adb4
- accepted_object=[{"path": "art/imagegen/concept-hamlet-tabletop-metal-codex/design/hamlet-front.png", "sha256": "c1941562c1d92d455ca2f26034d15c7c297adf7d44fb6ac9555935341c5ad69b"}]
- frames.dir=art/imagegen/concept-hamlet-tabletop-metal-codex/design, frames.files=["hamlet-front.png", "checks-report.json"]
- reports=["art/imagegen/concept-hamlet-tabletop-metal-codex/design/checks-report.json", "art/imagegen/concept-hamlet-tabletop-metal-codex/generation-records.json", "art/imagegen/concept-hamlet-tabletop-metal-codex/verification.json"]
- G-CHECKS must cite art/imagegen/concept-hamlet-tabletop-metal-codex/design/checks-report.json.
