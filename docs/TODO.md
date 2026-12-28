# skill-set TODO (handoff doc)

> Cross-cycle state. Every skill reads this on start and updates it on close. Three sections, in this order. Primary spec: `docs/SPEC.md`.

## In flight

<!-- nothing in flight -->

## Just shipped (last cycle)
- Scrub consuming-project names from tracked files: genericize docs/tests/HUMAN template example, drop tests that read proprietary ssp-* mirrors outside this repo (Sanitize: n/a) — by owner request at 2026-11-21T03:48:58Z
- Phase 71 (71.1-71.3): filing budget binds `filed + dev_filed <= max(1, closed)` across BOTH writers, dev cap tied to its own closures, freeze read per phase and never self-unset; 2 wrappers reconciled (Sanitize: must-fix=0) -- by owner request at 2026-09-15T17:55:57Z
- Phase 70 (70.1-70.3): `[queue-delta]` counts both queue writers via `dev_filed=`, `phase_open` re-counted not carried; 5 wrappers reconciled incl. tester cookie-channel + saved-session-reuse fixes (Sanitize: must-fix=0) -- by owner request at 2026-09-09T17:14:15Z
- Phase 69 (69.1-69.7): backlog-growth control across the dev loop, filing budget + phase freeze + `[queue-delta]` telemetry + supervisor §3.7 + manager digest bullet; 5 wrappers reconciled (Sanitize: must-fix=0, should-fix=3 applied) -- by owner request at 2026-09-08T17:58:33Z
- Phase 68 (68.1-68.3): [log-dir]/[iter-dir]/[iteration] injected into every skill prompt; --skill-args passthrough; executor spawns via skill-chain wrapper w/ rate-limit pause-resume (manager-bot spawn_executor, sst-supervisor 2.10.0 §5c); sst-executor 1.1.0 archives queue file at close-out only (Sanitize: must-fix=0) — by owner request at 2026-07-20T01:30:00Z
- docs: archive completed SPEC phases 46-67 to SPEC-DONE.md (SPEC.md has no active phases); move HUMAN.md H43.1 + H44.1 to ## Done (Sanitize: n/a) — by owner request at 2026-07-17T01:14:12Z
- 67.1: inline sanitize gate into sst-dev-cycle in-session (H43.1 option 1; Phase 66 catch reframed as generic backstop; mirrors reconciled to base 1.21.0; Sanitize: must-fix=0) — by owner request at 2026-07-17T01:02:25Z
- 66.1: runner commit re-prompt on incomplete-cycle before review handoff (H43.1 option 2; Sanitize: n/a) — by owner request at 2026-07-17T00:40:07Z
- 50.4: Widen OVERLOAD_TEXT_RE for resource_exhausted + Server error mid-response (Phase 50 backoff before supervisor) — by owner request at 2026-07-16T07:32:31Z
- Phase 65.2: gate post-iter `[totals after iter N]` behind `if looping:` (Sanitize: n/a) — by ssp-dev at 2026-07-14T02:28:24Z

<!--
  Append-on-close, newest first. Format:
  - <one-line summary> — by <skill-name> at <utc-iso>
  No commit SHA: a commit cannot contain its own hash, and amend-based
  workarounds produce stale references. Correlate entries to commits via
  `git log --oneline --grep '<keyword>'`. Older entries below retain their
  SHAs from the prior two-commit pattern; leave them alone, they're valid.
  Trim to the most recent 10 entries; older history lives in docs/SPEC.md
  phase blocks and `git log`.
-->

## Next up (queued for next cycle)

<!--
  One line per queued item. The next cycle picks the top item unless the spec says otherwise.
  Format:
  - <one-line description> — <reason/source: spec phase X.Y, supervisor verdict <sha>, manager directive, user message>
  Order: blockers/highest-impact first.
-->

- [hard] Skill-size control: add a per-skill word cap checked by `bin/validate-frontmatter.py`, and make `sst-supervisor` remove or merge text whenever an edit adds some; then cut the three largest dev-loop skills (`sst-dev-cycle` 19,475 words, `sst-supervisor` 16,175, `sst-dev-review` 14,646), testing representative tasks with and without the text and deleting what does not help. Keep safety, secrets, and sanitize rules unless code enforces them. Reason: user message 2026-12-28, pstack comparison (`/no-prose`); `sst-dev-cycle` was 3,710 words on 2026-05-03.
- [medium] Code before prose in `sst-supervisor`: when a mistake repeats, first try a check in the runner, validator, or tests, proven to fail on the real past mistake; edit skill prose only when no check can enforce it, and delete prose a check replaces. Reason: user message 2026-12-28, pstack comparison (`/correct`).
- [medium] Proven findings in `sst-dev-review`: every behavioral bug filed carries the command run, its output, and the output the spec requires; unproven ones are dropped. Findings that cannot be run (spec parity, docs) keep the file + line citation rule. Reason: user message 2026-12-28, pstack comparison (`/interrogate`).

<!-- From 2026-07-14T01-55Z review of Phases 61.3–64 since last Review (89f218b, 7b10693, 9b1e01d, 87c0ed7). -->

<!-- planner candidate tests-passing-fix (2026-06-25) resolved: the objectives.md pytest-path fix was applied directly in a live session; candidate removed, no dev-cycle pick needed. -->
