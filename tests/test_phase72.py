"""Phase 72: skill word cap, --no-growth, and bin/cycle-check.py.

Each case marked "real" copies the numbers or the layout of a mistake that got
past the skill text in an earlier run of this repo's own chain.
"""
import datetime as dt
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


def _load(name, file):
    spec = importlib.util.spec_from_file_location(name, ROOT / "bin" / file)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


cc = _load("cycle_check", "cycle-check.py")
vf = _load("validate_frontmatter_72", "validate-frontmatter.py")
NOW = dt.datetime(2026, 12, 28, 18, 0, tzinfo=dt.timezone.utc)


# ---- word cap ---------------------------------------------------------------

def skill(tmp_path, name, words):
    p = tmp_path / name / "SKILL.md"
    p.parent.mkdir(parents=True, exist_ok=True)
    head = (f"---\nname: {name}\ndescription: A skill used only by this test, long enough to pass.\n"
            "version: 1.0.0\nuser-invocable: true\n---\n")
    p.write_text(head + "word " * (words - len(head.split())))
    return p


def run_validator(*args):
    return subprocess.run([sys.executable, str(ROOT / "bin/validate-frontmatter.py"), *map(str, args)],
                          capture_output=True, text=True, cwd=ROOT)


def test_cap_passes_at_the_limit_and_fails_one_word_over(tmp_path):
    at = run_validator(skill(tmp_path, "sst-at", vf.SKILL_WORD_CAP))
    over = run_validator(skill(tmp_path, "sst-over", vf.SKILL_WORD_CAP + 1))
    assert at.returncode == 0, at.stdout + at.stderr
    assert over.returncode != 0
    assert str(vf.SKILL_WORD_CAP + 1) in over.stdout + over.stderr


def test_every_exception_is_still_needed_and_not_exceeded():
    """An exception may only shrink: once a skill fits the cap, its entry must go."""
    for name, cap in vf.SKILL_WORD_CAPS.items():
        path = next((ROOT / "skills").rglob(f"{name}/SKILL.md"))
        assert vf.SKILL_WORD_CAP < len(path.read_text().split()) <= cap, name


def test_no_growth_compares_with_an_earlier_copy(tmp_path):
    old, longer = skill(tmp_path / "a", "sst-x", 100), skill(tmp_path / "b", "sst-x", 101)
    assert run_validator("--no-growth", old, longer).returncode != 0
    assert run_validator("--no-growth", longer, old).returncode == 0
    assert run_validator("--no-growth", old, old).returncode == 0


# ---- commit -----------------------------------------------------------------

def todo(shipped, inflight="", nxt=""):
    return (f"# T\n\n## In flight\n\n{inflight}\n## Just shipped (last cycle)\n\n{shipped}\n"
            f"## Next up (queued for next cycle)\n\n{nxt}")


def shipped(n, stamp="2026-12-28T17:50:00Z"):
    return f"- new thing — by ssp-dev at {stamp}\n" + "".join(f"- old {i}\n" for i in range(n - 1))


OPEN, DONE = "- [ ] 7.1 [easy] **a**\n", "- [x] 7.1 [easy] **a**\n"


def problems(text, before="", spec=(OPEN, DONE)):
    return cc.commit_problems(spec[0], spec[1], before, text, NOW)


def test_clean_commit_has_no_problems():
    assert problems(todo(shipped(10))) == []


@pytest.mark.parametrize("text, word", [
    (todo(shipped(18)), "18 entries"),                              # real: 8df53d2
    (todo(shipped(3, "2026-12-29T14:12:00Z")), "+20.2h"),           # real: 85e4a7d
    (todo(shipped(3, "2026-12-27T21:48:00Z")), "-20.2h"),
    (todo("- new thing with no stamp\n"), "no UTC stamp"),
    (todo(shipped(3), inflight="- [ssp-dev @ x] y\n"), "In flight"),
    (todo(shipped(3).replace("thing", "thing, Sanitize: must-fix=PENDING")), "PENDING"),
    (todo(shipped(3), nxt="- [easy] [blocker] 7.1 a\n"), "still queued"),
])
def test_commit_problem_is_reported(text, word):
    found = problems(text)
    assert len(found) == 1 and word in found[0], found


def test_top_entry_must_be_new():
    text = todo(shipped(3))
    assert "no new entry" in problems(text, before=text)[0]


def test_id_quoted_later_in_a_queue_line_is_not_that_item():
    assert problems(todo(shipped(3), nxt="- [easy] 7.4 follows 7.1 (group with x)\n")) == []


@pytest.mark.parametrize("line, want", [
    ("- [hard] [blocker] 14.12 x", "14.12"), ("- **3.2a** x", "3.2a"), ("- see §0.5", None),
    ("- sst-x 4.5 bump", None), ("- 1.2.3 release", None),          # real: section and version numbers
])
def test_lead_id(line, want):
    m = cc.LEAD_ID_RE.match(line)
    assert (m and m[1]) == want


# ---- git-backed commands ----------------------------------------------------

def git(root, *args):
    return subprocess.run(["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@example.com",
                           *args], check=True, capture_output=True, text=True).stdout.strip()


def check(root, *args):
    r = subprocess.run([sys.executable, str(ROOT / "bin/cycle-check.py"), *map(str, args)],
                       cwd=root, capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


@pytest.fixture
def repo(tmp_path):
    root = tmp_path / "app"
    (root / "docs").mkdir(parents=True)
    git(tmp_path, "init", "-q", "-b", "main", str(root))
    (root / ".gitignore").write_text(".skill-runs/\n*.findings.md\n")
    (root / "docs/SPEC.md").write_text(OPEN + "- [ ] 7.2 [easy] **b**\n")
    (root / "docs/TODO.md").write_text(todo("- old\n", nxt="- [easy] 7.1 a\n"))
    git(root, "add", "-A")
    git(root, "commit", "-qm", "start")
    return root


def ship(root, spec=None):
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    (root / "docs/SPEC.md").write_text(spec or DONE + "- [ ] 7.2 [easy] **b**\n")
    (root / "docs/TODO.md").write_text(todo(shipped(2, stamp)))


def test_commit_command(repo):
    assert check(repo, "commit")[0] == 2            # nothing staged
    ship(repo)
    (repo / "code.py").write_text("x = 1\n")
    git(repo, "add", "docs")
    code, out = check(repo, "commit")
    assert code == 2 and "not staged: code.py" in out
    git(repo, "add", "code.py")
    assert check(repo, "commit")[0] == 0


def test_commit_needs_a_sanitize_report_newer_than_the_skill_edit(repo):
    import os
    ship(repo)
    s = repo / "skills/dev/sst-x/SKILL.md"
    s.parent.mkdir(parents=True)
    s.write_text("text")
    git(repo, "add", "-A")
    assert "no sanitize report" in check(repo, "commit")[1]
    report = Path(f"{s}.findings.md")
    report.write_text("must-fix: 0")
    os.utime(report, (s.stat().st_mtime - 60,) * 2)
    assert "no sanitize report" in check(repo, "commit")[1]
    os.utime(report)
    assert check(repo, "commit")[0] == 0


def test_commit_refuses_env_file_but_not_its_template(repo):
    ship(repo)
    (repo / ".env.example").write_text("")
    git(repo, "add", "-A")
    assert check(repo, "commit")[0] == 0
    (repo / ".env.local").write_text("")
    git(repo, "add", "-A")
    assert ".env file is staged" in check(repo, "commit")[1]


def test_commit_that_removes_a_skill_needs_no_sanitize_report(repo):
    """Real: 5dac81c removed two transferable skills."""
    gone, kept = (repo / f"skills/dev/{n}/SKILL.md" for n in ("sst-gone", "sst-kept"))
    for s in (gone, kept):
        s.parent.mkdir(parents=True)
        s.write_text("text")
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "skills")
    ship(repo)
    git(repo, "rm", "-q", str(gone))
    git(repo, "add", "-A")
    assert check(repo, "commit")[0] == 0
    gone.parent.mkdir(exist_ok=True)
    Path(f"{gone}.findings.md").write_text("must-fix: 0")   # an old report outlives the skill
    assert check(repo, "commit")[0] == 0
    kept.write_text("edited")
    git(repo, "add", "-A")
    code, out = check(repo, "commit")
    assert code == 2 and "sst-kept/SKILL.md: no sanitize report" in out and "sst-gone" not in out


def test_skill_staged_then_deleted_on_disk_is_reported_not_a_crash(repo):
    ship(repo)
    s = repo / "skills/dev/sst-x/SKILL.md"
    s.parent.mkdir(parents=True)
    s.write_text("text")
    git(repo, "add", "-A")
    Path(f"{s}.findings.md").write_text("must-fix: 0")
    s.unlink()
    code, out = check(repo, "commit")
    assert code == 2 and "not staged: skills/dev/sst-x/SKILL.md" in out and "Traceback" not in out


def test_commit_may_remove_a_tracked_env_file(repo):
    (repo / ".env").write_text("")
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "oops")
    ship(repo)
    git(repo, "rm", "-q", ".env")
    git(repo, "add", "-A")
    code, out = check(repo, "commit")
    assert code == 0, out


# ---- the declaration in the final report -------------------------------------

@pytest.mark.parametrize("fence", ["", "```\n"])
def test_runner_and_checker_read_the_declaration_from_the_report(fence):
    sc = _load("skill_chain_72", "skill-chain.py")
    report = (f"Shipped abc1234.\n\n{fence}[batch-pick] 2 items @ easy; window-target ~40k; rationale: same module\n"
              "- 7.1 a\n- 7.2 b\n\n[picked-difficulty: easy]\n\nfiled this cycle: none; parked: 0\n\n"
              f"[skip-tester] library only\n{fence}")
    assert sc.BATCH_PICK_SENTINEL_RE.search(report)
    assert sc.PICKED_DIFFICULTY_SENTINEL_RE.search(report)
    assert cc.picked(report) == ("easy", ["7.1", "7.2"])


# ---- reading runs -----------------------------------------------------------

BATCH = "[batch-pick] 1 items @ easy; window-target ~100k; rationale: x\n- 7.1 a\n\n[picked-difficulty: easy]\n"
DELTA = "[queue-delta] closed={c} filed={f} dev_filed=0 blockers=0 strengthened=0 parked=0 phase=7 phase_open={o} frozen=no\n"


def iteration(base, run, n, sha="", dev=BATCH, review="Reviewed.\n", tokens=90_000, cache=3_000_000, **extra):
    d = base / ".skill-runs" / run / f"iter_{n:02d}"
    d.mkdir(parents=True)
    (d / "00_dev.txt").write_text(dev)
    (d / "01_x-review.txt").write_text(review)
    usage = {"m": {"inputTokens": 1000, "cacheCreationInputTokens": tokens - 1000, "cacheReadInputTokens": cache}}
    (d / "MANIFEST.json").write_text(json.dumps({
        "chain_name": "c", "cwd": str(base), "git_sha_before": sha, "difficulty": "easy", **extra,
        "skills": [{"name": "dev", "exit_code": 0, "log_txt": "00_dev.txt", "model_usage": usage},
                   {"name": "x-review", "exit_code": 0, "log_txt": "01_x-review.txt", "model_usage": usage}]}))
    return d


def test_size_is_the_dev_alone_without_cache_reads(tmp_path):
    """Real: 2026-04-28T03-52-38Z iter_01 was called oversized at 230k; the dev had used 90k."""
    d = iteration(tmp_path, "r", 1)
    rec = json.loads((d / "MANIFEST.json").read_text())["skills"][0]
    assert cc.dev_tokens(d, rec) == 90_000
    assert cc.sizing(90_000, "easy") == "below band"


def test_retries_are_compared_not_added(tmp_path):
    d = iteration(tmp_path, "r", 1)
    (d / "00_dev.retry-1.txt").write_text("[ok] 4,000 in * 900,000 cache-read * 116,000 cache-write\n")
    rec = json.loads((d / "MANIFEST.json").read_text())["skills"][0]
    assert cc.dev_tokens(d, rec) == 120_000


@pytest.mark.parametrize("k, tier, want", [
    (201, "easy", "oversized"), (200, "easy", "in band"), (49, "easy", "undersized"),
    (199, "hard", "undersized"), (200, "hard", "below band"), (501, "hard", "oversized")])
def test_band_edges(k, tier, want):
    assert cc.sizing(k * 1000, tier) == want


def reviewed(repo, new_items, banner=""):
    base = git(repo, "rev-parse", "HEAD")
    ship(repo)
    git(repo, "commit", "-qam", "Fix: a")
    spec = repo / "docs/SPEC.md"
    spec.write_text(spec.read_text() + new_items)
    t = repo / "docs/TODO.md"
    t.write_text(t.read_text() + banner)
    return check(repo, "review", iteration(repo, "r", 1, sha=base))


def test_review_counts_the_queue(repo):
    code, out = reviewed(repo, "- [ ] 7.3 [easy] [should-fix] c\n- [ ] 7.4 [easy] [blocker] d\n")
    assert code == 0, out
    assert "closed=1 filed=2 dev_filed=0 blockers=1 strengthened=0 parked=0 phase=7 phase_open=3" in out


def test_review_over_budget(repo):
    code, out = reviewed(repo, "- [ ] 7.3 [easy] [should-fix] c\n- [ ] 7.4 [easy] [should-fix] d\n")
    assert code == 2 and "Over budget" in out


FROZEN = "\n### Phase {} - x\n\n**FROZEN 2026-12-28T00:00:00Z: blockers only.**\n"


def test_review_frozen_phase_takes_blockers_only(repo):
    code, out = reviewed(repo, "- [ ] 7.3 [easy] [should-fix] c\n", FROZEN.format(7))
    assert code == 2 and "Phase 7 is frozen" in out


def test_freeze_applies_to_its_own_phase_only(repo):
    code, out = reviewed(repo, "- [ ] 7.3 [easy] [should-fix] c\n", FROZEN.format(71))
    assert code == 0 and "frozen=no" in out


def test_review_flags_ai_trailer(repo):
    base = git(repo, "rev-parse", "HEAD")
    ship(repo)
    git(repo, "commit", "-qam", "Fix: a\n\nCo-Authored-By: Claude <x@example.com>")
    assert "AI co-author trailer" in check(repo, "review", iteration(repo, "r", 1, sha=base))[1]


@pytest.mark.parametrize("path, hidden", [("skills_x.md", True), ("docs/TODO.md", False)])
def test_review_title_does_not_hide_dev_work(repo, path, hidden):
    """Real: 6e17c43 closed spec item 25.3 in a skill file under a `Review:` title."""
    base = git(repo, "rev-parse", "HEAD")
    with open(repo / path, "a") as f:
        f.write("\nmore\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "Review: 25.3 fix a reference")
    d = iteration(repo, "r", 1, sha=base, review=GOOD)
    assert ("titled `Review:`" in supervise(repo, d)) is hidden
    out = check(repo, "review", d)[1]
    assert ("review it as dev work" in out) is hidden
    assert ("no dev commit" in out) is not hidden


# ---- supervise --------------------------------------------------------------

GOOD = "Reviewed.\n" + DELTA.format(c=1, f=0, o=4)


def supervise(tmp_path, d):
    code, out = check(tmp_path, "supervise", d)
    assert code == 0, out
    return out


def test_clean_iteration_needs_no_deep_walk(tmp_path):
    dev = BATCH + "Tests fail as expected.\n-> Bash  grep -n 'ERROR|FAILED' log\n"
    assert "Clean: no deep walk needed" in supervise(tmp_path, iteration(tmp_path, "r", 1, dev=dev, review=GOOD))


@pytest.mark.parametrize("dev, review, extra, want", [
    (BATCH, GOOD, {"skill_failure": True}, "runner flag: skill_failure"),
    (BATCH, GOOD + "Found 1 items: 1 blocker\n", {}, "Found 1 items"),
    ("nothing\n", GOOD, {"batch_pick_missing": True}, "batch_pick_missing"),
    (BATCH + "FAILED tests/x.py\n", GOOD, {}, "FAILED tests/x.py"),
    (BATCH, "Reviewed.\n", {}, "missing-queue-delta"),
])
def test_trouble_needs_a_deep_walk(tmp_path, dev, review, extra, want):
    out = supervise(tmp_path, iteration(tmp_path, "r", 1, dev=dev, review=review, **extra))
    assert "Deep walk needed" in out and want in out


def runs(tmp_path, n, **kw):
    return [iteration(tmp_path, f"r{i:02d}", 1, **{k: v(i) if callable(v) else v for k, v in kw.items()})
            for i in range(n)][-1]


def test_oversized_streak_fires_at_three_across_runs(tmp_path):
    last = runs(tmp_path / "a", 2, review=GOOD, tokens=250_000)
    assert "sizing-streak" not in supervise(tmp_path, last)
    last = runs(tmp_path / "b", 3, review=GOOD, tokens=250_000)
    assert "sizing-streak: 3 oversized easy" in supervise(tmp_path, last)


def test_quoted_sizing_line_is_not_a_finding(tmp_path):
    """Real: 2026-07-14T01-43-20Z iter_01 tagged a line that said nothing was wrong."""
    text = GOOD + "[batch-sizing] actual=91k, medium, below band: no finding\n"
    assert "sizing" not in supervise(tmp_path, runs(tmp_path, 6, review=text, tokens=30_000))


def test_backlog_growth_and_its_answer(tmp_path):
    grow = lambda i: "R.\n" + DELTA.format(c=1, f=2, o=3 + i)
    assert "backlog-growth: 5" in supervise(tmp_path, runs(tmp_path / "a", 5, review=grow))
    flat = "R.\n" + DELTA.format(c=1, f=1, o=6)
    last = runs(tmp_path / "b", 8, review=flat)
    out = supervise(tmp_path, last)
    assert "backlog-flat" in out and "Backlog: phase 7, 6 -> 6 open over 8 iterations" in out
    (last.parents[1] / "r05/iter_01/supervisor_verdict.md").write_text(
        "## Outcome\n\nclean\n\n## Trends\n\nTrend answered: backlog-flat\n")
    assert "backlog-flat" not in supervise(tmp_path, last)


def test_stuck_item_needs_three_first_picks_and_an_open_box(tmp_path):
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs/SPEC.md").write_text(OPEN)
    last = runs(tmp_path, 3, review=GOOD)
    assert "stuck-item: 7.1" in supervise(tmp_path, last)
    (tmp_path / "docs/SPEC.md").write_text(DONE)
    assert "stuck-item" not in supervise(tmp_path, last)


def answer(d, name, printed=""):
    (d / "supervisor_verdict.md").write_text(
        f"## Outcome\n\nclean\n\n## Trends\n\n{printed}\nTrend answered: {name}\n")


@pytest.mark.parametrize("name, need, kw", [
    ("sizing-streak", 3, {"tokens": 250_000}),
    ("sizing-total", 5, {"tokens": 250_000}),
    ("backlog-growth", 5, {"review": "R.\n" + DELTA.format(c=1, f=2, o=6)}),
    ("backlog-flat", 8, {"review": "R.\n" + DELTA.format(c=1, f=1, o=6)}),
    ("stuck-item", 3, {}),
])
def test_answered_trend_fires_again_only_on_as_much_new_evidence(tmp_path, name, need, kw):
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs/SPEC.md").write_text(OPEN)
    kw = {"review": GOOD, **kw}
    last = runs(tmp_path, need, **kw)
    assert f"- {name}: " in supervise(tmp_path, last)
    answer(last, name)
    for i in range(need, 2 * need):
        out = supervise(tmp_path, iteration(tmp_path, f"r{i:02d}", 1, **kw))
        assert (f"- {name}: " in out) is (i == 2 * need - 1), (i, out)


def test_answered_phase_done_of_an_earlier_run_stays_quiet_until_the_next_one(tmp_path):
    bail = {"no_work_bail": {"reason": "phase 7 complete on main; awaiting human branch setup for phase 8"}}
    fired = "- phase-done: an earlier run ended on: phase 7 complete"
    iteration(tmp_path, "r00", 1, **bail)
    d = iteration(tmp_path, "r01", 1, review=GOOD)
    assert fired in supervise(tmp_path, d)
    answer(d, "phase-done")
    assert "Clean: no deep walk needed" in supervise(tmp_path, iteration(tmp_path, "r02", 1, review=GOOD))
    iteration(tmp_path, "r03", 1, **bail)
    assert fired in supervise(tmp_path, iteration(tmp_path, "r04", 1, review=GOOD))


def test_answer_about_one_stuck_item_does_not_reset_another(tmp_path):
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs/SPEC.md").write_text(OPEN + "- [ ] 7.2 [easy] **b**\n")
    other = BATCH.replace("7.1", "7.2")
    last = runs(tmp_path, 5, review=GOOD, dev=lambda i: BATCH if i % 2 == 0 else other)
    out = supervise(tmp_path, last)
    assert "stuck-item: 7.1" in out and "stuck-item: 7.2" not in out
    answer(last, "stuck-item", printed=out)
    out = supervise(tmp_path, iteration(tmp_path, "r05", 1, review=GOOD, dev=other))
    assert "stuck-item: 7.2 was the first pick 3 times" in out and "stuck-item: 7.1" not in out
