# ADR-0042: Require answer support before closing a paid case

- **Status:** Accepted
- **Date:** 2026-10-01
- **Ring:** 6

## Context

A person can ask to close a case after an implementer changes an answer.
The loop judge, a paid model check that a person runs by hand, checks the answer against the reviewer's required sentence and against the policy text and tool result used to produce it.
The loop saved only the sentence check, so an answer could meet that sentence while making another unsupported claim.

## Decision

A pending case is a saved input awaiting final closure.
A paid live run is the person's `product_live` run of that pending case.
The paid live answer is the answer that run records.
The loop judge is `python -m improvement_loop.judge`.
The base judge is the agent's offline judge (`src/deploydesk/offline/judge.py`).
The loop judge runs the base judge first and saves its verdicts on whether the recorded policy text and tool result support the paid live answer.
The free regression check reruns every case in `improvement_loop/data/regression_cases.jsonl` with the stand-in answerer and makes no paid model call.
`improve close --after-judge` requires the reviewer-sentence check to pass and both support verdicts to be `supported` or `not_applicable` before it runs the free regression check.
After that check passes, the close writes a closed event, the row in `improvement_loop/data/loop/events.jsonl` that ends the case.
`not_applicable` means the answer did not use that source, such as a tool result when no tool ran.
A missing verdict, including one in a judge file written before this rule, stops the close.
This replaces only ADR-0027's sentence “Only a passed reviewer-sentence check adds that case to the regression file”.
[ADR-0027](0027-separate-regression-and-comparison-sets.md) otherwise remains unchanged.

## Worked examples

### A supported answer closes

1. A person supplies a reviewer sentence for a pending case, which is a saved paid-run input waiting to enter the permanent regression file.
2. The paid live run records an answer. The judge model, called by the base judge, returns `supported` for the retrieved policy text and the tool result. The loop judge saves those verdicts and confirms the reviewer sentence.
3. `improve close --after-judge` runs the free regression check, appends the case to `regression_cases.jsonl`, writes a closed event, and removes the pending file.

Test: `test_paid_close_accepts_supported_answer_and_an_unused_tool` in [`improvement_loop/tests/test_improve.py`](../../improvement_loop/tests/test_improve.py).

### A sentence passes while another claim lacks support

1. The loop judge confirms the reviewer's sentence, but the judge model, called by the base judge, returns `unsupported` for the retrieved policy text, because that text does not back another claim in the paid live answer.
2. The loop judge saves `retrieved_text_supports_answer=unsupported` beside the passed sentence check.
3. The person sees `paid judge result for <case-id> has retrieved_text_supports_answer='unsupported'` and exit code 1. The close writes no closed event or regression row, leaves the pending file in place, and does not run the free regression check.

Test: `test_paid_close_refuses_missing_or_unsupported_answer_evidence_without_writing` in [`improvement_loop/tests/test_improve.py`](../../improvement_loop/tests/test_improve.py).

### An answer with no tool call closes

1. The paid live answer uses retrieved policy text and makes no tool call.
2. The judge model, called by the base judge, returns `supported` for the policy text and `not_applicable` for the absent tool result. The loop judge saves both and confirms the reviewer's sentence.
3. `improve close --after-judge` runs the free regression check and writes the closed event and regression row.

Test: `test_paid_close_accepts_supported_answer_and_an_unused_tool` in [`improvement_loop/tests/test_improve.py`](../../improvement_loop/tests/test_improve.py).

## Alternatives considered

- **Accept the reviewer sentence alone:** an answer can include an unsupported claim outside that sentence.
- **Treat a missing verdict as support:** older judge files and edited rows would close without a recorded support decision.
- **Require `supported` for an unused tool:** an answer with no tool call has no tool result to judge.

## Consequences

A permanent regression row now requires recorded support for the answer as well as the reviewer's sentence.
Older loop judge files need a new paid run before they can close a case.
If later evidence shows the support verdicts do not catch unsupported claims, the close rule needs a new decision and tests.
