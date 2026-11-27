# Independent concept acceptance · ASSET-HUNTSMAN-001 · 1a · r1

Open art/imagegen/concept-huntsman-tabletop-metal-codex/design/huntsman-front.png in full. Read the automated check report, the generator prompt
art/imagegen/concept-huntsman-tabletop-metal-codex/prompts/huntsman-design-front-g1.txt, the verification report and the original project brief
art/pipeline-candidates/ASSET-HUNTSMAN-001/asset-card.yaml. Compare the three reference images in order.

- art/imagegen/hero-quality-v1/reference/medusa-quality-reference.png — Image 1. Sculpt craft and framing reference only.
- art/imagegen/concept-merlin-codex/design/merlin-front.png — Image 2. Satin metal finish and relief reference only.
- art/imagegen/concept-huntsman-codex/design/huntsman-front.png — Image 3. Earlier project-generated silhouette and prop placement.

The satin silver series uses a low round disc with a broad bevel, medium relief and clean silhouette. The board sample
docs/art-pipeline/evidence/tabletop-metal-miniatures-2026-11-27/pilot/marmoreal/K2-Merlin.png shows the lighting and sculpt relief at the intended scale. This front is the only view under review.
The generation target is a strict level, edge-on view. Record any visible amount of pedestal top and its effect on the draft.
The historical colored front supplies figure identity and anchors. The pilot Merlin front supplies metal finish and relief.

Check the fur-edged cap, short beard, winter coat, fur cuffs and both boots. The axe must be in his right hand on the viewer’s left, and the curved hunting horn at his left hip on the viewer’s right. Check both soles and axe butt at the pedestal, the shoulders and clear air gap around the axe silhouette.

Use the visual anchor and gate rubric in
.agents/skills/3d-model-pipeline/references/concept-sheet.md §11. Score S (silhouette), Q (sculpt quality) and P (palette and anchors)
from 0 to 2 in 0.5 increments, with direct visible evidence. Use C=1.5 for a single 1a view.
Compute round((S + C + Q + P) / 8 * 10, 1). G-CHECKS comes from the generated report.
A failed gate, a dimension below 1 or a score below 8 yields return_to_stage_1. If the front passes, record
projection or contact details to watch during drafting in known_issues. A score of 8.0–8.4 requires a fresh second review.
Use a unique visual reviewer session ID and profile Codex independent under the user's 2026-11-27 direction
to continue without Opus. Prior visual scores are outside this review.

Use the following fixed fields and the concept schema at tools/art/acceptance/asset-acceptance-2.output-concept.schema.json.

- schema=unmatched.concept-acceptance/1, kind=concept, asset_id=ASSET-HUNTSMAN-001, clip=null, cycle=r1, date=2026-11-27
- accepted_object=[{"path": "art/imagegen/concept-huntsman-tabletop-metal-codex/design/huntsman-front.png", "sha256": "cfdb85e89161c6660965e1ac94bba1a223f456436daa2f12a08b5a216fe27e33"}]
- frames.dir=art/imagegen/concept-huntsman-tabletop-metal-codex/design, frames.files=["huntsman-front.png", "checks-report.json"]
- reports=["art/imagegen/concept-huntsman-tabletop-metal-codex/design/checks-report.json", "art/imagegen/concept-huntsman-tabletop-metal-codex/generation-records.json", "art/imagegen/concept-huntsman-tabletop-metal-codex/verification.json"]
- previous_card=null, executor_session_id=codex:01a21c5d-86ad-71c3-9d7b-43311bb6adb4
- G-CHECKS must cite art/imagegen/concept-huntsman-tabletop-metal-codex/design/checks-report.json.
