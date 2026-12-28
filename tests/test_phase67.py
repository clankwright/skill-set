"""Phase 67 tests: inline the sanitize gate into sst-dev-cycle (H43.1 option 1).

67.1 — the §3 step-5 sanitize gate is read-and-followed IN-SESSION (no
Skill-tool sub-invocation), so no sub-skill return exists anywhere in the dev
cycle to be mistaken for task-completion. The Phase 66 runner commit re-prompt
stays as the generic backstop (its behavior tests live in test_skill_chain.py).
Proprietary dev mirrors are reconciled to base 1.21.0 in their own projects.
"""
import re
from pathlib import Path

import pytest

_REPO = Path(__file__).parent.parent
_DEV_CYCLE = _REPO / "skills" / "dev" / "sst-dev-cycle" / "SKILL.md"


def _ver(text: str) -> tuple:
    m = re.search(r"^version:\s*(\d+)\.(\d+)\.(\d+)", text, re.MULTILINE)
    assert m, "SKILL.md must carry a SemVer version"
    return tuple(int(g) for g in m.groups())


def _base_ver(text: str) -> tuple:
    m = re.search(r"^base-version:\s*(\d+)\.(\d+)\.(\d+)", text, re.MULTILINE)
    assert m, "wrapper must carry a SemVer base-version"
    return tuple(int(g) for g in m.groups())


def test_dev_cycle_version_bumped_for_phase67():
    """67.1: sst-dev-cycle version must be >= 1.21.0."""
    assert _ver(_DEV_CYCLE.read_text()) >= (1, 21, 0)


def test_dev_cycle_sanitize_gate_runs_in_session():
    """67.1: §3 step 5 must instruct running the sanitize scan in-session
    (read the sanitize skill's SKILL.md and follow its Process yourself).
    """
    text = _DEV_CYCLE.read_text()
    assert "sst-sanitize-transferable/SKILL.md" in text, (
        "the gate must name the sanitize skill's SKILL.md as the definition "
        "to read and follow"
    )


def test_dev_cycle_slash_command_block_removed():
    """67.1: the old fenced `/sst-sanitize-transferable <path>` invocation
    command is gone (a path reference to the SKILL.md remains legal).
    """
    text = _DEV_CYCLE.read_text()
    assert "/sst-sanitize-transferable <path-to-SKILL.md>" not in text
