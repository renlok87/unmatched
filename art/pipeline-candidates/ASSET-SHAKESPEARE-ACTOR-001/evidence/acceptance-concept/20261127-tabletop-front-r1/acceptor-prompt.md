# Independent 1a concept-front acceptance - ASSET-SHAKESPEARE-ACTOR-001 - r1

Open art/imagegen/concept-actor-tabletop-metal-codex/design/actor-front.png at native size. Read art/pipeline-candidates/ASSET-SHAKESPEARE-ACTOR-001/asset-card.yaml and the exact initial and correction prompts from art/imagegen/concept-actor-tabletop-metal-codex/prompts/concept-prompts.json.
Reference images from the initial ImageGen call in order:
- art/imagegen/concept-merlin-codex/design/merlin-front.png (silver cast standard)
- art/imagegen/hero-quality-v1/reference/medusa-quality-reference.png (project sculpt QUALITY_REFERENCE, craftsmanship only)
- art/imagegen/limit-burst-20261015/helpers-wave6/actor/design-front.png (verified original project design for identity and prop hand)

The final edit referenced only art/imagegen/concept-actor-tabletop-metal-codex/concepts/actor-design-front-g1.png. It did not repaint or alter the archived source.
Check original linked-figure identity and the declared prop side. plate-like pleated ruff and soft cap; asymmetric half-mask in own LEFT hand; visible clearance between mask and thigh; broad doublet panels; both heels planted. Inspect real silhouette clearance, planted footwear, the single low round base edge, and monochrome silver.
Compare the original source and Medusa craftsmanship reference, then apply .agents/skills/3d-model-pipeline/references/concept-sheet.md section 11.
Use 0 to 2 in 0.5 increments for S, Q and P with C=1.5 for 1a. Report your actual independent session.
G-CHECKS source is art/imagegen/concept-actor-tabletop-metal-codex/design/checks-report.json. A score from 8.0 through 8.4 requires a second independent review.
{
  "schema": "unmatched.concept-acceptance/1",
  "kind": "concept",
  "asset_id": "ASSET-SHAKESPEARE-ACTOR-001",
  "clip": null,
  "cycle": "r1",
  "date": "2026-11-27",
  "previous_card": null,
  "accepted_object": [
    {
      "path": "art/imagegen/concept-actor-tabletop-metal-codex/design/actor-front.png",
      "sha256": "747b2a7b38af233ea75d9db31765f1f6756cfeb42a383887321f27544417a5b2"
    }
  ],
  "frames": {
    "dir": "art/imagegen/concept-actor-tabletop-metal-codex/design",
    "files": [
      "actor-front.png",
      "checks-report.json"
    ]
  },
  "reports": [
    "art/imagegen/concept-actor-tabletop-metal-codex/design/checks-report.json",
    "art/imagegen/concept-actor-tabletop-metal-codex/generation-records.json",
    "art/imagegen/concept-actor-tabletop-metal-codex/verification.json"
  ],
  "executor_session_id": "codex:01a21c76-4c1f-7131-9fbb-b751024cff72"
}
