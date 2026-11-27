# Independent 1a concept-front acceptance - ASSET-CHARLIE-001 - r1

Open art/imagegen/concept-charlie-tabletop-metal-codex/design/charlie-front.png at native size. Read art/pipeline-candidates/ASSET-CHARLIE-001/asset-card.yaml and the exact initial and correction prompts from art/imagegen/concept-charlie-tabletop-metal-codex/prompts/concept-prompts.json.
Reference images from the initial ImageGen call in order:
- art/imagegen/concept-merlin-codex/design/merlin-front.png (silver cast standard)
- art/imagegen/hero-quality-v1/reference/medusa-quality-reference.png (project sculpt QUALITY_REFERENCE, craftsmanship only)
- art/imagegen/limit-burst-20261015/heroes-wave2/charlie/design/charlie-front.png (verified original project design for identity and prop hand)

The final edit referenced only art/imagegen/concept-charlie-tabletop-metal-codex/concepts/charlie-design-front-g1.png. It did not repaint or alter the archived source.
Check original linked-figure identity and the declared prop side. deck cap, waistcoat and neckerchief as broad relief; one compact period pistol in own RIGHT hand; open empty left hand; two deck boots on base. Inspect real silhouette clearance, planted footwear, the single low round base edge, and monochrome silver.
Compare the original source and Medusa craftsmanship reference, then apply .agents/skills/3d-model-pipeline/references/concept-sheet.md section 11.
Use 0 to 2 in 0.5 increments for S, Q and P with C=1.5 for 1a. Report your actual independent session.
G-CHECKS source is art/imagegen/concept-charlie-tabletop-metal-codex/design/checks-report.json. A score from 8.0 through 8.4 requires a second independent review.
{
  "schema": "unmatched.concept-acceptance/1",
  "kind": "concept",
  "asset_id": "ASSET-CHARLIE-001",
  "clip": null,
  "cycle": "r1",
  "date": "2026-11-27",
  "previous_card": null,
  "accepted_object": [
    {
      "path": "art/imagegen/concept-charlie-tabletop-metal-codex/design/charlie-front.png",
      "sha256": "1a0a99a1dfa28b00fd36e13b953276f07f5ab621c573916fb65428a111774a7d"
    }
  ],
  "frames": {
    "dir": "art/imagegen/concept-charlie-tabletop-metal-codex/design",
    "files": [
      "charlie-front.png",
      "checks-report.json"
    ]
  },
  "reports": [
    "art/imagegen/concept-charlie-tabletop-metal-codex/design/checks-report.json",
    "art/imagegen/concept-charlie-tabletop-metal-codex/generation-records.json",
    "art/imagegen/concept-charlie-tabletop-metal-codex/verification.json"
  ],
  "executor_session_id": "codex:01a21c76-4c1f-7131-9fbb-b751024cff72"
}
