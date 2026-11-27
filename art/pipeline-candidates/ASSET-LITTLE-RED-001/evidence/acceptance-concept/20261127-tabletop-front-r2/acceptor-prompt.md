# Independent concept acceptance · ASSET-LITTLE-RED-001 · 1a · r2

Open art/imagegen/concept-little-red-tabletop-metal-r2-codex/design/little-red-front.png in full. Review its checks report, the source asset brief, the verification manifest and the exact editor prompt art/imagegen/concept-little-red-tabletop-metal-r2-codex/prompts/little-red-design-front-g2.txt. Compare the reference images in this order.

1. art/imagegen/concept-little-red-tabletop-metal-codex/design/little-red-front.png for figure identity, material, pose and framing.
2. art/imagegen/concept-merlin-codex/design/merlin-front.png for the project satin silver material and relief.

Previous front card: art/pipeline-candidates/ASSET-LITTLE-RED-001/evidence/acceptance-concept/20261127-tabletop-front-r1/card.json. The r2 front addresses a projected collision between the axe grip and basket grip in the earlier draft partway through the left profile. Verify the visible relative hand heights and placement in this new front. Reserve actual depth clearance and all exact side views for Tripo draft verification. Judge the front without inferring back geometry. Check the pointed hood, original right-hand axe, low left-hand basket, clear face, broad relief, and both boot soles at the disc.

Use the rubric in .agents/skills/3d-model-pipeline/references/concept-sheet.md §11, with C fixed at 1.5 for the single 1a view. Score S, Q, P in 0.5 increments. Compute round((S+C+Q+P)/8*10, 1) and use G-CHECKS as reported. A failed gate, score below 8, or dimension below 1 yields return_to_stage_1. For 8.0–8.4 use a separate Codex independent second reviewer under the user's direction to continue without Opus. Use a unique actual reviewer session ID.

- schema=unmatched.concept-acceptance/1, kind=concept, asset_id=ASSET-LITTLE-RED-001, clip=null, cycle=r2, date=2026-11-27
- previous_card=art/pipeline-candidates/ASSET-LITTLE-RED-001/evidence/acceptance-concept/20261127-tabletop-front-r1/card.json, executor_session_id=codex:01a21c5d-86ad-71c3-9d7b-43311bb6adb4
- accepted_object=[{"path": "art/imagegen/concept-little-red-tabletop-metal-r2-codex/design/little-red-front.png", "sha256": "322f8013563bee92f204c8798565442dcd3ac963a02f472e0f2dcb844ed22c7d"}]
- frames.dir=art/imagegen/concept-little-red-tabletop-metal-r2-codex/design, frames.files=["little-red-front.png", "checks-report.json"]
- reports=["art/imagegen/concept-little-red-tabletop-metal-r2-codex/design/checks-report.json", "art/imagegen/concept-little-red-tabletop-metal-r2-codex/generation-records.json", "art/imagegen/concept-little-red-tabletop-metal-r2-codex/verification.json"]
- G-CHECKS must cite art/imagegen/concept-little-red-tabletop-metal-r2-codex/design/checks-report.json.
