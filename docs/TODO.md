# skill-set TODO (handoff doc)

> Cross-cycle state. Every skill reads this on start and updates it on close. Three sections, in this order. Primary spec: `docs/SPEC.md`.

## In flight

<!-- nothing in flight -->

## Just shipped (last cycle)
- 72.8, 72.9: `bin/cycle-check.py` honours every answered trend, and the commit check accepts a deleted skill or a removed `.env` (Sanitize: n/a) — by ssp-dev at 2026-12-28T22:42:42Z
- Phase 72 (72.1-72.6): 5,000-word skill cap, `bin/cycle-check.py`, `sst-dev-cycle` / `sst-dev-review` / `sst-supervisor` cut from 50,296 to 7,248 words with old-against-new trials, checks before prose, proven findings (Sanitize: must-fix=0) — by ssp-dev at 2026-12-28T21:34:21Z
- Scrub consuming-project names from tracked files: genericize docs/tests/HUMAN template example, drop tests that read proprietary ssp-* mirrors outside this repo (Sanitize: n/a) — by owner request at 2026-11-21T03:48:58Z
- Phase 71 (71.1-71.3): filing budget binds `filed + dev_filed <= max(1, closed)` across BOTH writers, dev cap tied to its own closures, freeze read per phase and never self-unset; 2 wrappers reconciled (Sanitize: must-fix=0) -- by owner request at 2026-09-15T17:55:57Z
- Phase 70 (70.1-70.3): `[queue-delta]` counts both queue writers via `dev_filed=`, `phase_open` re-counted not carried; 5 wrappers reconciled incl. tester cookie-channel + saved-session-reuse fixes (Sanitize: must-fix=0) -- by owner request at 2026-09-09T17:14:15Z
- Phase 69 (69.1-69.7): backlog-growth control across the dev loop, filing budget + phase freeze + `[queue-delta]` telemetry + supervisor §3.7 + manager digest bullet; 5 wrappers reconciled (Sanitize: must-fix=0, should-fix=3 applied) -- by owner request at 2026-09-08T17:58:33Z
- Phase 68 (68.1-68.3): [log-dir]/[iter-dir]/[iteration] injected into every skill prompt; --skill-args passthrough; executor spawns via skill-chain wrapper w/ rate-limit pause-resume (manager-bot spawn_executor, sst-supervisor 2.10.0 §5c); sst-executor 1.1.0 archives queue file at close-out only (Sanitize: must-fix=0) — by owner request at 2026-07-20T01:30:00Z
- docs: archive completed SPEC phases 46-67 to SPEC-DONE.md (SPEC.md has no active phases); move HUMAN.md H43.1 + H44.1 to ## Done (Sanitize: n/a) — by owner request at 2026-07-17T01:14:12Z
- 67.1: inline sanitize gate into sst-dev-cycle in-session (H43.1 option 1; Phase 66 catch reframed as generic backstop; mirrors reconciled to base 1.21.0; Sanitize: must-fix=0) — by owner request at 2026-07-17T01:02:25Z
- 66.1: runner commit re-prompt on incomplete-cycle before review handoff (H43.1 option 2; Sanitize: n/a) — by owner request at 2026-07-17T00:40:07Z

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

- [medium] [supervisor] Update the three stale dev-loop `ssp-*` wrappers in the one consuming project where `bin/check-ssp-sync.py` (run from each project's root) reports drift, before that project's next chain run. They predate the 2.0.0 rewrites: the review wrapper adds retry transcripts to the MANIFEST token count, which counts a resumed session twice, cites base sections that no longer exist, and never runs `cycle-check.py review`. Edit them in place, commit nothing in that project, and keep its name out of this repo — supervisor verdict 2026-12-28T18-00-12Z
- [hard] [should-fix] 72.7 cut `sst-manager` (12,777 words), `sst-wiki-curator` (9,689) and `sst-tester` (8,747) to the 5,000-word cap, comparing old and new text on sample tasks — found in Phase 72; one skill per cycle is fine
- [easy] [supervisor] `bin/cycle-check.py supervise` should ask for a deep walk when a dev or review report has a line starting `**For the supervisor:**`, quoting it as the reason. A real run printed `Clean: no deep walk needed` although its review had handed over a skill defect that way (`01_ssp-dev-review.txt:44`). Prove it on that run, and on a clean one that must stay clean — supervisor verdict 2026-12-28T22-39-07Z

<!-- From 2026-07-14T01-55Z review of Phases 61.3–64 since last Review (89f218b, 7b10693, 9b1e01d, 87c0ed7). -->

<!-- planner candidate tests-passing-fix (2026-06-25) resolved: the objectives.md pytest-path fix was applied directly in a live session; candidate removed, no dev-cycle pick needed. -->
