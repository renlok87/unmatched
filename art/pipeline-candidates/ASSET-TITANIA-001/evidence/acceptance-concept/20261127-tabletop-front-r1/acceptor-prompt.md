# Independent concept acceptance - ASSET-TITANIA-001 - 1a r1

Open art/imagegen/concept-titania-tabletop-metal-codex/design/titania-front.png at native size. Read art/pipeline-candidates/ASSET-TITANIA-001/asset-card.yaml, art/imagegen/concept-titania-tabletop-metal-codex/prompts/titania-design-front-g1.txt and the reports listed below.
Exact generation reference images in order:
- 1. art/imagegen/concept-merlin-codex/design/merlin-front.png (silver cast standard)
- 2. art/imagegen/hero-quality-v1/reference/medusa-quality-reference.png (project quality reference)
- 3. docs/art-pipeline/evidence/tabletop-metal-miniatures-2026-11-27/pilot/marmoreal/K1.png (board camera readability reference)
- 4. art/imagegen/concept-titania-codex/design/titania-front.png (project original design identity reference)

The separated four wing tips, one raised open hand, leafy gown, planted feet and flowering crown need to read from the board. Allow the wing tips more margin than in the original.

Apply .agents/skills/3d-model-pipeline/references/concept-sheet.md section 11. Use 0 to 2 in 0.5 increments for S, Q and P and C=1.5 for 1a.
Verify the one satin silver palette. Use your actual independent reviewer session and report a defensible verdict.
Use G-CHECKS from art/imagegen/concept-titania-tabletop-metal-codex/design/checks-report.json. Score from 8.0 through 8.4 requires a second session.
Card constants:
{
  "schema": "unmatched.concept-acceptance/1",
  "kind": "concept",
  "asset_id": "ASSET-TITANIA-001",
  "clip": null,
  "cycle": "r1",
  "date": "2026-11-27",
  "previous_card": null,
  "accepted_object": [
    {
      "path": "art/imagegen/concept-titania-tabletop-metal-codex/design/titania-front.png",
      "sha256": "1706e295a9a0767370df6763e0981bfd2984702506840c7decdf9f2d8814eaf9"
    }
  ],
  "frames": {
    "dir": "art/imagegen/concept-titania-tabletop-metal-codex/design",
    "files": [
      "titania-front.png",
      "checks-report.json"
    ]
  },
  "reports": [
    "art/imagegen/concept-titania-tabletop-metal-codex/design/checks-report.json",
    "art/imagegen/concept-titania-tabletop-metal-codex/generation-records.json",
    "art/imagegen/concept-titania-tabletop-metal-codex/verification.json"
  ],
  "executor_session_id": "codex:01a21c5d-fd51-77a3-899b-d7046e76ea68"
}
