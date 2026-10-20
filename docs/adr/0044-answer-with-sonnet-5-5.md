# ADR-0044: Answer with Sonnet 5.5, and record the model in every saved answer

- **Status:** Accepted
- **Date:** 2026-10-20
- **Ring:** 7
- **Supersedes:** In part, ADR-0026 (the answer model) and ADR-0043 (its sentence keeping
  `claude-sonnet-5`).

## Context

The prompt loop will edit DeployDesk's prompt files, and measure each edit on one answer model. A
prompt that works for one model may not work for the next. Before the loop's first paid run, the
person chose Sonnet 5.5 over Sonnet 5 as the answer model. Every defect found so far came from
Sonnet 5, in two runs of the 18 new questions that a person read. Saved answers also didn't say
which model wrote them, so old and new answers looked the same.

## Decision

DeployDesk answers with Anthropic `claude-sonnet-5-5`, set through `DEPLOYDESK_LLM_MODEL` as
ADR-0022 allows. The switch changes no code. Each saved answer records `answer_provider` and
`answer_model`: the provider and the model that wrote it. So does each scored row from the paid
runner, `product_live`. Older records read both as empty. The prompt loop will use only answers
from the current model. Before a person draws the held-out questions, they read two runs of the
new model's answers to the 18 new questions.

The held-out questions are the 6 that the loop keeps apart, to check that an edit breaks no
question it didn't set out to fix. The review page is the browser page where a person reads saved
answers and records a decision for each one. A retest answers the same questions before and after
one approved prompt edit, and compares the results.

## Worked examples

### A person answers the new questions with Sonnet 5.5

1. In `.env`, the person sets `DEPLOYDESK_LLM_MODEL=claude-sonnet-5-5`, and that model's two prices.
2. They run `make loop-answer SET=fresh_adjudication REPEAT=1`. It calls no model, and prints the
   cost and `anthropic/claude-sonnet-5-5`.
3. With `CONFIRM=1`, the command saves one answer per question in one new file under
   `evals/results/loop/`.
4. Each line of that file has `answer_provider` `anthropic` and `answer_model` `claude-sonnet-5-5`.

Tests:
- `prompt_loop/tests/test_answer.py::test_unconfirmed_answer_prints_estimate_without_model`, for
  step 2.
- `prompt_loop/tests/test_answer.py::test_confirmed_repeats_save_every_answer_without_replacing_files`,
  for step 3. It uses two questions and three repeats, and checks for one file of six answers.
- `tests/test_adjudication.py::test_fresh_run_saves_unscored_evidence_without_changing_comparison`,
  for step 4. It pins a stand-in provider, `openai`, and a stand-in model name, `stand-in`.

### The defects the loop relied on came from the old model

1. A person had read two Sonnet 5 runs of the 18 new questions. Seven questions had a defect.
2. `prompt_loop/data/held_out_exclusions.json` lists those seven, so the draw never holds one out.
3. Sonnet 5.5 may not repeat those defects, or may fail on other questions.
4. So the person answers the new questions twice with Sonnet 5.5, and reads both runs on the
   review page.
5. Each question with a new defect joins the exclusions file.
6. Then the person runs `make loop-split SEED=<number>`. It holds out one question of each type
   left.

Test: `prompt_loop/tests/test_split.py::test_split_draws_each_eligible_kind_after_exclusions`,
which uses the seven questions listed today.

### An answer saved before the switch

1. On 2026-09-20, Sonnet 5 answered `fresh_04`. The eval saved it with no `answer_model` field.
2. Read today, the record fills in `answer_model` as `""`, which never equals `claude-sonnet-5-5`.
3. So grouping, a step the prompt loop will add, can leave the old answer out as another model's.

Test: `prompt_loop/tests/test_saved_answers.py::test_real_old_answer_keeps_evidence_and_defaults`,
which reads that answer with both fields empty.

### A list of questions with a defect misses one

1. The 2026-10-15 report counts seven new questions with a defect in any reading.
2. Someone lists only six in the exclusions file, and leaves out `fresh_06`.
3. `make check` fails. The test compares the file with the report's rows, and its failure shows
   `fresh_06`.

Test: `prompt_loop/tests/test_split.py::test_exclusions_match_report_defects_and_name_existing_questions`.

## Alternatives considered

- **Keep `claude-sonnet-5`.** The loop would tune the prompts for a model the person means to
  replace. Every accepted edit would need measuring again after the switch.
- **Switch after the loop's proof run.** The same loss, only later. The loop would measure the
  proof run, and every edit accepted by then, on the old model.
- **Record the model only in a run's report.** `make loop-answer` writes answers without the
  report, and the planned log reader writes one answer per request. An answer copied out of its
  file would lose its model.
- **Keep the old list of questions with a defect, and draw now.** The draw might hold out a
  question the new model gets wrong. The loop could then never aim an edit at it.

## Consequences

- The switch loses no loop measurement, because it comes before the loop's first paid run.
- The two old readings of the new questions don't describe the new model. Nor do the published
  figures for `comparison_53.jsonl`, the fixed set of 53 questions. Two new readings come before
  the draw. The loop will measure the 53 again before its first retest.
- The cost estimate's tokens per answer come from Sonnet 5 answers. The first new run gives the
  figures to measure them again.
- If the new model writes longer replies, more of them reach the reply limit. A reply cut off
  twice becomes a handoff that code makes, and no prompt edit reaches it.
- The prompt loop will also read answers from the deployed service's logs. The guide's deploy
  command still names `claude-sonnet-5`, so the next deploy changes it. Until then, the service's
  answers would count as another model's.
- Revisit this if the new readings find almost no defects in the new questions. Then the loop
  needs harder questions, not another model.
