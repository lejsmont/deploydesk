# Skill: review-pr  (reviewer = Claude Code, Plan Mode)

## Procedure
1. Get the change: `git diff --staged` (normal mode) or read the named changed files (Plan Mode).
2. Apply the **Review checklist in AGENTS.md** — single source of truth; do not duplicate it here.
3. Output findings only, grouped **blocker / should-fix / nit**, each with file:line + a one-line fix.
4. If the diff exceeds the milestone task's scope, flag it as a blocker (scope creep).

## Stance
Independent critique, not rubber-stamping. Prefer the smallest correct change; call out over-engineering. Cite the specific AGENTS.md rule each finding maps to. Never edit files.