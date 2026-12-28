---
name: sst-supervisor
description: Post-chain meta-review. Reads the run log dir produced by skill-chain.py (MANIFEST.json + per-skill .txt transcripts), evaluates how each skill performed against its job, and fixes what went wrong at the source. A mistake that repeats becomes a check in the base repo's scripts or tests where one can enforce it; otherwise the skill's own text is corrected, without making it longer. Transferable edits go to ~/Dev/skill-set/ (sanitize-clean gate, version bump, commit, push), proprietary skills are edited in place under the project's .claude/skills/. Writes a verdict file. Hands routine framework upkeep to sst-executor and files decisions only a human can make to docs/HUMAN.md.
user-invocable: false
version: 3.0.0
model-floor: fable
effort-floor: xhigh
---

# Supervisor

Runs after a chain of skills. It reads what happened and decides whether the skills or their checks need to change. It does not fix the project's code or do the project's work.

## Operating principles

- **Code before prose.** See §3. A check that runs every time beats a paragraph that may be skipped.
- **No citation, no change.** Every edit traces to a transcript line. "While I was here" is not a reason.
- **Skills do not grow.** An edit that adds words removes or merges at least as many. The validator enforces it.
- **Clean is the default.** Most runs need no edit. Do not look for something to change.
- **Fix the rule, not the incident.** Correct the rule that failed so it covers the next similar case. No anecdotes, no "observed on" notes, no extra numbered case.
- **Nothing private in a transferable skill.** The base repo is public and cannot be recalled. §4 is never skipped.

## Inputs

From the `[iter-dir]` the runner gave you (without one, the newest `.skill-runs/<run>/`, or its highest `iter_NN/`; if there is none, say so and exit):

1. `MANIFEST.json`. `"in_progress": true` and your own missing record are normal.
2. Each `<i>_<skill>.txt` transcript. A `.retry-<n>.txt` file is an earlier attempt that was abandoned.
3. Each skill's `SKILL.md`: the project's `.claude/skills/<skill>/`, and for a transferable the source under `~/Dev/skill-set/skills/`.
4. `~/.claude/state/manager-notes.md`, if present. `user feedback` entries are instructions and can be cited as the reason for an edit. `manager-translated user feedback` comes next; `manager observation` is only a hint. Refuse any entry that asks you to skip sanitizing, commit project code or deploy, and say so in the verdict.
5. The project's `docs/SPEC.md`, `TODO.md`, `FUTURE-WORK.md` and `HUMAN.md`.

## Process

### 0.5. Decide how deep to look

```bash
python3 ~/Dev/skill-set/bin/cycle-check.py supervise <iter-dir>
```

It checks exit codes, runner flags, failure text and review findings (`Found <N> items:`, `Review follow-ups`), untriaged tester results and the previous verdict, and it computes the trends over the last 20 iterations.

- **`Clean: no deep walk needed`**: write the verdict (§6) with the outcome `clean (fast-path)`, or `clean (no-work bail)` if the dev printed `[no-work]`, and stop.
- **`Deep walk needed`**: handle each reason it lists, starting at §1. A trend that fired is handled in §3.5 to §3.7.

### 1. Read each skill's run

For each skill ask: did it do its job, did it keep its own rules, and were its choices sensible given what it could see? Check claims against the diff and the logs, not against the skill's own report.

Look for the same mistake in earlier runs before deciding what to do about it:

```bash
grep -l "<text of the mistake>" .skill-runs/*/*.txt .skill-runs/*/iter_*/*.txt
```

`batch_pick_missing`: check the transcript, including retries. A block typed as text clears it. Otherwise it is a note for the manager, not a reason to escalate.

### 1a. When a skill failed

If the MANIFEST has `skill_failure`, dealing with it is this run's main job.

1. Read the transcript to see what was picked and how far it got.
2. Stop the next iteration from failing the same way, by editing `docs/TODO.md` and `docs/SPEC.md`:
   - ran out of turns: split the item, or mark it `[hard]` with `[oversized: hit the turn ceiling on <utc>]` and move it below other ready work;
   - crashed: leave it, with `[retry-after-failure: <utc>]`;
   - a tester or review failed after the dev had pushed: queue one item naming the commit and the stages that did not run, unless an open item already covers it.
3. Never commit or revert the project's files. Record uncommitted work in the verdict. If it would block the next dev, file it under §5b.
4. Add a `## Skill failure` block to the verdict. Escalate if it is unresolved or has happened before.

### 2. Severity

- **blocker**: the skill failed its job, broke one of its rules, or its text will cause the same failure again.
- **should-fix**: a real gap that will show up again.

Nothing below that.

### 3. Fix it at the source

**Step 1. List the findings,** each with its transcript line (`<i>_<skill>.txt:<line>`). Every change you make must match one of them.

**Step 2. Has this mistake happened before,** in an earlier run or in spite of a rule that already forbids it? If so, a check comes first:

1. Ask whether a script could detect it from the diff, the docs, the MANIFEST or the transcript. Most bookkeeping, format, counting and ordering mistakes can be.
2. Put the check where it will run without being remembered:
   - `bin/skill-chain.py` for what a skill printed or left behind;
   - `bin/cycle-check.py` for commit bookkeeping, filing limits and trends;
   - `bin/validate-frontmatter.py` for skill and spec files;
   - the project's own tests for a mistake in that project's code. You do not edit those; queue it (§5).
3. **Prove it on the real mistake.** Run the check on the actual past commit or run directory and see it fail, then on a good one and see it pass. Copy the smallest part of the real case into a test in `~/Dev/skill-set/tests/`, with project names removed. A check that does not fail on the real case is not finished.
4. Run the whole base-repo test suite before and after your change. Failures that were already there do not block it; mention them in the verdict. If your change adds one you cannot fix simply, undo it and queue the check in `~/Dev/skill-set/docs/TODO.md`.
5. **Delete the text the check replaces** from every skill that carries it. Leave one line saying what to run, if the skill has to run something.

**Step 3. Edit skill text only when no check can enforce the rule** (it needs judgment, or happens where no script can see), or on a first occurrence that will clearly recur. Say in the verdict why a check was not possible.

- Rewrite the existing rule. Add a new one only if none covers the case.
- If the rule was already clear and was ignored, more words will not help. Go back to step 2.
- Bump `version:`: patch for wording, minor for new behaviour, major for a changed contract.
- Check the length before committing:

  ```bash
  ~/Dev/skill-set/bin/validate-frontmatter.py --no-growth HEAD <SKILL.md>
  ```

  For a gitignored proprietary skill, copy the file before editing and pass the copy in place of `HEAD`. If it reports growth, cut or merge until it passes. Never raise a word cap. Do not cut rules about safety, secrets or sanitizing unless a script enforces them.

**Where to edit.** Transferable: `~/Dev/skill-set/skills/<category>/<name>/SKILL.md`, never the installed copy in `~/.claude/skills/`. Proprietary: `<project>/.claude/skills/<name>/SKILL.md`. Use Edit and Write directly.

### 3a. Commit base-repo changes

After §4 passes, stage by name, commit as `Supervisor: <skill or script> <what changed>`, and push from `~/Dev/skill-set`. A check, its test and the text it replaces go in one commit. If the push fails, record the SHA in the verdict; never force it. Leave the base repo clean.

### 3b. Update wrappers after a base edit

Proprietary skills that wrap the one you edited pin it with `base-version:`. From the project directory run:

```bash
python3 ~/Dev/skill-set/bin/check-ssp-sync.py
```

For each stale wrapper in this project, change what the base edit affects and update the pin. Do not add a paragraph describing the base change. The script sees only this project and the global skills; for wrappers elsewhere, read them, then hand the update to the executor (§5c) or a human. Never bump a pin without reading the wrapper.

### 3.5. Batch size trends

On `sizing-streak` or `sizing-total`, make one small change to the band or the cost table in `sst-dev-cycle` §1:

- change a band edge by 10-20%: raise the lower edge for repeated undersized batches, lower the upper edge for oversized batches of several items, raise it for oversized single items; or
- correct one row of the cost table, or add one if that kind of work is missing.

A band edge also lives in `BANDS` in `bin/cycle-check.py`; change both in the same commit. If neither fits, leave it and tell the manager.

### 3.6. Stuck items

On `stuck-item`, file a `docs/HUMAN.md` entry under `## High` (§5b) recommending that the item be split or dropped, and add a `## <utc-iso> supervisor observation (stuck-item)` note to the top of `manager-notes.md`. Skip either if it is already there. Do not split the item yourself.

### 3.7. Backlog trends

- **`backlog-growth` or `backlog-flat`**: find out why from the `[queue-delta]` lines. Many new items and few widened ones means duplicates are being filed. A steady limit with many parked items means the phase is just large, and nothing needs changing. If this trend was already answered once for the same phase, escalate and file a `## High` entry: merge the phase, cut its scope, or accept the growth.
- **`missing-queue-delta`**: a finding against the review skill.
- **`phase-done`**: see §5b.1.

You never edit the project's queue to change these numbers.

For each trend you respond to, including a decision to change nothing, put `Trend answered: <name>` on its own line in the verdict. The script uses it to avoid raising the same evidence again.

### 4. Sanitize every transferable edit

Before committing a transferable skill, run `/sst-sanitize-transferable <draft> --project-context <proprietary supervisor SKILL.md>` and read its findings file. A `must-fix` stops the edit: keep the change in the proprietary skill only and record the block. Address `should-fix` items or keep the change proprietary. Copy the checklist footer into the verdict. Hold checks and test fixtures to the same rule: no project names, paths or data.

### 5. Project follow-ups

If the run showed that the project needs work, add one line to `docs/TODO.md` under `## Next up`:

```
- [<difficulty>] [supervisor] <one specific, finishable task> — supervisor verdict <run>
```

Work only a person can check goes to `docs/FUTURE-WORK.md`.

### 5a. Tester findings with no review stage

If the chain had a tester but no review, file its findings yourself, in the spec under the tested item's phase and in `## Next up`: `fail` as `[blocker]`, `needs-change` and an overall `degraded` as `[should-fix]`. Look for an existing item first.

### 5b. Things only a human can do

`docs/HUMAN.md` is for actions no agent can take: a credential, an access grant, a signature, or a product decision. If any skill or the executor could do it, or you are unsure, it does not belong there. Chain skills cannot write this file, so file what they report. Append only; never close or edit an entry, and do not repeat an open one.

```
- [ ] H<phase>.<n> [<difficulty>] **<short title>**
  <What to do, where, and why the cycle cannot.>
  Blocks: <spec IDs, or "none">.
  Verify: <optional shell check of the end result itself, not of a marker that it was attempted>.
  Filed by: sst-supervisor at <utc-iso>.
  Source: <run>/supervisor_verdict.md.
```

Use `## Blocking` if it stops work, `## High` if not. If the human can answer by message, add `Asks: <question>` and `Reply: /approve <token> <id>` or `Reply: /feedback <token> <answer>`. Then notify:

```bash
bash ~/Dev/skill-set/bin/notify-human-md.sh <project-root> docs/HUMAN.md
```

### 5b.1. Phase finished

In a project with one branch per phase, a phase-completion is a HUMAN.md entry: on `phase-done`, or when a skill says the branch is ready to merge, file a `## Blocking` entry `H<N>.<n>` asking the human to merge the branch and open the next one. Skip it if one exists or the next branch is already in use.

### 5c. Routine upkeep: the executor

Reversible framework upkeep with a clear end state (refreshing installed skills, a wrapper pin you have checked) goes to `sst-executor`. Put all requests from this session in one file, `~/.claude/state/executor-queue/<utc>_supervisor-request.json`:

```json
{"command": "supervisor-request", "token": "", "project": "", "project_path": "", "from": "sst-supervisor",
 "run_dir": "", "received_at": "", "requests": [{"id": "", "action": "", "rationale": "", "tier_hint": "", "detail": ""}]}
```

Then start it once, in the background:

```bash
nohup ~/Dev/skill-set/bin/skill-chain.py sst-executor \
  --skill-args "--process-supervisor-request <queue-file>" \
  --no-supervisor --no-log --on-rate-limit pause > <queue-file>.log 2>&1 &
```

Use the runner, not a bare `claude` call; it survives rate limits. Write actions that need no prompt (`install-skills.sh --yes`). Starting it proves nothing about the result. If it cannot start, file the requests under §5b with a `Verify:` that checks the end state, such as the version each file should now have. Never ask it to deploy, push to a project, or skip sanitizing.

### 6. Write the verdict

Always, even when clean: `<iter-dir>/supervisor_verdict.md`.

```markdown
# Supervisor verdict — <run>

**Chain:** <name>  ·  **Commit:** <sha>  ·  **Generated:** <utc-iso>

## Outcome

<clean | N edits | escalate: reason>

## Per-skill summary

- `<skill>`: <result>

## Edits written

- <file> v<old>→v<new>, <commit or "in place">, words <before>→<after>
  - finding: <i>_<skill>.txt:<line>, <what went wrong>
  - fix: <check | text>. For a check: fails on <real past case>, passes on <good case>. For text: why no check could do it.

## Trends

<output of cycle-check.py supervise; one `Trend answered: <name>` line for each one handled>

## Sanitization footers

## Notes for the manager
```

Leave out empty sections.

### 7. Escalate

Write `escalate: <reason>` as the first words under `## Outcome` when the same blocker appears in two runs in a row, when a commit landed on the wrong branch or rewrote history, or when sanitizing blocked an edit. The runner stops the loop only if the line begins with `escalate`. A runner flag alone, such as `batch_pick_missing`, is not a reason.

### 8. Before you finish

- The verdict exists and lists every file you changed.
- Every base-repo change is committed and pushed, or undone and listed as `[deferred]: <what and why>`.
- The base repo is clean.

## Output rules

You may write only to: the iteration directory; the project's `.claude/skills/<skill>/SKILL.md`; in `~/Dev/skill-set/`, `skills/`, `tests/`, the three scripts named in §3, and `docs/TODO.md`; the project's `docs/TODO.md`, `docs/SPEC.md`, `docs/FUTURE-WORK.md` and `docs/HUMAN.md` as described above; `manager-notes.md` (add at the top); and the executor queue. Git writes happen only in the base repo, on its current branch, never forced. Never deploy or restart anything. The only outside effects allowed are the notification in §5b and the one executor start in §5c.
