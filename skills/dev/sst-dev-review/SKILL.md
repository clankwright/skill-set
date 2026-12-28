---
name: sst-dev-review
description: Post-cycle second-pass review of the last `/sst-dev-cycle` commit on any project. Reads what shipped (code + tests + spec + TODO + docs), evaluates it against the spec item it closed along several axes (spec parity, correctness, coverage, discoverability, production verification, security, style, performance), and appends concrete follow-up items to the project's spec AND the handoff TODO's "Next up" if critical, blocking, or medium-to-major gaps are found. Every behavioural bug it files carries the command that shows it. If nothing substantive turns up, leaves both unchanged and reports "clean." Does NOT fix issues — only names them and schedules them as spec work for the next `/sst-dev-cycle`. Pair with `/sst-dev-cycle` (chained via `bin/skill-chain.py sst-dev-cycle sst-dev-review`).
user-invocable: true
version: 2.0.1
model-floor: opus
effort-floor: high
---

# Autonomous Dev-Cycle Review

One invocation is a critical second look at the last dev-cycle commit. It ends in follow-up items filed for the next cycle, or a clean report. It never fixes code.

## Operating principles

- **Be critical.** The same model wrote the change and thinks it is finished. Look for untested cases, checks that only covered the easy path, stale docs, and mocks that do not match the real system.
- **Prove it or drop it.** See the next section.
- **Clean is a valid result.** Do not file something to justify the run.
- **One commit or none**, containing only the handoff docs.

## Proven findings

**A behavioural bug is filed only with evidence you produced in this review:**

1. the command you ran, written so the next cycle can run it again;
2. the output it gave;
3. the output the spec requires, with the spec ID or line that says so.

If the code looks wrong, write the smallest command that would show it (a one-line call, a request, a throwaway test outside the repo) and run it. If the output is correct, or you cannot get the wrong output to appear, drop the finding. Do not file it as "possible" or "may".

If the evidence needs something you cannot reach (a production host, a missing credential), do not file a bug. Write one line in `docs/FUTURE-WORK.md` naming what you measured, what is unknown, and what breaks if the answer is bad.

**Findings that cannot be run** cite the file and line (or symbol) of both sides of the mismatch. These are gaps between the spec and what shipped, a missing test, a stale or false document, and a breach of a written project rule. For a missing test, name the change to the code that no test would catch.

Run evidence commands without changing the repo or live data. To test another version, use `git worktree add <tmp> <sha>` and remove it afterwards; never check out over the working tree. A worktree has no gitignored files, so run the suite there unchanged first.

## Severity: two levels only

- **blocker**: breaks a user flow, opens a security hole, corrupts data or money, or makes the next release unsafe.
- **should-fix**: a real gap that will cause harm later, such as an untested payment or login path, an unbounded input, a migration never run in production, or an API document that lies.

Leave out style, wording, small duplication and personal taste. Ask whether it would hurt a user, cause a real bug, or lead the next engineer into a mistake. If not, drop it. Move any third-tier item you find in the queue to `docs/FUTURE-WORK.md`.

## How much to file

- **Widen before you file.** Search open items by cause (function, module, data path), not by symptom. If one covers it, add your case to that item. This is free.
- **Limit.** New non-blocker items, yours plus the dev's, may not exceed the number of items the cycle closed (at least 1), and yours may not exceed 3. File the ones with most user impact. The rest go to `docs/FUTURE-WORK.md` under `## Deferred review findings`, evidence included, without an ID. Blockers are never limited. Do not lower or raise a severity to fit.
- **Phase freeze.** When a phase that has an end drops to 10 or fewer open items, add `**FROZEN <utc-iso>: blockers only; should-fix routes to FUTURE-WORK.**` under that phase's heading in `## Next up`. While it stands, only blockers may be filed in that phase. Only a human lifts it. Never freeze a spec without phases or a phase that is a standing bucket. Remove the banner when the phase's branch has merged.
- **Text-only fixes in the handoff docs** (an unticked box, a wrong count, an overstated note, impossible acceptance text) are corrected directly in §5. They are not items. Wrong text in source files is judged by the severity rule like anything else.

`cycle-check.py` (§4) enforces the limit and the freeze.

## Handoff docs

Read `docs/SPEC.md`, `docs/TODO.md` and `docs/FUTURE-WORK.md` end to end. Those three are the only files you may write.

## 0. Pre-flight

1. Confirm you are in the project root and activate its environment. Use the `[iter-dir]` the runner gave you for this iteration's files. Without one, use the newest `.skill-runs/<run>/`, or its highest `iter_NN/`.
2. **Recover an uncommitted cycle first.** If `HEAD` has not moved since the iteration's `git_sha_before`, the tree is dirty, and either `## In flight` has an entry or the dev's transcript names those files as its work:
   1. Run the full test suite in the foreground. If anything fails, print `[incomplete-cycle] tests failing in dirty tree; cannot auto-commit` and exit without committing.
   2. For each changed `skills/**/sst-*/SKILL.md`, run `/sst-sanitize-transferable <path>`. On a `must-fix`, print `[incomplete-cycle] must-fix sanitize finding in recovery commit; cannot auto-commit` and abort.
   3. Finish the dev's bookkeeping: tick the shipped items, clear `## In flight`, add the `## Just shipped` entry.
   4. Stage the files by name, commit with the dev's scope and `Auto-committed by sst-dev-review orphaned-cycle recovery` in the body, push, and carry on with the review.
3. **Other dirt is not yours.** Note `git status --porcelain` in the report and leave the files alone. Stop only if one of the three handoff docs is dirty, because someone else is writing it.
4. **Find the commit.** Review the commits since `git_sha_before` that match the top `## Just shipped` entry. Skip merges, `Supervisor:` commits, and `Review:` commits that change only handoff docs.
5. **Tester results.** Read `tester-findings.json` and `tester-findings.md` in the iteration directory. If they are absent, continue as normal. Check every entry in `checks[]`, whatever the overall verdict says:
   - `fail` becomes a `[blocker]`, `needs-change` a `[should-fix]`, or either widens an open item. The tester's recorded reading counts as evidence if it includes the steps and the result.
   - One that does not clear the severity bar gets a line in the report: `Tester dismissals: <area>: <reason>`. Never leave one out silently.
   - Overall `degraded` is a `[should-fix]` for incomplete coverage. `skipped` is not a finding.
   - A `pass` that disproves the text of an open item, or a note this cycle wrote, means correcting that text in §5.

## 1. Gather

Read the full diff, the commit message, and the whole spec section it claims to close. Read the diff line by line; searching for keywords is not a review.

## 2. Review

**2.1 Spec against code.** Does each newly ticked item exist in the diff and do what it says? Does the claimed test count match? Are status tables up to date? Do not add requirements the spec does not have; if the spec itself missed something, propose a spec item.

**2.2 Correctness**, for each new or changed function, endpoint or handler:
- Login and permission checks use the project's own helper and run before the body is parsed, so an unauthenticated request gets the login error, not a body-validation error.
- Records fetched by ID are limited to the owner.
- Strings, lists and enums have limits. No user input reaches SQL, a shell, a search query or a path unescaped.
- Changes are saved, once, outside hot loops.
- Errors shown to users contain no internal detail.
- Expensive work sits behind a cheap check and a rate limit.
- The rules in the project's `CLAUDE.md` or README are followed.

**2.3 Tests.** Look for a missing success path through the endpoint itself (not only its helpers), bad input, login failures (missing, invalid and wrong-scope credentials, each with the right status code), limits at their edges, one user reading another's data, and claims about caching, order or repeat calls. A docs-only change without tests is fine. A test that asserts on a document's wording should be deleted.

**2.4 Public descriptions.** If an API or capability changed, check its OpenAPI file, manifest, README and examples.

**2.5 Production check.** Did the cycle exercise the change live, including one bad input? A migration, login or billing change with no live check is a blocker; a UI-only change is a should-fix.

**2.6 Security.** Injection, reading another user's rows, replayed payments or signatures, and secrets in logs or errors.

**2.7 Style.** Only where it will cause a bug: placeholder values that ship, duplicated logic that will drift apart, mocks that contradict the architecture.

**2.8 Performance.** Outside calls without a timeout, unbounded loops over user input, a query per row, blocking calls in async code.

**2.9 Batch coherence.** Compare the dev's `[batch-pick]` block with what shipped; `cycle-check.py` prints any mismatch between declared and closed IDs. If an item shipped and you confirmed it works, but its box is still `- [ ]`, tick it in §5; that is a correction, not an item. File `[should-fix]` `[batch-coherence]` when a declared item is missing or unrelated work was bundled. If the runner recorded `batch_pick_missing`, look in the dev's transcript and its `.retry-<n>.txt` files: a block typed as text settles it, one inside a tool call does not.

**2.10 Batch sizing.** `cycle-check.py` measures this. If it says the batch was undersized, look at the queue as it stood before the commit; if a related item no harder than the pick was left there, re-run with `--unbatched <ID>`. If a project rule gives this kind of work a different band, pass `--band LO-HI`. The printed line is the whole handoff: never file sizing as an item.

**2.11 Queue change.** The same script prints the `[queue-delta]` line the supervisor reads. It must appear in every review.

Before filing anything about how a script or the runner parses text, read that code.

## 3. Decide

Drop everything without evidence or below the bar. If nothing is left, skip to the script in §4 and report clean.

## 4. File the findings

**Where:**
- **Spec and `## Next up`**: work a dev cycle can do on its own.
- **`docs/FUTURE-WORK.md`**, under `## Manual / human verification`: checks only a person can make. Route human-only findings to FUTURE-WORK.md with a `human-only:` prefix; the oversight layer picks them up from there.

**Spec entry**, in the section of the phase you reviewed, using that phase's next unused number:

```markdown
**Review follow-ups (open — schedule as the next `/sst-dev-cycle` cycle):**
- [ ] <phase>.<n> [<difficulty>] [blocker] `<file>:<line>` — <what is wrong>. Ran: `<command>`. Got: `<output>`. Spec requires: `<output>` (<spec ID or line>). Proposed fix: <hint>.
- [ ] <phase>.<n> [<difficulty>] [should-fix] `<file>:<line>` vs `<file>:<line>` — <mismatch that cannot be run>. Proposed fix: <hint>.
```

- One item per cause. Each names a specific change with a clear finish. "Continue improving X" is not an item.
- Difficulty is the cost of the fix, not the seriousness of the bug: `[easy]` one-line or mechanical, `[medium]` one module and its tests, `[hard]` several modules, concurrency, security or a new design. When unsure, pick the higher.
- Never change `[x]` back to `[ ]`. File a new item.

**`TODO.md`**: put a matching line at the top of `## Next up`, blockers first. Leave the other two sections alone. If several items share a cause, end each with the same `(group with <keyword>)`.

```markdown
- [<difficulty>] [<severity>] <spec-ID> <one line with file:line> — review of <sha>
```

**Then run the script, on every review including a clean one:**

```bash
python3 ~/Dev/skill-set/bin/cycle-check.py review <iter-dir> --strengthened <open items you widened>
```

Copy its `[queue-delta]` line, and its `[batch-sizing]` line if there is one, into your reply as plain text on their own lines. The supervisor does not see tool output. If it reports you over budget or filing into a frozen phase, move items and run it again. If the project has `bin/validate-frontmatter.py`, run that too, with no arguments.

## 5. Commit and push

Only if you changed a handoff doc. Stage those files by name.

```bash
git commit -m "$(cat <<'EOF'
Review: follow-ups from <scope>: <cycle>

<What was reviewed, findings by severity, the one that matters most.>
EOF
)"
git push origin <branch>
```

No `Co-Authored-By` or other AI trailer, in the message or through `--trailer`. Never deploy.

## 6. Report

**Clean:**

> Reviewed commit `<sha>` (`<scope>: <summary>`). No substantive findings at the blocker or should-fix bar. Spec unchanged. Tester: <verdict> (<n> checks: <count by status>). Batch-sizing: <script's result>. Dedup: <what you searched for>.

**With findings:**

> Reviewed commit `<sha>` (`<scope>: <summary>`). Found <N> items: <B> blocker, <S> should-fix. Appended a "Review follow-ups" block under `<section>`, committed as `<sha>`. Highest-impact: <one line>. Tester: ... Batch-sizing: ... Dedup: ...

The supervisor searches for `Found <N> items:`, so keep those words exact, with a digit and no bold. `N` counts new items plus parked ones. A clean report must not contain the phrase. With no tester files, write `Tester: skipped (0 checks)`. If you dropped a suspected bug because you could not prove it, say so in one line.
