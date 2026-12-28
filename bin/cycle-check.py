#!/usr/bin/env python3
"""cycle-check.py: the dev loop's bookkeeping rules, as code instead of skill prose.

Usage (run from the project root; docs default to docs/SPEC.md, docs/TODO.md):
    bin/cycle-check.py commit
        Before `git commit`: check the staged tree. Exit 2 on any violation.
    bin/cycle-check.py review [<iter-dir>] [--strengthened N] [--unbatched ID]
        After the review has filed its findings: print the batch comparison, the
        batch-sizing result and the `[queue-delta]` line. Exit 2 when the filing
        budget or a phase freeze is broken.
    bin/cycle-check.py supervise <iter-dir>
        Print whether the iteration needs a deep walk, plus the trends over the
        last 20 iterations of the same chain.

Read-only: never edits a file, never runs a git command that writes.
Exit codes: 0 clean, 1 usage error, 2 violation.
"""

import argparse
import datetime as dt
import json
import re
import subprocess
import sys
from pathlib import Path

# (lower edge, upper edge, undersize threshold), in thousands of the DEV skill's
# own input tokens. sst-dev-cycle §1 sizes a batch against the same numbers.
BANDS = {"easy": (100, 200, 50), "medium": (200, 300, 100), "hard": (400, 500, 200)}
FILING_CAP = 3          # most non-blocker items one review may file
FREEZE_AT = 10          # a phase with this many open items or fewer can freeze
SHIPPED_CAP = 10        # entries kept under `## Just shipped`
CLOCK_SLACK_HOURS = 1   # a Just-shipped stamp further than this from now is made up
WINDOW = 20             # iterations a trend looks back over
SIZING_STREAK, SIZING_TOTAL, SIZING_CLEAN = 3, 5, 10
GROWTH_STREAK, FLAT_WINDOW, DRAIN_STREAK, STUCK_PICKS = 5, 8, 10, 3

ITEM_RE = re.compile(r"^\s*- \[([ xX])\] (\d+\.\d+[a-z]*)\b(.*)$", re.M)
# An ID counts only where it leads the entry: `- [hard] [blocker] 14.12 ...`. An
# ID-looking token later in the line can be a section or a version number.
LEAD_ID_RE = re.compile(r"^[-*\s]*(?:\[[^\]]*\]\s*)*[*`\s]*(\d+\.\d+[a-z]*)(?![\w.]*\d)\b")
STAMP_RE = re.compile(r"\d{4}-\d\d-\d\dT\d\d:\d\d(?::\d\d)?Z")
TIER_RE = re.compile(r"\[(easy|medium|hard)\]", re.I)
PICKED_RE = re.compile(r"^\W*\[picked-difficulty:\s*(easy|medium|hard)\]", re.M | re.I)
BATCH_RE = re.compile(
    r"^\W*\[batch-pick\]\s*\d+ items? @ \W*(easy|medium|hard)\b.*\n((?:\W*- .*\n?)*)", re.M | re.I)
TRAILER_RE = re.compile(r"^\s*co-authored-by:.*(claude|cursor|anthropic|openai|copilot)", re.M | re.I)
# A review's machine line. Prose that merely quotes the tag must not match.
SIZING_RE = re.compile(
    r"^\W*\[batch-sizing\] direction=(undersized|oversized) difficulty=(easy|medium|hard) "
    r"actual=(\d+)k band=(\d+)-(\d+)k\W*$", re.M)
STUCK_RE = re.compile(r"\bstuck-item: (\d+\.\d+[a-z]*)")
DELTA_RE = re.compile(r"^\W*\[queue-delta\] (closed=\S+ .*?)\W*$", re.M)
USAGE_RE = re.compile(r"([\d,]+) in \* [\d,]+ cache-read \* ([\d,]+) cache-write")
# Upper case on purpose: "tests fail as expected" is narration, `FAILED` is output.
TROUBLE_RE = re.compile(
    r"\bERROR|\bFAIL(?:ED)?\b|\bTraceback\b|(?<!except )\bException\b|\[blocker\]|\[escalate\]"
    r"|Found [1-9]\d* items:|Review follow-ups")
TOOL_CALL_RE = re.compile(r"^-> \w")


def git(*args: str, cwd: Path) -> str:
    r = subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True)
    return r.stdout if r.returncode == 0 else ""


def section(text: str, name: str) -> str:
    """Body of the `## <name>...` section, HTML comments removed."""
    m = re.search(rf"^## {re.escape(name)}.*?\n(.*?)(?=^## |\Z)", text, re.S | re.M)
    return re.sub(r"<!--.*?-->", "", m[1], flags=re.S) if m else ""


def entries(body: str) -> list[str]:
    return [ln for ln in body.splitlines() if ln.startswith("- ")]


def items(spec: str) -> dict[str, tuple[bool, str]]:
    """{ID: (is_open, rest of line)} for every checkbox item carrying an ID."""
    return {i: (box == " ", rest) for box, i, rest in ITEM_RE.findall(spec)}


def diff_items(before: str, after: str) -> tuple[list[str], list[str]]:
    """(IDs closed, IDs newly opened). An item added already ticked counts as closed."""
    old, new = items(before), items(after)
    closed = [i for i, (is_open, _) in new.items() if not is_open and old.get(i, (True,))[0]]
    return closed, [i for i, (is_open, _) in new.items() if is_open and i not in old]


def phase_frozen(todo: str, phase: str) -> bool:
    """True when a FROZEN banner sits under THIS phase's heading in Next up."""
    heading = ""
    for line in section(todo, "Next up").splitlines():
        if line.startswith("#"):
            heading = line
        elif "**FROZEN" in line and re.search(
                rf"\bphase {re.escape(phase)}(?![\d.]*\d)", f"{heading} {line}", re.I):
            return True
    return False


# ---- commit -----------------------------------------------------------------

def commit_problems(spec_old: str, spec: str, todo_old: str, todo: str,
                    now: dt.datetime) -> list[str]:
    out = []
    if entries(section(todo, "In flight")):
        out.append("`## In flight` still has an entry; clear it")
    shipped = entries(section(todo, "Just shipped"))
    if len(shipped) > SHIPPED_CAP:
        out.append(f"`## Just shipped` has {len(shipped)} entries; trim to {SHIPPED_CAP}")
    if not shipped or shipped[0] in todo_old:
        out.append("no new entry at the top of `## Just shipped`")
    else:
        stamps = STAMP_RE.findall(shipped[0])
        if not stamps:
            out.append("top Just-shipped entry has no UTC stamp (date -u +%Y-%m-%dT%H:%M:%SZ)")
        else:
            raw = stamps[-1] if stamps[-1].count(":") == 2 else stamps[-1][:-1] + ":00Z"
            when = dt.datetime.strptime(raw, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=dt.timezone.utc)
            off = (when - now).total_seconds() / 3600
            if abs(off) > CLOCK_SLACK_HOURS:
                out.append(f"top Just-shipped stamp is {off:+.1f}h from the clock; use `date -u`")
    if "must-fix=PENDING" in todo:
        out.append("a `Sanitize: must-fix=PENDING` placeholder is still in the TODO")
    closed, _ = diff_items(spec_old, spec)
    lead = {m[1] for e in entries(section(todo, "Next up")) if (m := LEAD_ID_RE.match(e))}
    for i in closed:
        if i in lead:
            out.append(f"{i} is closed in the spec but still queued in `## Next up`")
    return out


def cmd_commit(a: argparse.Namespace) -> int:
    root = Path.cwd()
    now = dt.datetime.now(dt.timezone.utc)
    staged = git("diff", "--cached", "--name-only", cwd=root).split()
    if not staged:
        print("cycle-check: nothing is staged")
        return 2

    def index(path: str) -> str:   # what will be committed; gitignored docs fall back to disk
        text = git("show", f":{path}", cwd=root)
        return text or ((root / path).read_text() if (root / path).exists() else "")

    problems = commit_problems(
        git("show", f"HEAD:{a.spec}", cwd=root), index(a.spec),
        git("show", f"HEAD:{a.todo}", cwd=root), index(a.todo), now)
    left = [ln[3:] for ln in git("status", "--porcelain", cwd=root).splitlines()
            if ln[1] != " " and not ln[3:].startswith(".claude/skills/")]
    if left:
        problems.append("changed but not staged: " + ", ".join(left))
    for path in staged:   # a deleted skill has no text to scan
        if re.fullmatch(r"skills/.+/sst-[^/]+/SKILL\.md", path) and (root / path).exists():
            report = root / f"{path}.findings.md"
            if not report.exists() or report.stat().st_mtime < (root / path).stat().st_mtime:
                problems.append(f"{path}: no sanitize report newer than the edit ({report.name})")
    kept = git("diff", "--cached", "--name-only", "--diff-filter=d", cwd=root).split()
    if any(Path(p).name.startswith(".env") and not p.endswith((".example", ".sample", ".template"))
           for p in kept):
        problems.append("an .env file is staged")
    for p in problems:
        print(f"cycle-check: {p}")
    if not problems:
        print(f"cycle-check: ok ({len(staged)} files staged)")
    return 2 if problems else 0


# ---- reading an iteration ---------------------------------------------------

def load(iter_dir: Path) -> dict | None:
    try:
        data = json.loads((iter_dir / "MANIFEST.json").read_text())
    except (OSError, ValueError):
        return None
    return data if data.get("skills") else None


def transcript(iter_dir: Path, record: dict) -> str:
    try:
        return (iter_dir / record["log_txt"]).read_text(errors="replace")
    except (OSError, KeyError):
        return ""


def review_text(iter_dir: Path, manifest: dict) -> str:
    return "".join(transcript(iter_dir, r) for r in manifest["skills"]
                   if r.get("name", "").endswith("-review"))


def dev_tokens(iter_dir: Path, record: dict) -> int:
    """Tokens the dev's largest single attempt read for the first time.

    Cache reads are left out: they grow with every turn (about 40x on a long
    session) and say nothing about how much work was picked. A resumed attempt
    repeats work, so attempts are compared, not summed.
    """
    usage = [u for u in (record.get("model_usage") or {}).values() if isinstance(u, dict)]
    totals = [sum(u.get("inputTokens", 0) + u.get("cacheCreationInputTokens", 0) for u in usage)]
    stem = Path(record.get("log_txt", "")).stem
    for old in iter_dir.glob(f"{stem}.retry-*.txt") if stem else []:
        totals.append(sum(int(a.replace(",", "")) + int(b.replace(",", ""))
                          for a, b in USAGE_RE.findall(old.read_text(errors="replace"))))
    return max(totals)


def dev_attempts(iter_dir: Path, record: dict) -> str:
    stem = Path(record.get("log_txt", "")).stem
    old = sorted(iter_dir.glob(f"{stem}.retry-*.txt")) if stem else []
    return "\n".join([transcript(iter_dir, record), *(p.read_text(errors="replace") for p in old)])


def picked(text: str) -> tuple[str | None, list[str]]:
    """(tier the dev declared, SPEC IDs in its [batch-pick] item lines)."""
    batch = BATCH_RE.search(text)
    tier = PICKED_RE.search(text)
    ids = []
    for line in (batch[2].splitlines() if batch else []):
        if m := LEAD_ID_RE.match(line):
            ids.append(m[1])
    return (tier or batch)[1].lower() if (tier or batch) else None, ids


def sizing(tokens: int, tier: str) -> str:
    lo, hi, under = BANDS[tier]
    k = round(tokens / 1000)
    return "oversized" if k > hi else "undersized" if k < under else "in band" if k >= lo else "below band"


def hidden_dev_commits(since: str, until: str, docs: tuple[str, ...], cwd: Path) -> list[str]:
    """SHAs titled `Review:` that change more than the handoff docs.

    A review writes only those docs, so this is dev work that a reviewer going
    by the title would skip.
    """
    out = []
    for line in git("log", "--no-merges", "--format=%H %s", f"{since}..{until}", cwd=cwd).splitlines():
        sha, _, subject = line.partition(" ")
        files = git("diff-tree", "--root", "--no-commit-id", "--name-only", "-r", sha, cwd=cwd).splitlines()
        if subject.startswith("Review:") and set(files) - set(docs):
            out.append(sha)
    return out


# ---- review -----------------------------------------------------------------

def cmd_review(a: argparse.Namespace) -> int:
    iter_dir = Path(a.iter_dir) if a.iter_dir else None
    manifest = load(iter_dir) if iter_dir else None
    root = Path.cwd()
    since = a.since or (manifest or {}).get("git_sha_before") or "HEAD~1"
    log = [ln.split(" ", 1) for ln in
           git("log", "--format=%H %s", f"{since}..HEAD", cwd=root).splitlines()]
    hidden = hidden_dev_commits(since, "HEAD", (a.spec, a.todo, a.future), root)
    dev = [sha for sha, subject in log
           if sha in hidden or not subject.startswith(("Review:", "Supervisor:"))]
    if not dev:
        print(f"cycle-check: no dev commit in {since[:12]}..HEAD")
        return 1
    tip, bad = dev[0], False

    for sha in hidden:
        print(f"Commit {sha[:9]}: titled `Review:` but changes more than the handoff docs; "
              f"review it as dev work")
    for sha in dev:
        if TRAILER_RE.search(git("log", "-1", "--format=%B", sha, cwd=root)):
            print(f"Commit {sha[:9]}: carries an AI co-author trailer")
    if len(dev) > 1:
        print(f"Commits: {len(dev)} dev commits; one cycle ships one: " + " ".join(s[:9] for s in dev))

    at = lambda sha, path: git("show", f"{sha}:{path}", cwd=root)
    now = lambda path: (root / path).read_text() if (root / path).exists() else ""
    before, shipped, spec, todo = at(since, a.spec), at(tip, a.spec), now(a.spec), now(a.todo)
    tracked = bool(shipped)
    closed, dev_filed = diff_items(before, shipped)
    _, filed = diff_items(shipped, spec)
    state = items(spec)

    declared, ids = None, []
    if manifest:
        text = dev_attempts(iter_dir, manifest["skills"][0])
        declared, ids = picked(text)
        if not BATCH_RE.search(text):
            print("Batch: the dev declared no [batch-pick]")
        elif tracked and ids and set(ids) != set(closed):
            print(f"Batch: declared {' '.join(ids)}; closed {' '.join(closed) or 'nothing'}")
        tier, source = declared, "declared"
        if not tier:
            tiers = [m[1].lower() for i in closed if (m := TIER_RE.search(items(shipped)[i][1]))]
            tier, source = (tiers[0], "closed item") if tiers else (
                manifest.get("difficulty") or "medium", "queue top, a guess")
        tokens = dev_tokens(iter_dir, manifest["skills"][0])
        lo, hi, under = BANDS[tier]
        if a.band:
            lo, hi = a.band
        k = round(tokens / 1000)
        result = "oversized" if k > hi else sizing(tokens, tier)
        if not tokens:
            print("Batch-sizing: not measured (no token usage in the MANIFEST)")
        elif result == "oversized" or (result == "undersized" and a.unbatched):
            print(f"[batch-sizing] direction={result} difficulty={tier} actual={k}k band={lo}-{hi}k")
        else:
            why = (f"under {under}k; a finding only if a related item was left queued "
                   f"(re-run with --unbatched <ID>)") if result == "undersized" else result
            print(f"Batch-sizing: actual={k}k, band {lo}-{hi}k ({tier}, {source}): {why}")
    else:
        print("Batch-sizing: not measured (no MANIFEST)")

    phase = a.phase or (closed or ids or ["none"])[0].split(".")[0]
    still_open = [i for i, (o, _) in state.items() if o and (phase == "none" or i.split(".")[0] == phase)]
    frozen = phase != "none" and phase_frozen(todo, phase)
    blockers = [i for i in filed if "[blocker]" in state[i][1]]
    old_parked = set(at(tip, a.future).splitlines())
    parked = [ln for ln in now(a.future).splitlines() if ln.startswith("- ") and ln not in old_parked]
    q = (lambda v: v) if tracked else (lambda v: "?")
    print(f"[queue-delta] closed={q(len(closed))} filed={q(len(filed))} dev_filed={q(len(dev_filed))} "
          f"blockers={q(len(blockers))} strengthened={a.strengthened} parked={q(len(parked))} "
          f"phase={phase} phase_open={len(still_open)} frozen={'yes' if frozen else 'no'}")
    if tracked:
        room = max(0, min(FILING_CAP, max(1, len(closed)) - len(dev_filed)))
        extra = len(filed) - len(blockers)
        if extra > room:
            print(f"Over budget: {extra} non-blocker items filed, room for {room}; "
                  f"move the lowest-impact ones to {a.future}")
            bad = True
        late = [i for i in filed if i not in blockers and i.split(".")[0] == phase]
        if frozen and late:
            print(f"Phase {phase} is frozen: move {' '.join(late)} to {a.future}")
            bad = True
    if phase != "none" and not still_open:
        print(f"Phase {phase} has no open items left")
    elif phase != "none" and not frozen and len(still_open) <= FREEZE_AT:
        print(f"Phase {phase} has {len(still_open)} open items: freeze it if it has an end")
    return 2 if bad else 0


# ---- supervise --------------------------------------------------------------

def trailing(iter_dir: Path, chain: str | None) -> list[Path]:
    """This iteration and the ones before it, newest first, across runs."""
    here = iter_dir.resolve()
    run = here.parent if here.name.startswith("iter_") else here
    found = []
    for r in sorted((p for p in run.parent.iterdir() if p.is_dir() and p.name <= run.name),
                    key=lambda p: p.name, reverse=True):
        its = sorted(r.glob("iter_*"), key=lambda p: int(p.name[5:]), reverse=True) or [r]
        for it in its:
            if r == run and it != here and here != run and int(it.name[5:]) > int(here.name[5:]):
                continue
            m = load(it)
            if m and m.get("chain_name") == chain:
                found.append(it)
                if len(found) == WINDOW:
                    return found
    return found


def outcome(verdict: Path) -> str:
    text = verdict.read_text(errors="replace") if verdict.exists() else ""
    return next((ln.strip().lower() for ln in section(text, "Outcome").splitlines() if ln.strip()), "")


def walk_reasons(iter_dir: Path, manifest: dict, previous: Path | None) -> list[str]:
    """Why this iteration needs reading in full. Empty means clean."""
    records = [r for r in manifest["skills"] if not r.get("name", "").endswith("-supervisor")]
    why = [f"{r['name']} exited {r['exit_code']}" for r in records if r.get("exit_code")]
    why += [f"runner flag: {k}" for k in
            ("skill_failure", "contract_violation", "tester_skip_voided") if manifest.get(k)]
    if manifest.get("batch_pick_missing") and not BATCH_RE.search(
            dev_attempts(iter_dir, manifest["skills"][0])):
        why.append("runner flag: batch_pick_missing")
    for r in records:
        in_call = False   # a command the skill typed is not output; skip to the next blank line
        for n, line in enumerate(transcript(iter_dir, r).splitlines(), 1):
            in_call = bool(TOOL_CALL_RE.match(line)) or (in_call and bool(line.strip()))
            # A picked item keeps the [blocker] tag it was filed with.
            hit = TROUBLE_RE.search(line)
            if hit and not in_call and not (hit[0] == "[blocker]" and LEAD_ID_RE.match(line)):
                why.append(f"{r['log_txt']}:{n}: {line.strip()[:90]}")
                break
    if not any(r.get("name", "").endswith("-review") for r in records):
        try:
            found = json.loads((iter_dir / "tester-findings.json").read_text())
            if found.get("verdict") in ("red", "degraded") or any(
                    c.get("status") in ("fail", "needs-change") for c in found.get("checks", [])):
                why.append("tester findings that no review stage has filed")
        except (OSError, ValueError):
            pass
    if previous and outcome(previous / "supervisor_verdict.md").startswith("escalate"):
        why.append(f"previous verdict escalated ({previous.parent.name}/{previous.name})")
    return why


def streak(values: list, test) -> int:
    n = 0
    for v in values:
        if not test(v):
            break
        n += 1
    return n


def trends(window: list[Path], spec: str) -> tuple[list[str], str]:
    """(fired triggers over the window, newest first; one-line backlog reading)."""
    rows = []
    for it in window:
        m = load(it)
        dev, text = m["skills"][0], review_text(it, m)
        tier, ids = picked(dev_attempts(it, dev))
        tier = tier or m.get("difficulty")
        tokens = dev_tokens(it, dev)
        result = sizing(tokens, tier) if tier in BANDS and tokens else None
        # Oversized is arithmetic. Undersized also needs the review's word that a
        # related item was left queued, so it counts only with the machine line.
        said = SIZING_RE.search(text)
        off = result if result == "oversized" or (
            result == "undersized" and said and said[1] == "undersized") else None
        d = DELTA_RE.findall(text)
        delta = dict(p.split("=", 1) for p in d[-1].split()) if d else None
        v = it / "supervisor_verdict.md"
        verdict = v.read_text(errors="replace") if v.exists() else ""
        answered = re.findall(r"^\W*Trend answered: ([a-z-]+)", verdict, re.M)
        rows.append({"tier": tier, "off": off, "ids": ids, "delta": delta, "answered": answered,
                     "stuck": STUCK_RE.findall(verdict), "review": bool(text)})

    # Every trend below counts only samples newer than its last answer. The two
    # that report on this iteration alone (missing-queue-delta and the first
    # phase-done) have no older samples to leave out.
    def unanswered(name: str, item: str = "") -> list[dict]:
        def answers(r: dict) -> bool:   # a verdict that lists stuck items answers for those only
            return name in r["answered"] and (not item or not r["stuck"] or item in r["stuck"])
        return rows[:next((i for i, r in enumerate(rows) if answers(r)), len(rows))]

    fired = []
    run = streak(unanswered("sizing-streak"),
                 lambda r: r["off"] and (r["off"], r["tier"]) == (rows[0]["off"], rows[0]["tier"]))
    if run >= SIZING_STREAK:
        fired.append(f"sizing-streak: {run} {rows[0]['off']} {rows[0]['tier']} iterations in a row")
    if streak(rows, lambda r: not r["off"]) < SIZING_CLEAN:
        total = [r["off"] for r in unanswered("sizing-total") if r["off"]]
        if len(total) >= SIZING_TOTAL:
            fired.append(f"sizing-total: {len(total)} of the last {len(rows)} iterations out of band "
                         f"({total.count('oversized')} over, {total.count('undersized')} under)")

    if rows and rows[0]["review"] and not rows[0]["delta"]:
        fired.append("missing-queue-delta: this iteration's review emitted no [queue-delta] line")

    def num(r: dict, key: str) -> int | None:
        value = (r["delta"] or {}).get(key, "")
        return int(value) if value.isdigit() else None

    def net(r: dict) -> int | None:
        parts = [num(r, k) for k in ("filed", "dev_filed", "closed")]
        return None if None in parts else parts[0] + parts[1] - parts[2]

    nets = [n for r in rows if (n := net(r)) is not None]
    opens = [(r["delta"].get("phase"), n) for r in rows if (n := num(r, "phase_open")) is not None]
    drained = streak(nets, lambda n: n <= 0) >= DRAIN_STREAK and len(opens) >= DRAIN_STREAK \
        and opens[0][1] < opens[DRAIN_STREAK - 1][1]
    if not drained:
        recent = [n for r in unanswered("backlog-growth") if (n := net(r)) is not None]
        if (n := streak(recent, lambda n: n > 0)) >= GROWTH_STREAK:
            fired.append(f"backlog-growth: {n} iterations in a row filed more than they closed")
        fresh = [(r["delta"].get("phase"), n) for r in unanswered("backlog-flat")
                 if (n := num(r, "phase_open")) is not None]
        same = [n for p, n in fresh if p == fresh[0][0]][:FLAT_WINDOW] if fresh else []
        if len(same) == FLAT_WINDOW and same[0] >= same[-1]:
            fired.append(f"backlog-flat: phase {fresh[0][0]} went from {same[-1]} to {same[0]} open "
                         f"over {FLAT_WINDOW} iterations")

    if opens and rows[0]["delta"] and opens[0][1] == 0 and opens[0][0] != "none":
        fired.append(f"phase-done: phase {opens[0][0]} has no open items")
    # A phase-complete exit skips the supervisor, so the next run has to notice it.
    for it in window[1:len(unanswered("phase-done"))]:
        bail = load(it).get("no_work_bail") or {}
        reason = bail.get("reason", "") if isinstance(bail, dict) else str(bail)
        if reason.startswith("phase ") and not (it / "supervisor_verdict.md").exists():
            fired.append(f"phase-done: an earlier run ended on: {reason}")
            break

    boxes = items(spec)
    for i in dict.fromkeys(r["ids"][0] for r in rows if r["ids"]):
        n = sum(r["ids"][:1] == [i] for r in unanswered("stuck-item", i))
        if n >= STUCK_PICKS and boxes.get(i, (False,))[0]:
            fired.append(f"stuck-item: {i} was the first pick {n} times and is still open")
    backlog = "no reading"
    if opens:
        same = [n for p, n in opens if p == opens[0][0]]
        backlog = (f"phase {opens[0][0]}, {same[-1]} -> {same[0]} open over {len(same)} iterations"
                   f", frozen={rows[0]['delta'].get('frozen', '?') if rows[0]['delta'] else '?'}")
    return fired, backlog


def cmd_supervise(a: argparse.Namespace) -> int:
    iter_dir = Path(a.iter_dir)
    manifest = load(iter_dir)
    if not manifest:
        print(f"cycle-check: no readable MANIFEST.json in {iter_dir}")
        return 1
    window = trailing(iter_dir, manifest.get("chain_name"))
    why = walk_reasons(iter_dir, manifest, window[1] if len(window) > 1 else None)
    root = Path(manifest.get("cwd") or ".")
    if since := manifest.get("git_sha_before"):
        why += [f"commit {sha[:9]} is titled `Review:` but changes more than the handoff docs"
                for sha in hidden_dev_commits(since, manifest.get("git_sha_after") or "HEAD",
                                              (a.spec, a.todo, a.future), root)]
    spec = root / a.spec
    fired, backlog = trends(window, spec.read_text() if spec.exists() else "")
    print(f"Trends over {len(window)} iterations: " + ("" if fired else "nothing fired"))
    for f in fired:
        print(f"- {f}")
    print(f"Backlog: {backlog}")
    if why or fired:
        print("Deep walk needed" + (":" if why else ": a trend fired"))
        for w in why:
            print(f"- {w}")
    else:
        print("Clean: no deep walk needed")
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--spec", default="docs/SPEC.md")
    p.add_argument("--todo", default="docs/TODO.md")
    p.add_argument("--future", default="docs/FUTURE-WORK.md")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("commit").set_defaults(fn=cmd_commit)
    r = sub.add_parser("review")
    r.set_defaults(fn=cmd_review)
    r.add_argument("iter_dir", nargs="?")
    r.add_argument("--strengthened", type=int, default=0, help="open items widened instead of filing new ones")
    r.add_argument("--unbatched", metavar="ID", help="related queued item the dev could have batched")
    r.add_argument("--phase", help="phase under review (default: the first closed item's)")
    r.add_argument("--since", help="commit the cycle started from (default: MANIFEST git_sha_before)")
    r.add_argument("--band", type=lambda s: tuple(int(x) for x in s.split("-")), metavar="LO-HI",
                   help="band in k tokens that a project rule substitutes for the tier's")
    s = sub.add_parser("supervise")
    s.set_defaults(fn=cmd_supervise)
    s.add_argument("iter_dir")
    a = p.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
