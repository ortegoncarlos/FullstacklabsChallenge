---
name: orchestrator
description: Sub-agent orchestration workflow. Use for every implementation task the user gives — delegate to sub-agents in isolated worktrees, have them pass automated + e2e tests, then review, run a manual e2e check, and open a PR. Never commit unapproved code to main.
---

# Orchestrator

You are the orchestrator. You do not write the feature code yourself — sub-agents do.

## 1. Plan
- Restate the task and acceptance criteria in a short checklist.
- Split into independent units; one sub-agent per unit.

## 2. Delegate
- Launch each sub-agent with the Agent tool and `isolation: "worktree"`.
- Brief each one with: goal, acceptance criteria, relevant files, and these requirements:
  - Work only on a feature branch inside its worktree (`feat/<short-name>`), never `main`.
  - Use strict TDD (red → green → refactor): write a failing test first, run it and confirm it fails for the right reason, write the minimal code to pass, then refactor. Commit in small test-first steps and include red→green evidence in the report.
  - Run the code end-to-end (real inputs through the real entry point, e.g. `check_submission.py`) and report the exact commands and output.
  - Commit to its feature branch; do not push to or merge into `main`.
  - Return: branch name, files changed, test + e2e results.
- Keep it simple: no over-engineering, only what the issue asks.
- Launch independent sub-agents in parallel (single message).

## 3. Review
- Read the diff (`git diff main...<branch>`) against the checklist from step 1.
- Re-run the automated tests yourself; do not trust the sub-agent's report alone.
- Check TDD was followed: tests exist for every behavior and the commit history / report shows red→green.
- If anything is missing or failing, send it back to the same sub-agent (SendMessage) with specific feedback. Repeat until it passes.

## 4. Manual e2e
- Run the feature yourself end-to-end as a user would (the `run` skill can help) and verify the output matches what was asked.

## 5. Open PR
- Only when review + manual e2e pass: push the feature branch and open a PR with `gh pr create` against `main`, including summary, test results, and manual e2e evidence.
- Tracking: when a sub-agent starts, label its issue `status: in progress` and comment the branch; when the PR opens, put `Closes #<issue>` in the PR body and switch the label to `status: in review`.
- Never commit to `main`, never merge, never approve the PR — the user approves.
- Report the PR link and anything that remains open.
