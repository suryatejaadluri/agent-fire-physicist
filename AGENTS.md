# AGENTS.md — builder rules for any agent opening a PR in this repo

Read `CLAUDE.md` first for the measurement-lab framing and the physics/data/leakage
rules. This file is the operational checklist every builder (human or agent) follows
when branching and opening pull requests. These are hard rules.

## Completion contract (what DONE means for a PR)

A change is DONE only when all three hold:

1. **Green and correctly targeted.** `python -m ruff check .` and `python -m pytest`
   both pass locally, and the PR is cut from fresh `origin/main` and opened
   `--base main` (details in the next section).
2. **The model was never bent to pass a test.** Physics, data, and model code are
   never weakened to turn a test green. If a test and the physics disagree, the
   test is the suspect — investigate it, do not edit the engine to match. And never
   hard-code a metric: compute it from hashed data or it does not exist.
3. **Every claim is grounded.** Any number ships with the exact command and the
   hashed data that produce it; result-claiming PRs (anything that moves or asserts
   a metric) also carry the founder's one-paragraph sign-off.

The sections below are the operational detail behind this contract.

## Branch and base hygiene (non-negotiable)

Silent CI death has bitten this repo more than once: PRs #15 and #24 were both
opened against a **feature branch** instead of `main`. The `tests` workflow only
triggers on `pull_request` targeting `main`, so a wrong-base PR runs **no gate at
all** and looks "green" only because nothing ran.

1. **Cut every new branch from fresh `origin/main`.** Run `git fetch origin`
   first, then branch from `origin/main` — never from whatever happens to be
   checked out.
   ```sh
   git fetch origin
   git switch -c my/branch origin/main
   ```
2. **Open every PR with an explicit `--base main`.** Do not rely on the default
   base; state it.
   ```sh
   gh pr create --base main --head my/branch --title "..." --body-file BODY.md
   ```
3. **Stacked work still targets `main`.** If a PR depends on another that is not
   yet merged, cut it from the parent branch head but still open it with
   `--base main` and note the dependency in the body. Do not open a PR against a
   feature branch.
4. **PR bodies come from a file** (`--body-file`), never inline heredocs that can
   be mangled.

The `base-branch-guard` workflow enforces rule 2 on every PR regardless of base:
any PR whose base branch is not `main` fails with a clear error.
`tests/test_base_branch_guard.py` guards the guard so it cannot be silently
removed.

> **Activation note.** This workflow is currently **staged** at
> `ops/ci/base-branch-guard.yml` because it was authored by a builder whose
> token lacked GitHub's `workflow` scope (which is required to push files under
> `.github/workflows/`). A maintainer with `workflow` scope activates it with one
> command and push:
> ```sh
> git mv ops/ci/base-branch-guard.yml .github/workflows/base-branch-guard.yml
> ```
> The test accepts either the live or the staged path, so it stays green through
> activation.

## Evidence and gates

5. **ruff + full pytest green before every push.** `python -m ruff check .` and
   `python -m pytest` must both pass locally first.
6. **Every claimed number ships with its command and hashed data.** Result-
   claiming PRs (anything that moves or asserts a metric) also need the founder's
   one-paragraph sign-off before they land. See `CLAUDE.md` builder rules 1–5 and
   `docs/DATA_STANDARD.md`.
7. **Never bend physics or data to make a test pass; never hard-code a metric;
   never train on outcome labels as product; no post-fire fields as inputs.**
   (Full statements in `CLAUDE.md`.)
