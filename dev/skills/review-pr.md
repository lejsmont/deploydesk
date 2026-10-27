# Skill: review-pr

## Procedure
1. Get the change: read `git diff --staged` or the named changed files.
2. Apply the **Review checklist in AGENTS.md** — single source of truth; do not duplicate it here.
   Check the diff against what the approved plan said it would do.
   For text a person reads, first answer the three questions in `write-for-readers.md` §6.
3. After any answers from step 2, output findings only, grouped **blocker / should-fix / nit**, each with file:line + a one-line fix.
4. Scope check — two distinct blockers:
   - **Scope creep** — the diff does *more* than the milestone task asks (unrelated changes,
     extra features). Blocker.
   - **Scope substitution** — the diff meets the task's outputs by a *different core mechanism*
     than the task specifies (e.g. pulling sentences out of text where the task calls for
     model-generated output; a lookup table where it calls for a computed result). Blocker
     **even if tests pass and the exit criterion is nominally met** — passing checks do not
     license swapping the mechanism. Name the substituted mechanism vs. the specified one;
     defer the keep/replace decision to the human.
     **Worked example — data written into code:** a filename, an id, or a pair of documents is
     a literal in `src/`; a number was tuned until one case passed; or a table grows by one source
     edit per new item. Ask whether a tenth item of this kind needs a data edit or a code edit.
     A code edit is a blocker whatever the measured result. A list may stay in code when adding
     an item must be reviewed, because needing a reviewed code edit is the point.
5. Verify an applied fix by defect class, not only the quoted instances: state
   the class and its positive obligation, then inspect or test every applicable
   occurrence before closing the finding.

## Finding format (every finding)
One finding = one claim:
`[blocker|should-fix|nit] path:line — <what's wrong, one line>. Fix: <one line>. Why: <one line, only if non-obvious>.`
- Verdict and location first; no build-up.
- ≤2 sentences. If it needs more, it's two findings.
- Name the artifact (function/const/file), not the abstract concept. For a
  class defect, name the class and its positive obligation — what every member
  must provide — rather than listing only the instances that exposed it.
- The Why line names the consequence — the plainest words that still name what goes wrong — not a softer restatement of the problem. Test: if it just rephrases the finding ("…is hard to understand"), cut it; say what breaks ("no one can safely change it"). Plain over vivid: swap a metaphor for the mechanism, never for a weaker claim.

## Stance
Independent critique, not rubber-stamping. Prefer the smallest correct change; call out
over-engineering. **"Simplest thing that works" means the simplest implementation of the
*specified behavior* — not a simpler behavior.** Cite the specific AGENTS.md rule each finding
maps to. Never edit files.
