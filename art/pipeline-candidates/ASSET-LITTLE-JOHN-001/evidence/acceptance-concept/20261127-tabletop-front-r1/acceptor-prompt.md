# Independent concept acceptance · ASSET-LITTLE-JOHN-001 · 1a · r1

Open art/imagegen/concept-little-john-tabletop-metal-codex/design/little-john-front.png in full. Read its automated check report, verification manifest, exact prompt art/imagegen/concept-little-john-tabletop-metal-codex/prompts/little-john-design-front-g1.txt and original asset brief art/pipeline-candidates/ASSET-LITTLE-JOHN-001/asset-card.yaml. Compare the image inputs in generation order.

- Image 1. art/imagegen/concept-merlin-codex/design/merlin-front.png for silver cast standard.
- Image 2. art/imagegen/hero-quality-v1/reference/medusa-quality-reference.png for project quality reference.
- Image 3. docs/art-pipeline/evidence/tabletop-metal-miniatures-2026-11-27/pilot/marmoreal/K1.png for board camera readability reference.
- Image 4. art/imagegen/concept-little-john-codex/design/little-john-front.png for project original design identity reference.

Check the staff is upright in own right with a clear gap from the right boot and tunic, both feet planted, hood down, rope belt and empty left hand. This is one sculpt for four Outlaws.

Use the rubric in .agents/skills/3d-model-pipeline/references/concept-sheet.md §11. Score S, Q and P from 0 to 2 in steps of 0.5. A single view has fixed C=1.5. Compute round((S+C+Q+P)/8*10, 1). Use G-CHECKS according to the checker verdict. A failed gate, a dimension below 1, or score below 8 yields return_to_stage_1. Scores 8.0–8.4 require a separate reviewer. Use profile Codex independent and a unique reviewer session ID under the user's direction to continue without Opus.

- schema=unmatched.concept-acceptance/1, kind=concept, asset_id=ASSET-LITTLE-JOHN-001, clip=null, cycle=r1, date=2026-11-27
- previous_card=null, executor_session_id=codex:01a21c5d-86ad-71c3-9d7b-43311bb6adb4
- accepted_object=[{"path": "art/imagegen/concept-little-john-tabletop-metal-codex/design/little-john-front.png", "sha256": "fb294c07bcebaf8600eb1e55e34ae0cdc7629f5e7ad389c3904fb81c032997c8"}]
- frames.dir=art/imagegen/concept-little-john-tabletop-metal-codex/design, frames.files=["little-john-front.png", "checks-report.json"]
- reports=["art/imagegen/concept-little-john-tabletop-metal-codex/design/checks-report.json", "art/imagegen/concept-little-john-tabletop-metal-codex/generation-records.json", "art/imagegen/concept-little-john-tabletop-metal-codex/verification.json"]
- G-CHECKS must cite art/imagegen/concept-little-john-tabletop-metal-codex/design/checks-report.json.
