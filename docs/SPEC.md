# skill-set SPEC

This is the master spec for the skill-set system itself. Each consuming project keeps its own `docs/SPEC.md` for its own work; this file governs the framework.

## Harness scope

The framework is harness-agnostic: a `Harness` abstraction in `bin/skill-chain.py` isolates the choice of agent runtime (which CLI to spawn, what command-line shape, what stream format). Two implementations ship today: `claude-code` (default) and `cursor` (`cursor-agent` CLI; Phase 58 finalized the live stream-json mapping). Additional harnesses (a cheaper Claude tier per Phase 19, a non-Claude binary like Goose per Phase 20, future Codex / Gemini / etc.) drop in by adding a `Harness` subclass. User-facing docs use harness-neutral terms ("agent", "harness", "skills directory"); the current default skills paths (`~/.claude/skills/` for globally-installed transferables, `<project>/.claude/skills/` for proprietary) come from the Claude Code harness and will be parameterized when a second harness lands. The layout is flat under the harness skills dir because Claude Code only discovers direct children; a nested segregation subdir (e.g. `skill-set/`) was tried and reverted after discovery broke.

## Primary concepts

### Skill-chain

A `.yaml` file naming a sequence of skills the chain runner executes in order. Same transferable/proprietary split as skills:

- **Transferable chains** live at `<repo>/chains/<name>.yaml`.
- **Proprietary chains** live at `<project>/.claude/chains/<name>.yaml`.
- A proprietary chain MAY name the transferable chain it instantiates via `transferable: <name>` (informational; no inheritance/override behavior in MVP, proprietary chains list their full skill sequence explicitly).

Frontmatter shape (validated by `schema/skill-chain.schema.json`):

```yaml
name: dev-cycle-with-review        # must match filename without .yaml
description: ...
version: 1.0.0
user-invocable: true               # default true
auto-supervisor: true              # default true
loop: 1                            # default 1; N>1 runs the sequence N times; 0 = until failure/Ctrl-C
loop-delay: 0                      # default 0; seconds to sleep between iterations
skills:                            # required, ordered
  - sst-dev-cycle
  - sst-dev-review
transferable: dev-cycle-with-review  # proprietary only
```

Invocation:

```bash
bin/skill-chain.py --chain <name>                  # resolves cwd/.claude/chains/ then repo/chains/
bin/skill-chain.py --chain <name> --loop 5         # override loop count at runtime
bin/skill-chain.py --chain <name> --loop 0         # loop until failure / Ctrl-C
bin/skill-chain.py <skill> [<skill>]               # ad-hoc, no chain file needed
```

When `loop != 1`, each iteration's artifacts land in a `<log-dir>/iter_NN/` subdir with its own `MANIFEST.json`; the top-level `MANIFEST.json` carries an `iterations: [...]` array summarizing each pass. For `loop == 1` the single-run flat layout is preserved unchanged, so existing tooling is untouched. A non-supervisor skill failure aborts the whole loop; Ctrl-C cleanly breaks out after the current skill finishes.

### Skill-set

A `(transferable, proprietary)` pair of `SKILL.md` files, linked via the `transferable:` field in the proprietary's YAML frontmatter:

```yaml
---
name: ssp-dev-cycle                  # proprietary; MUST differ from `transferable:`
description: ...
user-invocable: true
transferable: sst-dev-cycle          # transferable counterpart
---
```

Transferable skills don't back-link (1:N relationship). Validation: `schema/skill-set.schema.json` + the distinct-name check in `bin/validate-frontmatter.py`.

**Distinct-name rule.** A proprietary skill's `name:` MUST differ from its `transferable:`. Both install under the same harness skills directory (`~/.claude/skills/<name>/` for personal-global, `<project>/.claude/skills/<name>/` for project-scoped), so identical names would collide and `install-skills.sh` would silently clobber hand-edited proprietary content. Enforced by the validator; no opt-out.

**`sst-` / `ssp-` prefix convention.** All skill-set skills carry a framework-identifying prefix:

- Transferable skills (canonical, shipped here under `skills/`) use `sst-<base>`. Examples: `sst-dev-cycle`, `sst-linkedin-easy-apply`, `sst-sanitize-transferable`.
- Proprietary counterparts use `ssp-<base>`. Examples: `ssp-dev-cycle`, `ssp-linkedin-easy-apply`. They declare `transferable: sst-<base>` in frontmatter.

Project-scoped proprietary MAY substitute a project-name prefix when tightly coupled to one codebase (e.g. `myproject-dev-cycle`); that also satisfies the distinct-name rule. The `ssp-` default is preferred for portability. The prefix makes it visible at a glance which skills came from this framework and on which side of the split, and keeps unrelated user-authored skills cleanly separable.

**Skill length and checks (Phase 72).** A SKILL.md may have at most 5,000 words. Skills that were already longer are held at their size in `SKILL_WORD_CAPS`, which may only go down. A rule a script can check belongs in a script (`bin/skill-chain.py`, `bin/cycle-check.py`, `bin/validate-frontmatter.py`, `tests/`), proven to fail on the real mistake, and its prose is then deleted. No test may assert on a document's wording.

**Scopes.** Two canonical homes for proprietary skills:

1. **Project-scoped** at `<project>/.claude/skills/<name>/` discovered only when the harness runs in that project. For skills specialized to a single codebase.
2. **Personal-global** at `~/.claude/skills/<name>/` discovered from any directory. For skills specialized to the user's identity, tooling, or config (e.g. `ssp-linkedin-easy-apply` carrying a resume path + salary floor). Because `install-skills.sh` only touches names defined in this repo's `skills/`, `ssp-*` skills are never overwritten when the transferable counterpart is bumped.

### Handoff docs

Every project keeps two canonical files (`docs/SPEC.md`, `docs/TODO.md`) read by every skill on start and updated by every skill on close. See `templates/`.

**HUMAN.md invariant (Phase 54).** A third optional handoff file, `docs/HUMAN.md` (the human-only-blocker channel), is owned exclusively by the oversight layer: ONLY `sst-supervisor` and `sst-manager` (plus their proprietary mirrors) may read or write `docs/HUMAN.md`. The execution layer (`sst-dev-cycle`, `sst-dev-review`, `sst-tester`, and their mirrors) neither consults nor appends to it; blocked-item pick-gating is re-homed to the manager and the phase-completion branch-setup handoff to the supervisor.

`SPEC.md` shape: long-lived, phase checklists with `- [ ]`/`- [x]`. Closed phases are compressed to a 1-paragraph context + a tight bulleted change log (one line per item); consuming projects keep them inline until the file grows unwieldy, at which point closed phases are archived to `docs/SPEC-DONE.md`. Phases that drift toward novella-length should be compressed back; git history + TODO `Just shipped` carry the detail.

`TODO.md` shape (three sections):
```markdown
## In flight
- [<skill> @ <utc>] <one-line>

## Just shipped (last cycle)
- <one-line> by <skill> at <utc>

## Next up (queued for next cycle)
- <one-line> reason / source
```

Skill contract (codified in transferable preambles):
1. Read both docs end-to-end before any other action.
2. Pick from `TODO.md` "Next up" if non-empty, else next unchecked item in `SPEC.md`.
3. Write a single "In flight" line at start; rewrite (don't append) as work narrows.
4. On close: move "In flight" → "Just shipped" (no commit SHA, a commit cannot contain its own hash; correlate via `git log --oneline --grep`); append any new work to "Next up"; trim "Just shipped" to last 10.
5. Both docs commit in the same commit as the code change.

### Run log

Each chain invocation writes to `<project>/.skill-runs/<UTC>_<chain-name>/`:

- `MANIFEST.json` chain name, harness, skill list, exit codes, durations, model, token usage, git SHA before/after.
- `<i>_<skill>.jsonl` raw stream events emitted by the harness (one JSON object per line).
- `<i>_<skill>.txt` prettified, ANSI-stripped transcript.
- `supervisor_verdict.md` appended at end of chain (when supervisor runs).
- `proposals/<skill-name>.patch.md` proposed `SKILL.md` rewrites (proprietary or transferable).

### Sanitization (transferable proposals only)

Before writing a transferable proposal, the supervisor invokes the `sst-sanitize-transferable` skill, which scans the draft against `templates/sanitization-guidance.md` (rubric) and the per-project banned-terms list maintained by the proprietary supervisor. Sanitization is judgment-based, an LLM pass, not regex. Any `must-fix` finding aborts the write; the lesson stays in the proprietary proposal only. Every transferable proposal carries a `Sanitization checklist:` footer the sanitize skill generates and the human reviewer fills in; CI rejects PRs without a complete footer. Invocation mechanics are caller-specific (Phase 67): the supervisor invokes the skill via the Skill tool; `sst-dev-cycle` §3 reads the same SKILL.md and follows its Process in-session (no sub-invocation, per H43.1 option 1). The gate is the rubric walk + the findings artifact, not the Skill-tool call.

## Phases

> Completed phases live in [docs/SPEC-DONE.md](SPEC-DONE.md); deferred phases live in [docs/FUTURE-WORK.md](FUTURE-WORK.md). Active phases live below.

### Phase 72 -- shorter skills, checks before prose, proven findings (2026-12-28, user-directed)

The three dev-loop skills had grown to 50,296 words together (`sst-dev-cycle` was 3,710 on
2026-05-03), mostly from a paragraph added after each mistake. The added text did not stop the
mistakes: 102 of 321 commits touching `docs/TODO.md` broke the timestamp or 10-entry rule. Those
rules are now code, and the skills are 7,248 words together.

- [x] 72.1 [medium] `bin/validate-frontmatter.py`: 5,000-word cap per skill, existing exceptions held at their size, and `--no-growth <git-ref|file>`. It failed on all three old skills and on the real growth of `sst-dev-review` (10,586 to 14,646 words).
- [x] 72.2 [hard] `bin/cycle-check.py` (new, read-only): `commit`, `review` and `supervise` replace the bookkeeping, batch-sizing, backlog and trend prose. On past runs it corrects a real review that reported 230k for a dev that used 90k, and it finds the two commits in this repo titled `Review:` that changed more than handoff docs (`6e17c43`, `4e23355`), which a review would have skipped.
- [x] 72.3 [hard] `sst-dev-cycle` 2.0.0, `sst-dev-review` 2.0.0 and `sst-supervisor` 3.0.0 rewritten; safety, secrets and sanitize rules kept. `sst-manager` 2.5.1 reads the new `Backlog:` line. Tests that only asserted skill wording were deleted.
- [x] 72.4 [medium] `sst-supervisor`: a repeated mistake gets a check first, proven on the real past case; text only where no check can enforce the rule, and never longer. Its write access now includes the three scripts above, `tests/` and `docs/TODO.md` in the base repo.
- [x] 72.5 [medium] `sst-dev-review`: a behavioural bug is filed only with the command run, its output and the output the spec requires. Findings that cannot be run cite file and line.
- [x] 72.6 [easy] `sst-dev-cycle`: the `[batch-pick]` and `[picked-difficulty]` lines moved from the start of the cycle to the final report. Asked for mid-task they were missing in 4 of 4 trials, with old and new text; in the final report they appeared in 3 of 3.
- [ ] 72.7 [hard] [should-fix] Cut `sst-manager` (12,777 words), `sst-wiki-curator` (9,689) and `sst-tester` (8,747) to the 5,000-word cap, comparing old and new text on sample tasks as in Phase 72, and delete their `SKILL_WORD_CAPS` entries.

**Review follow-ups (open — schedule as the next `/sst-dev-cycle` cycle):**
- [ ] 72.8 [medium] [should-fix] `bin/cycle-check.py:423` — `Trend answered: <name>` is honoured only for `sizing-total` and `backlog-flat`; `stuck-item`, `phase-done` (earlier-run form), `sizing-streak` and `backlog-growth` never read it, so an answered one fires again on later iterations, up to the whole 20-iteration window, and forces a deep walk each time. Ran (from `tests/`): `python -c "import tempfile,pathlib,test_phase72 as t; b=pathlib.Path(tempfile.mkdtemp()); (b/'docs').mkdir(); (b/'docs/SPEC.md').write_text(t.OPEN); d=t.runs(b,3,review=t.GOOD); (d/'supervisor_verdict.md').write_text('Trend answered: stuck-item\n'); print(t.supervise(b,t.iteration(b,'r03',1,review=t.GOOD,dev=t.BATCH.replace('7.1','7.9'))))"`. Got: `- stuck-item: 7.1 was the first pick 3 times and is still open` and `Deep walk needed: a trend fired`, though r03 picked another item. Spec requires: `Clean: no deep walk needed` (`sst-supervisor` §3.7: the line is used "to avoid raising the same evidence again"). Proposed fix: count only samples newer than the answer for every trend that a verdict can answer, and let `backlog-growth` fire again only on a fresh streak; one test per trend.
- [ ] 72.9 [easy] [should-fix] `bin/cycle-check.py:151` — `commit` treats a deleted transferable skill as an edited one, so a commit that removes a skill cannot pass: it demands a sanitize report, and crashes if one is there. Ran, on the real commit that removed two skills: `git worktree add --detach /tmp/del 5dac81c && cd /tmp/del && git reset -q --soft HEAD^ && python3 ~/Dev/skill-set/bin/cycle-check.py commit`. Got: `skills/outreach/sst-contact-researcher/SKILL.md: no sanitize report newer than the edit`, and the same for `sst-outreach-writer-editor`; with a report file beside the deleted skill, `FileNotFoundError` from `stat()`. Spec requires: neither line, since a report is needed "for each edited skill" (`sst-dev-cycle` §7) and a deleted one has no text to scan. Proposed fix: skip staged deletions (`git diff --cached --diff-filter=d`) for this check, with a test for both cases.

Trials: each skill ran on a small planted project with the old text and the new, in a sandbox, on Opus
at high effort. This is a small sample on one project per skill, so it shows no obvious loss, not
equivalence.

| Skill | Old: runs, mean cost | New: runs, mean cost | Result |
| :--- | :--- | :--- | :--- |
| `sst-dev-cycle` | 2, $0.86 | 5, $0.61 | Same fixes in all: batch, wrong key in the spec corrected, leftover file kept out, one commit. |
| `sst-dev-review` | 2, $0.76 | 4, $0.58 | All found the planted bug and none filed the decoy. All new runs gave command, output and required output. The first two new runs parked an unticked box instead of ticking it; after a text fix the next two ticked it. |
| `sst-supervisor` | 2, $2.66 | 2, $1.43 | Old edited prose twice in both runs. New wrote a check for the real case; the first run could not apply it because the suite already had failures, so that rule was relaxed. A third new run pushed its check, then hit the account usage limit before writing a verdict. Both old runs also noticed an unrelated bug in the project; the new runs did not mention it. |

Sanitize gate: 0 must-fix on all four transferables.

### Phase 71 -- the filing budget binds the SUM of both writers, and freeze is read per phase (2026-09-15, owner-directed)

Phases 69 and 70 bounded each queue writer separately and instrumented the result. A 10-iteration run
then demonstrated that this bounds nothing: every iteration was individually compliant on BOTH stages,
12 items were closed, and the active phase still grew from 4 open to 6. Nobody broke a rule. The rules
did not add up to the property they were written for, which is the failure mode worth recording, since
the instrumentation was correct throughout and reported the growth faithfully while the control did
not prevent it.

The same run also showed freeze failing twice over: a `FROZEN` banner left under a CLOSED phase's
subsection was read as governing the ACTIVE phase (two iterations reported `frozen=yes` for a phase
with no banner), and the flag then fell back to `no` on its own, which the contract never permitted.

- [x] 71.1 [medium] `sst-dev-review` (1.41.0): the budget inequality becomes
  `filed_non_blocker + dev_filed <= max(1, closed)`. The dev commits first, so its count is readable
  before the review files; an unresolvable `dev_filed` is treated as having spent the whole allowance
  rather than as zero, so an unknown cannot buy headroom.
- [x] 71.2 [medium] `sst-dev-cycle` (1.78.0): the dev's own cap becomes `min(2, max(1, closed))`,
  tied to what its own commit closed. The flat cap of 2 it replaces let a cycle closing one item file
  two, so the dev alone grew the phase and the review's subtraction could never bring the total below
  the dev's number.
- [x] 71.3 [medium] `sst-dev-review` (1.41.0): the freeze banner is matched to the subsection of the
  phase named in `phase=`, a banner under any other phase's subsection is invisible, `frozen` may
  never fall from `yes` to `no` without human action (a disagreement with the prior sample is a
  finding about the earlier reading), and a phase's banner is struck when its branch merges so no
  later phase can inherit it.

Consuming-project dev + review wrappers reconciled. Sanitize gate: 0 must-fix,
0 should-fix, 0 nit on both transferables. The stale banner that caused the cross-phase read was
struck in the consuming project.

Tests: none added; all changes are skill prose. `bin/validate-frontmatter.py` and
`bin/check-ssp-sync.py` clean across all three consuming trees.

### Phase 70 -- backlog telemetry counts BOTH queue writers (2026-09-09, owner-directed)

Phase 69's first real run instrumented three iterations and its own supervisor found the metric
under-counting: `[queue-delta]` sampled the review's filings only, so the dev stage's items were
invisible to the growth triggers and a growing queue could read as flat. The same run also emitted
two identical `phase_open` readings across iterations that closed items, i.e. a carried-forward
value where a fresh count was required.

- [x] 70.1 [medium] `sst-dev-review` (1.37.0): `[queue-delta]` gains `dev_filed=`, with `?` for an
  unresolvable dev term so a false zero is never recorded; `phase_open` must be RE-COUNTED from the
  spec at write time, never carried forward and never derived arithmetically from the stage's own
  deltas, since it is the field the flat-backlog trigger keys on.
- [x] 70.2 [easy] `sst-dev-cycle` (1.74.0): the dev's close report ends with a countable
  `filed this cycle: <ids|none>` plus `parked: <n>` line, in assistant-visible text, so the review
  can populate `dev_filed=` without diffing.
- [x] 70.3 [medium] `sst-supervisor` (2.26.0): §3.7's net-growth streak scores
  `filed + dev_filed - closed`; `?` and pre-field samples are unresolved rather than zero; the
  flat-backlog trigger re-runs the `phase_open` count for the current iter before counting its
  sample, and a stale reading is a receipt error against the review skill.

Consuming-project wrappers reconciled: dev-review, dev (also gained a re-measure rule
for inherited environmental blockers, after a dev routed around a DB outage the user had fixed inside
that dev's own run window), supervisor, tester (saved-session reuse is
now explicitly the intended design per owner directive; a stale state is re-signed in-stage instead of
degrading; cookie values may never reach a tool argument, after a run wrote 20 live-cookie references
into its own raw logs), `ssp-manager` 1.2.0 (this repo's own wrapper, previously missed and behind its
base). Sanitize gate: 0 must-fix, 0 should-fix, 0 nit across all three transferables.

Tests: none added; all changes are skill prose. `bin/validate-frontmatter.py` and
`bin/check-ssp-sync.py` clean, the latter across all three consuming trees.

### Phase 69 -- backlog-growth control: filing budget, phase freeze, queue-delta telemetry (2026-09-08, owner-directed)

A consuming project measured its own queue and found the review stage filing items faster than the
dev stage closed them: 46 new IDs across 21 iterations against ~1.9 closed per iteration, an active
phase parked at ~60 open for a week, a quarter of it polish at a third severity tier, and a third of
it prose corrections to earlier items' own notes. No individual review was wrong; the severity bar
gates whether a finding is REAL and nothing gated how many became QUEUE ITEMS, so the backlog tracked
the loop's observation rate instead of its defect count and the phase could never be finished or merged.

- [x] 69.1 [medium] `sst-dev-review` (1.36.0): filing budget (`filed_non_blocker <= max(1, closed)`,
  ceiling 3, blockers exempt and uncapped), overflow routed to `docs/FUTURE-WORK.md` with evidence
  intact, mandatory dedup receipt, and the two-severity bar restated as binding every writer of the
  queue rather than only this stage.
- [x] 69.2 [medium] `sst-dev-review` (1.36.0): phase freeze. At `phase_open <= 10` (or on a human
  declaration) a phase accepts only `[blocker]` items; the banner is written into the phase's
  `## Next up` subsection so later stages read state instead of re-deriving it. Inert, with a
  `phase=none` path, in a project whose spec has no phase structure.
- [x] 69.3 [easy] `sst-dev-review` (1.36.0): a finding whose entire remedy is prose in the three
  handoff docs is an in-place §5 edit, never a queue item; tracked-source prose stays on the wrong
  side of that line and is judged against the severity bar as before.
- [x] 69.4 [medium] `sst-dev-review` (1.36.0) §2.11: `[queue-delta]` machine line, emitted
  unconditionally every iteration, plus its mandatory §6 receipt clause.
- [x] 69.5 [medium] `sst-dev-cycle` (1.73.0): the dev's own filing rules reconciled to the same
  contract (two severities, at most 2 new IDs, freeze honored), because a queue two stages write and
  only one is rationed on is not rationed at all. A FROZEN phase stays fully pickable.
- [x] 69.6 [hard] `sst-supervisor` (2.25.0) §3.7: backlog-growth detection. Aggregates
  `[queue-delta]` samples over §3.5.1's trailing window; net-growth streak (N=5), flat-backlog
  window (M=8), freeze-eligibility, and a draining override (K=10); responds with one prose
  refinement, a freeze routed to manager-notes, or escalation to HUMAN.md when the growth survived a
  prior response. A missing sample is a finding, never an imputed zero. Hoisted into the §0.5
  fast-path so it keeps firing on clean iters.
- [x] 69.7 [easy] `sst-manager` (2.5.0): per-project backlog reading in §2 and a mandatory
  `Backlog:` line in the digest's STANDING section, promoted to `NEEDS YOU` after two consecutive
  growing ticks (the point at which no autonomous stage can fix it).
- [x] 69.8 [easy] `templates/SPEC.md` + `templates/FUTURE-WORK.md`: two-severity rule and bounded filing rate documented in the spec template; new `## Deferred review findings` section defined in the FUTURE-WORK template as the overflow destination the review writes to.

Consuming-project wrappers reconciled in the same pass: dev-review, dev, supervisor, and two
manager wrappers (the two managers were
also behind their base before this change). Sanitize gate: 0 must-fix across all four transferables;
3 should-fix found and applied (undeclared caps, phase-structure assumption).

Tests: none added. Every change is skill prose; `bin/validate-frontmatter.py` and
`bin/check-ssp-sync.py` both clean.

### Phase 68 — log-dir prompt handoff + rate-limit-safe executor spawns (2026-07-20, owner-directed)

Root cause of three consecutive supervisor escalations: the runner's `[log-dir]` startup print goes
to its own stdout, which no skill subprocess can see, so every skill guessed its run dir via
`ls -dt .skill-runs/*/` (iter-4 dev fabricated a standalone run dir; tester followed; review lost
the MANIFEST). Separately, executor spawns were bare `claude --print` — a session-limit hit killed
the batch instantly and an early queue-file archive reported it falsely processed.

- [x] 68.1 `run_iteration` injects `[log-dir]` / `[iter-dir]` / `[iteration]` into every skill's
  invocation prompt via `extra_prompt` (prompt is the only channel into a skill).
- [x] 68.2 `--skill-args` passthrough (single-skill runs): argument-taking skills run under the
  wrapper's rate-limit pause-and-resume. `manager-bot.py spawn_executor` and `sst-supervisor` §5c
  (2.10.0) both spawn the executor via `skill-chain.py … --skill-args … --on-rate-limit pause`
  (supervisor detached with `nohup … &`).
- [x] 68.3 `sst-executor` (1.1.0) archives its queue file at close-out only, both modes — the
  un-archived file is the crash-safety marker that keeps a dead batch re-dispatchable.

Tests: `tests/test_phase68.py` (8).
