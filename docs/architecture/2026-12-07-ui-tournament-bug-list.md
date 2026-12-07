# Real-UI 36×36 Tournament & 453-Card Audit — Verified Bug Registry

- **Date:** 2026-12-07
- **Test Campaign:** Full 36×36 All-vs-All Round-Robin (Berger circle method, 35 rounds × 18 pairs = **630 unique matchups**) executed in **two persistent real Unreal Engine 5.9 clients** (`UnrealEditor.exe Unmatched.uproject -game -RenderOffScreen -ResX=1920 -ResY=1080 -S08Fps=30 -S08AnimSpeed=none -S08Lang=ru`) with full UMG HUD active against real NestJS + PostgreSQL + Redis.
- **Boards Rotated (8 real authored/original maps):** Marmoreal, Sarpedon, Baskerville Manor, Sherwood Forest, Soho, Heorot, Hanging Gardens, Sanctum Sanctorum.
- **Coverage Achieved:**
  - **630 / 630** matchups executed (`615 FINISHED`, `14 STALLED`, `1 ROOM_SETUP_TIMEOUT`, `0 CRASHED`, `0 TIMEOUT`) in `9,356s` (~14.8 s/match).
  - **453 / 453 (100.0%)** unique cards across all **36 / 36** `UE5_READY` heroes exercised in real UI.
  - **34 / 34** distinct `PendingEffect` UI interaction types exercised live.
  - **36 / 36** hero 1920×1080 showcase screenshots + **15** live bug evidence screenshots visually inspected.

---

## Summary by Severity

| Severity | Count | IDs |
|---|---:|---|
| **P0 (Blocker / Soft-lock / Core Crash)** | 3 | `UIBUG-001`, `UIBUG-002`, `UIBUG-003` |
| **P1 (Rule Violation / Missing UI Control / Desync)** | 11 | `UIBUG-004` .. `UIBUG-014` |
| **P2 (Card-Art Fallback / Empty Title / RU Loc / Layout Overlap)** | 4 | `UIBUG-015` .. `UIBUG-018` |
| **Total** | **18** | |

---

## P0 — Blockers & Core Gameplay Breakage

### `UIBUG-001` — `playScheme` crashes with `NotFoundException: No cards in hand` when opponent hand is empty
- **Severity:** P0 (Backend Engine)
- **Live Evidence:** 8 occurrences across 630 matches (e.g. Match 81 `muhammad-ali vs beowulf`, Match 118, Match 127+). Backend log:
  `ERROR [GameActionExecutorService] NotFoundException: No cards in hand for user ...`
- **Root Cause:** [`backend/src/game-engine/services/deck-management.service.ts:183-187`](file:///c:/Users/ren/WebstormProjects/unmached/unmached/backend/src/game-engine/services/deck-management.service.ts#L183-L187) throws `NotFoundException` inside `discardRandomCard` when `handZone.cards.length === 0`. Any scheme/card effect that forces an opponent with 0 cards in hand to discard a random card aborts the entire mutation instead of doing as much as possible (discarding 0 cards).
- **Expected:** If target player has 0 cards in hand, `discardRandomCard` (or `DISCARD_RANDOM_CARD` handler) gracefully no-ops and succeeds without error.

### `UIBUG-002` — Titania `glamour-invisibility` passes through enemies in UE5 & `canonical-path.ts` but rejected by `validateMovement` (`PATH_BLOCKED_BY_ENEMY`)
- **Severity:** P0 (Backend Engine / UE5 Pathing Desync)
- **Live Evidence:** **329 `PATH_BLOCKED_BY_ENEMY` rejections** and **3 stalled matches** (Matches 394 `titania vs sun-wukong`, 479 `titania vs loki`, 598 `titania vs bigfoot`).
- **Root Cause:** Both [`canonical-path.ts:98`](file:///c:/Users/ren/WebstormProjects/unmached/unmached/backend/src/game-engine/movement/canonical-path.ts#L98) and UE5 [`S08BoardModel.cpp:637`](file:///c:/Users/ren/WebstormProjects/unmached/unmached/unreal/Unmatched/Source/Unmatched/S08/S08BoardModel.cpp#L637) allow fighters with `glamour-invisibility` to move through opposing fighters, while [`traversal.ts:48-58`](file:///c:/Users/ren/WebstormProjects/unmached/unmached/backend/src/game-engine/movement/traversal.ts#L48-L58) (`isTraversable`, called by [`game-rules.validator.ts:401`](file:///c:/Users/ren/WebstormProjects/unmached/unmached/backend/src/game-engine/validators/game-rules.validator.ts#L401), `movement.service.ts`, and `astar.service.ts`) ignores `glamour-invisibility`!
- **Expected:** `isTraversable` checks `hasGlamour(mover, 'invisibility')` so Titania's Invisibility Glamour works identically in pathfinding, validation, and UE5 UI.

### `UIBUG-003` — Human UI Soft-Lock risk & invalid pick feedback on `INSPECT_OPPONENT_HAND`
- **Severity:** P0 (UE5 UMG UI)
- **Root Cause:** [`UmHudPending.cpp:837`](file:///c:/Users/ren/WebstormProjects/unmached/unmached/unreal/Unmatched/Source/Unmatched/S08/UI/UmHudPending.cpp#L837):
  `M.PickNeed = In.PickNeed > 0 ? In.PickNeed : (bOrder ? M.Cards.Num() : (H.bHasValue ? H.Value : 2));`
  When `INSPECT_OPPONENT_HAND` omits `value` (`!H.bHasValue`), `In.PickNeed` is `0` so `UmHudPending` falls back to `PickNeed = 2`, disabling Confirm permanently while `TogglePendingCard` rejects all picks (`limit 0`). Even when `value == 0`, clicking a revealed card displays `"already picked the limit (0)"`.
- **Expected:** `INSPECT_OPPONENT_HAND` always resolves `PickNeed = 0`, enables Confirm immediately (localized `"Продолжить"` / `"Подтвердить"`), and does not attempt card toggle selection on click.

---

## P1 — Card Rules, Missing UI Controls & Client/Server Desyncs

### `UIBUG-004` — `REPLACE_OWN_ATTACK` (Houdini «Ловкость рук») rejects all `ANY`-banner cards
- **Severity:** P1 (Backend Engine)
- **Live Evidence:** Match 88 (`dracula vs harry-houdini`, seq 97): 4× `STATE_CHANGED: Выберите другую допустимую карту атаки` when replacing with `Зрелище` (`ANY` banner). Confirmed visually on `bug-PENDING_UNSELECTABLE_NOT_DIMMED-m088-joiner.png`.
- **Root Cause:** [`pending-card-choices.handler.ts:168`](file:///c:/Users/ren/WebstormProjects/unmached/unmached/backend/src/game-engine/services/action-handlers/pending-card-choices.handler.ts#L168) checks `(card.bannerName && !bannerAllows(card.bannerName, fighter))` instead of `!deps.rulesValidator.validateBanner(state, card, fighter).valid` (which permits `ANY` banner, matching [`effect-handler.types.ts:316`](file:///c:/Users/ren/WebstormProjects/unmached/unmached/backend/src/game-engine/effects/handlers/effect-handler.types.ts#L316)).

### `UIBUG-005` — Node.js 5s `keepAliveTimeout` vs UE5 `libcurl` HTTP/1.1 reuse causes `libcurl error 65` & stranded drafts
- **Severity:** P1 (Backend + UE5 Transport)
- **Live Evidence:** 3× `LogHttp: Warning: request failed, libcurl error: 65 (Send failed since rewinding of the data stream failed)` causing stalled Matches 40 & 290 (proven on `bug-MATCH_STALL-m040-joiner.png`).
- **Root Cause:** Default Node.js `http.Server.keepAliveTimeout` (5,000 ms) closes idle sockets right as UE5 `libcurl` reuses them for POST GraphQL mutations; libcurl cannot rewind the stream and aborts the request. Additionally, on a transport failure in `AttackDraft`, recovery refetch didn't close the stale `AttackDraft`.
- **Expected:** Set `server.keepAliveTimeout = 65_000` and `server.headersTimeout = 66_000` in [`backend/src/main.ts`](file:///c:/Users/ren/WebstormProjects/unmached/unmached/backend/src/main.ts), and reset stale `AttackDraft` on transport-error recovery when the attack was not applied.

### `UIBUG-006` — Non-unique static `ability-*-draw-p0` / `ability-*-target-p0` pending IDs across turns
- **Severity:** P1 (Backend Engine + UE5 Pending Identity)
- **Live Evidence:** 9 stalled matches (8 Chupacabra Matches 86, 124, 229, 280, 314, 331, 450, 488 + 1 Bigfoot Match 522) when `ability-chupacabra-draw-p0` / `ability-bigfoot-draw-p0` re-opened repeatedly with the exact same ID.
- **Root Cause:** [`generic-hero-ability.handler.ts:837,1021`](file:///c:/Users/ren/WebstormProjects/unmached/unmached/backend/src/game-engine/abilities/generic-hero-ability.handler.ts#L837) omit `${state.sequenceNumber}` from `draw` and `target` pending IDs (unlike `move` at line 963).

### `UIBUG-007` — Yennenga damage allocation rejects with `Damage allocation is no longer available` on stale queued archer options
- **Severity:** P1 (Backend Engine)
- **Live Evidence:** Match 114 (`yennenga vs nikola-tesla`, seq 96): 2× `STATE_CHANGED: Damage allocation is no longer available`.
- **Root Cause:** [`pending-choice.handler.ts:820-824`](file:///c:/Users/ren/WebstormProjects/unmached/unmached/backend/src/game-engine/services/action-handlers/pending-choice.handler.ts#L820-L824) & [`yennenga.ts:42-48`](file:///c:/Users/ren/WebstormProjects/unmached/unmached/backend/src/game-engine/engine/yennenga.ts#L42-L48) validate against live archer HP/zone at resolve time; if an archer's HP or zone changed after the pending choice was queued, previously offered options fail instead of clamping or advancing cleanly.

### `UIBUG-008` — `Tomoe Gozen — Witness My Last Battle` allows ranged attacks and plays face-down
- **Severity:** P1 (Backend Rules + UE5 UI)
- **Live Evidence:** 16× `CARD_RULE_WITNESS_RANGED_ALLOW` across 630 matches (proven on `bug-CARD_RULE_WITNESS_RANGED_ALLOW-m037-joiner.png`, attacking Wayward Sister 3 from 3 spaces away).
- **Root Cause:** Printed card rule: *"This attack can only target a fighter adjacent to Tomoe Gozen. Play it face up. AFTER COMBAT: End the turn."* Neither backend (`combat-action.handler.ts` / `game-state-projection.ts`) nor UE5 (`S09ManeuverUi.cpp`, `UmHudHand.cpp`, `UmHudCombatBlocks.cpp`) restricts targeting to adjacent-only or projects/renders `attackFaceUp`.

### `UIBUG-009` — `Sherlock Holmes — Elementary` (`defenseFaceUp`) rendered face-down in UE5 UI
- **Severity:** P1 (UE5 UMG UI)
- **Live Evidence:** 44× `COMBAT_DEFENSE_FACEUP_SHOWN_FACEDOWN` across 630 matches (proven on `bug-COMBAT_DEFENSE_FACEUP_SHOWN_FACEDOWN-m007-host.png` showing `221B` card back instead of face-up `Элементарно`).
- **Root Cause:** [`UmHudCombatBlocks.cpp:196`](file:///c:/Users/ren/WebstormProjects/unmached/unmached/unreal/Unmatched/Source/Unmatched/S08/UI/UmHudCombatBlocks.cpp#L196) checks `In.Combat.bRevealed` (which [`S08Contracts.cpp:776`](file:///c:/Users/ren/WebstormProjects/unmached/unmached/unreal/Unmatched/Source/Unmatched/S08/S08Contracts.cpp#L776) intentionally keeps `false` when `bDefenseFaceUp == true`), ignoring `In.Combat.bDefenseFaceUp`!

### `UIBUG-010` — Missing UI controls for Alice start-of-game stance choice (`setStance`) and Heorot portable doors (`toggleDoor`)
- **Severity:** P1 (UE5 UI + GraphQL Wire)
- **Live Evidence:** 35× `MISSING_UI_ALICE_STANCE_CHOICE` + 158× `MISSING_UI_HEOROT_DOOR_CONTROL` across 630 matches.
- **Root Cause:**
  1. `FS08FlowController::SetStance` has 0 UI callers; human Alice players cannot pick `BIG` vs `SMALL` at game start (`stanceChoiceAtStart: true`).
  2. `FS08FlowController::ToggleDoor` has 0 UI callers AND `ToggleDoorMutation` ([`S08FlowController.cpp:2741`](file:///c:/Users/ren/WebstormProjects/unmached/unmached/unreal/Unmatched/Source/Unmatched/S08/S08FlowController.cpp#L2741)) doesn't pass `doorwayId`/`relocateFromDoorwayId` required for Heorot portable doors (`board-actions.handler.ts:89-130`).

### `UIBUG-011` — UE5 Boost filtering allows Loki `Trick` (`boost=0`) and Sinbad `Voyage` (`boost=null`) in `BOOST_CHOICE` and `AttackAbilityBoostCards`
- **Severity:** P1 (UE5 UI Validation)
- **Root Cause:** [`S09ManeuverUi.cpp:1890,2552,2615`](file:///c:/Users/ren/WebstormProjects/unmached/unmached/unreal/Unmatched/Source/Unmatched/S09/S09ManeuverUi.cpp#L2552) and [`UmHudHand.cpp:270`](file:///c:/Users/ren/WebstormProjects/unmached/unmached/unreal/Unmatched/Source/Unmatched/S08/UI/UmHudHand.cpp#L270) do not reject `boostValue <= 0` / Loki Tricks (`isTrick`) or `boostValue == null` in `BOOST_CHOICE`, diverging from [`game-rules.validator.ts:340`](file:///c:/Users/ren/WebstormProjects/unmached/unmached/backend/src/game-engine/validators/game-rules.validator.ts#L340) & [`combat-action.handler.ts:256`](file:///c:/Users/ren/WebstormProjects/unmached/unmached/backend/src/game-engine/services/action-handlers/combat-action.handler.ts#L256).

### `UIBUG-012` — `UUmNumberPicker`, `UUmHudPending`, and `UUmHudHand` modal/card-selection defects
- **Severity:** P1 (UE5 UMG UI)
- **Live Evidence:**
  - 64× `PENDING_MANDATORY_NUMBER_CANCEL` (proven on `bug-PENDING_MANDATORY_NUMBER_CANCEL-m007-host.png`): mandatory `UUmNumberPicker` shows active `ОТМЕНА` button; `UpButton`/`DownButton` don't visually disable at bounds.
  - 19× `PENDING_STACK_SINGLE_AS_ORDER` (proven on `bug-PENDING_STACK_SINGLE_AS_ORDER-m015-joiner.png`): Houdini `Set the Stage` (`STACK_FROM_HAND`, `value=1`) rendered as `Body=Order` with multi-card ordering prompt.
  - 33× `PENDING_UNSELECTABLE_NOT_DIMMED` (proven on `bug-PENDING_UNSELECTABLE_NOT_DIMMED-m015-host.png` & `m088-joiner.png`): non-selectable cards when `SelectableCardIds` is non-empty render at full brightness, and clicking them emits hardcoded English `"this card cannot replace the attack"` ([`S09ManeuverUi.cpp:2591`](file:///c:/Users/ren/WebstormProjects/unmached/unmached/unreal/Unmatched/Source/Unmatched/S09/S09ManeuverUi.cpp#L2591)).
  - 17× `HAND_DISCARD_UNSELECTABLE_MARKED` (proven on `bug-HAND_DISCARD_UNSELECTABLE_MARKED-m017-joiner.png`): Jekyll `Forever Hyde` (`DISCARD_CARDS` with `SelectableCardIds`) marks non-Jekyll cards as bright discard candidates in `UUmHudHand`.
  - `bFlexibleCardCount` ("up to N", e.g., Dr. Jill Trent `Helpful Assistant`) shows `"Выбрано k/3"` instead of `"до 3"` and requires `Pool.Num() >= Need` in `S08FlowGameModeAutoDrive.cpp:480`.

### `UIBUG-013` — Large fighter (`bIsLarge`, T-Rex) `SecondaryX/SecondaryY` ignored in UE5 attack range check
- **Severity:** P1 (UE5 Rules)
- **Root Cause:** [`S09ManeuverUi.cpp:150-162`](file:///c:/Users/ren/WebstormProjects/unmached/unmached/unreal/Unmatched/Source/Unmatched/S09/S09ManeuverUi.cpp#L150-L162) (`IsTargetInAttackRange`) and `AutoAttackPicks` only measure from/to primary `(X, Y)`, ignoring `(SecondaryX, SecondaryY)` when attacker or target is a 2-space Large fighter.

### `UIBUG-014` — Backend maneuver movement projection omits item-token & bridge bonuses
- **Severity:** P1 (Backend State Projection)
- **Root Cause:** [`backend/src/games/state/game-state-projection.ts:175`](file:///c:/Users/ren/WebstormProjects/unmached/unmached/backend/src/games/state/game-state-projection.ts#L175) computes `getManeuverMovement(state, fighter)` without `+ getItemTokenMoveBonus(fighter) + bridgeMoveBonus`, desyncing UE5 reachable tiles from [`game-rules.validator.ts:369`](file:///c:/Users/ren/WebstormProjects/unmached/unmached/backend/src/game-engine/validators/game-rules.validator.ts#L369).

---

## P2 — Card-Art Fallbacks, Empty Titles, Localization & Layout Overlaps

### `UIBUG-015` — `CARD-ART fallback` on bonus attacks (`yennenga:volley`, `bloody-mary:bloody-reprise`, etc.)
- **Severity:** P2 (UE5 Card Art)
- **Live Evidence:** `LogUmCard: Warning: CARD-ART fallback key=yennenga:volley reason=no-registry-entry` and `key=bloody-mary:bloody-reprise` on both host and joiner!
- **Root Cause:** [`S09HudModel.cpp:387-389`](file:///c:/Users/ren/WebstormProjects/unmached/unmached/unreal/Unmatched/Source/Unmatched/S09/S09HudModel.cpp#L387-L389) overwrites `Out.Attack.Name = Combat.BonusAttackName`, causing `UmCardWidget` to look up a non-existent art key for the bonus attack name instead of using the parent card's registered scan art.

### `UIBUG-016` — `UUmHudPending` empty header titles for `fog-setup`, `fog-return`, `sisters-spell-effect`
- **Severity:** P2 (UE5 UMG UI)
- **Live Evidence:** 207 occurrences across 630 matches (`105× fog-setup`, `80× fog-return`, `22× sisters-spell-effect`), proven on `bug-PENDING_EMPTY_TITLE-m002-host.png` & `m073-joiner.png`.
- **Root Cause:** [`UmHudPending::SourceName`](file:///c:/Users/ren/WebstormProjects/unmached/unmached/unreal/Unmatched/Source/Unmatched/S08/UI/UmHudPending.cpp) only parses catalog-card ID prefixes and `"ability-..."`, leaving `fog-setup:*`, `fog-return:*`, and `sisters-spell-effect:*` with an empty `Title`.

### `UIBUG-017` — Mixed EN/RU localization leaks in pending prompts and effect callout banners
- **Severity:** P2 (Backend + UE5 Localization)
- **Live Evidence:**
  - 39× `"Верните Ancient Leshen на свободную клетку"` ([`invisible-man.ts:189`](file:///c:/Users/ren/WebstormProjects/unmached/unmached/backend/src/game-engine/engine/invisible-man.ts#L189) interpolates raw English fighter name).
  - 14× `"В прошлый раз: Draw 1 card"` / `"В прошлый раз: Do not draw"` ([`generic-hero-ability.handler.ts:840`](file:///c:/Users/ren/WebstormProjects/unmached/unmached/backend/src/game-engine/abilities/generic-hero-ability.handler.ts#L840) + `" — move"`).
  - Unlocalized English callout `"Your fighter Доктор Джекилл: Command the Storms effect"` / `"Your fighter Томоэ Годзэн: Toil And Trouble effect"` (proven on `m017-joiner.png` & `m037-joiner.png`; [`S09OpponentView.cpp:294`](file:///c:/Users/ren/WebstormProjects/unmached/unmached/unreal/Unmatched/Source/Unmatched/S09/S09OpponentView.cpp#L294) uses EN `S08WhyText` instead of `UmText` + RU card name).

### `UIBUG-018` — Visual HUD layout overlaps & clipping on 1920×1080
- **Severity:** P2 (UE5 UMG Layout, Visually Proven on Real PNGs)
- **Live Evidence:**
  1. **Fallen sidekick broken-heart overlaps sidekick name** (`Оберон 0/6` on `bug-PENDING_EMPTY_TITLE-m002-host.png`): [`UmHudPlayerPanel.cpp:659`](file:///c:/Users/ren/WebstormProjects/unmached/unmached/unreal/Unmatched/Source/Unmatched/S08/UI/UmHudPlayerPanel.cpp#L659) overlays the fallen heart at `X = Su + 2` directly onto the text column in table mode (`bSide == true`).
  2. **`ЗАВЕРШИТЬ БОЙ` / `Defend` buttons overlap `Журнал` (`Log`)** (proven on `hero-yennenga.png`): [`UmHudLayout.cpp:142,167`](file:///c:/Users/ren/WebstormProjects/unmached/unmached/unreal/Unmatched/Source/Unmatched/S08/UI/UmHudLayout.cpp#L142) places `Defend` at `Y=747..851` inside `Log` (`Y=712..912`).
  3. **Maneuver draft `Сбросить черновик` button clipped past right screen edge** (proven on `hero-invisible-man.png` bottom-right).


---

### UIBUG-019 — Heorot closed portable door did not sever ranged zone Line-of-Sight in UE5 `FS08BoardModel::SharesZone` (Discovered & Fixed during Post-Fix Verification)
- **Severity:** P1 (Heorot ranged attack parity)
- **Evidence:** During the 30-match post-fix regression tournament, after our newly added Heorot portable door UI closed a doorway live, Matches 17 (`tomoe-gozen vs the-wayward-sisters @ Heorot`) and 23 (`sherlock-holmes vs tomoe-gozen @ Heorot`) hit `ATTACK: Ranged attack: target must be adjacent or in the same zone as attacker` because UE5 `FS08BoardModel::SharesZone()` checked zone membership without mirroring backend `hasZoneLineOfSight()` (BFS over open, non-door-blocked links inside shared zones).
- **Fix:** Updated `FS08BoardModel::SharesZone()` in `unreal/Unmatched/Source/Unmatched/S08/S08BoardModel.cpp` to mirror backend `hasZoneLineOfSight()` whenever `!Mechanics.DoorState.ClosedDoorwayIds.IsEmpty()`. Verified with UE5 automation test `Unmatched.S08.Hud.Pending.UiTournamentFixes` + live 4-match Heorot/Sanctum re-run (`4/4 FINISHED`, `0` bugs, `0` rejections).

---

## Post-Fix Verification Status (ALL 19 Bugs Fixed & Verified)

| Gate | Scope | Result |
|---|---|---|
| Backend TypeScript build | `tsc --noEmit && nest build` | **PASS (0 errors)** |
| Backend Jest regression suite | 4 suites (incl. `ui-tournament-fixes.spec.ts`) | **216 / 216 PASS** |
| UE5 5.9 `UnmatchedEditor` build | Full C++/UMG build (`Win64 Development`) | **PASS (`EXIT=0`)** |
| UE5 Automation suite | `S08.Hud.Pending/Combat/Hand/Log/Panels + CoreAudit + BoardMechanics + MoveParity + S09` | **176 / 176 PASS (`EXIT=0`)** |
| Post-fix Real-UI Regression Tournament (QA `:3001`) | 30 matches: all 36 heroes, all 8 boards, all 15 previously non-finished matches, all bug triggers | **30 / 30 FINISHED (0 stalled, 0 crashed, 0 timeout, 0 `CARD-ART fallback`)** |
| Post-fix `UIBUG-019` Heorot/Sanctum Real-UI Verification (QA `:3001`) | 4 matches (`alice vs beowulf @ Heorot`, `tomoe-gozen vs the-wayward-sisters @ Heorot`, `sherlock-holmes vs tomoe-gozen @ Heorot`, `bruce-lee vs dr-jill-trent @ Sanctum Sanctorum`) | **4 / 4 FINISHED (`0` bugs, `0` rejections, `0` backend errors, `0` `CARD-ART fallback`)** |
| Production Docker `:3000` Live Real-UI Smoke | Rebuilt `unmatched-backend` (`GET /health` OK), live `alice vs beowulf @ Heorot` | **FINISHED (28 turns, seq=147, `0` bugs, `0` rejections)** |
| Visual PNG Inspection (`read_file`, 1920×1080) | Alice stance modal, vertical Heorot door stack, Sherlock `Элементарно` face-up defense, Tomoe `Узрите мой последний бой` face-up attack, mandatory NUMBER picker without Cancel, Dracula `Исполни мою волю` dimmed unselectable cards, `Доктор Ватсон 0/8` inline fallen heart | **ALL VISUALLY VERIFIED** |
