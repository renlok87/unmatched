# Independent concept acceptance · ASSET-ODA-NOBUNAGA-001 · 1a · r1

Open art/imagegen/concept-oda-nobunaga-tabletop-metal-codex/design/oda-nobunaga-front.png in full. Read its automated check report, verification manifest, exact prompt art/imagegen/concept-oda-nobunaga-tabletop-metal-codex/prompts/oda-nobunaga-design-front-g1.txt and original asset brief art/pipeline-candidates/ASSET-ODA-NOBUNAGA-001/asset-card.yaml. Compare the image inputs in generation order.

- Image 1. art/imagegen/concept-merlin-codex/design/merlin-front.png for silver cast standard.
- Image 2. art/imagegen/hero-quality-v1/reference/medusa-quality-reference.png for project quality reference.
- Image 3. docs/art-pipeline/evidence/tabletop-metal-miniatures-2026-11-27/pilot/marmoreal/K1.png for board camera readability reference.
- Image 4. art/imagegen/concept-oda-nobunaga-codex/design/oda-nobunaga-front.png for project original design identity reference.

Check the complete crescent, right-hand drawn sword, empty scabbard on his own left hip, both sandals and the depth behind the free hand where the cape projects over it. Observe silhouette at board scale and record any partly visible base top or margin issue for orthographic follow-up.

Use the rubric in .agents/skills/3d-model-pipeline/references/concept-sheet.md §11. Score S, Q and P from 0 to 2 in steps of 0.5. A single view has fixed C=1.5. Compute round((S+C+Q+P)/8*10, 1). Use G-CHECKS according to the checker verdict. A failed gate, a dimension below 1, or score below 8 yields return_to_stage_1. Scores 8.0–8.4 require a separate reviewer. Use profile Codex independent and a unique reviewer session ID under the user's direction to continue without Opus.

- schema=unmatched.concept-acceptance/1, kind=concept, asset_id=ASSET-ODA-NOBUNAGA-001, clip=null, cycle=r1, date=2026-11-27
- previous_card=null, executor_session_id=codex:01a21c5d-86ad-71c3-9d7b-43311bb6adb4
- accepted_object=[{"path": "art/imagegen/concept-oda-nobunaga-tabletop-metal-codex/design/oda-nobunaga-front.png", "sha256": "752d9f5e309b43655c5b5f0c8ead7bb2182e5332512e940ada3bbe2fbe211268"}]
- frames.dir=art/imagegen/concept-oda-nobunaga-tabletop-metal-codex/design, frames.files=["oda-nobunaga-front.png", "checks-report.json"]
- reports=["art/imagegen/concept-oda-nobunaga-tabletop-metal-codex/design/checks-report.json", "art/imagegen/concept-oda-nobunaga-tabletop-metal-codex/generation-records.json", "art/imagegen/concept-oda-nobunaga-tabletop-metal-codex/verification.json"]
- G-CHECKS must cite art/imagegen/concept-oda-nobunaga-tabletop-metal-codex/design/checks-report.json.
