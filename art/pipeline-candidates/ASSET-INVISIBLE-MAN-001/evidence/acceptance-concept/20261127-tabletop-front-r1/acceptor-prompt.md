# Independent concept acceptance · ASSET-INVISIBLE-MAN-001 · 1a · r1

Open art/imagegen/concept-invisible-man-tabletop-metal-codex/design/invisible-man-front.png in full. Read its automated check report, verification manifest, exact prompt art/imagegen/concept-invisible-man-tabletop-metal-codex/prompts/invisible-man-design-front-g1.txt and original asset brief art/pipeline-candidates/ASSET-INVISIBLE-MAN-001/asset-card.yaml. Compare the image inputs in generation order.

- Image 1. art/imagegen/concept-merlin-codex/design/merlin-front.png for silver cast standard.
- Image 2. art/imagegen/hero-quality-v1/reference/medusa-quality-reference.png for project quality reference.
- Image 3. docs/art-pipeline/evidence/tabletop-metal-miniatures-2026-11-27/pilot/marmoreal/K1.png for board camera readability reference.
- Image 4. art/imagegen/concept-invisible-man-codex/design/invisible-man-front.png for project original design identity reference.

Check bandages, hat, goggles and false nose against the source, readable front neck recess and a physical support implied by the raised rear collar. Verify two empty gloves and flat soles.

Use .agents/skills/3d-model-pipeline/references/concept-sheet.md §11. Score S, Q and P from 0 to 2 in steps of 0.5. A single view has fixed C=1.5. Compute round((S+C+Q+P)/8*10, 1). Use the checker verdict for G-CHECKS. A failed gate, a dimension below 1, or a score below 8 yields return_to_stage_1. Use profile Codex independent and your own session ID under the user's direction to continue without Opus.

- schema=unmatched.concept-acceptance/1, kind=concept, asset_id=ASSET-INVISIBLE-MAN-001, clip=null, cycle=r1, date=2026-11-27
- previous_card=null, executor_session_id=codex:01a21c5d-86ad-71c3-9d7b-43311bb6adb4
- accepted_object=[{"path": "art/imagegen/concept-invisible-man-tabletop-metal-codex/design/invisible-man-front.png", "sha256": "4b1ebb0f6390b6122701f23b92efdc56694e8bbf89dab6be126ddcfb830d83dc"}]
- frames.dir=art/imagegen/concept-invisible-man-tabletop-metal-codex/design, frames.files=["invisible-man-front.png", "checks-report.json"]
- reports=["art/imagegen/concept-invisible-man-tabletop-metal-codex/design/checks-report.json", "art/imagegen/concept-invisible-man-tabletop-metal-codex/generation-records.json", "art/imagegen/concept-invisible-man-tabletop-metal-codex/verification.json"]
- G-CHECKS must cite art/imagegen/concept-invisible-man-tabletop-metal-codex/design/checks-report.json.
