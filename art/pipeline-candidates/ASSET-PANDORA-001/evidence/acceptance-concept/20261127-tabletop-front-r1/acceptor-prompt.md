# Independent concept acceptance - ASSET-PANDORA-001 - 1a r1

Open art/imagegen/concept-pandora-tabletop-metal-codex/design/pandora-front.png at native size. Read art/pipeline-candidates/ASSET-PANDORA-001/asset-card.yaml, art/imagegen/concept-pandora-tabletop-metal-codex/prompts/pandora-design-front-g1.txt and the reports listed below.
Exact generation reference images in order:
- 1. art/imagegen/concept-merlin-codex/design/merlin-front.png (silver cast standard)
- 2. art/imagegen/hero-quality-v1/reference/medusa-quality-reference.png (project quality reference)
- 3. docs/art-pipeline/evidence/tabletop-metal-miniatures-2026-11-27/pilot/marmoreal/K1.png (board camera readability reference)
- 4. art/imagegen/concept-pandora-codex/design/pandora-front.png (project original design identity reference)

The half-open box, joined hinge, twin braids and connected curl carry the silhouette. Preserve the source hand placement and show both feet in contact with the disc.

Apply .agents/skills/3d-model-pipeline/references/concept-sheet.md section 11. Use 0 to 2 in 0.5 increments for S, Q and P and C=1.5 for 1a.
Verify the one satin silver palette. Use your actual independent reviewer session and report a defensible verdict.
Use G-CHECKS from art/imagegen/concept-pandora-tabletop-metal-codex/design/checks-report.json. Score from 8.0 through 8.4 requires a second session.
Card constants:
{
  "schema": "unmatched.concept-acceptance/1",
  "kind": "concept",
  "asset_id": "ASSET-PANDORA-001",
  "clip": null,
  "cycle": "r1",
  "date": "2026-11-27",
  "previous_card": null,
  "accepted_object": [
    {
      "path": "art/imagegen/concept-pandora-tabletop-metal-codex/design/pandora-front.png",
      "sha256": "fb3fddbf8fce25d17c583e73a8e62e9e6784e224230a2a1639fc1654aa3e6854"
    }
  ],
  "frames": {
    "dir": "art/imagegen/concept-pandora-tabletop-metal-codex/design",
    "files": [
      "pandora-front.png",
      "checks-report.json"
    ]
  },
  "reports": [
    "art/imagegen/concept-pandora-tabletop-metal-codex/design/checks-report.json",
    "art/imagegen/concept-pandora-tabletop-metal-codex/generation-records.json",
    "art/imagegen/concept-pandora-tabletop-metal-codex/verification.json"
  ],
  "executor_session_id": "codex:01a21c5d-fd51-77a3-899b-d7046e76ea68"
}
