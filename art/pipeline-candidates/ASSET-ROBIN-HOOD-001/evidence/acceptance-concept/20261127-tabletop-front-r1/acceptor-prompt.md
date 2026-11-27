# Independent concept acceptance · ASSET-ROBIN-HOOD-001 · 1a · r1

Open art/imagegen/concept-robin-hood-tabletop-metal-codex/design/robin-hood-front.png in full. Read the automated report, the generator prompt
art/imagegen/concept-robin-hood-tabletop-metal-codex/prompts/robin-hood-design-front-g1.txt, the verification report and the source design brief art/pipeline-candidates/ASSET-ROBIN-HOOD-001/asset-card.yaml.

Compare the reference images in generation order, using each for the stated purpose.

- Image 1. art/imagegen/concept-merlin-codex/design/merlin-front.png — silver cast standard.
- Image 2. art/imagegen/hero-quality-v1/reference/medusa-quality-reference.png — project quality reference.
- Image 3. docs/art-pipeline/evidence/tabletop-metal-miniatures-2026-11-27/pilot/marmoreal/K1.png — board camera readability reference.
- Image 4. art/imagegen/concept-robin-hood-codex/design/robin-hood-front.png — project original design identity reference.

The satin silver series uses a low round disc, broad bevel and medium relief. This front is the only view under
review. Record visible pedestal elevation and any silhouette overlap that may affect a 3D draft.

Check the legendary archer’s hood and clothing, one bow in his left hand on screen-right, visible quiver and grounded boots. Check whether the bow visibly separates from the forearm and how the string reads if present.

Apply the rubric in .agents/skills/3d-model-pipeline/references/concept-sheet.md §11.
Score S (silhouette), Q (sculpt quality) and P (palette and anchors) from 0 to 2 in 0.5 increments, with
direct visible evidence. Use C=1.5 for a single 1a view. Compute round((S + C + Q + P) / 8 * 10, 1).
G-CHECKS comes from the automated report. A failed gate, a dimension below 1 or a score below 8
yields return_to_stage_1. A score of 8.0–8.4 requires a fresh second review.
Use a unique visual reviewer session ID and profile Codex independent under the user's 2026-11-27 direction
to continue without Opus. Prior visual scores are outside this review.

Use the following fixed fields and the concept schema at tools/art/acceptance/asset-acceptance-2.output-concept.schema.json.

- schema=unmatched.concept-acceptance/1, kind=concept, asset_id=ASSET-ROBIN-HOOD-001, clip=null, cycle=r1, date=2026-11-27
- accepted_object=[{"path": "art/imagegen/concept-robin-hood-tabletop-metal-codex/design/robin-hood-front.png", "sha256": "02ffdf37301b1252047943b6443062a8660fd0220cb8a9c34546649f597ca2ec"}]
- frames.dir=art/imagegen/concept-robin-hood-tabletop-metal-codex/design, frames.files=["robin-hood-front.png", "checks-report.json"]
- reports=["art/imagegen/concept-robin-hood-tabletop-metal-codex/design/checks-report.json", "art/imagegen/concept-robin-hood-tabletop-metal-codex/generation-records.json", "art/imagegen/concept-robin-hood-tabletop-metal-codex/verification.json"]
- previous_card=null, executor_session_id=codex:01a21c5d-86ad-71c3-9d7b-43311bb6adb4
- G-CHECKS must cite art/imagegen/concept-robin-hood-tabletop-metal-codex/design/checks-report.json.
