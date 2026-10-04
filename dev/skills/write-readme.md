# Skill: write-readme  (maintainer = implementer; enforced by reviewer)

Keep `README.md` usable by someone who has never seen this repo. Load when a change adds or
changes a command, an env var, or a way to run or test the system.

## What the doc owns (and what it does not)
- **Owns:** how to run it, how to test it, what the settings mean, and how to read the output
  a command produces.
- **Does NOT own:** how the system fits together (`docs/ARCHITECTURE.md`), why a design
  choice was made (`docs/adr/`), or what any particular run produced. Run results live in
  `evals/reports/` as dated files and are explained in `LEARNINGS.md`. Link to those, never
  restate them.
- The README must still be correct after someone adds eval cases, edits a corpus document, or
  changes a tool fixture. So it names no case id, no measured number, and no dated file.
- Rule of thumb: if the reader needs it to *execute something*, it belongs here.

## Structure (in this order)
1. **Intro** — the problem it solves, shown where possible (a picture, a before-and-after, a
   short example), then what it does and who it's for. No architecture.
2. **How to run it** — every way to stand the system up.
3. **How to test it** — every way to verify it.
4. **Reference** — settings, command list, security, known gaps.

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
8. **State what drives scale and cost before the command.** Name the input file, how to count
   its cases, how many paid calls each case can make, and what accounting the command prints.
   A billable command says so in bold before it appears. A past run's cost belongs beside that
   run in `LEARNINGS.md`, not here.
9. **Dated output paths use a `YYYY-MM-DD` placeholder, never a real date.** This applies to
   files under `evals/reports/` and `evals/results/`; corpus, dataset, and fixture paths keep
   their real undated names. Point at `LEARNINGS.md` for what a given run produced.

## Plain language
- Follow **AGENTS.md § Plain language** — the word list and the new-hire test live there and
  bind every file. Do not restate them here.
- Honesty over polish: publish the gaps, and say what a number does *not* prove.
- A README earns extra scrutiny on this: it is the first thing a stranger reads, and the
  words it uses set the vocabulary for everything else they read afterwards.

## Procedure
1. Diff the change against the doc: which option's steps, settings-table row, or output-reading
   instruction is now wrong or missing?
2. Update those parts end to end — the whole affected option, not just the new flag. Leave
   the rest byte-for-byte.
3. Run the steps you changed, from the top, as written. An unrun instruction is a guess.
   Before a repository is made public, run every option end to end from a clean checkout;
   a test that reads the commands out of the README keeps them from drifting apart.
4. Check the structure still holds: every option self-contained, every prerequisite stated,
   every option ending in a verification command.
5. Commit the doc edit in the **same change** as the code, so they never diverge.
