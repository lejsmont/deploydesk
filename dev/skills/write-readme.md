# Skill: write-readme  (maintainer = the writer of reader-facing text; enforced by reviewer)

The README and four guides serve a reader who has never seen this repo. This skill covers
`README.md`, `docs/running.md`, `docs/prompt-loop.md`, `docs/reference.md` and
`docs/improvement-loop.md`. Load this skill when a
change adds or changes a command, an env var, a way to run or test the system, or a published
result.

## What each file owns (and what none does)
- **`README.md` owns:** the problem, what the system does and never does without a person, one
  short run path, how it is measured and the results, what to improve next, and links to the
  rest.
- **`docs/running.md` owns:** how to run and test DeployDesk: the run options and the test options.
- **`docs/prompt-loop.md` owns:** how to use the prompt loop, including retesting an approved prompt edit.
- **`docs/reference.md` owns:** what the settings mean, what each command does, and how to read the scores.
- **`docs/improvement-loop.md` owns:** how to use the parked self-improvement loop.
- **None owns:** how the system fits together (`docs/ARCHITECTURE.md`), why a design choice
  was made (`docs/adr/`), or what a run meant (`LEARNINGS.md`). Link to those, never restate
  them.

## README.md, in this order
1. **The first screen** — one line on what DeployDesk is. Link the demo site and say that recorded
   questions need no login. Show one picture of the loop, with a light and a dark version. Then link
   the results, the architecture and the three commands. Keep measured numbers in Results, each
   beside its report.
2. **The problem** — who has it and what it costs them, in plain words, before any command.
3. **What the system does** — its steps in a diagram, then one bullet per step — and what it
   never does without a person. Link the system diagram in `docs/ARCHITECTURE.md`.
4. **One run path** — the fewest commands from a clean checkout to a visible answer, followed by
   the output they print and what each part of it means.
5. **Results** — first why and how it is measured, with a diagram; then the numbers. Every
   figure names the vendor and model that produced it and links the committed report it came
   from. The report carries the date, so the text says "earlier" or "later" instead. A figure
   tied to its report stays true when the question set later changes, because it describes
   that run. The author's own reading of answers sits beside the scores, never folded into
   them. Say what each number does *not* prove.
6. **What to improve next** — changes to how the system works, written as improvements, not as
   shortcomings. A setting someone could change today is not an improvement.
7. **Links** — to `docs/running.md` and the other documents.

No case ids, no dates, no module names beyond the commands themselves, and no internal
milestone or task numbers. Every diagram uses the names and routing that `docs/ARCHITECTURE.md`
uses, and is written in the author's first person where it shows the author.

## The four guides
They must still be correct after someone adds eval cases, edits a corpus document, or changes a
tool fixture. So they name no case id, no measured number, and no dated file.
`docs/running.md` puts the run options before the test options. `docs/prompt-loop.md` puts the
prompt loop's steps in order. `docs/reference.md` puts settings first, then commands, then scores.
`docs/improvement-loop.md` keeps the parked self-improvement loop's steps together.

Rules for the run and test sections in `docs/running.md`:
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
   run in `LEARNINGS.md` or the README's results, not here.
9. **Dated output paths use a `YYYY-MM-DD` placeholder, never a real date.** This applies to
   files under `evals/reports/` and `evals/results/`; corpus, dataset, and fixture paths keep
   their real undated names. Point at `LEARNINGS.md` for what a given run produced.
10. **Each command block runs correctly when pasted whole.** A command that needs a service waits
    until the service is ready. A command needed only sometimes goes in its own block, after the
    sentence that says when.

## Plain language
- Follow `write-for-readers.md` and the terms table in `AGENTS.md`. Do not restate them here.
- Honesty over polish: publish the gaps, and say what a number does *not* prove.
- The README earns extra scrutiny on this: it is the first thing a stranger reads, and the
  words it uses set the vocabulary for everything else they read afterwards.

## Procedure
1. Diff the change against the README and four guides: which option's steps, settings-table row,
   output-reading instruction, or result is now wrong or missing?
2. Update those parts end to end — the whole affected option, not just the new flag. Leave
   the rest byte-for-byte.
3. Run the steps you changed, from the top, as written. An unrun instruction is a guess.
   Before a repository is made public, run every option end to end from a clean checkout;
   a test that reads the commands out of the files keeps them from drifting apart.
4. Check the structure still holds: every option self-contained, every prerequisite stated,
   every option ending in a verification command.
5. Commit the doc edit in the **same change** as the code, so they never diverge.
