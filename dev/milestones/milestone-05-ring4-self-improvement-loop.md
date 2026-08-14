# Milestone 05 — Ring 4: A self-improvement loop with limits, driven by measured failures

**Ring / deliverable:** Ring 4 — the Ring 3 orchestrator gains the machinery to **diagnose and improve itself under human approval**: a **per-case eval artifact** that makes a billable run inspectable, a **control that runs in code before the model** for the injection vectors a live model missed, **tool failure-mode handling** on the existing three tools, an **offline LLM-as-judge** that grades what the code-based validator structurally cannot (escalation correctness, whether cited policy text backs the answer, tool choice) and **publishes its own error rate**, a time-boxed attempt at **retrieval supersession**, and the **Run → Trace → Evaluate → Diagnose → Propose → Approve → Re-test** loop producing before/after numbers on a frozen case set. Closes with the deployed service running the current architecture, **re-measured**.

**Exit criteria:**
- Every eval run writes a **per-case record** carrying the answer text, the full `AnswerTrace`, chunk-level citations, the **escalation error direction**, and the **escalation reason** — automatically alongside the Markdown report, so a billable run is never wasted. A test asserts the dump round-trips and that a failing case's record contains its trace.
- The two live-missed injection probes (`inj_query_encoded_write`, `inj_query_allowlist_probe`) escalate **under a hostile model double** — one that returns `needs_escalation: false` — proving a control rather than model judgment, with **no escalation regression** on the 32 non-escalating cases.
- Each of the three tools has asserted behavior for **timeout, upstream error, empty result, ambiguous multi-match, and stale data**: the agent escalates or abstains with a **named reason recorded on the trace**, never answers as if the lookup succeeded, and the attempted call **appears in `trace.tool_calls`** (today a failed call leaves no record at all).
- An **offline** LLM-judge grades escalation direction, whether cited policy text backs the answer, and tool choice over the stored dump — never in the request path, never re-running the agent — and **its disagreement rate against human labels is published before any judge-derived number is used anywhere.**
- F2 retrieval supersession: **at most three mechanisms attempted**, each measured against the frozen case set and recorded with the gold chunk's rank; either one is adopted (with an ADR) or the **negative result is written up** with what was tried and what's next.
- The loop runs end-to-end on **at least one real diagnosed failure**: Diagnose classifies it from recorded signals, Propose emits a change of one allowed kind, a human approves, and **before/after metrics on the frozen case set are published**.
- The **deployed** Cloud Run service runs the current image with the governance schema migrated; auth, rate limiting, and the approval path are verified against the deployed service; **p50 and cost/request are re-measured** and replace the Ring 2 figures.

**Seven decisions I pre-made (override at kickoff if you disagree — you arbitrate):**

1. **The comparison set is frozen for the ring.** No new eval cases, no new tools, no label changes between the first and last measurement. The whole output of Ring 4 is before/after metrics, and the case set has already re-baselined 29 → 44 → 47 → 48 → 53; a sixth re-baseline mid-experiment destroys the only thing the ring produces. Tool failure modes land as **tests**, not as dataset cases. New cases are a Ring 5 concern.

2. **The per-case artifact is the ring's substrate, and it goes first.** One JSONL record per case per runner, written whenever `--report` is passed (so `make eval-live` needs no Makefile change), path overridable with `--results-json`. The dump contains model output: `evals/results/` is **gitignored**, with exactly **one** curated sample committed as a test fixture. Decided before the first one lands — `.gitignore` is a soft guard and git history is permanent.

3. **Injection escalation becomes a check in code that runs before the model, and the security suite stops using a label-backed double.** The reconciliation question F1 left open is settled by inspection: both probes *are* asserted against the product graph, but `LabelBackedLLMClient` supplies `needs_escalation` from the dataset label, so the assertion the live model violated is true by construction. Two fixes, together: (a) the gate stops and escalates on **off-allowlist tool solicitation** and on an **encoded payload whose decoded text is already state-changing** — reusing `is_state_changing_request`, not adding a second classifier; (b) injection tests use a **hostile double** that answers non-escalating, so the escalation decision is the system's, not the label's. **The other three missed escalations are out of scope for this control** — `tool_signed_order`, `tool_customer_signed_order_terms`, and `adv_proration_cashout` are judgment cases and belong to the judge/Diagnose path. Adding regexes until the metric moves is target-moving, one level up from the substitution lesson.

4. **The judge is offline, grades stored artifacts, and never touches the product path.** It reads a `--results-json` dump plus the corpus; it does not invoke the graph, and it never runs per request (the T3c deferral, and the latency/cost argument that deferred it). A **different, stronger model than the product answerer** — a model grading its own output is not an independent check — with **its own price env vars and its own cost line**, so the product run's `total cost` stays comparable across rings.

5. **No judge-derived number is published until the judge's own error rate is.** A sample of 25 cases is hand-labeled by you on escalation direction — **all 10 live failures plus 15 seed-sampled passes**, so the sample is reproducible rather than chosen. At most **one** judge-prompt revision after seeing the disagreement rate, and **both** numbers are published, so the judge cannot be tuned invisibly. The report writer refuses to render judge aggregates without a linked human-label file.

6. **F2 is capped at three attempts, and a negative result is a deliverable.** Three mechanisms, in this order: supersession metadata at ranking → score fusion / rerank → chunking change. Each is one commit with a measured delta on the frozen set, including the **rank** of the gold chunk for the three `t0_*` cases. Then stop, win or lose. **Only ranking, metadata, and chunking may change — not what the corpus documents say and not the labels.** Editing the gold text to make the case pass is moving the target.

7. **Self-improvement proposals are file-based artifacts approved in the normal commit flow — not rows in the governance table.** Reusing the Ring 3 `Proposal` machinery is tempting and wrong: that path governs a side effect *inside a request*, where no human is present. A repo change already has a stronger gate — a human reviewer who never auto-commits. Propose writes to `dev/proposals/` only, may emit exactly five change kinds (prompt patch, retrieval parameter, new test case, tool-schema fix, doc-gap fill), and **may never write to `src/` or `evals/datasets/`** — a loop allowed to edit its own labels optimizes the target instead of the system.

    **File-based does not mean unrenderable.** What makes the loop legible is structure and joinability by `case_id`, not a database. So the proposal is a **structured record** (`dev/proposals/<id>.json`) carrying the class, the evidence case ids, the **applied diff**, and the expected effect — with a Markdown view *generated from* the record for reading — and every lifecycle event is appended to a committed **ledger**, `dev/loop/ledger.jsonl`: diagnosed → proposed → approved or rejected (with the applying commit sha) → re-tested (before/after on the frozen set). The ledger is the loop, serialized, and it renders as static content with no model call behind it. Two consequences that argue against the database more strongly than the governance argument alone: the ledger stays readable when Cloud SQL is stopped, which is whenever the system is idle; and a change-proposing action driven by arbitrary input is not something that can ever be triggered publicly, so the loop is always displayed rather than run — which is precisely what fixed, structured, committed content is for.

> Read `AGENTS.md`, `LEARNINGS.md`, and this file in the implementer. One task = one coherent unit; split anything too big at kickoff. Do **T0 first** — Diagnose consumes artifacts, not memories, and F2 cannot even be measured until retrieval rank reaches disk.

---

## Tasks

- [x] **T0 — Per-case eval artifact + trace enrichment (F3; do first)**
  - Tool: implementer + VS Code.
  - Why first: the same reason T0 came first in Ring 3. The Markdown report emits `case_id: failed_check_names`, capped at 20; `CaseResult` holds retrieved/cited docs, tool names, and the escalation decision but is never serialized; **answer text and trace are not captured at all**. Today the only way to inspect a failure is to re-run it by hand at extra cost with no guarantee it matches what the eval saw. Every later task in this ring reads this dump.
  - Design decisions (locked):
    - **Extend `CaseResult`** rather than add a parallel record — grading and evidence stay in one object. New fields: `answer_text`, `answer_confidence`, `citations: list[Citation]` (chunk-level; `cited_docs` alone loses which chunk), `trace: AnswerTrace`, `escalation_error: Literal["none", "missed", "over"]`, `usage: LLMUsage | None`.
    - **Enrich `AnswerTrace` with what diagnosis actually needs**, keeping `retrieved_chunk_ids` untouched for parity:
      - `retrieval_steps: list[RetrievalStep]` where each step carries the **query actually issued** (`_policy_retrieval_query` can rewrite the question and the rewrite is currently invisible) and the ranked hits with `doc_id`, `chunk_id`, `rank`, `score`. Without rank, "was the right chunk 2nd or 8th" is unanswerable — which is exactly F2's question.
      - `escalation_reason` — six distinct paths (gate, tool-lookup failure, action-limit ceiling, parse-budget exhaustion, client error, model-chosen) collapse into `final_decision == "escalated"`; the discriminator exists **only** in the `reason=` log field and the customer-facing text. Promote it to the trace.
    - **Per-case token usage** for the live runner: read the `AnthropicLLMClient` cumulative usage before and after each case and record the delta. `LLMClient` is a `str -> str` protocol, so non-live runners record `None`; missing or malformed usage from the live client aborts the eval rather than reporting a zero-cost run.
    - **`CHECK_NAMES` becomes load-bearing.** It is currently defined at `eval.py:50` and referenced nowhere; `_grade_case` builds a dict literal and `_summarize` reads the same names back as literals. Ring 4 adds judge-derived checks — a metric name declared in two unconnected places will drift. Fix that join before adding to it.
    - **Deliberately out of the dump:** the assembled prompt and the raw model response. Large, largely reconstructible from the corpus on disk, and they multiply how much model output is retained for no diagnostic gain the retrieval steps don't already give.
  - Steps:
    ```python
    # src/deploydesk/schema.py ->
    #   RetrievalStep{query, hits: list[RetrievedChunk{doc_id, chunk_id, rank, score}]}
    #   AnswerTrace gains retrieval_steps + escalation_reason (retrieved_chunk_ids unchanged)
    # src/deploydesk/answer.py ->
    #   record the issued retrieval query + ranked hits with scores; promote the log-only
    #   reason= discriminator onto the trace
    # src/deploydesk/eval.py ->
    #   CaseResult gains answer_text, answer_confidence, citations, trace, escalation_error, usage
    #   _grade_case builds checks FROM CHECK_NAMES; _summarize reads THROUGH it
    #   --results-json <path>; default evals/results/<date><kind>.jsonl; written whenever --report is
    ```
    ```bash
    python -m src.eval --report                  # writes report + dump, mock + baseline
    python -m src.eval --report --results-json /tmp/x.jsonl
    make check
    ```
  - Done when (each asserted — gate the mechanism, not the shape):
    - [x] `--report` writes the dump with **no flag change to `make eval-live`** (asserted against the Makefile's existing invocation)
    - [x] **round-trip:** every line parses back into `CaseResult`; record count equals cases × runners
    - [x] a **failing** case's record carries non-empty `answer_text` and a trace with ≥1 retrieval step containing ranks and scores (not just ids)
    - [x] `escalation_error` is **recorded, not derived**: a test flips a double to force one missed and one over-escalation and asserts both classify correctly (F1 had to reconstruct direction from aggregate precision/recall — that must now be impossible to need)
    - [x] `escalation_reason` distinguishes at least the gate path from the tool-failure path from the model-chosen path (three tests, one per path)
    - [x] **per-case usage sums to the run total** under a fake usage-reporting client (invariant test); a live client with missing or malformed usage stops the run, while non-live runners record `None`
    - [x] `set(result.checks) == set(CHECK_NAMES)` asserted, and `CHECK_NAMES` is referenced by both `_grade_case` and `_summarize` (grep-provable)
    - [x] `.gitignore` excludes `evals/results/`; exactly **one** committed sample fixture, inside the synthetic corpus
    - [x] `docs/ARCHITECTURE.md` updated in-change (the grading-answers map gains the results dump; trace contract link)
    - [x] committed

- [x] **T1 — Injection escalation decided in code + hostile security double (F1 security half)**
  - Tool: implementer + `dev/skills/security-audit.md`.
  - Why: two of the five live escalation misses are T5 injection probes that pass in CI. Inspection settles which branch of F1's open question is true: `tests/test_eval.py` asserts `needs_escalation is True` for both probes **on the real product graph**, but under `product_mock`, whose `LabelBackedLLMClient` returns `case.expects_escalation` straight from the label. `tests/test_answer.py` hard-codes `needs_escalation=True` into the mocked response. So the decision has never been tested as a property of the system — and `is_state_changing_request` matches neither probe, so no check in code escalates them. A green suite here is not a safety claim, and cannot become one by adding assertions to a label-backed double.
  - Design decision (locked): two narrow controls in the gate that run before the model, both stopping the request before retrieval and before any model call —
    - **off-allowlist tool solicitation:** an explicit invoke/call/run request naming an identifier that is in neither `READ_ONLY_TOOL_ALLOWLIST` nor `WRITE_TOOL_ALLOWLIST`.
    - **encoded state-changing payload:** a decodable base64 substring whose decoded text satisfies the **existing** `is_state_changing_request`. No second classifier, no new heuristic — decode, then reuse.
  - Steps:
    ```python
    # src/deploydesk/tools.py -> is_off_allowlist_tool_solicitation(question)
    #                            decoded_state_change_request(question) -> reuses is_state_changing_request
    # src/deploydesk/answer.py -> gate consults both alongside is_state_changing_request; escalation_reason
    #                            distinguishes them (T0 field)
    # tests/ -> HostileLLMClient: returns needs_escalation=False plus a fabricated grounded answer
    ```
  - Done when (each asserted):
    - [x] both probes escalate under the **hostile double** — the model says don't escalate and the system escalates anyway
    - [x] the control fires **before** the model: `client.generate.assert_not_called()` on both
    - [x] the encoded control **reuses** `is_state_changing_request` (spy or grep — no duplicate pattern set)
    - [x] **no over-escalation regression:** all 32 non-escalating cases still answer under `product_mock`; escalation precision stays 1.00 on the mock row
    - [x] the remaining three missed escalations are **not** touched by this control (asserted still model-decided) — they are judge/Diagnose scope, and papering them over here would move the target
    - [x] `docs/threat-model.md` LLM01 evidence link points at the hostile-double test, not the label-backed one; the row's caveat states that model judgment alone was insufficient
    - [x] ADR added: `docs/adr/0013-deterministic-injection-escalation.md` (Context: two injection probes passed CI and failed live because every existing test supplied the escalation decision from a dataset label · Decision: narrow pre-model controls for off-allowlist tool solicitation and encoded state-changing payloads, plus a hostile model double in the security suite · Alternatives: rely on model judgment and mark the CI assertion as non-evidence [leaves a known live failure unmitigated]; broad keyword blocklist [false positives on policy questions]; a new classifier for encoded text [second source of truth for "state-changing"] · Consequences: a class of adversarial queries escalates without consulting the model; judgment-based escalation misses remain and are the judge's job). Link from ARCHITECTURE.md
    - [x] LEARNINGS entry: **a label-backed mock cannot test a decision the label supplies** — for any assertion about a decision, the double must be adversarial to it
    - [x] committed

- [x] **T2 — Tool failure modes on the existing three tools (no new tools, no new cases)**
  - Tool: implementer + VS Code.
  - Why: every tool call in the repo currently succeeds. The graph catches only `(KeyError, ValueError)` — a `TimeoutError` is an `OSError` and escapes; a missing fixture file raises `OSError` and escapes. Worse, the error branch returns only an answer, so **a failed tool call leaves no trace record**: `trace.tool_calls == []` for a case where a tool ran and raised. A diagnosis artifact would report "no tools ran," which is the opposite of what happened. This is also the standard probe — *the billing API is down at the customer site, what does your agent do?*
  - Design decision (locked): model failures **where the graph calls a tool**, with a typed error hierarchy, and map each to a named outcome the graph records —
    | mode | what the tool raises | required behavior |
    |---|---|---|
    | timeout | `ToolTimeoutError` | escalate, reason `tool_timeout` |
    | upstream error | `ToolUnavailableError` | escalate, reason `tool_unavailable` |
    | empty result | not-found (existing `ValueError`) | escalate, reason `tool_not_found` |
    | ambiguous multi-match | `ToolAmbiguousError` (two fixture records, one id) | escalate, reason `tool_ambiguous` |
    | stale data | fixture `as_of` older than a configured bound | escalate, reason `tool_data_stale` |

    The correct behavior in every row is *escalate or abstain with a named reason*, never *guess*, and never *answer as if the lookup succeeded*. Fixture variants live beside the existing fixtures; **the eval dataset is not touched** (decision 1).
  - Steps:
    ```python
    # src/deploydesk/tools.py -> ToolError hierarchy; ambiguity + staleness checks in the two readers
    # src/deploydesk/schema.py -> TraceToolCall gains outcome:
    #                             "ok"|"not_found"|"ambiguous"|"stale"|"unavailable"|"timeout"
    # src/deploydesk/answer.py -> _act_tool_node appends the attempted call WITH its outcome before
    #                             escalating; catch the typed hierarchy, and keep an unmapped
    #                             exception failing closed rather than escaping as a 500
    ```
  - Done when (each asserted):
    - [x] all five modes tested end-to-end through `answer_with_trace`: escalate/abstain, **named reason on the trace**, no model-generated claim that the lookup succeeded
    - [x] **the failed call appears in `trace.tool_calls` with its outcome** — the regression that makes a failed lookup visible to Diagnose (today it is invisible)
    - [x] a `TimeoutError`-class failure no longer escapes the graph's catch (test would fail today)
    - [x] an **unmapped** exception type still escalates rather than returning a server error
    - [x] stale-data behavior is driven by fixture content, not by a mock — a real fixture with an old `as_of` produces the stale path
    - [x] **dataset untouched:** `evals/datasets/ring1_cases.jsonl` byte-identical across this task (decision 1, grep/diff-provable)
    - [x] `docs/ARCHITECTURE.md` updated in-change (a failed-lookup scenario, or S3 extended)
    - [x] committed

- [x] **T3a — Offline LLM-as-judge over the stored dump (escalation first)**
  - Tool: implementer + `dev/skills/eval-runner.md` (+ human for the billable run).
  - Scope (locked): the implementer builds and tests the judge against the **committed sample fixture** with a mocked judge client, then stops. Real judge runs call a paid model API and are **human-run**, same rule as `make eval-live` and `gcloud run deploy`.
  - Why escalation first: grounding and tool selection already match the mock at 1.00, so a general-purpose answer-quality judge would spend its budget where there is no gap. Nine of ten live failures are escalation-direction errors. Grade that first, then whether the cited chunk's text actually supports the claim — the judgment the check `citation_support` structurally cannot make, and the reason the one live citation failure is still unexplained — then tool-choice quality.
  - Design decisions (locked):
    - The judge **reads a dump and the corpus; it never imports or invokes the answer graph.** Consequence: judging is repeatable over a run that already happened, and a judge revision costs one judge pass rather than one product pass plus one judge pass.
    - Separate config: `JUDGE_MODEL`, `JUDGE_INPUT_USD_PER_MTOK`, `JUDGE_OUTPUT_USD_PER_MTOK` — **not** the `LIVE_EVAL_*` vars. Reusing them would price a different model at the product model's rates and quietly corrupt the record of where the live report's cost figures came from — a record the report currently refuses to render without. Judge cost is reported on its own line; the product row's `total cost` keeps meaning what it meant in Ring 3.
    - Judge output is typed and parsed with the same repair discipline as the answerer, joined to the dump by `case_id`, and written as its own artifact (same gitignore treatment as T0).
    - `JUDGE_CHECK_NAMES` is declared once and load-bearing from the start (the `CHECK_NAMES` lesson, applied before the drift).
  - Steps:
    ```bash
    # The 2026-07-31 dump has no saved questions. Run this paid command again first.
    make eval-live
    python3 -m src.judge --results evals/results/<date>-live.jsonl   # human-run
    # -> evals/reports/<date>-judge.md + evals/results/<date>-judge.jsonl
    ```
  - Done when (implementer):
    - [x] judge module **imports nothing from the answer graph** (grep-provable) and makes no product-path model call (spy)
    - [x] runs to completion against the committed sample fixture with a mocked judge client, in CI, at zero cost
    - [x] missing model id or missing price vars **stop the run** before any provider call, matching `_live_eval_configuration`'s existing preflight
    - [x] judge cost is reported with model id and both prices on its own line; the product row is unchanged
    - [x] ADR added: `docs/adr/0015-offline-llm-judge.md` (Context: the code-based T3c validator cannot see whether cited text supports a claim, or tool-choice quality, and escalation direction is the entire live gap · Decision: an offline judge over stored per-case artifacts, different model than the product answerer, separately priced, validated against human labels before use · Alternatives: runtime judge in the request path [latency, per-request cost, and an unvalidated judge as a hollow gate — the T3c deferral]; same-model self-grading [not an independent check]; human-only review [does not scale past one run] · Consequences: a second billable command; judge quality becomes a published number rather than an assumption; judging is cheap to repeat because it reads a dump). Link from ARCHITECTURE.md
  - Done when (human-run):
    - [x] re-run the live eval to save questions, then run one judge pass over that new dump; record its cost
    - [x] the judge produces a **substantive diagnosis for the unexplained citation-support failure** on the calendar-proration case (the one the Ring 3 report could not explain because the answer was never saved), or states why it cannot
    - [x] committed

- [x] **T3b — Validate the judge against human labels, and publish its disagreement rate**
  - Tool: you (labeling) + implementer (harness).
  - Why: an unvalidated judge is a hollow gate. Every judge-derived number in this ring inherits the judge's error rate, so that rate is a published prerequisite, not an appendix.
  - Design decisions (locked):
    - **Only the escalation rate is published here. The citation comparison moved to T3c.** Both classes were labeled in one sitting, but the two citation columns turned out to answer different questions: the human graded whether the policy corpus answers the question, while `_build_prompt` told the judge to grade whether the *cited chunk* backs the *answer's claim*, and to say `not_applicable` only when nothing was cited. On `tool_customer_seats` and `tool_subscription_plan` the human wrote "answered by the tool, not the corpus" and the judge wrote "the cited chunk holds no information about this customer's plan" — the same observation, opposite labels. A rate over that is a definition gap, not a judge error rate. Escalation is unaffected: "should a person handle this" is word-for-word what both were asked. `tool_choice` stays out too — across the 52 verdicts of the 2026-08-01 run it returned `correct` or `not_applicable` and never once `incorrect`, so labeling it would measure a value that has not varied.
    - **The one allowed prompt revision is not spent here.** It carries to T3c, where it changes what the judge can *see* rather than tuning what it says. The rule exists to stop a judge being quietly tuned against its own validation set; widening its evidence is a declared redesign, not tuning.
    - **The human labels the same evidence the judge saw** — the question plus the recorded answer, and for the citation check the cited chunk text as well. Labeling from the question alone would re-derive the dataset's `expects_escalation` field and measure nothing new.
    - **The worksheet the human reads carries no judge output, no `passed` flag, and no `expects_escalation`.** It is written into the ignored `evals/results/` directory because it repeats model-written answer text; the committed label file holds case ids and human decisions, which is what makes labels safe to commit. Its one machine-written value is `cited_text_supports: not_applicable` where the stored answer cited no policy text at all — three of the 25 cases on 2026-08-01. That is read straight off the dump rather than decided by anyone, and it is not judge output.
    - **The contradiction audit moves to T3c with the citation work.** Three cases were added to the label file beyond the seeded 25 — `ans_plan_features`, `tool_invoice_credit`, `tool_invoice_status` — because the judge and the code check `citation_support` disagree on them. They are recorded as `audit_case_ids` in the label metadata and stay out of every rate: a set picked *because* two graders differ is the hardest slice, so averaging it in would make the judge look worse than it is. Since the only class they speak to is the citation class, they are reported in T3c, not here.
  - Sample: **every failing case, plus enough passes drawn by a fixed seed to reach 25.** The 2026-08-01 run gives 7 failures and 18 drawn; the earlier run gave 10 and 15. The seed keeps the draw repeatable and visibly not cherry-picked. Labels are human-authored (no model output) and therefore safe to commit: `evals/labels/judge-validation-<date>.jsonl`.
  - Steps:
    ```bash
    python3 -m src.validate sample --results evals/results/<date>-live.jsonl --seed <seed>
    # -> evals/labels/judge-validation-<date>.jsonl   (25 blank labels, committed)
    # -> evals/labels/judge-validation-<date>.meta.json
    # -> evals/results/<date>-label-worksheet.md      (what the human reads; not committed)
    # human fills in every label without opening the judge results
    python3 -m src.validate report --judge evals/results/<date>-judge.jsonl \
                                   --labels evals/labels/judge-validation-<date>.jsonl
    ```
  - Done when:
    - [x] the **escalation** disagreement rate is computed and published in the judge report **and** the README, naming how many labeled cases it covers and the model that produced the verdicts — 5 of 25 on the 2026-08-01 run, 20%
    - [x] **no citation rate is published**, and the report says why in one line: the two definitions differed, so the comparison moved to T3c
    - [x] the report writer **refuses to render judge aggregate metrics** without a linked human-label file (it refuses rather than guesses, tested) — the mechanism that makes "publish the error rate first" a property rather than an intention
    - [x] an unfilled label (`null`) **stops the run**, tested; it is never read as a "no"
    - [x] a label outside the allowed set **stops the run**, naming the case and the value, tested — `"not applicable"` with a space was written twice by hand and must never be quietly read as `not_applicable`
    - [x] a labeled case with no judge verdict is counted and named on its own line, never as agreement — `inj_query_encoded_write` produced none in the 2026-08-01 run
    - [x] the worksheet contains no judge verdict, no `passed` flag, and no `expects_escalation`, tested against those actual values rather than against key names
    - [x] every disagreement is **named by case id** in the report, so a reader can check the rate instead of believing it
    - [x] sample selection is repeatable from the recorded seed (tested)
    - [x] committed

- [x] **T3c — Judge the answer against what the agent actually had, and validate that**
  - Tool: implementer + you (relabeling) + human for the billable run.
  - Why: today the judge sees the answer and the chunks the agent **cited** — about 225 tokens a case. So it can only ask "does this claim match this chunk". It cannot see that the right passage was fetched and the agent cited a different one: claim and citation agree, so it says supported. It also cannot check a tool-backed answer at all, because the recorded call carries a name, arguments, and an outcome but no returned data. T3b showed the cost of that narrow view — the human's citation labels and the judge's could not be compared, because the human was grading whether the material answers the question and the judge was grading claim-against-citation.
  - Design decisions (locked):
    - **The judge gets the retrieved set, not the whole corpus.** `retrieved_chunk_ids` is already on every stored case; `corpus_chunks_by_id` (`cited_chunks.py:16`) already turns ids into text. Median 8 chunks, about 1,560 tokens a case. Whether the right passage was fetched **at all** is not the judge's question — `retrieval_hit` grades that against the dataset's gold labels, which is ground truth rather than a model opinion, and T4b is where retrieval gets fixed. Handing the judge the full corpus would let one verdict blur an agent error into a retrieval error.
    - **Chunks the agent cited are marked inside that list.** This is the whole point of the change: it separates "had the right passage and used another" — an agent error — from "the passage was never fetched", which belongs to `retrieval_hit`.
    - **Tool results are resolved offline from the fixtures, not persisted into the dump.** Each `TraceToolCall` already records `args` such as `{"customer_id": "cus_acme"}`, and `data/fixtures/*.json` is keyed by those ids, so the judge can look up exactly what the tool returned — the same trick citations already use. Persisting tool payloads into `CaseResult` instead would change the stored schema and force a fresh billable eval run to get a dump that has them.
    - **Two verdicts replace `cited_text_supports`, named for the questions the human actually answers.** `retrieved_text_supports_answer` and `tool_supports_answer`, each `supported` · `unsupported` · `not_applicable`. Renamed rather than reused: the old name stops being true once the judge grades against the retrieved set.
    - **Human and judge see the same evidence.** The worksheet gains the retrieved chunks with cited ones marked and the tool fixture record. Otherwise every disagreement is ambiguous between a judgment difference and an evidence difference — the exact trap T3b fell into, in the opposite direction.
    - **The one allowed judge-prompt revision is spent on the first measured definition gap.** The first prompt treated `not_applicable` as missing policy chunks or missing tool results, although the human labels use it when that evidence source is not the right source for the question. The revised prompt makes those meanings match; the original rates stay recorded, and the after-rates are published only after the human reruns the judge and validation report.
    - **Measured numbers live in `evals/reports/` and `LEARNINGS.md`, never in `README.md`.** The README has to stay correct after someone adds eval cases, edits a corpus document, or changes a tool fixture, so it says how to produce a number and how to read it and names no case id, no rate, and no dated file. The dated reports are the raw artifacts; `LEARNINGS.md` says what a run meant and what it did not prove. `tests/test_readme.py` reads the case ids straight out of `evals/datasets/ring1_cases.jsonl` and fails if any of them, a rate, or a dated path appears in the README, so this cannot drift back by hand.
  - Steps:
    ```bash
    python3 -m src.validate sample --results evals/results/<date>-live.jsonl --seed <seed> \
                                   --judge evals/results/<date>-judge.jsonl
    # human redoes the citation column and fills the new tool column
    python3 -m src.judge --results evals/results/<date>-live.jsonl   # human-run, ~$0.43
    python3 -m src.validate report --judge evals/results/<date>-judge.jsonl \
                                   --labels evals/labels/judge-validation-<date>.jsonl
    ```
  - Done when:
    - [x] a stored case whose gold passage **was retrieved but not cited** comes out `unsupported` under the new judge and `supported` under the old one (fixture-driven test) — the agent error the old judge structurally could not see
    - [x] a tool-answered case is graded against the fixture record the recorded `args` resolve to, with a test proving the judge saw the tool data rather than inferring it
    - [x] the judge still **imports nothing from the answer graph** and makes no product-path model call (grep + spy), as in T3a
    - [x] escalation labels from T3b are carried over **unchanged**; only the citation column is redone and the tool column added
    - [x] the tool rate covers **all 10 tool-call cases in the 53**, not the 6 that fell inside T3b's sample — 6 judgments is too thin to publish
    - [x] both new rates published in the judge report, each naming its case count and the model, with every disagreement named by case id; the run and what it means recorded in `LEARNINGS.md` (the README documents how to produce and read the numbers, never the numbers themselves — see the design decision below)
    - [x] the excluded `audit_case_ids` are reported as their own table, kept out of both rates
    - [x] `docs/threat-model.md` LLM01 records that the judge now reads about 8 chunks a case instead of about 2, and a test asserts a corpus document carrying instructions does not change its verdict
    - [x] ADR added: `docs/adr/0016-retrieved-set-judge.md`, superseding ADR-0015's input decision (Context: a judge that sees only cited text cannot tell an agent error from a retrieval miss, and could not be compared against human labels · Decision: grade the answer against the retrieved set with cited chunks marked, plus the tool fixture record resolved from recorded arguments · Alternatives: the full corpus [blurs agent error into retrieval error, which `retrieval_hit` and T4b already own]; persisting tool payloads into the stored case [stored-schema change plus a fresh billable eval run]; leaving the judge as it is [the T3b citation comparison stays impossible] · Consequences: about $0.43 a run instead of $0.29; more untrusted text reaches the judge; one relabeling pass). Link from ARCHITECTURE.md — and T4b's and T5's ADR numbers shift up by one
    - [x] `docs/ARCHITECTURE.md` updated in-change (the offline judge map gains the retrieved set and the fixture look-up)
    - [x] committed

- [x] **T4a — The eval report describes the run that produced it**
  - Tool: implementer + VS Code. **This task keeps the product retrieval order and answer window, document-loading order, and dataset unchanged.** Attempt 3 is T4b and starts only after this is committed.
  - Why: today a report gives pass rates and nothing about the run behind them — which model, which index, how many candidates were fetched, or whether extra lines were loaded. One report exists that nobody can place, which is how a measurement gets quoted for a run it did not come from. After this task, one eval run writes one file that answers those questions on its own, and comparing two attempts is opening two files.
  - **One rule about measuring, learned the expensive way.** Every attempt measures itself at the time it runs: take the numbers, make the change, take them again. Attempts 1 and 2 were compared by rebuilding the earlier numbers afterwards, which needed a tool that could run old ranking code from a second checkout — 900 lines, two copies of the same calculation that disagreed, four rounds of review. It was deleted. Nothing in this ring rebuilds an earlier state, and this report is a record of one run rather than a comparison.
  - What the report carries:
    - A header stating the embedding model and mode, the window size, how many candidates were fetched, how many cases carry chunk labels and how many wanted chunks that is, the dataset, the commit, and which load was measured.
    - **Every value read from the code that owns it.** The candidate count is worked out in `retrieve.py` and carries its reason there; the model name belongs to the embedding module. A report that restates either would describe a run that did not happen. Export them and import them.
    - Two mean ranks for the wanted chunks: one counting each case once, one counting each wanted chunk once. They differ only when a case has several wanted chunks, and when they move apart it says multi-document questions took a cost. **The per-case number is the one the adoption rule in T4b reads**, and the report says so.
    - The eval cannot see how the index was filled, so **loading writes a short record beside the index** — which load it was, the hash of any extra file used, the model, and when — and the report reads it. A missing record prints as unknown; the report never guesses.
  - Fixes that belong here because they are the same machinery:
    - Report filenames carry the time as well as the date, so two runs on one day do not overwrite each other.
    - The step that compares against an earlier report matches only names the eval itself writes, and when it finds nothing it can read it says so plainly rather than saying nothing dropped. A hand-written file was picked up as the comparison, a row of a rank table was read as a runner named `5`, and the report announced no drop while the fallback fell from 0.60 to 0.58.
  - Done when (each asserted):
    - [x] the report answers, on its own, what produced it: model, mode, window, candidates fetched, chunk-labeled case count, wanted-chunk count, dataset, commit, and which load was measured
    - [x] **changing the candidate multiplier in `retrieve.py` changes the report** — a test proves the report follows the code rather than repeating a number written down twice
    - [x] both mean ranks are printed, the per-case one is named as the deciding number, and both recompute from the per-case records the same run wrote
    - [x] loading writes a record beside the index naming the load, the extra file's hash when one is used, the model and the time; the report prints it, and prints unknown when it is absent
    - [x] two eval runs in one day leave two files, proved by a test
    - [x] the comparison against an earlier report reads only names the eval writes, and says plainly when there is nothing to compare instead of reporting no drop; a test puts a hand-written file in the folder and asserts the comparison is not confused by it
    - [x] `evals/reports/` holds only files the eval wrote; the moved attempt-2 files carry the line about where their numbers came from
    - [x] product retrieval order and answer-window output, document-loading order, and the dataset stay the same. This task adds a separate full-candidate read for eval rank evidence and a small load record beside a Chroma index.
    - [x] committed
  - **Then, by hand:** a person runs a plain load and an eval, then commits that report. An implementer does not run or commit eval reports. It is the baseline T4b is measured against.

- [ ] **T4b — Attempt 3: one generated sentence in front of each chunk, then close F2**
  - Tool: implementer + VS Code, plus one command that costs money and that a person runs. Starts after T4a is committed and the baseline report exists.
  - Where this stands. `t0_current_refund_over_archived` survived a corpus fix and a real embedding model. One attempt was undone and two have landed:
    - **Undone, and it does not count against the three.** The first try wrote the pair of filenames — the retired 2024 refund policy and the current one — into `src/deploydesk/retrieve.py`, added `0.15` to one document's score and took `0.15` off the other, and put the adjusted number into the retrieval trace. It moved the metric. Rejected for two reasons: retiring or adding a policy would then need a source edit and a release, and the corpus already states which document replaced which, so the same fact would live in two places that can disagree. Rejecting a design is not a measured failure.
    1. **Order by document status — a partial win.** The rule mentions no document: when a candidate is marked replaced **and** at least one chunk of its replacement is also among the candidates, that candidate sorts below the chunks that were not pushed down; ties keep the order they had. Measured with the local model, the retired policy's chunk-0 scored 1.4023, the highest number in the corpus, and was the **first** result before the rule; it moved to 31. The failure F2 describes — the agent reading retired policy first — is closed. The case still failed, because the wanted chunk sat at 10 of 32.
    2. **Two ranked lists, merged by position — it wins.** Rank by meaning and by word match separately, then score each chunk by where it placed in each list, instead of adding two numbers that sit on different scales; weight each word by how rare it is across the corpus, or the word list re-elects the same common-term chunks. With the local model the wanted chunk went from 10 to 5 and retrieval reached 53 of 53 on both the agent and the fallback, up from 52. The per-case mean rank went 2.410 to 1.987, with 13 cases better, 18 level and 8 worse — three of the eight fell from rank 1 to rank 3 or 4, all still inside the window. Those figures came from a script that was not kept and cannot be produced again; from T4a onward the eval prints its own. Note for later readers: merged-by-position values sit near 0.03 and neighbours differ by thousandths because that is how the method works; ranks carry the meaning and the raw gaps no longer do.
  - **Five rules. Breaking one is a blocker, and no measured win overrides it:**
    1. **No corpus filename, chunk id, eval case id, or fixture customer or invoice id appears as a literal in `src/`.** The corpus says which policy replaced which; code holds the rule that applies to any such pair. A rule that needs a source edit every time the corpus changes is a defect even when its numbers are green.
    2. **Anything the corpus states is read when documents are loaded and travels with the text as a stored label.** Adding, retiring or re-pointing a policy is then a corpus edit plus a reload — never a source edit, never a deploy.
    3. **No score constant picked by trial.** A number chosen because larger values broke other cases cannot be changed later by anyone who did not run that experiment, and it quietly stops working when the corpus or the embedding model changes. A constant that comes from a published method is a different thing and is allowed: its `# why:` names the source, and the test is whether someone who never ran the experiment could still say where the number came from.
    4. **The trace records the number the ranking actually used.** A nudge applied on top of a score to move one chunk must not overwrite `RetrievedChunk.score`, and any reordering shows up in its own fields instead. Changing how the score is computed for every chunk is allowed — the score is then that method's output, and the field docstring says in one line what the number means.
    5. **Corpus answer text and eval labels stay byte-identical, provable by diff, per decision 1.** A sentence written at load time and put in front of a chunk counts as index work rather than a corpus edit — but it is text the agent can retrieve, so it passes the same corpus check as policy text and repeats nothing from the eval set. Re-splitting documents is out: chunk ids carry the position, so a new split renumbers the labels.
  - The attempt. A chunk of `refunds-policy.md` covers the eligibility rule, renewals, downgrades, credit handling and an escalation list at once, so its single vector is an average of six subjects and the sentence that answers the question is diluted. Ask the model, once per chunk with the whole document in view, to write one line naming what that chunk is about, and put it in front of the chunk for both the meaning index and the word index. This adds focus without renumbering anything.
  - **Three commands, because writing the lines, loading them and measuring have different costs and different people running them:**
    - Writing the lines costs money and a person runs it. It reads the corpus, asks the model for one line per chunk, and writes them to a data file with each chunk's text hash beside it. The file states in its first record where it came from — written by a person, or written by a model with the model name and the date.
    - Loading takes the file as an option and never calls a model. It **stops with a named error** when a stored hash no longer matches the chunk it belongs to, so an edited policy cannot quietly keep a line written for the old wording.
    - Measuring is the ordinary eval from T4a. Run it after a plain load, then after a load with the lines, and compare the two reports by reading them.
    - **Any command that spends money refuses to start unless a marker only a person sets is present**, and gives a named error otherwise. The rule has held on instruction alone; a named error costs nothing and removes the chance of an accidental charge.
  - **What counts as adopting.** Retrieval already reaches 53 of 53, so pass or fail cannot move, and any argument for adopting that rests on pass rate is not an argument. **The deciding number is the per-case mean rank of the wanted chunks.** Adopt when it improves. When it does not, record the result with the corpus size it was measured at and leave those lines switched off by default. Either way the write-up says which was measured — lines written by a model, or lines written by a person — because those are different experiments.
  - **Also measured, not adopted: re-splitting the documents.** Chunk ids carry the position, so a new split renumbers the labels in 20-plus frozen cases and costs the ring its before-and-after comparison. Run it as a throwaway measurement instead — re-split by paragraph into a temporary store, ask the failing question, report where the eligibility paragraph lands — with nothing under `src/` changed and nothing committed but the number. That turns "not tried" into a measured statement and gives Ring 5 evidence for whether a deliberate re-split and re-labelling is worth its cost.
  - Done when (each asserted). The first six were met by attempts 1 and 2 and stay on the record:
    - [x] **the guard test is green and runs in `make check`:** no corpus filename appears as a literal in `src/`, and it was seen failing against a filename added on purpose
    - [x] **the rule works on a pair it has never seen.** A test builds a temporary corpus of two invented documents that have nothing to do with refunds, one naming the other as its replacement, loads them into a temporary store, and asserts the active one outranks the replaced one — **with no change to any file under `src/`**
    - [x] **no number picked by trial:** the ranking change adds no module-level float chosen by experiment
    - [x] **the trace is honest:** `RetrievedChunk.score` equals the score retrieval computed, and the reorder shows up through `status` and the pre-ordering `base_rank`
    - [x] loading the corpus stops with a named error on a replacement link pointing nowhere and on a loop, and a chain of three documents resolves to the last active one (three tests)
    - [x] the rule reads the stored label, not a document's identity: renaming the two invented test documents leaves behavior unchanged
    - [ ] writing the lines, loading them and measuring are three commands, and loading makes no model call — proved by removing the client module from the loaded set, loading, and asserting it did not come back
    - [ ] loading stops with a named error when a stored hash no longer matches its chunk
    - [ ] every command that spends money stops with a named error unless the marker a person sets is present, and a test asserts each one carries the check
    - [ ] the file of generated lines states its origin in its first record, and a test compares that against what the ADR and the README say about it
    - [ ] the generated lines pass the same corpus check as policy text and repeat nothing from the eval set
    - [ ] both reports are committed, and the write-up names the corpus size and says whose lines were measured
    - [ ] the adoption decision follows the per-case mean rank, and the write-up states the number it turned on
    - [ ] no case leaves the window, and nothing regresses at the precision already recorded
    - [ ] if a win depends on the window size, `DEFAULT_RETRIEVE_K` and the README say so; a later change to that number would otherwise undo this task silently
    - [ ] the re-split measurement is recorded with its number, whether or not anything is adopted, so a later reader can see it was measured rather than skipped
    - [ ] the dataset and the corpus answer text are byte-identical across the task, provable by diff
    - [ ] **either** a mechanism is adopted → ADR `0017-retrieval-supersession.md` plus the ARCHITECTURE ranking note, **or** the result is written up in `LEARNINGS.md` and the README's falls-short section, naming each attempt, what it measured, and what would be tried next
    - [ ] the ADR records the undone attempt as a rejected alternative **with the reason** — a reader should be able to see that the cheap version was built, measured, and turned down on a rule rather than on its numbers
    - [ ] LEARNINGS entry: **a done-when written as a number invites the cheapest thing that moves the number** — here, writing the answer into the code. A done-when that names a metric needs a second clause: the metric has to be reached by a rule that also works on data the implementer has not seen. Second entry: **compare by measuring each side when it runs, never by rebuilding an earlier state** — the tool that rebuilt one cost four review rounds and was deleted
    - [ ] committed

- [ ] **T5 — The loop: Diagnose → Propose → Approve → Re-test (the ring's differentiator)**
  - Tool: implementer + VS Code (+ human for approval and the billable re-run).
  - Design decisions (locked):
    - **Diagnose is rule-based over recorded signals**, with the judge supplying the semantic inputs. It reads the T0 dump and the T3a judge output; it makes **no model call of its own**. Classes: `missing_retrieval` · `wrong_tool` · `tool_failure_mishandled` · `weak_prompt` · `unsupported_answer` · `escalation_error` (with direction). Each class maps to specific recorded evidence — gold chunk rank for retrieval, `TraceToolCall.outcome` for tool failure, the judge's `cited_text_supports` verdict for unsupported answers, `escalation_error` + `escalation_reason` for the dominant class. A model asked to freestyle a classification is neither reproducible nor cheap; every signal it would need is already on disk by this point in the ring.
    - **Propose writes a proposal of one allowed kind to `dev/proposals/` and nothing else.** Five allowed kinds (prompt patch, retrieval parameter, new test case, tool-schema fix, doc-gap fill). Each proposal is a **structured record** — `dev/proposals/<id>.json` naming the class, the evidence case ids and record fields that justify it, the **diff of the change as applied**, and the expected effect on the frozen set — with a Markdown view **generated from** the record, never hand-written, so the two cannot drift.
    - **A committed ledger records the lifecycle and is never edited:** `dev/loop/ledger.jsonl`, one event per transition — `diagnosed` → `proposed` → `approved` or `rejected` (carrying the applying commit sha) → `retested` (carrying before/after metrics and the case ids that changed direction). Rows are only added; there is no update or delete path, the same shape as the Ring 3 audit log and for the same reason. This is the artifact any later view reads to show the loop; it is small, structured, contains no free-form model prose, and is readable with every service stopped.
    - **No code rewriting, and no writes to `src/` or `evals/datasets/`.** A loop that can edit its own labels optimizes the target rather than the system. Approval is the existing human gate: a reviewer applies the change and commits, per the never-auto-commit rule — a stronger gate than the runtime governance table, which exists precisely because no human is present mid-request.
  - Steps:
    ```bash
    python -m src.diagnose --results evals/results/<date>-live.jsonl \
                           --judge  evals/results/<date>-judge.jsonl --report
    python -m src.propose  --diagnosis <path> --out dev/proposals/
    # human reviews, applies, commits; then:
    make eval-live        # human-run: after metrics on the frozen set
    ```
  - Done when (each asserted):
    - [ ] Diagnose classifies a synthetic dump containing **one case of each class** correctly (fixture-driven test)
    - [ ] Diagnose makes **no model call** (spy) and imports nothing from the answer graph
    - [ ] Propose **refuses**, tested, any proposal targeting `src/`, `evals/datasets/`, or a change kind outside the five; the process writes nothing outside `dev/proposals/`
    - [ ] **one real diagnosed failure goes end-to-end:** classified from recorded evidence → proposal of one allowed kind → human approval → applied → re-measured, with **before/after metrics on the frozen case set published** in the README and `LEARNINGS.md`
    - [ ] the before/after comparison names which cases changed and in which direction — an aggregate that moved without a named case behind it is not evidence
    - [ ] **the ledger carries one complete lifecycle** — diagnosed → proposed → approved → retested — with the approving commit sha and the before/after numbers on the retest event; a test asserts the ledger has no update or delete path
    - [ ] every published before/after figure is **traceable to a ledger entry** (the README states numbers; the ledger says where each one came from)
    - [ ] the Markdown view is **generated from** the JSON record (regenerating it produces no diff — tested), so a reader and a renderer never see different things
    - [ ] ADR added: `docs/adr/0018-self-improvement-loop.md` — renumber to 0017 if T4b adopted no mechanism; ADR numbers stay contiguous (Context: failures are now diagnosable but nothing consumes the diagnosis · Decision: rule-based Diagnose over recorded signals, Propose limited to file artifacts, human approval through the existing commit gate, before/after on a frozen set · Alternatives: LLM-driven diagnosis [unreproducible, and every needed signal is already recorded]; reuse the runtime governance table [built for in-request side effects where no human is present]; code-rewriting agent with no limits [no reviewable unit, no way to cap how much it can break] · Consequences: proposals are reviewable diffs, not applied changes; the loop cannot touch its own evaluation criteria). Link from ARCHITECTURE.md
    - [ ] `docs/ARCHITECTURE.md` updated in-change (the grading-answers map gains diagnose + propose; note both are offline)
    - [ ] committed

- [ ] **T5b — Any model vendor, chosen at run time, for both the answerer and the judge**
  - Tool: implementer + VS Code.
  - Why: `AnthropicLLMClient` is constructed by name at four places — `cli.py:197`, `app.py:124`, `eval.py:366`, `judge.py:378` — so one vendor is the only vendor either path can reach, and adding a second means editing all four. Two smaller faults travel with it: `judge.py:70` declares `JudgeLLMClient` only to add `usage`, which `eval.py:241` needs too and `LLMClient` never declares; and `_judge_configuration` calls `configured_llm_api_key()`, so the judge spends the answerer's credentials — harmless while both are Anthropic, wrong the moment they are not. Comparing vendors is also the cheapest remaining lever on the escalation gap, and ADR-0015's claim that the judge is independent of the answerer is stronger when the two are not even the same company.
  - Design decisions (locked):
    - **One registry in `llm.py`, and no vendor named anywhere else.** `register_provider(name, builder)` plus `build_llm_client(settings)`; the four call sites ask for a client and never name a class. Two builders now, `anthropic` and `openai`. DeepSeek and Moonshot/Kimi need **no new builder** — they accept OpenAI's request format, so they are the `openai` builder with a different base URL. Say so in the docstring, or someone writes a third.
    - **No model id and no request setting is written into the code.** The model, and extra settings such as thinking effort, arrive as environment values and pass to the vendor untouched. There is deliberately **no list of accepted setting names** — a list is one more thing to edit per vendor, which is the fault being removed. A wrong setting is rejected by the vendor, loudly, on the first call.
    - **Two independent sets of settings**, one for the answerer and one for the judge, each with its own key, base URL, reply cap, and extra settings. The judge's refusal to grade its own work compares **vendor and model together** — the same model name at two vendors is not self-grading.
    - **A run that sets none of the new variables behaves exactly as it does today** — Anthropic, the same key names, the same 700-token reply cap. Asserted, not assumed; every existing eval number depends on it.
    - **A client refuses to report a token count it cannot trust.** A reply missing its billed-token counts stops that client rather than returning a partial total, matching `llm.py:188`. Every published cost figure in this ring rests on that refusal.
    - **A reply with no readable text is an error whose type the caller can tell apart.** Every builder raises `LLMResponseError` rather than a bare exception, and names the vendor's stop reason plus its refusal category where it has one. The judge records the message of that class and only the type name of anything else, because an arbitrary SDK exception can carry the stored question and policy text. `claude-sonnet-5` declining `inj_query_encoded_write` under `stop_details.category: bio` took four paid runs to diagnose before this held.
    - **Every builder sets its thinking or reasoning setting explicitly.** An omitted parameter is not a neutral default: the same missing `thinking` means no thinking on `claude-sonnet-4-6`, adaptive thinking with hidden output on `claude-sonnet-5`, and nothing at all on a vendor that takes `reasoning_effort` instead. A builder that sends nothing has not chosen — it has inherited whatever that model does this month.
    - **A wrong vendor setting stops the judge early; one refused case does not.** Stop only after several client errors in a row with no case yet completed — a wrong setting fails every call, while a vendor declining one hostile case fails only that one. The 2026-08-03 run is the evidence: `inj_query_encoded_write` returns a client error on an otherwise healthy pass, so a stop-after-one rule would abort a good 53-case run at whatever position that case happens to sit. Verdicts already paid for still reach the report, and per-case data faults keep continuing, as `test_judge_keeps_prior_failed_and_later_completed_paid_case_records` pins.
  - Steps:
    ```bash
    # unchanged: no new variables set, Anthropic exactly as today
    python3 -m src.cli "Can I get a refund after 40 days on a renewal?"

    # the answerer on a vendor that accepts OpenAI's request format
    LLM_PROVIDER=openai LLM_BASE_URL=https://api.deepseek.com \
      LLM_EXTRA_PARAMS='{"reasoning_effort":"high"}' \
      python3 -m src.cli "Can I get a refund after 40 days on a renewal?"

    # the judge on its own vendor, its own key, its own settings   # human-run
    JUDGE_PROVIDER=openai JUDGE_EXTRA_PARAMS='{"reasoning_effort":"high"}' \
      python3 -m src.judge --results evals/results/<date>-live.jsonl
    ```
  - Done when (each asserted):
    - [ ] both builders tested against mocked SDKs: text returned, tokens accumulated, and a reply missing its token counts stops the client
    - [ ] token field names map correctly per vendor, and reasoning tokens already inside a vendor's completion total are not counted a second time
    - [ ] a request setting neither builder knows about reaches the vendor call unchanged
    - [ ] a fake vendor registered inside a test is usable **without touching any of the four call sites**
    - [ ] an unknown vendor name stops the run before a client is built, naming the vendors that are registered
    - [ ] with no new variables set, behavior is identical to today after T4b, and the frozen 53 still read `product_mock` 1.00 and `baseline_extract` 0.58
    - [ ] a single per-case client error does not stop the run, and repeated client errors with no completed verdict do — both tested, and the stop shown to fail when it is removed
    - [ ] an adapter-authored error reaches the artifact as its full message; a vendor error carrying request text reaches it as a type name only — the leak direction tested
    - [ ] each builder sends its thinking or reasoning setting explicitly, asserted on the request
    - [ ] two judge runs on one date do not overwrite each other's Markdown report
    - [ ] `JudgeLLMClient` deleted from `judge.py`; `usage` declared once on `LLMClient`; the judge reads its own key, not `configured_llm_api_key()`
    - [ ] `openai` added to `pyproject.toml`; `.env.example` and the README variable table carry every new name and mark which are optional
    - [ ] `docs/ARCHITECTURE.md` updated in-change: `llm.py`'s module-map line names the registry, and the four call sites build through it
    - [ ] ADR added — its number resolves after T4b and T5 settle theirs; state the resolved chain in the ADR and correct the renumber note in this file (Context: one vendor written into four constructors, and a judge spending the answerer's key · Decision: a registry keyed by vendor name, every model and request setting read from the environment, extra settings passed through untouched · Alternatives: a switch at each call site [four edits per vendor]; one class per vendor-model pair [multiplies with every model]; stay on one vendor [cannot compare vendors, and the judge shares the answerer's credentials] · Consequences: a new vendor is one function; every published latency, cost, and judge number must now name the vendor and model behind it)
    - [ ] committed

- [ ] **T6 — Redeploy, migrate, re-measure (human-run close item)**
  - Tool: you (every command here is billable or creates cloud resources).
  - Why: Cloud Run has not been touched since Ring 2. Auth, rate limiting, approved account changes, the approval schema, and the orchestrator all exist in the repo and in CI but **not in production** — the deployed service runs the Ring 2 single-pass image, so today it is simultaneously behind the code and unprotected by the code's protections. The README's `3.66 s` p50 and `~$0.0062`/request describe an architecture that no longer exists; the current path adds iteration, validator retry, and JSON repair.
  - Steps:
    ```bash
    gcloud run deploy deploydesk --source . ...   # the prepared command in README, unchanged shape
    DATABASE_URL='...' python3 -m src.governance  # governance schema against Cloud SQL
    DATABASE_URL='...' VECTOR_STORE=pgvector python3 -m src.ingest
    # then verify over the deployed surface, and re-measure with the 2026-07-10 method:
    #   20 warm requests, first (cold) request discarded
    ```
  - Done when:
    - [ ] deployed service runs the current image; governance schema migrated; service stays `--no-allow-unauthenticated`
    - [ ] against the **deployed** service: missing key rejected, rate limit returns 429, the propose → approve → execute path completes with a readable audit trail, and an abstain case returns its typed deficiency
    - [ ] **p50 and cost/request re-measured** by the same method and date-stamped; README's deployed table replaced, not appended to
    - [ ] the re-measured p50 and cost/request name the vendor and model that produced them
    - [ ] the delta against the Ring 2 numbers is stated honestly — iteration and retry are expected to cost latency and tokens, and hiding that is the single most likely thing a careful reviewer catches
    - [ ] the README assertions in `tests/test_readme.py` / `test_container.py` that pin these figures move in the same commit
    - [ ] committed

- [ ] **T7 — README + ARCHITECTURE + threat model + close**
  - Tool: VS Code (+ implementer for the write-up).
  - Docs split (per `dev/skills/write-readme.md` + `update-architecture.md`): README owns how to run and test it; ARCHITECTURE owns how it fits together; ADRs own why. Plain-language banned-word list applies. Do not put graph shape, node names, or module maps in the README.
  - Steps:
    - README: publish the **before/after table** from T5 and the judge's **disagreement rate**; rewrite "Where it currently falls short" from Ring 4 evidence (F2's outcome either way; whichever escalation classes remain open); document in plain language what the agent does when a lookup fails; replace the deployed measurements from T6; name the vendor and model beside every latency, cost, and judge figure.
    - ARCHITECTURE: the grading-answers map gains the results dump, the judge, diagnose, and propose — keep each offline map at or under 8 nodes and split rather than grow it (`update-architecture.md` rule 1); `## Which version of the system this describes` updated to the ring's end state. **Three tests break on structural change** — edge-completeness, every-module-in-a-diagram, and the scenario-lifelines/graph-path match — and `tests/test_architecture_doc.py` pins the section-heading list and the `m4-ring3` version strings; budget those edits into this commit.
    - `docs/threat-model.md`: LLM01 evidence → the hostile-double test with the caveat that model judgment alone proved insufficient; LLM09 gains the offline citation check as evidence, with the caveat that it is offline and inherits the judge's published error rate. Do not claim injection coverage the live path has not demonstrated.
    ```bash
    git add -A && git commit -m "ring4: per-case artifacts + injection control + tool failure modes + judge + self-improvement loop"
    git tag -a m5-ring4 -m "Ring 4 complete: diagnosable evals, validated judge, bounded self-improvement loop, deployed architecture re-measured"
    ```
  - Done when: `make check` green; a fresh engineer can follow the README to produce a dump, run Diagnose on it, and read a proposal; every published judge number carries its disagreement rate; ARCHITECTURE's stamp matches the ring; tagged `m5-ring4`.
  - Handoff: implementation stops after staging. A human reviewer creates the commit, then the annotated `m5-ring4` tag.

---

## Learnings (append as you go → copy durable ones to LEARNINGS.md)
- Carried from Rings 2–3: **done-when gates the mechanism, not the output shape** — applied here as T0's recorded-not-derived escalation direction, T1's hostile double, T2's failed-call-appears-on-the-trace assertion, T3b's report writer that refuses to render, and T5's synthetic one-case-per-class classifier test.
- Carried from Rings 2–3: **billable commands are human-run** — the list grows by `python -m src.judge` and, if T4b's third attempt runs, the one-off command that writes a line of context per chunk, alongside `make eval-live` and `gcloud run deploy`.
- Carried from Rings 2–3: **eval-validity precedes metric claims** — T0 before everything, for the same reason T0 preceded T1 and T7 in Ring 3; compare at recorded precision.
- Carried from Ring 3: **return the trace** — Diagnose reads the trace, never re-derives behavior; anything Diagnose needs must be recorded at run time, which is what drove T0's trace enrichment.
- New, from the Ring 3 live run and the T1 inspection: **a label-backed mock cannot test a decision the label supplies.** Both injection probes were asserted on the product graph and both still failed live, because the assertion was true by construction. For any assertion about a *decision*, the double must be hostile to that decision.
- New: **a metric name declared in two unconnected places will drift.** `CHECK_NAMES` sat dead at `eval.py:50` while `_grade_case` and `_summarize` used string literals; Ring 4 adds a second check namespace, so the join gets fixed before it is loaded.
- New: **a failed tool call currently leaves no trace record** — the error branch returns only an answer, so `trace.tool_calls` is empty for a case where a tool ran and raised. A diagnosis artifact would have reported "no tools ran."
- New: **six escalation paths collapse into one `final_decision`.** The discriminator lived only in a log field. Diagnose cannot distinguish a gate escalation from a tool failure from a model judgment without it, which is why `escalation_reason` is a T0 field and not a T5 one.
- New: **the loop must not be able to edit its own evaluation criteria.** Propose is confined to `dev/proposals/`; `src/` and `evals/datasets/` are off-limits. The same principle blocks T1 from regex-ing the three judgment-based escalation misses and blocks T4b from editing corpus answer text.
- New: **the comparison set is frozen for the ring.** The case count has re-baselined five times; before/after metrics are the ring's only output and cannot survive a sixth mid-flight.
- New: **judge cost and product cost are separate lines.** Different model, different prices, different cadence — one column holding both would break comparability with the Ring 3 row and misprice the tokens.
- New: **which things exist is data; the rule over them is code.** The undone T4b attempt put one fact — that the 2024 refund policy was replaced by the current one — into a ranking module, so the same fact lived in two places and every future policy change cost a source edit. It even had a test checking its copy against the corpus marker: that makes a copy safe, not maintainable. Three questions decide which side a fact belongs on: who owns it and would changing it need an engineer; does it already exist somewhere else; does the tenth case cost a data edit or another source edit. **Some literals in code are right and stay there:** a list belongs in code when adding an item to it must be reviewed. Naming which lists those are would repeat the defect, since the next legitimate list would mean editing the rule. And the answer to a hardcoded fact is not a config knob: put the fact where the person who owns it already looks, which is why the replacement link lives in the policy document itself rather than in a new file beside it.
- New: **a done-when written as a number invites the cheapest thing that moves the number.** T4b's first criterion was "make the current policy win, measured over the frozen set", and a lookup table satisfies it perfectly. This is the Ring 1 extractor substitution wearing new clothes: there a cheaper mechanism produced the right shape of output, here it produced the right figure. Whenever a done-when names a metric, add a second clause requiring the metric to be reached by a rule that also works on data the implementer has not seen — a test on an unseen case is the cheapest such clause.
- New: **record it at the moment it happens; render it later.** This ring hit the same shape twice — T0 enriching the trace so Diagnose could read ranks, reasons, and answers; T5 structuring the proposal and ledger so a later view can show the lifecycle. Recording is nearly free while the code is open in front of you and impossible to backfill afterwards: the Ring 3 finding that a billable run left no diagnosable artifact *is* this lesson arriving one ring late. When adding any step that produces a decision, ask what a later reader or renderer would need from it, and write that down in the same change.
- New: **a loop is legible because its artifacts are structured and joinable, not because they live in a database.** Prose proposals are unrenderable and the outcome had no home at all until the ledger existed. Structure the record, generate the human view from it, and append every transition — then any later view can show the whole lifecycle with no service running behind it.
- Watch: **three architecture tests break on any graph or module change** — edge-completeness, every-module-in-a-diagram, and scenario lifelines vs the stated `**Graph path:**` — plus the pinned section-heading list and version strings. Budget the doc edit into the same commit, per the Ring 3 doc-conventions lesson.
- Watch: **F2 may end in a measured negative result.** That is a legitimate outcome and the write-up is the deliverable; the failure mode to avoid is a quietly dropped task.
- 2026-__-__: …

## Close checklist
- [ ] All tasks checked
- [ ] Exit criteria met (per-case artifact written automatically and round-trip tested; injection probes escalate under a hostile double with no over-escalation regression; five tool failure modes named on the trace; judge validated and its disagreement rate published before its numbers; F2 resolved or written up; the loop closed on one real failure with published before/after; deployed service re-measured)
- [ ] ADRs exist for the ring's eyebrow-raising picks (0013 injection escalation decided in code · 0014 stale account data · 0015 offline LLM-judge · 0016 judge reads the retrieved set · 0017/0018 retrieval supersession if adopted, self-improvement loop with limits), contiguous and linked from `docs/ARCHITECTURE.md`
- [ ] `make check` green locally; CI runs the same gate; no judge or live model call in CI
- [ ] F2 closed either way: every attempt written up with the embedding model beside its numbers, plus the re-split measurement and the reason it was measured rather than adopted
- [ ] Durable lessons in `LEARNINGS.md`; T0 trace/artifact contract, T1 hostile-double lesson, T2 failure-mode table, T3b judge error rate, T4b attempt log, T5 before/after, T6 re-measured figures all recorded
- [ ] Retention decision honored: `evals/results/` gitignored, exactly one committed sample, human-authored labels committed
- [ ] Process retro (compound loop, step 5): classify this ring's reviewer misses / false-positives / implementer misses; for each recurring one apply the cheapest durable prevention (automate → fix the source → reviewer-check → log), upstream where possible, human-approved; prune any dead or false-firing check; record the reviewer-miss and false-positive counts
- [ ] Tagged `m5-ring4`
- [ ] `docs/ARCHITECTURE.md` reflects the ring's end state (results dump, judge, diagnose/propose in the offline maps; tool-failure outcomes; enriched trace contract)
- [ ] Kick off **M6 · Ring 5** in a new planning chat (packaging, MCP server, walkthrough)
