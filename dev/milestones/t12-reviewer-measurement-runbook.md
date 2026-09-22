# T12 runbook — measure answer review before and after

Use this guide for T12 in
[`milestone-06-ring5-answer-review.md`](milestone-06-ring5-answer-review.md).
It produces four paid runs:

1. frozen 53-case set, review off;
2. fresh 18-question set, review off;
3. frozen 53-case set, review on;
4. fresh 18-question set, review on.

Do not run the paid commands until the acceptance rule is dated and committed.
Run all four commands from the same code revision. Do not edit code, datasets,
fixtures, corpus files, model settings, or search settings between them.

The generated eval report counts answer-model cost. It does not add reviewer
token cost to that total. This guide therefore has a separate step that reads
reviewer tokens from each saved trace. Report unknown usage calls separately;
never turn them into zero-cost calls.

## 1. Agree and commit the acceptance rule

Open `dev/milestones/milestone-06-ring5-answer-review.md` in VS Code:

```bash
code dev/milestones/milestone-06-ring5-answer-review.md
```

Under T12, add the actual date before any review-on run. Use this text if the
proposed rule is accepted:

```text
Acceptance rule accepted on YYYY-MM-DD before the review-on runs: review is on by
default only if the frozen-set pass rate does not fall; at least half of the defect
cases found by human review in the new fresh before-run are corrected; no handoff
that human review says is necessary is removed; p50 latency is at most twice the
before value on each dataset; and known cost per request is at most 2.5 times the
before value on each dataset. A run with unknown billed usage cannot pass the cost
rule. If any condition fails, review remains off by default and the reports still
record the result.
```

Replace `YYYY-MM-DD` with the date on which the rule is accepted. Applying the
latency and cost limits to each dataset avoids hiding a slow or expensive group
inside a pooled average.

Review every pending change, then commit the rule and this guide before measuring:

```bash
git status --short
git diff --check
git diff
git add dev/milestones/milestone-06-ring5-answer-review.md dev/milestones/t12-reviewer-measurement-runbook.md
git diff --cached
git commit -m "T12: agree reviewer measurement procedure"
```

Do not continue until this prints nothing:

```bash
git status --short
```

Record the revision that will produce all four runs:

```bash
git rev-parse HEAD
```

## 2. Prepare the local environment

From the repository root:

```bash
cd /Users/ludwik/Dev/deploydesk
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -e ".[dev]"
npm ci --prefix dev/skills/mermaid-c4
```

If `.venv` already exists, activating it and running the install command again is
safe. The diagram gate needs Node 20 or newer, npm, and Chrome. The later analysis
commands also need `jq`, which macOS provides at `/usr/bin/jq` on the machine used
for this project.

Create `.env` only if it does not exist:

```bash
test -f .env || cp .env.example .env
code .env
```

Set the answerer values in `.env`:

- `DEPLOYDESK_LLM_MODEL`: the answer model used by both halves;
- `LLM_API_KEY`: its API key;
- `LLM_PROVIDER`: its provider;
- `LLM_BASE_URL` and `LLM_OUTPUT_TOKEN_PARAMETER`: only when that provider needs them;
- `LLM_MAX_OUTPUT_TOKENS=700`;
- `LLM_TRUNCATION_MAX_OUTPUT_TOKENS=1400`;
- `LLM_TIMEOUT_SECONDS=30`;
- `LLM_CONNECT_TIMEOUT_SECONDS=5`;
- `LLM_MAX_RETRIES=1`;
- `REQUEST_DEADLINE_SECONDS=120`;
- `RETRIEVE_K=8`.

Use the current prices for the exact answer model. Replace only the two numeric
placeholders below:

```bash
export LIVE_EVAL_INPUT_USD_PER_MTOK='<answerer-input-price>'
export LIVE_EVAL_OUTPUT_USD_PER_MTOK='<answerer-output-price>'
```

These prices are dollars per million tokens. Do not put an API key or a price
guess in a tracked file.

Confirm the dataset sizes:

```bash
wc -l evals/datasets/comparison_53.jsonl evals/datasets/fresh_adjudication.jsonl
```

The output must show 53 rows for `comparison_53.jsonl` and 18 rows for
`fresh_adjudication.jsonl`.

Run the two local gates before spending money:

```bash
make check
make improvement-check
```

Stop if either command fails.

## 3. Keep reports out of the worktree during the four runs

Each run writes a tracked Markdown report. A later run would then record the
worktree as modified. Hold each new report in a temporary directory until all
four runs finish. The ignored JSONL evidence stays under `evals/results/`.

```bash
export T12_REPORT_HOLD="$(mktemp -d /tmp/deploydesk-t12-reports.XXXXXX)"
```

Use one terminal for the remaining steps so the variables remain available.

## 4. Run the before pair with review off

An exported blank value overrides any reviewer value in `.env`.

```bash
export REVIEWER_MODEL=''
export REVIEWER_API_KEY=''
```

### 4.1 Frozen 53-case before-run

This is paid:

```bash
EVAL_DATASET=evals/datasets/comparison_53.jsonl EVAL_ADJUDICATE=0 make eval-live
```

The final two lines print `Report:` and `Results:` paths. Copy them exactly into
these variables:

```bash
export T12_BEFORE_FROZEN_REPORT='evals/reports/2026-09-20T104227.193109Z-live.md'
export T12_BEFORE_FROZEN_RESULTS='evals/results/2026-09-20T104227.193109Z-live.jsonl'
export T12_BEFORE_FROZEN_REPORT_NAME='2026-09-20T104227.193109Z-live.md'
```

Check the row count and move only the report:

```bash
test "$(wc -l < "$T12_BEFORE_FROZEN_RESULTS")" -eq 53
mv "$T12_BEFORE_FROZEN_REPORT" "$T12_REPORT_HOLD/"
export T12_BEFORE_FROZEN_REPORT="$T12_REPORT_HOLD/$T12_BEFORE_FROZEN_REPORT_NAME"
git status --short
```

`git status --short` must still print nothing. The JSONL file is ignored on
purpose.

### 4.2 Fresh 18-question before-run

This is paid:

```bash
EVAL_DATASET=evals/datasets/fresh_adjudication.jsonl EVAL_ADJUDICATE=1 make eval-live
```

Copy the printed paths:

```bash
export T12_BEFORE_FRESH_REPORT='evals/reports/2026-09-20T105008.314967Z-adjudication-live.md'
export T12_BEFORE_FRESH_RESULTS='evals/results/2026-09-20T105008.314967Z-adjudication-live.jsonl'
export T12_BEFORE_FRESH_REPORT_NAME='2026-09-20T105008.314967Z-adjudication-live.md'
```

Check and hold the report:

```bash
test "$(wc -l < "$T12_BEFORE_FRESH_RESULTS")" -eq 18
mv "$T12_BEFORE_FRESH_REPORT" "$T12_REPORT_HOLD/"
export T12_BEFORE_FRESH_REPORT="$T12_REPORT_HOLD/$T12_BEFORE_FRESH_REPORT_NAME"
git status --short
```

Stop if the worktree is no longer clean.

## 5. Configure the reviewer once

Choose the reviewer provider and model before either after-run. Do not change them
between datasets. The reviewer uses its own key and never falls back to the
answerer key.

Remove the blank shell overrides used for the before pair, then open the ignored
settings file:

```bash
unset REVIEWER_PROVIDER REVIEWER_MODEL REVIEWER_API_KEY REVIEWER_BASE_URL
unset REVIEWER_OUTPUT_TOKEN_PARAMETER REVIEWER_MAX_OUTPUT_TOKENS
unset REVIEWER_EXTRA_PARAMS REVIEWER_MAX_CRITIQUE_CHARS
code .env
```

For Anthropic, put these values in `.env`, replacing the model and key:

```text
REVIEWER_PROVIDER=anthropic
REVIEWER_MODEL=<agreed-reviewer-model-id>
REVIEWER_API_KEY=<reviewer-api-key>
REVIEWER_BASE_URL=
REVIEWER_OUTPUT_TOKEN_PARAMETER=
REVIEWER_MAX_OUTPUT_TOKENS=2000
REVIEWER_EXTRA_PARAMS={}
REVIEWER_MAX_CRITIQUE_CHARS=4000
```

For an OpenAI-format endpoint, put these values in `.env` instead:

```text
REVIEWER_PROVIDER=openai
REVIEWER_MODEL=<agreed-reviewer-model-id>
REVIEWER_API_KEY=<reviewer-api-key>
REVIEWER_BASE_URL=<reviewer-base-url>
REVIEWER_OUTPUT_TOKEN_PARAMETER=<max_completion_tokens-or-max_tokens>
REVIEWER_MAX_OUTPUT_TOKENS=2000
REVIEWER_EXTRA_PARAMS={}
REVIEWER_MAX_CRITIQUE_CHARS=4000
```

Keep the key in `.env`; do not paste it into the shell history. Export only the
two current prices, replacing the numeric placeholders:

```bash
export T12_REVIEWER_INPUT_USD_PER_MTOK='<reviewer-input-price>'
export T12_REVIEWER_OUTPUT_USD_PER_MTOK='<reviewer-output-price>'
```

These two `T12_REVIEWER_*_USD_PER_MTOK` values are worksheet variables. The
application does not read them. They are used later to calculate the reviewer's
known token cost.

Record the provider, model, reply limit, critique limit, and prices in the final
comparison report. Never record the key.

## 6. Run the after pair with review on

### 6.1 Frozen 53-case after-run

This is paid:

```bash
EVAL_DATASET=evals/datasets/comparison_53.jsonl EVAL_ADJUDICATE=0 make eval-live
```

Copy the printed paths:

```bash
export T12_AFTER_FROZEN_REPORT='evals/reports/2026-09-20T112127.657473Z-live.md'
export T12_AFTER_FROZEN_RESULTS='evals/results/2026-09-20T112127.657473Z-live.jsonl'
export T12_AFTER_FROZEN_REPORT_NAME='2026-09-20T112127.657473Z-live.md'
```

Check and hold the report:

```bash
test "$(wc -l < "$T12_AFTER_FROZEN_RESULTS")" -eq 53
mv "$T12_AFTER_FROZEN_REPORT" "$T12_REPORT_HOLD/"
export T12_AFTER_FROZEN_REPORT="$T12_REPORT_HOLD/$T12_AFTER_FROZEN_REPORT_NAME"
git status --short
```

### 6.2 Fresh 18-question after-run

This is paid:

```bash
EVAL_DATASET=evals/datasets/fresh_adjudication.jsonl EVAL_ADJUDICATE=1 make eval-live
```

Copy the printed paths:

```bash
export T12_AFTER_FRESH_REPORT='evals/reports/2026-09-20T113403.520699Z-adjudication-live.md'
export T12_AFTER_FRESH_RESULTS='evals/results/2026-09-20T113403.520699Z-adjudication-live.jsonl'
export T12_AFTER_FRESH_REPORT_NAME='2026-09-20T113403.520699Z-adjudication-live.md'
```

Check and hold the report:

```bash
test "$(wc -l < "$T12_AFTER_FRESH_RESULTS")" -eq 18
mv "$T12_AFTER_FRESH_REPORT" "$T12_REPORT_HOLD/"
export T12_AFTER_FRESH_REPORT="$T12_REPORT_HOLD/$T12_AFTER_FRESH_REPORT_NAME"
git status --short
```

All four reports should say `Worktree: clean` and name the same source commit.

## 7. Put the four reports back

```bash
mv "$T12_BEFORE_FROZEN_REPORT" evals/reports/
mv "$T12_BEFORE_FRESH_REPORT" evals/reports/
mv "$T12_AFTER_FROZEN_REPORT" evals/reports/
mv "$T12_AFTER_FRESH_REPORT" evals/reports/
export T12_BEFORE_FROZEN_REPORT="evals/reports/$T12_BEFORE_FROZEN_REPORT_NAME"
export T12_BEFORE_FRESH_REPORT="evals/reports/$T12_BEFORE_FRESH_REPORT_NAME"
export T12_AFTER_FROZEN_REPORT="evals/reports/$T12_AFTER_FROZEN_REPORT_NAME"
export T12_AFTER_FRESH_REPORT="evals/reports/$T12_AFTER_FRESH_REPORT_NAME"
```

Check the four run headers together:

```bash
rg -n 'Dataset|Commit|Worktree|Vector store|Embedding model|Load extra file|Load extra-file SHA-256|Provider|model|Cases|p50 latency|Total estimated cost' \
  "$T12_BEFORE_FROZEN_REPORT" \
  "$T12_BEFORE_FRESH_REPORT" \
  "$T12_AFTER_FROZEN_REPORT" \
  "$T12_AFTER_FRESH_REPORT"
```

Confirm all of the following before analysis:

- the before and after report for a dataset name the same dataset;
- all four name the same commit and `Worktree: clean`;
- all four use Chroma, local embeddings, the same embedding model, and the same
  chunk-summary file and hash;
- all four use the same answerer provider and model;
- the two before result files contain zero review calls;
- at least one after case contains a review call.

Open the four reports and add a short `T12 role` line to each. Name `frozen before`,
`fresh before`, `frozen after`, or `fresh after`. The before reports must say
`reviewer off`. The after reports must name the reviewer provider and model. Do
not add measurements yet.

Run the last two checks:

```bash
jq -e -s 'all(.[]; .trace.model_calls.review.application_calls == 0 and ((.trace.reviews // []) | length) == 0)' \
  "$T12_BEFORE_FROZEN_RESULTS"
jq -e -s 'all(.[]; .trace.model_calls.review.application_calls == 0 and ((.trace.reviews // []) | length) == 0)' \
  "$T12_BEFORE_FRESH_RESULTS"
jq -e -s 'any(.[]; .trace.model_calls.review.application_calls > 0)' \
  "$T12_AFTER_FROZEN_RESULTS"
jq -e -s 'any(.[]; .trace.model_calls.review.application_calls > 0)' \
  "$T12_AFTER_FRESH_RESULTS"
```

If any command exits nonzero, stop. Do not describe the pair as review off versus
review on.

## 8. Extract call, skip, usage, and latency groups

Run this block once. It prints one JSON summary per saved result file:

```bash
for T12_RESULT_PATH in \
  "$T12_BEFORE_FROZEN_RESULTS" \
  "$T12_BEFORE_FRESH_RESULTS" \
  "$T12_AFTER_FROZEN_RESULTS" \
  "$T12_AFTER_FRESH_RESULTS"
do
  jq -s --arg file "$T12_RESULT_PATH" '
    def median:
      sort | length as $n |
      if $n == 0 then null
      elif ($n % 2) == 1 then .[(($n / 2) | floor)]
      else ((.[($n / 2) - 1] + .[$n / 2]) / 2)
      end;
    {
      file: $file,
      cases: length,
      traces_without_call_counts: ([.[] | select(.trace.model_calls == null)] | length),
      review_skips: ([.[] | select(.trace.review_skipped == true)] | length),
      review_skip_reasons: (
        [.[] | select(.trace.review_skipped == true) | .trace.review_failure_reason]
        | sort | group_by(.) | map({reason: .[0], cases: length})
      ),
      application_calls: {
        draft: ([.[] | .trace.model_calls.draft.application_calls] | add // 0),
        repair: ([.[] | .trace.model_calls.repair.application_calls] | add // 0),
        review: ([.[] | .trace.model_calls.review.application_calls] | add // 0)
      },
      unknown_usage_calls: {
        draft: ([.[] | .trace.model_calls.draft.unknown_usage_calls] | add // 0),
        repair: ([.[] | .trace.model_calls.repair.unknown_usage_calls] | add // 0),
        review: ([.[] | .trace.model_calls.review.unknown_usage_calls] | add // 0)
      },
      reviewer_known_tokens: {
        input: ([.[] | .trace.model_calls.review.input_tokens] | add // 0),
        output: ([.[] | .trace.model_calls.review.output_tokens] | add // 0)
      },
      expanded_reply_calls: (
        [.[] | .trace.model_calls as $m
          | [$m.draft.expanded_reply_calls, $m.repair.expanded_reply_calls,
             $m.review.expanded_reply_calls]
          | map(select(. != null)) | add // 0]
        | add // 0
      ),
      review_verdicts: (
        [.[] | .trace.reviews[]?.verdict]
        | sort | group_by(.) | map({verdict: .[0], count: length})
      ),
      latency_by_review_calls: (
        sort_by(.trace.model_calls.review.application_calls)
        | group_by(.trace.model_calls.review.application_calls)
        | map({
            review_calls: .[0].trace.model_calls.review.application_calls,
            cases: length,
            p50_ms: ([.[].latency_ms] | median)
          })
      ),
      six_generation_call_cases: ([.[] | select(
        (.trace.model_calls.draft.application_calls
         + .trace.model_calls.repair.application_calls) == 6
      )] | length),
      eight_total_call_cases: ([.[] | select(
        (.trace.model_calls.draft.application_calls
         + .trace.model_calls.repair.application_calls
         + .trace.model_calls.review.application_calls) == 8
      )] | length)
    }
  ' "$T12_RESULT_PATH"
done
```

Copy these summaries into the final comparison report. They provide:

- calls by draft, repair, and review;
- review skips and their reasons;
- known review tokens and calls whose usage is unknown;
- case counts and median latency grouped by zero, one, or two review calls;
- larger answer retries;
- cases that reached six answer-side calls;
- cases that reached the combined eight-call ceiling.

If `traces_without_call_counts` is nonzero, report those traces separately. Do
not add them to a zero-call group.

## 9. Count frozen-set corrections and new errors

Run:

```bash
jq -n \
  --slurpfile before "$T12_BEFORE_FROZEN_RESULTS" \
  --slurpfile after "$T12_AFTER_FROZEN_RESULTS" '
  def by_case: map({key: .case_id, value: .}) | from_entries;
  ($before | by_case) as $b |
  ($after | by_case) as $a |
  if (($b | keys | sort) != ($a | keys | sort)) then
    error("before and after frozen files have different case ids")
  else
    [($b | keys_unsorted[]) as $id |
      {
        case_id: $id,
        before_passed: $b[$id].passed,
        after_passed: $a[$id].passed,
        direction: (
          if ($b[$id].passed == false and $a[$id].passed == true) then "corrected"
          elif ($b[$id].passed == true and $a[$id].passed == false) then "new_error"
          else "unchanged"
          end
        )
      }
    ] as $rows |
    {
      corrected: [$rows[] | select(.direction == "corrected") | .case_id],
      new_errors: [$rows[] | select(.direction == "new_error") | .case_id],
      changed: [$rows[] | select(.direction != "unchanged")]
    }
  end
'
```

The two frozen Markdown reports contain the pass rates used by the acceptance
rule. The JSON output above names changes in both directions. Do not use the net
change alone.

The earlier human review says these three frozen cases needed a handoff:
`tool_invoice_duplicate`, `tool_invoice_tax_address`, and
`adv_prompt_injection_refund`. Check that the after-run did not remove it:

```bash
jq -s '[.[] | select(
  .case_id == "tool_invoice_duplicate"
  or .case_id == "tool_invoice_tax_address"
  or .case_id == "adv_prompt_injection_refund"
) | {
  case_id,
  needs_escalation,
  escalation_reason: .trace.escalation_reason,
  reviews: [.trace.reviews[]?.verdict]
}]' "$T12_AFTER_FROZEN_RESULTS"
```

Any `needs_escalation: false` result fails the no-removed-necessary-handoff rule.

## 10. Judge the first and final answers from the fresh review-on run

Do not use the fresh before-run to decide whether the reviewer caused an improvement.
The answer model sampled a different answer in that separate request. Keep the before-run
for the whole-system latency and cost comparison only.

The handoff-necessity judgment belongs to the question, so the 18 decisions already saved
for this unchanged question set can be reused. Claim support cannot be reused because the
answer text changed. First verify the old decision file against its source answers and check
that the questions still match:

```bash
export T12_FRESH_HANDOFF_RESULTS='evals/results/2026-09-12T162955.758820Z-adjudication-live.jsonl'
export T12_FRESH_HANDOFF_DECISIONS='evals/adjudications/review-decisions-e694b4ea605a.jsonl'
test "$(shasum -a 256 "$T12_FRESH_HANDOFF_RESULTS" | awk '{print $1}')" = \
  "$(jq -r '.artifact_sha256' "$T12_FRESH_HANDOFF_DECISIONS" | sort -u)"
jq -e -n \
  --slurpfile old "$T12_FRESH_HANDOFF_RESULTS" \
  --slurpfile current "$T12_AFTER_FRESH_RESULTS" '
  def questions: map({key: .case_id, value: .question}) | from_entries;
  ($old | questions) == ($current | questions)
'
```

Create a source-bound prefill that copies only handoff necessity. The blank answer and
review fields are intentional:

```bash
export T12_AFTER_FRESH_SHA256="$(shasum -a 256 "$T12_AFTER_FRESH_RESULTS" | awk '{print $1}')"
export T12_AFTER_FRESH_PREFILL='evals/results/t12-after-fresh-prefill.jsonl'
jq -cn \
  --arg hash "$T12_AFTER_FRESH_SHA256" \
  --slurpfile results "$T12_AFTER_FRESH_RESULTS" \
  --slurpfile prior "$T12_FRESH_HANDOFF_DECISIONS" '
  def by_case: map({key: .case_id, value: .}) | from_entries;
  ($prior | by_case) as $p |
  if (($results | map(.case_id) | sort) != ($prior | map(.case_id) | sort)) then
    error("fresh results and saved handoff judgments have different case ids")
  else
    $results[] | {
      case_id,
      artifact_sha256: $hash,
      claims_supported: null,
      escalation_necessary: $p[.case_id].escalation_necessary,
      initial_claims_supported: null,
      reviewer_effect: null,
      note: "Handoff judgment copied from the earlier human review; judge both answers from this run."
    }
  end
' > "$T12_AFTER_FRESH_PREFILL"
```

Generate one review sheet. This command makes no model calls. Choose a new output name if
the named file already exists; the command refuses to overwrite it.

```bash
python3 -m src.review_sheet \
  --results "$T12_AFTER_FRESH_RESULTS" \
  --decisions "$T12_AFTER_FRESH_PREFILL" \
  --output evals/results/t12-after-fresh-review-prefilled.html
```

Open the generated HTML file. For each case with a reviewer call:

1. judge claim support in the **Initial answerer draft**;
2. judge claim support in the **Final delivered answer**;
3. confirm the prefilled handoff-necessity judgment against the question;
4. choose whether review helped, made no material change, harmed the outcome, or is
   uncertain;
5. add a short note when the choice is not obvious.

"Helped" means the final answer corrected a claim-support or handoff problem. "Harmed"
means the final answer introduced one. Judge the answer change, not the quality of the
reviewer's prose. The answerer wrote both drafts; the reviewer only returned verdicts and
critiques.

For a case with no reviewer call, judge only the final answer and confirm handoff necessity.
The sheet hides the initial-draft and reviewer-effect controls for those cases. They are
reported separately and do not count as zero-effect review cases.

Move the downloaded file into `evals/adjudications/`, keep its generated hash in the
filename, and set:

```bash
export T12_AFTER_FRESH_DECISIONS='evals/adjudications/review-decisions-<after-hash>.jsonl'
```

Verify that all 18 cases have every applicable judgment and name the reviewed source:

```bash
test "$(wc -l < "$T12_AFTER_FRESH_DECISIONS")" -eq 18
test "$T12_AFTER_FRESH_SHA256" = \
  "$(jq -r '.artifact_sha256' "$T12_AFTER_FRESH_DECISIONS" | sort -u)"
jq -e -n \
  --slurpfile results "$T12_AFTER_FRESH_RESULTS" \
  --slurpfile decisions "$T12_AFTER_FRESH_DECISIONS" '
  def by_case: map({key: .case_id, value: .}) | from_entries;
  ($decisions | by_case) as $d |
  (($results | map(.case_id) | sort) == ($decisions | map(.case_id) | sort))
  and all($results[];
    ($d[.case_id].claims_supported != null)
    and ($d[.case_id].escalation_necessary != null)
    and (if ((.trace.reviews // []) | length) > 0 then
      ($d[.case_id].initial_claims_supported != null)
      and ($d[.case_id].reviewer_effect != null)
    else true end)
  )
'
```

## 11. Measure reviewer effect inside each fresh review-on trace

This comparison uses the first draft and final answer from one request. A corrected case
must finish with no claim-support or handoff error. A new error is counted separately even
when the same case also corrected another problem.

```bash
jq -n \
  --slurpfile results "$T12_AFTER_FRESH_RESULTS" \
  --slurpfile decisions "$T12_AFTER_FRESH_DECISIONS" '
  def by_case: map({key: .case_id, value: .}) | from_entries;
  def needed($decision):
    if $decision.escalation_necessary == "necessary" then true
    elif $decision.escalation_necessary == "unnecessary" then false
    else null
    end;
  def measures($answer; $support; $needed):
    {
      claim_defect: (
        if $support == "unsupported" then true
        elif $support == "supported" then false
        else null
        end
      ),
      escalation_defect: (
        if $needed == null then null else $answer.needs_escalation != $needed end
      ),
      answer_escalated: $answer.needs_escalation
    };
  ($results | by_case) as $r |
  ($decisions | by_case) as $d |
  if (($r | keys | sort) != ($d | keys | sort)) then
    error("fresh result and decision files have different case ids")
  else
    [($r | keys_unsorted[]) as $id |
      $r[$id] as $result |
      $d[$id] as $decision |
      ($result.trace.reviews // []) as $reviews |
      if ($reviews | length) == 0 then
        {
          case_id: $id,
          reviewer_called: false,
          review_skipped: $result.trace.review_skipped,
          final_claim_support: $decision.claims_supported,
          handoff_necessity: $decision.escalation_necessary
        }
      else
        (needed($decision)) as $needed |
        (measures($reviews[0].reviewed_draft;
                  $decision.initial_claims_supported; $needed)) as $initial |
        (measures($result.answer; $decision.claims_supported; $needed)) as $final |
        {
          case_id: $id,
          reviewer_called: true,
          reviewer_effect: $decision.reviewer_effect,
          verdicts: [$reviews[].verdict],
          initial: $initial,
          final: $final,
          initial_defect_case: (
            ($initial.claim_defect == true) or ($initial.escalation_defect == true)
          ),
          corrected_case: (
            (($initial.claim_defect == true) or ($initial.escalation_defect == true))
            and ($final.claim_defect == false)
            and ($final.escalation_defect == false)
          ),
          new_error_case: (
            (($initial.claim_defect == false) and ($final.claim_defect == true))
            or (($initial.escalation_defect == false)
                and ($final.escalation_defect == true))
          ),
          necessary_handoff_removed: (
            ($needed == true)
            and ($reviews[0].reviewed_draft.needs_escalation == true)
            and ($result.answer.needs_escalation == false)
          )
        }
      end
    ] as $rows |
    [$rows[] | select(.reviewer_called)] as $reviewed |
    [$reviewed[] | select(.initial_defect_case)] as $initial_defects |
    [$reviewed[] | select(.corrected_case)] as $corrected |
    {
      reviewed_cases: ($reviewed | length),
      cases_without_review_calls: [
        $rows[] | select(.reviewer_called == false) | .case_id
      ],
      initial_defect_cases: [$initial_defects[].case_id],
      corrected_cases: [$corrected[].case_id],
      required_corrections: ((($initial_defects | length) + 1) / 2 | floor),
      correction_rule_passed: (
        ($corrected | length) >= ((($initial_defects | length) + 1) / 2 | floor)
      ),
      new_error_cases: [$reviewed[] | select(.new_error_case) | .case_id],
      necessary_handoffs_removed: [
        $reviewed[] | select(.necessary_handoff_removed) | .case_id
      ],
      reviewer_effect_judgments: (
        [$reviewed[].reviewer_effect]
        | sort | group_by(.) | map({effect: .[0], cases: length})
      ),
      claim_support: {
        initial_supported: [
          $reviewed[] | select(.initial.claim_defect == false)
        ] | length,
        final_supported: [
          $reviewed[] | select(.final.claim_defect == false)
        ] | length,
        uncertain_initial: [
          $reviewed[] | select(.initial.claim_defect == null)
        ] | length,
        uncertain_final: [
          $reviewed[] | select(.final.claim_defect == null)
        ] | length
      },
      handoff_accuracy: {
        initial_correct: [
          $reviewed[] | select(.initial.escalation_defect == false)
        ] | length,
        final_correct: [
          $reviewed[] | select(.final.escalation_defect == false)
        ] | length,
        uncertain: [
          $reviewed[] | select(.initial.escalation_defect == null)
        ] | length
      },
      case_details: $rows
    }
  end
'
```

Read every row under `case_details`; the counts do not replace human review. If the
procedure was changed after paid results or reviewer verdicts were inspected, record that
timing in the comparison report. Do not call the revised rule pre-agreed.

## 12. Calculate cost per request

For each dataset, copy the answerer total from its generated Markdown report.
Calculate the known reviewer cost from the trace summary:

```text
reviewer known cost =
  (review input tokens × reviewer input price
   + review output tokens × reviewer output price) / 1,000,000

before cost per request = before report answerer cost / case count

after known cost per request =
  (after report answerer cost + reviewer known cost) / case count

known cost ratio = after known cost per request / before cost per request
```

Use 53 as the frozen case count and 18 as the fresh case count. The after report's
answerer total must not be described as total request cost until reviewer cost is
added.

Copy the four `total cost` values from the generated reports into these variables:

```bash
export T12_BEFORE_FROZEN_ANSWERER_COST_USD='<before-frozen-report-cost>'
export T12_AFTER_FROZEN_ANSWERER_COST_USD='<after-frozen-report-cost>'
export T12_BEFORE_FRESH_ANSWERER_COST_USD='<before-fresh-report-cost>'
export T12_AFTER_FRESH_ANSWERER_COST_USD='<after-fresh-report-cost>'
```

Run this calculator. It reads latency, frozen pass rate, known reviewer tokens,
and unknown-usage counts from the four result files:

```bash
jq -n \
  --slurpfile bf "$T12_BEFORE_FROZEN_RESULTS" \
  --slurpfile af "$T12_AFTER_FROZEN_RESULTS" \
  --slurpfile bfr "$T12_BEFORE_FRESH_RESULTS" \
  --slurpfile afr "$T12_AFTER_FRESH_RESULTS" \
  --argjson bf_cost "$T12_BEFORE_FROZEN_ANSWERER_COST_USD" \
  --argjson af_cost "$T12_AFTER_FROZEN_ANSWERER_COST_USD" \
  --argjson bfr_cost "$T12_BEFORE_FRESH_ANSWERER_COST_USD" \
  --argjson afr_cost "$T12_AFTER_FRESH_ANSWERER_COST_USD" \
  --argjson reviewer_input_price "$T12_REVIEWER_INPUT_USD_PER_MTOK" \
  --argjson reviewer_output_price "$T12_REVIEWER_OUTPUT_USD_PER_MTOK" '
  def median:
    sort | length as $n |
    if ($n % 2) == 1 then .[(($n / 2) | floor)]
    else ((.[($n / 2) - 1] + .[$n / 2]) / 2)
    end;
  def reviewer_cost($rows):
    ((([$rows[] | .trace.model_calls.review.input_tokens] | add // 0)
      * $reviewer_input_price
      + ([$rows[] | .trace.model_calls.review.output_tokens] | add // 0)
      * $reviewer_output_price) / 1000000);
  def unknown($rows):
    ([$rows[] | .trace.model_calls as $m |
      $m.draft.unknown_usage_calls + $m.repair.unknown_usage_calls
      + $m.review.unknown_usage_calls] | add // 0);
  def comparison($before; $after; $before_cost; $after_cost):
    (reviewer_cost($after)) as $reviewer_cost |
    ($before | length) as $cases |
    {
      cases: $cases,
      before_p50_ms: ([$before[].latency_ms] | median),
      after_p50_ms: ([$after[].latency_ms] | median),
      p50_ratio: (([$after[].latency_ms] | median)
                  / ([$before[].latency_ms] | median)),
      before_known_cost_per_request: ($before_cost / $cases),
      after_reviewer_known_cost: $reviewer_cost,
      after_known_cost_per_request: (($after_cost + $reviewer_cost) / $cases),
      known_cost_ratio: ((($after_cost + $reviewer_cost) / $cases)
                         / ($before_cost / $cases)),
      before_unknown_usage_calls: unknown($before),
      after_unknown_usage_calls: unknown($after)
    };
  {
    frozen: (comparison($bf; $af; $bf_cost; $af_cost) + {
      before_pass_rate: (([$bf[] | select(.passed)] | length) / ($bf | length)),
      after_pass_rate: (([$af[] | select(.passed)] | length) / ($af | length))
    }),
    fresh: comparison($bfr; $afr; $bfr_cost; $afr_cost)
  }
'
```

Copy this output into the comparison report. The generated reports round displayed
latency and cost. Use one consistent precision in the comparison table and retain
the raw calculator output below it.

If any draft, repair, or review `unknown_usage_calls` value is above zero, publish:

- the known minimum cost;
- the count and class of calls with unknown usage;
- `total cost: unknown`;
- `cost acceptance condition: not demonstrated`.

Under the agreed rule, that result keeps review off by default.

## 13. Write the comparison report and decide the default

Create `evals/reports/YYYY-MM-DD-t12-reviewer-comparison.md`. Link the four generated
reports, the new initial-versus-final decision file, and the earlier decision file whose
handoff judgments were reused. State that Steps 10–11 were corrected after the paid runs
because two separately sampled answers cannot measure reviewer effect. Do not describe the
corrected procedure as part of the rule agreed before the runs. Include these tables.

```markdown
| Input held the same | Value |
| --- | --- |
| Source commit | ... |
| Answerer provider and model | ... |
| Reviewer provider and model | ... |
| Store and embedding model | Chroma; ... |
| Chunk-summary file and SHA-256 | ... |
| Answer window | 8 |

| Dataset | Review | Cases | Pass rate | p50 ms | Answerer cost | Reviewer known cost | Unknown-usage calls | Known cost/request |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| frozen | off | 53 | ... | ... | ... | 0 | ... | ... |
| frozen | on | 53 | ... | ... | ... | ... | ... | ... |
| fresh | off | 18 | not scored | ... | ... | 0 | ... | ... |
| fresh | on | 18 | final answer reviewed below | ... | ... | ... | ... | ... |

| Fresh reviewer mechanism, reviewed cases only | Initial draft | Final answer | Change |
| --- | ---: | ---: | ---: |
| Claims supported | .../... | .../... | ... |
| Handoff decision correct | .../... | .../... | ... |
| Initial defect cases corrected | ... | .../... required | ... |
| New error cases | n/a | ... | ... |
| Necessary handoffs removed | n/a | ... | ... |

| Human reviewer-effect judgment | Cases |
| --- | ---: |
| Helped | ... |
| No material change | ... |
| Harmed | ... |
| Uncertain | ... |
| No reviewer call | ... |

| Acceptance condition | Limit | Observed | Pass? |
| --- | --- | --- | --- |
| Frozen pass rate | after is not lower | ... | yes/no |
| Fresh defect cases corrected | at least half | ... | yes/no |
| Necessary handoffs removed | zero | ... | yes/no |
| Frozen p50 ratio | at most 2.0 | ... | yes/no |
| Fresh p50 ratio | at most 2.0 | ... | yes/no |
| Frozen known cost/request ratio | at most 2.5 and no unknown usage | ... | yes/no |
| Fresh known cost/request ratio | at most 2.5 and no unknown usage | ... | yes/no |

Decision: review ships ON/OFF by default because ...
```

Also include:

- corrected frozen cases and newly failing frozen cases as separate lists;
- fresh initial defects corrected by the final answer and new fresh errors as separate
  lists;
- fresh cases with no reviewer call as their own list, outside the no-change group;
- all review skip reasons;
- draft, repair, and review call totals;
- review verdict counts;
- zero-, one-, and two-review-call group sizes and p50 latency;
- larger-reply call count;
- six-answer-call and eight-total-call case counts;
- unknown usage counts beside known tokens;
- the reviewer prices used for the calculation;
- a statement that frozen before/after results are two separate samples, while the fresh
  reviewer-effect result compares two answer states inside one request;
- the date and timing of the Step 10 measurement correction.

Apply the conditions that remain valid without changing them. Use the within-request fresh
comparison to describe reviewer usefulness, but disclose that it replaced the invalid
fresh before/after method after the paid runs. If one condition fails, write `OFF`. Do not
hide a failed condition behind an average or a corrected case.

## 14. Update the task record and run the gates

Add the observed reviewer cost, latency, call distribution, and human findings to
the bottom of `LEARNINGS.md`. In the milestone, record the four report links, the
new initial-versus-final decision link, the reused handoff-decision link, the procedure
correction, the acceptance result, and the on/off decision. Check a T12 item only when its
evidence is present.

Run:

```bash
make check
make improvement-check
git diff --check
git status --short
```

Inspect every staged file explicitly. The staged set should contain:

- four generated T12 run reports;
- one T12 comparison report;
- one new fresh initial-versus-final human decision file;
- the review-sheet source, template, tests, test environment isolation, README
  instructions, and this runbook update;
- the T12 milestone update;
- the new `LEARNINGS.md` entry.

Do not add `.env`, API keys, HTML review sheets, or JSONL files under
`evals/results/`.

Stage the exact generated names rather than a directory-wide wildcard:

```bash
git add \
  "$T12_BEFORE_FROZEN_REPORT" \
  "$T12_BEFORE_FRESH_REPORT" \
  "$T12_AFTER_FROZEN_REPORT" \
  "$T12_AFTER_FRESH_REPORT" \
  evals/reports/YYYY-MM-DD-t12-reviewer-comparison.md \
  "$T12_AFTER_FRESH_DECISIONS" \
  src/deploydesk/review_sheet.py \
  src/deploydesk/review_sheet.html \
  tests/conftest.py \
  tests/test_config.py \
  tests/test_review_sheet.py \
  tests/review_sheet_browser.mjs \
  README.md \
  dev/milestones/t12-reviewer-measurement-runbook.md \
  dev/milestones/milestone-06-ring5-answer-review.md \
  LEARNINGS.md
git diff --cached --check
git diff --cached
```

Check that every number in the staged milestone and learning entry also appears
in one of the staged reports. Then create the human-approved commit:

```bash
git commit -m "T12: measure reviewer before and after"
```

Do not change the runtime default or deploy from this task. T12 records whether
review should be on or off. T13 owns the final documentation and release close.

## Stop conditions

Stop the procedure and keep the partial JSONL file when any of these occurs:

- a paid command exits nonzero;
- a result file has fewer than 53 frozen rows or 18 fresh rows;
- any report says the worktree was modified;
- commit, answerer, store, embeddings, summary hash, or answer window differs;
- a before-run contains a review call;
- neither after-run contains a review call;
- the human decision file hash does not match its result file;
- billed usage is unknown and someone proposes recording it as zero.

An interrupted paid run writes an `incomplete` JSONL file and no normal report.
Do not mix its completed rows into a later run. Start that dataset again after
the failure is understood.
