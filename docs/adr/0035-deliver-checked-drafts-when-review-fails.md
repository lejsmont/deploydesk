# ADR-0035: Deliver a checked draft when its model review fails

- **Status:** Accepted
- **Date:** 2026-09-18
- **Ring:** 5

## Context

The answer graph checks a draft's format and citation ids before a separate model reviews
whether its conclusions follow from the evidence. The review model may fail after the answer
model has already produced a checked draft. A second review may fail after the first review
has rejected a draft and the answer model has revised it.

## Decision

The answer graph returns the checked draft when review fails at either look. After a failed
second look, it returns the checked revision and preserves the first rejection. The request
trace, the saved account of one evaluated case, and the request log mark the skipped review;
they also mark a delivered revision that nobody reviewed. The answer graph records messages
written by its model adapter, the code that turns a provider reply into text. It records only
the exception type for other failures because a provider may repeat the customer's question
or policy text in its error message. The trace keeps the cause in `review_failure_reason` and
the adapter message in `review_failure_message`, so different provider labels do not split
counts of the same failure. The reviewer reports an invented verdict separately from JSON
that cannot be parsed. It makes no extra call after any of these failures.

## Worked examples

### The first review accepts a checked draft

1. A customer asks when payment is due. The answer model drafts a cited answer from the
   retrieved payment policy.
2. The answer graph checks the citation id. The reviewer model returns `accept` for that draft.
3. The customer receives the answer. The trace has one `accept` verdict and no skipped review.

Test: `test_review_accepts_first_checked_draft` in
[`tests/test_answer_review.py`](../../tests/test_answer_review.py).

### A failed second review leaves a checked revision available

1. The reviewer model rejects the first cited draft and explains the mistake. The answer model
   revises that draft using the policy text and the reviewer's explanation.
2. The answer graph checks the revision's format and citation id. The second reviewer call
   fails before it returns a verdict.
3. The customer receives the revision. The trace keeps the first `revise` verdict and sets
   `review_skipped` and `unreviewed_after_revision`. The request log carries those markers.

Test: `test_failed_review_keeps_checked_answer_and_names_skip` in
[`tests/test_answer_review.py`](../../tests/test_answer_review.py).

### A failed first review cannot look like approval

1. The answer model drafts a cited answer and the answer graph checks it. The reviewer model
   returns a verdict naming a chunk id that search did not return.
2. The reviewer code rejects that verdict and makes no second call. The answer graph returns
   the checked draft with `cited_chunk_missing` as the failure reason.
3. The saved case has an empty review list and `review_skipped=true`. The request log has the
   same skip marker and no `accept` verdict.

Tests: `test_failed_review_keeps_checked_answer_and_names_skip` and
`test_dead_reviewer_is_not_saved_as_accepted_in_a_case_record` in
[`tests/test_answer_review.py`](../../tests/test_answer_review.py).

## Alternatives considered

- **Refuse the checked revision after its second review fails:** a failed model service would
  turn a checked answer into a refusal, even though the same answer path can run without review.
- **Treat a failed review as acceptance:** a saved run would claim the reviewer approved text it
  never evaluated.
- **Copy every error message into the trace:** a provider error may include customer or policy
  text. The model adapter's own messages describe reply failures without copying that text.
- **Use the adapter message as the failure cause:** provider labels would split counts of the
  same kind of failed review across several messages.

## Consequences

The desk can answer when the separate reviewer service fails, and saved records still show
which drafts had no usable review. A checked revision can contain a wrong conclusion that a
working second reviewer would have rejected. Revisit this choice if measured wrong answers
after failed second reviews outweigh the cost of refusing those checked revisions.
