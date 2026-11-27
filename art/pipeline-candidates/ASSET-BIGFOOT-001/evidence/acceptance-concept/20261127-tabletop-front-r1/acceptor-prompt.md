# Independent concept acceptance · ASSET-BIGFOOT-001 · 1a · r1

Open art/imagegen/concept-bigfoot-tabletop-metal-codex/design/bigfoot-front.png in full. Read the automated report, the generator prompt
art/imagegen/concept-bigfoot-tabletop-metal-codex/prompts/bigfoot-design-front-g1.txt, the verification report and the source design brief art/pipeline-candidates/ASSET-BIGFOOT-001/asset-card.yaml.

Compare the reference images in generation order, using each for the stated purpose.

- Image 1. art/imagegen/concept-merlin-codex/design/merlin-front.png — silver cast standard.
- Image 2. art/imagegen/hero-quality-v1/reference/medusa-quality-reference.png — project quality reference.
- Image 3. docs/art-pipeline/evidence/tabletop-metal-miniatures-2026-11-27/pilot/marmoreal/K1.png — board camera readability reference.
- Image 4. art/imagegen/concept-bigfoot-codex/design/bigfoot-front.png — project original design identity reference.

The satin silver series uses a low round disc, broad bevel and medium relief. This front is the only view under
review. Record visible pedestal elevation and any silhouette overlap that may affect a 3D draft.

Check the broad upper body, long bent arms, empty hands, heavy bare feet and grounded stance. Look for enough broad sculpted hair relief to read from the board camera. Check that hands and arms separate from the flanks.

Apply the rubric in .agents/skills/3d-model-pipeline/references/concept-sheet.md §11.
Score S (silhouette), Q (sculpt quality) and P (palette and anchors) from 0 to 2 in 0.5 increments, with
direct visible evidence. Use C=1.5 for a single 1a view. Compute round((S + C + Q + P) / 8 * 10, 1).
G-CHECKS comes from the automated report. A failed gate, a dimension below 1 or a score below 8
yields return_to_stage_1. A score of 8.0–8.4 requires a fresh second review.
Use a unique visual reviewer session ID and profile Codex independent under the user's 2026-11-27 direction
to continue without Opus. Prior visual scores are outside this review.

Use the following fixed fields and the concept schema at tools/art/acceptance/asset-acceptance-2.output-concept.schema.json.

- schema=unmatched.concept-acceptance/1, kind=concept, asset_id=ASSET-BIGFOOT-001, clip=null, cycle=r1, date=2026-11-27
- accepted_object=[{"path": "art/imagegen/concept-bigfoot-tabletop-metal-codex/design/bigfoot-front.png", "sha256": "f35fa675be7ee2796d09991aa26339fbd9393062666741c89f76223062008c09"}]
- frames.dir=art/imagegen/concept-bigfoot-tabletop-metal-codex/design, frames.files=["bigfoot-front.png", "checks-report.json"]
- reports=["art/imagegen/concept-bigfoot-tabletop-metal-codex/design/checks-report.json", "art/imagegen/concept-bigfoot-tabletop-metal-codex/generation-records.json", "art/imagegen/concept-bigfoot-tabletop-metal-codex/verification.json"]
- previous_card=null, executor_session_id=codex:01a21c5d-86ad-71c3-9d7b-43311bb6adb4
- G-CHECKS must cite art/imagegen/concept-bigfoot-tabletop-metal-codex/design/checks-report.json.
