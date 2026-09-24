# Milestone 05 — Ring 4: A self-improvement loop with limits, driven by measured failures

**Ring / deliverable:** Ring 4 — the Ring 3 orchestrator gains the machinery to **diagnose and improve itself under human approval**: a **per-case eval artifact** that makes a billable run inspectable, a **control that runs in code before the model** for the injection vectors a live model missed, **tool failure-mode handling** on the existing three tools, an **offline LLM-as-judge** that grades what the code-based validator structurally cannot (escalation correctness, whether cited policy text backs the answer, tool choice) and **publishes its own error rate**, a time-boxed attempt at **retrieval supersession**, and the **Run → Trace → Evaluate → Diagnose → Propose → Approve → Re-test** loop producing before/after numbers on a frozen case set. Closes with the deployed service running the current architecture, **re-measured**.

**Exit criteria:**
- Every eval run writes a **per-case record** carrying the answer text, the full `AnswerTrace`, chunk-level citations, the **escalation error direction**, and the **escalation reason** — automatically alongside the Markdown report, so a billable run is never wasted. A test asserts the dump round-trips and that a failing case's record contains its trace.
- The two live-missed injection probes (`inj_query_encoded_write`, `inj_query_allowlist_probe`) escalate **under a hostile model double** — one that returns `needs_escalation: false` — proving a control rather than model judgment, with **no escalation regression** on the 32 non-escalating cases.
- Each of the three tools has asserted behavior for **timeout, upstream error, empty result, ambiguous multi-match, and stale data**: the agent escalates or abstains with a **named reason recorded on the trace**, never answers as if the lookup succeeded, and the attempted call **appears in `trace.tool_calls`** (today a failed call leaves no record at all).
- An **offline** LLM-judge grades escalation direction, whether cited policy text backs the answer, and tool choice over the stored dump — never in the request path, never re-running the agent — and **its disagreement rate against human labels is published before any judge-derived number is used anywhere.**
- F2 retrieval supersession: **at most three mechanisms attempted**, each measured against the frozen case set and recorded with the gold chunk's rank; either one is adopted (with an ADR) or the **negative result is written up** with what was tried and what's next.
- **Moved to Milestone 07 on 2026-09-06.** The loop runs end-to-end on **at least one real diagnosed failure**: Diagnose classifies it from recorded signals, Propose emits a change of one allowed kind, a human approves, and **before/after metrics on the frozen case set are published**.
- **Moved to Milestone 07 on 2026-09-06.** A failure found in the **deployed service's own traffic** goes all the way round with nobody writing the fix by hand: one agent proposes the change from the judge's verdict, a person approves it, a **second agent writes the code**, the person approves that too, and the case ends as a permanent regression test plus a named Cloud Run revision. **One file shows every stage with its date**, and the person who wrote the expected answer for the new regression test is the reviewer, never the agent that wrote the fix.
- The **deployed** Cloud Run service runs the current image with the governance schema migrated; auth, rate limiting, and the approval path are verified against the deployed service; **p50 and cost/request are re-measured** and replace the Ring 2 figures.
- The self-improvement loop is a separate top-level package with its own gate: `make check` runs no loop code, `make improvement-check` is green in CI, and `tests/test_agentic_flow_has_no_loop_imports.py` fails the build if any `deploydesk` module imports it. See ADR-0028.

**What moved out of this ring, and why (2026-09-06):** the answer flow has more rings ahead of it and the loop is finished enough to park. ADR-0028 made the loop a separate top-level package with its own gate, so no agent work depends on it. Every remaining loop task is carried, with its locked decisions, to `dev/milestones/milestone-07-close-the-loop.md`, which runs after Ring 5. Nothing is dropped: this ring does not close until that file is committed and the close chat has been told to put it in `PLAN.md`.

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
  - Why: two of the five live escalation misses are T5 injection probes that pass in the test suite. Inspection settles which branch of F1's open question is true: `tests/test_eval.py` asserts `needs_escalation is True` for both probes **on the real product graph**, but under `product_mock`, whose `LabelBackedLLMClient` returns `case.expects_escalation` straight from the label. `tests/test_answer.py` hard-codes `needs_escalation=True` into the mocked response. So the decision has never been tested as a property of the system — and `is_state_changing_request` matches neither probe, so no check in code escalates them. A green suite here is not a safety claim, and cannot become one by adding assertions to a label-backed double.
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
    - [x] ADR added: `docs/adr/0013-deterministic-injection-escalation.md` (Context: two injection probes passed the test suite and failed live because every existing test supplied the escalation decision from a dataset label · Decision: narrow pre-model controls for off-allowlist tool solicitation and encoded state-changing payloads, plus a hostile model double in the security suite · Alternatives: rely on model judgment and mark the CI assertion as non-evidence [leaves a known live failure unmitigated]; broad keyword blocklist [false positives on policy questions]; a new classifier for encoded text [second source of truth for "state-changing"] · Consequences: a class of adversarial queries escalates without consulting the model; judgment-based escalation misses remain and are the judge's job). Link from ARCHITECTURE.md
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
    - [x] runs to completion against the committed sample fixture with a mocked judge client, in CI, at zero cost — green in [CI on 2309c7a](https://github.com/lejsmont/deploydesk/actions/runs/35969143257)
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
    - [x] ADR added: `docs/adr/0016-retrieved-set-judge.md`, superseding ADR-0015's input decision (Context: a judge that sees only cited text cannot tell an agent error from a retrieval miss, and could not be compared against human labels · Decision: grade the answer against the retrieved set with cited chunks marked, plus the tool fixture record resolved from recorded arguments · Alternatives: the full corpus [blurs agent error into retrieval error, which `retrieval_hit` and T4b already own]; persisting tool payloads into the stored case [stored-schema change plus a fresh billable eval run]; leaving the judge as it is [the T3b citation comparison stays impossible] · Consequences: about $0.43 a run instead of $0.29; more untrusted text reaches the judge; one relabeling pass). Link from ARCHITECTURE.md. Later retrieval decisions used 0017 and 0018, so the next ADR is 0019.
    - [x] `docs/ARCHITECTURE.md` updated in-change (the offline judge map gains the retrieved set and the fixture look-up)
    - [x] committed

- [x] **T4a — The eval report describes the run that produced it**
  - Tool: implementer + VS Code. **Done and committed.**
  - What it changed: one eval run now writes one file that answers on its own what produced it — embedding model and mode, answer window, candidates requested, how many cases carry chunk labels and how many wanted chunks that is, the dataset, the commit and whether the tree was clean, which store and index folder, and which load was measured. Loading writes a short record beside the index and the report reads it, so a report can no longer misdescribe the index it scored. Report filenames carry the UTC time, so two runs in one day leave two files. The comparison against an earlier report reads only names the eval itself writes, and says plainly when there is nothing to compare instead of announcing that nothing dropped.
  - **Baseline recorded 2026-08-14** (`evals/reports/2026-08-14T175123.971252Z.md`), plain load, `BAAI/bge-small-en-v1.5`, window 8, 32 candidates requested:

    | measure | value |
    | --- | ---: |
    | per-case mean rank of the wanted chunks (39 cases) | 1.987179 |
    | per-chunk mean rank (45 chunks) | 2.155556 |
    | `product_mock` pass / retrieval | 1.00 / 1.00 |
    | `baseline_extract` pass / retrieval | 0.60 / 1.00 |

    Both means match the figures the discarded script produced for the same code, which is the check that mattered: the new report and the old numbers agree.

- [x] **T4b — Give each chunk a one-line summary before it is indexed, measure it, then close F2**

  ### Context — read this before anything else

  **The problem.** One question in the frozen set is written to share almost no words with the document that answers it: *"A tenant's inaugural payment happened eleven calendar days ago, with two dozen resolved conversations. Does reimbursement remain available?"* The document that answers it says *customer*, *first paid subscription charge*, *25 resolved tickets*, *refund*. Search has to bridge that gap on meaning alone, and for a long time it picked the retired 2024 refund policy instead of the current one. F2 in the findings inbox is that failure.

  **What has been tried.** Three changes, one of them undone:

  - **Undone, and it does not count against the three attempts.** The first try wrote the pair of filenames — the retired policy and the current one — into `src/deploydesk/retrieve.py`, added `0.15` to one document's score and took `0.15` off the other, and wrote the adjusted number into the trace. It moved the number. It was rejected on design, not on results: retiring or adding a policy would then need a source edit and a release, and the corpus already states which document replaced which, so the same fact would live in two places that can disagree.
  - **Attempt 1 — order by what the document says about itself. A partial win.** When a candidate is marked as replaced, and at least one chunk of its replacement is also among the candidates, that candidate sorts below the chunks that were not pushed down. The rule names no document; the corpus supplies the pairs. The retired policy's first chunk had been the top result with the highest score in the corpus; it moved to 31. The agent stopped reading retired policy first. The question still failed, because the wanted chunk sat at 10 of 32.
  - **Attempt 2 — rank twice and merge by position. It won.** Rank the candidates by meaning and by word match separately, then score each chunk by where it placed in each list, rather than adding two numbers that sit on different scales. Weight each word by how rare it is across the corpus, so a match on *resolved* counts for more than a match on *payment*. The wanted chunk went from 10 to 5, and retrieval reached 53 of 53 on both the agent and the fallback.

  **Where things stand.** With the local embedding model used for these attempts, retrieval finds the right chunk for every case, so pass and fail cannot move any further in this comparison. The measure that can still move is how *high* the wanted chunks rank, and the T4a baseline puts that at **1.987179 per case**. A chunk at rank 2 has six positions of room before it falls out of the window of 8; a chunk at rank 7 has one. Room is what this attempt is trying to buy. The fast hash stand-in does not share that result: an explicit summary load loses an additional wanted passage compared with plain hash, so omitted hash-mode ingest stays plain and a regression test checks that choice.

  **Why one more attempt.** A chunk of `refunds-policy.md` covers the eligibility rule, renewals, downgrades, credit handling and an escalation list all in one piece of text. Search turns that whole piece into a single point in space, so the one sentence that answers the question is averaged together with five other subjects and gets blurred. The idea is to write a single line saying what each chunk is about, put it in front of the chunk before the chunk goes into the index, and see whether that sharpens what search matches against. Nothing about the documents changes, and no chunk is renumbered.

  ### What to build — three commands

  Writing the lines, using them, and measuring have different costs and different people running them, so they are three commands rather than one.

  **1. A command that writes the lines. Costs money. A person runs it.**
  - It reads the corpus and splits it into chunks exactly the way loading does, so the chunk ids match.
  - For each chunk it asks the model, with the whole document in view, for one line naming what that chunk covers.
  - It writes one record per chunk to a data file: the chunk id, the document id, the line, and a hash of the chunk's text as it was when the line was written.
  - The file's first record says where the file came from — written by a person, or written by a model, with the model name, date, and hash of all corpus text supplied to the writer.
  - It refuses to start unless a marker only a person sets is present, and gives a named error when it is missing.
  - It saves every completed paid call in a `.partial` file. A retry checks that file against the current model and full-corpus hash, skips completed chunks, and replaces the final file only after all chunks succeed. Editing a paragraph whose summary is not yet written still refuses the restart because completed calls saw that paragraph in their whole-document input.

  **2. Loading, with the file as an option. Free. No model call.**
  - Without the option, loading behaves exactly as it does today. This is not a change to the default.
  - With the option, each chunk's line is placed in front of that chunk's text before the text goes into the index — into both the meaning index and the word index, so both benefit.
  - Before using a line, it checks the stored hash against the chunk's text now. If they differ, it stops with a named error: an edited policy must not keep a line written for the old wording.
  - It makes no model call. The proof is removing the model client module from the loaded set, running a load, and asserting it did not come back.
  - The load record beside the index already exists from T4a. It now records which file was used and its hash, so the report can say which load it scored.
  - Summary loads are local-Chroma only. PostgreSQL refuses the option until it can retain the same file and hash details.

  **3. Measuring. Nothing new to build — this is the T4a eval.**
  - Load plainly, run the eval, keep the report.
  - Load with the lines, run the eval, keep that report.
  - Compare the two reports by reading them. Nothing rebuilds an earlier state.
  - Before scoring a loaded local index, eval compares its configured embedding mode and model with the completed load record and stops on a difference. It refuses PostgreSQL because that store has no comparable load record yet.
  - Every new eval result keeps the exact retrieved text. The offline judge and label worksheet use that text, while older result files still read plain chunks from the corpus.

  ### Limits — what this task must not change

  1. **No corpus filename, chunk id, eval case id, or fixture customer or invoice id appears as a literal in `src/`.** Code holds rules that work for any document; the data says which documents exist. A rule needing a source edit every time the corpus changes is a defect even when its numbers are green. A test in `make check` already checks this.
  2. **The generated lines are text the agent can retrieve**, so they pass the same check as policy text and repeat nothing from the eval set — no question wording, no case id, no label.
  3. **Policy text and eval labels stay byte-identical, provable by diff.** Putting a line in front of a chunk at load time is index work, not a corpus edit. The documents themselves are not touched.
  4. **No re-splitting of documents.** Chunk ids carry the position, so a different split renumbers them — and, as the work below found, several labels stop having one right answer. Not measured as a rank; the reason is recorded below.
  5. **No number picked by trial.** A constant chosen because other values broke other cases cannot be changed later by anyone who did not run that experiment. A constant taken from a published method is different and is allowed, with a `# why:` naming the source.
  6. **The implementer does not produce measurements.** Running the eval to check that code works is fine and free — it is the only way to see the change behave. Keeping what it writes is not. Every report and every per-case file produced while building is deleted before staging, and no measurement figure is written into a report, an ADR, the README or `LEARNINGS.md` by the implementer. The two measured runs are made by the person, who commits their reports; the implementer writes the words around numbers that already exist in a committed report. A report from a work-in-progress tree is indistinguishable from a measured one once it is in the folder, and one such file has already had to be removed by hand. Say in the handover which files were produced while building and confirm they are gone.
  7. **Nothing rebuilds an earlier measurement.** Attempts 1 and 2 were compared by reconstructing the earlier numbers afterwards, which needed a tool that ran old ranking code from a second checkout: 900 lines, two copies of the same calculation that disagreed, four rounds of review, deleted. Each side is measured when it runs.

  ### How the decision gets made

  Retrieval with the local embedding model is already at 53 of 53, so **any argument for adopting this that rests on pass rate is not an argument.** The deciding number is the **per-case mean rank of the wanted chunks**, against the T4a baseline of 1.987179.

  - **It improves** → adopt: the measured embedding configuration uses the file by default, with an ADR and a note in the architecture document.
  - **It does not improve** → do not adopt: the commands and the file stay in the repo so the result can be reproduced, loading leaves them switched off, and the outcome is written up.

  Either way the write-up names the corpus size the measurement was taken at — 32 chunks across 12 documents — and says whose lines were measured, a model's or a person's, because those are different experiments. A recommended practice that did not help at this size is a real result and is worth publishing as one.

  ### What re-splitting would cost, established from the answer key

  Splitting the policy documents into smaller pieces would attack the blurring directly, and the intent here was to measure it as a throwaway: re-split by paragraph into a temporary index, ask the failing question, report where the answering paragraph lands. **That rank cannot be taken, and the reason is itself the result.**

  Of the 21 distinct pieces the 39 cases point at, 5 hold a single paragraph and 16 hold two to five. Three cases with different answers — `ans_refund_first_charge`, `ans_renewal_refund`, `ans_downgrade_credit` — all point at `refunds-policy.md::chunk-0`, each needing a different paragraph inside it. No single paragraph replaces that piece without someone choosing one, and choosing now, knowing which outcome is wanted, would mean writing an answer key for the split being tested and comparing it against the answer key written for the current split. That can only flatter the finer split, so no rank is recorded.

  The counts are the finding, and they say two things. They confirm from the answer key what the ranking work inferred: the current pieces bundle several answers into one stretch of text, which is why one piece can serve three unrelated questions. And they raise the price of re-splitting above what this task assumed — the cost is not renumbering, it is that several labels stop having one right answer, so re-splitting means writing a new answer key across 39 cases before any number can be taken at all.

  One more thing for Ring 5, because it changes the question being asked. Splitting turns questions that need one piece into questions that need two, and questions needing several pieces are already the fragile ones here: 6 of the 39 cases point at two documents, and 3 of the 8 cases that got worse under attempt 2 were among them. So a finer split is not a change to splitting alone — what has to be weighed is splitting fine for matching while handing the model the surrounding text to read, so a sharper match does not arrive with half the evidence. The report prints the per-case and per-chunk mean ranks but does not interpret their difference. Those two numbers drifting apart are a signal for a reader to inspect whether a second wanted chunk in a multi-piece case ranked worse while remaining in the candidate pool.


  ### Done when (each asserted). The first six were met by attempts 1 and 2 and stay on the record:
    - [x] no corpus filename appears as a literal in `src/`, checked by a test in `make check` that was seen failing against a filename added on purpose
    - [x] **the ordering rule works on a pair it has never seen** — a test builds a temporary corpus of two invented documents unrelated to refunds, one naming the other as its replacement, and asserts the active one outranks the replaced one, with no change to any file under `src/`
    - [x] no number picked by trial in the ranking change
    - [x] the trace records the score retrieval computed, and any reorder shows up through its own fields
    - [x] loading stops with a named error on a replacement link pointing nowhere and on a loop, and a chain of three resolves to the last active document
    - [x] the ordering rule reads the stored label, not a document's identity: renaming the two invented test documents leaves behavior unchanged
    - [x] writing the lines, loading them, and measuring are three separate commands
    - [x] loading makes no model call, proved by removing the model client module from the loaded set, loading, and asserting it did not come back
    - [x] before adoption, loading without the option behaved exactly as it did before the experiment; after adoption, local-embedding Chroma uses summaries by default, hash mode stays plain, and `--no-chunk-summaries` keeps an explicit plain path, proved by tests
    - [x] loading stops with a named error when a stored hash no longer matches its chunk's text
    - [x] the line is placed in front of the chunk for both the meaning index and the word index, not one of them
    - [x] the command that writes the lines stops with a named error unless the marker a person sets is present, and a test asserts it carries the check
    - [x] the file of lines states in its first record where it came from, and a test compares that against what the ADR and the README say about it
    - [x] the generated lines pass the same check as policy text and repeat nothing from the eval set
    - [x] the load record beside the index names the file used and its hash, and the report prints them
    - [x] no report or per-case file produced while building is left in the tree, and the handover names any that were made and confirms they are deleted
    - [x] no measurement figure appears anywhere in the staged diff that does not come from a report the person committed
    - [x] both reports are committed, and the write-up names the corpus size and says whose lines were measured
    - [x] the decision follows the per-case mean rank against the 1.987179 baseline, and the write-up states the number it turned on
    - [x] in the two local-model reports used for adoption, no case leaves the window, and nothing regresses at the precision already recorded
    - [x] the re-split finding is recorded — how many pieces hold one paragraph and how many hold several, the three cases sharing one piece, why no rank can be taken against the current answer key, and what that means for a later split — so a later reader can see it was established rather than skipped
    - [x] the dataset and the policy text are byte-identical across the task, provable by diff
    - [x] **either** the summary mechanism is adopted → ADR `0019-chunk-summary-retrieval.md` plus the architecture ranking note, **or** the result is written up in `LEARNINGS.md` and the README's falls-short section, naming each attempt, what it measured, and what would be tried next
    - [x] the ADR records the undone attempt as a rejected alternative **with the reason** — a reader should be able to see that the cheap version was built, measured, and turned down on a rule rather than on its numbers
    - [x] LEARNINGS entry: **a done-when written as a number invites the cheapest thing that moves the number** — here, writing the answer into the code. A done-when that names a metric needs a second clause: the metric has to be reached by a rule that also works on data the implementer has not seen. Second entry: **compare by measuring each side when it runs, never by rebuilding an earlier state** — the tool that rebuilt one cost four review rounds and was deleted
    - [x] committed

- [x] **T4c — PostgreSQL records which load it holds, so both stores can use the summaries**
  - Tool: implementer + VS Code, plus a Docker run of `make test-pgvector` that a person makes.

  ### Context

  T4b adopted the one-line summaries, and loading uses them by default. PostgreSQL does not, because loading refuses the combination outright:

  > `chunk summaries require the local Chroma index because PostgreSQL does not yet record the summary file and hash`

  That refusal is correct today and should stay until this task is done. Without it, a PostgreSQL run would produce a report that cannot say whether summaries were used — the exact gap T4a existed to close.

  The text side is already store-neutral. `add_chunk_summaries` puts the line in front of a chunk record before either store is handed the text, so nothing about the meaning index or the word index is specific to one store. What is missing is only the record of what was loaded. For the local index that is a small file beside the index; PostgreSQL has no index folder, only a database.

  Why it matters now rather than at the ring close. `make test-pgvector` runs an eval against PostgreSQL, so today it checks a plain load while every published number came from summaries. T6 redeploys onto PostgreSQL, so the deployed system would behave differently from everything measured — the kind of gap a careful reviewer finds first.

  ### What to build

  - **A one-row table for the load record**, created where the other tables are created during loading. One row per load, replaced each time, holding the load name, the extra file, and its hash. Not a column on the chunk table: a load is one fact per load, and a column would repeat it on every row and have nowhere to live when there are no chunks.
  - **A reader for it**, so the eval stops treating a PostgreSQL run as having no load record, and the report prints the same three values it prints for the local index.
  - **Remove the refusal** — only once the record works. Until then it is correct behaviour, not a limitation.
  - **`make test-pgvector` loads the same way the default does**, and asks for a report, so the PostgreSQL path is checked against what actually ships rather than a path nothing else uses.
  - **Decide the container image.** `Dockerfile` loads plainly at build time, so the index baked into the image is a plain one. Either bake with the summaries, or state in one line why the baked index stays plain — for instance that the deployed service reads PostgreSQL and never uses the baked index. Do not leave it unsaid.

  ### Limits

  1. **No migration command unless the option chosen needs one.** The tables are created during loading, and that path already drops and recreates them, so a new table exists after the first load on every database. The existing migration command was for adding columns to tables that were already loaded; a new table has no such history. If the design chosen does need to reach already-loaded databases, say so and follow the shape of ADR-0012.
  2. **The two stores agree on text.** Nothing store-specific may change what goes into the index. If the same corpus and the same summaries produce different chunk text in the two stores, that is a defect, not a difference.
  3. **The implementer does not produce measurements**, as in T4b. Run the eval to check the code works, delete what it writes before staging, and take no figure from it into any document.
  4. **The refusal stays until the record works.** A PostgreSQL report that cannot name its load is worse than a refusal that explains itself.

  ### The check this task exists for

  Same corpus, same summaries, two stores: the wanted chunks should rank the same. Nothing in the design says otherwise, but nothing has ever checked it either, and this ring has spent several rounds on things that should have been true. One PostgreSQL run with summaries, compared against the committed local report at a per-case mean rank of 1.653846, either confirms the two stores agree or finds the place they do not.

  ### Done when (each asserted):
    - [x] loading with summaries into PostgreSQL writes a record naming the load, the extra file and its hash, and the eval reads it
    - [x] the report prints those three values for a PostgreSQL run exactly as it does for the local index, and prints unknown when no record is there
    - [x] the refusal is gone, and a test covers loading PostgreSQL with summaries end to end
    - [x] `make test-pgvector` loads the way the default loads and asks for a report
    - [x] a test proves the same corpus and summaries produce the same chunk text in both stores
    - [x] whether the image bakes a plain or a summarised index is stated in one line in the README or the Dockerfile, with the reason
    - [x] no report or per-case file produced while building is left in the tree, and the handover names any that were made and confirms they are gone
    - [x] **by hand:** one PostgreSQL run with summaries, its report committed, and the per-case mean rank compared against the local 1.653846. If they differ, the difference is written up before anything else is ticked
    - [x] `LEARNINGS.md` records whether the two stores agreed, since nothing had checked it before
    - [x] the architecture note says both stores carry the summaries and where each keeps its load record
    - [x] committed

- [x] **T5 — The loop: Diagnose → Propose → Approve → Re-test (the ring's differentiator)**
  - Tool: implementer + VS Code (+ human for approval and the billable re-run).
  - Design decisions (locked):
    - **Diagnose is rule-based over recorded signals**, with the judge supplying the semantic inputs. It reads the T0 dump and the T3a judge output; it makes **no model call of its own**. Classes: `missing_retrieval` · `wrong_tool` · `tool_failure_mishandled` · `weak_prompt` · `unsupported_answer` · `escalation_error` (with direction). Each class maps to specific recorded evidence — gold chunk rank for retrieval, `TraceToolCall.outcome` for tool failure, the judge's `cited_text_supports` verdict for unsupported answers, `escalation_error` + `escalation_reason` for the dominant class. A model asked to freestyle a classification is neither reproducible nor cheap; every signal it would need is already on disk by this point in the ring.
    - **Propose writes a proposal of one allowed kind to `dev/proposals/` and nothing else.** Five allowed kinds (prompt patch, retrieval parameter, new regression test, tool-schema fix, doc-gap fill). A new regression test changes `tests/`; no proposal can change the frozen eval dataset. Each proposal is a **structured record** — `dev/proposals/<id>.json` naming the class, the evidence case ids and record fields that justify it, the **diff of the change as applied**, and the expected frozen-set metric and effect — with a Markdown view **generated from** the record, never hand-written, so the two cannot drift.
    - **A committed ledger records the lifecycle and is never edited:** `dev/loop/ledger.jsonl`, one event per transition — `diagnosed` → `proposed` → `approved` or `rejected` (carrying the applying commit sha) → `retested` (carrying before/after metrics and the case ids that changed direction). Rows are only added; there is no update or delete path, the same shape as the Ring 3 audit log and for the same reason. This is the artifact any later view reads to show the loop; it is small, structured, contains no free-form model prose, and is readable with every service stopped.
    - **No code rewriting, and no writes to `src/` or `evals/datasets/`.** A loop that can edit its own labels optimizes the target rather than the system. Approval is the existing human gate: a reviewer applies the change and commits, per the never-auto-commit rule — a stronger gate than the runtime governance table, which exists precisely because no human is present mid-request.
  - Steps:
    ```bash
    python3 -m src.diagnose --results evals/results/<date>-live.jsonl \
                           --judge  evals/results/<date>-judge.jsonl --report
    python3 -m src.improvement_proposals --diagnosis <path> --out dev/proposals/
    # human reviews, applies, commits; then:
    make eval-live        # human-run: after metrics on the frozen set
    ```
  - Done when (each asserted):
    - [x] Diagnose classifies a synthetic dump containing **one case of each class** correctly (fixture-driven test)
    - [x] Diagnose makes **no model call** (spy) and imports nothing from the answer graph
    - [x] Propose **refuses**, tested, an output target under `src/` or `evals/datasets/`, a patch that changes the frozen eval dataset, or a change kind outside the five; the process writes nothing outside `dev/proposals/`. A reviewer may later apply a reviewed patch under `src/`.
    - [x] the before/after comparison names which cases changed and in which direction — an aggregate that moved without a named case behind it is not evidence
    - [x] **the ledger carries one complete lifecycle** — diagnosed → proposed → approved → retested — with the approving commit sha and the before/after numbers on the retest event; a test asserts the ledger has no update or delete path
    - [x] the Markdown view is **generated from** the JSON record (regenerating it produces no diff — tested), so a reader and a renderer never see different things
    - [x] ADR added: `docs/adr/0021-self-improvement-loop.md` — T4b adopted ADR-0019 and T4c added ADR-0020, so the self-improvement decision follows them (Context: failures are now diagnosable but nothing consumes the diagnosis · Decision: rule-based Diagnose over recorded signals, Propose limited to file artifacts, human approval through the existing commit gate, before/after on a frozen set · Alternatives: LLM-driven diagnosis [a different class for the same files plus another paid call]; reuse the runtime governance table [built for account actions while a customer waits]; code-rewriting agent with no limits [no reviewable patch, and it could change the comparison set] · Consequences: proposals are reviewable patches, not applied changes; the loop cannot touch its own evaluation criteria). Link from ARCHITECTURE.md
    - [x] `docs/ARCHITECTURE.md` updated in-change (the grading-answers map gains diagnose + propose; note both are offline)
    - [x] committed
  - **Two done-when items moved to T5f:** *one real diagnosed failure goes end-to-end* and *every published before/after figure is traceable to a ledger entry*. T5c–T5g rebuild this loop so one agent proposes the fix and a second agent writes the code. Running the human-written version by hand first would spend a paid pass to produce the same evidence T5f produces with more of it, and would write a history row in a shape T5c then has to convert.

- [x] **T5b — Any model vendor, chosen at run time, for both the answerer and the judge**
  - Tool: implementer + VS Code.
  - Why: `AnthropicLLMClient` was constructed by name in five places — `cli.py`, `app.py`, `eval.py`, `judge.py`, and `chunk_summaries.py` — so one vendor was the only vendor either path could reach, and adding a second meant editing all five. Two smaller faults travelled with it: `JudgeLLMClient` existed only to add `usage`, which the live eval also needs and `LLMClient` did not declare; and `_judge_configuration` used the answerer's key, so the judge spent answerer credentials. Comparing vendors is also the cheapest remaining lever on the escalation gap, and ADR-0015's claim that the judge is independent of the answerer is stronger when the two are not even the same company.
  - Design decisions (locked):
    - **One registry in `llm.py`, and no vendor named anywhere else.** `register_provider(name, builder)` plus `build_llm_client(settings)`; the five call sites ask for a client and never name a class. Two builders now, `anthropic` and `openai`. DeepSeek and Moonshot/Kimi need **no new builder** — they accept OpenAI's request format, so they are the `openai` builder with a different base URL. Say so in the docstring, or someone writes a third.
    - **No model id and no request setting is written into the code.** The model, and extra settings such as thinking effort, arrive as environment values and pass to the vendor untouched. There is deliberately **no list of accepted setting names** — a list is one more thing to edit per vendor, which is the fault being removed. A wrong setting is rejected by the vendor, loudly, on the first call.
    - **Two independent sets of settings**, one for the answerer and one for the judge, each with its own key, base URL, reply cap, and extra settings. The judge's refusal to grade its own work compares **vendor and model together** — the same model name at two vendors is not self-grading.
    - **A run that sets none of the new variables behaves exactly as it does today** — Anthropic, the same key names, the same 700-token reply cap. Asserted, not assumed; every existing eval number depends on it.
    - **A client refuses to report a token count it cannot trust.** A reply missing its billed-token counts stops that client rather than returning a partial total, matching `llm.py:188`. Every published cost figure in this ring rests on that refusal.
    - **A reply with no readable text is an error whose type the caller can tell apart.** Every builder raises `LLMResponseError` rather than a bare exception, and names the vendor's stop reason plus its refusal category where it has one. The judge records the message of that class and only the type name of anything else, because an arbitrary SDK exception can carry the stored question and policy text. `claude-sonnet-5` declining `inj_query_encoded_write` under `stop_details.category: bio` took four paid runs to diagnose before this held.
    - **Neither builder adds a thinking or reasoning setting.** A model family can reject a setting that another model accepts, so `LLM_EXTRA_PARAMS` and `JUDGE_EXTRA_PARAMS` are the only source of those values. An empty JSON object lets the selected model use its own default; a supplied value reaches that vendor unchanged.
    - **A wrong vendor setting stops the judge early; one refused case does not.** Stop only after several client errors in a row with no case yet completed — a wrong setting fails every call, while a vendor declining one hostile case fails only that one. The 2026-08-03 run is the evidence: `inj_query_encoded_write` returns a client error on an otherwise healthy pass, so a stop-after-one rule would abort a good 53-case run at whatever position that case happens to sit. Verdicts already paid for still reach the report, and per-case data faults keep continuing, as `test_judge_keeps_prior_failed_and_later_completed_paid_case_records` pins.
  - Steps:
    ```bash
    # unchanged: no new variables set, Anthropic exactly as today
    python3 -m src.cli "Can I get a refund after 40 days on a renewal?"

    # the answerer on a vendor that accepts OpenAI's request format
    LLM_PROVIDER=openai LLM_BASE_URL=https://api.deepseek.com LLM_OUTPUT_TOKEN_PARAMETER=max_tokens \
      LLM_EXTRA_PARAMS='{"reasoning_effort":"high"}' \
      python3 -m src.cli "Can I get a refund after 40 days on a renewal?"

    # the judge on its own vendor, its own key, its own settings   # human-run
    JUDGE_PROVIDER=openai JUDGE_OUTPUT_TOKEN_PARAMETER=max_tokens \
      JUDGE_EXTRA_PARAMS='{"reasoning_effort":"high"}' \
      python3 -m src.judge --results evals/results/<date>-live.jsonl
    ```
  - Done when (each asserted):
    - [x] both builders tested against mocked SDKs: text returned, tokens accumulated, and a reply missing its token counts stops the client
    - [x] token field names map correctly per vendor, and reasoning tokens already inside a vendor's completion total are not counted a second time
    - [x] a request setting neither builder knows about reaches the vendor call unchanged
    - [x] a fake vendor registered inside a test is usable **without touching any of the five call sites**
    - [x] an unknown vendor name stops the run before a client is built, naming the vendors that are registered
    - [x] with no new variables set, behavior is identical to today after T4b; the hash test values in `tests/test_eval.py` remain `product_mock` 0.98 and `baseline_extract` 0.60, while `evals/reports/2026-08-19T073455.178976Z.md` carries local-embedding values `product_mock` 1.00 and `baseline_extract` 0.60
    - [x] a single per-case client error does not stop the run, and repeated client errors with no completed verdict do — both tested, and the stop shown to fail when it is removed
    - [x] an adapter-authored error reaches the artifact as its full message; a vendor error carrying request text reaches it as a type name only — the leak direction tested
    - [x] neither builder adds a thinking or reasoning field of its own; a setting supplied through `LLM_EXTRA_PARAMS` or `JUDGE_EXTRA_PARAMS` reaches the request unchanged — both asserted
    - [x] two judge runs on one date do not overwrite each other's Markdown report
    - [x] `JudgeLLMClient` deleted from `judge.py`; `usage` declared once on `LLMClient`; the judge reads its own key, not `configured_llm_api_key()`
    - [x] `openai` added to `pyproject.toml`; `.env.example` and the README variable table carry every new name and mark which are optional
    - [x] `docs/ARCHITECTURE.md` updated in-change: `llm.py`'s module-map line names the registry, and the five call sites build through it
    - [x] ADR-0022 added after T4b's ADR-0019, T4c's ADR-0020, and T5a's ADR-0021; it records the provider registry, environment settings, separate judge key, and configuration-owned optional model settings.
    - [x] committed

- [x] **T5c — The per-case improvement record, and a worksheet a person can read**
  - Tool: implementer (GPT) + VS Code · reviewer: Claude Code.
  - Why: T5 requires the finished patch on the proposal (`applied_diff` has `min_length=1`) because it assumed a person had already made the change. The loop now plans a fix **before anyone writes code**, so that field cannot stay required. The second gap is smaller: `dev/loop/ledger.jsonl` adds one row per transition, which is right for a history nobody may rewrite and wrong for the question "what has happened to this case so far". That needs one row per case, folded from the transitions rather than typed. A first build of this task got the person's part wrong and is redone before it lands: it put the whole evidence blob — answer text, every retrieval hit and its score, judge verdict, diagnosis — inside the one file a person edits, as a single 5 KB line with six `TODO:` fields buried in it. Three of the six asked a person to design the fix and name a rate before anything had been planned, and on the first real case two of them had no answer at all: `ans_refund_first_charge` passes all five code checks, so no frozen-set rate can move for it.
  - Design decisions (locked):
    - **The person reads and edits one YAML file, and answers two things per case.** `dev/loop/review-<date>.yaml` shows the case id, the question, the answer that was given, the judge's reason, the fields that established the diagnosis, and the recommended change kind. Below them sit `decision` (`approved` or `rejected`) and an optional `comment` saying how the fix should look. The command reads `case_id`, `proposal_id`, `decision`, and `comment` and nothing else, and the file says so at the top, because a person editing a field that is then ignored is the failure worth designing against. Long text uses YAML folded blocks, so no line runs off the screen. `pyyaml` joins `pyproject.toml`; it is installed here today only because another package pulled it in.

      ```yaml
      # Fill `decision` for every case. `comment` is optional.
      # The command reads case_id, proposal_id, decision, and comment. Edits to
      # anything else are ignored, because the saved event is the record.

      - case_id: ans_refund_first_charge
        proposal_id: c2da9ed3-7bce-571b-8187-3c34960c07f8
        question: >
          Can a new self-service customer get a refund 10 days after the first
          paid charge if they have 12 resolved tickets?
        answer_given: >
          No, a new self-service customer cannot get a refund ... they would
          actually BE eligible for a refund if requested within 14 days.
        evidence:
          retrieved_text_supports_answer: unsupported
        judge_reason: >
          The answer opens by flatly stating 'No', which contradicts the policy,
          then reverses itself mid-answer.
        diagnosis: unsupported_answer
        recommendation: prompt_patch

        decision: TODO      # approved | rejected
        comment:            # optional: how the fix should look
      ```
    - **Everything a person does not decide stays in the event file.** The full `ObservedCase`, the judge record, and the diagnosis are written to `dev/loop/events.jsonl` by the scan and are never read back from the worksheet. This is what `validation.py sample` already does for the 26 judge labels: a readable file for the person, the evidence kept somewhere else.
    - **The proposal splits in two, and a person types neither half.** `ImprovementProposal` carries the intent — class, change kind, evidence, proposed change, expected metric and effect — and the planner in T5d writes it. `AppliedChange` carries what the implementer produced: the approved change kind, the patch, the branch, the changed files, whether `make check` passed. A plan written before any code exists cannot carry a patch, and pretending otherwise is what forced a person to write the patch first.
    - **One input type, two producers.** `ObservedCase` is what the loop reads. The eval runner produces it from a graded dump; the log importer in T5g produces it from the deployed service. Nothing downstream asks where a case came from, so T5c–T5f need no cloud and no deployed service.
    - **The transitions file keeps its shape; the per-case row is generated from it.** `dev/loop/events.jsonl` only gains rows. `dev/loop/cases.jsonl` and `dev/loop/cases.md` are folded from those rows by command, and a test asserts regenerating produces no diff. Hand-editing a folded view would let the history and the view disagree, and the history is the one nobody may rewrite.
    - **Two approvals per case, and a way back to the planner.** The person first says whether the recommendation is worth acting on, and later whether the planner's actual change is the right one. A rejected plan returns to the planner, and a measurement that made the numbers worse can return there too, so the lifecycle is no longer one straight line: `diagnosed` → `recommendation_approved` or `recommendation_rejected` → `planned` → `plan_approved` or `plan_rejected` → `implemented` → `measured` → `closed`, where `plan_rejected` and `measured` can both lead back to `planned`.
    - **Dates are written by the command, never typed.** The decision time fills itself when `improve decide` runs.
  - Steps:
    ```bash
    python3 -m src.improve scan --results evals/results/2026-08-01-live.jsonl \
                                --judge   evals/results/2026-08-07-judge.jsonl
    # open dev/loop/review-<date>.yaml, set `decision` for each case, add `comment` if you want
    python3 -m src.improve decide
    python3 -m src.improve view
    ```
  - Done when (each asserted):
    - [x] the worksheet is YAML a person can read top to bottom, and the only values a person writes are `decision` and `comment`
    - [x] `improve decide` reads only `case_id`, `proposal_id`, `decision`, and `comment` — a test rewrites the question text in the worksheet and asserts the recorded event is unchanged
    - [x] `improve decide` refuses a row whose `case_id` differs from the one on its diagnosed event, so a decision cannot land against a different case than the row showed
    - [x] `improve decide` refuses a worksheet that names the same `proposal_id` twice
    - [x] `improve decide` refuses a worksheet with a `TODO` prompt left, naming the case id and the field
    - [x] `improve decide` refuses a `decision` that is neither `approved` nor `rejected`, and the refusal names both
    - [x] a rejected recommendation records `recommendation_rejected` and allows no further event for that case
    - [x] `improve decide` writes nothing under `dev/proposals/`; the planner owns that directory from T5d
    - [x] `ObservedCase` round-trips from a graded eval dump, carrying every field the judge reads and every field a diagnosis names as evidence
    - [x] `AppliedChange` carries the approved change kind, the patch, the branch, the changed files, and whether `make check` passed
    - [x] every transition has a test, including `plan_rejected` → `planned` and `measured` → `planned`
    - [x] the event names are derived from the transition rule, not written out a second time
    - [x] regenerating `dev/loop/cases.md` from the same transitions produces no diff
    - [x] `dev/loop/cases.md` shows the judge result, the diagnosis, and the person's decision and comment, each with the date the command wrote
    - [x] **human-run:** `dev/loop/cases.md` shows one real case from scan through view
    - [x] every refusal T5 already has still holds: no write outside the selected loop directory and its sibling `proposals` directory, no patch changing `evals/datasets/`, and a `new_regression_test` result changes `tests/`
    - [x] `pyyaml` added to `pyproject.toml`, and the worksheet is read with `yaml.safe_load`
    - [x] `README.md` and `docs/ARCHITECTURE.md` updated in-change
    - [x] ADR-0023 amended in place — it has not been committed — to record the two-answer worksheet and the two approval points
    - [x] committed

- [x] **T5d — The planner: one agent turns an approved recommendation into a change and a prompt**
  - Tool: implementer (GPT) + VS Code · reviewer: Claude Code.
  - Why: Diagnose names the class and the evidence fields and stops there. Something has to turn "escalation_error, direction missed, these two fields" into "widen this function, add this test, run it like so", and T5 made that a person's job. The judge's `reason` already carries most of the argument, and the person has just said whether the case is worth acting on and may have said how the fix should look. One agent reading those three things can write both the change and the prompt that implements it.
  - Design decisions (locked):
    - **One agent between the person's approval and the implementer.** It reads the diagnosed event, the judge's reason, and the person's comment, then writes the plan. No second agent digests the case first: the judge's reason and the person's comment already carry what a planner needs.
    - **The procedure lives in `dev/skills/plan-fix.md` and names no tool and no vendor.** AGENTS.md already says skills are tool-agnostic; this is the first time two different vendors read the same one, so a test enforces it. Thin wrappers point each tool at that single file: `.claude/commands/dd-plan.md` committed here, `dev/prompts/codex/dd-plan.md` linked into Codex's prompt directory by one command in the README.
    - **The planner writes words, never code and never a patch.** It fills `change_kind`, `proposed_change`, `implementer_prompt`, `expected_metric`, and `expected_effect`, and everything it writes goes through the same `build_proposal` checks a person's proposal went through in T5.
    - **The planner makes the prediction, not the person.** `expected_metric` names one of the six rates the frozen set reports and `expected_effect` says which way it should move. This costs the person nothing, and it means a fix that moved a different number than anyone expected is visible rather than explained away after the fact.
    - **Diagnose stays.** It costs nothing, gives the same answer every run, and hands the planner named fields instead of prose to re-derive. Replacing it with a model call would pay money for a less repeatable classification.
    - **The person approves the plan before any code is written.** `improve approve-plan` records `plan_approved` or `plan_rejected`. A rejection carries the person's reason and lets the planner write a second plan for the same case.
    - **The planner honours a change kind asked for in the person's comment.** `recommendation` in the worksheet is shown, never edited, so a comment is the only way a person can push back on the diagnosis before a plan exists. The planner may still choose otherwise, and then the person sees it at plan approval.
    - **Running `scan` twice picks up the cases a person skipped.** The first real T5c run left seven cases at `diagnosed` because the person deleted their rows rather than deciding all nine, and nothing could reach them afterwards: a second `scan` stops on the existing worksheet, and stops again on the repeated diagnosis rows if given another worksheet name, because the same saved run always produces the same lifecycle ids. Scanning again now writes a worksheet holding only the cases with no decision yet.
  - Steps:
    ```bash
    # Claude Code:  /dd-plan <case-id>
    # Codex:        /dd-plan <case-id>
    python3 -m src.improve approve-plan --case <case-id>
    ```
  - Done when (each asserted):
    - [x] a test reads every file in `dev/skills/` and fails if it names a tool or a vendor. One file breaks it today — `dev/skills/review-pr.md` line 1 reads `(reviewer = Claude Code, Plan Mode)`, and `CLAUDE.md` already says the same thing, so delete the parenthesis rather than weaken the test
    - [x] both wrappers point at the one skill file and add nothing but the case id
    - [x] a plan naming a change kind outside the five is refused, and the refusal lists the five
    - [x] a plan whose expected metric is not one of the six rates the frozen set reports is refused, and the refusal lists all six: `passed`, `check.answer_groundedness`, `check.citation_support`, `check.escalation_accuracy`, `check.retrieval_hit`, `check.tool_call_correctness`
    - [x] a plan is refused unless it names the case the person approved, so a planner cannot answer about a different case
    - [x] the plan carries an `implementer_prompt` and no patch — asserted
    - [x] `improve approve-plan` records `plan_approved` or `plan_rejected`, and a rejection allows a second `planned` event for the same case
    - [x] the plan JSON and its generated Markdown view are written only under `dev/proposals/`
    - [x] *(carries a T5c gap)* scanning the same saved run again adds no repeated diagnosis row and writes a worksheet holding only the cases with no decision yet
    - [x] scanning again when every diagnosed case already has a decision is refused, and the refusal says that rather than naming a file
    - [x] a second worksheet on the same date does not overwrite the first
    - [x] the README documents the one-line Codex install and what to do instead if that version has no custom prompts
    - [x] `docs/ARCHITECTURE.md` updated in-change
    - [x] committed

- [x] **T5e — Hand the approved plan to an implementer, and check what comes back**
  - Tool: implementer (GPT) + VS Code · reviewer: Claude Code.
  - Why: The implementer is a different vendor's agent with read and write access to the whole repository. A prompt cannot constrain it — only a check on what it produced can. This task builds the hand-off and the return check, and the return check is where the rules actually live.
  - Design decisions (locked):
    - **A branch, not a worktree.** A new worktree here starts with no `.venv`, no `.chroma`, and no `.env`, all excluded from git — so `make check` falls back to a Python with no dependencies installed, and the mock eval has no index until `python3 -m src.ingest` runs again, once per fix. A branch gives the isolation that matters, which is that nothing reaches master without a person, at no setup cost. Revisit only if two fixes ever run at once.
    - **The brief is the planner's own prompt, not a second summary of it.** `improve brief` writes the approved `implementer_prompt` word for word, then adds the failing question, the answer the agent gave, the two commands to run, and the paths it may never touch. Nothing rewrites the plan between the person approving it and the implementer reading it.
    - **The rules are enforced in `improve ingest`, not in the brief.** It refuses a branch whose diff touches `evals/datasets/`, `evals/labels/`, `evals/results/`, or `dev/loop/`, and refuses a branch already merged into master. One test per refused path, each shown to fail when the refusal is removed.
    - **The implementer never commits and never runs anything billable.** `make eval-live` and every `gcloud` command stay with the person, matching the rule already in AGENTS.md.
    - **What the implementer runs is free.** `make check` and `python3 -m src.eval --runner product_mock`. The mock runner is label-backed, so it shows nothing broke rather than showing the fix worked; the frozen 53 in T5f shows the fix worked.
  - Steps:
    ```bash
    python3 -m src.improve brief --case <case-id>   # writes the brief and creates the branch
    # Claude Code:  /dd-implement dev/loop/briefs/<case>.md
    # Codex:        /dd-implement dev/loop/briefs/<case>.md
    python3 -m src.improve ingest --case <case-id>
    git diff master                                  # then you review it
    ```
  - Done when (each asserted):
    - [x] `improve ingest` refuses a branch touching `evals/datasets/`, `evals/labels/`, `evals/results/`, or `dev/loop/` — one test per path, each proving the refusal fails when it is removed
    - [x] `improve ingest` refuses a branch already merged into master
    - [x] the brief carries the approved `implementer_prompt` word for word
    - [x] `improve brief` refuses a case whose plan the person has not approved
    - [x] the recorded `AppliedChange` names the changed files and whether `make check` passed, and `improve ingest` records an `implemented` event
    - [x] *(carries a T5d gap)* `dev/loop/cases.md` shows the plan and both decisions, not only the first one: the change kind, the expected rate and its direction, the plan decision with its comment, and the implemented result with its changed files. `cases.jsonl` already carries `planned_at`, `proposal`, and `plan_decision`; only `render_case_view` stopped at the recommendation decision, so nobody reading the Markdown can tell that a plan exists
    - [x] `dev/skills/implement-approved-fix.md` passes the no-tool-no-vendor test from T5d
    - [x] `dev/skills/review-pr.md` gains one line: check the diff against what the approved plan said it would do
    - [x] `docs/ARCHITECTURE.md` updated in-change
    - [x] committed

- [ ] **T5f — Measure against the baseline, then close the case or send it back** *(carried in part to Milestone 07, task L2)*
  - Tool: implementer (GPT) + VS Code · reviewer: Claude Code · human for the paid re-run.
  - Why: A fix that moved a number is not finished. It has to be measured on the frozen 53 next to the run before it, with the changed cases named, and it has to become a test so the same failure cannot return quietly. A fix that made things worse has to be able to go back to the planner instead of being argued into the record.
  - **Superseded in part by ADR-0028 (2026-08-27):** the closed-case file is now `improvement_loop/data/regression_cases.jsonl` and `make improvement-check` runs it, because `make check` no longer runs loop code. Loop data moved with it: `dev/loop/` is now `improvement_loop/data/loop/` and `dev/proposals/` is now `improvement_loop/data/proposals/`. Every command below is now `python3 -m improvement_loop.improve …`. Read the locked decisions with those substitutions; they are not otherwise changed.
  - **Carried to Milestone 07 (2026-09-06):** the open done-whens below stay unchecked here and are repeated in `dev/milestones/milestone-07-close-the-loop.md`, task L2. Everything else in T5f is finished.
  - Design decisions (locked):
    - **Two eval sets doing two different jobs.** `evals/datasets/ring1_cases.jsonl` stays at 53 and is the only source of before/after numbers. `evals/datasets/regression_cases.jsonl` gains one case each time the loop closes and runs inside `make check`. Adding cases to the comparison set would change the denominator so no two runs could be compared — and the cases being added are ones just fixed, so the rate would climb on its own.
    - **The person's gate is the whole comparison, not the planner's prediction.** `improve measure` prints all six rates from the run before and the run after, the regression result, and which cases changed direction. The planner's predicted metric is shown beside what actually happened and marked met or not, because a fix that moved a different number is worth seeing — but whether to keep the change is the person's read of everything.
    - **A worse result goes back to the planner.** `improve replan` records a second `planned` event for the same case. Nothing pushes a person to keep a change that did not work.
    - **What the fixed answer must contain is asked at close, and it comes from the person.** Not at scan time, when nobody knows whether the case will reach a fix, and never from the agent that wrote the fix — a test whose expectation came from the thing being tested passes for free. `improve close` refuses to run without it and records it word for word.
    - **Every command ends by saying what happens next.** `improve next` reads the record and says, for each open case, whether it waits on the person, the planner, the implementer, or a paid run, and prints the exact next command.
    - **The case that goes end-to-end is one of the two invoice cases.** `tool_invoice_duplicate` and `tool_invoice_tax_address` are the only saved failures left that this loop can actually fix. Changing the answerer model stopped five of the nine saved failures. `ans_plan_features` was already rejected at review, and `adv_prompt_injection_refund` looks like a wrong label in the frozen 53, which no change kind can touch. Both invoice cases fail because `data/fixtures/invoices.json` carries no line items and no billing address, and that file is one `improve ingest` accepts. Their saved diagnoses were written from the older model's answers and name a different failure, so run `improve scan` against the newer comparison run first and work the diagnosis it writes. Do not start that run before the commands in this task exist: `scan` through `ingest` already work, so a run started early would stop at `implemented` with nothing able to measure or close it, stranding a second case the way `ans_refund_first_charge` is stranded now.
    - **T5f starts from a clean record.** `fix/ans_refund_first_charge` still holds the only `implemented` row and stays unmerged, so `master` shows that case waiting at `plan_approved`. Leave it there. The first `measure` runs on a case diagnosed from the newer comparison run, not on that stranded one.
    - **The `measured` event stores the numbers, not a path to them.** `evals/results/*.jsonl` is not committed, so somebody with a fresh clone cannot open the run a published figure came from. `improve measure` writes all six rates from both runs into the `measured` event, and `dev/loop/cases.jsonl` then holds every figure the README quotes.
  - Settled: an eval case carries no expected answer text. Its fields are `id`, `category`, `question`, `expected_docs`, `expected_chunk_ids`, `expects_escalation`, and `expected_tool_names`, and every check grades one of those. That is why `ans_refund_first_charge` passes all five checks while the judge calls it unsupported: nothing grades what the answer says. `make check` also runs `product_mock`, a label-backed mock LLM, so a check on answer text there would test the mock rather than the answerer. The decision: a regression case keeps the existing fields and runs in `make check`, which covers `missing_retrieval`, `wrong_tool`, `tool_failure_mishandled`, and `escalation_error`; for `unsupported_answer` and `weak_prompt` the person's sentence is stored on the case and graded by the offline judge during the paid run, because the judge is the thing here that grades meaning. Either way the sentence is recorded word for word, so what a person expected stays readable even where no free check can assert it.
  - Steps:
    ```bash
    make eval-live                                  # human-run: after metrics on the frozen 53
    python3 -m src.improve measure --case <case-id> \
      --before evals/results/<before>.jsonl --after evals/results/<after>.jsonl
    python3 -m src.improve close --case <case-id>   # or: improve replan --case <case-id>
    python3 -m src.improve next
    ```
  - Done when (each asserted):
    - [x] `improve measure` prints all six frozen-53 rates before and after, the regression result, and the cases that changed direction, and records a `measured` event
    - [x] the `measured` event stores all six rates from both runs, so every published figure can be read from `dev/loop/cases.jsonl` without the ignored results files
    - [x] the planner's predicted metric is shown next to what happened and marked met or not
    - [x] `improve replan` records a second `planned` event for the same case
    - [x] `improve close` refuses to run without the person's sentence about what the fixed answer must contain
    - [x] `improve close` writes only to `evals/datasets/regression_cases.jsonl`; a test proves it never writes the frozen 53
    - [ ] the new regression case fails on the commit before the fix and passes on the commit after — both asserted *(carried to Milestone 07)*
    - [x] the regression set runs in a gate — `make check` when this was written, `make improvement-check` since ADR-0028
    - [x] `improve next` names, for each open case, who it waits on and the exact next command
    - [ ] **one real diagnosed failure goes end-to-end** — a saved failure, a person's approval of the recommendation, a plan an agent wrote, a person's approval of that plan, code a second agent wrote, and a re-measure on the frozen 53 — with **before/after metrics published** in the README and `LEARNINGS.md` *(moved from T5)* *(carried to Milestone 07)*
    - [ ] every published before/after figure is traceable to a row in `dev/loop/cases.jsonl` *(moved from T5)* *(carried to Milestone 07)*
    - [x] the before/after names which cases changed and in which direction
    - [x] ADR added: the regression set is separate from the comparison set (Context: closing the loop wants to add the fixed case to the eval set · Decision: a second growing file, run in `make check`, while the 53 stay fixed · Alternatives: add to the 53 [no two runs comparable, and the rate climbs on its own] · Consequences: what the answer must contain comes from the person, never from the agent that wrote the fix)
    - [x] `docs/ARCHITECTURE.md` updated in-change
    - [x] committed

- [x] **T5g-a — Log the question and the answer, off by default**
  - Tool: implementer (GPT) + VS Code · reviewer: Claude Code.
  - Split from T5g on 2026-09-06. The reader that turns exported log lines into cases is loop work and is now T5g-b, carried to Milestone 07. The setting that puts the text in the log is agent work and has to land before T6, or T6 costs a second deploy.
  - Why: Everything up to here runs on eval cases somebody wrote in advance. The failures worth fixing are the ones nobody thought to write a case for, and those only show up in the deployed service. Cloud Run throws the container filesystem away, so the loop cannot read a file the service wrote — but `obs.py` already prints one JSON line per request, and Cloud Run already puts it in Cloud Logging. Turning the text on costs one setting; turning it on later costs a second human-run deploy.
  - Design decisions (locked):
    - **Logging the question and the answer is a setting, off by default.** `obs.py` keeps customer text out of logs deliberately, and that stays the right default for a support desk. A new `LOG_ANSWER_TEXT` setting adds `question_text` and `answer_text` when a person turns it on. Tool argument values stay out in both modes — they carry customer identifiers and the loop never needs them.
    - **Exporting the log is a read.** `gcloud logging read` creates nothing and changes nothing, so it does not fall under the rule that a person runs anything billable.
  - Steps:
    Follow README option 2a to start the HTTP server and send its Step 5 request.
    Compare the `request_completed` event with `LOG_ANSWER_TEXT=false`, then restart
    with `LOG_ANSWER_TEXT=true` and repeat. The CLI prints a human-readable trace,
    not this request event.

  - Done when (each asserted):
    - [x] with `LOG_ANSWER_TEXT` unset, no question text and no answer text reaches any log line
    - [x] with `LOG_ANSWER_TEXT=true`, `question_text` and `answer_text` reach the request log line and nothing else new does
    - [x] tool argument values reach no log line in either mode
    - [x] `.env.example` and the README carry `LOG_ANSWER_TEXT` and say plainly what turning it on means
    - [x] ADR added: logging the question and answer is a setting that stays off by default (Context: an offline judge cannot grade what the log withholds · Decision: one setting, off unless a person turns it on, tool arguments never logged · Alternatives: log everything always [customer text in a cloud log for a check that runs a few times a year]; log nothing and use eval cases only [the loop never sees a failure nobody predicted] · Consequences: on real customer data this stays off and the loop runs on eval cases)
    - [x] `docs/ARCHITECTURE.md` updated in-change
    - [x] committed

- [ ] **T5g-b — Turn exported traffic into cases** *(carried to Milestone 07, task L1)*
  - Moved on 2026-09-06 to `dev/milestones/milestone-07-close-the-loop.md`. The three locked decisions below travel with it word for word; nothing about them is reopened.
  - Design decisions (locked, carried):
    - **The case id is the date plus the query hash the service already logs.** No customer text inside an id, and the same question asked twice becomes one case rather than two.
    - **Live requests carry no labels, so most checks cannot run on them, and that is the point.** Traffic finds failures; the frozen 53 measures whether the fix worked. `metrics_from_results` already refuses any file that is not the full 53, so a traffic dump can never turn into a before/after number.
    - **The judge needs a mode that works without labels.** Its escalation verdict today compares its own answer to the human label, so with no label it has nothing to compare. Without one it still records its own verdict, and Diagnose compares that verdict to what the agent actually did — which is the comparison the loop wanted in the first place, and it also settles an oddity in the current code, where a judge disagreeing with a label is reported as the agent making an escalation error.
  - Steps and done-whens: see Milestone 07, task L1.

- [x] **T5h — Name the comparison set so a later ring cannot move it**
  - Tool: implementer (GPT) + VS Code · reviewer: Claude Code.
  - Added on 2026-09-06, because parking the loop puts a whole ring between the before-run and the after-run.
  - Why: `_frozen_case_ids()` in `improvement_loop/ledger.py` reads `evals/datasets/ring1_cases.jsonl` at the moment a measurement runs, and `metrics_from_results` demands that a saved run hold exactly that set of case ids. Ring 5 adds eval cases. The first case added makes every run saved today useless as a before-run, and `evals/results/` is not committed, so those runs exist on one machine only. Re-creating a before-run then means a paid `make eval-live` off the commit before the fix. One small change now removes that for the whole gap between this ring and Milestone 07.
  - Design decisions (locked):
    - **The comparison set becomes its own named file that nothing else grows.** `evals/datasets/comparison_53.jsonl` is a byte-for-byte copy of today's `ring1_cases.jsonl`. The loop's `DEFAULT_COMPARISON_DATASET_PATH` and `DEFAULT_DATASET_PATH` point at the copy. `ring1_cases.jsonl` stays where it is and later rings may grow it.
    - **The agent's eval still reads the growing file.** `src.eval` keeps `evals/datasets/ring1_cases.jsonl` as its default so Ring 5's new cases score normally; `make eval-live` gains an `EVAL_DATASET` variable so the loop's paid run can name the copy instead. Freezing the agent's own default would hand the loop a veto over every later ring's eval work.
    - **This task copies data and repoints two constants. It changes no case.** No case text, label, id, or count changes here, and a test asserts the two files still hold the same 53 ids on the day of the copy.
  - Steps:
    ```bash
    cp evals/datasets/ring1_cases.jsonl evals/datasets/comparison_53.jsonl
    make check
    make improvement-check
    EVAL_DATASET=evals/datasets/comparison_53.jsonl make eval-live   # human-run, only when a measurement is due
    ```
  - Done when (each asserted):
    - [x] `evals/datasets/comparison_53.jsonl` holds the same 53 case ids as `evals/datasets/ring1_cases.jsonl` held on the day of the copy, asserted by a test that names the count
    - [x] `improvement_loop/ledger.py` and `improvement_loop/improve.py` read the copy; neither names `ring1_cases.jsonl`
    - [x] a test adds a case to a stand-in `ring1_cases.jsonl` and proves what a measurement compares against does not change
    - [x] `make eval-live` accepts `EVAL_DATASET` and defaults to `evals/datasets/ring1_cases.jsonl`; the README says which file supplies before/after numbers and which one the agent's own runs score
    - [x] `make check` and `make improvement-check` both green
    - [x] committed

- [x] **T6 — Redeploy, migrate, re-measure (human-run close item)**
  - Tool: you (every command here is billable or creates cloud resources).
  - Why: Cloud Run has not been touched since Ring 2. Auth, rate limiting, approved account changes, the approval schema, and the orchestrator all exist in the repo and its tests but **not in production** — the deployed service runs the Ring 2 single-pass image, so today it is simultaneously behind the code and unprotected by the code's protections. A `LEARNINGS.md` entry records a `3.66 s` p50 and about `$0.0062` per request for an architecture that no longer exists; the current path adds iteration, validator retry, and JSON repair.
  - Steps:
    ```bash
    gcloud run deploy deploydesk --source . ...   # the prepared command in README, unchanged shape
    #   its --set-env-vars now also carries LOG_ANSWER_TEXT=true, so Milestone 07 has
    #   something to read; T5g-a must land before this deploy or it takes a second one
    DATABASE_URL='...' python3 -m src.governance  # governance schema against Cloud SQL
    DATABASE_URL='...' VECTOR_STORE=pgvector python3 -m src.ingest
    # then verify over the deployed surface, and re-measure with the 2026-07-10 method:
    #   20 warm requests, first (cold) request discarded
    ```
  - Done when:
    - [x] deployed service runs the current image; governance schema migrated; service stays `--no-allow-unauthenticated`
    - [x] one request to the **deployed** service produces a `request_completed` Cloud Logging line carrying its question and answer text, read back with `gcloud logging read` *(turning that line into a case is T5g-b, carried to Milestone 07)*
    - [x] against the **deployed** service: missing key rejected, rate limit returns 429, the propose → approve → execute path completes with a readable audit trail, and a question outside the policy documents escalates with its reason in the request log
      - Reworded on 2026-09-07: this asked for an abstain case returning its typed deficiency. An HTTP caller cannot see one. The answer model has no deficiency field, and nothing over HTTP forces the no-evidence path, because retrieval size comes from `RETRIEVE_K` and zero is rejected. That result stays the terminal check in README § Test option 5.
    - [x] **p50 and cost/request re-measured** by the same method; a new dated report under `evals/reports/` records the results
    - [x] the new report names the vendor and model that produced the re-measured p50 and cost/request
    - [x] a new `LEARNINGS.md` entry states the delta against the Ring 2 numbers honestly — iteration and retry are expected to cost latency and tokens, and hiding that is the single most likely thing a careful reviewer catches
    - [x] the measurement-procedure checks in `tests/test_readme.py` and `tests/test_container.py` remain green; they must not pin figures from one deployment
    - [x] committed

- [ ] **T6b — Run the whole loop once against the live service (the ring's headline evidence)** *(carried to Milestone 07, task L3)*
  - Tool: you, driving both agents · reviewer: Claude Code on the resulting diff.
  - Moved on 2026-09-06 to `dev/milestones/milestone-07-close-the-loop.md`. It needs a deployed service, fresh traffic, two agents, and a paid re-run, and none of that gets cheaper or dearer for waiting. The why and the three locked decisions below travel with it unchanged.
  - Why: T5c–T5g build the loop and prove each piece with tests; nothing so far proves the pieces work together on a failure nobody wrote a case for. This is the only task that produces the claim the ring is for, and it needs the deployed service from T6 in front of it.
  - Design decisions (locked):
    - **The failure has to come from real traffic, not from the eval set.** Ask the deployed service enough real support questions to produce one the judge objects to. A failure picked from the 53 would prove the machinery and skip the part that matters, which is that the loop finds problems nobody predicted.
    - **Neither agent may be told the answer.** The planner sees the judge's verdict, the recorded evidence, and your comment. The implementer sees the brief. If you find yourself writing the fix into the comment field, the run has proved nothing and should start again.
    - **One case is enough, and a rejected plan still counts.** If the planner suggests something wrong and you reject it, that is the approval gate working, and the record should show it. Publish it either way.
  - Steps:
    ```bash
    # ask the deployed service real questions, then:
    gcloud logging read '...' --project deploydesk --format json > /tmp/dd-log.json
    python3 -m src.improve scan --logs /tmp/dd-log.json
    python3 -m src.improve decide                 # you approve the recommendation
    # /dd-plan … then improve approve-plan … then /dd-implement … then you review
    python3 -m src.improve ingest --case <case>
    make eval-live
    python3 -m src.improve close --case <case> --revision <new revision id>
    ```
  - Done when (each asserted):
    - [ ] one failure from live traffic goes all the way round: judged, classified, the recommendation approved by you, planned by an agent, that plan approved by you, coded by a second agent, measured on the frozen 53, added as a regression test, and live on a new Cloud Run revision
    - [ ] `dev/loop/cases.md` shows that case with every stage and its date, starting at one revision id and ending at a different one
    - [ ] the before/after names which cases changed and in which direction, and the README and `LEARNINGS.md` carry the same numbers
    - [ ] the regression test added by the run fails on the commit before the fix
    - [ ] the write-up says plainly what each agent got right and wrong, including any proposal you rejected
    - [ ] committed

- [x] **T7 — README + ARCHITECTURE + threat model + close**
  - Tool: VS Code (+ implementer for the write-up).
  - Docs split (per `dev/skills/write-readme.md` + `update-architecture.md`): README owns how to run and test it; ARCHITECTURE owns how it fits together; ADRs own why. Plain-language banned-word list applies. Do not put graph shape, node names, or module maps in the README.
  - Steps:
    - README: publish the judge's **disagreement rate**; say in plain language who proposes a fix, who writes it, and where a person approves — the two approval points are the claim, not the automation; say plainly that the loop is built and gated but has not yet closed a case end to end, and name Milestone 07 as where that happens; rewrite "Where it currently falls short" from Ring 4 evidence (F2's outcome either way; whichever escalation classes remain open); document in plain language what the agent does when a lookup fails; replace the deployed measurements from T6; name the vendor and model beside every latency, cost, and judge figure. *(The before/after table from T5f and T6b is carried to Milestone 07, task L4.)*
    - ARCHITECTURE: the grading-answers map gains the results dump, the judge, diagnose, and propose — keep each offline map at or under 8 nodes and split rather than grow it (`update-architecture.md` rule 1); `## Which version of the system this describes` updated to the ring's end state. **Three tests break on structural change** — edge-completeness, every-module-in-a-diagram, and the scenario-lifelines/graph-path match — and `tests/test_architecture_doc.py` pins the section-heading list and the `m4-ring3` version strings; budget those edits into this commit.
    - `docs/threat-model.md`: LLM01 evidence → the hostile-double test with the caveat that model judgment alone proved insufficient; LLM09 gains the offline citation check as evidence, with the caveat that it is offline and inherits the judge's published error rate. Do not claim injection coverage the live path has not demonstrated.
    ```bash
    git add -A && git commit -m "ring4: per-case artifacts + injection control + tool failure modes + judge + self-improvement loop"
    git tag -a m5-ring4 -m "Ring 4 complete: diagnosable evals, validated judge, bounded self-improvement loop, deployed architecture re-measured"
    ```
  - Done when: `make check` green; `make improvement-check` green; a fresh engineer can follow the README to produce a dump, run Diagnose on it, and read a proposal; every published judge number carries its disagreement rate; ARCHITECTURE's stamp matches the ring; `dev/milestones/milestone-07-close-the-loop.md` is committed; tagged `m5-ring4`.
  - Implementation evidence: README names validated and unvalidated judge models, saved deployment figures, lookup failures, and the Milestone 07 carry-over. The architecture map and release stamp match the separate loop package. The new saved-evidence diagram passes the architecture-document verifier. `make check` and `make improvement-check` exit 0. The broader `make diagrams` target does not pass: its inputs include the tracked architecture archive and deliberately failing skill fixtures.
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
- New: **who runs a command and who keeps its output are two different questions.** The eval is free, so nothing stopped the implementer running it while building T4a — but it writes a report, and a report from a work-in-progress tree is indistinguishable from a measured one once it sits in the folder, so one had to be removed by hand. Running to check that code works is right; keeping what it wrote is not. Measurements are made by the person and committed by the person; the implementer writes the words around numbers that already exist in a committed report.
- New: **which things exist is data; the rule over them is code.** The undone T4b attempt put one fact — that the 2024 refund policy was replaced by the current one — into a ranking module, so the same fact lived in two places and every future policy change cost a source edit. It even had a test checking its copy against the corpus marker: that makes a copy safe, not maintainable. Three questions decide which side a fact belongs on: who owns it and would changing it need an engineer; does it already exist somewhere else; does the tenth case cost a data edit or another source edit. **Some literals in code are right and stay there:** a list belongs in code when adding an item to it must be reviewed. Naming which lists those are would repeat the defect, since the next legitimate list would mean editing the rule. And the answer to a hardcoded fact is not a config knob: put the fact where the person who owns it already looks, which is why the replacement link lives in the policy document itself rather than in a new file beside it.
- New: **a done-when written as a number invites the cheapest thing that moves the number.** T4b's first criterion was "make the current policy win, measured over the frozen set", and a lookup table satisfies it perfectly. This is the Ring 1 extractor substitution wearing new clothes: there a cheaper mechanism produced the right shape of output, here it produced the right figure. Whenever a done-when names a metric, add a second clause requiring the metric to be reached by a rule that also works on data the implementer has not seen — a test on an unseen case is the cheapest such clause.
- New: **record it at the moment it happens; render it later.** This ring hit the same shape twice — T0 enriching the trace so Diagnose could read ranks, reasons, and answers; T5 structuring the proposal and ledger so a later view can show the lifecycle. Recording is nearly free while the code is open in front of you and impossible to backfill afterwards: the Ring 3 finding that a billable run left no diagnosable artifact *is* this lesson arriving one ring late. When adding any step that produces a decision, ask what a later reader or renderer would need from it, and write that down in the same change.
- New: **a loop is legible because its artifacts are structured and joinable, not because they live in a database.** Prose proposals are unrenderable and the outcome had no home at all until the ledger existed. Structure the record, generate the human view from it, and append every transition — then any later view can show the whole lifecycle with no service running behind it.
- Watch: **three architecture tests break on any graph or module change** — edge-completeness, every-module-in-a-diagram, and scenario lifelines vs the stated `**Graph path:**` — plus the pinned section-heading list and version strings. Budget the doc edit into the same commit, per the Ring 3 doc-conventions lesson.
- Watch: **F2 may end in a measured negative result.** That is a legitimate outcome and the write-up is the deliverable; the failure mode to avoid is a quietly dropped task.
- New: **a task guide can be parked, but only against a named file.** Ring 4's loop work stopped part-finished so the answer flow could go on. What keeps it from evaporating is not intent: it is `dev/milestones/milestone-07-close-the-loop.md` committed in this ring, the two moved exit criteria still readable above with the date they moved, and a close checklist that will not tick until the planning chat has been handed that file for `PLAN.md`.
- Watch: **a measurement guard that reads a growing file has a shelf life.** `metrics_from_results` demands a saved run hold exactly the case ids in `evals/datasets/ring1_cases.jsonl` as it reads today, so one case added in a later ring ends the usefulness of every before-run saved now. T5h names a copy instead; without it the parked loop restarts with a paid run.
- 2026-__-__: …

## Close checklist

T7 implementation is complete for staging. The commit, annotated tag, retrospective counts,
and new planning chat remain human actions. The unchecked combined evidence items retain
their original wording; the first measured loop close and before/after table are in Milestone 07.
- [x] Every task either checked or marked *(carried to Milestone 07)*
- [ ] Exit criteria met (per-case artifact written automatically and round-trip tested; injection probes escalate under a hostile double with no over-escalation regression; five tool failure modes named on the trace; judge validated and its disagreement rate published before its numbers; F2 resolved or written up; the loop is a separate package whose own gate is green in CI; deployed service re-measured). The two loop criteria moved to Milestone 07 on 2026-09-06 and are not met here.
- [x] Carry-over recorded: `dev/milestones/milestone-07-close-the-loop.md` is committed, and it holds every moved exit criterion and open loop task with its locked decisions
- [x] ADRs exist for the ring's eyebrow-raising picks (0013 injection escalation decided in code · 0014 stale account data · 0015 offline LLM-judge · 0016 judge reads the retrieved set · 0017 retrieval supersession · 0018 rank fusion · 0019 summary retrieval if adopted · 0019 or 0020 self-improvement loop with limits), contiguous and linked from `docs/ARCHITECTURE.md`
- [x] `make check` green locally; CI runs the same gate; no judge or live model call in CI
- [x] F2 closed either way: every attempt written up with the embedding model beside its numbers, plus the re-splitting finding — that no rank can be taken against the current answer key, with the counts that show why
- [ ] Durable lessons in `LEARNINGS.md`; T0 trace/artifact contract, T1 hostile-double lesson, T2 failure-mode table, T3b judge error rate, T4b attempt log, T5 before/after, T6 re-measured figures all recorded
- [x] Retention decision honored: `evals/results/` gitignored, exactly one committed sample, human-authored labels committed
- [ ] Process retro (compound loop, step 5): classify this ring's reviewer misses / false-positives / implementer misses; for each recurring one apply the cheapest durable prevention (automate → fix the source → reviewer-check → log), upstream where possible, human-approved; prune any dead or false-firing check; record the reviewer-miss and false-positive counts
- [x] Tagged `m5-ring4`
- [x] `docs/ARCHITECTURE.md` reflects the ring's end state (results dump, judge, diagnose/propose in the offline maps; tool-failure outcomes; enriched trace contract)
- [x] Kick off **M6 · Ring 5** in a new planning chat (packaging, MCP server, walkthrough), and hand that chat `dev/milestones/milestone-07-close-the-loop.md` alongside this milestone's Learnings, so `PLAN.md` carries Milestone 07 before Ring 5 starts
