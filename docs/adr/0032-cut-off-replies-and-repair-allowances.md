# ADR-0032: Give cut-off replies one existing repair call

- **Status:** Accepted
- **Date:** 2026-09-13
- **Ring:** 5
- **Supersedes:** ADR-0031's five-number accounting description only. Its timing rules and call ceiling still apply.

## Context

A model can return text while reporting that it stopped at the reply limit.
That text may end halfway through a JSON answer.
Treating it as complete hides why validation failed.
Raising the ordinary limit for every question would increase reply room everywhere.
Adding a call would increase the most model calls one question can use.

## Decision

An adapter is the class that sends one request to a model provider and returns its reply.
There is one for Anthropic and one for OpenAI-compatible providers. Both adapters raise
`LLMTruncationError` when the provider reports a reply cut off at the limit, including a
reply that carries text. Each one records the billed tokens before it raises. The answer
path repeats the whole original prompt once using an existing repair call. The default retry
limit is 1,400 tokens, twice the ordinary 700-token cap. The two limits remain separate
settings, rather than a rule that automatically doubles any configured cap. An invalid retry
limit is rejected before the graph starts. Another cut-off reply hands the question to a
billing specialist with `answer_truncated` and tells the caller the answer was too long to
return in full.

One request has one recorder, the object that counts every model call the request makes.
Each call is counted under one of three labels: draft, repair, or review. The recorder keeps
a separate marker for the answer's one larger repair, instead of reading that fact back out
of the counts. A larger review call therefore cannot spend the answer's repair allowance.
Each label now keeps six counts: model calls, HTTP sends, input tokens, output tokens, calls
with unknown usage, and `expanded_reply_calls`. The last count names calls sent with more
reply room. Older totals keep that count as `null`, meaning it was never counted.
This replaces ADR-0031's statement that each label keeps five numbers.

The offline judge treats a cut-off verdict as a parse failure and keeps its existing repair
call at the judge's ordinary limit. It records `parse_budget_exhausted` after two unusable
replies. The summary writer repeats its original prompt once with the configured larger
limit. It stops after another failed reply and retains completed chunks for restart.
Neither caller accepts partial text as a complete result.

## Worked examples

### A larger limit applies to one call only

1. An adapter is built with an ordinary limit of 700 tokens.
2. One call asks for 1,400 tokens, and the provider returns a complete reply.
3. The next call asks for nothing extra, so the adapter sends 700 again.
4. Both replies reach the caller with their spacing and line breaks unchanged.

Test: `tests/test_truncation.py::test_adapter_ordinary_reply_and_per_call_limit_leave_next_call_unchanged`

### A draft comes back with text, cut off at the limit

1. The adapter sends a customer's question with the ordinary 700-token limit.
2. The provider returns text and reports that it stopped at the limit.
3. The adapter records the billed tokens and raises `LLMTruncationError` instead of the text.
4. The answer path repeats the original prompt at 1,400 tokens, spending its one repair call.
5. The second reply is complete, passes the citation check, and becomes the delivered answer.
6. The trace records one draft call and one repair call, with the repair marked as larger.

Test: `tests/test_truncation.py::test_graph_cut_off_draft_spends_existing_repair_call_and_delivers_full_answer`

### A second cut-off reply asks for a person

1. The draft comes back cut off, so the answer path spends its one larger repair call.
2. That second reply is cut off as well.
3. The request stops after exactly two model calls and asks for a billing specialist.
4. The caller reads that the answer was too long to return in full.
5. The trace, the saved eval case, and the request log all carry `answer_truncated`.
6. When the search found no policy text, the caller still reads the length explanation.

Test: `tests/test_truncation.py::test_graph_two_cut_off_replies_keep_handoff_reason_in_saved_case_and_logs`

### A larger call under another label leaves the answer's retry alone

1. One request counts its model calls under three labels: draft, repair, and review.
2. The review label stays at zero until a later task adds an answer reviewer.
3. In this test a review call goes out with a 1,600-token limit, more than the ordinary 700.
4. The recorder counts one larger review call and leaves the answer's retry marker unset.
5. The draft for that question comes back cut off.
6. Validation still sends its larger repair call, and the complete reply becomes the answer.
7. The trace ends with one larger review call and one larger repair call, under two labels.

The same test repeats these steps with a larger draft call in place of the review call.

Test: `tests/test_truncation.py::test_nonrepair_expanded_call_cannot_spend_the_answer_retry`

### The offline judge meets a cut-off verdict

1. The judge is the offline command that scores saved answers with a second model.
2. Its first verdict comes back cut off after 700 billed output tokens.
3. The judge treats that as unusable JSON and spends its existing repair call.
4. A complete second verdict becomes that case's recorded judgment.
5. A second cut-off reply instead records `parse_budget_exhausted`, with both calls billed.

Test: `tests/test_judge.py::test_judge_cut_off_verdict_spends_parse_repair_and_keeps_its_failure_category`

### The summary writer meets a cut-off summary

1. The summary writer is the paid command that writes one line for each corpus chunk.
2. It saves the first chunk's line to its restart file.
3. The second chunk's reply comes back cut off.
4. The writer repeats that chunk's prompt at 1,400 tokens.
5. A second failure stops the run and leaves the first chunk's line in the restart file.
6. Running the command again calls the model for the second chunk only.

Test: `tests/test_chunk_summaries.py::test_summary_cut_off_reply_retries_larger_and_preserves_completed_work`

## Alternatives considered

- **Parse the partial text.** Hides the provider's reason and can accept an incomplete summary.
- **Raise every ordinary reply cap.** Gives more room even to answers that already fit.
- **Ask for a shorter support answer.** Could omit details the customer requested.
- **Add a separate retry call.** Increases the call ceiling described in ADR-0031.
- **Read the allowance back out of the call counts.** A larger review call would take the answer's retry.
- **Skip a failed summary chunk.** Leaves an incomplete summary file that ingestion must reject.

## Consequences

The normal answer cap and most calls per question stay unchanged.
The larger reply can cost more tokens and take longer.
No paid run in this change establishes whether 1,400 tokens is enough.
Remeasure cut-off frequency, token cost, and latency before changing the default.
The summary call preview now reports a maximum of two calls per chunk.
A summary run can still stop after its one retry, while preserving earlier completed work.
The judge keeps its prior repair allowance and failure category, without borrowing the
answerer's larger reply setting.
