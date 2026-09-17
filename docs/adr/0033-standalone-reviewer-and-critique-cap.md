# ADR-0033: Build the answer reviewer before connecting it to requests

- **Status:** Accepted
- **Date:** 2026-09-14
- **Ring:** 5

## Context

The answer checks cannot tell whether the draft's conclusions follow from the evidence.
A model review adds paid tokens and prose that later revisions and saved records must carry.
Connecting review and changing request routes together would make failures harder to locate.

## Decision

Build a standalone reviewer with an injected client and a recorder that counts model calls
within one request. Nothing in the application calls it yet. The client uses its own optional
model settings and key through the existing provider registry. The reviewer accepts only a
verdict, critique, and supporting chunk ids from the reviewer model, which is the model those
settings name and is configured apart from the one that writes the answer. A retrieved chunk
is a piece of policy text returned by search with its document id and chunk id. The reviewer
checks the model's ids against every retrieved chunk and returns billed usage for that call.
The recorder accumulates that usage only under `review`.
Keep the critique's first configured number of characters and return
its original length and a truncation flag. A completion log records those counts without
the critique text. The default is 4,000 characters, an initial setting to measure.

If the provider cuts off a review reply at its token limit, the reviewer returns no partial
verdict and propagates `LLMTruncationError` after the recorder retains available billed usage.
It makes no retry and requests no larger reply. The caller owns the unreviewed outcome;
connecting that outcome to a live request belongs to a later task.

## Worked examples

### A review that agrees with the draft

1. A customer asked whether a new self-service customer can get a refund ten days after
   their first paid charge. Search returned `refunds-policy.md::chunk-0`, and the draft
   answered from that chunk and cited it.
2. A caller hands `review_answer` that question, every retrieved chunk, the tool results,
   and the whole draft. No request does this yet, so the reviewer runs only when code calls it.
3. The reviewer builds one prompt holding those four inputs, each marked as data the model
   must not act on, and sends it as a single call to the reviewer model.
4. The reviewer model replies with JSON: the verdict `accept`, one sentence saying the
   draft's refund window matches the policy, and `refunds-policy.md::chunk-0` as the text
   it relied on.
5. The reviewer checks that id against the chunks it was handed, finds it, and returns the
   verdict, the critique, and what that call cost.
6. The request's `review` line counts one model call. The draft and repair counts do not
   move, and the customer's answer is unchanged.

Test: `test_review_sdk_returns_fields_and_accumulates_separate_usage` in
[`tests/test_reviewer.py`](../../tests/test_reviewer.py).

### A critique longer than the reviewer stores

1. A caller asks for a review of a draft about proration.
2. The reviewer model disagrees with the draft and writes several paragraphs explaining why,
   running past `REVIEWER_MAX_CRITIQUE_CHARS` - 4,000 characters unless an operator changes it.
3. The reviewer keeps the first 4,000 characters, marks the critique shortened, and records
   how long it was before.
4. The verdict and the cited chunk ids are kept whole. The cap applies to the prose only.
5. The `answer_review_completed` log carries the verdict and both lengths, and none of the
   critique text.
6. The provider billed the whole critique. Storing less of it does not lower that call's cost.

Test: `test_review_caps_critique_and_records_the_decision` in
[`tests/test_reviewer.py`](../../tests/test_reviewer.py). It sets an 8-character cap so one
short reply exercises the same rule.

### A critique that cites policy text nobody retrieved

1. A customer asked whether a refund is still possible after a renewal charge, and search
   returned `refunds-policy.md::chunk-0`, which the draft answered from.
2. The reviewer model's reply cites `refunds-policy-2024-archived.md::chunk-0` instead - a
   real file in the corpus, superseded at the end of 2024, that this search did not return.
3. The reviewer compares every cited id against the chunks it was handed and finds that one
   missing.
4. It raises `ReviewResponseError` naming `cited_chunk_missing` and returns no verdict at all.
5. The call is still counted and its tokens still billed, because the model already replied.

Test: `test_review_checks_ids_against_all_retrieved_chunks` in
[`tests/test_reviewer.py`](../../tests/test_reviewer.py).

### A review that runs past its own reply limit

1. The reviewer sends its one call, and the provider stops the reviewer model's reply at
   `REVIEWER_MAX_OUTPUT_TOKENS` - 2,000 unless an operator changes it.
2. The reviewer throws that text away, including text that happens to look like a finished
   `accept`, and asks nothing further of the provider.
3. It raises `LLMTruncationError`, so no verdict and no completion log are produced.
4. The tokens the provider already billed stay on the `review` line, and the answer's one
   larger repair call is left for the answer to spend.
5. The caller decides what to do with a draft nobody reviewed. No request does that yet.

Test: `test_review_cut_off_reply_raises_without_retry_and_keeps_billed_usage` in
[`tests/test_reviewer.py`](../../tests/test_reviewer.py).

## Alternatives considered

- **Reject every overlong critique:** discards a usable verdict because its explanation is
  lengthy. Keeping the beginning preserves the verdict without a second paid call.
- **Silently shorten the critique:** hides why later readers cannot see part of the reasoning.
- **Build a client inside the review function:** would hide client creation and make sharing
  request counters and accumulated usage harder to check.
- **Connect review to the graph now:** combines output validation with new routing behavior.
  The next task owns the graph change.
- **Retry a cut-off review with more reply room:** adds another model call for a different
  reply. One invocation makes one model call. The later graph task owns the limit of two
  review calls per request.

## Consequences

The answer path and offline judge remain unchanged. The injected client and recorder allow
tests to inspect both SDK requests without paying a provider. Strict field checks reject
replacement answer fields, but cannot stop answer-like prose inside the critique. Checking
ids establishes that evidence exists, not that it supports the reviewer's claims.
Prompt-marker escaping prevents data from adding sections, not all instruction following.
Keeping the beginning can omit a useful observation at the end. Revisit the character cap
after measuring lost critique details, revision input tokens, and page readability.
