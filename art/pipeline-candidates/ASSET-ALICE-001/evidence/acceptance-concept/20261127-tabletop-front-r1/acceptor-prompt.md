# Independent concept acceptance · ASSET-ALICE-001 · 1a · r1

Open art/imagegen/concept-alice-tabletop-metal-codex/design/alice-front.png in full. Read the automated report, the generator prompt
art/imagegen/concept-alice-tabletop-metal-codex/prompts/alice-design-front-g1.txt and the verification report. Compare the two reference images
for sculpt craftsmanship and silver relief. The generator had no character image attachment.

- art/imagegen/hero-quality-v1/reference/medusa-quality-reference.png — Image 1. Sculpt craft and framing reference only.
- art/imagegen/concept-merlin-codex/design/merlin-front.png — Image 2. Satin metal finish and relief reference only.

The satin silver series uses a low round disc with a broad bevel, medium relief and clean silhouette. The board sample
docs/art-pipeline/evidence/tabletop-metal-miniatures-2026-11-27/pilot/marmoreal/K2-Merlin.png shows the lighting and sculpt relief at the intended scale. This front is the only view under review.
The generation target is a strict level, edge-on view. Record any visible amount of pedestal top and its effect on the draft.

Check the adult Victorian explorer, braided loops, raised chess panels and mirror brooch. The compact plain sword must be in her right hand, on the viewer’s left, with separation from the skirt. Check the open left hand, visible elbow gaps and both boot soles at the pedestal. Evaluate the independent Carroll-based design described in the new prompt. The older card is provenance for the game role.

Use the visual anchor and gate rubric in
.agents/skills/3d-model-pipeline/references/concept-sheet.md §11. Score S (silhouette), Q (sculpt quality) and P (palette and anchors)
from 0 to 2 in 0.5 increments, with direct visible evidence. Use C=1.5 for a single 1a view.
Compute round((S + C + Q + P) / 8 * 10, 1). G-CHECKS comes from the automated report.
A failed gate, a dimension below 1 or a score below 8 yields return_to_stage_1. If the front passes, record
projection or contact details to watch during drafting in known_issues. A score of 8.0–8.4 requires a fresh second review.
Use a unique visual reviewer session ID and profile Codex independent under the user's 2026-11-27 direction
to continue without Opus. Prior visual scores are outside this review.

Use the following fixed fields and the concept schema at tools/art/acceptance/asset-acceptance-2.output-concept.schema.json.

- schema=unmatched.concept-acceptance/1, kind=concept, asset_id=ASSET-ALICE-001, clip=null, cycle=r1, date=2026-11-27
- accepted_object=[{"path": "art/imagegen/concept-alice-tabletop-metal-codex/design/alice-front.png", "sha256": "79f46140233889b0de09fe78e524175159c0c6e829064083eed24fce697d664c"}]
- frames.dir=art/imagegen/concept-alice-tabletop-metal-codex/design, frames.files=["alice-front.png", "checks-report.json"]
- reports=["art/imagegen/concept-alice-tabletop-metal-codex/design/checks-report.json", "art/imagegen/concept-alice-tabletop-metal-codex/generation-records.json", "art/imagegen/concept-alice-tabletop-metal-codex/verification.json"]
- previous_card=null, executor_session_id=codex:01a21c5d-86ad-71c3-9d7b-43311bb6adb4
- G-CHECKS must cite art/imagegen/concept-alice-tabletop-metal-codex/design/checks-report.json.
