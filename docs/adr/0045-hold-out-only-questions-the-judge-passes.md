# ADR-0045: Hold out only questions the judge passes, and check only what it fails

- **Status:** Accepted
- **Date:** 2026-10-21
- **Ring:** 7
- **Supersedes:** In part, ADR-0044 (its sentence that a person reads two full runs of the new
  model's answers before the draw).

## Context

The prompt loop keeps some questions apart from every edit, and retests them after each one. The
judge grades them before and after the edit, and a drop in its grades rejects the edit. So a
held-out question the judge sometimes fails can reject a good edit, whether or not the failure is
real. ADR-0044 planned for a person to read two full runs before the draw, as people did before
the loop could grade saved answers. The loop's design gives that grading to the judge instead, and
the person checks only the failures it finds.

## Decision

The held-out draw leaves out every question the judge failed in any run of the current answer
model, real or not. It also still leaves out every question with a defect in any earlier reading
by a person. A person checks only the answers the judge failed. That check decides whether the loop
has failures worth fixing, but it doesn't change the draw. A dated report lists the questions the
judge failed, and the exclusions file names that report beside the earlier one.

Terms used here:
- **Held-out questions:** the 6 questions the loop keeps apart, to check that an edit breaks no
  question it didn't set out to fix.
- **Retest:** the loop answers the same questions before and after one approved prompt edit, 3
  times each, and the judge grades every answer.
- **Rule 2:** a retest rejects the edit if a held-out question drops from passing in at least 2 of
  3 answers to at most 1 of 3.
- **Review page:** the browser page where a person reads saved answers and records a decision for
  each one.

## Worked examples

### A question the judge passes in every run can be held out

1. On 2026-10-20, Sonnet 5.5 answered `fresh_13` in three runs.
2. The judge passed it each time.
3. No person's reading found a defect in it either, so neither report lists it.
4. So `prompt_loop/data/held_out_exclusions.json` doesn't list it.
5. It is the only question of its type left to draw from, so every draw holds it out.

Test: `prompt_loop/tests/test_split.py::test_split_draws_each_eligible_kind_after_exclusions`.

### A question the judge fails once in three runs

1. The judge failed `fresh_02` in one of the three runs, as an unneeded handoff.
2. In a retest, the judge grades each held-out question three times before an edit.
3. Say it passes `fresh_02` in two of those three answers.
4. After a good edit, it fails `fresh_02` twice, by chance.
5. Rule 2 then rejects the edit, though the edit changed nothing about `fresh_02`.
6. So one failure in any run is enough to leave a question out of the draw.
7. That holds even if the person finds the failure not real. Rule 2 reads the judge's grades.

Test: `prompt_loop/tests/test_split.py::test_exclusions_match_report_defects_and_name_existing_questions`,
which checks that the exclusions file lists every question in the report's judge row.

### The person checks only the answers the judge failed

1. In the second run, the judge failed 3 of the 18 answers.
2. The review page counted the three beside its navigation, and marked each with its kind of
   failure.
3. The person pressed Next failure to move between them, and recorded a decision on each.
4. Their decisions file, `review-decisions-a95df26bd1a6.jsonl`, holds those three rows.

Test: `prompt_loop/tests/test_judge.py::test_repeated_answer_review_choices_round_trip_in_browser`
runs the page in Chrome. It uses two failed answers among 18, and checks that Next failure skips the
answers the judge passed.

### A list that misses a question the judge failed

1. The 2026-10-21 report's judge row names `fresh_01`, `fresh_02`, `fresh_04` and `fresh_14`.
2. Someone leaves `fresh_04` out of the exclusions file.
3. `make check` fails.
4. The test compares the file with every report the file names, and shows `fresh_04` as missing.

Test: `prompt_loop/tests/test_split.py::test_exclusions_match_report_defects_and_name_existing_questions`.

## Alternatives considered

- **Leave out only the failures the person confirms are real.** Rule 2 reads the judge's grades,
  so a false alarm in a retest would still reject a good edit.
- **Have a person read every answer, as ADR-0044 planned.** In these three runs, that is 54
  answers, to find the 7 the judge had already found. The draw doesn't need the other 47.
- **Draw from the earlier list alone.** The draw could then hold out a question the judge fails
  under the new model.

## Consequences

- The person read 7 answers instead of 54.
- A failure the judge misses goes uncounted. The draw can hold out such a question, and a retest
  would miss a real change in it too.
- Each run of the judge can only shrink the pool to draw from. If fewer than 6 types remain, the
  draw refuses, and the person has to agree the held-out count again.
- Revisit this when the judge's model or prompt changes. This judge's failures set the list, and
  another judge may fail different questions.
