# ADR-0034: Review checked answers within the existing request limits

- **Status:** Accepted
- **Date:** 2026-09-18
- **Ring:** 5
- **Supersedes:** ADR-0033's statement that no application request calls the reviewer

## Context

The answer graph checks JSON and citation ids before it returns a draft. Those checks cannot
tell whether the draft's conclusion follows from the cited text. A separate reviewer model
can make that judgment, but each review costs another model call. A rejected draft may also
need more policy text or another draft, and neither path may repeat without a limit.

## Decision

The answer graph sends checked model drafts to the reviewer after its Python checks pass.
It returns gate, tool, parser, deadline, and action-limit decisions without review. The
reviewer model may accept a draft, request one revision, or request more evidence. A revision
uses one of the three draft cycles already allowed for the request. An evidence request uses
one of its three search or account-read actions. The next checked draft gets a final review.
At most two review calls run in one request. If that second review does not accept, the graph
asks a person for help and saves the reviewer's reason. If reviewer setup or a reviewer call
fails, the graph returns the answer that passed its Python checks and records that review was
skipped. If the remaining request time cannot admit a review call, the graph also returns the
checked answer and records `request_deadline_exhausted` as the skip reason. That reason lets
request counts separate clock refusals from reviewer faults.
[ADR-0033](0033-standalone-reviewer-and-critique-cap.md) still defines the reviewer's
reply checks and critique limit.

## Worked examples

### A checked answer is accepted

1. A customer asks when payment is due. Policy search returns a passage saying payment is
   due in ten days, and the answer model drafts a cited answer.
2. The answer graph checks the reply format and citation id. It then sends the draft and the
   retrieved passage to the separate reviewer model.
3. The reviewer model returns `accept`. The graph returns the cited answer and saves that
   verdict and the review call's token counts on the trace.

Test: `test_review_accepts_first_checked_draft` in
[`tests/test_answer_review.py`](../../tests/test_answer_review.py).

### A second rejection stops a revision

1. The answer model writes a cited draft, and the reviewer model returns `revise` with a
   reason. The graph sends the reason and first draft back to the answer model as data.
2. The answer model writes a second draft. The graph checks its format and citation ids
   before asking the reviewer model again.
3. The reviewer model returns `revise` again. The graph runs its refusal step and returns a
   request for a billing specialist. The trace keeps both reviewed drafts and both verdicts.

Test: `test_hostile_review_revises_once_then_reaches_terminal_abstain` in
[`tests/test_answer_review.py`](../../tests/test_answer_review.py).

### A code decision bypasses review

1. An answer model cites a chunk that policy search did not return. The Python citation
   check rejects the draft before any reviewer call can start.
2. The request has used its configured action allowance, so the graph runs its refusal step.
3. The caller receives a refusal with the citation gap in the trace. The review call count
   remains zero, and no reviewer verdict appears there.

Test: `test_invalid_citations_reach_no_review_call` in
[`tests/test_answer_review.py`](../../tests/test_answer_review.py).

### Reviewer setup fails after a paid draft

1. The answer model returns a checked, cited draft. The separate reviewer model is named in
   settings, but its key is missing.
2. Reviewer setup raises a settings error before any review call. The graph keeps the checked
   draft and its billed call count.
3. The caller receives that draft. The trace and request log say review was skipped and name
   `ValueError`, without copying the error text or claiming the reviewer accepted the draft.

Test: `test_reviewer_setup_failure_returns_checked_answer_with_skip_in_trace_and_log` in
[`tests/test_answer_review.py`](../../tests/test_answer_review.py).

### The request clock refuses a review

1. The answer model returns a checked draft. The remaining request time is shorter than the
   reviewer's configured attempt allowance.
2. The request recorder refuses to start the review call. The graph returns the checked draft
   and marks review skipped with `request_deadline_exhausted`.
3. The review call count stays at zero on the first look. If a first review already requested a
   revision, its verdict stays on the trace and the checked revision reaches the caller.

Test: `test_reviewer_deadline_skip_is_counted_separately_from_reviewer_failure` in
[`tests/test_answer_review.py`](../../tests/test_answer_review.py).

## Alternatives considered

- **Review before Python checks:** pays for drafts whose JSON or citations already require
  repair. The existing checks decide those cases first.
- **Allow every rejection to start another draft:** can increase both model calls and request
  time without a stopping rule. The existing draft and action allowances provide the stop.
- **Let a reviewer reverse a code decision:** could turn a gate or failed account read into
  an ordinary answer. The graph lets only checked model drafts reach review.
- **Refuse an answer when the reviewer fails:** makes a separate advisory model required for
  an answer the Python checks already accepted. A skip marker preserves the missing review.

## Consequences

An eligible request can pay for two review calls. A revision consumes draft room that an
evidence retry could otherwise use. The trace records each returned verdict and keeps a
separate marker when setup or a call failed. Code checks still do not prove that an answer
is correct, and the reviewer may accept a wrong one. A later task will distinguish each
reviewer failure by cause and test what happens on the first and second look.
