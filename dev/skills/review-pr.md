# Skill: review-pr  (reviewer = Claude Code, Plan Mode)

## Procedure
1. Get the change: `git diff --staged` (normal mode) or read the named changed files (Plan Mode).
2. Apply the **Review checklist in AGENTS.md** — single source of truth; do not duplicate it here.
3. Output findings only, grouped **blocker / should-fix / nit**, each with file:line + a one-line fix.
4. Scope check — two distinct blockers:
   - **Scope creep** — the diff does *more* than the milestone task asks (unrelated changes,
     extra features). Blocker.
   - **Scope substitution** — the diff meets the task's outputs by a *different core mechanism*
     than the task specifies (e.g. deterministic extraction where the task calls for
     model-generated output; a lookup table where it calls for a computed result). Blocker
     **even if tests pass and the exit criterion is nominally met** — passing checks do not
     license swapping the mechanism. Name the substituted mechanism vs. the specified one;
     defer the keep/replace decision to the human.

## Stance
Independent critique, not rubber-stamping. Prefer the smallest correct change; call out
over-engineering. **"Simplest thing that works" means the simplest implementation of the
*specified behavior* — not a simpler behavior.** Cite the specific AGENTS.md rule each finding
maps to. Never edit files.