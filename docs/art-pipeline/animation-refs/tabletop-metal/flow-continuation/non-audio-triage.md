# Tabletop-Metal Non-Audio Motion Triage & UE5 Readiness Index

- **Main plan clips:** 212 (`verifiedPairs=200`, `verifiedVariants=400`)
- **Audio gate (`<= -60.0 dBFS`) audit:** **0/354 (0.0%)** passed (`min=-59.9 dBFS`, `median=-32.8 dBFS`, `max=-0.0 dBFS`). Veo 3.1 - Lite cannot satisfy silent-audio checks without post-mute (`ffmpeg -an`).
- **UE5 roster (`S08HeroesV2.json`):** **60/62** fighters have `>= 4` `AM_*.uasset` clips (`idleOnly`: Alice, Bigfoot; legacy H2LD/Rig non-TabletopMetal SK: Angel, AncientLeshen, BruceLee).

## Triage Tier Breakdown (Main 53-Figure Plan)

| Tier | Count | Meaning |
| --- | ---: | --- |
| `tier0_accepted` | 2 | Accepted as production reference in blind review |
| `tier1_usable_if_muted` | 0 | Motion/hold/pedestal clean in observations; blocked primarily by audio |
| `tier2_cue_or_preferred_concept` | 80 | Has dual-reviewer `preferredConcept`, `transfer.status` cue, or primary timing/direction cue usable once muted |
| `tier3_native_rig_authority` | 118 | Genuine motion/pedestal/timing defects — keep native installed UE5 `AM_*.uasset` as authority |
| `hold_provider_blocked` | 12 | Provider/third-party/policy holds (`TheGenie` 3, `RobinHood` 3, `LittleRed` 2, `MuhammadAli` 4) |

## Side Sub-Queues Status

| Sub-Queue | Total Clips | Verified Pairs | Status Breakdown |
| --- | ---: | ---: | --- |
| `merlin-cast-preview-r2` | 4 | 0 | planned: 4 |
| `rosencrantz-pair-h2` | 4 | 0 | planned: 4 |
| `pilot-retakes` | 6 | 0 | planned: 6 |
| `wolf-jabberwock-h2` | 14 | 6 | planned: 8, retake: 6 |
| `jackalope-kakodaemon-h2` | 8 | 8 | retake: 8 |

## Actionable Non-Audio Candidates (`tier0`, `tier1`, `tier2`)

| Clip | Tier | Preferred | Transfer | Audio Max (A / B dBFS) | UE5 Clip | Action |
| --- | --- | --- | --- | --- | --- | --- |
| `KingArthur-LungeAttack` | `tier2_cue_or_preferred_concept` | `A` | `none` | -26.1 / -35.1 | yes | `use_as_timing_or_direction_cue:A` |
| `Merlin-LungeAttack` | `tier2_cue_or_preferred_concept` | `B` | `none` | -27.3 / -32.5 | yes | `use_as_timing_or_direction_cue:B` |
| `Merlin-HitReact` | `tier2_cue_or_preferred_concept` | `B` | `none` | -20.9 / -18.2 | yes | `use_as_timing_or_direction_cue:B` |
| `Medusa-HitReact` | `tier0_accepted` | `B` | `-` | - / - | yes | `accepted_reference:B` |
| `Harpy-Idle` | `tier2_cue_or_preferred_concept` | `-` | `no_shared_cue` | - / - | yes | `use_as_timing_or_direction_cue:no_shared_cue` |
| `Harpy-LungeAttack` | `tier2_cue_or_preferred_concept` | `-` | `no_shared_cue` | - / - | yes | `use_as_timing_or_direction_cue:no_shared_cue` |
| `Harpy-DeathSettle` | `tier2_cue_or_preferred_concept` | `B` | `isolated_direction_cue_only` | - / - | yes | `use_as_timing_or_direction_cue:B` |
| `Achilles-LungeAttack` | `tier2_cue_or_preferred_concept` | `-` | `no_shared_cue` | - / - | yes | `use_as_timing_or_direction_cue:no_shared_cue` |
| `Achilles-HitReact` | `tier2_cue_or_preferred_concept` | `B` | `isolated_direction_cue_only` | - / - | yes | `use_as_timing_or_direction_cue:B` |
| `Achilles-DeathSettle` | `tier2_cue_or_preferred_concept` | `B` | `isolated_direction_cue_only` | - / - | yes | `use_as_timing_or_direction_cue:B` |
| `Beowulf-Idle` | `tier2_cue_or_preferred_concept` | `A` | `no_shared_cue` | - / - | yes | `use_as_timing_or_direction_cue:A` |
| `Beowulf-LungeAttack` | `tier2_cue_or_preferred_concept` | `A` | `no_shared_cue` | - / - | yes | `use_as_timing_or_direction_cue:A` |
| `Beowulf-HitReact` | `tier2_cue_or_preferred_concept` | `B` | `no_shared_cue` | - / - | yes | `use_as_timing_or_direction_cue:B` |
| `Beowulf-DeathSettle` | `tier2_cue_or_preferred_concept` | `A` | `no_shared_cue` | - / - | yes | `use_as_timing_or_direction_cue:A` |
| `DrWatson-Idle` | `tier2_cue_or_preferred_concept` | `-` | `no_shared_cue` | -38.8 / -27.3 | yes | `use_as_timing_or_direction_cue:no_shared_cue` |
| `DrWatson-LungeAttack` | `tier2_cue_or_preferred_concept` | `-` | `no_shared_cue` | -17.1 / -8.7 | yes | `use_as_timing_or_direction_cue:no_shared_cue` |
| `DrWatson-HitReact` | `tier2_cue_or_preferred_concept` | `-` | `no_shared_cue` | -21.2 / -14.2 | yes | `use_as_timing_or_direction_cue:no_shared_cue` |
| `DrWatson-DeathSettle` | `tier2_cue_or_preferred_concept` | `B` | `isolated_direction_cue_only` | -23.4 / -41.9 | yes | `use_as_timing_or_direction_cue:B` |
| `Sinbad-Idle` | `tier2_cue_or_preferred_concept` | `-` | `onset_cue_only` | -55.3 / -54.3 | yes | `use_as_timing_or_direction_cue:onset_cue_only` |
| `Sinbad-LungeAttack` | `tier2_cue_or_preferred_concept` | `-` | `direction_cue_only` | -21.9 / -54.6 | yes | `use_as_timing_or_direction_cue:direction_cue_only` |
| `Sinbad-HitReact` | `tier2_cue_or_preferred_concept` | `-` | `onset_cue_only` | -26.4 / -35.7 | yes | `use_as_timing_or_direction_cue:onset_cue_only` |
| `Sinbad-DeathSettle` | `tier2_cue_or_preferred_concept` | `-` | `direction_cue_only` | -33.2 / -28.2 | yes | `use_as_timing_or_direction_cue:direction_cue_only` |
| `ThePorter-Idle` | `tier2_cue_or_preferred_concept` | `-` | `onset_cue_only` | -52.2 / -51.8 | yes | `use_as_timing_or_direction_cue:onset_cue_only` |
| `ThePorter-LungeAttack` | `tier2_cue_or_preferred_concept` | `-` | `direction_cue_only` | -24.6 / -34.3 | yes | `use_as_timing_or_direction_cue:direction_cue_only` |
| `ThePorter-HitReact` | `tier2_cue_or_preferred_concept` | `-` | `onset_cue_only` | -37.9 / -47.7 | yes | `use_as_timing_or_direction_cue:onset_cue_only` |
| `ThePorter-DeathSettle` | `tier2_cue_or_preferred_concept` | `-` | `direction_cue_only` | -53.8 / -41.5 | yes | `use_as_timing_or_direction_cue:direction_cue_only` |
| `SherlockHolmes-Idle` | `tier2_cue_or_preferred_concept` | `-` | `onset_cue_only` | -20.7 / -28.9 | yes | `use_as_timing_or_direction_cue:onset_cue_only` |
| `SherlockHolmes-LungeAttack` | `tier2_cue_or_preferred_concept` | `-` | `onset_cue_only` | -52.6 / -24.5 | yes | `use_as_timing_or_direction_cue:onset_cue_only` |
| `SherlockHolmes-HitReact` | `tier2_cue_or_preferred_concept` | `-` | `onset_cue_only` | -53.3 / -33.8 | yes | `use_as_timing_or_direction_cue:onset_cue_only` |
| `SherlockHolmes-DeathSettle` | `tier2_cue_or_preferred_concept` | `-` | `direction_cue_only` | -41.1 / -36.4 | yes | `use_as_timing_or_direction_cue:direction_cue_only` |
| `Patroclus-HitReact` | `tier2_cue_or_preferred_concept` | `-` | `onset_cue_only` | -22.4 / -41.6 | yes | `use_as_timing_or_direction_cue:onset_cue_only` |
| `Patroclus-DeathSettle` | `tier2_cue_or_preferred_concept` | `-` | `direction_cue_only` | -45.9 / -53.7 | yes | `use_as_timing_or_direction_cue:direction_cue_only` |
| `Alice-HitReact` | `tier2_cue_or_preferred_concept` | `-` | `concept_direction_only` | -17.7 / -20.8 | no | `use_as_timing_or_direction_cue:concept_direction_only` |
| `Alice-DeathSettle` | `tier2_cue_or_preferred_concept` | `-` | `concept_direction_only` | -12.0 / -49.8 | no | `use_as_timing_or_direction_cue:concept_direction_only` |
| `Huntsman-DeathSettle` | `tier2_cue_or_preferred_concept` | `-` | `direction_cue_only` | -51.3 / -42.5 | yes | `use_as_timing_or_direction_cue:direction_cue_only` |
| `TheGenie-Idle` | `tier0_accepted` | `A` | `-` | - / - | yes | `accepted_reference:A` |
| `Bigfoot-Idle` | `tier2_cue_or_preferred_concept` | `-` | `direction_cue_only` | -47.4 / -41.7 | yes | `use_as_timing_or_direction_cue:direction_cue_only` |
| `Bigfoot-LungeAttack` | `tier2_cue_or_preferred_concept` | `-` | `direction_cue_only` | -31.5 / -22.3 | no | `use_as_timing_or_direction_cue:direction_cue_only` |
| `Bigfoot-HitReact` | `tier2_cue_or_preferred_concept` | `-` | `recovery_cue_only` | -26.7 / -33.2 | no | `use_as_timing_or_direction_cue:recovery_cue_only` |
| `Bigfoot-DeathSettle` | `tier2_cue_or_preferred_concept` | `-` | `direction_cue_only` | -46.3 / -53.8 | no | `use_as_timing_or_direction_cue:direction_cue_only` |
| `Chupacabra-Idle` | `tier2_cue_or_preferred_concept` | `B` | `isolated_timing_cue_only` | - / - | yes | `use_as_timing_or_direction_cue:B` |
| `Chupacabra-LungeAttack` | `tier2_cue_or_preferred_concept` | `B` | `isolated_timing_cue_only` | - / - | yes | `use_as_timing_or_direction_cue:B` |
| `Chupacabra-HitReact` | `tier2_cue_or_preferred_concept` | `-` | `no_shared_cue` | - / - | yes | `use_as_timing_or_direction_cue:no_shared_cue` |
| `Chupacabra-DeathSettle` | `tier2_cue_or_preferred_concept` | `B` | `no_shared_cue` | - / - | yes | `use_as_timing_or_direction_cue:B` |
| `BloodyMary-HitReact` | `tier2_cue_or_preferred_concept` | `-` | `direction_cue_only` | -19.7 / -23.6 | yes | `use_as_timing_or_direction_cue:direction_cue_only` |
| `BloodyMary-DeathSettle` | `tier2_cue_or_preferred_concept` | `-` | `direction_cue_only` | -31.1 / -48.3 | yes | `use_as_timing_or_direction_cue:direction_cue_only` |
| `LittleRed-LungeAttack` | `tier2_cue_or_preferred_concept` | `-` | `direction_cue_only` | -28.1 / -20.3 | yes | `use_as_timing_or_direction_cue:direction_cue_only` |
| `SunWukong-HitReact` | `tier2_cue_or_preferred_concept` | `A` | `direction_cue_only` | -33.4 / -26.4 | yes | `use_as_timing_or_direction_cue:A` |
| `SunWukong-DeathSettle` | `tier2_cue_or_preferred_concept` | `B` | `direction_cue_only` | -41.0 / -35.7 | yes | `use_as_timing_or_direction_cue:B` |
| `Yennenga-LungeAttack` | `tier2_cue_or_preferred_concept` | `B` | `direction_cue_only` | -23.7 / -26.8 | yes | `use_as_timing_or_direction_cue:B` |
| `Yennenga-DeathSettle` | `tier2_cue_or_preferred_concept` | `A` | `direction_cue_only` | -48.0 / -38.6 | yes | `use_as_timing_or_direction_cue:A` |
| `OdaNobunaga-DeathSettle` | `tier2_cue_or_preferred_concept` | `A` | `direction_cue_only` | -25.6 / -35.4 | yes | `use_as_timing_or_direction_cue:A` |
| `Ashigaru-Idle` | `tier2_cue_or_preferred_concept` | `A` | `none` | -55.0 / -49.2 | yes | `use_as_timing_or_direction_cue:A` |
| `Ashigaru-HitReact` | `tier2_cue_or_preferred_concept` | `A` | `none` | -27.0 / -29.3 | yes | `use_as_timing_or_direction_cue:A` |
| `Ashigaru-DeathSettle` | `tier2_cue_or_preferred_concept` | `A` | `direction_cue_only` | -37.9 / -29.3 | yes | `use_as_timing_or_direction_cue:A` |
| `TomoeGozen-Idle` | `tier2_cue_or_preferred_concept` | `B` | `direction_cue_only` | -50.0 / -24.0 | yes | `use_as_timing_or_direction_cue:B` |
| `TomoeGozen-HitReact` | `tier2_cue_or_preferred_concept` | `A` | `none` | -22.5 / -2.1 | yes | `use_as_timing_or_direction_cue:A` |
| `TomoeGozen-DeathSettle` | `tier2_cue_or_preferred_concept` | `A` | `direction_cue_only` | -33.5 / -45.8 | yes | `use_as_timing_or_direction_cue:A` |
| `Blackbeard-Idle` | `tier2_cue_or_preferred_concept` | `B` | `direction_cue_only` | -54.6 / -48.0 | yes | `use_as_timing_or_direction_cue:B` |
| `Blackbeard-HitReact` | `tier2_cue_or_preferred_concept` | `A` | `none` | -29.6 / -0.0 | yes | `use_as_timing_or_direction_cue:A` |
| `PirateCrewman-Idle` | `tier2_cue_or_preferred_concept` | `B` | `none` | -50.0 / -48.7 | yes | `use_as_timing_or_direction_cue:B` |
| `Dracula-Idle` | `tier2_cue_or_preferred_concept` | `B` | `none` | -51.4 / -46.4 | yes | `use_as_timing_or_direction_cue:B` |
| `InvisibleMan-DeathSettle` | `tier2_cue_or_preferred_concept` | `-` | `none` | -41.6 / -39.9 | yes | `use_as_timing_or_direction_cue:none` |
| `DrJekyll-Idle` | `tier2_cue_or_preferred_concept` | `-` | `none` | -44.4 / -6.8 | yes | `use_as_timing_or_direction_cue:none` |
| `MrHyde-Idle` | `tier2_cue_or_preferred_concept` | `-` | `none` | -49.9 / -49.3 | yes | `use_as_timing_or_direction_cue:none` |
| `MrHyde-LungeAttack` | `tier2_cue_or_preferred_concept` | `-` | `none` | -36.4 / -28.8 | yes | `use_as_timing_or_direction_cue:none` |
| `LittleJohn-LungeAttack` | `tier2_cue_or_preferred_concept` | `-` | `none` | -19.3 / -56.5 | yes | `use_as_timing_or_direction_cue:none` |
| `Wiglaf-LungeAttack` | `tier2_cue_or_preferred_concept` | `-` | `none` | -30.4 / -23.6 | yes | `use_as_timing_or_direction_cue:none` |
| `Hamlet-LungeAttack` | `tier2_cue_or_preferred_concept` | `-` | `none` | -23.3 / -48.4 | yes | `use_as_timing_or_direction_cue:none` |
| `Hamlet-DeathSettle` | `tier2_cue_or_preferred_concept` | `-` | `none` | -41.6 / -42.6 | yes | `use_as_timing_or_direction_cue:none` |
| `WilliamShakespeare-Idle` | `tier2_cue_or_preferred_concept` | `-` | `none` | -42.5 / -31.1 | yes | `use_as_timing_or_direction_cue:none` |
| `WilliamShakespeare-LungeAttack` | `tier2_cue_or_preferred_concept` | `-` | `none` | -29.2 / -50.4 | yes | `use_as_timing_or_direction_cue:none` |
| `Pandora-LungeAttack` | `tier2_cue_or_preferred_concept` | `-` | `none` | -29.9 / -26.8 | yes | `use_as_timing_or_direction_cue:none` |
| `Pandora-DeathSettle` | `tier2_cue_or_preferred_concept` | `-` | `none` | -39.0 / -40.7 | yes | `use_as_timing_or_direction_cue:none` |
| `Titania-HitReact` | `tier2_cue_or_preferred_concept` | `-` | `none` | -30.4 / -0.1 | yes | `use_as_timing_or_direction_cue:none` |
| `Oberon-Idle` | `tier2_cue_or_preferred_concept` | `-` | `none` | -43.7 / -38.8 | yes | `use_as_timing_or_direction_cue:none` |
| `ShakespeareActor-Idle` | `tier2_cue_or_preferred_concept` | `-` | `none` | -49.8 / -38.1 | yes | `use_as_timing_or_direction_cue:none` |
| `ShakespeareActor-HitReact` | `tier2_cue_or_preferred_concept` | `-` | `none` | -23.3 / -0.0 | yes | `use_as_timing_or_direction_cue:none` |
| `Charlie-LungeAttack` | `tier2_cue_or_preferred_concept` | `-` | `none` | -14.9 / -15.7 | yes | `use_as_timing_or_direction_cue:none` |
| `Daisy-Idle` | `tier2_cue_or_preferred_concept` | `-` | `none` | -54.6 / -44.6 | yes | `use_as_timing_or_direction_cue:none` |
| `Daisy-HitReact` | `tier2_cue_or_preferred_concept` | `-` | `none` | -0.2 / -26.6 | yes | `use_as_timing_or_direction_cue:none` |
| `Loki-LungeAttack` | `tier2_cue_or_preferred_concept` | `-` | `none` | -29.4 / -23.9 | yes | `use_as_timing_or_direction_cue:none` |

## Provider Holds (`hold_provider_blocked`)

| Clip | Video Plan Status | Audio A dBFS | UE5 Clip | Reason |
| --- | --- | --- | --- | --- |
| `TheGenie-LungeAttack` | `planned` | - | yes | source_hold:One variant from this source was refused by Flow for third-party content. A separate result from the pair never became available. |
| `TheGenie-HitReact` | `planned` | - | yes | source_hold:One variant from this source was refused by Flow for third-party content. A separate result from the pair never became available. |
| `TheGenie-DeathSettle` | `planned` | - | yes | source_hold:One variant from this source was refused by Flow for third-party content. A separate result from the pair never became available. |
| `RobinHood-LungeAttack` | `provider_incomplete` | - | yes | incomplete_pair:provider_blocked_incomplete |
| `RobinHood-HitReact` | `planned` | - | yes | source_hold:I can't generate the video you requested right now due to interests of third-party content providers. Please edit your prompt and try again. |
| `RobinHood-DeathSettle` | `planned` | - | yes | source_hold:I can't generate the video you requested right now due to interests of third-party content providers. Please edit your prompt and try again. |
| `LittleRed-HitReact` | `provider_incomplete` | -28.9 | yes | incomplete_pair:provider_blocked_incomplete |
| `LittleRed-DeathSettle` | `planned` | - | yes | source_hold:I can't generate the video you requested right now due to interests of third-party content providers. Please edit your prompt and try again. |
| `MuhammadAli-Idle` | `provider_incomplete` | -45.3 | yes | incomplete_pair:provider_blocked_incomplete |
| `MuhammadAli-LungeAttack` | `planned` | - | yes | source_hold:This generation might violate our policies. Please try a different prompt or send feedback. |
| `MuhammadAli-HitReact` | `planned` | - | yes | source_hold:This generation might violate our policies. Please try a different prompt or send feedback. |
| `MuhammadAli-DeathSettle` | `planned` | - | yes | source_hold:This generation might violate our policies. Please try a different prompt or send feedback. |
