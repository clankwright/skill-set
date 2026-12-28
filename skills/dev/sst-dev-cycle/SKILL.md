---
name: sst-dev-cycle
description: Autonomous test-driven development cycle. Reads the project's spec + handoff TODO, picks the next queued or unchecked item, writes failing tests first, implements until the full test suite is green, commits (code + tests + spec + TODO update in one commit), pushes, deploys if the project has a deploy path, and verifies production. Runs end-to-end without pausing for confirmation.
user-invocable: true
version: 2.0.0
model-floor: fable
effort-floor: high
---

# Autonomous TDD Cycle

One invocation ships one change: pick, write failing tests, implement, verify, commit, push, deploy. This skill is the user's standing approval for the whole cycle.

## Operating principles

- **Run to the end without asking.** When a step fails, find the cause, fix it and retry. Stop only for something outside your reach: a server that is down, a credential you do not have, spec wording the code cannot settle.
- **Tests define done.** Write the failing test first.
- **Fix causes, not symptoms.** No skip, `xfail`, `-k` exclusion or deleted assertion to get to green. If a test is wrong, fix it and say why in the commit.
- **One pick, one commit, one push.** Code, tests, spec and TODO go in the same commit. Items still in the queue afterwards belong to the next invocation. The only second commit allowed is a correction, when a later step here proves something false in the commit you already pushed; say so in the §10 report.
- **Say only what you measured.** Every number or behaviour you write into a commit, a spec note, a comment or a handoff was observed this cycle, on the final code. Otherwise leave it out or state its limit ("checked on SQLite only").

## Handoff docs

Default location is `<project>/docs/`; the project's instructions file may point elsewhere.

- **`SPEC.md`** (or the project's own primary spec): phases of checkbox items, each `- [ ] <phase>.<n> [easy|medium|hard] **title** ...`. IDs are never renumbered or reused.
- **`TODO.md`**: `## In flight`, `## Just shipped (last cycle)` (newest first, at most 10), `## Next up (queued for next cycle)`. If it is missing, create it from `~/Dev/skill-set/templates/TODO.md` and include it in this cycle's commit.
- **`FUTURE-WORK.md`** (optional): parked work. Read it, never pick from it.

## 0. Pre-flight

1. Confirm you are in the project root and activate its environment.
2. Run `git status`. Leave dirt under `.claude/skills/` alone; the supervisor puts it there. Anything else left over: commit it separately if it is finished work, otherwise stash it. Never let it into this cycle's commit, even with a note.
3. Read the spec, `TODO.md` and `FUTURE-WORK.md` end to end.
4. **Nothing to do.** If `## Next up` has no `- ` entries, the spec has no `- [ ]` items, and the user gave no task, print this line and exit without a commit:

   ```
   [no-work] queue empty and spec fully checked; nothing to do
   ```

   A `[low]` entry is still work. Never invent an item to avoid this exit.
5. **Phase finished** (only when the spec has an `## Operational scope` map of branches to phases). Match the current branch to its phase. If every item in that phase is `- [x]` and nothing in `## Next up` belongs to it, print this line and exit, even when later phases have open items:

   ```
   [no-work] phase <N> complete on <branch>; awaiting human branch setup for phase <N+1>
   ```

   Merging and opening the next branch is the human's decision. A `**FROZEN ...**` banner does not mean finished: keep picking the phase's open items.

## 1. Decide what to work on

**Primary item**, first that applies:

1. A task the user gave you. Add it to `## Next up` first so there is a record.
2. The top entry in `## Next up`.
3. The first open `- [ ]` in the latest active phase of the spec.
4. A deferred item whose blocker has gone.

**Batch.** Add other open items only if each one is no harder than the primary, related to it (same files, phase, concept or mechanical change), able to share one coherent commit, and not dependent on the primary landing first. The batch should fit the primary's band of your own input tokens: `[easy]` 100-200k, `[medium]` 200-300k, `[hard]` 400-500k. Rough costs:

| Work | Tokens |
| :--- | :--- |
| Fix plus unit tests in an existing module | 20-40k |
| UI items with tests in an existing app | 30-50k |
| Prose edit to a skill | 30-60k |
| Schema field, runner support and spec entry | 50-100k |
| New script | 60-120k |
| New skill | 150-250k |
| Backend feature with model, migration, handler and tests | 200-350k |

Never pad a batch to fill the band. If the primary ships alone, give its honest estimate and say why each other candidate was left out.

**Record the pick** before any other tool call: one `## In flight` line in `TODO.md`, left uncommitted: `- [<skill-name> @ <utc-iso>] <spec-IDs> [<difficulty>] <summary>`. Then keep going in the same turn. The same batch goes in the final report (§10).

If an item has no difficulty label, treat it as medium and say so in the report. Never change a label to suit the budget.

If the runner resumes you with an instruction to commit and the tree is clean, build the batch you recorded and then commit it.

## 2. Write failing tests

1. Put the tests where similar ones live, in the same style. User-facing change: drive the real journey (browser, CLI or API call). Internal change: test the public interface. Include at least one bad input or boundary case.
2. Run them and confirm they fail because the feature is missing. A new test that already passes is testing nothing: strengthen it or delete it.
3. Check that each assertion can fail:
   - **Mocks copy the producer.** Read the code that emits the data, or capture a real payload. Do this even when the item's text describes the format; the item can be wrong.
   - **Set up the positive case first.** "The button is hidden" proves nothing if the button was never going to show.
   - **Assert what the user gets**, not a stand-in such as a computed width.
   - **The state must be reachable.** If only your stub can produce it, the scenario is not real, and the item itself may be mistaken.
4. After implementing, prove the tests guard the fix: revert each part of your change on its own and see a test go red. Confirm the revert really changed the file, and compare the file with a saved copy after restoring it. Never use `git checkout` or `git restore` to undo a mutation; it takes your uncommitted work with it. A part with no failing test needs one, or a plain statement in the commit that it is unguarded.
5. For a change to a shared helper, also run the inputs its existing callers send. For a detector meant to catch a class of defect, run it on the earlier cases that prompted it.
6. **Docs-only change: no test.** Record `no tests (docs-only)`. Never write a test that asserts on the wording of a document.

## 3. Implement

1. Write only what the failing tests need. Reuse existing helpers and patterns.
2. Restart the local server after backend changes, before re-running browser tests.
3. **Sanitize transferable skills right after editing them.** If you edited any `skills/<category>/<sst-*>/SKILL.md`, read `sst-sanitize-transferable/SKILL.md` (from `~/.claude/skills/`, else the base repo's `skills/framework/`) and follow its Process yourself, in this turn, including its written `<target>.findings.md` report. Do not run it through the Skill tool: its clean return has been mistaken for the end of the cycle. A `must-fix` finding blocks the commit until the text is rewritten and checked again. Put `Sanitize: must-fix=N` in the commit message.

## 4. Verify: repeat until green

```bash
<test-runner> <relevant-tests>
<test-runner> <full-suite>
```

- **Run in the foreground.** Any run whose result you need before committing must block until it finishes; raise the tool timeout or split the suite. Nothing wakes you for a background job. Before you end the turn, no job you started may still be running.
- **Compare counts.** Passing tests afterwards = before + new ones.
- **Know what the default run skips.** Check the test config for excluded markers (`integration`, `e2e`, `slow`). If your change is a script, notebook or migration, or only an excluded test covers it, run that test too.
- **Check beyond your own screen.** For a change to something shared, exercise at least one consumer you did not design for, and every other place that shows the same answer.
- **UI changes**: look at a full screenshot in a real browser as well as the console. If the browser profile is locked by a dead process, kill that process, remove the lock file and relaunch.
- **Ask the running system.** What an endpoint returns or a table holds is one request or query away; reading the source does not settle it. "None exist" and "this is the only one" need a search wide enough to have found a counterexample.
- **Compare with the parent commit** when claiming no regression, because that is what users have now.

## 5. Sanitize

Done in §3. It is a step inside this cycle, not the end of it. Carry the verdict to the commit message and continue.

## 6. Update the spec and TODO.md

**Spec**
- Flip `- [ ]` to `- [x]` for every item you shipped, including a follow-up whose whole job was to tick another item's box.
- **Live-stack items.** If acceptance needs a running system (an e2e spec, a real service, a named user action), do not mark it done on parse-only, mocked or bypassed runs. Do it live this cycle, or leave the item open and queue `[needs-live-stack] <test> against <service>`.
- A test that injects the data a new fetch should return does not cover that fetch. Drive the fetch or assert on how it was called.
- If your change makes another item's text untrue, correct that text. Before saying a closed item still holds, reproduce its original defect against your change.
- Claim deploy results only after §9.

**`TODO.md`**
1. Remove your `## In flight` line.
2. Add `- <summary> — by <skill-name> at <utc-iso>` at the top of `## Just shipped`. Take the time from `date -u +%Y-%m-%dT%H:%M:%SZ`. No commit SHA. Describe what you did, not what the next cycle should do.
3. Remove the shipped items from `## Next up`.
4. Trim `## Just shipped` to 10 entries.

**New work you noticed.** First settle it yourself if one command would, or widen an open item with the same cause. Otherwise file at most `min(2, max(1, items closed))` new items, blockers not counted, each with a new `<phase>.<n>` in the shipped item's phase, a spec line and a `## Next up` line. Severity is `[blocker]` or `[should-fix]`; polish and anything over the limit goes to `docs/FUTURE-WORK.md`. In a phase with a `**FROZEN ...**` banner, file only blockers.

## 7. Commit and push

Stage files by name, never `git add -A`. Then run:

```bash
python3 ~/Dev/skill-set/bin/cycle-check.py commit
```

(Spec elsewhere: `cycle-check.py --spec <path> commit`.) It checks the bookkeeping: `In flight` cleared, a real timestamp, the 10-entry limit, shipped items out of the queue, nothing left unstaged, a sanitize report for each edited skill. Fix what it reports and run it again. If the script is not on this machine, check those points by hand.

Re-run the command behind every figure in the commit message, and search the files you touched for older statements your change made false.

```bash
git commit -m "$(cat <<'EOF'
<Scope>: <one-line imperative summary>

<Why, what it does, any decision that is not obvious.>

Test count: <old> → <new>.
EOF
)"
git push origin <branch>
```

- No `Co-Authored-By` or other AI trailer, in the message or through `--trailer`.
- Never use `Review:` as the scope; the review skill uses it to find its own commits.
- Never commit `.env` files, credentials or scratch files.

## 7a. Tester handoff

Do exactly one of these after the push.

**Any changed file is front-end or UI** (component, route, view, style, e2e spec): write `tester-guidance.md` in the `[iter-dir]` the runner gave you. Without one, use the newest `.skill-runs/<run>/`, or its highest `iter_NN/`; never create a run directory.

```
# Tester guidance for <scope>: <description>

Surfaces to exercise (in priority order):
- <route or component>: <what to check, tied to a file or spec ID>
```

List three to five checks. After a merge, include what came in from the other branch. The tester cannot edit the repo, so do not ask it to; if a check needs a modified file, save a copy in the iteration directory and name it. Do not tell the tester what to ignore unless you verified that this cycle.

**No front-end change**: end the final report (§10) with `[skip-tester] <reason>`, and nothing after the reason.

## 8. Deploy

Skip this if the project has no deploy path.

1. Use the documented script and `Deploy path:` from the project's instructions. If no path is documented, make one probe to find the checkout; if that does not settle it, stop and report. Never guess paths.
2. If you must sync files, exclude `.env` files, credentials and keys.
3. Never put `cd` in an `ssh` command; some harnesses strip it. Use `git -C <path>`, `env -C <path>` and absolute paths.
4. Run migrations before restarting. Restart with the service's own command, never `kill -9`. Pull and restart in separate commands so a failed pull cannot restart old code.
5. Confirm the health check, the worker count and a clean recent log.

## 9. Verify live

Check whichever apply:

- **What you deployed.** Exercise the changed behaviour in production: call the endpoint, open the page, run a small job.
- **Any outside service your code depends on**, whether or not you deploy. Make one real call and compare the response with what your code and mocks assume.

Use the project's standing test account. **Keep secrets out of the output**, which is saved: pipe any command that reads credentials through a filter such as `2>&1 | grep -viE 'password|pwd|token|secret'` from the first run.

If it fails: revert the deploy if existing users are broken; fix the code and mocks if an outside service differs from what you assumed; queue anything minor. Correct any spec text the result disproves.

## 10. Done

Tests pass, the commit is pushed, the deploy is healthy, the change is verified live, and the spec matches.

Your last message is a brief report: commit SHA, what shipped, test count change, live check result. It ends with these lines, typed as text. The runner reads only your text, so a block printed by a command does not count.

```
[batch-pick] N items @ <difficulty>; window-target ~XXk; rationale: <one line>
- <spec-ID> <item you picked in §1, even if it did not ship>

[picked-difficulty: <primary's difficulty>]

filed this cycle: <IDs or none>; parked: <n>

[skip-tester] <reason, only when §7a calls for it>
```
