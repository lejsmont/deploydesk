# Skill: write-readme  (maintainer = implementer; enforced by reviewer)

Keep `README.md` usable by someone who has never seen this repo. Load when a change adds or
changes a command, an env var, or a way to run or test the system.

## What the doc owns (and what it does not)
- **Owns:** how to run it, how to test it, what the settings mean, what the numbers say.
- **Does NOT own:** how the system fits together (`docs/ARCHITECTURE.md`) or why a design
  choice was made (`docs/adr/`). Link to those, never restate them.
- Rule of thumb: if the reader needs it to *execute something*, it belongs here.

## Structure (in this order)
1. **Intro** — what it does and who it's for, 2-4 sentences. No architecture.
2. **How to run it** — every way to stand the system up.
3. **How to test it** — every way to verify it.
4. **Reference** — settings, command list, results, security, known gaps.

## Rules for the run / test sections
1. **Chooser table first.** Each section opens with a table: option | what you get | who it's
   for. The reader picks a row and never reads the others.
2. **One option = one section, self-contained.** Numbered steps, first to last, from a clean
   machine to a working system.
3. **Every option opens with `**You need:**`** — runtime, keys, Docker, downloaded models,
   cloud CLIs, permissions. State the *absences* too ("no API key, no Docker"): knowing what
   you can skip is what makes an option feel cheap.
4. **A dependency that needs setting up gets its own step, plus a way to check it.** Never
   "requires X" with no route to X. The check is a command with a stated expected result.
5. **Sub-options are subsections (a / b).** A real fork — different store, offline vs live —
   is `2a` / `2b`, each complete on its own.
6. **Repetition beats DRY here.** A step repeated across four options is correct. A reader
   who has to scroll to another section mid-procedure has been failed. This is a deliberate
   exception to the DRY rule in `AGENTS.md`, and it applies to user-facing docs only.
7. **End with verification.** Every option finishes with a command that proves it worked.
8. **State scale, location, and cost before the command.** How many cases, which file they
   live in, where output lands, what it will spend. A billable command says so in bold
   before it appears.

## Plain language (applies to `docs/ARCHITECTURE.md` too)
- Write for a competent engineer who does not know this project. Assume zero patience.
- **Ban the in-group vocabulary.** *bounded, idempotent, fail closed, seam, boundary,
  surface, provenance, deterministic, discriminating, attributable, governed, typed
  abstention, replace-on-ingest, append-only.* Each names something real — say the real
  thing instead: "at most three look-ups", "safe to run twice", "stops instead of guessing",
  "the history can't be edited afterwards".
- **Ring numbers are internal.** A reader has no idea what Ring 2 is. Say what changed.
- Test every sentence: could you say it out loud to a new hire without them asking a
  follow-up? If not, rewrite it. Shorter and plainer always wins.
- Honesty over polish: publish the gaps, and say what a number does *not* prove.

## Procedure
1. Diff the change against the doc: which option's steps, which settings-table row, which
   published number is now wrong or missing?
2. Update those parts end to end — the whole affected option, not just the new flag. Leave
   the rest byte-for-byte.
3. Run the steps you changed, from the top, as written. An unrun instruction is a guess.
4. Check the structure still holds: every option self-contained, every prerequisite stated,
   every option ending in a verification command.
5. Commit the doc edit in the **same change** as the code, so they never diverge.
