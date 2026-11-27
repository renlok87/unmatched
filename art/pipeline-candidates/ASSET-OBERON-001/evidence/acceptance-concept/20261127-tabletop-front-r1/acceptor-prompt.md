# Independent 1a concept-front acceptance - ASSET-OBERON-001 - r1

Open art/imagegen/concept-oberon-tabletop-metal-codex/design/oberon-front.png at native size. Read art/pipeline-candidates/ASSET-OBERON-001/asset-card.yaml and the exact initial and correction prompts from art/imagegen/concept-oberon-tabletop-metal-codex/prompts/concept-prompts.json.
Reference images from the initial ImageGen call in order:
- art/imagegen/concept-merlin-codex/design/merlin-front.png (silver cast standard)
- art/imagegen/hero-quality-v1/reference/medusa-quality-reference.png (project sculpt QUALITY_REFERENCE, craftsmanship only)
- art/imagegen/limit-burst-20261015/helpers-wave6/oberon/design-front.png (verified original project design for identity and prop hand)

The final edit referenced only art/imagegen/concept-oberon-tabletop-metal-codex/concepts/oberon-design-front-g1.png. It did not repaint or alter the archived source.
Check original linked-figure identity and the declared prop side. branch coronet and pointed ears; segmented coat tails and low leaf relief; robust single staff in own RIGHT hand; both boot soles on base. Inspect real silhouette clearance, planted footwear, the single low round base edge, and monochrome silver.
Compare the original source and Medusa craftsmanship reference, then apply .agents/skills/3d-model-pipeline/references/concept-sheet.md section 11.
Use 0 to 2 in 0.5 increments for S, Q and P with C=1.5 for 1a. Report your actual independent session.
G-CHECKS source is art/imagegen/concept-oberon-tabletop-metal-codex/design/checks-report.json. A score from 8.0 through 8.4 requires a second independent review.
{
  "schema": "unmatched.concept-acceptance/1",
  "kind": "concept",
  "asset_id": "ASSET-OBERON-001",
  "clip": null,
  "cycle": "r1",
  "date": "2026-11-27",
  "previous_card": null,
  "accepted_object": [
    {
      "path": "art/imagegen/concept-oberon-tabletop-metal-codex/design/oberon-front.png",
      "sha256": "881af3ea523d441efc717df15e576bf422548083a604a3f221afc7cd15df02fe"
    }
  ],
  "frames": {
    "dir": "art/imagegen/concept-oberon-tabletop-metal-codex/design",
    "files": [
      "oberon-front.png",
      "checks-report.json"
    ]
  },
  "reports": [
    "art/imagegen/concept-oberon-tabletop-metal-codex/design/checks-report.json",
    "art/imagegen/concept-oberon-tabletop-metal-codex/generation-records.json",
    "art/imagegen/concept-oberon-tabletop-metal-codex/verification.json"
  ],
  "executor_session_id": "codex:01a21c76-4c1f-7131-9fbb-b751024cff72"
}
