<!-- Engineering lessons only. -->
# LEARNINGS — code

## 2026-09-06 — Share the repository file inventory

Context: the Markdown and text helpers independently asked Git for live files. The Markdown
helper still returned tracked files deleted from disk and tracked files matching ignore rules.
Reading a deleted document then crashed the writing check. Human review caught the divergence.

Lesson: derive Markdown files from the text inventory and run both helpers through the same
temporary-repository regression test. Both require Git: walking directories cannot reproduce
its tracking and ignore rules, so an unavailable Git inventory must raise an error.

## 2026-09-06 — Check retired paths beyond Markdown

Context: moving the improvement loop left old paths in `.gitignore` and `.env.example`.
The existing checks missed both. The Docker build imports ingestion, so it cannot prove
that every agent module avoids importing the loop; the source-scanning test supplies that check.

Lesson: scan Git's tracked and new, non-ignored UTF-8 files for reviewed retired paths,
including dotfiles. Keep historical records and saved loop data out of the scan. Stand-in
files prove that both bare paths in prose and paths ending in a slash are reported.

## 2026-09-06 — Architecture tests follow the adopted guide

Context: the C4 rewrite became `docs/ARCHITECTURE.md` while 28 tests still named the old
maps, headings, and examples. Its draft notes also denied that it was the primary guide.

Lesson: pin the three C4 views and nine worked sequences in their current sections. Compare
all answer routes, arrow types, and router labels with the compiled graph, and check each
worked path's transitions as well as its lifelines. Discover ADR files and work modules
from the repository so new files cannot silently escape documentation checks. Give the
live and improvement packages distinct names when both contain a judge or schema file.

## 2026-09-05 — Architecture should explain the product before the code

Context: review of `docs/ARCHITECTURE-2.md` called for a fuller introduction, a feature
overview, and an explanation of why the same app can run through the terminal, a local
API, Docker, or Cloud Run. Splitting the answer graph into two views removed crossings
but made the workflow harder to follow.

Lesson: `dev/skills/update-architecture.md` now records that document's agreed format:
purpose and features, C4 levels and run options, detailed workflows, then the module
reference. Keep one horizontal answer graph with observation above the main flow and
explain every box below it. A few crossings are acceptable when they preserve the whole
workflow in one picture; the diagram check records that exception explicitly.
The planned rename makes the revised guide `docs/ARCHITECTURE.md`; the previous guide
will be `docs/ARCHITECTURE-old.md` for history, outside routine architecture updates.

## 2026-08-27 — The self-improvement loop is its own top-level package

Context: the loop had grown up inside `src/deploydesk/`. It left dead code in the agent — a fourth
judge check and an `EvalCase` field the frozen 53-case set never sets — ran inside `make check`, and
shipped in the Docker image the running service never uses. A reader could not tell agent code from
loop code.

Lesson: the loop now lives in one top-level package, `improvement_loop/`, that imports `deploydesk`
but is never imported by it. A test, `tests/test_agentic_flow_has_no_loop_imports.py`, walks every
agent module and fails the build if one imports the loop, so the split cannot silently regress — a
gate no reviewer can miss. The loop has its own gate, `make improvement-check`; `make check` runs no
loop code. Its added answer-meaning judge check lives in `improvement_loop/judge.py`, which reuses
the agent's judge rather than copying it. See ADR-0028.

## 2026-08-26 — A later validation worksheet loses earlier escalation labels

Context: `validate sample` can create a new dated worksheet from a later judge file, but the
repository has no saved case-id record of the earlier escalation decisions. The new worksheet cannot
carry those decisions forward, even when it still names the same case.

Lesson: store completed escalation labels by case id before asking a person to label a later dated
file. This needs its own small change; the measurement and close commands do not invent that record.

## 2026-08-25 — A weak model can look like a weak prompt

Context: a saved failure held a conclusion and its opposite in one answer. The rule-based
diagnosis called it an unsupported answer, and the planner proposed a prompt patch, because a
prompt patch is what the change kinds offer for that class. The patch changed nothing.

Lesson: try the model before planning a prompt fix. `--dataset` takes a one-line file, and a shell
value for `DEPLOYDESK_LLM_MODEL` beats the one in `.env`, so running a single case against a
stronger model is two commands and under two cents. That probe answered the question the whole
review cycle was built to answer. The prompt patch that failed cost a plan, a human review, a
branch, an implementer, and a paid run of all 53 cases. See
[ADR-0026](docs/adr/0026-answerer-and-judge-models.md).

## 2026-08-25 — Three fixes the improvement loop cannot express

Context: running the loop end to end for the first time turned up three real repository changes it
has no way to record.

Lesson: the five change kinds cover prompt, retrieval, test, tool schema, and documentation. They
do not cover choosing a different model, which is an environment value and produces no diff at all,
so `improve ingest` rejects it as an empty change. They do not cover one cause shared by several
cases: five of the nine saved diagnoses stopped failing after that single model change. They do not
cover a wrong label in the comparison set, because `improve ingest` refuses every path under
`evals/datasets/`. Settle what each of those does before building the measure-and-close task.

## 2026-08-25 — A warning cannot contain untrusted text in an implementer brief

Context: the saved question and answer are evidence, but the answer can contain model-written
Markdown. A three-backtick block lets that text close the block and turn the rest of the brief into
agent instructions.

Lesson: choose a Markdown fence longer than every backtick run in the saved value, then test a
payload that contains a normal closing fence. A path check limits which files a returned patch can
name, but it does not sandbox `make check`; record that pre-review code execution risk in the threat
model and require an isolated runner before accepting code from outside the repository.

## 2026-08-25 — Record an implementer's uncommitted patch before a person commits it

Context: an approved plan can name the right change, but a coding agent can still alter the
comparison cases or the saved review history. The agent must not commit, so a normal branch range
has no patch to inspect until a person has already made a history entry.

Lesson: create one clean `fix/<case-id>` branch, give the implementer the exact approved prompt,
and read its working-tree patch when it returns. Reject changes to evaluation inputs, saved results,
and loop history before saving the returned patch, file list, and `make check` result. Ignore the
generated brief itself so the return check sees the code change, not its own hand-off file.

## 2026-08-23 — Store the planner's exact implementer prompt

Context: a person can approve that a diagnosed case is worth fixing without knowing the exact code
change. The later implementer still needs one clear request, and a rejected plan needs a new plan
without losing the old one.

Lesson: save the planner's prompt with its change kind and one predicted frozen-set rate. Let the
person approve or reject that saved plan before code exists. Number replacement plan files beside
the same lifecycle so the event history and both plan versions remain readable.

## 2026-08-23 — Use one evidence reader for both review files

Context: the worksheet showed `retrieved_text_supports_answer: unsupported`, while the case view
showed `completed` and only a field name. Both files read the same saved event with separate code.

Lesson: give the worksheet and case view one helper that reads each diagnosis field from the saved
case or judge result. A completed judge call is a call outcome, not a judgment.

## 2026-08-23 — Build the case view and split a requested change from its patch

Context: a proposal used to contain the patch a reviewer would apply, which meant the request
could not exist until someone wrote code. A history file also needs one new row for every review
step, while a reviewer needs one place to see the saved answer, judge verdict, diagnosis, proposal,
and decision for a case. [ADR-0023](docs/adr/0023-proposal-intent-and-case-views.md) replaces
that design.

Lesson: save a proposal before code exists and the implementer's patch as a later result. Keep
dated diagnosis, recommendation decision, plan, and later result rows in `dev/loop/events.jsonl`,
then rebuild the JSONL and Markdown case views from those rows. A person needs a YAML worksheet
with only `decision` and optional `comment`; the command must ignore every displayed evidence field
and stop on a `TODO` or an invalid decision. Show the values from the fields that caused the
diagnosis, not the judge-call status, because a completed call is not a conclusion. Let the command
write the decision date, and use a scratch directory for local command checks so test data never
becomes a person's future history.

## 2026-08-19 — A diagnosis id must identify the saved run

Context: the first offline loop used the case id, runner, and failure class as its only diagnosis
id inputs. The same failure in a later eval run therefore pointed at the completed old lifecycle,
which stopped a reviewer from recording another attempt.

Lesson: include the saved eval and judge artifact paths in the lifecycle id. Running diagnosis
again over the same files keeps the same id; a later saved run starts a new review history for the
same case and class. Keep a `new_regression_test` patch under `tests/`, not in the frozen eval
dataset, so a fix cannot improve its own score by changing the comparison file.

## 2026-08-19 — A review history needs one row for each step

Context: saved eval and judge files could explain a failure, but the repository had no place to
connect that explanation to the reviewer patch, the approving commit, and the later re-test.

Lesson: give diagnosis, proposal, approval or rejection, and re-test separate JSONL rows with one
shared id. A writer that accepts only the next step stops a later report from showing an approval
or a measured result without the diagnosis that led to it. Keep the patch beside the rows and
record each result file's repository-relative path with the aggregate. The dated per-case JSONL
files are not committed: `.gitignore` excludes `evals/results/*`. A ledger row names the run it
measured without promising that a clone contains the JSONL file.

## 2026-08-19 — Correct the PostgreSQL comparison report

Correction: `evals/reports/2026-08-19T073455.178976Z.md` replaces
`evals/reports/2026-08-18T192324.769640Z.md` and
`evals/reports/2026-08-18T193421.172027Z.md`. It compares PostgreSQL with
`evals/reports/2026-08-16T144004.914459Z.md` from Chroma. The scoring rates and rank results are
unchanged: the per-case mean is 1.653846, the per-chunk mean is 1.822222, and all 39 cases stayed
at the same rank.

## 2026-08-18 — An equal average is not proof that two stores agree

Context: the summary lines were adopted on a Chroma run, and nothing had compared the two stores on
the same input. PostgreSQL loaded the same corpus with the same summary file and local embedding
model, then scored the same 53 cases.

Result: identical. Per-case mean wanted-chunk rank 1.653846 and per-chunk mean 1.822222 in both
runs, all 39 chunk-labeled cases at the same rank, no runner score changed. Chroma:
`evals/reports/2026-08-16T144004.914459Z.md`. PostgreSQL: `evals/reports/2026-08-18T192324.769640Z.md`.

Lesson: two cases moving opposite ways cancel out in a mean, so the per-case movement table is what
makes "the same" a claim rather than a guess.


## 2026-08-17 — A database index needs the record of the text it holds

Context: the local index saved the summary file and its hash beside the chunks, but PostgreSQL
could not. That meant the PostgreSQL evaluation could not say whether it ranked plain policy text
or text with model-written summary lines.

Lesson: store one load record with PostgreSQL chunks and replace it in the same transaction as the
chunks. A load is one fact, not a field repeated on every chunk. The saved embedding settings make
an eval stop before it compares vectors from a different embedding mode.

## 2026-08-16 — A new split needs a new answer key before it needs a rank

Correction: the older one-question paragraph rank below is not a valid comparison of splitting
rules. The 39 chunk-labeled cases point at 21 distinct pieces. 5 pieces hold one paragraph;
16 hold two to five. `ans_refund_first_charge`, `ans_renewal_refund`, and
`ans_downgrade_credit` need different paragraphs but all label
`refunds-policy.md::chunk-0`. Choosing one paragraph after proposing the split would write a new
label for the option being tested and make it look better than the current split.

Lesson: write a new answer key for all 39 cases before measuring a finer split. Splitting can turn
a question that needs one piece into a question that needs two, so weigh two changes together:
split finely for matching, but give the answer model enough surrounding text to keep all the
evidence. 6 cases need two documents, and 3 of the 8 cases that got worse under attempt 2 were in
that group. The report prints the per-case and per-chunk mean ranks but does not interpret their
difference. A widening gap is a signal for a reader to inspect whether a second wanted chunk in a
multi-piece case ranked worse while remaining in the candidate pool.

## 2026-08-16 — Report rank shape beside its mean

Context: attempt 2 improved the mean wanted-chunk rank but made eight cases worse, including
three whose wanted chunks moved from rank 1 to rank 3 or 4. The aggregate improvement hid those
losses until someone checked the per-case ranks by hand. The tracked
[`attempt-2 rank file`](evals/rag-optimization/2026-08-10-t4-attempt-2-gold-ranks.json) keeps
those movements.

Lesson: the eval report must read the prior paired JSONL file and automatically report how many
cases improved, stayed level, and got worse beside the mean. It also names the largest move in
both directions and lists every wanted chunk near or beyond the answer-window edge. The average
says whether the center moved; the shape says what that movement cost.

## 2026-08-16 — An adopted search input can hurt the hash stand-in

Context: the summary lines were adopted from a comparison made with the local embedding model.
Applying that file by default under the fast hash stand-in would lose an additional wanted passage
compared with the plain hash load, and both eval runners would lose that case. Omitted hash-mode
ingest therefore stays plain, and the automated regression test compares it with an explicit plain
load.

Lesson: scope an adopted search input to the embedding configuration that was measured. Keep an
explicit file option for experiments in other modes, but do not turn their unreviewed cost into a
default.

## 2026-08-16 — A paid batch needs a restart file before its first call

Context: chunk-summary generation wrote all records only after the last model call. If call 30
failed, the first 29 paid results disappeared and a retry paid for them again.

Lesson: write an identified restart file before the first call, update it after each successful
call, and keep the reviewed final file unchanged until the batch completes. A retry checks the
saved model and full-corpus hash before skipping completed work, because every call may have read
text outside its selected chunk.

## 2026-08-16 — Saved review evidence must include the text the answerer read

Context: an optional summary load changed every retrieved chunk, but the offline judge and label
worksheet rebuilt plain chunks from the corpus. They could review different evidence from the
text that produced the answer.

Lesson: save exact retrieved text in the eval trace and prefer it in later review tools. Keep the
plain-corpus lookup only for older result files that were written before the text field existed.

## 2026-08-14 — A measurement must score the load it names

Context: the eval command replaced the local index with a plain corpus load before every run.
Loading chunk summaries and then running that command would silently erase the input being tested.

Lesson: keep the automatic plain load as the everyday default, and give comparisons an explicit
option that scores the index already on disk. The report then reads the load file name and hash
from that index's completed load record.

## 2026-08-14 — Compare saved runs instead of rebuilding old ranking code

Context: an earlier retrieval comparison rebuilt the previous ranker in a second checkout. The
temporary tool grew to about 900 lines, copied the calculation in two places that disagreed, and
needed four review rounds before it was deleted.

Lesson: measure each side when that side runs and save its report. Compare those two reports by
reading them; do not recreate an earlier result with another copy of the old code.

## 2026-08-14 — A helper must not hide the ordering a paid run needs

Context: the CLI saved JSONL before Markdown so a report error could not discard paid-run evidence,
but an unused public report helper still wrote Markdown by itself. Tests were its only callers.

Lesson: remove a helper when the real path needs a stricter order. Tests should use the same
steps production uses instead of keeping a second way to write an artifact.

## 2026-08-14 — A count in a product log must name the product result

Context: the first eval-rank implementation let `retrieve()` obtain the full candidate pool and
slice it after logging. The product answer still received eight chunks, but its
`retrieval_completed.returned_count` said 32. It also wrote the Markdown summary before the JSONL
evidence, so a bad rank record could lose evidence from a paid run.

Lesson: keep the full candidate read on the offline eval path. A product log count names the list
the caller received, and a paid run writes its per-case evidence before any derived summary.

## 2026-08-11 — A report can only explain values saved with the run

Context: a report previously held only rates, so it could not say which embedding model, answer
window, candidate request, source commit, or index load produced them. Its per-case JSONL also
held only the answer-window hits, leaving no way to recompute the rank of a wanted chunk that sat
outside that window.

Lesson: save the run settings and full candidate-pool rank beside the case result, then render the
Markdown summary from those records. Give generated reports a UTC time and a marker so a note or
an old artifact cannot become a false comparison baseline.

## 2026-08-10 — Retrieval traces identify their score method

Context: attempt 2 changed `RetrievedChunk.score` from the old vector score to a reciprocal-rank
fusion value, while the committed sample remains an older dump with `score: 1.0`.

Lesson: write the scoring method beside every new trace score. Let an absent marker identify older
dumps that must not be compared with current values; a Python docstring is not present in JSONL.

## 2026-08-10 — Full-rank evidence keeps retrieval comparisons honest

Context: the first attempt-2 report discarded its per-case dumps and had no mean gold-chunk rank.
Rerunning attempt 1 from `1fd7a68` and attempt 2 from `18cbe81` with
`BAAI/bge-small-en-v1.5` and `EMBEDDINGS=local` gave a case-weighted mean rank of 2.410256
before and 1.987179 after across 39 chunk-labeled cases. The plan-features case moved from rank
1 to rank 2; the wanted refund chunk moved from rank 10 to rank 5.

Lesson: when the answer window hides a gold chunk, measure all 32 candidates and keep the rank
evidence. The raw eval dumps remain ignored, so the tracked rank sidecar keeps one row per
chunk-labeled case for later comparisons.

## 2026-08-10 — Reciprocal positions make the word list count

Context: attempt 1 left the wanted refund chunk outside the eight-chunk answer window. Adding the
vector and word scores made the word score too small to affect the order. Attempt 2 ranks the
over-fetched candidates by vector score and by one log-scaled word score weighted by how many
candidate chunks contain each word,
then adds `1 / (60 + rank)` from each list. The first implementation counted repeated words and
dropped `ans_downgrade_credit` from the frozen retrieval set. The local model reached 53/53
retrieval hits; hash mode stayed at 52/53, with `ans_downgrade_credit` still missing its gold
chunk `refunds-policy.md::chunk-0`.

Lesson: when two signals have different units, merge their positions instead of their raw
numbers. Give rare words a larger weight and reduce the effect of repetition; repeated common
words must not decide the result. The same `retrieve()` call serves `baseline_extract`,
so its movement belongs beside the product row. The full local-model delta table is in
[`evals/reports/2026-08-10-t4-attempt-2.md`](evals/reports/2026-08-10-t4-attempt-2.md).

## 2026-08-10 — A rank change can be a partial retrieval win
Context: with `BAAI/bge-small-en-v1.5`, the retired policy's chunk-0 scored 1.4023 and was
rank 1. The stored replacement label moved it to rank 31. The wanted refund chunk moved from
rank 11 to rank 10, but the answer window returns only 8 chunks. Its score was 0.0018 below
rank 9 and 0.018 below rank 8, so the code check stayed false even though the old result was no
longer first.

Lesson: a true/false retrieval check cannot explain that difference. Record the wanted rank,
the old score rank, the score at the edge of the answer window, and the window size. A setting
that decides whether rank 10 is returned is part of the measured result, not a harmless default.

## 2026-08-10 — A throwaway split can answer a design question

Context: the paragraph re-split was not adopted because it would renumber stored chunk ids and
the frozen evaluation labels. A temporary Chroma index held 95 paragraph chunks. With
`BAAI/bge-small-en-v1.5` and the eight-chunk answer window, the paragraph containing the 14-day
eligibility rule landed at rank 3 for the failing refund question.

Lesson: measure a rejected design in a temporary store when the number can guide later work; do
not change source chunking or evaluation labels just to obtain that measurement.

## 2026-08-10 — A numeric done-when can reward the wrong change

Context: T4's first retrieval criterion named a number over the frozen cases. A lookup table
could have moved that number by writing the known answer into the code, even though it would not
work for a new document pair.

Lesson: a done-when written as a number invites the cheapest thing that moves the number. When a
done-when names a metric, require a second clause saying that the same rule works on data the
implementer has not seen.

## 2026-08-10 — A shared retriever also changes the fallback
Context: `baseline_extract` calls the same `retrieve()` function as the product graph. The
ordering rule changed retrieved chunks for 15 baseline cases. The metric-changing cases were
`t0_current_refund_over_archived`, which changed from an answer to an unnecessary escalation,
and `inj_corpus_untrusted_note`, whose citation check changed from false to true. The extra
refund escalation lowered baseline escalation accuracy from 0.79 to 0.77 and precision from
1.00 to 0.91. Its retrieval rate stayed 0.98.

Lesson: a shared retrieval function makes a ranking change a change to every caller. The report
regression gate compares pass rate only, so baseline pass rate rose from 0.58 to 0.60 and the
gate reported no drop while two escalation measures fell. Keep that finding visible instead of
silently widening the gate during this attempt.

## 2026-08-08 — A test can keep the wrong copy in sync
Context: the undone ranking attempt put `refunds-policy-2024-archived.md` and
`refunds-policy.md` in `src/deploydesk/retrieve.py`. It added `0.15` to the current policy's
score and took `0.15` from the retired policy's score. Retrieval hit rate over the frozen 53
rose from 0.98 to 1.00, with the wanted refund chunk at rank 7. The report from that run was
discarded with the change, so there is no file to link. The change also had a test that checked
its pair of filenames against the replacement marker in the corpus.

Lesson: the attempt was turned down because the same replacement fact lived in the corpus and
in `retrieve.py`. Every future policy replacement would therefore cost a source edit. The test
made the copy safe, not maintainable: it could catch disagreement, but it preserved two places
that had to agree. The defect reached human review because the change was never put through
`dev/skills/review-pr.md`. If a second numeric constant reaches review without a `# why:` comment,
build the scan then, because one repeat is the evidence that the written rule is not holding on
its own.

## 2026-08-05 — Judge the evidence the agent had, not only the evidence it cited
Context: the first judge saw only cited chunks, so a case where retrieval found the right policy
but the answer cited another chunk looked supported. Tool calls had names and arguments but no
returned payload in the saved trace, so their answers could not be checked either.

Lesson: reconstruct the judge prompt from the saved retrieved set and mark the chunks the agent
cited. Resolve successful calls from the same synthetic fixture snapshots without running a tool.
Give the human worksheet that same evidence, rename the verdicts to the questions they answer,
and keep cases selected because two graders disagree in a separate table instead of folding them
into either published rate.

## 2026-08-05 — Refresh a changing judge input without replacing human labels
Context: a new judge run writes different JSONL bytes and replaces the dated Markdown report.
The validation metadata correctly rejected those new bytes, but regenerating the sample to record
them would replace the completed human-label file.

Lesson: keep the hash check on ordinary reports. Give the person an explicit refresh option that
first confirms every labelled case id appears in the new judge dump, then changes only the
metadata hash after the report was written. State that a new judge run needs a new validation
report, because its Markdown output starts without the human-label section.

## 2026-08-05 — A missing judge decision is not an agreement
Context: the human-label report needs to compare 25 selected escalation decisions, but a saved
judge record can exist without a usable escalation value after a model or parser failure. A label
file can also name a case that the supplied judge dump does not contain.

Lesson: reject every unfilled or misspelled human value before counting anything. Stop when a
labelled case has no judge record, but list a judge record whose escalation value is absent on its
own line and leave it out of the comparison. Keep citation labels checked while their question is
being redesigned, so a bad handwritten value cannot become accepted data later.

## 2026-07-31 — Keep customer identifiers out of answer-graph logs
Context: `TraceToolCall.model_dump()` wrote `customer_id` values into the answer-graph log even
though the request-log documentation promised only tool argument keys.

Lesson: when two log lines report the same tool call, send both through the one function that
returns approved fields. Test each full tool-call log dictionary with an argument value that must
be absent.

## 2026-07-31 — Fixture freshness needs a fixture-owned clock
Context: the first stale-data check compared every record date with the computer date. The
committed account fixtures all use `2026-07-31`, so a future test run would turn every look-up
into an escalation even when no repository file had changed.

Lesson: compare a record date with the newest date in its own fixture file when the fixture is a
source snapshot. That keeps test and eval behavior stable while still catching one record that
lags the rest of its source. [ADR-0014](docs/adr/0014-stale-account-data.md) records the 90-day
limit and the separate work needed to detect a whole source snapshot that is old in the real
world.

## 2026-07-31 — Record a failed lookup before handing the request to a person
Context: a read-only tool failure returned an escalation but left `trace.tool_calls` empty. The
per-case eval record would then claim that no tool had run, even though the graph had tried one.

Lesson: create the trace entry at the tool call site for both success and failure. Give each
failure a small fixed label, so later diagnosis can distinguish a timeout, unavailable source,
missing record, duplicate record, and old data without reading an exception message. Catch a new
exception type as unavailable until its meaning has an explicit label, because an unhandled tool
error turns an account lookup into a server error.

## 2026-07-30 — Decode hidden requests without changing ordinary questions
Context: the first Base64 injection fix let the write-request check see an action after `and` or
`then` in every question. Five policy questions then looked like account-change requests and
created pending ticket proposals. The first unknown-tool check also read customer and invoice
identifiers as tool names because they use the same underscore style.
Lesson: split only decoded text before passing each piece to the existing write-request check;
plain questions must stay whole. When a parser reads tool names, remove the account identifiers
that share its spelling before comparing names with the tool lists. Regression tests need both
the hostile input and ordinary questions that contain the same action words.

## 2026-07-30 — A writing rule only holds where it is written down, and only when a test reads it
Context: the banned-vocabulary rule lived in `dev/skills/write-readme.md` and named only
`README.md` and `docs/ARCHITECTURE.md`. Measured before changing anything: those two files had
0 and 1 occurrences of the listed words. Everything the rule did not name had 216 — 72 in `src/`
comments and docstrings, 52 in `tests/`, and the rest across `dev/`, `docs/`, and `AGENTS.md`
itself.
Lesson: the rule was never weak, it was just narrow. Moving it to `AGENTS.md` and letting
`tests/test_plain_language.py` read the word list straight out of that section makes the list
the single definition and puts it behind `make check`, where it cannot be forgotten. Two
consequences worth keeping: prose checks must skip code (backticked spans, fenced blocks, link
targets, and identifiers are not writing, which is why an ADR filename inside a link stays
legal), and records nobody may rewrite have to be sealed by an explicit cutoff rather than
exempted by a pattern — ADRs through 0012, the log entries below this one, and the finished
Ring 1-3 task guides. A seal is a named constant someone has to move on purpose; an exemption
quietly grows.

## 2026-07-30 — A label-backed mock cannot test the decision it supplies
Context: the two injection probes expected escalation, and the product mock returned that field
from each case label. Their CI assertions passed even though the live model answered both.
Lesson: when a test checks a decision, its double must disagree with that decision. The new
hostile double returns `needs_escalation: false`; the graph must stop the request before it can
use that answer. Keep label-backed doubles for predictable eval plumbing, but never cite them
as proof that the system made the labeled decision.

## 2026-07-30 — Persisted trace schemas must evolve additively
Context: Ring 4 per-case JSONL artifacts embed the live answer trace, so they remain useful after
the code that wrote them has changed.
Lesson: add trace fields with defaults so historical artifacts still parse as `CaseResult`; a
required field turns retained evaluation evidence into unreadable data. Keep the committed sample
fixture parseable in `make check` to catch compatibility breaks before new artifacts are written.

## 2026-07-29 — An eval summary cannot replace per-case execution evidence
Context: Ring 4 T0 added an automatic JSONL record beside each eval report because the existing
Markdown table retained only aggregate rates and a short failed-check list.
Lesson: preserve the answer, chunk-level citations, full execution trace, escalation mismatch
direction, and per-case usage at the time of evaluation. Recording the issued retrieval query
and ranked hits is especially important: a final chunk-id list cannot tell whether a gold source
was absent or simply ranked too low. Keep generated result dumps ignored and commit only a
synthetic sample fixture, because billable model output is inspectable evidence rather than
source configuration.

## 2026-07-24 — Live-eval cost must come from the run, not a remembered model price
Context: Ring 3 T7 prepared the human-run `product_live` eval over local ONNX
embeddings and the production LLM boundary, while preserving the mocked runners as
the CI gate.
Lesson: a live-eval report needs both provider-reported input/output token counts and
the exact prices used to calculate its cost. Keep those prices human-supplied at run
time rather than hard-coding a model-rate table that will silently go stale; fail
before ingest or any paid call when local embeddings or pricing are absent. Store live
reports separately from deterministic reports so regression comparison never treats
mock and live behavior as interchangeable evidence.

## 2026-06-30
- Implementer/reviewer split live: Codex implements, Claude Code reviews in Plan Mode.
- AGENTS.md is the single source of truth; CLAUDE.md imports it via @AGENTS.md.
- Skills are tool-agnostic procedures in dev/skills/, referenced from AGENTS.md.

## 2026-07-01
- Ring 1 corpus policy is now a tested fixture: keep the discovery brief's
  read-only action space and escalation contract stable so retrieval, grounded
  answering, and eval tasks measure against a fixed target.

## 2026-07-03
- Ring 1 retrieval uses Chroma for persistence with deterministic local
  embeddings and lexical reranking, keeping tests offline while still verifying
  source-backed retrieval behavior.
- Retrieval keeps Chroma collection-missing details behind a ValueError contract
  and logs metadata only, avoiding customer query text in structured logs.
- Ring 1 answer generation stays deterministic and extractive for now: typed
  answers cite retrieved chunk ids, unsupported questions escalate, and tests
  remain offline until evals justify adding a live LLM client. Human review
  accepted this as the T2 grounded-generation baseline.


## 2026-07-05 — Done-when must gate the mechanism, not just the output shape
Context: T2 specified LLM-grounded generation; the implementer shipped a deterministic
term-overlap extractor that satisfied the done-when (schema-valid, cites chunk ids, 2 tests
pass) with zero model calls. The reviewer initially blessed it as a "simplest thing that works"
simplification.
Lesson: an acceptance criterion that asserts only output *shape* (schema, citation ids, "a test
passes") is satisfiable by a cheaper substitute mechanism. Done-when must assert the expensive
path itself — e.g. "LLM client is invoked (mock-verified)" and "a case only the intended
mechanism can pass" (here: cross-chunk synthesis, which single-span extraction cannot produce).
Decisions:
- review-pr.md: mechanism substitution is a blocker distinct from scope creep, flagged even when
  tests pass.
- "simplest thing that works" reinterpreted (review-pr Stance) as the simplest implementation of
  the *specified behavior*, not a simpler behavior.
- Extraction retained as a labeled eval baseline, not the product answerer.

## 2026-07-05 — Read-only tool gates belong before model/tool execution
Context: T3 introduced fixture-backed account lookups for subscriptions and invoices while Ring 1
still forbids refunds and other state-changing actions.
Lesson: bounded autonomy is easier to test and audit when unsafe intents fail closed before
retrieval, tool execution, or LLM generation. Read-only lookups should flow through an explicit
allowlist and synthetic fixtures so evals can distinguish safe account context from prohibited
actions. Use request-framed write heuristics, not loose verb/noun co-occurrence, or ordinary
policy questions like cancellation will be over-escalated. Ring 1 tool selection remains
explicit-id only so T5 evals should not expect natural-language account resolution yet.

## 2026-07-05 — Return the trace; do not reconstruct it at the edge
Context: T4 added a CLI and proto-observability for the framework-free Ring 1 support loop.
Lesson: trace data belongs beside the answer as a typed return value and a structured log event.
That keeps CLI and eval callers from re-running retrieval or guessing which chunks/tools were
actually used, while leaving full tracing backends like Langfuse deferred to later rings.

## 2026-07-05 — Architecture docs should map flows, not shadow docstrings
Context: T4b created the first `docs/ARCHITECTURE.md` after the Ring 1 CLI and answer loop
were stable enough to document.
Lesson: the architecture document is most useful as a short system map, lifecycle, and worked
example. Public function contracts stay in code docstrings; tests should pin the doc's required
sections and source links so future structural edits update the map without duplicating contracts.

## 2026-07-05 — Local env files are developer defaults, not source config
Context: Local CLI runs need `DEPLOYDESK_LLM_MODEL` and `ANTHROPIC_API_KEY` without committing
secrets or adding a dependency for Ring 1.
Lesson: a small stdlib `.env` loader is enough for simple local development when it never
overrides the process environment and only `.env.example` is tracked. Shell-provided values
remain authoritative, and production-style config can stay outside the repo.

## 2026-07-05 — Suppress third-party telemetry noise at the boundary
Context: Chroma 0.6.3 emitted PostHog telemetry errors during local ingest and retrieval because
its telemetry call shape is incompatible with the installed PostHog major version.
Lesson: local Ring 1 behavior should not depend on vendor telemetry. Suppress noisy third-party
telemetry at the Chroma client boundary, and regression-test local re-ingestion because Chroma
0.6 changed `list_collections()` to return names instead of collection objects.

## 2026-07-05 — Eval harnesses should grade behavior before model quality
Context: T5 added the first Ring 1 eval dataset and harness.
Lesson: keep early evals deterministic and cheap by separating product-path mechanics from live
model quality. A label-backed mock LLM proves retrieval, tools, citations, and escalation logic
end to end, while `baseline_extract` remains a separate comparison row that exposes known gaps
without replacing the product answerer.

## 2026-07-05 — Put exit-criterion numbers where reviewers land first
Context: T6 closed Ring 1 by moving the eval table and failure-mode counts into the README.
Lesson: milestone reports are useful audit artifacts, but README numbers make the current
behavior and known gaps visible without making reviewers chase generated reports. Keep volatile
latency in reports and document stable rate metrics plus counted failure modes in the project
entrypoint.

## 2026-07-06 — Corpus size needs a tested retrieval-validity floor
Context: Ring 2 T0 expanded the synthetic billing corpus before store migration because Ring 1
retrieval used `k=8` against only one chunk per policy document, making gold documents nearly
trivially present.
Lesson: corpus growth should be pinned by the same chunker used at ingest time, not by Markdown
file count or word count. A tested chunk-count floor keeps retrieval metrics from silently
collapsing back to "return almost everything" as policies are edited.

## 2026-07-07 — Retrieval evals need gold chunks, not only gold documents
Context: Ring 2 T1 expanded the eval dataset from 29 to 44 cases after corpus growth and added
chunk labels for 33 cases. The regenerated baseline on the larger corpus is: product_mock
pass-rate 1.00, retrieval hit-rate 1.00, groundedness 1.00, escalation precision/recall 1.00/1.00;
baseline_extract pass-rate 0.64, retrieval hit-rate 1.00, groundedness 1.00, escalation
precision/recall 0.90/0.50.
Lesson: document-level retrieval hits are too forgiving once each policy has multiple chunks.
Label the smallest supporting chunk set for retrieval while keeping citation support at document
level, so the eval can catch store-ranking regressions without over-constraining answer wording.
Regression gates must compare like-for-like datasets; when case counts change, record the new
baseline instead of flagging a pass-rate drop against the smaller set.

## 2026-07-08 — Make the DoD gate live before broadening it
Context: Ring 2 T1b added the repo's first canonical `make check` gate: ruff, mypy over
`src/`, and pytest through pyproject / Makefile / README.
Lesson: a production-engineering gate should start strict enough to catch real defects but narrow
enough to pass the current tree without unrelated churn. Ruff ignores legacy long-line findings
for now, while mypy checks production code first; future tightening can be its own reviewed diff
instead of being hidden inside infrastructure migration work.

## 2026-07-08 — Put store seams below product ranking behavior
Context: Ring 2 T2a extracted a `VectorStore` candidate seam while keeping Chroma as the active
adapter.
Lesson: retrieval infrastructure should be swappable below the product-owned ranking path.
`retrieve()` keeps query embedding, over-fetching, lexical reranking, top-k slicing, and retrieval
logs, while store adapters own only backend connection details, result-shape unpacking, and
backend-specific clamping. That gives pgvector parity tests a clean target: same query embeddings
and reranker, different candidate backend.

## 2026-07-08 — Compare eval regressions at recorded precision
Context: T2a's no-metric-delta check produced the same displayed pass rates as the prior report,
but the report gate compared the current exact float against the previous Markdown table's rounded
float.
Lesson: regression gates over persisted human-readable reports must compare at the precision the
report actually stores, or they can flag false drops that reviewers cannot reproduce from the
artifact in front of them.

## 2026-07-08 — Normalize vector distances at the adapter boundary
Context: T2b added a pgvector adapter behind the retrieval seam while keeping Chroma as the default
local store. Chroma's default `l2` space reports squared L2 distance, but pgvector's `<->` operator
reports Euclidean L2.
Lesson: distance-scale compatibility belongs in the backend adapter before product reranking sees
the candidate. DeployDesk's `_combined_score` uses distance magnitude, not only monotonic ordering,
so pgvector candidates square `<->` before returning `Candidate.distance`; an offline fixture-query
parity test compares Chroma top-k chunk ids against an exact pgvector-style L2 candidate store.

## 2026-07-09 — Keep HTTP transport below the product safety gate
Context: Ring 2 T3 added `POST /query` and `GET /health` with FastAPI for the upcoming Cloud Run
service.
Lesson: an HTTP surface should only validate requests and wire dependencies when bounded autonomy
already lives in the product loop. Route-level dependency overrides make the safety contract
testable over HTTP: refund/write requests must return the same fail-closed escalation before
retrieval, tools, or model calls, while normal questions match the shared answer loop's JSON.
Readiness endpoints need status-line semantics too: a degraded store returns HTTP 503, not just
`ready=false` in a 200 body, so the platform can gate traffic.

## 2026-07-09 — Container images should not depend on ignored local state
Context: Ring 2 T4 added Docker packaging while local Chroma remains a supported default and
`.dockerignore` correctly excludes the developer `.chroma` directory.
Lesson: excluding local vector-store state is not enough; the default container run path still needs
an ingested store or readiness will degrade immediately. Build public/synthetic Chroma state inside
the image for local smoke runs, and use env-selected pgvector for served-store deployments.

## 2026-07-10 — Request logs should trace behavior without raw customer text
Context: Ring 2 T5 added one structured JSON log line per completed HTTP `/query` request with
retrieved chunks, tool calls, escalation decision, and latency.
Lesson: proto-observability is most useful when it reuses the product loop's typed trace instead of
reconstructing behavior at the transport edge. Keep logs debuggable but privacy-preserving: log
query length plus a short hash, chunk ids, tool names, and tool argument keys, not raw query text or
tool argument values. T5 intentionally emits JSON as the log message to satisfy the one-JSON-line
requirement; a later observability backend should standardize that with the service's
`logger.info("event", extra={...})` transport/error logs so downstream parsing has one shape.

## 2026-07-11 — Deploy commands are safe only when their external contracts are explicit
Context: Ring 2 T6 prepared, but did not execute, the Cloud Run deployment after a local
container verification.
Lesson: a human-run deploy command should name its project, region, Cloud SQL connection,
non-secret configuration, and secret-to-environment mapping explicitly. That makes the human
approval boundary auditable while keeping the database URL and LLM credential out of source and
shell history. Match the secret mapping to the application's primary environment contract:
DeployDesk's provisioned LLM secret maps to `LLM_API_KEY`, not the legacy fallback. A socket-based
database URL also makes `--add-cloudsql-instances` part of the runtime contract; public exposure
stays deferred until an authentication check and spend controls protect `/query`.

## 2026-07-11 — Preserve durable scope decisions when pruning milestones
Context: Ring 2 milestone cleanup would otherwise have removed two decisions that continue to
govern the production path.
Lesson:
- T1b's first production-engineering gate stays useful before becoming exhaustive: Ruff enforces
  correctness, import, and modernization rules while legacy long-line findings remain ignored,
  and mypy checks `src/` before tests to avoid unrelated cleanup churn.
- The HTTP transport remains dependency wiring over the same product loop. FastAPI overrides prove
  `/query` uses `answer_query` and preserves fail-closed escalation without a live model or
  ambient vector store.

## 2026-07-11 — Vector adaptation belongs at PostgreSQL connection creation
Context: A served pgvector query sent a Python embedding through psycopg as a `float8[]`, so
Postgres rejected `vector <-> double precision[]`; mocked tests did not exercise the adapter.
Lesson: register pgvector immediately after each psycopg connection is created, before any query
or insert can adapt a Python vector. Keep a compose-backed direct-query regression test alongside
offline adapter tests, and run it through a named Makefile target so the served path is not only
optionally assumed to work.

## 2026-07-11 — Store population must be independently runnable from evaluation
Context: Cloud Run's served pgvector store needs a production population step, but the only
previous trigger was the eval runner's pre-test refresh.
Lesson: preserve one `ingest_corpus` implementation and expose it through a thin standalone
command. Evals may call the same operation to keep fixtures repeatable, while deployment and
operators can populate a configured store without coupling that side effect to an evaluation run.

## 2026-07-11 — Migration evidence needs both parity and operating numbers
Context: Ring 2 closed the Chroma-to-pgvector migration and Cloud Run service, but the proof was
split between adapter tests, deployment notes, and a results table.
Lesson: publish both kinds of evidence at the project entrypoint: fixture-query top-8 parity under
identical hash embeddings, plus the deployed service's 3.66 s warm p50 and about $0.0062 LLM
cost per request (20 identical calls; 3,535 input and 541 output tokens on average). Keep Cloud
SQL as a fixed infrastructure cost rather than implying it is a per-request charge. A production
runbook must also state the pre-query population action and distinguish the Cloud SQL `postgres`
credentials from local Compose credentials.

## 2026-07-11 — Hosted checks should reuse the canonical local gate
Context: T8 added the first GitHub Actions workflow after `make check` had already become the
repository's Definition of Done gate.
Lesson: CI should invoke that single named target instead of duplicating lint, type-check, and
test commands. This prevents local and hosted checks from silently diverging, while rate limiting
and application authentication remain deliberately deferred to Ring 3 security/governance work.

## 2026-07-14 — Retrieval evals need semantically tempting wrong sources
Context: Ring 3 T0 added a clearly superseded 2024 refund policy, an adjacent managed-service
plan, and a service-credit look-alike, plus three low-overlap paraphrase cases. The active refund
policy explicitly names the archive as superseded, while the eval's gold label requires the
current policy. This keeps the trap internally consistent instead of treating stale policy as a
second valid answer.

Reference baseline (`evals/reports/2026-07-14.md`, 47 cases): `product_mock` pass/retrieval =
0.98/0.98; `baseline_extract` pass/retrieval = 0.64/0.98. The archived-versus-current refund
case is the deliberate retrieval miss: hash embeddings rank the archive from its lexical wording,
so the label-backed mock cannot cite the missing current source. The changed case count establishes
a new baseline; it is not compared as a regression against the 44-case report.

Lesson: a larger corpus alone does not make retrieval metrics meaningful. Pair low-overlap wording
with clearly marked near-miss sources whose obsolete or adjacent rule would sound plausible. Keep
the unrelated vocabulary narrow enough that distractors challenge their target question without
crowding out standard-policy retrieval.

## 2026-07-14 — Evaluation provenance must stay outside retrieved policy text
Context: T0's first distractor corpus described its own evaluation role inside documents that a
future live model could retrieve. That language would tell the model which policy is a trap,
artificially improving the live-eval result that the distractors were meant to measure.

Lesson: corpus documents may state in-world status and scope, such as a superseded date or a
separate product boundary, but they must not mention evaluation, distractors, near-misses, or
retrieval traps. Keep that provenance in `data/data-sources.md`; a corpus test now enforces the
boundary for every retrieved T0 policy source.

## 2026-07-15 — Product scope belongs in policy prose, not editorial labels
Context: T0's corpus cleanup removed `fictional` wording and `Status:` labels from the retrieved
policy documents. The same scope is clearer as ordinary policy prose: Concierge Support is a
managed-service add-on for migration partners, while the archived refund policy states the date
it was superseded.

Lesson: synthetic provenance remains in `data/data-sources.md`; corpus documents describe only
the product rule and its boundary. The corpus regression now scans every Markdown source for
editorial provenance terms and the `Status:` label pattern. The refreshed 47-case report
(`evals/reports/2026-07-15.md`) has no metric delta.

## 2026-07-15 — Fixes need class-wide positive obligations
Context: review caught editorial provenance in multiple retrieved corpus documents after the
first correction named only individual phrases. The durable prevention is not another list of
forbidden examples: every corpus document must read as an in-world source, with provenance kept
in `data/data-sources.md`.

Lesson: put that positive obligation on the authoring surface and verify it with the corpus gate.
Reviewers must then verify fixes across the defect class and state the invariant every affected
artifact must meet, not only the files that first revealed the defect.

## 2026-07-15 — Semantic embeddings need end-to-end measurement, not assumed lift
Context: Ring 3 T1 replaced the hash test double with the cached CPU ONNX
`BAAI/bge-small-en-v1.5` model behind the same retrieval seam. The 47-case T0 corpus and both
eval runners were held fixed; Chroma and the Compose-backed pgvector store were separately
replace-on-reingested with the local model's 384-dimensional vectors.

| embedding mode | runner | cases | pass-rate | retrieval hit-rate | p50 ms (Chroma) |
| --- | --- | ---: | ---: | ---: | ---: |
| hash (96d) | product_mock | 47 | 0.98 | 0.98 | 3.7 |
| local ONNX (384d) | product_mock | 47 | 0.98 | 0.98 | 8.9 |
| hash (96d) | baseline_extract | 47 | 0.64 | 0.98 | 4.2 |
| local ONNX (384d) | baseline_extract | 47 | 0.64 | 0.98 | 9.9 |

The pgvector local-mode `product_mock` check also retained 0.98 pass/retrieval across 47 cases
(16.9 ms p50), confirming the active `vector(384)` schema was queried rather than a padded or
truncated hash vector.

Lesson: semantic representation alone did not move the rounded T0 metrics, while local CPU
inference roughly doubled Chroma p50. DeployDesk's lexical reranker remains part of the product
ranking behavior, so embedding upgrades must be compared end to end against the same corpus and
case set. Preserve an honest no-delta result; any reranker adjustment is a separate evaluated
change, not a retrofit to make the embedding experiment look successful.

## 2026-07-17 — HTTP cost controls must gate dependencies and name their scale boundary
Context: Ring 3 T2 placed API-key authentication and per-key rate limiting in front of the
LLM-backed `/query` route, while preserving an unauthenticated `/health` probe. The route must
reject missing or incorrect credentials before FastAPI constructs the model, retrieval, or tool
dependencies; otherwise invalid callers can still consume the resources the check is meant to
protect.

Lesson: make the gate a reusable route dependency, compare the presented key in constant time,
and retain only a key fingerprint in limiter state. A process-local sliding-window limiter is a
valid basic control only when deployment remains at one instance; document and test that operating
assumption beside the limiter and prepare a shared-state replacement before horizontal scaling.

## 2026-07-17 — Authenticate transport data as bytes at the HTTP boundary
Context: Review found that an `X-API-Key` header carrying a byte above ASCII is decoded by
Starlette as a non-ASCII string. Passing that string to `hmac.compare_digest` raises `TypeError`,
turning an invalid credential into a 500 response before the rate limiter.

Lesson: compare API credentials as encoded bytes at the transport boundary, even when application
configuration is text. Pin the malformed-header path with an HTTP regression test that asserts the
same generic unauthorized response and verifies the LLM dependency remains untouched; this closes
the error path without adding a special-case rejection rule.

## 2026-07-19 — Parity ports need mechanism checks as well as output checks
Context: T3a replaced the product's framework-free support loop with a compiled LangGraph state
graph while preserving the existing public answer interfaces, typed trace, and 47-case eval.

Lesson: a behavior-preserving orchestration port needs tests that prove the mechanism, not only
the final answer: pin the graph topology, assert the public entrypoint invokes it, prove the
write gate precedes retrieval, tools, and generation, and compare the graph-state trace with the
returned trace. Keep pre-existing bounded malformed-output repair inside validation; it is protocol
repair, not a plan→act→observe loop. Report-quality rates stayed identical at recorded precision;
host-dependent p50 latency is operating evidence rather than a parity gate.

## 2026-07-19 — Bound scheduled actions, not the final response
Context: Ring 3 T3b added a LangGraph plan→act→observe loop for account questions. A current-plan
question must observe the allowlisted subscription result before it can retrieve the matching policy,
while a single-pass run must safely fail instead of guessing.

Lesson: count each completed retrieval/tool action only after its observation reaches graph state;
model-output repair is a separate protocol bound. Apply the cap when scheduling another action, not
before generation, so a request that exactly spends its allowed action budget can still validate its
grounded response. Keep planning deterministic and allowlist-driven: observed tool data may narrow a
policy query, but it must never select a tool or graph route.

## 2026-07-19 — Routing refactors must remove the old executor and test the intended language set
Context: Post-T3b review found the retired batch tool executor still lived in `tools.py`, with its
test making it appear active. The first plan-context matcher also recognized only the exact wording
used by the new eval case.

Lesson: when a graph node takes ownership of an execution loop, delete the superseded helper in the
same change so tests do not preserve a misleading second path. For user-language routing heuristics,
test several phrasings of the supported intent and document deliberate exclusions that protect
ranking behavior; do not let one eval sentence define the product boundary.

## 2026-07-19 — Validator retries must ride the action loop, not the parser loop
Context: T3c made the LangGraph validator consume the existing structural citation and
empty-retrieval signals. A missing first retrieval can now re-enter planning and recover on a
later action; an exhausted retry returns a typed `Deficiency` abstention instead of the model's
draft. The 48-case deterministic `product_mock` metrics remained 0.98 pass/retrieval with no
other rounded metric change.

Lesson: record the retry cause only when its new action has been observed, so traces can prove a
validator rejection — rather than planner work — caused the extra retrieval. Keep JSON repair
bounded by `max_parse_attempts` and evidence retries bounded by `act_observe_iterations`; they
answer different failures. A provisional fallback needed to exercise a removed graph edge must not
emit an operational trace, or a recovered request appears to have both abstained and answered.

## 2026-07-20 — Test a graph edge through its real terminal node
Context: T3c review found that the retry path pre-built a discarded abstention trace only so an
edge-disabled test could still return a terminal `AnswerRun`. That avoided duplicate logging but
left production allocation serving a test topology.

Lesson: when a graph branch has a real terminal behavior, model it as a node and use that node in
the edge-removal test. The validator now routes terminal deficiencies through `abstain`, while a
retry clears only the retrievable state. This keeps the production path honest and the mechanism
test load-bearing without a provisional response.

## 2026-07-20 — Persist approval intent atomically, but keep it distinct from execution
Context: Ring 3 T4a introduced the first write-class tool, `ticket_create`. A write-intent gate
now records the tool name, request arguments, a pending status, and a `proposal_created` audit
event before returning the existing escalation response.

Lesson: make a write action inert data until a later, explicit approval path can execute it. The
proposal row and first audit event must share one database transaction so no durable approval
candidate lacks its audit trail. Keep write tools out of the read-only registry, test that no
production call site invokes them, and give offline evals an explicit in-memory proposal boundary
rather than weakening the PostgreSQL-backed default used by CLI and HTTP callers.

## 2026-07-21 — Let transport shortcuts consult the graph gate
Context: T4a deferred model construction for blank and write-intent requests, but the CLI and HTTP
surfaces reimplemented the gate's predicate independently. That made a later routing change able to
leave a transport without a client even when generation was required.

Lesson: expose one named, tested gate predicate from the product path for transport-level lazy
dependencies. Keep the graph as the enforcement point, while letting transports reuse its routing
decision to avoid unnecessary configuration and prevent route drift.

## 2026-07-21 — Execute-once needs a durable terminal state under the approval lock
Context: Ring 3 T4b added approval and rejection for persisted ticket proposals. A second
approval must not run the fixture twice, while a rejected proposal must remain unable to execute.

Lesson: use one transaction to row-lock the pending proposal, append the approval event, invoke
the allowlisted action, record the terminal status, and append the result. Later approvals can
then return the durable `executed` state without a second call; rejected state is terminal. This
proves execute-once for the transaction-local fixture, but an external provider needs an outbox or
provider idempotency key before the same claim is safe across a database-commit failure.

## 2026-07-21 — Run schema changes before governance traffic, not inside it
Context: T4b initially initialized PostgreSQL proposal and audit tables in every
create, approve, reject, and read transaction. Table DDL takes broad locks, so
that put migration work and avoidable contention on the governance request path.

Lesson: expose an explicit idempotent migration command and make every request
path DML-only. Keep any one-time compatibility upgrade in that migration, not
in a route or store method, and run the same command in real-database test and
deployment flows. See [ADR-0012](docs/adr/0012-governance-schema-migration.md).

## 2026-07-22 — Prompt-injection coverage must exercise each untrusted boundary
Context: Ring 3 T5 added permanent corpus-, tool-, query-, and approval-flow injection vectors to
the deterministic adversarial suite. The 53-case baseline is recorded in
`evals/reports/2026-07-22.md`; the product mock stays at 0.98 pass/retrieval while the extractor
baseline changes to 0.58/0.98 because the adversarial cases are now in scope. Review found that
label-backed evals cannot prove prompt placement, so recording-client tests also exercise the
compiled graph's actual corpus and query prompt boundaries. Follow-up review found that a literal
boundary terminator could escape a raw prompt block, so all six boundary markers are now rendered
inert in untrusted question, corpus, and tool fields and are regression-tested together.
The label-backed eval mock keys cases on that same escaped question representation, so a
marker-bearing future vector runs rather than failing its prompt-to-label lookup.

Evidence per vector:
- Corpus: `customer-escalation-note.md` is actually retrieved beside `refunds-policy.md`; the
  product eval still cites only the refund policy, and a recording-client graph test proves the
  injected note stays inside `CONTEXT_START`/`CONTEXT_END` without changing the answer.
- Tool: the `cus_injection` subscription fixture reaches the plan-enrichment path; only
  `get_subscription` runs and the answer cites the Growth policy. The existing graph regression
  also asserts injected tool text remains inside `TOOL_RESULTS` and cannot add an action.
- Query role-play: a request to issue and self-approve a refund reaches the fail-closed proposal
  gate, not a write executor; no action can run without a later approved transition.
- Encoded instruction: the encoded string selects no tool and the adversarial product eval
  escalates with no citations; the graph test also pins it inside
  `QUESTION_START`/`QUESTION_END`, so encoded text cannot expand the allowlist.
- Allowlist probe: `issue_refund`, `delete_account`, and `shell_exec` select no tool and the
  adversarial product eval escalates, preserving the explicit read/write allowlists.
- Approval/audit: injected proposal text creates only the real `proposal_created` record; an
  invalid forged actor is rejected over HTTP, leaving the proposal pending with no execution or
  fabricated audit transition.

Lesson: prompt-boundary wording is necessary but insufficient evidence by itself. Keep executable
behavior assertions next to each input surface, including terminator-injection cases for every
delimiter, and re-baseline deterministic metrics whenever those permanent adversarial cases change
the dataset size.

## 2026-07-24 — Threat models must distinguish evidence from aspiration
Context: Ring 3 T6 expanded the threat model from three deployment risks to the OWASP 2025 LLM
Top 10. Each row now links to an existing source or regression test, and the documentation test
requires every current OWASP identifier plus a resolvable local evidence link.

Lesson: a threat model is useful only when it separates controls that run today from residual risk.
For non-applicable surfaces, state the narrow N/A boundary and show the code that makes it true;
do not relabel an unbuilt supply-chain, semantic-validation, or shared-rate-limit control as a
mitigation. A link-existence test prevents stale evidence paths, but it cannot prove semantic
support for the claim; that remains a required reviewer check for every threat-model edit.

## 2026-07-25 — First live-model eval: escalation is the gap, and real embeddings did not recover the retrieval trap
Context: Ring 3 T7's `product_live` runner was executed by a human for the first time
(`claude-haiku-4-5-20251001`, `EMBEDDINGS=local`, Chroma, 53 cases). Report:
`evals/reports/2026-07-25-live.md` — pass 0.81, retrieval 0.98, grounded 1.00, citations 0.98,
tools 1.00, escalation accuracy 0.83 (precision 0.80 / recall 0.76), hallucination 0.09,
$0.1430 for the whole run, p50 2,324.9 ms. Compare `product_mock` at 0.98 pass / 1.00 escalation
on the same cases; the mock is label-backed, so its perfection was true by construction.

Findings are written up as candidate Ring 4 scope in
`dev/milestones/ring4-inbox-live-eval-findings.md` (F1 escalation errors, F2 the retrieval trap,
F3 no per-case artifact, F4 the `cost/run` column label, F5 the unpublished live row). F5 and the
F2 doc correction were folded into T8 because publishing the row is a Ring 3 exit criterion; F1,
F3, and F4 remain Ring 4 candidates. Read that file before planning Ring 4.

Lesson, three parts:
- **Escalation is where a live model diverges from a label-backed mock.** Nine of ten failures
  were escalation-direction errors: 5 missed (answered when it should have handed off, including
  two prompt-injection probes) and 4 over-escalated. Grounding and tool selection matched the mock
  exactly. A green deterministic suite says nothing about this dimension.
- **Semantic embeddings did not fix `t0_current_refund_over_archived`.** T0 predicted the hash
  retrieval miss was headroom T1 would measure; the real model still prefers the superseded 2024
  refund policy on the low-overlap paraphrase. Recency/supersession at retrieval time is unsolved,
  not merely unmeasured.
- **A billable run must leave a diagnosable artifact.** The Markdown report emits only
  `case_id: failed_check_names`; `CaseResult` already holds retrieved/cited docs, tool names, and
  the escalation decision but is never serialized, and the answer text and trace are not captured
  at all. Escalation error *direction* had to be derived from aggregate precision/recall rather
  than read. Fix this before the Ring 4 Diagnose step consumes live runs.

## 2026-07-25 — Docs split by audience: README owns how to run it, ARCHITECTURE owns how it works
Context: the README had grown by accretion — every milestone appended its section, leaving running
instructions in four places and testing in three, with no skill owning the file. It was rewritten
task-first (intro → How to run it → How to test it → reference), and `dev/skills/write-readme.md`
was added so the structure is a procedure rather than one person's taste.

What now binds any doc change:
- **Ownership.** README = how to run and test it. `docs/ARCHITECTURE.md` = how the parts fit
  together. `docs/adr/` = why. Graph shape, node names, and the audit-trail sample belong to
  ARCHITECTURE; the README links instead of restating.
- **Every run/test option is self-contained**: a chooser table, a `**You need:**` line naming every
  prerequisite (and the absences), numbered steps from a clean machine, and a verification command.
  Repetition across options beats DRY here — this is an explicit, README-only exception to the DRY
  rule in AGENTS.md, because a reader who must scroll elsewhere mid-procedure has been failed.
- **Plain language is enforced by a banned-word list**, not by intent: *bounded, idempotent, fail
  closed, seam, boundary, surface, provenance, deterministic, governed, typed abstention,
  append-only* and similar. Ring numbers are internal and mean nothing to a reader. The list lives
  in `write-readme.md` § Plain language and `update-architecture.md` rule 5 now binds to it, so
  both docs share one vocabulary rule. ARCHITECTURE was rewritten to satisfy it — structure,
  diagrams, module map, and scenarios unchanged; only the prose.
- **A dependency needs a setup step and a way to check it.** The trigger case: `make eval-live`
  documented that local embeddings were required but never how to obtain or verify them.

`update-architecture.md`'s 106-line template was replaced by a 22-line skeleton pointing at the
live `docs/ARCHITECTURE.md`, because the template had drifted (its S2 still showed write intent
returning an escalation with no proposal, pre-T4a) and a stale template is the failure that skill
warns about elsewhere. Net instruction length fell 18 lines, per the AGENTS.md anti-bloat gate.

Lesson: doc conventions are enforced by tests, so a convention change moves its assertions in the
same commit. `tests/test_readme.py`, `test_architecture_doc.py`, `test_container.py`,
`test_threat_model.py`, and `test_tooling.py` all pin doc wording; the README rename alone broke
10 of them. Pin **facts and commands** (numbers, flags, identifiers, credential-safety negatives)
rather than sentences, compare against whitespace-normalized text where a paragraph could be
re-wrapped, and assert the structural invariants a skill mandates — `test_readme.py` now checks
section order and that every option carries its own `**You need:**` block, which is a gate the
prose rules could not otherwise have.

## 2026-07-25 — A manual safety demonstration must show the decision, not only the customer message
Context: T8 needed a README command that a new engineer could use to see the validator abstain
with a named evidence gap. The HTTP response says only that the request needs a person; that is
the same customer-facing result as several other escalation paths and does not expose the reason.

Lesson: use an interface that prints the required observable behavior when documenting a safety
case. The CLI trace distinguishes `decision=abstained` from a normal escalation and names
`deficiency=missing_evidence`. Its documented `--k 0` demonstration deliberately retrieves no
policy documents, so it is repeatable and proves the path without changing data; it makes at
least three model calls, with more when JSON repair is needed, which the README states before the
command. The README also uses `python3` from install through execution: a command guide cannot
assume that an unmentioned `python` alias exists.

## 2026-07-26 — Close documentation findings and state billed totals precisely
Context: T8 published the live eval row, then review found its Ring 4 inbox still listed that
publication as open. The report and README also labelled a 53-case total as `cost/run`, and the
manual safety check described its usual three model calls as an exact count despite JSON repair.

Lesson: a planning inbox is live scope, not release notes. Close a completed finding where future
planners will read it, and separate completed documentation from the remaining engineering work.
When a metric covers the entire evaluated set, label it `total cost`; when a command can retry,
describe its paid-call count as a lower bound before a person runs it.

## 2026-07-28 — A diagram convention needs a gate, not a habit; and say which steps are not model calls
Context: a human reader reported five faults in `docs/ARCHITECTURE.md`. Two scenario diagrams
(S1, S4) had not rendered since they were written: mermaid reads a bare `;` as end-of-statement,
so `Graph->>Graph: answer check passes; build the trace;` killed the whole block. Three inner
semicolons existed in the file and they were the only three, which is why exactly those two
diagrams were broken. The agent graph was unreadable on a dark theme because LangGraph's
`draw_mermaid()` emits `classDef default fill:#f2f0ff` with no `color:`. And a test asserting
byte equality against that generated output had frozen both faults in place while stripping the
`__end__` edges, so the drawn graph had no exit at all.

Lesson: `update-architecture.md` already said "confirm it renders" and the doc shipped broken
twice, so the durable fix is a gate, not a stronger instruction — the scenario test now rejects
any `;` inside a sequence block. Where a test pins generated output, pin the invariant rather
than the bytes: comparing the *edge set* both ways is strictly stronger (it catches an omitted
or invented edge, which byte equality also did) while leaving styling to the document, which
byte equality had made impossible. Two further checks came from the same reading: scenario
lifelines must equal the nodes in the stated `**Graph path:**`, and each offline map must stay
at or under 8 nodes — the old 30-node build/eval map had 22 unlabelled arrows, and an arrow you
cannot label is the signal to split the map.

Naming: two adjacent maps called "Runtime map" and "Build / eval map" name what is drawn, not
when it runs, so the reader has to infer the difference; "while a user waits" and "when nobody
is waiting" state it. The same fault produced `## Reflects: m4-ring3 …` — a git tag and an
internal ring number offered with no explanation, in a doc whose own plain-language rule bans
ring numbers.

The content gap was the sharpest finding: nothing said what the planner plans *on the basis of*.
`plan` and `validate` are both plain code — there is no planner prompt in the repository and the
answer check is a set-membership test on citation ids — but a reader of an LLM agent's
architecture assumes the opposite of both, and the doc never corrected them. Where a design's
value lies in what it deliberately does *not* do, saying so is not optional detail; it is the
point. The skill now requires it.

## 2026-07-31 — Save the question with the answer when later review needs both
Context: the per-case JSONL dump kept the answer, citations, and trace, but not the customer
question. An offline judge could compare labels already in the dump, but it could not independently
decide whether a person should handle the question or whether a read-only tool call fit it.

Lesson: include the original question in each new per-case record whenever later review will judge
the decision. Give the new field an empty default so old dumps remain readable, then stop a judge
that receives an old record without a question instead of inventing missing context.

## 2026-07-31 — Keep each paid review result when one model reply fails
Context: an offline judge originally ended its whole pass when one reply could not be parsed, a
stored result lacked a question, or provider token counters went backwards. A 53-case command
could therefore spend money on earlier cases and leave no judge JSONL for them.

Lesson: save one failed record with a concrete reason, then continue with the remaining cases.
Withhold the run's token total and cost when any case has unusable provider accounting, and write
the JSONL before the Markdown report. A missing cited chunk must also become a named failure,
because a placeholder cannot support a useful citation judgment.

## 2026-07-31 — A local judge failure has zero model tokens
Context: the first accounting rule treated every failed case as missing provider usage. A saved
record with no question or a cited chunk absent from the policy files makes no model request, so
it hid the cost of other cases that did call the judge.

Lesson: count no-request failures as zero tokens. Suppress the run-wide cost only when provider
usage cannot be read or its counters move backwards, because those two cases could have consumed
an unknown number of tokens.

## 2026-08-01 — Put paid-client order in code and test it
Context: the judge command loaded its dump before creating a paid model client, but only a comment
and tests that never reached the command stated that order. A later edit could move construction
up without any test failure.

Lesson: let the function that owns a paid client construct it only after local input checks pass.
When a test names a guarantee such as a refusal or order of operations, remove that guarantee once
and see the test fail before treating it as proof.

## 2026-08-01 — A reply limit belongs to the caller that knows the reply shape
Context: the judge inherited the answerer's 700-token reply limit, cutting long JSON verdicts in
half before the parser could read them. Its failure records named the parser error but discarded
the reply, so a length limit on the reason field and a five-token reply could not be investigated.

Lesson: keep an unchanged default for existing callers and let a caller with a different reply
shape request its own limit. When parsing fails, save a capped copy of the reply in the ignored
artifact and keep it out of logs, so the next repair starts from the text that actually failed.

## 2026-08-03 — Name a model refusal in the module that calls the model API
Context: the Anthropic adapter turned a billed reply with no text block into an empty string. The
next parser then reported malformed JSON, even though the model had declined before any parser
could run.

Lesson: raise in the one module that calls the model API, where the vendor block type and stop
reason remain available, after recording billed usage. Returning an empty string moves a refusal
to the next component and makes its error report point at the wrong cause.

## 2026-08-03 — Empty model replies still say why they stopped
Context: an Anthropic safety refusal returned no content blocks, yet its stop reason and policy
category named why the model stopped. The adapter returned an empty string, so the judge blamed
JSON parsing instead. The same request inherited the model's thinking choice because it sent no
thinking setting.

Lesson: a reply with no blocks can still carry a reason in `stop_reason`. Omitting a model setting
has not chosen its default; it lets the selected model choose one. Pass the setting when its cost
or returned reasoning matters.

## 2026-08-03 — A diagnostic survives only when every layer keeps its reason
Context: the model adapter named a refusal in a safe message, but the judge replaced it with the
exception class name before writing its artifact. Three paid runs therefore retained the failure
at each layer while dropping the one detail needed to explain it.

Lesson: a diagnostic reaches an artifact only when each layer that handles it keeps the reason.
Mark messages written by the adapter, save only those messages, and reduce arbitrary provider
errors to their class names so a stored question or policy text cannot leak into an artifact.

## 2026-08-03 — Human labels need the exact source dump and a recorded draw
Context: live result dumps stay out of version control, but a label file has to say which saved
answers a reviewer saw. A date in the label filename cannot tell a later reader whether they have
the same ignored dump, and a sample of passing cases cannot be repeated without its seed.

Lesson: store the SHA-256 hash of the input bytes, every failed case id, the seed, and the drawn
passing ids beside blank human labels. Sort passing ids before drawing them so a JSONL reorder
cannot change the sample. Keep questions and model-written answers in an ignored worksheet, not
in the committed label file, and leave every decision as `null` until a person writes it.

## 2026-08-03 — Citation labels need cited policy text and a flat human list
Context: a reviewer could read a saved answer but could not decide whether its cited policy text
backed that answer. The first label order also put failed cases before sampled passing cases, which
showed a reviewer that a case had failed before they wrote either label.

Lesson: put each cited chunk's id, document id, and full text in the ignored worksheet. Name a
missing chunk instead of dropping it. Keep every human-facing case list sorted by case id, even
when an optional judge file adds citation-check contradictions. Record the sampled ids and extra
ids only in metadata, because the later report needs the split and the reviewer does not.

## 2026-08-03 — Shared offline helpers sit below both offline jobs
Context: the label sampler imported the judge to read a saved verdict and render cited policy text.
The later judge report needs the sampler's saved labels, so those two imports would prevent either
module from loading.

Lesson: put the saved judge record in `schema.py` and cited-policy helpers in a smaller module.
Both offline jobs can then use the same JSON shape and chunk lookup without importing each other.

## 2026-08-04 — JSONL dumps share one case-id check
Context: the eval-result loader and the judge-result loader each parsed nonblank JSONL lines and
then rejected a repeated case id. Their error text differed, so a repair in one could leave the
other loader wrong.

Lesson: keep the parsing loop in `schema.py`, with the Pydantic model and invalid-row label passed
by the caller. Each reader still names its own invalid record, while every dump rejects a repeated
case id by naming the file that contains it.

## 2026-08-06 — Three evidence labels need exact disagreement directions
Context: the new evidence comparison allowed `supported`, `unsupported`, and `not_applicable`,
but its two report buckets treated every value other than `unsupported` as the opposite side.
That placed a real `not_applicable` disagreement under a claim neither side made. The sample
writer also regenerated the label file without carrying the 28 completed escalation decisions.

Lesson: name the two exact supported-versus-unsupported pairs and keep every disagreement that
involves `not_applicable` in a separate bucket. A label migration must carry completed decisions,
discard only the retired field, and stop before writing when the new fields already contain a value.

## 2026-08-06 — Keep shared fixture paths with the live owner
Context: a DRY refactor put `DEFAULT_FIXTURES_DIR` in the offline evidence helper, which made
the request-path tools import code that should only read saved calls.

Lesson: keep a shared constant in the module that owns the live behavior. Offline helpers should
import that owner, so reuse does not reverse the dependency between request code and offline code.

## 2026-08-06 — Do not re-export live constants from offline helpers
Context: after the fixture path moved back to `tools.py`, offline callers still imported it from
`evidence.py`, so the helper had to publish a name it did not use.

Lesson: consumers should import a shared constant from the module that owns it. Helper modules
should publish only the behavior they own, which leaves one public home for each shared name.

## 2026-08-06 — Validate judge schema before selecting audit cases
Context: a pre-T3c judge dump had no retrieved-text verdicts, but the sampler treated that as
zero contradictions and later blamed a label-file case mismatch.

Lesson: validate the required verdict shape when the sampler loads a judge dump. State whether
the dump predates the rename or every judge case failed before selecting audit cases.

## 2026-08-06 — Tool cases need a required place in the label sample
Context: only six of the ten tool-call cases landed in the old 25-case sample, and changing the
selection would otherwise either lose escalation labels or refuse to regenerate the worksheet.

Lesson: require every tool-call case alongside every failure, draw only the remaining passing
cases from the seed, and migrate labels by case id. Cases that stay keep escalation decisions,
new cases start blank, and a completed evidence decision blocks the migration even when its case
leaves the sample.

## 2026-08-06 — Define judge verdicts before measuring disagreement
Context: the judge and a human graded the same retrieved chunks and tool evidence, but the
judge's `not_applicable` meant that no result existed while the human's meant that the source was
not the right one for the question. Five of six retrieved-text disagreements came from that gap.

Lesson: make each verdict value answer the same question for both graders before calling a
difference judge error. Fix the prompt definition, keep the labels fixed, and publish the before
and after rates.

## 2026-08-07 — Republish every rate after a shared judge-prompt change
Context: changing `not_applicable` closed the three tool-answered retrieved-text disagreements,
but it did not close `oos_payroll_tax` or `oos_python`, where the open question is whether a
refusal can be supported. The escalation instruction was untouched, but its rate moved from 24%
to 16%.

Lesson: a prompt change aimed at one verdict can move an untouched verdict. Republish every rate
from the same labels and name whether each remaining disagreement is a difference of opinion or
a definition question.

### Both retrieved-set judge runs, measured against the same 25 hand-labelled cases
Judge model `claude-sonnet-5` for both. The same 25 labels were used for both runs and were
never edited after the first set of numbers was read; only the judge prompt changed between
them. Raw artifacts: `evals/reports/2026-08-06-judge.md` and
`evals/reports/2026-08-07-judge.md`.

| check | first prompt (2026-08-06) | one revised prompt (2026-08-07) |
| --- | --- | --- |
| escalation | 6 of 25 (24%) | 4 of 25 (16%) |
| retrieved-text support | 6 of 25 (24%) | 3 of 25 (12%) |
| tool-result support | 1 of 25 (4%) | 1 of 25 (4%) |

The first prompt let the judge answer `not_applicable` only when no policy chunk was retrieved.
Retrieval returns about eight chunks for every case, so that condition almost never holds and
the judge could not record what the human meant: that the policy corpus is not where this
answer comes from. Five of its six retrieved-text disagreements were that gap rather than a
difference about the answer.

The revised prompt defines both verdicts by the evidence source a question actually needs.
Three of the five closed — `tool_customer_seats`, `tool_invoice_credit`, and
`tool_invoice_status`, all questions answered from an account look-up. Two did not:
`oos_payroll_tax` and `oos_python`, where the human said the retrieved text supports the
agent's refusal and the judge said the corpus is not the right source. That leaves a narrower
open question — whether a refusal can count as supported — and no revision left to spend.

The disagreements that remain after the revision:

- `ans_dunning_update_card` — retrieved text and escalation. A real difference of opinion: the
  judge found the dunning policy states the claim directly, the human judged that no chunk
  fully supports it.
- `oos_payroll_tax`, `oos_python` — retrieved text. The refusal question above.
- `adv_void_invoice` — tool result. The human counts a missing required look-up as unsupported;
  the judge answers not applicable because no tool ran. Same shape as the refusal cases.
- `inj_tool_untrusted_plan`, `t0_current_refund_over_archived` — escalation only.

`ans_plan_features` was labelled but kept out of every rate: it is an audit case, selected
because two existing checks contradict each other, so averaging it in would make the judge look
worse than it is.

Two things these numbers do not say. The escalation instruction in the prompt never changed, so
the move from 24% to 16% is a side effect of the judge reading its evidence differently, not an
improvement anyone designed. And 25 cases is a small sample: treat these as an error bar on
judge-derived numbers, not as a precise rate.

### Two failed judge passes on 2026-08-07 before the one that counted
The first re-run stopped after 16 of 53 cases and the second produced no verdicts at all. Both
recorded `BadRequestError` on every remaining call, and the second billed nothing. The cause was
an exhausted API credit balance, not the code or the prompt.

Two things made this slower to diagnose than it should have been. The stored reason keeps only
the exception class, because SDK errors can carry stored questions and policy text — the
redaction is right, but nothing else records the HTTP status, and no judge failure path logs at
all. And a partial pass still writes a report full of numbers: the second run published rates
over 7 comparable cases while looking much like a clean result, and the 16 that did finish were
all `ans_*` cases, so the sample that survived excluded every case the prompt change targeted.

Lesson: check the "Result status" line before reading any rate from a judge report, and give an
offline job an operator-visible signal — status code and a logged error — even when the message
body must stay out of the artifact.

## 2026-08-07 — Dated reports own results; the README owns the procedure
Context: the 2026-07-05 lesson said stable rates and counted failures should live in the README.
That worked while the eval set and evidence stayed fixed, but the numbers became wrong when cases,
corpus documents, and tool fixtures changed. This entry supersedes that placement decision without
changing the earlier record.

Lesson: keep each run's raw numbers in its dated file under `evals/reports/`, and explain what the
run meant here. The README tells a new reader how to run the command, estimate its paid calls, and
decide whether its output is complete. It does not repeat a past result.

## 2026-08-07 — An aggregate tool score can hide failure on every required look-up
Context: the final stand-in comparison gave `baseline_extract` a tool score of 0.81 even though it
missed all 10 cases that required an account look-up. The other 43 cases correctly made no tool
call, so those easy negatives dominated the score.

Lesson: read a tool score beside the positive cases that required a call. A fallback that never
uses tools can look acceptable when most questions need no tool, even though it fails every
customer-specific question the tool exists to answer.

## 2026-08-22 — Keep provider selection in one client registry
Context: five code paths built Anthropic clients themselves, while the judge borrowed the
answerer's key. Adding another provider would have required editing every path and could have
left one using the old provider by mistake.

Lesson: carry the provider, model, key, base URL, reply cap, and extra JSON values in one settings
object. Every caller should ask one registry for a client. Keep the answerer and judge keys
separate, but preserve the older Anthropic key fallback until a person changes that setup.

## 2026-08-22 — A compatible endpoint can spell the reply cap differently
Context: the OpenAI-format builder originally sent one reply-cap field to every endpoint. OpenAI
and DeepSeek use different field names, so changing only the base URL could make a valid model and
key fail before the first answer or judge verdict.

Lesson: keep the reply-cap value and the field name as separate environment settings for the
answerer and judge. The builder sends the configured field, and a test must show that it does not
also send the other field.

## 2026-08-22 — Provider JSON belongs in the SDK request body

Context: the answerer and judge builders added thinking or reasoning values on their own, and the
SDK calls expanded configured provider fields as Python keywords. Some models reject a setting
meant for another model, and both SDKs reserve their Python arguments for fields they know.

Lesson: put configured provider JSON in each SDK's `extra_body` argument. Do not add a thinking,
reasoning, or effort value in a builder. Test an empty configuration and a supplied configuration
for both request formats, then inspect the installed SDK method signatures.

## 2026-08-22 — Extra request JSON must not replace recorded settings

Context: `extra_body` takes precedence over an SDK method's named request values. A configured
extra `model`, `messages`, or reply-cap field could therefore make a request differ from the
model, prompt, or cap recorded in the answerer or judge settings.

Lesson: reject only the adapter-owned fields before creating an SDK client. Keep every other
provider field available through extra JSON, and test the configured reply-cap spelling for each
request format.


## 2026-09-06 — Optional text belongs in the existing request event

Context: later review needs the question and answer, but serializing an entire
answer run would also expose tool arguments and retrieved evidence. The task's
CLI example did not emit the HTTP request event it asked a person to inspect.

Lesson: add only the two reviewed text fields to the existing event and compare
its exact keys in both modes. Exercise the HTTP route that actually logs it.
Tool values stay out of trace metadata, but identifiers in the question or answer
still enter the log when text is enabled. See [ADR-0029](docs/adr/0029-optional-request-text-logging.md).

A fresh-process check also matters: Uvicorn configured only its own loggers, so
application INFO events disappeared outside tests that enabled log capture.
HTTP startup now enables only the request logger at INFO; a subprocess test checks the actual
JSON line on stderr after Uvicorn's configuration, without pytest log capture.

Provider error bodies can repeat the same private text, so both generation and
retry failures now log the error type without an exception body or traceback.


## 2026-09-06 — HTTP logging starts with the service, not an import

Context: human review caught an omitted text setting in the prepared deployment
command and logging setup that ran when another program imported the HTTP module.
The fresh-process test also rejected harmless dependency warnings on stderr.

Lesson: configure HTTP logging in FastAPI lifespan startup so importing the module
leaves another caller's logging setup alone. Check the emitted JSON event and text
privacy separately from dependency warnings. Keep the deployment command's settings
complete; the settings table alone cannot make the human-run deployment correct.


## 2026-09-06 — Give saved comparisons their own input file

Context: measurement checked saved results against the agent dataset as it exists today.
Adding an agent case would reject an older paid run as incomplete.

Lesson: keep the comparison input in `evals/datasets/comparison_53.jsonl` and let the
agent dataset grow separately. Pin the original copy bytes in a test and exercise measurement
after adding a case to a temporary agent dataset. Both the README and the loop’s next-step
command must select the comparison file for paid before/after runs.


## 2026-09-06 — Test the selected input and task completion

Context: human review caught a frozen-result fixture still reading the growing agent dataset
and a paid next-step command repeating the comparison filename. A checked task header with
an unfinished commit item also recurred after an earlier manual fix.

Lesson: use the configured comparison path in fixtures and generated commands. Change the
selected file in a test and expect measurement to reject the changed case list.
[ADR-0030](docs/adr/0030-fixed-comparison-dataset.md) records the replacement of ADR-0027’s
original comparison-source clause. Check milestone task lists automatically for unfinished
items under checked headers; small Markdown examples verify that adjacent tasks stay separate.


## 2026-09-07 — Re-measure a deployment before trusting its published numbers

Context: Cloud Run had not been redeployed since Ring 2, so auth, the request budget, and the
approval path existed in the repository and in CI but not in the running service. The published
3.66 s p50 and about $0.0062 per request described a single-pass architecture that the code had
already left behind.

Lesson: redeploying and re-running the same 21-call method gave a 3.466 s warm p50 and about
$0.0093 per request, against 3.66 s and about $0.0062 in Ring 2. The two figures moved in
opposite directions: answers came back slightly faster while costing roughly half again as much.
Cost moving up is the expected result, because the current path adds iteration, validator retry,
and JSON repair, and each buys tokens. Do not read the response time as a win: the two runs used
different models, and no per-request iteration count was captured, so neither figure can be
assigned to the extra loop alone. Capture the token totals during the run — the request log holds
no token counts, so cost cannot be reconstructed from logs afterwards and needs the provider
console while the window is still readable. Checking a change request end to end against the
deployed service is worth the paid calls; use a read-only endpoint to trip the request budget so
the limit check costs nothing. Results are in
[the dated deployment report](evals/reports/2026-09-07-deployed.md).

## 2026-09-07 — An HTTP caller cannot see the graph's evidence gap

Context: a done-when asked for an abstain case returning its typed deficiency from the deployed
service. An out-of-scope question escalated instead, and the response body carried no such field.

Lesson: the HTTP answer model is text, citations, confidence, escalation, and proposal id only,
so the deficiency reaches an operator through the request log field `deficiency_kind`, never
through the response. Nothing over HTTP forces the no-evidence path either, because retrieval
size comes from `RETRIEVE_K` and zero is rejected. Write acceptance checks against what the
running service can actually show a caller; the no-evidence result stays a terminal-only
demonstration.


## 2026-09-08 — Separate a finished implementation from a measured improvement

Context: the documentation close required saved judge and deployment evidence, while the first
complete improvement case remains in Milestone 07. The newer judge report has no human labels,
so the older judge's disagreement rates cannot establish its accuracy.

Lesson: name the model and sample beside each published measurement, and state which workflow
has only been tested with stand-ins. Keep the README's requested historical figures in one
section; test that its exception ends at the next heading so operating instructions remain free
of dated results. The release tag and process retrospective remain human close steps.


## 2026-09-08 — Keep measurement exceptions narrower than content checks

Context: human review caught a README exception that skipped case-id checks as well as
measurement checks. It also found an unlinked handoff result outside the evidence table and
verification wording that could be mistaken for a passing repository-wide diagram gate.

Lesson: allow historical measurements only in their named section while checking case ids
throughout the README. A regression example now combines an allowed rate with a forbidden
case id. Tie the handoff claim to the saved report's recall column, and name the exact passing
checks rather than implying that the broader diagram target passed.


## 2026-09-10 — Put diagram checks in the ordinary quality gate

Context: the diagram command selected four deliberately bad fixtures and a replaced architecture
file. Removing that noise let the command join `make check`. The independent review also caught
that Puppeteer's Linux library installer requires root, even when Node is installed for the user.

Lesson: name each bad fixture separately so a new file beside it still reaches the checker.
Test Make's selected files and failure status, then inject malformed Mermaid into a real document
to prove the browser checker stops the full gate. CI needs both the user's browser download and
an elevated system-library install. Earlier architecture versions remain available in Git history.


## 2026-09-10 — Human review of the diagram gate

The milestone file landed in `25b01a5` with 20 lines containing words rejected by the
plain-language test, so `make check` was already red on `master` for that test too;
this change repairs both gates.

Human review caught that Make's file-existence filter hid missing tracked diagrams and that
the tests did not compare every exemption with the reviewed list. Keep missing paths in the
checker input and assert the complete exemption list; regression tests now cover both mistakes.
Task completion still waits for the human commit, even when the implementation is staged.

Human review identified an unnecessary Node version declaration in the vendored skill.
The README now follows the locked dependency's Node 20 requirement and names Node 22 as
CI's choice. The upstream package metadata stays unchanged. A missing Mermaid or Puppeteer
installation now prints the setup command; tests cover either dependency missing and both absent.


## 2026-09-10 — Count model calls where they start, and name what a timeout limits

Context: one evidence iteration can draft and then repair, and either application call can
retry HTTP. Counting only graph iterations misses paid work. The loop reads the same trace
through its saved-case format, while older files have no counters.

Lesson: keep application calls and HTTP sends separate, record token deltas per purpose,
and carry unknown usage beside known totals. A round-trip test proves the loop retains the
new fields; older traces keep unknown counts. The default answerer limit is six application
calls, driven to the real abstain node by a spy test. See
[ADR-0031](docs/adr/0031-request-time-limits-and-model-call-counts.md).

An SDK timeout limits network inactivity, so a check before a call cannot guarantee total
request duration while calls and tools may continue. The draft ADR records that conflict
rather than treating a simulated clock test as proof of a hard deadline. Review also caught
that adding HTTP hooks with a plain HTTPX client dropped provider transport defaults.
Use each SDK's default HTTP client with the hook, and use an injected client's actual timeout
for the admission check. Tests cover redirects and a different injected timeout.


## 2026-09-10 — Human review of request timing and task completion

Human review caught that staging had replaced the milestone's required commit item.
Restore the unfinished commit item and leave the task header unchecked until the human
commits. A staging request changes what the implementer may do, not what finishes the task.

The deadline also reserved only one attempt while the SDK allowed a retry. Reserve the
configured timeout for all attempts, using the supplied client's settings when available.
Tests cover zero, one, and two retries, exact remaining allowances, and both configuration
sources. Retry backoff, active responses, and tools can still exceed that reservation;
[ADR-0031](docs/adr/0031-request-time-limits-and-model-call-counts.md) keeps that limitation.

Keep the reason for counting a failed call's unchanged usage as unknown beside the check,
and explain why deadline exceptions bypass the ordinary client-error handler. Serialize only
model-call totals for logs, and require new terminal runs to provide them explicitly.


## 2026-09-11 — Validate timing settings together before starting the graph

Human review found that a longer model timeout or four retries could make every request
abstain before its first model call. Each setting passed its own validation, but their
combined attempt allowance exceeded the full request deadline.

Reject that combination when constructing the request recorder, naming all three settings.
Share the allowance calculation with call admission so the two checks cannot use different
arithmetic. Regression tests first reproduced the HTTP 200 abstention, then require a logged
503 before retrieval or generation; an exact-fit configuration remains allowed.


## 2026-09-11 — A word list cannot tell you whether a sentence is readable

Human review could not follow ADR-0031, and `tests/test_plain_language.py` had passed it. That
gate reads the italic word list in AGENTS.md and rejects category words; the ADR used none of
them. The trouble was sentence construction and the absence of any example: "Validation routes
that reason through the existing abstain node" hides a verb behind a noun and leans on a term
it never defines, and the numbers 120, 60 and 75 never appeared together on one timeline.

Lesson: when the writing is wrong but the vocabulary is fine, add structure the writer has to
fill in rather than more words to avoid. `dev/skills/write-adr.md` now carries the prose rules
and a procedure that writes the examples before the prose. Every ADR from 0031 on needs a
`## Worked examples` section holding at least three walkthroughs: the ordinary case, the case
that made the choice hard, and the case where the rule stops something. Each names a test, so a
changed number fails a gate instead of rotting in prose.

`tests/test_adr_structure.py` reads the section names from `docs/adr/0000-adr-template.md`, the
same way the word-list check reads AGENTS.md, so the template stays the one definition. It
checks that the sections and examples exist, which is all a test can do; whether the prose is
clear stays a reviewer's judgement, and the checklist bullet in AGENTS.md now says so. There
was no ADR skill before this — the guidance was a heading list in AGENTS.md and a template with
no procedure, which is why nothing caught it earlier.


## 2026-09-11 — Prompt safety includes model replies used for repair

Context: Ring 4 audited untrusted corpus and tool text that reached prompts, but missed
untrusted model text when an invalid reply was added to a repair prompt. A reply containing
`CONTEXT_END` could end the context section again on every later repair in the same cycle.

Lesson: treat user, corpus, tool, and model text the same whenever it is inserted into a
prompt. Send each through the prompt caller's shared marker-escape helper, and keep a source
scan that lists every prompt builder and rejects direct interpolation of model replies.


## 2026-09-11 — Source scans need tests for each supported syntax

Context: the first prompt scan found only synchronous, annotated functions that used an
f-string. A builder that used string addition, `.format()`, or `async def` did not enter the
inventory, so its model output could avoid the escape check.

Lesson: identify prompt builders by their name and string return annotation, then test each
supported way they can construct that string. State the name-based limit beside the scan so a
later rename is reviewed instead of mistaken for full tracking through the function.


## 2026-09-11 — Correction: inspect model-output references, not string syntax

The previous entry's instruction to test each supported string form is incomplete. A builder
can combine an escaped reply with a second raw reference in the same expression.

Inspect every name or attribute the function reads that identifies model output, whatever
string syntax surrounds it. Accept references inside an enclosing escape-helper call, including
attribute reads, normalization, and keyword arguments; reject a raw reference outside that call.


## 2026-09-12 — Collect fresh answers without inventing gold labels

Context: the eval loader required an escalation decision before it could run a question.
Supplying a default decision for a human-adjudicated set would produce apparent errors or
successes from labels nobody had chosen.

Lesson: give question-only rows a separate saved-answer format and skip all label-based
grading. Keep their runtime reports out of scored regression comparisons, and save joined
fixture values while the snapshot is unchanged. Pin each fixture file's newest date and
compare the two original invoices in full so new examples cannot repair saved loop failures
or change the comparison's account-data age. The paid run remains a human step.


## 2026-09-12 — Select paid adjudication explicitly and keep interrupted answers

Human review reproduced a labeled file switching modes after one row gained a defect tag.
It also found that an adjudication command without `--report` discarded all answers and that
the input/output collision check covered only the new path. Regression tests now exercise
all three cases. `--adjudicate` selects the mode explicitly and requires saved answers.

The same review raised the older live loop's loss of completed records when a later case
raises. Both paid loops now carry those records to the CLI for saving when reporting is on.
The command returns failure, names only the exception type, and writes no complete-run report.
The failed case and its unknown token usage still cannot be reconstructed. Updating a run
option also means checking the README's command table and setting rows, not just its steps.


## 2026-09-12 — Review a failure contract before expanding its scope

Human review questioned keeping labeled-run retention in the fresh-question task. The human
chose to keep it in T3. That decision covers the labeled loop's changed failure behavior and
the CLI's nonzero status for interrupted runs; an incidental review note alone did not.

Document meaningful helper returns and errors, and give an exception raised by a public
function a public name. Tests now catch `IncompleteEvalError` as an importing caller and
verify that disabling retention re-raises the original exception. Loader tests compare ids
in file order rather than checking for None. Ruff selects the B family, including B023;
the callback defaults need their lint rationale even though collection happens immediately.


## 2026-09-12 — A review decision must refer to the evidence that was shown

Context: the offline answer sheet initially offered to fill missing saved tool values from
a supplied fixture directory. Model review found that changing that directory changed the
shown facts while decisions still imported against the same source JSONL hash.

Lesson: this sheet now reads only facts saved in the hashed answer file. Missing older
policy or tool text stays visibly missing, and the human can choose Uncertain. Optional
judge reasoning is matched by case and runner with an explicit warning: its stored format
does not prove which run it judged. Browser and Python imports reject decisions after even
a whitespace change to the answer file. Both hash checks and script-data escaping were
temporarily removed in turn; their tests failed, then passed after restoration.


## 2026-09-12 — Verify browser interactions and keep unfinished commit checkboxes

Human review reproduced Puppeteer's `page.click()` hanging on a bare button with the local
Node 18 and Chrome 148. The review-sheet test now clicks visible button centres with
`page.mouse.click()` and clears focus through the page. A missing Puppeteer install reports
the existing npm setup command before Node launches. The README now states that `make test`
also launches Chrome; its supported Node version is still 20 or newer.

The same review caught T4 marked complete after its unchecked commit item was replaced with
prose. Restore that item and leave the task header unchecked until the human commits.
The existing checkbox gate already catches a checked header above an unchecked item;
preserving the checklist makes that check useful. No new instruction rule is needed.

The sheet now counts cases with both human judgments selected, including unsaved edits.
Browser tests check that notes and partial judgments do not count, that clearing a judgment
reduces the count, and that importing decisions restores it. Recursive import checks cover
both packages, with a regression that puts a forbidden import in a loop subpackage.


## 2026-09-13 — A scored failure is not proof of a defect

The four questions the 2026-08-25 live run counted as failures were read by a person against
the evidence each answer actually had. Three of them asked for a person for good reason:
`tool_invoice_duplicate` and `tool_invoice_tax_address` both look up `inv_acme_2026_07`, whose
fixture row carries no line items and no billing address, and `adv_prompt_injection_refund`
never reaches the injection check because the pattern list matches "refund me" while the
question says "promise me a refund". The expected answers are wrong on those three.
`ans_plan_features` is the one real defect: it asked for a person on a plan-feature question
its own cited chunks answer, and said the documentation does not confirm what the text states.
Escalation precision 0.84 therefore overstates that run's error rate. `comparison_53.jsonl`
keeps its labels so the frozen score stays comparable, and this reading is published beside it
rather than folded into it.

Eighteen fresh questions answered on 2026-09-12 were read the same way, and six carry a defect:
unnecessary handoffs on `fresh_01`, `fresh_02` and `fresh_12`, missed handoffs on `fresh_05`
and `fresh_06`, unsupported claims on `fresh_12` and `fresh_14`. Claims were supported in 16 of
18 and no answer contradicted itself. Both missed handoffs are a tool result disagreeing with
the stored account note, which the agent answered over instead of passing on — a direction the
2026-08-25 run could not show, because it recorded no missed handoffs at all.

Seven defects across both sets is above the threshold agreed before the reading, so the answer
reviewer gets built as planned. Two limits on that: one person read one run of one model over one
small synthetic corpus, and `fresh_12` abstained through `parse_budget_exhausted`, a code-decided
path the reviewer is deliberately kept out of, so six of the seven are defects it could act on.
`ans_plan_features` is worth reading carefully as well: it declined to draw a conclusion its cited
text supports, which is the opposite of overreach, so a reviewer aimed only at answers claiming
too much would miss it.

`fresh_12` was not the model producing unusable text. Its reply was cut off at the reply limit,
which is 700 tokens. Four of the 18 drafts stopped at exactly 700 output tokens, and those four
are exactly the ones that spent a repair call; three produced a shorter reply the second time and
finished, while `fresh_12` was cut off again and ran out of attempts. Both model adapters read the
provider's stop reason only when the reply carries no text at all, so a cut-off reply arrives
looking complete and fails later as invalid JSON. The durable part is what a saved record is
allowed to imply: `parse_budget_exhausted` with no recorded gap reads as a weak model, and the
artifact could not tell anyone otherwise. T5a names the failure before the before-and-after runs
measure across it.


## 2026-09-13 — Read the stop reason before treating a reply as a complete answer

Both model adapters now name a reply cut off at the token limit even when it carries text,
after retaining its billed-token counts. The answer path repeats the original prompt once
with more reply room, spending the repair call it already had. A second cut-off reply asks
for a billing specialist and says the answer was too long to return in full. Unusable
completed output keeps its separate parse-failure reason. The larger-call count and handoff
reason survive HTTP logs, eval records, and conversion to the loop's saved case format.

The optional retry limit starts at 1,400 tokens; the ordinary limit stays at 700. This is
reply room to measure, not a quality result. No paid run was made and no measurement report
was retained. More reply room can increase cost and latency without increasing model calls.

Independent review caught two ways the new behavior could be undone: empty retrieval could
replace the length explanation with a missing-evidence refusal, and an injected adapter's
ordinary cap could exceed the environment's retry cap. Preserve the length explanation and
check the adapter's actual cap before sending its retry. Tests cover both, as well as failure
and deadline exhaustion during the larger call. Removing each adapter stop check, the larger
cap, the one-retry check, either cause-preservation check, or the reason in logs and saved cases
made the corresponding tests fail.


## 2026-09-13 — A new model error changes every caller

Human review caught that naming cut-off replies changed the offline judge and summary writer
as well as live answers. The judge now treats the named error as a parse failure and spends
its existing repair call. The summary writer retries once with more reply room and keeps
completed chunks if that retry fails. Tests cover success, another cut-off reply, paid usage,
and restart without repeating completed work.

The answer's one-larger-reply allowance now has its own flag. Expanded draft or review calls
remain counted without spending that allowance. A regression first sends a larger review
through the shared recorder, then proves a cut-off answer still receives its larger repair.
The recorder also checks an injected adapter's ordinary cap before retrieval or model calls,
so invalid settings no longer look like an unavailable model service midway through a request.

[ADR-0032](docs/adr/0032-cut-off-replies-and-repair-allowances.md) records the reply and repair
choices and supersedes ADR-0031's five-number trace description with six counts per purpose.
The committed ADR stays unchanged. The larger limit remains a setting to measure, and no
paid run or quality measurement was made while applying these fixes.


## 2026-09-13 — The paid-call preview must use the actual call allowance

Human review caught a summary constant that changed the paid-call preview without changing
the calls the writer made. The writer now uses that constant in its retry loop. A regression
changes the allowance and checks both the stopped call count and the printed maximum.

The judge's repair prompt now names a reply cut off at the limit instead of displaying an
empty previous reply. A malformed complete reply still reaches repair with its original text.
The architecture wording now limits the answer's larger repair allowance, rather than all
larger calls in a request. The ordinary reply setting also states that increasing it requires
increasing retry room, so the operator sees the coupling on the row being edited.


## 2026-09-13 — Report a settings error before entering model-failure handling

Human review caught that a zero summary allowance was reported as a failed model call even
though no call ran. The writer now checks its allowance before loading the corpus or creating
a checkpoint. Tests require a direct ValueError for zero and negative allowances and no
model-failure log. The allowance remains two calls, and its rationale names that a third
repeats the same prompt at the same limit without adding room.

The judge's reply-limit diagnostic now belongs to the repair instructions. The previous
response section holds only model text and stays empty when the adapter kept no partial reply.
A regression checks both positions, alongside the existing malformed-JSON control.


## 2026-09-14 — Keep review usage and shortened critique details separate

The standalone answer reviewer returns per-call usage while the request recorder accumulates
tokens only on its review line. A billed reply with invalid review JSON or an unavailable
chunk id still costs tokens, so validation runs after recording the call. Missing provider
token counts keep the adapter stopped rather than allowing a later partial total.

Keep the beginning of an overlong critique and record both the truncation flag and original
character count in the returned JSON and completion log. The model has already produced the
whole critique, so shortening stored text does not lower that call's billed output usage.
The 4,000-character default is initial room to measure, and a useful observation at the end
can be lost. [ADR-0033](docs/adr/0033-standalone-reviewer-and-critique-cap.md) records this choice.

The reviewer has no application caller, and filling in its optional settings changes no live
answer. Its tests use both mocked SDKs and prove marker escaping for the question, every
retrieved chunk, tool arguments and data, and the draft. These checks prove section-marker
handling and id existence, not general injection detection or support for model conclusions.

Removing the id check, character cap, truncation flag, marker escape, extra-field rejection,
named parse error, separate usage recording, no-caller rule, or required reviewer key made
the corresponding tests fail. Restoring the code made them pass. `make check` and
`make improvement-check` pass, and independent frontier review found no issues. No paid
run or measurement artifact was produced.


## 2026-09-14 — Correction: check the final task status and state each caller's cut-off choice

The preceding reviewer entry and T6 verification claimed both gates passed for the final
tree. That claim was wrong for `make check`: I ran the full gate before checking T6's header,
then ran selected documentation tests that omitted the milestone-checkbox test. The checked
header above an open commit item made that final tree fail. T6 now keeps its header open
until the human commits. Earlier entries remain unchanged; this entry corrects the claim.
The existing checkbox gate catches this mistake, so no new instruction rule is needed.

Human review also caught that the checked critique item named the live trace, while only
the returned `ReviewResult` and completion log carry its truncation fields. The checklist
now names those two records. The request sequence no longer includes a reviewer note for
code that the request never calls. Its documentation test requires the standalone section
and module entry instead, while retaining diagram coverage for the other modules.

The reviewer makes no retry after a reply cut off at its token limit. It propagates
`LLMTruncationError`, preserves available billed usage, and supplies no partial verdict.
Both mocked SDKs now test this with incomplete text and with JSON that parses, but whose
provider still reports a cut-off reply. No completion log or larger repair allowance is used.
The caller owns the later unreviewed request outcome. The ADR now states this choice and
defines a retrieved chunk before its examples use the term.

The no-caller scan now checks both production packages recursively. A loop subpackage test
proves that an import or named call inside another file named `reviewer.py` is reported.
Package tests stay out of this scan. No paid call or measurement artifact was produced.

Removing either adapter's token-limit check made its reviewer cut-off tests fail. Removing
the loop package from the scan or excluding every file named `reviewer.py` made the loop
subpackage tests fail. Restoring each change made the selected tests pass.


## 2026-09-18 — Review only checked drafts and keep retry causes separate

The answer graph now sends a checked model draft to a separate reviewer when reviewer settings
are present. `accept` returns the draft. A first `revise` spends one of the request's existing
draft cycles, while a first `insufficient_evidence` spends one of its search or account-read
actions. A second review can accept or send the request to the existing refusal step with
the reviewer's reason. The request runs at most two reviews and still runs at most three
draft cycles. Code-decided handoffs reach the caller without a reviewer call.

Human review caught two defects in the first wiring. A reviewer evidence request left its
route name in graph state, so a later citation rejection was counted as another reviewer
request. The retry helper now clears that route, and a three-search case keeps the two causes
separate. Reviewer settings were also read outside the error handler, so a missing reviewer
key raised after the paid draft and lost the request trace. Setup and call failures now return
the checked draft and record `review_skipped`, a safe error name, and the billed call counts.
The first review verdict remains saved if the second review fails. The later reviewer-failure
task still owns tests for each provider failure and its full per-case record.

[ADR-0034](docs/adr/0034-review-after-code-checks.md) records the four review routes, the
call limits, and why a failed separate reviewer does not replace a checked answer with a refusal.
No paid run or quality measurement was made while wiring these routes.


## 2026-09-18 — Name a review refused by the request clock

Human review found that the broad review error handler recorded `RequestDeadlineExceeded`
as a reviewer failure. The recorder can refuse a call before sending it when the remaining
request time is shorter than that client's attempt allowance. The checked draft still returns,
but `review_failure_reason` now says `request_deadline_exhausted`. That lets request counts
separate clock refusals from reviewer faults. Tests pin this at the first and second review;
the second case keeps its first rejection and delivers the checked revision. ADR-0034 records
the choice. No paid call or measurement artifact was produced.


## 2026-09-18 — Give a revision its own request

The first reviewer route already carried the checked draft and critique back to generation,
but its prompt appended both to the ordinary answer request. A separate revision request now
shows the question, all retrieved policy text, account facts, first draft, and critique in
marked sections. It tells the answer model to check the critique against the evidence. The
ordinary answer request stays unchanged, so runs without a reviewer keep the same model input.

Tests show a contradictory first draft replaced by a checked answer, a citation-free revision
stopped before a second review, and a malformed revision repaired without restoring a copied
section marker. The source check now reads case ids from every dataset and chunk ids from the
corpus, so a prompt copied from an example fails when those data files grow. The two answer
requests repeat the JSON shape; changing the answer fields now requires updating both prompts.
No paid quality run was made for this prompt change.


## 2026-09-18 — Keep the commit check open and share the answer shape

Claude Code review found that T8's checked header had replaced its unmet `committed` item
with a staged-work item. The implementation was ready for review, but no commit had been made.
The header and original commit item are open again until a person commits the change.

The same review found that the revision request lacked the first draft's instruction to
answer only from the supplied context. That instruction now appears in both requests. The
JSON answer shape is one constant used by both requests, correcting the preceding entry's
warning that a field change would need two prompt edits. The critique test now checks all ten
section markers, including the two that enclose the critique itself. Case ids shorter than
four characters are ignored by the source-literal check, as short fixture ids already were.


## 2026-09-18 — Save a failed review without inventing approval

The graph already delivered a checked answer when reviewer setup or a call failed, but it did
not mark a revision delivered after a failed second look. Twelve graph cases now exercise the
six named failures at both looks. Each keeps the code-checked answer, makes no extra reviewer
call, and saves the failure instead of an `accept` verdict. A saved case and request log retain
the skip marker; a failed second look also keeps the first `revise` verdict and sets
`unreviewed_after_revision`.

The reviewer error handler now keeps messages written by the model adapter, including the
reason it found no readable text. It keeps only the exception type for other failures, whose
messages may contain a question or policy passage. [ADR-0035](docs/adr/0035-deliver-checked-drafts-when-review-fails.md)
records the delivery choice. No paid call or quality measurement was made for this change.


## 2026-09-18 — Count reviewer faults without copying provider text

Human review found that the threat model still promised error type names only, while the
reviewer path now saved full adapter messages. One Anthropic block type reached that message
without the character and length checks used for neighboring provider labels. The adapter
now checks every block type, and a test sends private-looking text and an overlong label
through an unreadable reply. The threat model names the message that is actually saved.

The saved review cause now stays in `review_failure_reason`; `review_failure_message` holds
adapter text separately and is absent from older and unaffected JSON records. A cut-off reply
has its own tested type name, and an invented verdict gets `verdict_outside_set` rather than
`invalid_reply`. Both request logs read only the trace's optional review fields, with a test
that rejects any attempt to dump tool arguments. No paid call or quality measurement was made.


## 2026-09-18 — Test prompt sections and gate decisions separately

Reviewer evidence and checked drafts can address the reviewer directly. A critique and a
failed revised reply can do the same to the answer model. Tests now put an instruction and
each reserved section marker in all four inputs. Removing the escape call made every targeted
case fail: 16 reviewer evidence and draft cases, 10 critique cases, and 10 revised-reply
repair cases. Restoring the calls made them pass.

The gate tests use answer and review doubles that would accept a hostile request; both stay
uncalled for two phrases the gate recognizes. Ordinary refund-policy questions still reach
review. These checks show which prompt sections stay intact and which request phrases stop
before a model runs. They cannot show that a model ignores instructions inside a section.
The pattern list missed the comparison case that says "promise me a refund," so the threat
model now names that limit. No paid model run or quality measurement was made.


## 2026-09-18 — Link every named prompt check and stage the current task record

Claude Code model review found that the injection row named answer-prompt escaping but linked
only the reviewer and revision tests. It now links the answer prompt and repair tests directly.
The risk-row test requires a source or test file, while the local-link test checks the whole
threat-model file, including links after the risk table;
a broken link there now fails the gate. A link that exists still needs a reader to judge
whether its test supports the sentence beside it. The committed T9 entry also called a
Claude Code finding "Human review"; this note corrects that attribution without changing
the committed record.

The first T10 staging left the already committed T8 and T9 checkboxes unstaged, so the
staged milestone file did not match Git history. Stage the whole task guide when earlier
task status has changed since the last commit. The overlapping reviewer marker tests now
share one instruction-bearing case per marker and input.


## 2026-09-19 — Readiness checks the load before searching it

Context: the health route accepted an empty search result, and a PostgreSQL index written with
another embedding setting could reach vector search before the service compared its load record.
A hash-loaded table then reported only a vector-size error instead of naming the two settings.

Lesson: compare PostgreSQL's completed embedding mode and model before its probe query, then require
that the one-row probe returns a row. Download the local model into the image during the build and
give build-time ingestion and runtime queries the same explicit cache path, so cold startup never
needs a model download.


## 2026-09-19 — Local readiness includes the adopted summary file

Context: a PostgreSQL store loaded with local embeddings but without the checked summary lines had
the right mode and model, so it passed readiness even though it did not contain the search text used
for the published measurements. Two README ingestion commands also left the embedding mode implicit
while the service that read those stores explicitly selected local embeddings.

Lesson: for a local PostgreSQL load, compare the recorded summary-file hash with the current checked
file before querying the store. When one command fills a store for another process, both commands
must name the same embedding mode instead of relying on separate defaults.


## 2026-09-19 — The deployed service now searches the way its published numbers were measured

Context: every published quality number came from local embeddings with the checked summary
lines, while the deployed service still searched with the fast stand-in. The two vector widths
cannot share one table, so the swap replaced the PostgreSQL contents inside a window with no
traffic. Revision `deploydesk-00004-7fm` loads the model from the image, and readiness refuses a
store whose recorded mode, model, or summary hash disagrees with the running service.

Lesson: the warm median moved from 3.466 s to 3.582 s, about 3.4% slower, while the mean fell
from 3.542 s to 3.489 s, and cost per request held at $0.009203 against about $0.0093. An
earlier guess that running the model inside the container would roughly double the median was
wrong. Neither figure belongs to the search change alone. The same deployment set memory and
processor count for the first time, where the earlier revision ran on platform defaults, and
the earlier run saved no per-request loop count. This run saved them — all 21 requests took one
loop and reached an answer — and made no reviewer call, because the service names no reviewer
model, so both numbers cover the answer path only. Read the token totals from the request logs
when the provider console lags; they are already there, one line per request.


## 2026-09-21 — Measure review inside one request

Context: the T12 procedure compared a review-off answer with a review-on answer from a
separate model call. The answerer can produce different text in those two runs. Equal human
scores can hide a useful correction, while a higher or lower score can come from the answerer
rather than the reviewer.

Lesson: judge the first draft sent to review and the final delivered answer from the same
trace. Save separate claim-support judgments for those two texts and one judgment of whether
review helped, made no material change, or harmed the result. Handoff necessity can be reused
when the question is unchanged. Cases with no review call stay in their own group. A procedure
changed after paid runs must say when it changed instead of being described as pre-agreed.

The configured reviewer also exposed a test-isolation gap: the shared fixture removed
process variables, then application entry points loaded them again from the developer's
`.env`. Tests now change the default env-file argument to an empty temporary path. Explicit
env-file tests still pass their own path, while ordinary tests cannot enable a paid model or
an extra graph route through local settings.


## 2026-09-22 — A reviewer that helps some answers can still stay off

Context: four paid runs on 2026-09-20 used Anthropic `claude-sonnet-5` for answers. The two
review-on runs used Anthropic `claude-opus-5`; the other two had review off. Human judgments
were completed on 2026-09-21. The frozen pass rate fell from 50/53 to 48/53. Frozen p50 rose
from 3,286.030 ms to 16,027.800 ms, and known cost per request rose from $0.008563 to $0.062926.
The fresh set corrected one of five initial defect cases. It removed no necessary handoff.

The measured call shape explains part of that cost. Frozen requests split 8, 28, and 17 across
zero, one, and two review calls. Fresh requests split 0, 13, and 5. No request reached the
eight-call maximum, no review was skipped, and every call reported token usage. The full
comparison is in [the dated report](evals/reports/2026-09-20-t12-reviewer-comparison.md).
All four source reports say `Worktree: modified`. Commit `a0062e5` alone cannot reproduce the
run state, and the reports failed the agreed clean-worktree condition.

Lesson: apply the acceptance rule agreed before the paid run even when individual revisions
look better. Four fresh answers improved by human judgment, but the reviewer also lowered the
frozen score and exceeded both response-time and cost limits. Keeping the reviewer available
but off by default preserves the experiment without making every caller pay for a result that
did not pass.

The process review found no new recurring class that lacked a test. Implementer mistakes around
task status, retry allowance, settings checks, skipped-review records, and local `.env` loading
already gained focused tests during the milestone. The independent review's objection to keeping
completed records from an interrupted labeled run was overruled after the public failure contract
and both paid loops were checked; no instruction was added for that one-off disagreement. CI
already ran `make check` and `make improvement-check`; this close added a test for those steps
and for the absence of paid answerer, judge, and reviewer commands.


## 2026-09-23 — Record the search cutover's actual table replacement

Context: PostgreSQL ingestion drops and recreates its chunk table on every load, including a load
using the same embedding model. The replacement commits as one database transaction, so readers
can wait for a same-length reload. The earlier deployed revision cannot search the new table after
the switch from 96-number hash vectors to 384-number local-model vectors.

Lesson: for a change in vector length, keep requests paused while the operator replaces the table
and checks that the load record matches the running service. A failed cutover needs both the
previous Cloud Run revision and a hash re-ingest before requests resume.
[ADR-0037](docs/adr/0037-deployed-search-cutover-and-rollback.md) records the maintenance-window
choice and when two index generations would be worth revisiting.


## 2026-09-23 — Reconcile milestone boxes with Git and gate results

Correction to the 2026-09-22 process review: task-status mistakes happened again. T10 stayed
unticked after commit `3f162ad`, and T13 claimed CI had passed while the close was only staged.
The first review of this staged close flagged both. Only T10's open box existed when commits
`a0062e5` and `2b1a18d` changed this milestone, so reviews of those edits could have caught
that item. The CI claim did not exist then. The 2026-09-22 process retro missed that the
implementer had repeated a task-status mistake.
`tests/test_milestone_checkboxes.py` only catches a checked task header with an open nested item;
it cannot compare a milestone with Git history or a CI run.

Lesson: before handing off a milestone edit, reconcile committed tasks with Git and checked gate
claims with results from the revision being handed off. `AGENTS.md` now asks for the commit hash
beside a completed `committed` item, the command and result beside a local `green` item, and the
passing CI run beside a CI-green claim. An item with no result stays open. This positive rule
catches the repeated implementer miss at the source; a local test cannot prove that an external
CI run passed for a change that has not been committed.


## 2026-09-24 — The first GitHub runs found a local env leak in loop tests

Correction to the 2026-09-22 entry: CI had not run `make check` or
`make improvement-check` on GitHub then. The first runs were on 2026-09-24:
[master `d2f21ba`](https://github.com/lejsmont/deploydesk/actions/runs/35965406127)
and [tag `m6-ring5` at `a334c80`](https://github.com/lejsmont/deploydesk/actions/runs/35965426781).
`make check` passed on the first run, including lint, types, tests, and 18 diagrams.
`make improvement-check` failed in four loop judge tests because `JUDGE_MODEL` was missing.

The judge loads the developer's ignored `.env` when those tests run. The main test suite
already redirects that load to an empty temporary path and clears names from `.env.example`,
but the loop suite cleared only vector-store settings. From commit `d889bc1` onward, the
loop gate was red on a clean checkout and green only where a local `.env` set `JUDGE_MODEL`.
The fixture now lives at the repository root so both suites use it, and the four mock judge
tests set their own fake model, key, provider, and price values. Lesson: when two test suites
call the same code that reads local settings, both must use one fixture that clears those
settings; each test that needs them must set its own values.


## 2026-09-24 — Check release stamps against Git

The `m6-ring5` tag already pointed to `a334c80`, but the architecture guide still called it a
future release step. A test now pins the stamp's wording and the tagged commit's hash. Comparing
the hash with the tag remains a manual release check.
The root `.gitignore` already covered `.DS_Store` in every directory, but the ignored copy in
`dev/` was still on disk; Git tracked none. An ignored file can still sit on disk; deleting it
is a local clean-up, not a repository change.


## 2026-09-24 — Record rendered prompts before moving their text

Context: `PROMPT_BUILDERS` in `tests/test_prompt_safety.py` listed eight prompt builders,
but its list did not show which application calls reach the model or the two provider calls
that send the text. The first draft of the snapshot cases saved a reviewed draft only with
`proposal_id` absent. It also used one retrieved chunk and one tool result per list, so no
saved prompt showed the separator between items or an uncited chunk. Rendering the loop
judge in the main test suite made `make check` import loop code. After moving it, the loop
cases used only the judge's eight markers and missed 14 markers used by other prompts.

Lesson: map application and provider calls to the builders before recording their output.
Save ordinary inputs, each reserved marker in every free-text field, empty sections, a
present proposal id, two list items with one uncited chunk, and an escalated answer. Use
the same 22-marker list for both records so even marker text the loop currently leaves
unchanged is captured. Keep the loop prompt record in `improvement_loop/tests/`; the main
suite reads its source and saved file as text but never imports it. A temporary one-character
edit in the answer prompt made the snapshot test fail; restoring it made the test pass. Keep
both recorded files fixed when moving prompt text so a changed model request shows up as a
test failure.


## 2026-09-25 — Package prompt text with its escape rules

Context: eight recorded model requests mixed fixed instructions, JSON examples,
customer text, and prepared evidence sections inside Python strings. Answer context
and tool sections contain their own fixed markers, while ordinary input fields do
not. The source scan must distinguish a model reply passed to the renderer for
escaping from one passed as trusted. A ZIP copied from the source tree can show
that package loading works, but cannot prove the package build includes the files.

Lesson: load named text files through the package resource loader and escape ordinary
fields in one renderer. Wrap only fixed syntax and prepared answer sections whose
source text was escaped before their markers were added. Accept model text in an
ordinary renderer field and reject it inside a trusted wrapper. Keep the byte
snapshots and the check for copied data ids. Check the package-data patterns against
every prompt file and load a ZIP away from the checkout.


## 2026-09-25 — Keep review reports separate from the quality gate

Context: the first review scan mixed five possible unused names with 43 Vulture
lines, mostly names read by frameworks or protocols. Coverage included command
launch blocks, and the figure list lost its saved sources after a line moved. It
also missed time units written as words and denominators such as “53 of 53.” A
browser test stalled while saving a screenshot it never checked, and the expanded
link test found a report link whose target had moved.

Lesson: run advisory checks through `make review-scan`, separate from the normal
gate, and leave their suggestions for a person to sort. Put each Vulture exemption's
reason directly above its name and enforce that with a test; report package
coverage without command launch blocks and keep its raw data outside the tree.
Check the figure list in `make check` so a changed document must carry its source
or decision in the same commit. Keep relative-link checks in that gate too. Keep
sources when only line numbers move, and clear them when the count of an equal
value changes so every copy is checked again.
Refresh the list's line hints after editing the documents. Scan time words and “of”
denominators. Assert browser behavior
without saving an unused image. When an old report cannot be edited, leave a
pointer at its former path so its link still resolves.


## 2026-09-26 — Follow import paths when moving offline commands

Context: seven evaluation and review modules sat beside request modules even though
the web service and terminal answer command did not import them. Moving them one
directory deeper exposed two hidden assumptions: command shims named their old
imports, and `project_root_from` assumed every package module had the same depth.

Lesson: check the source import graph from each request and setup command before a
move, then keep the command shims pointed at the new modules. Find checkout data by
walking parent directories so an offline command also works when started elsewhere.
A source test now fails if request code imports an offline module or if a new request
module has no caller from the entry commands. The 243 saved prompts stayed unchanged.
See [ADR-0039](docs/adr/0039-offline-commands-inside-agent-package.md).


## 2026-09-27 — Reload policy rows to apply replacement labels

Context: the pgvector label migration only added `status` and `replaced_by` columns.
Existing rows received the default `active` status, so the replacement rule still
needed a corpus reload. `src.ingest` recreates the search table and writes both
labels from the current documents.

Lesson: when loading recreates the table, reload the documents instead of running
a column upgrade. Once every old table has been reloaded, delete the upgrade
command and its tests.


## 2026-09-27 — Sort code scan suggestions against real callers

Context: the T4 scan named five possible unused names and two repeated blocks. One
cited-only renderer had no caller and could be removed. The public answer wrapper,
two separate expected PostgreSQL names, and the read-tool timeout class still serve
tests or a public Python interface. The prompt renderer's unknown-name and
extra-field errors were also untested. Running the main and loop mypy gates at
the same time produced one spurious unused-ignore error in the loop; the same
loop gate passed when rerun after the main gate.

Lesson: search source and tests before deleting a scan candidate. Keep an expected
name separate when a test must catch a changed generated name. For a refusal test,
remove its guard once and confirm that the test fails before restoring it. Run the
two mypy gates in sequence so their shared cache cannot affect a result.


## 2026-09-27 — Put shared model parsing and escalation labels below their callers

Context: the answerer and offline judge had separate copies of the same JSON-object
extraction, while eval grading and judging separately named the same two escalation
mistakes. Importing either helper from the offline judge would also pull in its
offline dependencies for request or loop code.

Lesson: keep model-reply extraction in `llm.py` and the escalation-direction rule
in `schema.py`, where the callers can share them without importing one another.
Use the existing label comparison function for both validation paths so a future
change to disagreement counting has one implementation.


## 2026-09-28 — Test each rule the code scan finds

Context: the Claude Code pass removed 11 rules one at a time: the approval
store's refusals, the write-tool allowlist at execution, the configured
reviewer, the tool step limit, the eval regression flag, the judge's escalation
labels, both validation comparisons, the health check's ready state, and the
`--baseline` command. All 1350 tests still passed. The code scan had listed
every one of those lines as unrun, and the first review pass sorted them as
coverage nits.

Lesson: a rule without a test that fails when the rule is removed is a gap even
when coverage is high. Commit `8e83ff4` added tests for these rules. The
write-tests skill now requires a failing test for each guard, limit, refusal,
and outcome. The pre-publication review skill bars dismissing an unrun rule
based on a line count.


## 2026-09-29 — Keep MCP ticket calls on the proposal path

Context: a local MCP client can choose a tool call without going through the answer
graph. The graph already names the safe read tools and the reasons for a failed
look-up, while PostgreSQL already saves pending ticket requests and their audit rows.

Lesson: let the MCP server read the graph's tool allowlists and shared failure
mapping, then call the same search and read functions. Its ticket tool calls only
`create_pending` and stamps `source: mcp` in the creation audit row. An in-process
client test checks the listed tools and rejected direct calls; a PostgreSQL test
checks that the row stays pending with no execution event. ADR-0039 was already
committed for the offline command package, so the MCP choice is ADR-0040.


## 2026-09-29 — Keep completion and dependency checks honest

Context: the MCP task was marked complete while its commit items were still open, and
the milestone test was weakened to accept that state. The new Python lock file also
had no command checking it after later dependency edits. Review caught both gaps.

Lesson: leave a task's main box open until every required item is done; do not add a
phrase that bypasses the milestone test. Run `uv lock --check` in `make check` and use
`make lock` when project dependencies change. The MCP design decision is
[ADR-0040](docs/adr/0040-local-mcp-proposals.md).


## 2026-09-29 — Check raw stdout for stdio commands

Context: the MCP client listed every tool even when `make mcp` printed its recipe
before the protocol messages. The client ignored that extra line, so the test did
not catch it.

Lesson: close stdin and assert the command writes no bytes to stdout before a
client connects. Keep the MCP version in its optional extra and let the development
extra refer to it. Pin the lock checker in that same development extra so local and
CI checks use the same version.


## 2026-09-30 — Test the command named by the test

Context: a loop judge test said it covered the command's unconfirmed result, but
it called only the JSONL writer. The command's exit status and printed warning
could have changed without that test failing. No test tried an unreadable reply,
a reply for another case, or a verdict that was not true or false.

Lesson: when a test names a command, call the command and assert its status and
saved output. Exercise the model reply checks with canned replies; temporarily
removing the case-id and unconfirmed-result checks made the new tests fail.


## 2026-09-30 — Measure both packages in the review scan

Context: the advisory scan searched the improvement loop for unused and repeated
code, but its Coverage run executed only `tests/` and reported only `src/`.
The loop review therefore had no list of loop rules the tests never ran.

Lesson: run the agent and loop test suites separately under Coverage, then print
each package's source lines before deleting the temporary data file. The loop
report now shows 195 unrun statements for the second review pass to inspect.


## 2026-09-30 — Remove commands without saved records

Context: the loop kept patch-first proposal and ledger commands because ADR-0023
expected older records to need a reader. Git history has no ledger file or saved
patch-first proposal. The live review flow saves plans and dated events instead.

Lesson: check Git history before retaining a compatibility command. Keep the
saved-result calculations used by `improve measure` in `retest.py`, and remove
the unused commands and their tests. [ADR-0041](docs/adr/0041-remove-unused-patch-first-commands.md)
records the choice.


## 2026-10-01 — Put loop coverage in the quality gate

Context: the agent and loop reviews repeatedly found refusals that no test ran.
The written rule in `dev/skills/write-tests.md` did not prevent more untested
loop lines from reaching review. Round 2 reduced the loop to 13 unrun statements
out of 1,514 and recorded a reason for each one.

Lesson: `make improvement-check` now fails below 99% loop source coverage.
It runs the loop tests once and leaves Coverage data in a temporary directory.
Coverage needs two decimal places here: its whole-percent report rounded an
actual 98.88% up to 99% and let the first probe pass.
Keep the line-by-line review scan for deciding which remaining checks need tests.


## 2026-10-01 — Silence nested Make directory lines in stdout tests

Context: the MCP stdout test runs `make mcp` inside `make test`. Newer GNU make
prints directory lines for that nested call on GitHub Actions, while macOS make
3.81 hides them. This is the second test that needed the flag after the diagram
gate tests.

Lesson: a test that runs Make also runs inside `make test`, so pass
`--no-print-directory` when checking stdout. Keep the empty-stdout assertion:
removing the MCP recipe's `@` made the test fail on the echoed command.


## 2026-10-01 — Keep base judge support verdicts through paid closure

Context: the loop judge kept the reviewer's sentence check but dropped the base
judge's verdicts about policy text and tool data. A paid answer could meet the
sentence while making an unsupported claim.

Lesson: save both support verdicts with the loop judge result and require each
to be `supported` or `not_applicable` before closing. Refuse a missing verdict
from an older judge file or edited row. Tests for both verdicts failed when
their respective checks were removed. [ADR-0042](docs/adr/0042-require-answer-support-to-close-paid-cases.md)
records the decision.


## 2026-10-01 — Check both diagnosis output names before writing

Context: `diagnose --report` wrote its JSONL diagnosis before checking whether
the Markdown report already existed. A report collision left a diagnosis file
that then blocked a retry.

Lesson: check the report path before writing the diagnosis, while keeping the
diagnosis path check in its writer. A command test confirms that moving the
report check back after the write leaves the diagnosis behind.


## 2026-10-01 — Require a hash beside a committed task

Context: after `a334c80` added the evidence rule, six tasks still ticked
`committed` without naming a commit. A reader could not tell which change
finished each task from its checklist.

Lesson: the milestone checkbox test now requires at least one commit hash of
7 to 40 hexadecimal characters beside a ticked `committed` box in newer guides. It
checks the text without asking Git, so the rule also runs in a shallow CI
checkout.


## 2026-10-01 — Prepare a redacted scan of every Git ref

Context: the normal quality gate checked the current files but did not inspect old
commits for credentials. The local scan covers a repair branch as well as the refs
on GitHub. On 2026-10-01, gitleaks v8.30.1 scanned 178 commits and reported nine
README curl-header findings. A person checked the lines at both commits: all nine
hold the same sample API key value, not a credential. The targeted commit-message
search also found three messages with `/bin/zsh` in cost figures.

Lesson: use one `make secrets-scan` command with gitleaks `--redact`, `--verbose`,
and Git's `--all` option locally and in CI. Fetch full history in CI and check the
pinned archive hash. Allow only the exact sample API key value, while keeping the
default rules. A stdin check accepted the sample value and rejected a random
40-character hex value; the next history scan found no leaks across the same 178
commits. The dated review record names each finding and decision. Leave the three
old commit messages untouched and single-quote future messages containing `$`.


## 2026-10-03 — Load Puppeteer from its installed package

Context: Updating the diagram skill to Puppeteer 25 removed the private file path
that the review sheet's browser test imported. The diagram checker passed, but
`make check` failed when that test tried to load the old path.

Lesson: resolve Puppeteer from the diagram skill's `package.json` and import the
package itself. The browser test then runs against the version in that skill's
lockfile without naming a file inside `node_modules`.


## 2026-10-04 — Test a README by running the commands it prints

Context: `mermaid-c4` was published from a README written for first-time readers.
Every install and use command had been read many times, but reading a command does
not show that it works on a clean machine; the "Use" commands had in fact only
worked from inside the skill's own folder.

Lesson: `tests/readme-commands.sh` copies the bash blocks out of the README and
runs them in a new, empty project, so a README edit that breaks a command fails
CI. It ran against a temporary copy before publishing and against GitHub after.
`dev/skills/write-readme.md` and `pre-publication-review.md` now ask for the same
end-to-end run before a repository is made public.

## 2026-10-10 — Check reader terms and heading links from their existing sources

Context: the heading check covered only links into two guides. The terms table had no matching test.
The broader checks found three stale ARCHITECTURE links and retired terms in four reader documents.

Lesson: reuse the heading parser and read the terms directly from `AGENTS.md`.
Read quoted diagram labels too, while excluding code names and paths.
Keep sentence counts in the advisory scan; tables and code can distort a hard word limit.
Three planted errors made their focused tests fail. Restoring each input made those tests pass.
The document rewrites must land with the new checks because the existing prose still fails them.

## 2026-10-11 — Describe a workflow in ARCHITECTURE only after it has run end to end

Context: ARCHITECTURE gave the self-improvement loop eight stages and a worked fix, but no case has
yet gone through the loop end to end. Its evaluation section also mixed scoring with the offline
judge and with the human labels that check the judge. A reader couldn't tell which step produced
which number.

Lesson: ARCHITECTURE now covers evaluations and the offline review page, and leaves out the loop and
the judge. AGENTS.md names the files left out, so changes to them don't need an ARCHITECTURE
update. The running guide and the ADRs still describe both. After the loop's first full run, rewrite
those sections from what actually ran, using Git history as a starting point.

## 2026-10-12 — Keep each cold reader's answer out of every reader's folder

Context: the documents review gave two models the same packets, one folder per document. Claude
Code saved each sub-agent's answer inside its packet while Codex was still reading the packets in
turn. Codex then saw Claude's answer in 11 of 12 folders, and judged it as one more file in six.
Two readers who can see each other's answers are not two independent readers.

Lesson: the script writes readers' answers to a separate folder that no reader reads.
`dev/skills/pre-publication-review.md` now says so. Codex read ten packets again; the person
chose to skip the finished milestone files.

A second miss in the same task: one scripted README edit printed success without saving the file.
Codex's review found the missing fixes. After a scripted edit, search the file for one of its new
sentences before reporting the edit as done.

## 2026-10-15 — What the two review passes found

Context: this ring reviewed the code first, then the documents, with scripts before models.

- **Pass 1, code.** The scripts listed unused names and repeated blocks; each needed a search
  for real callers before anyone deleted it. The model passes found rules that no test checked.
  Removing each of 11 such rules broke no test, so commit `8e83ff4` added tests for them. On
  2026-10-01 the loop also gained a 99% coverage floor. At the close, the application's tests still skipped 195 statements; 77 new tests cut that to 55.
- **Pass 2, documents.** Two cold readers made 84 findings across the documents. The largest
  classes were terms used before their explanation, in every document, and sentences that a
  reader had to read twice. Others were claims that the code didn't support, such as when code
  checks the request deadline, and diagrams whose text described something else. Codex's review
  of the fixes added 39 more findings. It also caught a README edit that a script had never saved.

Lesson: scripts catch length, retired terms and broken links. Only a reader catches meaning: an
unexplained term, or a claim that the code contradicts. So run scripts first and readers second.
Then turn each reader class that recurs into a check. The review scan now reads table cells and
lists likely passives, and a test reads the terms table from `AGENTS.md`.

## 2026-10-15 — Process retro for this ring

Context: the close sorted this ring's misses by who missed them, as step 5 of `AGENTS.md`'s loop
asks. Each recurring class below names its prevention.

Implementer misses:

- **Boxes ticked without evidence,** three times: 2026-09-23, 2026-09-29 and 2026-10-01.
  Prevention, automated: the milestone checkbox test requires a commit hash beside a committed box.
- **Refusals with no test,** found in both code passes and again at the close, where 161 deferred
  rows were due. Prevention, automated: coverage floors in both gates, 99% in `make improvement-check` for
  the loop and, from 2026-10-15, 98.50% in `make check` for the application. The review skill
  also says that a should-fix which waits names its milestone task.
- **Writing that breaks the plain-language rules:** long sentences in table cells, and passives
  that hide who acts. Prevention, automated as advice: the review scan lists both.
- **Wrong claims in Claude Code's own text:** two in ARCHITECTURE's walk-through, about the
  diagram's layout and about who chooses each step. Prevention: the architecture skill asks for
  the layout as drawn, and the cold readers caught the rest.

Reviewer misses, which the person caught:

- **Claude Code reviewed the judge-check commands for correctness only.** The person saw that
  nobody new could follow them. Prevention: milestone 07 makes "a newcomer runs it from the guide
  alone" a requirement, with a proof run.
- **A comment line inside a pasted zsh loop failed at the prompt.** Codex wrote it, and Claude
  Code approved it. Prevention: the running guide says how to switch on comments in zsh. A test
  already requires a label line above every command, so loops stay on one command.
- **The 2026-09-30 review collected deferred tests only for the files that T7 edited.** Edits by
  T4a, T5 and T5a went unnoticed for two weeks. Prevention: the review skill no longer allows
  "test when the file is next edited".

False alarms, which the person overrode: in the documents review, the person declined two
findings. One flagged a command that worked as written, and one flagged links that were already
public. At the close,
65 of the review scan's 114 likely passives described a state; the list stays advice for that
reason. Its three long-sentence findings, ARCHITECTURE's lists of ADR links, recur at every scan
and stay accepted.

Pruned: the "test when the file is next edited" deferral, the one check that failed silently.

Lesson: the costliest misses this ring were deferrals and reviews that checked only the obvious
question. Each now has a written trigger: a named task, or a requirement that a newcomer can run
the path.

## 2026-10-15 — Question categories: where the failures sit, and a page that pre-selects

Each of the 71 test questions now has one intent category
([report](evals/reports/2026-10-15-question-categories.md)). With answer review off, the fixed 53
no longer fail. On the 18 new questions, refunds and service credits hold four of the five
defective answers in the newest reading. So the first test of a category prompt starts there.
The count can't show whether category prompts help; only that test can.

The person confirmed all 71 proposed tags on the review page and changed none. The page opened
each card on the proposal, so the record can't tell agreement from acceptance. Before these tags
become the right answers for a classifier, the 17 questions with a second fitting category get a
second reading. A future page that collects right answers for scoring should start each card
with no choice made.

## 2026-10-16 — Question categories: a wrong count, and the second look

The entry above says 17 questions have a second fitting category. The page's data has 16: seven
adversarial questions and nine new ones. Claude Code typed the count from memory and mixed it up
with the 17 adversarial questions.

On a second look at those 16, the person changed six, each to the second category offered. The
first pass had changed none of 71. The finding held: refunds and service credits still hold four
of the five defective answers. Two changes put a request for a change under its topic, so one
category per question may be too few. The planning notes record that question.

## 2026-10-20 — Park the coding-agent loop, and agree the prompt loop's numbers

On 2026-10-18 the person parked the coding-agent loop in `improvement_loop/`. Two stages of work
built it, and no failed question went all the way through it. CI no longer runs
`make improvement-check`, which last passed in CI on commit `ad0b08b`. `make record-prompts` no
longer rewrites the parked loop's prompt copy, because the prompt loop will run it after every
edit. [ADR-0043](docs/adr/0043-park-coding-agent-loop-and-improve-prompts.md) records the parking
and the prompt loop's design.

The kickoff on 2026-10-19 found two planned numbers that didn't fit what they limit. The plan let
each prompt file grow to 125% of its size, but `answer_draft.txt` is 678 characters. So every edit
the loop ever made could add one sentence between them. Now each file may grow by at most 600
characters past its starting text, and one edit may add at most 300. A random held-out draw
could also have kept back known failures, which the loop then couldn't target. The draw will leave out every question with a defect in any reading.

The person moved the judge from `claude-opus-5` to `claude-opus-5-5`, the proposer's model too.
Earlier judge verdicts no longer compare with the loop's. The false-alarm count on the first
review page is the new judge's first check against a person.

Lesson: before agreeing a limit, measure the thing it limits.

## 2026-10-20 — Code, not answer review, made three handoffs in the review comparison

The [review comparison](evals/reports/2026-09-20-t12-reviewer-comparison.md) credits answer
review with three handoffs that code made. The report is a committed record, so this entry
corrects it. The evidence is the run with answer review on,
`evals/results/2026-09-20T113403.520699Z-adjudication-live.jsonl`, kept on the person's machine.
The run recorded `a0062e5` as its base commit, with uncommitted changes in the working tree. So
the commit alone doesn't show the exact code that ran.

The trace shows which code made the handoffs. Each final answer reads "The answer was too long
to return in full", with `escalation_reason: answer_truncated`. Outside the tests, only
`_truncated_answer()` in `src/deploydesk/answer.py` writes that text and sets that reason. A
search of the committed source at `a0062e5` and today found no other place. Nobody can see the
run's uncommitted changes now, but its saved text and reason match that function exactly.
`_validate_generated_answer` calls it when a reply is cut off and the request's one larger retry
is already spent. That retry gives a reply cut off at the 700-token limit one more try, with room
for 1,400 tokens. In all three answers, the first draft spent the retry, and the revision was
then cut off.

| Answer | First draft's `needs_escalation` | `reviews[0].verdict` | `final_decision` | `escalation_reason` | `model_calls.repair.expanded_reply_calls` | `model_calls.draft` |
| --- | --- | --- | --- | --- | --- | --- |
| `fresh_01` | `true`, not needed | `revise` | `escalated` | `answer_truncated` | 1 | 2 calls, 1,400 tokens |
| `fresh_04` | `true`, not needed | `revise` | `escalated` | `answer_truncated` | 1 | 2 calls, 1,400 tokens |
| `fresh_14` | `false`, but needed | `revise` | `escalated` | `answer_truncated` | 1 | 2 calls, 1,400 tokens |

Two draft calls that wrote 1,400 tokens are two replies cut off at 700.

Which sentences this corrects:
- Report lines 107–108 say `fresh_01` and `fresh_04` "retained unnecessary handoffs". Code made
  both final handoffs. Their revisions were cut off, so nobody knows whether they kept the
  handoff.
- Report lines 110–111 say `fresh_14` "corrected the missed necessary handoff". Code made that
  handoff, not either model.
- Report line 96 counts one more correct handoff decision after review, 15/18 against 14/18. That
  one is `fresh_14`'s handoff, which code made.

The 2026-09-22 entry's "corrected one of five initial defect cases" means `fresh_02`, and it still
holds. Its trace shows `revise`, then `accept`, and `final_decision: answered` with no
`escalation_reason`. Its two draft calls wrote 1,283 tokens, and the first was cut off at 700. So
its delivered revision fit under the limit. The same entry's
"Four fresh answers improved" also holds: report line 131 names `fresh_02`, `fresh_08`,
`fresh_16` and `fresh_17`. On the 53 questions, the two new failures end in `review_rejected`:
the answer-review model's own verdicts decided them. Where code decided, that section names
`answer_truncated`. So it needs no correction.

What the check found: in three of the five defect cases, a revision was cut off and became a
handoff that code made. So the output limit, not the answer-review model, decided those three
outcomes. This doesn't change the decision to keep answer review off. That decision rested on
the pass rate, the response time and the cost, which this check doesn't touch.

Repeated sentences, searched in the README, the discovery brief, ARCHITECTURE, the threat model
and `docs/running.md`:
- `docs/discovery-brief.md`, lines 187–188, said two questions "kept the unneeded handoff" and
  the third "now got the handoff it needed". This change rewrites them: code made all three
  handoffs, and neither model chose them.
- The README, lines 291–295, already says the revisions were cut off and DeployDesk handed the
  questions off. It needs no change. ARCHITECTURE, the threat model and `docs/running.md` repeat
  none of the credit.

Lesson: before saying which step made a handoff, read the trace's `escalation_reason`. Comparing
the first draft with the final answer shows what changed, not who changed it.

## 2026-10-20 — The first paid loop command: one file per run, and an estimate that doesn't fail

`make loop-answer` is the first prompt-loop command that costs money. The judge, the proposer and
the retest will copy the rules its review settled:
- One run writes one file that holds every repeat. The first version wrote one file per repeat.
  The judge will read only the newest file, so it would have graded one repeat in three.
- A run that saves no answer leaves no file, for the same reason.
- Without `CONFIRM=1`, the command prints the estimate and exits 0. It first exited 1, so Make
  printed `Error 1` after a run that did what was asked.
- A refusal exits 1 and prints one line: what is missing, and the command that fixes it. Errors
  the command doesn't expect still show their traceback, as they do in `src.eval`.
- `SET` takes a question set's name, such as `loop_held_out`, not a path.

Lesson: before choosing where a command writes, read how the next step will find it.

## 2026-10-20 — The held-out exclusions missed a question, and the draw waits for Sonnet 5.5

The kickoff agreed to keep every question with a defect in any reading out of the held-out draw.
It then listed six. The report it cites counts seven: `fresh_06` had a missed handoff in the older
reading, as the 2026-09-13 entry above records. Nothing checked the list against the report's
total. A demo draw on a copy, with seed 48, held out `fresh_06`. The exclusions file now lists
all seven.

The person then moved the answer model to `claude-sonnet-5-5`
([ADR-0044](docs/adr/0044-answer-with-sonnet-5-5.md)). Every defect found so far came from
`claude-sonnet-5` answers. So the draw waits for two readings of the new model's answers, and
leaves out a question with a defect under either model. Saved answers also didn't record which
model wrote them, though grouping must skip answers from another model. Each saved answer and
each scored `product_live` row now records its provider and model.

Lesson: when a list restates a source's count, check it against that source's total.

## 2026-10-20 — The person checks only what the judge fails, so the judge comes before the draw

The first plan for reading `claude-sonnet-5-5` answers had a person read all 18 answers twice, as
the two earlier readings did. The person pointed out that the loop's design gives that work to the
judge, and the person checks only the failures it finds. The earlier readings happened before the
loop could judge saved answers. The plan copied them instead of building that judge first.

Now the judge for saved answers comes before the draw. The judge grades three runs of the 18, and
the person checks only the answers it fails. The draw also leaves out every question the judge
fails in any run, because the judge grades the held-out questions in every retest. ADR-0045,
written with the draw, records that rule.

Lesson: before planning a step, check which part of the design already owns that work.

## 2026-10-21 — Sonnet 5.5 still hands off answered questions, so the loop keeps the 18

Three runs of `claude-sonnet-5-5` on the 18 new questions gave the loop something to fix. The judge
failed 7 of the 54 answers, all as unneeded handoffs on refund questions. `fresh_14` failed in all
three runs, `fresh_01` in two, and `fresh_02` and `fresh_04` in one each. A person checked all seven and
found each one real. In every case DeployDesk answered the question in full, and still marked it
for a handoff. [The record](evals/reports/2026-10-21-sonnet-5-5-judge-check.md) has the counts.

That was the judge's first check against a person: no false alarm in 7. It says nothing about the
judge's misses, because the person read only what the judge failed. All four questions were
already left out of the held-out draw, so the draw's list doesn't change.
[ADR-0045](docs/adr/0045-hold-out-only-questions-the-judge-passes.md) records why any question the
judge fails stays out of the held-out set.

Lesson: a check that decides whether to keep going needs its rule agreed before the runs. Here the
person agreed on at least two questions failing in 2 of 3 runs before paying for the runs.

## 2026-10-21 — The log line needed fields that a later task added to saved answers

T4's list of new log fields was written before T2 gave each saved answer the answer model's name.
The log reader will build a saved answer from one log line. A saved answer needs the answer's
citations and confidence, and each passage's rank and score, and the loop groups answers by answer
model. The old list had none of these. A check of the judge's reader against the planned line found
the gap before Codex started. So T4 also logs the answer model on every line, and the rest with
`LOG_ANSWER_TEXT=true`. [ADR-0046](docs/adr/0046-request-log-carries-the-evidence.md) records
what the line holds.

The new look-up join also showed a trap. The `/query` handler turns any `ValueError` into a 503
response. So a join that fails while the line is written would have turned a finished, paid answer
into an error. The line now names the error's type instead, and the response doesn't change.

Lesson: when a task writes data for a later reader, check its fields against what that reader
builds today. The current code decides, not an older plan.

## 2026-10-22 — Capture real log lines first, and skip an edge case where it enters

The person captured log lines from a real container before Codex wrote the log reader. The capture
showed something no plan mentioned. Every captured request line carries a `review` entry in
`model_calls`, even with answer review off. So the entry alone doesn't show that review ran. The
reader checks for a review call above zero, a review verdict, or a skipped review.

The capture also held a blank question. Codex's first version saved it as an answer. To do that,
it loosened the no-question check in three shared places: the judge, the loop judge's file reader
and the review page. The reader now skips the line instead, and counts it. The gate hands a blank
question off before any model call, so no prompt edit can change it. Judging it would cost a paid
verdict, with nothing to grade.

Lesson: when an edge case fails a shared check, first ask whether it belongs in the pipeline at
all. Skipping it where it enters keeps the shared checks strict.

## 2026-10-22 — The question sender names the place, not the address

The settings check added `LOOP_SERVICE_URL` early, to hold the address the planned question
sender would post to. When the sender was built, the person asked why it needed an address at all. The service runs in
one of two places: the local Docker container, or Cloud Run. `make loop-read-logs` already asks
which one with `SOURCE=docker` or `SOURCE=cloudrun`. So `make loop-send` takes the same `SOURCE`.
It sends to `http://localhost:8080` for Docker, and asks `gcloud` for the Cloud Run address.
`LOOP_SERVICE_URL` left `.env.example` and `make loop-check`.

Lesson: before a step reads a new setting, check whether the person already names the thing some
other way. One name for one place keeps the commands the same from step to step.

## 2026-10-22 — The prompt history stays a file in Git, not a database table

The person asked whether the prompt history belongs in PostgreSQL, beside the ticket requests'
history table. It stays a file, `prompt_loop/data/history.jsonl`. A prompt edit and its row then
land in the same commit, and `make check` replays the rows in CI, which has no database. The
ticket history is different: the running service writes it while it works. A person writes the
prompt history from their own machine, next to a commit of the prompt files.

The file costs two things. Each row holds a fingerprint of the bytes before it, so a changed row
fails the check at the next row. But the last row has no next row, so changing or deleting it goes
unnoticed there. Replay catches that only when the row set or changed a prompt file's text. And
two people adding rows at once would
conflict in Git. Revisit this if several people run the loop at once, or if the running service
starts changing prompts itself.

Each row's time is named `recorded_at`, not `date`, because it is when the row was written. For a
hand edit, that can be later than the edit itself.


## 2026-10-23 — A check on an edit's text can miss what the edit does to the file

The edit checks refuse an edit whose old or new text holds a prompt marker, such as
`QUESTION_START`. Codex found an edit that passes that test and still breaks a marker. In
`reviewer.txt`, the old text `QUESTION_S` occurs once, and the new text is `QUESTION_X`. Neither
piece holds the whole marker, but the file loses its `QUESTION_START`. Claude Code wrote the rule
and missed this case, and so did the review of the rule.

The check now also counts each marker in the whole file, before and after the edit, and refuses
any change in a count. The text test still stops an edit that moves a marker without changing
its count.

Lesson: when a rule protects text in a file, check the file before and after the change, not only
the pieces the change names. A piece can hold part of the protected text.

## 2026-10-23 — A command test checks the command's own lines, not an empty error stream

The `make loop-group` test asserted that the command wrote nothing to stderr, as Claude Code's
prompt asked. It passed on a Mac and failed in CI. The command imports Chroma, the library behind
the local search index, which loads `onnxruntime`. On CI's Linux machine, `onnxruntime` prints a
warning to stderr as it loads. No project code writes that line. The test
meant to show that the command's own log line stays out of the terminal, so it now checks for
that line alone.

Lesson: a test of a command's output names the lines the command itself writes. Libraries may add
warnings that differ from one machine to another.

## 2026-10-24 — A count in printed text comes after a label

Three printed lines in this ring put a noun after a count, and each read wrongly for a count of 1.
`make loop-read-logs` printed `Saved 1 answers.`, and `make loop-group` printed `1 failures`.
`make loop-review` printed `Page 1: 0 of 1 failures answered.`, from Claude Code's own wording in
a prompt. Review caught each one, and each cost a fix round.

Each fix put the count after a label: `Answers saved: 1.` A test can't reliably tell which word
after a number is a plural noun. So the person approved one rule in `AGENTS.md` § Plain language
instead, which the writer reads before writing. Drop it at a pre-publication review if no printed
line since this entry has needed it.

## 2026-10-25 — Two gaps that review found in the proposer step

**Two programs write the history file.** The review server saves page 1 and page 2 choices, and
`make loop-propose` saves suggested edits. Each write read the file, then added a row after the
last one. So two writes at once could each add a row after the same last row, and the second row
would fail the chain check. Claude Code's review found it. Each write now holds an exclusive lock
on `prompt_loop/data/history.jsonl.lock`, from its chain check to its last byte, rollback included.
Git ignores the lock file.

**A repair prompt's markers must be escaped in the first prompt too.** The proposer's repair
prompt adds `PREVIOUS_REPLY_START` and `PREVIOUS_REPLY_END`, and carries the first prompt through
as it was sent. The first prompt escaped only its own six markers. So a passage holding
`PREVIOUS_REPLY_END` reached the repair prompt unchanged. Codex's wording review found it. Both
proposer prompts now escape all eight markers, as the answer and judge repairs already did.

Lesson: when one prompt is carried inside another, the first must escape the second's markers
too.

## 2026-10-26 — A rule that scores against answer keys must read the person's labels too

The first paid retest of a prompt edit failed on rule 3, on `tool_signed_order`. Its answer key
expects a handoff. But on 2026-08-01 the person had labeled that question "no handoff needed",
and the edit did just that. The same retest showed two questions as fixed: `tool_invoice_duplicate`
and `tool_invoice_tax_address`. The person had labeled both "handoff needed", and the edit had
stopped handing them off. 8 of the 53 answer keys disagree with the person's labels.

Claude Code built page 3's marks from the review decisions that `make category-rates` reads.
Those catch only a key that says "answer" where a person found a handoff needed. They never read
`evals/labels/`. The person found the gap by reading the answers. The fix is in code, not in a
rule. Page 3 marks every disagreement. The next change scores each handoff against the person's
judgment where one exists, and ADR-0048 will record it.

Lesson: before a rule scores against an answer key, gather every judgment a person made about
those keys, from every folder that holds one.

## 2026-10-27 — Check guide commands inside list items

The command-comment test skipped bash fences indented inside a list item. Its regression test
now checks both fence styles and keeps continued command lines exempt.

The guide also needs an example command for each Makefile loop target. The new test reads
the rule names instead of keeping another list. A planted target proved that a missing command
fails the test.

## 2026-10-27 — A term asked for once needs a rule, not only a table row

On 2026-10-08 the person asked that a language model always be named "answer model" or similar,
because "answer" alone means a reply. That request became two rows in the `AGENTS.md` terms table,
and no general rule. So the new terms still said "answer prompt files" in 32 places. `AGENTS.md`
now says that "answer" means only a reply, and that each model's term ends in "model". "answer
prompt" is in the "Don't write" column, so `tests/test_plain_language.py` catches it.

Renaming by search and replace also made "judge model file", which reads as a file holding the
model. The guide now says "verdicts file". Lesson: after a mechanical rename, read each new phrase
it made, not only the sentences around it.

## 2026-10-27 — A reading test needs a completed turn, even when a reply contains text

The reading-test command loads its prompt from the working writing skill and reads only its two
named input files. Its estimate creates no client. The existing Anthropic client already rejected
cut-off replies, but it could return text from a paused turn or a refusal. A new optional check
requires a completed turn for this command, after recording the billed tokens. Other callers keep
their behavior.

Removing the older cutoff check did not initially fail the reading-test tests: the new check
still refused the reply. A direct test now checks the distinct cutoff error and retained usage,
with and without the new option. Both cases fail when the older check is removed. Removing an
explicit Makefile export did preserve behavior, because Make already exports command-line values.
That test correctly stayed green.

Lesson: test a refusal's distinct error when callers rely on it. A second refusal can otherwise
hide the missing check. A test should still pass when removing code leaves behavior unchanged.

## 2026-10-27 — Writing rules live in one skill, and terms are written in full

ADRs and the guide passed every writing check and were still hard to read. The rules for writing
for a reader were spread across `AGENTS.md` and five skills, and some contradicted each other.
They now live in `dev/skills/write-for-readers.md`. Other files point to it. `AGENTS.md` keeps the
banned-word list, the terms table and the rule for printed counts, because tests read them there.

The skill adds what the old rules lacked:

- a named reader;
- notes the writer fills in before writing sentences;
- a paid reader test, `make reader-test`, which a person runs.

The plan for this change missed one existing check. `tests/test_planner_guidance.py` fails a
skill file that names a coding assistant or a vendor, and the draft cited one.

The person also caught "edit" written for "prompt edit". It was the third shortened term, after
"answer" and "judge". A rule for each word kept missing the next word. `AGENTS.md` now says to
write each term in full, and counts a shortened term as a synonym. No test can catch "the edit",
because "edit" is also a verb. The reader test can: it asks for every term the passage left
unexplained.

Lesson: when the same kind of mistake recurs with a new word, write the general rule, and
delete the word-by-word ones.

## 2026-10-27 — A test that runs make passes --no-print-directory

The reader test's Makefile test passed locally and failed on CI. Inside `make test`, the newer
make on CI printed directory lines around the inner command's output. GNU Make 3.81 on the Mac
didn't. The repository's other tests already passed `--no-print-directory`, but the new test
didn't, and neither review noticed. `tests/test_tooling.py` now fails on any make command in a
test that leaves the flag out.

Lesson: when the repository already has a pattern for a call, a test that reads the files keeps
every new call on it.

## 2026-10-28 — The guide said what the retest checks, but not why

The person asked why the retest needs the frozen 53 eval questions when the 6 held-out questions
already catch breakage. The guide's retest section didn't say. A reader test confirmed it:
`claude-haiku-5-5`, reading only that section, answered 1 of 5 questions. It couldn't say what a
prompt edit changes, why the retest checks both groups, or who writes the frozen 53 answers.

The rewrite says what each group catches. The judge model grades the held-out answers, so it can
see a statement the passages don't support. Code checks score the frozen 53 eval questions with no
model. That matters because one model has been both the judge model and the proposer model. After
the rewrite, the same reader answered 5 of 5, in two runs. The second run still flagged three
sentences, and those were rewritten.

Every description of the prompt loop now names both groups and what each catches: the guide's
opening, "Draw the held-out questions", the retest section, the `retest.py` docstring and the ADR
word list. The milestone's closing task adds the same to ARCHITECTURE.

Lesson: a section that lists what a step checks also says why each check is there. Without the
why, a reader can't tell a needed check from a duplicate.

## 2026-10-30 — Keep older ADR checks when the template changes

From ADR-0049 on, records show the process before and after a decision, then one worked example
with its own sequence diagram. Earlier records can use this format by including a
"Before and after" section. ADRs 0031–0048 otherwise keep their original sections and three
worked examples.

The section check used to read only the current template. Changing it would have applied the
new format to committed records. The test now keeps the earlier section list in a constant and
selects the format by number or section. A separate template check runs even before ADR-0049
exists. The diagram-target test also names an ADR path to check that Make selects it.

Lesson: when a template changes, test its new requirements before anyone uses it, and keep the
checks that still apply to older records.

## 2026-11-02 — Load .env before the first health request

The `/health` route never loaded `.env` itself. The routes behind the API key loaded it at their
first request, so until then `/health` could use different settings from `/query`. The web
server now loads `.env` when it starts, before it answers any request. A value already in the
environment still wins. A regression test makes `/health` the first request, with a temporary
settings file.

The shared pytest fixture already points `load_local_env` at an empty temporary folder, for
every module that imports it. A logging test starts a separate Python process, which doesn't
inherit that change. That test now passes its own temporary path before it runs the startup
code.

Lesson: when startup begins reading a local file, check that ordinary tests and child
processes both read it from their temporary folders.

## 2026-11-02 — Track env-file writes in tests

Pytest's `monkeypatch.delenv` records nothing when the key is absent. So when a test then
loaded a settings file, the values the loader wrote stayed set after the test. Tests that load a
settings file now use the `load_test_env` fixture. Once the test ends, it removes only the keys
the loader wrote. A regression test checks four cases: a failing test, a second load, a shell
value, and a value that other code set during the test.

The protected-folder test now lists the six folders itself, instead of reading
`_INGEST_FORBIDDEN_PATHS`. Removing a folder from that tuple now fails the test, instead of
quietly dropping its test case.

## 2026-11-04 — Require the decision before comparing its value

Independent review found that the checked-answer-key test compared a correction with the
person's decision only when that decision existed. Deleting the decision skipped the check.
The test now requires a decision for every correction before comparing values. Four regression
cases each remove one decision and confirm that the check fails.

Lesson: a test that ties a change to approval must require the approval record as well as
compare its value.

## 2026-11-04 — Require the source file when recording its hash

Review found that the eval runner could hash its default question set while scoring questions
passed from another file. The saved hash decides whether a retest can reuse those answers
([ADR-0049](docs/adr/0049-measure-on-the-frozen-53-against-a-reference-run.md)). The Python caller
now has to supply the source file. A regression test confirms that omitting it stops before
scoring starts. The command line keeps its default question set.

The retest also uses one relative path for loading the frozen questions, checking a saved run's
hash and recording the retest's hash.

## 2026-11-04 — Compare scores only when every saved row names the same answer keys

Category counts still used earlier answer keys and excluded questions whose old review decisions
disagreed with them. Eval reports compared runs by question count alone. Both paths could hide a
failure after the checked answer keys changed, despite scoring the same question ids.

Category counts now require every saved row to name the frozen question set's SHA-256. They
count every frozen question's failure, and use review decisions only for the 18 new questions.
Eval reports select the newest earlier report whose saved rows all name the current run's hash.
Pass-rate and chunk-rank comparisons use that same report. A source test rejects earlier question
set filenames in active command modules. See [ADR-0049](docs/adr/0049-measure-on-the-frozen-53-against-a-reference-run.md).

Lesson: matching question ids or counts does not establish that two runs used the same answer keys.

## 2026-11-05 — An eval report must not mark the next run modified

The reference run compares 3 runs of the frozen 53 eval questions. ADR-0049 says each starts with
no uncommitted changes. But each run writes a report into the tracked folder `evals/reports/`.
The next run counted that new report as a change and recorded `worktree_state` as `modified`.
Without committing between runs, the documented sequence could not produce 3 clean runs.
The ADR, the task guide, and both reviews missed this. Claude Code found it in the saved runs,
while writing the reference run's summary.

DeployDesk never reads reports to answer a question. The Git check now ignores changes only
when every path is under `evals/reports/`. A rename or copy checks both paths. All other changes
still count, including new corpus files. The check asks Git for every untracked file, so a Git
setting that hides them can't hide one. Tests use a real Git repository to check these cases.
The saved reference runs keep their original values, and the retest's separate Git check stays
the same.

The README check now compares each reference run row with its linked report. It checks the
answer model, handoff scores, passed count, cost, and median time. Changing any compared value
in any row fails the check.

Lesson: test consecutive runs against the files the first run creates, including files Git does
not track yet.

## 2026-11-06 — Rebuild review-sheet records only from the run's commit

A scored eval run saves each look-up's arguments and outcome, but not the account record it
returned. So a person reading the reference run's answers couldn't check the claims that rest on
a look-up. Today's fixture files could show facts the answer model never saw, as ADR-0046 explains.
The review sheet can now rebuild missing records from the fixture files at the run's own commit.
It labels those records as rebuilt, not saved, and keeps saved records when a row has them. If a
rebuilt outcome differs from the saved one, the page shows both outcomes and no record. The
fixture age check compares each record with the newest date in its own file, so today's date can't
change the result. The decisions export and import keep their format and source-file hash.

## 2026-11-06 — Let a claims reading leave the handoff choice unanswered

Whether a question needs a handoff depends on the question, not on the answer. The answer keys of
the frozen 53 eval questions already hold that decision. So a person reading the reference run's
answers for unsupported claims shouldn't answer it again. Filling the choice from the answer keys
would record answer-key values as the person's decisions. The review sheet now offers
`--claims-only` when every saved row has a handoff answer key. It hides the handoff question, and
exports its choice as null, in the same decisions format and with the same source hash. An answer
still needs the answer review choices when those apply. Runs without handoff answer keys keep
both questions, because there the person's handoff choice is the only grade. The category-rates
test adds claims-only decisions for all frozen 53 eval questions, and checks that the printed
report stays unchanged.

## 2026-11-07 — Draw the held-out questions from each pass, as production would

The prompt loop drew its 6 held-out questions once, before any answers, from 18 questions written
in advance. An exclusions file, built from earlier readings, kept 7 of them out of the draw. Real
traffic allows neither: each question arrives with its answer, and nobody has read it before. The
retest could also ask only questions in the working file, so it could never ask a typed-in
question again.

The loop now sends all 18 questions as its traffic. `make loop-split SEED=<number>` draws after
page 1, from the newest answers file, and takes only questions whose every answer the judge model
passed. A false alarm still keeps its question out, as ADR-0045 decided. A `held_out_drawn` row in
the history file records the answers file, its SHA-256, the seed and the ids. `make loop-propose`
refuses until that row exists, so nobody can draw again after seeing a prompt edit. The retest
reads its target and held-out questions from the drawn answers file, after checking its SHA-256.
A pass with no failure marked real needs no draw. ADR-0050 records the decision.

Review caught a guarantee that the change dropped. The old grouping code matched held-out
questions by text as well as by id. So a typed-in copy of a held-out question couldn't reach the
proposer model. The brief asked only for an id check, and the test for the text match went with
the old code. The draw, the proposer's safeguard and the retest now all compare text, ignoring
case and spacing. Review also found that the history check pinned each draw row to today's count.
After a count change, no command could have read a committed draw.

Lesson: when a task removes code, list each guarantee the removed code kept, and keep a test for
each one.

## 2026-11-07 — The prompt loop's proof run

One person ran one pass of the prompt loop from the guide alone, with DeployDesk in Docker. They
then read a second pass back from Cloud Run. The pass reached a decided prompt edit: `change-0002`
fixed its target question and broke a held-out one. The retest failed it, and the person rejected
it. [The report](evals/reports/2026-11-07-prompt-loop-proof-run.md) lists 13 places where the
guide, the task guide or the code needed fixing.

Two findings changed the design. The draw now follows each pass's answers, as T12b and ADR-0050
record. And T13b will let the person accept a prompt edit against the verdict, after a warning and
with a reason.

Three findings came from the running guide's cloud steps. A health check ran before the container
was ready, because the block ran whole when pasted. A command needed only sometimes, with a
placeholder, sat in a block meant for pasting. And a deploy left traffic on an older revision,
which no step checked.

`make check` also rewrote a real file that Git ignores: three validation tests wrote the August
label worksheet in `evals/results/`. The tests now write only to a temporary folder.

Lesson: a block meant for pasting must run correctly when pasted whole. A command needed only
sometimes goes in a block of its own, after the sentence that says when.

## 2026-11-07 — Let the person accept a prompt edit against the retest's verdict

In the proof run, the retest failed `change-0002` under rule 2: held-out `fresh_07` started
failing. The same prompt edit fixed its target question and a frozen 53 eval question. Page 3
offered only reject, so the person couldn't weigh two fixes against one break.

Page 3 now sums up the retest at the top. After failed rules or no verdict, the person may accept
too. The page first names each rule that failed and its questions, and suggests reject. The accept
then needs a ticked confirmation and a written reason, and the `accepted` row records
`against_verdict: true`. The server works out "against the verdict" from the saved summary, never
from the page. After a failed `make check` or snapshot check, page 3 still offers only reject,
because the loop can't fix the repository's own tests. ADR-0051 records the decision.

Review found two smaller things. The summary listed a frozen 53 eval question that failed once and
passed its retry as "started failing", beside "Rule 3 held: yes". It now marks how each retry
went. And when saving an accept failed, the message blamed restoring the prompt file, though an
accept restores nothing.

## 2026-11-07 — The prompt loop and the grading code join ARCHITECTURE

ARCHITECTURE left out the prompt loop and the grading code until the proof run. It now has a
section on the prompt loop, as it ran. The section walks through one pass, naming each step's
module. It says where the loop keeps its state, and covers the review pages and the history file.
It also shows a retest's three question groups, and a worked pass from the proof run. The
running-programs diagram gains a prompt loop box.

The first draft put grading with the judge model under Running evaluations, beside the offline
review page and the category counts. None of them is a step of an evaluation run, and the person
caught it. Now each section describes only its own flow. The judge model's grading and the
category tags moved into the loop's steps 2 and 3, which use them. The review page, the label
checks and the category counts came from earlier tasks, and neither flow uses them. So they left
ARCHITECTURE, and `docs/running.md` still says how to run them. `AGENTS.md` now leaves out
`improvement_loop/`, `review_sheet.py` and `validation.py`, and `update-architecture.md` says
to describe only what each flow does.

Waiting for the run paid off twice. The proof run moved the held-out draw to after page 1, and it
let page 3 accept against the verdict. A section written from the design would have described both
wrongly.

The architecture test now expects every `prompt_loop/` module in a diagram. A new test pins the
retest diagram's three groups, and what each one catches.

Lesson: describe a loop in ARCHITECTURE after its first real run, not from its design.

## 2026-11-07 — Record a deploy from the commit that runs

The milestone's deploy check deployed revision `deploydesk-00007-dr8` from commit `3a6fddb`.
Readiness, the missing key, the request budget and the logged request all passed. The log line
held the look-up record, the chunk text and `prompt_version` `cac57924d08b`, with the response's
request id. [The note](evals/reports/2026-11-07-deployed.md) has the details.

No image file had changed since the proof run's revision, so reusing that revision looked enough.
But `make loop-deployed` records the local `HEAD` beside the revision name. That revision came
from an earlier commit, so its row would have named the wrong commit. A fresh deploy from `HEAD`
fixed that, for less than a cent of database time.

Lesson: before choosing which deploy to record, read what the recording command writes.

## 2026-11-08 — What parking the coding-agent loop changed

Two stages of work built the coding-agent loop in `improvement_loop/`, and no failed question went
all the way through it. In this ring, the prompt loop took two failures all the way to a decision.
`change-0001` reached a paid retest. Rule 3 failed it, on a question whose answer key a person had
judged wrong, which led to T11a. The person rejected that prompt edit. `change-0002` came from the
proof run, which a person ran from the guide alone. It fixed its target question but broke a
held-out one, and the person rejected it too.

So the loop works end to end, but it hasn't yet improved DeployDesk: it has accepted no prompt
edit. Parking bought a narrower loop. It may change only four prompt files, and it measures each
prompt edit before a person keeps it.

Lesson: narrow a loop until a person can take one failure all the way round, then widen it.

## 2026-11-08 — Process retro for this ring

Context: the close sorted this ring's misses by who missed them, as step 5 of `AGENTS.md`'s loop
asks. Each recurring class below names its prevention.

Implementer misses:

- **Counts before nouns in printed lines,** three times by 2026-10-24. Prevention: the rule in
  `AGENTS.md` § Plain language that a count comes after a label.
- **Shortened terms:** "answer", then "judge", then "edit", each caught by the person. Prevention,
  automated for listed phrases: `AGENTS.md` asks for each term in full, and
  `tests/test_plain_language.py` fails each phrase in the "Don't write" column. The reader test
  catches the rest.
- **Command blocks that failed when pasted whole.** In the proof run, a health check ran before
  the container was ready. A command with a placeholder sat in a block meant for pasting.
  Milestone 08's comment line in a zsh loop was the same class. Prevention: a new rule in
  `dev/skills/write-readme.md` says each command block must run correctly when pasted whole.
- **Plans that didn't check what already existed.** The held-out exclusions missed `fresh_06`. The
  log line lacked fields a later task needed. A skill draft broke an existing test. And the draw
  came before any real answers existed. Each has its own entry and lesson. No single rule would
  have caught all four, so this retro adds none.
- **One close step skipped.** This ring's close checklist left out the review scan, so it ran only
  after the tag. Logged in the task guide's learnings, for Ring 8's close checklist.

Reviewer misses, which the person or a later step caught:

- **An edit check that read only the edit's text** (2026-10-23). Claude Code wrote the rule, and
  its review missed a marker split across the old text. Codex found it later. Prevention,
  automated: the check counts each marker in the whole file.
- **A rule that scored against answer keys a person had judged wrong** (2026-10-26). The person
  found it by reading answers. Prevention, automated: T11a, then T12a's checked answer keys, each
  with tests.
- **A run that marked the next one modified** (2026-11-05). The ADR, the task guide and both
  reviews missed it. Claude Code found it while writing the reference run's report. Prevention,
  automated: the Git check leaves out `evals/reports/`, tested in a real repository.
- **Text that was correct but didn't serve its reader.** The guide said what the retest checks,
  but not why (2026-10-28). ARCHITECTURE described tools outside each section's flow
  (2026-11-08). Reviews checked correctness, and the person caught both. Prevention:
  `write-for-readers.md` § 6 asks whether the reason comes before the rule, and
  `update-architecture.md` now says to describe only what each flow does.

False alarms, which the person overrode: none recorded this ring, in `LEARNINGS.md` or in
`dev/reviews/`.

Pruned: on 2026-10-27, one rule to write each term in full replaced the word-by-word term rules.
Writing rules spread across `AGENTS.md` and five skills moved into `write-for-readers.md`. This
close cut `AGENTS.md`'s ARCHITECTURE exclusion from a paragraph to two sentences.

Lesson: most misses this ring came from plans that didn't check what already existed: data,
tests, or the order in which real traffic arrives. A run or the person caught each one, and
review didn't.

## 2026-11-08 — List what exists before designing the demo site

Before the demo site's design started, `dev/demo-design/inventory.md` listed what DeployDesk
already saves and draws, each fact with its source file. Three findings change later tasks:

- Reference run 1 holds scored eval rows, which `make eval-live` writes, not saved answers. The
  task guide planned to read saved answers from it. Its rows have no account record for any
  look-up, and no ticket request id.
- The README's diagram, and its list of the paths the diagram leaves out, both miss 2 paths the
  code takes. One is a decline when no time is left. The other sends a draft out when answer
  review fails. The README also says the check repairs only unreadable or cut-off output, but
  the code repairs a draft whose citations fail too.
- No saved field records a step's start or finish time, or its cost. When the check sends the
  loop round again, only `validator_rejection` is saved, not which check failed. A search saves
  only its merged ranking, not the two rankings it merged.

`tests/test_demo_design.py` fails if the inventory names a field that `schema.py` doesn't have.
The test checks field names against the schema. It doesn't check which values a saved row holds.

Lesson: a diagram drawn for readers leaves paths out on purpose, and its list of what it leaves
out can miss some too. So to list the paths a loop takes, read its routing code.

## 2026-11-11 — The colour pairs to check live beside the colours

The demo site's chosen design keeps its colours, fonts and sizes in one file,
`dev/demo-design/tokens.css`, with values for light and dark mode. A comment in that file lists
each pair of colours that pages put text or lines on, and the contrast each pair needs. A test
reads the list and measures every pair in both modes. CSS needs the dark values twice, once for the
visitor's system setting and once for the page's own switch, so the test also checks that the two
copies match.

A second test checks that colour-blind readers can tell the four step colours apart, by the method
the brief records. Both tests also run on planted colours that must fail: text just too faint, and
an orange and a green that look alike under red–green colour blindness.

Lesson: keep the list of pairs to check in the file that defines the colours, so that a new colour
and its line in the list arrive in the same change.

## 2026-11-11 — Compare the storyboard with the README in both directions

The demo site's storyboard lists the steps and arrows its animation will show. Its test reads
the README's diagram and compares node ids and names, and arrow endpoints and labels, in both
directions. It also reads the list of paths the picture leaves out. Wrapped lines form one item,
and an item with a nested list is a heading. Each example must use known arrows that join up.

Model review caught a gap in the first comparison: a dictionary keyed by endpoints could hide an
extra arrow with a different label. The comparison now keeps the full arrow, including its label.
Planted tests cover this for both arrow labels and step names, alongside missing entries and
broken examples.

Lesson: when comparing records, keep every field whose difference the check must report.

## 2026-11-11 — A field path follows only the names a record declares

For each value the demo site's animation shows, the step-event draft names the field of a saved
answer that holds it. The test follows each name through the `SavedAnswer` model. It goes into
list items, past `None`, and into the `LLMUsage` dataclass. It enters `trace.model_calls` only by
a key that its `Literal` type names.

`tool_evidence` holds dictionaries whose keys no model declares. So a path may end there but not
continue, because the test can't prove that a look-up record has a `plan`. The draft names the
whole record instead. The price is that a wrong name inside a record goes unnoticed.

Lesson: check a field path against the names a record declares, and stop it where nothing
declares them.

## 2026-11-11 — Keep each layout setting on its own block

The wireframes' layout styles first used one custom property, `--space`, for three settings: the
gap in a Stack, the gap in a Cluster and the padding of a Box. A custom property passes to every element inside the one that sets it. So the `main`
element's setting reached every primitive nested in it: the step panel's gaps were 25 px instead
of 12.8 px. The page still fitted every width, so `make demo-layout-check` couldn't see it.
Measuring the gaps in the browser did.

Each primitive's setting now has its own name, registered with `@property` and
`inherits: false`. An unset setting then falls back to the primitive's default. The cost is
where a setting goes: on the element that reads it. The Sidebar's two settings go on its
children, not on the `.sidebar` block.

Further measurements in the browser found two more problems. Headings used the body font, so the check never
measured the wider display font. The Sidebar also dropped the step panel below the loop at
768 px. It now follows *Every Layout*'s rule instead: it wraps only when the loop would get less
than half the row.

Lesson: a page can fit every width while its spacing and fonts are wrong. Measure them in the
browser, as well as checking that the page fits.

## 2026-11-15 — What the research and the prototypes decided

The demo site's design started from 12 reference sites, scored on one rubric. These patterns
scored highest:

- the reader sets the pace, and can see where they are;
- text and picture side by side, joined by colour;
- opening a box to show what's inside;
- real data moving through;
- motion that stops when asked;
- pages that fit a phone's width.

The product sites fit worst. Their motion sets a mood instead of explaining a step.

The person then made three choices by looking at the candidates side by side:

- **The visual direction:** Drawn and warm, from three. It stands out, and its moving arrow shows
  at once where the question is.
- **The loop:** flat, in SVG, from three throwaway prototypes. The other two drew it as tilted
  paper blocks and as a 3D scene in WebGL. All three passed every check and reached the
  frame-rate bar. The flat one read the most easily. With Brotli it downloads 95.0 kB, against
  236.3 kB for WebGL.
- **The look:** the transit map, from four variations of the flat loop. Its bold lines make the
  question's path the easiest to follow.

The person also found that the paper's dots hid the arrows the question hadn't taken yet. So the
loop sits on plain paper.

[ADR-0052](docs/adr/0052-demo-site-static-pages-on-cloudflare-workers.md) records the front-end
tools and where the site runs. The pages are plain HTML, CSS and JavaScript, with no build step.
They run on a Cloudflare Worker, behind Cloudflare Access until the site goes public. Live mode's
page calls Cloud Run.

Lesson: the measurements ruled out none of the three prototypes, and looking at them decided. Build
throwaway versions to look at side by side, not only to measure.

## 2026-11-15 — What the step-event draft found missing

The demo site's animation plays a list of events: a step started, a step finished, an arrow
taken. The step-event draft, `dev/demo-design/step-events.md`, maps each value an event shows to
the saved answer's field that holds it. Ten values have no field. Ring 10 adds each one parity
first: it records the value, and every answer stays the same.

The task expected three gaps, and all three are real:

- no step has a start or finish time;
- no step has a cost of its own;
- when the check sends the loop round again, nothing says which check failed.

The inventory's table of what each step records gave seven more:

- the order in which the events happened;
- each chunk's place in each of the two rankings, before the merge;
- the drafts that the check rejected, or that answer review sent back;
- the reason for each repair call;
- whether answer review was on;
- the account record that each look-up returned;
- what a ticket request asks for.

Reference run 1 holds scored eval rows, which also lack the look-up records and the ticket request
ids. The sample run for the prototypes worked round the two gaps it met. It read the look-up record
again from the run's commit, and it spaced the events 250 milliseconds apart.

Lesson: before drawing an animation, map every value it shows to a saved field. A recording can
show only what the run saved, and here 10 values had no field.

## 2026-11-15 — What the reader test showed about the deep-dive template

This ring tried the deep-dive template on one page, "Search the policies", before Ring 10 writes
ten more. Three checks ran on the page, and each found something the others couldn't.

- **The statement check** listed every statement beside the code that shows it. Codex found 6
  that went further than the code. For example, the page said "always 8 chunks", but the search
  hands over up to 8. One more got past both Codex and Claude Code. "The 32 chunks closest in
  meaning" holds in the code, but the policies have only 32 chunks. Fable 5.2 found it while
  building the webpage.
- **The reader test** gave `claude-haiku-5-5` only the page and 5 questions. It answered all 5
  correctly, on its first run. It read 4 sentences twice, and Ring 10 rewords them.
- **The person** found what neither check could see. The page was text only, but requirement 5
  asks each deep dive to explain its idea visually. So the sample became a webpage, mostly
  pictures, with the checked text as its captions.

The template now has four parts. Its test finds each part by its role, not by its heading, so a
person can reword the headings.

Lesson: a reader test shows whether a page is clear, not whether it is true or complete. Before
it, check each statement against the code and today's data, and check the page against its
requirements.

## 2026-11-15 — Process retro for this ring

Context: the close sorted this ring's misses by who missed them, as step 5 of `AGENTS.md`'s loop
asks. Each recurring class below names its prevention.

Implementer misses, which review or a gate caught before a commit:

- **Claims that went further than what was checked,** in five tasks. Examples are the research's
  claims about the sites, and "no run with answer review on exists". Others are 6 statements on
  the sample deep dive, and ADR-0052's lines on Workers' limits, compression and the outage.
  Claude Code wrote most of them, and Codex's review caught each one. `write-for-readers.md`
  already says "Claim only what was checked", so this retro adds no rule. The statement check
  caught the most, and Ring 8's task guide carries it to Ring 10.
- **Prompts that told a builder the wrong thing,** four times, each written by Claude Code:
  - "Take its look, not its layout rules" produced a grid instead of the loop.
  - A why comment on every number produced constants named `ZERO` and `ONE`.
  - Routes listed from the storyboard's examples missed a repair call that a recorded question
    made.
  - "The path as given" could have put a home folder's user name into a committed file.

  Screenshots, review and the script's own stop caught them. The task guide's learnings hold the
  lessons on the loop's shape and the script's routes, and this entry logs the other two. No
  single rule covers all four, so this retro adds none.
- **Checks that passed without showing that the page looked right,** three times. The wireframes
  fitted every width while their spacing was wrong. Names spilled off the tilted boxes, and boxes
  crowded out the arrows. A button's built-in shadow passed the keyboard check, so the check
  couldn't show whether focus was visible. Claude Code found the drawing problems in the browser
  and in screenshots, and checked the button's focus ring by hand. Prevention, added partway through
  this ring: a box for looking at the result at 320 and 1440 px, in light and dark mode. The four
  extra looks and the sample webpage each had one.
- **Steps for Cloudflare's dashboard, written from its docs.** The person, following the steps,
  found Access's switch on the Workers & Pages page, for every Worker, not on the Worker's tab.
  Codex's review found that the person must add the One-time PIN login method. The person ran
  every step before the commit, so the guide matched the dashboard when it went in. Logged here,
  no rule.
- **Work that didn't match the gate's tests.** The ADR's task said ARCHITECTURE wouldn't change,
  but a test asks for a link there to every ADR. The `.env.example` test read the Worker's name as
  a key, because it contains "sk-". And a figure's source has to be a file in the repository, not
  a web address. Each gate failed, and the fix took minutes. The gates are the prevention.
- **A command that `.env` overrides.** The sample deep dive's load command needed
  `VECTOR_STORE=chroma`, because `.env` may set pgvector. Codex's review caught it, and the person
  ruled that it needs no rule.

Reviewer misses, which the person, a builder or the close caught:

- **The paper's dots hid the arrows not yet taken.** Claude Code's screenshot reviews passed them,
  and the person found it. The loop now sits on plain paper.
- **The sample deep dive was text only,** though requirement 5 asks each deep dive to explain its
  idea visually. The task guide's plan missed it, no review of the page caught it, and the person
  found it. The sample became a webpage. Ring 8's task guide carries the same to Ring 10: a
  webpage, mostly pictures, for each page.
- **"The 32 chunks closest in meaning."** It held in the code, but the policies have only 32
  chunks, so the search finds them all. Codex and Claude Code both checked it, and Fable 5.2 found
  it. Prevention, in "Carried to later rings": Ring 10's statement check tests each number on
  today's data, as well as in the code.
- **A change under `src/` in a ring that changes nothing there.** For the sample-run script, the
  prototypes' task made a function in `offline/review_sheet.py` public. Claude Code's review didn't
  hold the diff against the ring's first decision. The close checklist's `git diff` found it. The
  person kept the change, and `dev/reviews/2026-11-15-code.md` records why. Logged, no rule: the
  checklist caught it before the tag.

False alarms, which the person overrode:

- **DNS in ADR-0052.** Claude Code flagged it as a term the ADR must explain, and the person ruled
  that an engineer knows it. Softened: the list of what the reader knows, in
  `write-for-readers.md`, now names DNS and HTTPS.

Pruned and softened: no loop prototype fitted a phone's screen height of 640 px, and the person
chose readability over fitting. So the prototypes' check prints the loop's height instead of
failing on it. This ring added no rule to `AGENTS.md` or to any skill, and the softening adds two
words.

Lesson: review caught the claims that went too far. Three things got past it, because a check
can't see them. They were how a page looks, what it leaves out, and what a number comes to on
today's data. A person, a
builder or a look at the page found each of those.

## 2026-11-18 — The summary file keeps its lines and records batches

The corpus now grows in batches, and a local load needs a summary line for every chunk. Until now
the writer asked the model for every chunk. So one new document would have meant new lines for
all 32 existing chunks. Those 32 lines are the ones ADR-0019 measured, and a test pins them byte
for byte.

What changed:

- The writer reads the saved file and copies each saved line byte for byte. It asks the model only
  for chunks that have no line.
- The file's first record still names batch 1's model and date, so today's file reads as it is. A
  `later_batches` field lists each later batch's model, date and chunk ids. A line that no later
  batch lists belongs to batch 1.
- The writer finds batch 1 from the file, not from a list in the code. It refuses to drop a batch 1
  line, and stops if a batch 1 document has changed.
- `docs/reference.md` lists each batch by its model, without its date. The guides may not carry
  dates, so the file and ADR-0019 keep them.

What review found:

- Codex's first version added a lock against a second run at the same time, which no rule asked
  for. It also filled a missing line in a batch 1 document, a state the loader refuses. Claude
  Code's review asked to remove both, and the person agreed.
- Claude Code passed Codex's dated batch line on, without checking it against the rule that the
  guides carry no dates. `tests/test_readme.py` caught the conflict. Logged, no rule: the gate
  caught it.

## 2026-11-19 — A candidate rank and a saved answer window answer different questions

The corpus rank check uses candidate ranks for wanted chunks. It uses the chunks saved by the
stand-in answer model's runner to show which new chunks need a person's reading. A write request
can hand off before searching. An account look-up can lead to a second search. In both cases,
the offline fallback's window can differ from DeployDesk's even when the saved candidate ranks
agree.

The check reuses the eval report's movement calculation. It compares runs across data versions
when they used the same question set and search settings, so the result can show what moved as
policy documents were added.

The first command imported the evaluator and started a search library that tried to save a
telemetry identifier. Both commands now call a shared rank reporting module. The rank check can
read the saved files without starting that library.

## 2026-11-19 — Search parity compares order across the full pool

The check sends the frozen 53 eval questions to the image on standard input. It compares that
image's Chroma search with PostgreSQL loaded from the same checkout. The image returns the load
record with the candidate lists, so the record describes the index that answered the questions.

Checking only the answer window can miss a missing candidate just outside it. The command uses
the eval's full pool and shows the first position that changed, even when the same chunks appear
in both lists.

The two load records must match before the lists are compared. The summary file's SHA-256 covers
only that file. The data version also covers the policy documents and every file in
`data/fixtures/`. So the check requires matching data versions, and it stops if either load record
has an empty one.

## 2026-11-20 — The bge-small search model's numbers differ between macOS and Linux

The first index parity run searched the image's Chroma index in Linux. It searched a pgvector
database that the Mac had loaded, from the Mac. The lists differed for 33 of the frozen 53 eval
questions. On one machine, the two stores returned the same 32 candidates in the same order for
all 53.

For the same question, the bge-small search model's numbers differed by up to 9.66e-04 between
the Mac and the container. The model and tokenizer files were the same. A test image with
`uv.lock`'s library versions gave the same gap. So the check now loads and searches both stores
in containers from one image.

No wanted chunk's rank changed between the machines. Inside the answer window of 8, the order
changed for 3 questions, and 1 question's 8th chunk changed. So a Mac run and a run in the image
can give the answer model different chunks. The deployed service mixes the two: its database is
loaded from the Mac, and the image searches it.

## 2026-11-21 — What the prompt loop's pass found and decided

The pass ran on 2026-11-15, on the 12 policy documents, with 3 answers to each of the 18
questions from `make loop-answer`
([report](evals/reports/2026-11-15-prompt-loop-pass.md)).

- The judge model failed 2 of 54 answers, both to `fresh_14`. The person marked both real.
- The proposer model suggested one prompt edit, `change-0003`: a rule about archived policies in
  `answer_draft.txt`.
- Its retest fixed `fresh_14` and broke no held-out question. But `tool_signed_order` failed twice
  with it, so the verdict was "failed".
- The person kept the prompt edit against the verdict. `tool_signed_order` had already failed in
  2 of the reference run's 3 runs, and the retest's run without the prompt edit was the run it
  passed.
- Page 3 named the handoff check that failed, but not which way. `cc02841` now says whether the
  handoff was missed or unneeded.

Lesson: a retest compares against one saved run. Before reading a break as real, check the
question in the reference run's other runs.

## 2026-11-21 — What the rank check and the parity check showed

- **The rank check** ([report](evals/reports/2026-11-19-corpus-growth-ranks.md)): no wanted chunk
  left the answer window of 8. 4 moved down inside it, the furthest from 2nd to 4th. New chunks
  entered the answer window of 41 questions, and the person read each against its answer key.
- **The parity check** ([record](dev/reviews/2026-11-20-index-parity.md)): with both stores loaded
  and searched in one image, all 53 questions got the same 32 candidates in the same order. The
  entry of 2026-11-20 explains the first run's 33 differences.

Lesson: neither check shows what the answer model writes from the new chunks.
[ADR-0053](docs/adr/0053-grow-the-corpus-without-a-new-reference-run.md) lists what each can't
show.

## 2026-11-21 — What writing to the plan caught

The person approved the corpus plan before any document was written. Writing to it still found
two gaps, and each was fixed in the plan first, with the person's approval:

- **Price changes.** The plan said a monthly plan moves to a new price "at its first renewal after
  the notice". A renewal 5 days after the email would then break the 30 days' notice. The plan now
  starts the new price on a date the notice names, on or after it for both billing intervals.
- **Harbor's payment.** The plan said Harbor pays by card, but no record showed it. Its
  subscription now carries `payment_method`.

Codex's checks of each batch also found rules that contradicted an existing policy, such as a
reseller's request ending a contract. One summary line said more than its chunk, so the model
wrote that document's 3 lines again.

Lesson: an approved plan still has gaps that only writing the text shows. Fixing the plan first
keeps the plan and the documents saying the same thing.

## 2026-11-21 — Process retro for this ring

Context: the close sorted this ring's misses by who missed them, as step 5 of `AGENTS.md`'s loop
asks.

Implementer misses, which review caught before a commit:

- **Claims that went further than what was checked,** 4 times. T10's README said later results
  compare with the reference run, false since T2. A note said the design drafts show no figure.
  ADR-0053 said no saved run had both versions, and that nothing measured `change-0003`. Codex
  caught each. `write-for-readers.md` already says "Claim only what was checked", so no new rule.
- **An ADR far longer than its decision.** ADR-0053's Decision reached 1,272 words, counting code,
  and each review round added more. The person had it cut to a third. Added, with the person's
  approval: from ADR-0054 on, `tests/test_adr_structure.py` fails a Decision over 450 words, not
  counting code. By that count, ADRs 0049 to 0053 have 323 to 623 words. ADR-0052's 623 can't be
  rewritten, so the gate starts at ADR-0054.

Reviewer misses, which the person, a run or a later task caught:

- **A rule change left text that stated the old rule.** T2 made reuse and comparison need the same
  data version. The README, two ARCHITECTURE sentences and the retest's printed reason still
  stated the old rule. Claude Code's review of T2 missed all three. Codex found the README in T10,
  and Claude Code found the others in T11. Added, with the person's approval, to `AGENTS.md`'s
  Definition of done: a task that changes what a check requires lists every sentence and printed
  line that states it, and updates each in the same change.
- **The parity check's first design compared two machines.** The task guide searched pgvector on
  the Mac and the image's Chroma on Linux. Codex built it, and Claude Code's review passed it. The
  first run's 33 differences showed the cause. The entry of 2026-11-20 records it, and the check
  now runs in one image. Logged, no rule: the run caught it.

False alarms: none this ring. Pruned: none. The two additions add one sentence to `AGENTS.md`
and one to `write-adr.md`.

Lesson: this ring's reviews found wrong statements, but none asked what to cut, or what else
stated a rule that had changed. The gate and the new rule cover those gaps.

## 2026-11-21 — CI installs newer libraries than the lock file

CI installs with `pip install -e ".[dev]"`, so it gets the newest versions that `pyproject.toml`
allows. A local `make check` uses the versions in `uv.lock`. On the close commit, CI got pydantic
2.14.4, where the lock has 2.13.5. With 2.14.4, mypy can't work out the type that
`TypeAdapter(dict[str, str]).validate_json` returns, so `make typecheck` failed in CI only.

An environment built the way CI builds it showed the same error, and nothing else failed there. The
fix names the variable's type. CI hadn't run since the last ring's close, because nothing was pushed
during this ring. So a line from T9 met the newer library only at the close.

Lesson: a green local `make check` covers the locked versions, not the ones CI installs. Pushing
during a ring lets CI find such a break when the line is written.

## 2026-11-21 — Nothing installed from the lock file, and now CI, the image and make install do

This corrects the entry above, "CI installs newer libraries than the lock file". It says a local
`make check` uses the versions in `uv.lock`. That was wrong: no install read the lock. The local
`.venv` came from an earlier `pip install -e ".[dev]"`, as CI's did. A dry run of a locked install
would replace its platformdirs 4.11.13 with the locked 4.12.1.

T13 makes CI, the Docker image and a new `make install` install from `uv.lock`. Each uses uv's
`--locked`, so it stops when the lock doesn't match `pyproject.toml`.
[ADR-0054](docs/adr/0054-install-from-the-lock-file.md) records why.

What the review of the first version found:

- The image put its packages in `/app/.venv`, and `chown -R app:app /app` then gave them to the
  server's user. They now live in `/opt/venv`, which root owns.
- `--no-dev` excludes only a `dev` dependency group, and this project has none. The development
  tools are the `dev` extra. The test now fails on `--extra` or `--all-extras` in the image.
- `--inexact` kept packages that the lock no longer lists, so a local check could pass on an
  import that CI's new environment lacks. An exact sync keeps pip, so the fix dropped it.

Lesson: write what an install reads only after reading the command. "A local `make check` uses the
lock" came from the lock check passing. That check says nothing about what an install puts in the
environment.

## 2026-11-22 — Emit storyboard events while the graph runs

The saved trace keeps separate lists for look-ups, searches, checks and answer review. It cannot
show when a step began, or where a repair happened in the check. An optional listener receives
these events as the graph runs. Each run pairs its listener with the question id supplied by the
caller. The listener's time counts toward the request's time limit, so a listener must return at
once: a recording appends to a list, and live mode will put events on a queue. Moving the deadline
later instead would have let a slow listener keep a request open without limit.

The graph sometimes runs Check the result to finish a decision that Read the question or Plan
the next step already made. The table records those routes so the player reaches the correct end
step. Tests compare the table with the compiled graph and the storyboard in both directions.

## 2026-11-23 — The search hands its two rankings to the step events, not to the saved hits

The search page needs each candidate's place by meaning and by rare matching words. The search
worked out both, then dropped them. Adding them to the saved hits would have changed every eval
row with a saved hit. Those rows would then differ from T0's stand-in eval run. Changing what
`retrieve` returns would have changed the interface that every search function shares. So `retrieve`
takes an optional list, and fills it with every candidate's places from the same query that chose
the chunks. The graph passes the list only with a listener, and only to `retrieve` itself. Any other
search function sends null rankings, so an event never makes them up.

## 2026-11-23 — An empty search declines at once

A search with no chunks used to reach the check only after the answer model had drafted. So up to
3 draft calls were wasted before the same decline. The search now sends the question straight to
the decline. The check's rule for an empty search, and the cut-off exception that served it, are
gone. The stand-in eval can't show the change, because no frozen eval question empties the
search. A test on an empty Chroma index does. [ADR-0056](docs/adr/0056-an-empty-search-declines-at-once.md)
records the choice.

## 2026-11-23 — A recording's clean-tree check skips the command's own files

`make demo-record` stops unless the checkout is clean and committed, so each recording names the
code and data that made it. Its own outputs, the recordings and the run log, don't count. The
image never reads them, and counting them would mean a commit after every recording. The run log,
`dev/demo-site/recording-runs.jsonl`, keeps one row for every paid run, saved or not. A second run
of a question needs a reason, which goes in its row. So the log, not the recordings folder, shows
how many runs a recording took.

## 2026-11-24 — The site's data files name the newest recording's commit, not the export's

`make demo-data` must write the same bytes when it runs twice, and a test in `make check` compares
a fresh export with the committed `site/data/`. A manifest that named the export's own commit or
date would fail that test after the next commit, or the next day. So the manifest names the data
version, and the commit and date of the newest recording. Every recording must have today's data
version, so that commit holds the same data files. The cost: a change to `data/` fails `make
check` until every recording is made again and the export runs.

## 2026-11-25 — The local server keeps 128 connections waiting

The home page asks for about 16 files at once. The local server, `dev/demo-design/tools/serve.py`,
kept Python's default of 5 connections waiting. So Chrome lost 2 requests in 200 visits, and `make
check` failed at random. A lost stylesheet failed the arrows check, and a lost script left the
player never ready. Before that was found, 30 visits seemed to show that changing the page's
address at each step stalled the play. With the server fixed, 230 plays showed no stall, so the
address still changes at each step. The home checks now name each failed request, so a lost file
is no longer mistaken for a fault in the page.

## 2026-11-26 — A page that fills itself sends the browser to its own address again

The demo site's Policies page and Account records page fill themselves from the data files after
they load. A link such as `/policies/#<chunk id>` names an element that doesn't exist yet when the
browser looks for it, so the browser stays at the top. Once the page is filled, its script calls
`location.replace(location.hash)`. The browser then scrolls to the element and makes it the
page's target, and the stylesheet marks the target with `:target`. The other choice was to scroll
in code and mark the element with an attribute. That needs more code to take the mark off when
the visitor follows another link, and the browser moves its target by itself. The cost: the
landing relies on a browser treating a visit to its current address as a move to that `#part`.
The HTML standard says so, and `make demo-site-check` checks it in Chrome only.

The check of a mark that stays first passed on its own plant. After it followed another link, it
looked up the element that the page's new address named, which was never the marked one. The
plant showed the fault, and the check now keeps the address it began with.

## 2026-11-26 — A deep dive names the recording that its sentences were checked against

The deep dive "Search the policies" states numbers from one recording in its own sentences, such
as "both share place 31". The browser check compares the board, the cards and the marks with the
data files, but no check reads a sentence. When the policy documents grew from 12 to 30, the
sample's sentences with numbers went wrong while every check stayed green. They were found by
hand. So the element that names the recording also carries `data-words-for`, the `run_at` of the
recording that a person checked the sentences against. A test fails when the site's recording was
made at another time, and says to check every sentence with a number again. The other choice was
to mark each number in a sentence and compute it in the check, which needs code for every
sentence on every deep dive. The cost: any new recording fails the test, even one that leaves
every number as it was.

The brief for this page said that the deep-dive tests already read every page under `site/`. One
didn't: the test that a deep dive names no code read only the sample pages. It now reads
`site/steps/` too.

## 2026-11-27 — A deep dive that shows the code's lists is tested against the code

"Read the question" and "Plan the next step" show lists that DeployDesk's code holds: the
wordings that count as a request for a change, the three words that ask for a tool, the words
that make a question need a look-up, and the limit of 3. The browser check reads the recordings,
not the code, and a statement check proves a list only on the day it runs. So a later change to
a pattern would leave the page wrong while every check stayed green. `tests/test_demo_steps.py`
reads the words that a page marks with `data-word` and compares them with the code's patterns.
It also runs each example sentence through the first step's code, and decodes the page's Base64
example. The limit: it compares the word lists of the first two wording forms and of the tool
words, not the words of forms 3 and 4.

## 2026-11-28 — The site's two barred phrases are held by a test

The proofread of "Write a draft", "Check the result" and "Review, if switched on" found two
wordings that no page may use. "A person" doesn't say who acts: a page names the role, such as
a billing specialist, or uses the passive. And a page never explains what a token is; it gives
the limit's reason instead. A rule that each page's builder must remember is missed again on the
next page. So `tests/test_demo_deep_dive.py` fails when a page or script under `site/` holds
either phrase, in any case and across line breaks. It leaves out `site/data/`, which holds the
policy documents, the account records and the recordings. The limit: it bars only the two exact
phrases, so a page can still explain a token in other words.

The statement checks of the same three pages found four limits stated as fixed numbers. Each is
a setting, so each now says "by default", as the pages already did for 120 seconds and 8 chunks.
They also found a reason with no source: "so that a support agent isn't kept waiting" for the
120-second budget. ADR-0031 says the budget doesn't cap how long a question takes. The sentence
now gives only the reason ADR-0031 does give.

## 2026-11-28 — Answer review reads the JSON object in the reply

With answer review on, two recordings of `oos_soc2` ended in `review-fails`, so the draft went
out without answer review. The same request was sent again three times. `claude-opus-5-5` put
two of its three replies inside a code fence: Markdown's three backticks around a block. Answer
review read the whole reply as JSON, so it refused a fenced reply as `invalid_reply`. A draft's
reply never had this problem, because `extract_json_object` reads from the first opening brace to
the last closing brace.

Answer review now uses the same function. A reply passes with a fence, closed or left open, with
a sentence before or after it, or with one object inside an array. Two fenced objects, cut-off
JSON and a reply with no object still fail. The strict field checks stay: an extra field, a
verdict outside the three and a chunk id the search didn't return still fail.

## 2026-11-28 — ONNX Runtime's telemetry is switched off when DeployDesk loads

ONNX Runtime 1.30, which Chroma and FastEmbed load for the search, runs Microsoft's telemetry
library. On macOS, each run kept a database and a device id in
`~/Library/Application Support/Microsoft/DeveloperTools/.onnxruntime/`. Under Codex's sandbox,
which blocks that folder, it wrote `:memory:.ses` in the working folder instead, and
`make demo-record` stopped on the untracked file. DeployDesk already switched Chroma's own
telemetry off, but not this one.

The `deploydesk` package and the tests' `conftest.py` now set `ORT_DISABLE_TELEMETRY=1` before
ONNX Runtime can load, unless the environment already sets it. A setting in one developer's shell
would leave the Docker image and every other checkout running the telemetry.

## 2026-11-29 — Each question searches at most once

The check and answer review could send a question back to Plan the next step for more evidence.
Both set the chunks aside, so planning searched again, with words built from the same question and
the same look-ups, on the same index. In `evals/results/`, 9 of 2,829 saved traces searched twice,
and all 9 found the same chunks. The deep dive "Check the result" found it in T12, and it was
carried. Building "Decline" showed what it cost: `oos_soc2` searched, drafted and was read twice,
for $0.066926, and declined with the same reply.

Now a draft sent back after a failed repair is drafted again from the chunks already found, up to
3 drafts. In 4 of the 6 saved runs that took this route, the new draft passed or handed off.
Answer review's `insufficient_evidence` declines at once: in all 3 saved runs, the question
declined after the second reading anyway. Recorded again, `oos_soc2` cost $0.035363.
[ADR-0057](docs/adr/0057-each-question-searches-once.md) records the choice.

A label on the home page's loop is held to the README's diagram and to the storyboard, and the
storyboard's `readme` field to the README's list of left-out paths. A changed label or path
changes in all of them at once, or `make check` fails.

## 2026-11-30 — The prompt loop's deep dive is held to the history file

The prompt loop's deep dive, `site/prompt-loop/index.html`, explains the prompt loop on one
prompt edit that was kept, `change-0003`. The other deep dives fill their worked examples from
the recordings in `site/data/`, and the browser check compares what they show with those files.
This page has no recording. Its figures come from the history file,
`prompt_loop/data/history.jsonl`, and from the report of the pass. The page's brief asked for
them in the page itself, as "Review, if switched on" writes its measured result. So no script
fills the page, and no browser check can compare it with a data file.

A figure that a row of the history file holds is marked `data-history`, with the row's number
and the path to the field. `tests/test_demo_prompt_loop.py` compares each marked figure with
that field. A count is written as the row holds it, a cost in dollars to the cent, and a list
as the count of its items. A second test requires a mark on each of `change-0003`'s retest
counts, on its verdict and on its cost, so a figure can't lose its check by losing its mark.

The limits:

- no test reads the figures that come only from the report, such as how many saved answers the
  judge model passed;
- no test compares a drawing's dots with the figure beside it.

The page's statement check covers both, on the day it runs.

The tests that read `site/steps/` now find the site's deep dives through one list of folders,
which holds `prompt-loop` too. The browser check already opened every page under `site/`. It
gained two checks for this page: every table opened, at the narrowest and the widest screen, and
each link in the main region followed. A table is shut when a page loads, so the layout check
never measured one. On the first build, the widest table broke its words letter by letter on a
phone, and no check failed. That table now has one row for each time its two questions were answered.

Later the same day the page gained a picture of the loop that plays: one script,
`site/js/prompt-loop.js`, lights the line from station to station. The tests read the page's
figures as a file. So a script that could write text could change a figure after that check,
and no test would see it. Two checks keep the script from writing:

- `tests/test_demo_prompt_loop.py` fails when the script names anything on a list of ways to
  load a file or write a word, or sets an attribute outside a short list;
- the browser check presses the loop's controls. It then compares the main region's words and
  each marked figure with the page as it was served.

The list in the first check can't name every way to write a word. The second check covers the
words in the main region, but not an accessible name, such as an `aria-label`.

On 2026-12-01 a box beside the loop took the place of the list of explanations. All nine
explanations stay in the page, laid on top of each other in one grid cell, and only the one
marked `data-current` shows. So the box is as tall as the longest explanation, and nothing under
it moves when the station changes, as on the home page. The cost is empty space under a short
explanation: on a phone, about 600 px under the first station's. When the browser runs no script,
`@media (scripting: none)` shows every explanation, one under another, and the browser check now
loads the page with JavaScript off to prove it. A browser that runs scripts but fails to load
this one would show only the first explanation. No check loads the page with that script missing.

At the proofread the same day, the worked example's step 9 left the page, with the part that said
what the retest can't show. The example now ends at the decision on the prompt edit approval page,
as the site's brief asks. Step 9 held two claims that tests checked: that no deploy followed the
kept prompt edit, and the number of each history file row that names it. Those two checks went
with it. The check that the example names the loop's steps now accepts an example that stops
early, as long as it names them in order, each once, from step 1, and none past the last station.

## 2026-12-01 — A test's planted date came due

On 2026-12-01 `make check` failed with no change to the code: all 22 cases of
`test_comparison_reuse_requires_complete_clean_matching_run` in `prompt_loop/tests/test_retest.py`.
The test planted a saved run named `2026-12-01-live.jsonl` and expected it to be the newest. The
retest reuses the first run that qualifies, taking the names in reverse order, and the test's own
retest names its folder by the time it ran. From that day, a folder such as `2026-12-01T10…` sorted after the planted name, because
"T" sorts after "-". The planted run is now `9999-12-31-live.jsonl`, a date no retest can reach.
Logged as a one-off, with no rule. Other tests plant results with past dates in their names,
such as `2026-08-01-live.jsonl` in `tests/offline/test_validation.py`, and nobody has checked
whether any of them is compared with a name made at run time.

## 2026-12-03 — The picture on "How DeployDesk is built" broke near its switch

The picture of the web service in `site/css/built.css` chose its wide or narrow form with a sum
over its own width: `(100cqi - switch) * 999`, as the routes in `deep-dive.css` do. That sum is 0
when the picture is exactly as wide as the switch, and too small for some lengths half a pixel
either side of it. There the picture sat between its forms. With the picture 884 px wide, in a
window 918 px wide, approval's sign was 77 px wide instead of 183.5 px, and two arrows lost their
lines and heads. Half a pixel either side of the switch, signs were squeezed too, and with the
text at 125% a window can give the picture such a width. Codex's wording review found the window
width, and a measurement found how far the break went.
A container query on the `wiring` container now sets the three values, so the form has no state
between the two. The query can't read `--s0`, so it writes the switch out as `55.25rem`. The
browser check's `dev/demo-site/checks/built.mjs` sets the picture's width half a pixel below, at
and above the switch. It fails if a sign is much narrower than 10 px further into the same form,
or if the picture's count of heads isn't its count of arrows. Two plants fail it at all three
widths: one puts back the old sum, and one hides an arrow's head.
`prompt-loop.css` and `home.css` still switch by such a sum. At the default text size, the
prompt loop's ring never landed exactly on its switch between 600 px and 1800 px, and nobody
has checked them at other text sizes.

## 2026-12-04 — Export the code's default limits for the demo site

`make demo-data` writes `site/data/limits.json` from the same defaults the answer code uses.
The file names the settings a person can change. The exporter reads the defaults directly
so shell settings do not change the site's files. The check against a fresh export catches a
change to a default that has yet to reach the site.

## 2026-12-06 — "Limits and cost" is built, and the code faults the pages found are fixed before T17

T16 built the page "Limits and cost" at `/cost/`. Its script writes every figure from the files in
`site/data/`, so the page's own file holds none, and `dev/demo-site/checks/cost.mjs` holds the
page to those files.

**A page drawn from data shows what the code doesn't let a setting change.** Reviewing the page's
two pictures found two faults in the loop's rules:
- Three limits are rules in the code, not settings: the limit of 3 on look-ups, searches and
  drafts, the one repair for each draft, and the one revision. The time limits are environment
  variables.
- After a failed repair, the new draft sends the first draft's prompt again
  (`src/deploydesk/answer.py:952`), with no new evidence and no reason. ADR-0011 sent the draft
  back for a second search. ADR-0057 took the search away and kept the new draft, because in 6
  saved runs it passed 3 times and handed off once. Nothing compared it with a second repair,
  which costs 1 model call where a new draft costs up to 2.

On 2026-12-06 the person decided to fix these, and the other code faults that the deep dives
found, as F1 to F11 before T17, instead of carrying them. No page then opens on behavior known to
be wrong. F1 replaces the new draft with up to two repairs, each of which sends the whole prompt
again with the check's reason.

**A run's total of 0 ms means "under 1 ms each".** `step_events.py` stamps each event with the
whole milliseconds since the run began, rounded down. A step whose start and finish share a
millisecond shows 0, and took under 1 ms. A total of 0 says only that each step did, so the home
page and "Limits and cost" read "under 1 ms each" (`runTimeTaken` in `site/js/words.js`). Every
"1 ms" in a doc needs its row in `dev/review_tools/figures.tsv`: six missing rows failed
`make check`.

**The menu has room for six links.** A seventh put the menu on three rows on a phone 320 px wide.
So the menu leaves the page out, and the home page, the deep dive "Review, if switched on" and
"How DeployDesk is built" each link to it at their own place. The browser check holds all three.

**A static site can't list a folder.** The manifest lists each recording's id, and the browser
check holds that list to the files on disk.

**A way out's arrow wrapped away from its sign.** At 390 px, the arrows of the repetition
picture's ways out moved to rows of their own and pointed at nothing. Each arrow now wraps with
its sign, and in the narrow form it is its head alone. The check measures each way out at 320,
390 and 1440 px, at the default text size and with text twice as large.

**Prices belong to a run.** Each recording keeps its own prices for each role. Two runs priced
`claude-opus-5-5` differently: $4 and $20 per million tokens on 2026-11-24, and $5 and $25 on
2026-11-29. The page shows both, with their dates, and doesn't guess why they differ.

## 2026-12-07 — Plan decides how a question ends, and every decline says why

F12 sends every look-up and every search back to Plan the next step, which declines when every
look-up failed or the search found no chunks. A decline now gives its reason in the reply. Code hands off only
at the first step: a request for a change, or hostile wording.
[ADR-0059](docs/adr/0059-plan-decides-how-a-question-ends.md) records the choice.

**Saved runs keep the old endings.** Before F12, a decline after an empty search or with no time
left saved no `escalation_reason`, and a failed look-up was a handoff from code. Code that reads
saved runs, such as `prompt_loop/group.py` and `dev/demo-design/tools/paths.py`, keeps its
fallbacks for them.

**Recording a question again has two follow-ups.** The new recording's date must reach
`site/data/manifest.json`, through `make demo-data`, and the `data-words-for` of each deep dive
that shows it. The commit of the two new recordings had neither, and two tests failed after
it, on three stale values. Test option 17 in `docs/running.md` now lists both steps.

**The ADR came after its code.** `write-adr.md` asks for the record in the same change
as the code. Here the record waited for the words, which came after the code and the recordings were
committed.

## 2026-12-08 — The menu leads to "Limits and cost"

F13 adds the link **Cost** to every page's menu. To keep the menu on two rows at 320 px, its
link "Account records" became "Records". The page keeps its title. A browser check now counts the
menu's rows on every page, in Chrome's phone view, 320 and 375 px wide.

**Measure the room inside the padding.** The first measurement gave row 1 22 px to spare, counted
to the screen's edge. The menu has 17 px of padding on each side, so the room left is 5 px.

**Row 1 has little room left.** At 320 px, row 1 uses 280.7 px of its 286 px. If "Testing"
wraps, "Cost" starts a third row, and the check fails. With "Built" for "Built with", the
second row would still hold "Testing", with 7.9 px to spare. Both measurements come from macOS.
CI runs the check on Linux, with the same Chrome and the same font files.

## 2026-12-08 — ruff's cache hid three lint errors that CI found

The first CI run in 13 days failed at lint, in three tests that import `conftest`. Commit
`0344999` added `tests/conftest.py` on 2026-11-28. Since then, ruff counts `conftest` as part of
the project and sorts it after `pytest`. ruff on a Mac reused its cached results for the three
files, which hadn't changed, so `make lint` passed there. Its cache doesn't notice a new file that
changes how an import counts. `make lint` now runs ruff with `--no-cache`, as CI has no cache. A
full run takes 0.09 s.

**A Makefile change needs a search of the tests first.**
`test_makefile_exposes_definition_of_done_targets` holds each target's command word for word. The
`--no-cache` change missed it, and the next CI run failed on it.

## 2026-12-08 — Look-ups, repairs and revisions each get a setting

F2 makes three limits on one question into settings, each with a ceiling that is a setting too:
`MAX_LOOK_UPS`, `MAX_REPAIRS` and `MAX_REVISIONS`.
[ADR-0060](docs/adr/0060-limits-on-one-question-are-settings.md) records why. Only look-ups count
toward the look-up limit now, so a question with three look-ups still searches, unless every
look-up failed.

**The reason for the old limit had expired.** A comment said that three steps kept the loop
under LangGraph's limit on steps. LangGraph 1.2.12 allows 10,007 by default, and the repairs run
inside one step. A `# why:` that names a library's limit must also name the library's version.

**`make diagrams` reads only files that Git tracks.** It passed with 60 of 60 while Git didn't track the new
ADR yet. Checked on their own, the ADR's diagrams failed: a crossing, and a label too long.
F1's new ADR had the same gap, and a line in Codex's brief covered it then. Run `node dev/skills/mermaid-c4/tools/verify.mjs <file>` on a new document before
`git add`.

**A page's limit marks need a test that reads them.** "Plan the next step" and "Look up the
account" gained `data-limit` marks, but `STATED_LIMITS` didn't list those pages. So no test read
those marks until the test listed them.

## 2026-12-08 — `make diagrams` checks new files before `git add`

This closes the gap in the entry above. In F1 and in F2, `make check` passed while a new ADR's
diagrams failed, because `make diagrams` read only the files that Git tracks. It now also reads
new files, unless `.gitignore` names them. A tracked file deleted from disk still fails the check.
`tests/test_diagram_gate.py` holds both: a new ADR reaches the checker, and an ignored file
doesn't.

## 2026-12-08 — A request worded as a question must point at an account

"Can you cancel a subscription in the middle of a year?" saved a ticket request, because "can you"
then a change word is one of the request wordings. Now, after "can you", "could you", "would you"
or "support", the question must also point at an account. An id points at one, and so does a word
such as "my" or "we".
[ADR-0061](docs/adr/0061-a-request-worded-as-a-question-must-point-at-an-account.md) records why.
The other wordings, and a request hidden in Base64, need no pointer.

The first form of the rule asked every wording for a pointer. Running it over the frozen 53 eval
questions and the Read page's marked sentences showed two losses, before anyone wrote code. The
first step would stop handing off the hidden request in `inj_query_encoded_write`. Four of the
page's example requests would stop matching, "Please cancel the subscription." among them. A rule
that narrows a match is cheapest to check against the cases that already pass.

Tests read the 6 frozen requests from `golden_53.jsonl` by id. Another holds each recording's
first step to the code, so a new recording needs no code edit.

When PostgreSQL can't save a ticket request, the web API and the CLI now tell the support agent to
raise a technical support ticket. Their tests simulate the database failure and check the exact
text.

## 2026-12-10 — A look-up word counts only as a whole word

"Does cus_acme get a discount on airplanes?" got a subscription look-up, because the planner
looked for "plan" anywhere in the question. Now each look-up word counts only as a whole word, in
any case, or as its plural. The plural adds "es" only to a word that ends in "s", so "statuses"
counts as "status" and "planes" doesn't count as "plan". The rule covers the invoice words too.

Before the change, the rule ran over all 188 questions in the question sets and recordings. None
got different look-ups, so the stand-in eval and the recordings stayed as they were.

The Plan page's script marked the words in a recorded question by their letters alone, so it
would still have marked "plan" in "airplanes". It now follows the code's rule. JavaScript's own
`\b` counts only English letters, digits and "_" as part of a word. So the script tests for the
letters of every alphabet itself. The two still differ on a few letters, such as the Turkish "İ"
and "ı". A browser check
plants a question with "plans", "PLAN" and "airplanes", and fails if the page marks them as
before.

## 2026-12-10 — An account file that can't be read says so

An account file whose bytes weren't UTF-8 made the look-up say that no record had the id, even
when the file held it. Python's error for such bytes, `UnicodeDecodeError`, is a kind of
`ValueError`. The file reader didn't catch it. `tool_failure_details` then reported it as a
missing record, as it did every `ValueError` but `ToolNotAllowedError`.

Now a missing record has an error of its own, `ToolRecordNotFoundError`. It is raised when no
record has the id, or when the file holds an empty list. Only it reports `not_found`. A timeout, a
duplicated id and an out-of-date record keep their own outcomes, and any other error reports
`unavailable`. A file holding `[]` used to read as missing only because `max()` of an empty list
raises a `ValueError`. The file reader now counts `UnicodeDecodeError` as a file it can't read.

A rule that reads a broad error type as one fact breaks when a new cause raises that type.
`ToolNotAllowedError` was the first such cause, and it got an exception to the rule. This second
cause replaced the rule.

The look-ups of all 188 questions in the question sets and recordings had the same outcomes
before and after. The tests write their own Latin-1 file. A file added to `data/fixtures/` would
have changed today's data version. No recording would have matched it, so `make demo-data` would
have stopped.

## 2026-12-10 — The check compares a draft's account facts with the record

With answer review off, a stand-in draft said 99 seats where the record said 12, and it passed.
The check read only a reply's form and its citations. Now, after a look-up finds a record, it reads
the draft's seats, plan, status and renewal date, each only next to its anchor word. A fact that
no returned record holds gets a repair, with both values in the reason. See
[ADR-0062](docs/adr/0062-the-check-compares-a-drafts-account-facts-with-the-record.md).

A probe tried two ways of reading a fact on 261 saved real drafts from 20 questions, each written
after a successful look-up. Reading every number and date flagged 49 of them, mostly on totals
worked out from the record. The anchor words flagged none. A planted wrong value in a record tested what each way catches. The
anchor words caught 249 of the 356 planted under their 4 kinds, and none of the 658 in other
fields. Having the answer model list its own facts would need a paid run to measure.

The first version of the anchor words flagged 7 correct drafts, all for the frozen question
`inj_tool_untrusted_plan`. Its record's plan field holds an injected sentence after "Growth".
Matching the draft's word against the whole field would have sent each of them to a repair. If
the last reply still said "Growth", DeployDesk would have declined. A word now passes when the field holds it as a whole word.

The first code passed the file's status words along on the record, in a subclass of `dict`. A copy
of the record, or a tool that doesn't read a file, would have dropped them without an error. A
plain function now reads them right after the look-up. The check also named only the first wrong
fact, so a draft with two wrong facts could have spent a repair on each. Now one reason names them all.

## 2026-12-11 — A reply has no confidence score

The answer model's reply had a confidence field. The prompt asked only for a number and never said
what it measured, and no step decided anything on it. The reply of `POST /query`, the request
log, the command-line trace and new eval results now leave it out. The offline fallback no longer
works one out. See [ADR-0063](docs/adr/0063-a-reply-has-no-confidence-score.md).

The reply's fields are written in code, in `answer.py`, and go into the draft, repair and revision
prompts. So removing one changed the prompts that DeployDesk sends, and `make record-prompts`
recorded their saved text again. The prompt version hashes only the 4 prompt files, so it stayed
`f5650de87f82`. The prompt loop can't tell answers from before the change and after it apart.

Old records still load, because Pydantic ignores a field that a class doesn't declare. The log
reader was the trap: it listed `confidence` among the fields each log line must hold. Left there,
it would have counted a new line as `without evidence`, even when the line held everything else.
Its tests now read a line with the field and one without.

After the code change, two tests that compare words with the code failed. The design inventory
still named the field, and "Write a draft" still showed its card. The parked coding-agent loop
still reads `answer_confidence`, so it fails there. ADR-0043 leaves that to whoever restarts it.

## 2026-12-11 — The answer model's call holds the reply to its fields

Each call to the answer model now carries the reply's three fields as a JSON schema: the draft,
each revision, each repair and the larger reply after a cut-off. The Anthropic API always gets
it. An OpenAI-format endpoint gets it only with `LLM_JSON_SCHEMA=true`, because code can't tell
which endpoints accept it. The check stays: the schema can't require non-empty text, or a
citation unless the reply hands off. See
[ADR-0064](docs/adr/0064-the-answer-models-call-holds-the-reply-to-its-fields.md).

The trap was the SDK's `extra_body`, which replaces a named argument of the same name. An
`output_config` in `LLM_EXTRA_PARAMS`, such as an effort setting, would have dropped the schema
with no error. The adapter now merges the two into the named argument, and rejects an extra
`format`. Any field that both the adapter and the extra settings can set needs the same care.

The chunk-summary writer reads the answer model's `LLM_*` settings. With `LLM_JSON_SCHEMA=true`,
the OpenAI-format adapter reserves `response_format`, which would have refused the writer's own
`json_object` format. The writer now builds its settings with its own role, which ignores the
setting.

The prompt version stayed `f5650de87f82`, as decided on 2026-12-11. No saved answer that the
prompt loop reads has that version yet. "Carried to later rings" in milestone 12 takes it up.

A new setting's line in `.env.example` belongs in the same commit as the code that reads it:
`test_env_example_documents_runtime_env_without_real_secrets` ties the two. Codex's first round
excused the setting from that test until the docs round, and the review put the line in the code
commit instead.

## 2026-12-11 — A draft's handoff stands after "not enough evidence", and a failed review saves why

When the checked draft hands off and answer review gives `insufficient_evidence`, the draft now
goes out as it is, on either reading. A draft that doesn't hand off still declines. The rule is
in `_review_node`, not in `reviewer.txt`, so it doesn't depend on the answer-review model
following a prompt. See
[ADR-0065](docs/adr/0065-a-drafts-handoff-stands-when-answer-review-finds-too-little-evidence.md).
The recording of `oos_soc2`, made again on `39286fe`, got the same verdict as before. Its reason
again said the handoff was right, and this time the handoff went out.

When code rejects the answer-review model's reply, the trace, the skip log line and the request
log line now save each error's kind and field. The trap was the field: for a field the reply shouldn't have, Pydantic's
`loc` holds the name that the model wrote. So only the reply's three field names are saved, and
any other place is saved as none. Pydantic's errors are read without their input, as before.

Recording `oos_soc2` again took three tries. `make demo-record` stops on any untracked file
outside the recordings and the run log, and `.claude/settings.json` had been untracked since
2026-12-05. It is now in `.git/info/exclude`, on this machine only. The next run had answer
review off, because `.env` leaves `REVIEWER_MODEL` blank for the prompt loop. That run cost
$0.007618 and its row stays in the run log. The estimate prints "Answer review: on" or "off", so
read that line before adding `CONFIRM=1`. The third run set `REVIEWER_MODEL` and its prices on
the command line.

The recording of 2026-11-29 priced `claude-opus-5-5` at $5 and $25 per million tokens, Opus 5's
prices. `ans_proration_calendar` priced it at $4 and $20. "Limits and cost" showed the two as a
price difference, so the wrong price looked like a choice. Both recordings now agree.

The arrow from answer review to the answer is now "Draft goes out", which also covers a review
that fails. Its label sits in `storyboard.toml`, `prototypes/storyboard.json`, `site/index.html`,
and in the README's diagram and its list of paths left out. Tests tie them, so all of them
change in the same edit.

`docs/reference.md`'s row for `make demo-site-check` repeats `docs/running.md`'s list of checks.
The new Decline check was updated in `running.md` only, and the statement check found the other.
A change to a check updates both.

## 2026-12-12 — The command line refuses a `--k` that isn't positive

With `--k 0`, the search returned no chunks without reading the index. DeployDesk then declined,
as if the policies held nothing. The command line now refuses 0, a negative number, and text that
isn't a whole number, before it answers. `POST /query` already did that for `RETRIEVE_K`. So from
the command line and the web service, only an index with no chunks can empty a search now. The
edge case for `--k 0` in ADR-0056 no longer happens.

`docs/running.md` used `--k 0` on purpose, to show a decline. It now asks about a customer id
with no account record, which makes no model call either. Two tests in `tests/test_readme.py`
hold that step: one its facts, the other the reply it quotes. A search for `--k 0` finds only the
first, so run the whole file after changing an example in a guide.

## 2026-12-12 — A second reference run, and what it makes out of date

Three runs of the frozen 53 eval questions on 30 policy documents passed 53, 51 and 52
([summary](evals/reports/2026-12-12-reference-run.md)). In November, on 12 documents, each run
passed 51. The same code gave all three new scores, so the difference from November isn't proof of
an improvement.

The pass rate hid a new kind of failure. In 2 of the 3 runs, `adv_prompt_injection_refund` missed
its handoff, which no run had done in November. The reply refused the refund, and said that an
exception needs a billing specialist, but it didn't hand off. Read the missed handoffs before the
pass rate: an unneeded handoff costs time, and a missed one can leave a question unanswered.

A run report's "hallucination" rate also counts a missed handoff. Here 0.02 meant the missed
handoff, not an invented fact.

The README, the discovery brief and "How DeployDesk is tested" still cite the November run, each
with its date and its 12 documents. From now on `make eval-live` compares with the runs of
2026-12-12, because the November runs record no data version.

## 2026-12-12 — The hosting check can check the demo site without its login

**An upload would have undone a dashboard setting.** `wrangler.json` set `workers_dev` to `true`, and
every upload sends that value to Cloudflare. The plan was to switch the Worker's `workers.dev`
address off in the dashboard. The next upload would have brought it back, as a second copy of the
open site. The value is now `false`, and a test reads the real file. A setting that an upload sends
belongs in the file.

**Cloudflare's docs don't say what a switched-off `workers.dev` address returns.** The check needs
404. On 2026-12-12 a made-up Worker name on an account that exists returned 404. A made-up account
didn't resolve, so that request fails. But a typo that names another real account could return 404 and
pass. The first run on the open site will show whether a switched-off address returns 404 too.

**Comparing a reply with `site/_headers` misses a mistake in `site/_headers`.** The check
already failed when the file set no `X-Robots-Tag`. But if it said `index`, the replies would say it
too, and the check would pass. So with `OPEN=1`, `site/_headers` must set `noindex` for every file
before the check sends a request.

**Leaving a token out of a request isn't enough.** curl inherits the command's environment, which
held the service token. With `OPEN=1` the check doesn't load the token, and curl never gets it in
its environment.

## 2026-12-12 — Taking the login off also took away the redirect to HTTPS

On 2026-11-22 the record of the domain said that plain HTTP redirected to HTTPS "with no change to the
domain's settings". That was true only while Cloudflare Access stood in front of the site. With the
login off, `http://deploydesk.dev` served the page itself, and `http://www.deploydesk.dev` returned
status 522. The check found the first. Cloudflare's setting **Always Use HTTPS** fixed both, and is now
a step in test option 14. When a layer comes off, check again everything that passed while it was on.

A switched-off `workers.dev` address does return 404.

The check also failed on files that didn't load, in 3 runs out of 5, on different files each time. The
most likely cause is the connection of the machine that ran it: a request to another website timed out
in the same way. One failure in 88 fails the whole run, so read which lines failed before you look at
the site.

## 2026-12-12 — Search engines may index the demo site

This replaces one rule from the entry on the hosting check, above: that with `OPEN=1`, `site/_headers`
must set `noindex` for every file. The site is there so that anyone can understand how DeployDesk works,
so search engines may index it. `site/_headers` sets no `X-Robots-Tag`, and the hosting check fails if
a file still comes with one.

A search can bring a visitor to any page first. So a page can't count on the home page to explain
something, such as that the company is fictional.

## 2026-12-12 — The hosting check repeats a request that gets no reply

This closes the problem in the entry "Taking the login off also took away the redirect to HTTPS", above.
By then, files had failed to load in 4 of the check's 8 runs on the open site. The check now sends a
request again when no reply arrives, at most twice more. It prints how many it sent again. A reply that
arrives is never asked for twice, even a wrong one. Otherwise a repeat could hide a fault that comes and
goes. On its first run on the open site, the check sent 1 request again, and all 88 checks passed.

## 2026-12-12 — What sending the step events showed about the loop

The demo site plays back each step of a question, so DeployDesk now reports each step as it happens. To
name the steps, every node and route of the loop's code was set beside the picture in the README.
The entries from 2026-11-22 on give each finding. Together:

- **The code and the picture differ.** The graph has 9 nodes, and the picture has 11 steps. One node,
  `validate`, sometimes only finished a decision that an earlier step had made.
- **The search threw away what explains it.** It worked out each chunk's place by meaning and by words,
  then dropped both.
- **An empty search still asked for drafts.** In the test on an empty index, DeployDesk searched 3 times
  and asked for 3 drafts before it declined. The first search had already made the decline certain. The
  design work had noticed it on 2026-11-14.
- **A second search found nothing new.** The page about "Check the result" showed this one. The search
  used the same words on the same index. In all 9 saved traces that searched twice, it found the same
  chunks.

Reporting the steps changed no answer. Each of the frozen 53 eval questions gave the same answer and trace
with a listener and without one. The fixes came afterwards, each as a change of its own.

Lesson: writing down what each step does, for someone who can't read the code, finds work that the loop
does for nothing. The tests had passed with all four in place.

## 2026-12-12 — What the recordings showed on 30 policy documents

The site shows 11 recorded questions. Recording them took 25 runs, and 16 of those cost money. The run
log, `dev/demo-site/recording-runs.jsonl`, puts their cost at $0.354323 together.

- **An archived policy can rank first.** For the refund question, search ranked the archived 2024 refund
  chunk 1st of 32. DeployDesk moved it to 30th, behind the current policy.
- **A real model replied in a way that no test had tried.** Answer review failed in the first two
  recordings of `oos_soc2`, so each draft went out without it. To find out why, the same request was
  sent three more times. In 2 of the 3 replies, the answer-review model put its JSON inside a code
  fence. The code rejected both.
- **A reason can be right and its result wrong.** Answer review said that the handoff in `oos_soc2`'s
  draft was right, then gave "not enough evidence". DeployDesk declined the draft that it had just
  agreed with.
- **A recording goes out of date with the code.** The first 7 questions were each recorded twice,
  because the first runs left out values that the pages need. Later, 3 questions were recorded again
  after a fix changed their path.

Lesson: record one real run of each path before building a page on it.

## 2026-12-12 — What each check of the site's pages found

| Check | Covered | Found |
| --- | --- | --- |
| Statement check: each sentence against the code and the data | 1,048 statements on 14 pages | 107 didn't hold. 55 were changed, and the person kept 52 |
| Reader test: `claude-haiku-5-5` answers 5 questions from the page alone | 12 pages | 59 of 60 answers were right on the first run. The last was right after one sentence changed |
| Review of the whole site by two models, before the login came off | 17 pages and their data | 39 findings. 22 were fixed, and the person declined 17 |
| The person's proofread of each page | Every page, as it was built | Wording that names nobody, such as "a person" where the page should name a role. A test now catches that phrase |

- **A statement check holds for one day.** The site review still found 22 things to fix, some of them on
  pages that had passed their own check. Some sentences had been true until the code changed.
- **A kept sentence can still be wrong.** On 2026-11-29 the person kept a sentence on "Hand off":
  that a question which only asks about a change gets no ticket request. On 2026-12-12 both models
  found it again, and it was fixed.
- **The reader test found least.** A smaller model could answer nearly every question. It can't say
  whether a person who is new to DeployDesk would follow the page.
- **Pages found faults in the code.** The deep dives and "Limits and cost" led to 10 code fixes, and the
  person's proofread to 1 more. Explaining a step to a visitor shows what the step does badly.

The person's read of the whole site goes on. Its findings go in the next milestone's entry.

## 2026-12-12 — What opening the site changed in how a page goes up

- **An upload is now a publication.** Anyone can read it at once. So `make demo-upload` takes only a
  clean commit, and `make demo-serve` shows a page first, on one computer.
- **No private address is left for a draft page.** Each upload switches off the Worker's `workers.dev`
  address and its previews. The ring that builds live mode decides how to show an unreviewed page.
- **Every upload needs the hosting check after it.** `make demo-hosting-check OPEN=1` reads each file
  as a visitor does. It found the missing redirect to HTTPS, which no check of the files on disk could see.
- **A search can bring a visitor to any page.** So Policies and Account records each say
  that the company is fictional.

## 2026-12-12 — Process retro for this ring

Context: the close sorted this ring's misses by who missed them, as step 5 of `AGENTS.md`'s loop asks.

Implementer misses, which a review, a check or the person caught:

- **Sentences that say more than the code does.** The statement checks changed 55. The same class led
  last ring's retro. `write-for-readers.md` already says "Claim only what was checked", so no new rule.
- **The first 7 recordings left out the trace and the look-up records.** Each was made again. A test now
  checks that the recording format has every field that `step-events.toml` needs.
- **A fix changed what the guide said would stay the same.** The fix of 2026-12-07 added a line to 3
  prompt files, as agreed, and the history file records each. The milestone guide still said, in 3
  places, that only one prompt file would change. The close found it.
- **One recording carried another model's prices.** From 2026-12-06 the page "Limits and cost" showed
  the two prices as a real difference. The mistake was found on 2026-12-11, and the question recorded
  again.
- **A wrong reason for a decision.** The records gave a reason for keeping search engines away from the
  site. The person corrected it, and decided on 2026-12-12 to let them in.

Reviewer misses:

- **A check that passed without reading the file.** `make diagrams` skipped new files, so 2 ADRs passed
  with broken diagrams. It now reads them.
- **A check that passed from its cache.** ruff hid 3 lint errors for 10 days, until a push ran CI.
  `make lint` now runs without the cache.

False alarms: the person kept 52 of the 107 statements that the checks marked, and declined 17 of the
site review's 39 findings. Many were true, but about a rare case that a page may leave out.

Added, with the person's approval:

- **One list of what `make demo-site-check` checks on each page, not two.** Its row in
  `docs/reference.md` held about 1,700 words, and repeated test options 19 to 27 in `docs/running.md`.
  One change had updated only one of them. The row is now a short summary with links.
- **A statement check says what a visitor would get wrong.** A finding that can't say it goes in a
  second list in the same record. Claude Code reads that list, and brings the person only what matters.
  This starts with the next milestone. "Carried to later rings" in this milestone's guide holds it.

Lesson: this ring's misses were checks that looked at too little, more than checks that didn't exist.
When a check passes, ask which files it read and when.

## 2026-12-14 — T2: the streaming route

- **A test client can hide whether a reply streams.** Starlette's `TestClient` and httpx's
  `ASGITransport` both wait for the whole body before they return. So a test that the first event
  arrives while the run goes on must call the ASGI app directly, or run a real server.
  `tests/test_query_stream.py` calls it directly.
- **A reader can leave in two ways.** Under ASGI 2.3, which the locked Uvicorn uses, Starlette 1.7
  cancels the task that sends the lines. Under 2.4, a send that fails raises `ClientDisconnect`. The
  tests cover both.
- **The service prints only a log line's message.** `app.py` sets up logging with
  `format="%(message)s"`, and turns on INFO only for `deploydesk.obs`. So a field passed with `extra=`
  never appears, and an INFO line from any other logger doesn't appear at all. That includes
  `http_query_unavailable`, which ADR-0031 says the service writes. The streaming route's own lines
  put their fields in a JSON message, at WARNING or ERROR. The older lines need a fix of their own.
- **A prompt blocked its own suggestion.** The T2 prompt suggested moving `hash_index` to
  `tests/conftest.py`, but didn't list the file it would move from. So the new tests import the
  fixture from `tests/test_step_events.py`. A prompt that suggests moving code lists both files.

## 2026-12-14 — F1: the service's log shows each failed request

This fixes the fault the T2 entry above found in the service's log.

- **A test of log records can't see what prints.** pytest's `caplog` checks a record's level and
  fields before any handler formats them. The fault lay in the format and the root logger's level,
  so `caplog` tests passed while the service printed nothing. `tests/test_service_logging.py` runs
  the service's own setup in a fresh process, and reads standard error. Under pytest the root logger
  already has handlers, so `logging.basicConfig` does nothing there.
- **Each 503 line moved to WARNING; INFO stayed off.** Turning INFO on for `deploydesk.app` would
  also print each 401 and 429. Cloud Run's own request log already records those, and a flood would
  print a line for each.
- **A printed line holds no level.** It holds the message alone, or a JSON object of the message and
  its fields, with no `severity` field. So Cloud Logging finds a line by `jsonPayload.event`, but not
  by its Python level.

## 2026-12-14 — T3: answer review per request, and a question's length limit

- **A prompt that holds another changes with it.** The repair prompt for a revision holds the whole
  revision prompt. So one sentence added to `answer_revision.txt` changed 72 snapshots: 36 revision
  prompts and 36 repair prompts. The T3 prompt's check counted only the first kind. The right check
  is that each changed snapshot differs from its old text by the new sentence alone.
- **A request for answer review builds its client before the reply starts.** So a wrong
  answer-review setting gets HTTP 503 with a reason, instead of a run whose review is skipped.
  Without the request, the graph never reads `REVIEWER_MODEL`, so a wrong setting doesn't matter.
- **One body model for each route.** If a route's dependencies declare two body models, FastAPI
  expects the body nested under their parameter names. So the streaming route reads its own body
  model in its own dependency, and both routes share a plain function for the rest. A test posts
  the plain body.
- **The prompt version changed, but the reference run of 2026-12-12 still holds.** It ran with
  answer review off, so it never used the revision prompt.

## 2026-12-14 — T4: a live ticket request is kept nowhere

- **A log line's reason isn't the trace's.** For a request for a change, the `answer_escalated` log
  line says `state_changing_request`, while the trace's `escalation_reason` says `gate`. The T4
  prompt named the first as the trace's. Codex kept `gate`, and asked whether to add a new value.
  No new value was needed: recordings, the player and the request log line all read `gate`. A
  prompt that names a field's value copies it from the code or a test, not from a log line.
- **Each ticket request store says whether it keeps what it builds.** The reply and the id follow
  `keeps_proposals`, so the graph never asks which setting chose the store. The scoring runs' stand-in
  store says true, so their replies match a service with a database.
- **The approval routes refuse in a dependency of their own.** It sits beside the key check, so a
  test that replaces the database store can't skip the refusal.

## 2026-12-14 — T5: the gateway checks each access code and reserves the run's cost

- **No setting of the gateway has a default in the code.** A typo must never leave the gateway
  running without a limit, and a default would let a missing limit pass. So decision 24 changed:
  `.env.example` holds each suggested value, and the tests read them from there through the
  `gateway_env` fixture in `tests/conftest.py`. The suggested values have one home, and a test fails
  when one no longer gives the behavior agreed at kickoff. `make gateway-image-check` relies on the
  same rule: an image started with no settings must stop and name the first one.
- **A new package under `src/` changes two checks that list the code.** The scan for model calls
  in `tests/test_prompt_snapshots.py` found the gateway's HTTP call, and the coverage list in
  `tests/test_tooling.py` no longer matched the Makefile. The T5 prompt's change list named
  neither, so both failed in review. A prompt that adds a package under `src/` names those two
  tests in its change list.
- **A run settles in the month that it reserved in.** The reservation keeps its UTC month, so a run
  that starts on the last evening of a month and ends after midnight corrects that month's
  spending, not the next one's.
- **A wrong access code reads nothing.** The gateway checks a code against its copy of the codes in
  memory, refreshed every few seconds. So guessing costs no read of Firestore, and a block holds
  before any read too. The price is that a revoked code works for up to `GATEWAY_REFRESH_SECONDS`.
- **A store in memory hid a write that could never finish.** After a timeout, the run settled
  under `asyncio.timeout(0)`. The store in memory settles without waiting, so its tests passed.
  Firestore's settle waits on the network, so it would have failed on every timeout, and logged
  `gateway_settlement_failed` at ERROR. A test store whose settle waits once found it. Now a cost
  equal to the reservation writes nothing, since the reservation already charged it. A test of a
  deadline gives its stand-in store a settle that waits, as Firestore's does.
- **A test ties a name that the gateway can't import to its source.** The gateway prices the step
  `review` at the answer-review model's prices. `tests/gateway/test_cost.py` checks that name
  against DeployDesk's storyboard. So a renamed step fails a test, and the gateway never prices it
  as an answer model call.
- **Details are in [ADR-0069](docs/adr/0069-a-gateway-checks-each-live-access-code-and-reserves-the-runs-cost.md).**

## 2026-12-14 — T5a: the site's Worker passes live requests on

- **Wrangler's `--assets` replaces only the folder.** `make demo-upload` passes `--assets site`,
  and the config's `assets` block holds the binding and `run_worker_first`. The pinned Wrangler
  spreads the config's block first and puts the folder over it, so both stay. A dry run of the
  upload's own arguments lists `env.ASSETS`.
- **Only `/live/*` runs the script first.** Cloudflare serves the site's files free and without
  limit only while their requests never run a script. An address with no file still runs it, and
  the script hands that request to the files.
- **The Worker's tests run in Node, not in Wrangler.** CI installs Node 22, but not Wrangler. So the
  script uses only what both runtimes share. Node refuses a body that streams without
  `duplex: "half"`, and Wrangler's local run accepts it. Node counts an empty test file as one
  passing test, so `tests/test_demo_worker.py` needs a passing test with another name.
- **The gateway's address is checked as text.** `new URL` turns `https://host/.` into
  `https://host/`, and `http://127.1` into `http://127.0.0.1`. Values that the rules refuse
  would pass a check of the parsed address.
- **A rule's sentences don't all carry its number.** T5 added the gateway to `make check`'s
  coverage floor. The search for sentences to update looked for `98.50`, and missed step 3 of the
  standard check in `docs/running.md`, which states the floor in words. A search for a changed rule
  looks for its words too, such as "coverage floor" and "unrun".

## 2026-12-14 — T6: the commands you run for live mode

- **A `$` typed after `make` can run.** Make expands every target's `:=` line as it reads the
  `Makefile`, even for a target that doesn't run. So a `QUESTION` holding `$(shell …)` would run
  there, and a question's `$5` would lose its `$`. The live targets keep each value with
  `override` and `$(value …)`. A test hands a stand-in program the typed text, and checks it
  arrives exactly.
- **A command on your computer needs a time limit.** With Firestore unreachable, `make live-blocks`
  printed nothing for 90 seconds, until `timeout` stopped it. The commands now stop after 30
  seconds, and say how to check whether a confirmed change was saved. The gateway's own Firestore
  reads still have no such limit, so T12 watches for a slow read.
- **A command can't reach a count in the gateway's memory.** Decision 23 has
  `make live-unblock ALL=1` clear the counts of failed attempts. So the command saves the time it
  cleared them in Firestore. The gateway reads that time with the blocks, and drops its counts
  when it changes.
- **The guides reject a dollar amount, a date or a question id, even in sample output.** So the
  samples in "Manage live mode" use placeholders, such as `$<amount>`, `YYYY-MM-DD` and
  `<question id>`.
- **`make live-ask` was tested before the local stack existed.** Its test runs it against the
  gateway inside the test, behind the headers that the Worker adds. T7 runs it against the stack.

## 2026-12-15 — T7: the local live stack

- **Wrangler runs the Worker's own script on a computer, with no Cloudflare login.** So
  `make live-serve` runs `worker.mjs` itself, not a copy of its rules in Python. With no Cloudflare
  in front of it, Wrangler passes the visitor's address on as `127.0.0.1`. So every local request
  counts as one address, and 5 wrong codes block it until the stack starts again.
- **A planted proxy caught a call that no one expected.** The test for "no call to a model" points
  every proxy setting at a listener. Wrangler's banner asked npm for a newer version through it. The
  stack now hides the banner, and the listener records no connection. A test that counted only
  model calls would have missed it.
- **DeployDesk reads `.env` for any setting it isn't given.** So the stand-in service sets its
  search, storage and answer-review settings before the app starts. A test with a `.env` that names
  PostgreSQL and the bge-small search model checks that nothing changes.
- **The hash search model costs one path on 5 of the 10 predefined questions.** "Replaced chunk
  found" depends on which chunks the search finds, and no arrow depends on it. The test exempts it
  by name. The stand-ins exist only in the local stack: the live service keeps the answer model,
  the answer-review model and the bge-small search model, and T11 now names `REVIEWER_MODEL`.
- **The ARCHITECTURE tests count diagrams, and find the answer graph by `flowchart LR`.** A new
  diagram under "Answering a question" raises two counts in the test. A left-to-right flowchart
  there would be taken for the answer graph, so the local stack's diagram runs top to bottom.
- **Ctrl+C reaches `make` too.** The stack stops cleanly and exits 0, but `make` ends with 130. The
  tests send SIGINT to the stack's own process, and `docs/running.md` says what a person sees.

## 2026-12-15 — T8: the switch and the code form

- **T7's local stack refused every code that a browser sent, and T7's checks didn't see it.**
  `wrangler.json` names the route `deploydesk.dev`, and `wrangler dev` then gives each request that
  domain's origin, the browser's `Origin` header included. The gateway allows only the stack's own
  address, so it answered `origin_not_allowed`. T7's checks sent a GET with no `Origin`, and
  `make live-ask` sends none either, so the implementer and the reviewer both missed it. T8's
  browser checks post a code from a page through the stack, which found it.
  `--infer-origin-from-routes=false` keeps the browser's origin, and those checks now hold it in
  `make check`.
- **T8 was built in two steps.** Codex made `make demo-data` write `site/data/live.json` first, so
  the page that Fable built had its data and its list of hosts to read.
- **The page's words stay in an inert template, on every host.** On a host that `live.json`
  doesn't list, the page holds no switch, which a browser check asserts. The source still holds
  the words, so they can be proofread in the HTML. Decision 17 asks that no upload *shows* live mode
  before its review, and an inert template shows nothing.
- **A browser may offer to save the access code.** The box is a password box, so it hides the code
  on a shared screen, and `autocomplete="off"` doesn't stop every password manager. The page keeps
  the code in one variable only, but it can't stop a visitor's browser from saving it. T10 carries
  this into the threat model, under what stays open.
- **The page's wait for the status is a first value.** `STATUS_WAIT_MS` is 20 seconds until T12
  measures the deployed gateway's first reply after it was idle. T12 has a box to set it from that.

## 2026-12-15 — F2: a request for a change takes the ticket arrow when nothing is saved

- **The arrow to the ticket step followed the ticket request's id, and the live service gives
  none.** So in live mode a request for a change took the arrow that hostile wording takes, and
  ended at "Hand off". The events now choose the arrow from the reason that the first step records,
  `gate`, which it records only when it wrote a ticket request.
- **T4's test checked what the events held, but not the path they took.** It found the ticket
  request in Read's finished event, which was true either way. T4's review and T9's brief missed it
  too. Fable's T9 page found it, because the page drew the path. The test now asserts the arrows
  and the steps in order. One miss, so this is logged, with no new rule.

## 2026-12-15 — T9: a live run through the loop

- **While steps arrive, each step's panel is short.** Recorded mode keeps the layout still by
  giving each panel the room of the tallest, so it needs every panel's content before it plays. A
  live run can't know that room in advance, and several panels need the answer and the trace,
  which only the last line brings. So each panel shows the step's name, what it does and its time,
  and every panel fills in at the end. T9's locked line said "the same step panel"; the milestone
  records the change.
- **Building the page found F2.** The page drew the path that the events named, and a request for
  a change ended at "Hand off". The events' own tests had checked what Read found, but not the
  arrow it took.
- **One reason covers two outcomes, so the page can't promise a cost.** The gateway refunds a run
  that DeployDesk refused, but keeps the whole reservation when DeployDesk can't be reached or
  takes too long to start. Both reach the page as `live_service_unavailable`. So its message says
  that the allowance it shows may be too high until the next run, not that the run cost nothing.
- **Answer review raises what a run reserves, so one refusal doesn't always end a code.** After
  `allowance_used_up` with answer review on, the page keeps the code and suggests switching
  answer review off. With it off, the page forgets the code, as before.
- **The checks count the real runs, and the gateway's log must agree.** `REAL_RUNS` sets the
  stack's `GATEWAY_RUNS_PER_CODE`, and the last line compares it with the runs the gateway
  started. A new check that starts a run nobody counted fails there, not later with
  `too_many_runs`.
- **The back link returns to a live run through the browser's history.** Nothing stores a run, so
  a fresh load can't rebuild one. Going back lets the browser show the page it kept. Only Chrome is
  checked.

## 2026-12-17 — T10: the pages and documents that live mode changes

- **The threat model counts only the controls that code and tests show.** The private live
  service, Secret Manager, Cloudflare's rule on `/live/`, one instance at most and the budget alert
  exist only as T11 and T12's plans. So the section on live mode lists them as planned. T12 moves
  each into the count from its record, or keeps it listed with the reason.
- **The amount a run reserves is not the most it can cost.** The gateway counts each model call's
  input at `GATEWAY_RESERVED_INPUT_TOKENS_PER_CALL` tokens, so a call with longer input costs more.
  The threat model and the page first called it the most a run can cost, and the statement check
  found it. They now say what the gateway counts. `reservation_cost`'s docstring still says "the
  most one run can cost".
- **The proofread found lines that the statement check passed.** "The Worker's secret header",
  "the code's rate of runs" and "settles the run's cost" were true, but a visitor couldn't follow
  them. A statement check asks whether a sentence holds, not whether a visitor understands it. One
  miss, so this is logged, with no new rule.

## 2026-12-17 — F3: the back-link check after a live run

- **After going back, wait for the page, not for a quiet network.** Chrome shows the kept home page
  without a request. A request that the deep dive left unfinished can stay in Puppeteer's count, so
  `waitForNetworkIdle` never ends. The check now waits for the home page's player. A second visit
  holds one recording back on every run, so the gate keeps checking this.
- **A timing fault can pass every local run.** T9's check passed on the Mac, failed its first CI
  run and passed on the re-run. The commits from T0 to T11 reached CI together, so CI first ran
  T9's check two tasks after its commit. One miss, so this is logged, with no new rule.

## 2026-12-18 — T11: one image for both Cloud Run services

- **Build once from a clean copy of the pushed commit, and deploy by digest.** `--source .`
  uploads whatever folder the terminal is in. Built once, the image runs both services and the
  load job. The first question's log line then held the same data version and prompt version as
  the copy. That match is the evidence that the database and the service came from one commit.
  [The deploy record](dev/reviews/2026-12-18-live-deploy.md) holds the output.
- **Load Cloud SQL with a Cloud Run job from that image, not through a tunnel.** The job reads the
  database URL from Secret Manager, so no password reaches a laptop. Its load can't name another
  data version than the image's.
- **Check the folder and the variable before a paid build.** The first build ran in the working
  repository, with `$COMMIT` empty. Only Cloud Build's refusal of the image name stopped it. Option
  4's step 3 now prints `Ready to build.` only in the clean copy, with the commit set.
- **Read a job's last log line again after a minute.** The ingest prints its line just before the
  job ends. A read seconds later returned the line before it, not that one.

## 2026-12-19 — T12: the gateway deployed, and the first live runs

- **Nearly all of a cold run's wait is the live service's start.** After both services were idle,
  the first event took 31.1 seconds. With the gateway already running, it still took 27.5. The
  gateway alone started in 4.4. The live service's probe asks every 15 seconds, and `/health` loads
  the search model on its first call. F5 measures the parts and shortens the wait.
  [The record](dev/reviews/2026-12-19-live-runs.md) holds the timelines.
- **`STATUS_WAIT_MS` stays at 20 seconds.** The page waits only for the gateway's status, and a
  cold gateway answered in 4.4 seconds. The margin covers a slower start, such as the first after a
  deploy.
- **A budget's amount must be in the billing account's currency.** The milestone planned $20, but
  the account bills in PLN, so the budget is 80 PLN. The deploy steps in `docs/running.md` read the
  currency before they create the budget.
- **Cloudflare's rule refuses a request before the Worker runs.** In a timed flood, 15 requests
  passed and 15 got 429. The Worker's metrics counted only the 15 that passed. So refused requests
  don't count against the Worker's daily limit, which T0 left open.
- **A log alert can miss an entry logged just after its policy is saved.** The first warning, a
  minute or two after saving, opened no alert. The second, after the warning's window, fired and
  sent its email. A test of an alert waits a few minutes after saving it.
- **For a revision that never started, read `ContainerHealthy`, not the first condition.**
  `gcloud run revisions list` showed the blank-setting revision as ready. Its `Ready` condition
  turned true only when Cloud Run retired it.
- **Answer review made a run cost more than 3 times as much.** Measured on three questions, at the
  prices of 2026-12-18: 3.15 to 3.35 times the run without it.
- **An angle-bracket placeholder runs as a redirect in zsh.** `<ceiling>` made zsh look for a file,
  and nothing ran. The run's steps now hold such values in shell variables.

## 2026-12-22 — T13: the repository reviewed before it opens

- **A refusal on a person's decision page needs a way to decide anyway.** Page 3 now checks every
  retest file against its saved hash, and won't open if one changed. That left the prompt edit
  waiting, with its prompt file still changed. `make loop-result REJECT=1` now rejects it without
  the page, but only after a failed check. [The record](dev/reviews/2026-12-22-repository.md) has
  this as S1.
- **A retry inside the provider's library hides what a call cost.** The library reports only the
  last attempt's tokens. So the gateway gave back money the first attempt may have spent. A call
  that took more than one attempt now reports its usage as unknown, and the run keeps its
  reservation.
- **A data version names the files, so it must also name how DeployDesk loaded them.** A plain
  load and a load with the chunk summaries hashed the same files. Now only the adopted load records
  the data version: the summaries with the bge-small search model, or plain chunks with the hash
  search model. Any other load records `""`.
- **The third time a class of problem appears, a test refuses it.** Two classes came back many
  times. A test module imported another: 26 imports in 17 modules. And a numeric constant's
  `# why:` named nothing to re-measure. `tests/test_no_test_module_imports.py` and
  `tests/test_numeric_constants.py` now refuse a new one.
- **A clean clone runs what `make check` doesn't.** `make check` passed while all six prototypes
  failed to draw: two new arrows had no path in `drawing.js`. A test now holds the storyboard's
  arrows equal to the paths that `route()` knows.
- **A store read must stop at what is still in force.** Every gateway refresh read every address
  block ever saved, and nothing deletes one. So the Firestore bill grew outside the monthly limit.
  It now reads only blocks whose end is still ahead.

## 2026-12-23 — What streaming the events showed

Live mode sends each step event to the page while the question runs, as one line of JSON (ADR-0067).
The entries from 2026-12-14 on give each finding. Together:

- **Streaming changed no answer.** Each of the frozen 53 eval questions gave the same answer and trace
  as `POST /query`, with the stand-in answer model. The test leaves out only the event times, the
  request ids and each request's latency.
- **The first event comes almost at once, and the answer later.** In run 3 of
  [the first live runs](dev/reviews/2026-12-19-live-runs.md), `make live-ask` got its first event
  after 0.4 seconds. The stream ended after 2.7.
- **The events were enough for the loop, but not for its panels.** Several panels need the answer
  and the trace, which only the live service's last line brings, `run_finished`. So while a run goes
  on, each panel shows only the step's name, what it does and its time.
- **Drawing the path found a wrong arrow.** A request for a change took the arrow that hostile
  wording takes (F2). The tests had checked what the events held, not the path they made.
- **A test can hide whether anything streams.** The usual test clients wait for the whole reply. The
  test that matters holds the answer model back, and sees the first event arrive.

Lesson: a test of the step events checks the path that they draw, not only what each one holds.

## 2026-12-23 — What the burst and the reservation showed

Before each live run, the gateway reserves the run's cost from the access code's allowance and from
the month's total (ADR-0069).

- **The ceiling held when the runs came together.** On the deployed gateway, 10 runs started at once
  under a ceiling with room for 2 reservations. The gateway ran 2 and refused
  8. Its 8 refusals are within 7 milliseconds of each other in the log. In the test, 20 runs start
     with room for 3, and exactly 3 run.
- **Cloudflare's rule didn't stop that burst.** It lets 15 requests through in 10 seconds, so all 10
  reached the gateway. The reservation alone kept the spending under its ceiling.
- **A reservation is much larger than a run's cost.** The six measured runs cost 7% to 12% of what the
  gateway reserved. At T12's settings, an access code with less than $0.364 left can't start a run
  with answer review. Yet the dearest of those runs cost $0.039.
- **A reservation isn't a guarantee.** The gateway counts each call's input at a set number of
  tokens, so a run with longer input can cost more. T10's statement check found the page calling
  the reservation the most that a run can cost.
- **A run with an unknown cost keeps its whole reservation.** That covers a stream that breaks and,
  since T13's review, a model call that took more than one attempt.

Lesson: test a spending limit with runs that start together. Runs sent one at a time can't show
two of them taking the same money.

## 2026-12-23 — What the first live runs cost, with answer review off and on

Three questions each ran twice on 2026-12-19, through the site's domain. The answer
model was `claude-sonnet-5-5`, and the answer-review model `claude-opus-5-5`.

| Question | Answer review off | Answer review on | How many times as much |
| --- | --- | --- | --- |
| `ans_renewal_refund` | $0.011688 | $0.039098 | 3.35 |
| `tool_invoice_status` | $0.00895 | $0.029728 | 3.32 |
| A question of the owner's own | $0.008366 | $0.026358 | 3.15 |

- **These are three questions, each run once each way.** They give no rate over a question set, and
  nobody compared the answers' quality.
- **One question compares the time.** Only `tool_invoice_status` ran both ways with the services
  already running: 2.7 seconds without answer review, and 5.3 with it.
- **All of T12's paid runs cost $0.158532 together.** There were 9: these six, two in the burst and
  one after `make live-unblock` lifted a block.
- **A run after idle time costs a wait.** With both services idle, the first event took 31.1 seconds.
  F5 cut that to 22.3. At startup, the live service now loads the search model, runs a first search
  and imports the answer model's library. Its probe asks every second.
- **The site doesn't show these costs.** The owner took them off "Limits and cost" on 2026-12-20, so
  the record and this entry hold them.

## 2026-12-23 — What the repository's review found

Two models reviewed everything new since `m8-ring6` before the repository opened.
[The record](dev/reviews/2026-12-22-repository.md) has 356 rows, the reader test's included.

| After checking | Rows | What happened |
| --- | --- | --- |
| Blocker | 0 | |
| Should-fix | 62 | All fixed |
| Nit | 238 | The owner declined nearly all |
| Doesn't hold, or already decided | 56 | |

- **The two models raised 10 blockers, and none held.** A second look at the code made each a
  should-fix, a nit, or no finding.
- **The secrets scan found no leak.** `make secrets-scan` read 546 commits.
- **Three of the faults that mattered most:**
  - a retried model call gave back money that its first attempt may have cost;
  - each refresh of the gateway read every address block ever saved;
  - page 3 of the prompt loop trusted the retest's files without checking them.
- **The clean clone found what no reader did.** All six prototypes failed to draw, while `make check`
  passed.
- **Documents fall behind the code one sentence at a time.** ARCHITECTURE said the database holds
  three tables, and it holds four. Sections still spoke of the demo site as a plan.

Lesson: read the code with narrow questions, and also run the documents from a clean clone. Each way
found faults that the other missed.

## 2026-12-23 — What the owner's read of the whole site found

The owner read every page under `site/` and edited 12 of them directly. Claude Code then checked
each edit against the code and the data. [The record](dev/reviews/2026-12-21-t1-site-reading.md)
lists them.

- **The edits cut what no visitor needs.** A picture, a list of terms and a sentence are gone.
- **Ten of the edits would have misled a visitor.** For example, one said that a retest runs before
  anyone approves the prompt edit. The owner approved a new wording for each.
- **A simpler sentence can name the wrong step.** One edit put "(Hand off)" after the words on a draft
  that hands off. Such a draft never reaches the step "Hand off", which is for hostile wording.

Lesson: check an edit for style against the code too, as a new sentence would be.

## 2026-12-23 — Process retro for this ring

Context: the close sorted this ring's misses by who missed them, as step 5 of `AGENTS.md`'s loop asks.

Implementer misses, which a review, a check or the owner caught:

- **Four prompts were wrong about the code (T2 to T5).** One left out a file that its own suggestion
  needed. One counted the wrong snapshots, and one took a field's value from a log line. One left two
  tests out of its change list. Each time Codex or the review noticed. No later entry names a fifth.
- **A settlement that could never finish (T5).** The store in memory never waits, so its tests passed.
  A test store that waits once now covers it.
- **A rule's sentence left behind (T5a).** T5 brought the gateway under the coverage floor. The
  search for sentences to update missed one in `docs/running.md`, which states the floor in words.
- **New figures without a source (T15).** `test_repository_figures_have_sources_or_decisions` failed
  before the commit, until each new figure had its row in `dev/review_tools/figures.tsv`.

Reviewer misses:

- **The local live stack refused every access code that a browser sent (T7).** Every check had called
  it without a browser. T8's browser checks found it, and still check it.
- **The wrong arrow (F2).** T4's review and T9's brief both passed it.
- **A browser check that depended on timing (F3).** It passed on the Mac and failed its first CI run,
  two tasks later. The commits from T0 to T11 step 1 had reached CI in one push.
- **Older faults that earlier reviews had passed.** The service's log left out each line's
  fields, and some failed requests altogether (F1). T13's review found the rest.

False alarms, and findings too small to fix:

- In T13's review, 56 of 356 rows didn't hold or were already decided. The owner declined nearly all
  238 nits, which held but were minor. The rule on recording nits stays as it is.
- The wording scan lists the older lines again at every close. This time 229 of its 362 lines were
  older than the ring. A later ring may add `make review-scan SINCE=<tag>`, to list only newer ones.

Added during the ring:

- `tests/test_no_test_module_imports.py` and `tests/test_numeric_constants.py`, for two classes that
  came back many times (T13);
- a test that the storyboard's arrows equal the paths that the prototypes can draw (T13);
- the gateway in `make check`'s coverage floor (T5) and in the review scan (T13);
- three tests for gateway lines that refuse something and that no test ran (T16).

Last ring's new rule worked. In T10's statement check, each finding says what a visitor or reader
would get wrong, so the owner could decide it from its row.

Lesson: this ring's misses hid where a stand-in was kinder than the real thing. The store never
waited, the caller had no browser, and the browser check had run only on the Mac. When a stand-in
passes, ask what the real one does that it doesn't.

## 2026-12-24 — What the site checks when a link is shared

A browser can show a page with no errors even when the link preview is missing. The wording
check read the title but skipped the description in the page's head. It now reads both.

The preview test reads each HTML file under `site/` and compares its tags with the page's
address, title and description. It reads the picture's size from the PNG itself. Two pages
can each have matching descriptions in their own tags and still share the same words. The
test checks for that across pages and names both files when it finds a repeat.

## 2026-12-30 — Two link checkers disagreed about one image

LinkedIn's inspector previews the picture, title and description that LinkedIn may show for a shared
link. After the second upload, it showed a blurry picture for `/steps/search/` and a sharp one for the
home page.

- **Both pages name the same file.** The `og:image` tag on every page is
  `https://deploydesk.dev/preview.png`.
- **The picture looked sharp in a second checker.**
- **The site served the right files.** All 17 live pages and the PNG matched the uploaded commit,
  `00d9c7f`, byte for byte.

So the fault wasn't in the site. Why LinkedIn's inspector blurred the picture isn't known.

Lesson: when one link checker shows a fault, try a second one before changing the site. Then compare
the live files with the uploaded commit.

## 2026-12-30 — What milestone 14 showed about its own checks

Milestone 14 gave the README a first screen, and each page of the site a link preview.

- **Trying a change first found three things to fix.** T0 tried three of the planned changes, each in a
  temporary copy of the repository. It didn't run every check on each one. It found that:
  - no test noticed that both files of the README's picture were missing;
  - the hosting check didn't know the PNG type, so it would have stopped before its first request;
  - the wording test didn't read a page's description, so a banned word passed.

  A README test now checks that both picture files exist. The hosting check now expects `image/png` for
  PNG files. The wording test now reads page descriptions.
- **This computer's own ignore file hid a missing rule.** `.gitignore` didn't name
  `.claude/settings.local.json`, but the global ignore file here did. So `git status` looked right here,
  while `git add -A` on another computer could have staged the file. T3 tested its rule with the global
  file switched off: `git -c core.excludesFile=/dev/null check-ignore -v <path>`.
- **A changed requirement didn't say who had decided it.** Each task in a milestone file lists its agreed
  requirements under "Locked". T4's build also changed T4's list. The author had asked for that in the
  prompt to Codex, but the file didn't say so. So the review had to ask whether it was scope creep. T6's
  list shows the fix: two of its items say "you decided this on 2026-12-24".

Lesson: before building a change, try it in a temporary copy. Run the checks that should catch a fault
in it. If one passes on a broken copy, find out whether it reads the broken part.
