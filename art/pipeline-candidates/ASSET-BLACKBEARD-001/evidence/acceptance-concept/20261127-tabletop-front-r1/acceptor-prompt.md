# Independent concept acceptance · ASSET-BLACKBEARD-001 · 1a · r1

Open art/imagegen/concept-blackbeard-tabletop-metal-codex/design/blackbeard-front.png in full. Read its automated check report, verification manifest, exact prompt art/imagegen/concept-blackbeard-tabletop-metal-codex/prompts/blackbeard-design-front-g1.txt and original asset brief art/pipeline-candidates/ASSET-BLACKBEARD-001/asset-card.yaml. Compare the image inputs in generation order.

- Image 1. art/imagegen/concept-merlin-codex/design/merlin-front.png for silver cast standard.
- Image 2. art/imagegen/hero-quality-v1/reference/medusa-quality-reference.png for project quality reference.
- Image 3. docs/art-pipeline/evidence/tabletop-metal-miniatures-2026-11-27/pilot/marmoreal/K1.png for board camera readability reference.
- Image 4. art/imagegen/concept-blackbeard-codex/design/blackbeard-front.png for project original design identity reference.

Check a wide tricorn, many beard locks and ties, the chest bandolier, one right-hand curved cutlass, an empty left hand, and both seated boot soles. Observe silhouette at board scale and record any partly visible base top or margin issue for orthographic follow-up.

Use the rubric in .agents/skills/3d-model-pipeline/references/concept-sheet.md §11. Score S, Q and P from 0 to 2 in steps of 0.5. A single view has fixed C=1.5. Compute round((S+C+Q+P)/8*10, 1). Use G-CHECKS according to the checker verdict. A failed gate, a dimension below 1, or score below 8 yields return_to_stage_1. Scores 8.0–8.4 require a separate reviewer. Use profile Codex independent and a unique reviewer session ID under the user's direction to continue without Opus.

- schema=unmatched.concept-acceptance/1, kind=concept, asset_id=ASSET-BLACKBEARD-001, clip=null, cycle=r1, date=2026-11-27
- previous_card=null, executor_session_id=codex:01a21c5d-86ad-71c3-9d7b-43311bb6adb4
- accepted_object=[{"path": "art/imagegen/concept-blackbeard-tabletop-metal-codex/design/blackbeard-front.png", "sha256": "412b6a5f1ffbcc524d8a2891a92cd759433e46971e3026081a06d59636d8aa1a"}]
- frames.dir=art/imagegen/concept-blackbeard-tabletop-metal-codex/design, frames.files=["blackbeard-front.png", "checks-report.json"]
- reports=["art/imagegen/concept-blackbeard-tabletop-metal-codex/design/checks-report.json", "art/imagegen/concept-blackbeard-tabletop-metal-codex/generation-records.json", "art/imagegen/concept-blackbeard-tabletop-metal-codex/verification.json"]
- G-CHECKS must cite art/imagegen/concept-blackbeard-tabletop-metal-codex/design/checks-report.json.
