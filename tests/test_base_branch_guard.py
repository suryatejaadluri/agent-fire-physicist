from __future__ import annotations

from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
LIVE_WORKFLOW = PROJECT_ROOT / ".github" / "workflows" / "base-branch-guard.yml"
STAGED_WORKFLOW = PROJECT_ROOT / "ops" / "ci" / "base-branch-guard.yml"
AGENTS = PROJECT_ROOT / "AGENTS.md"
TESTS_WORKFLOW = PROJECT_ROOT / ".github" / "workflows" / "tests.yml"


def _guard_workflow() -> Path:
    # The guard is enforced by a real CI workflow. It lives at LIVE_WORKFLOW once
    # activated; until an actor with `workflow` token scope moves it there, it is
    # parked (with identical content) at STAGED_WORKFLOW. Either location counts.
    return LIVE_WORKFLOW if LIVE_WORKFLOW.exists() else STAGED_WORKFLOW


def test_base_branch_guard_workflow_present() -> None:
    assert LIVE_WORKFLOW.exists() or STAGED_WORKFLOW.exists(), (
        "base-branch-guard workflow is missing from both the live and staged paths"
    )


def test_base_branch_guard_runs_on_all_pull_requests() -> None:
    """The guard must trigger on pull_request WITHOUT a `branches:` filter.

    A `branches: [main]` filter would defeat the purpose: a wrong-base PR would
    never run the guard. The guard must run on every PR regardless of base.
    """
    text = _guard_workflow().read_text(encoding="utf-8")
    assert "pull_request:" in text
    # No branch restriction inside this workflow's triggers. Ignore comment lines
    # (which may mention the word for explanation) and check only active YAML.
    active = "\n".join(
        line for line in text.splitlines() if not line.lstrip().startswith("#")
    )
    assert "branches:" not in active, "guard must run on all PRs, not a filtered set"


def test_base_branch_guard_fails_non_main_base() -> None:
    text = _guard_workflow().read_text(encoding="utf-8")
    assert "base.ref" in text, "guard must inspect the PR base ref"
    assert '!= "main"' in text or "!= 'main'" in text, "guard must compare base to main"
    assert "exit 1" in text, "guard must fail (non-zero) on a non-main base"


def test_tests_workflow_still_scopes_to_main() -> None:
    """Sanity: the main tests gate is still main-scoped, which is exactly why the
    separate always-on guard is needed."""
    text = TESTS_WORKFLOW.read_text(encoding="utf-8")
    assert "pull_request" in text
    assert "main" in text


def test_agents_md_documents_branch_and_base_rules() -> None:
    assert AGENTS.exists(), "AGENTS.md builder rules file is missing"
    text = AGENTS.read_text(encoding="utf-8")
    assert "origin/main" in text
    assert "--base main" in text


def test_agents_md_documents_guard_activation() -> None:
    """AGENTS.md must tell a maintainer how to activate the staged guard workflow."""
    text = AGENTS.read_text(encoding="utf-8")
    assert "base-branch-guard" in text
