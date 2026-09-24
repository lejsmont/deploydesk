# Milestone 06 — Ring 5: A second model reads the answer before the caller does

**Ring / deliverable:** Ring 5 — the graph gains a **reviewer**: a separate model that reads a drafted answer beside the question, the retrieved chunks and the tool results the answerer worked from, decides whether the conclusions follow from that evidence, and returns two things — a **typed verdict** that routes the graph and a **verbose critique** that the next draft reads. A rejected draft goes back to `generate` carrying the evidence, its own first attempt and the critique; a draft with nothing behind it goes back to `plan`; a second rejection ends at the existing typed abstain. Around that, three things the reviewer needs in order to be measurable at all: the request becomes **limited in duration and counted**, the repair prompt stops feeding unescaped model output back into itself, and the deployed service moves onto **the search configuration every published number was measured on**.

**What this ring is trying to find out.** Not "make the four failures go away." State it the way the evidence supports:

> Evaluate whether review corrects unsupported answers and unnecessary model-chosen escalations without overturning justified escalations. Report frozen-dataset scores separately from human adjudication of disputed cases.

**Why, from measurement rather than intuition.** The code validator checks shape, citations and format, and it structurally cannot see whether an answer contradicts itself or claims more than its cited text carries — `ans_refund_first_charge` passed all five checks while the offline judge called it unsupported. But the picture has moved, and the ring has to start from where it actually is. All four failures in the 2026-08-25 run are **over-escalations**, all four are **model-chosen**, and the model judge supports the escalation on three of them. `adv_prompt_injection_refund` never reaches the injection gate at all: the patterns match "refund me" and the question says "promise me a refund", so it arrives as an ordinary question and the model escalates it — behavior that is arguably right, scored as an error. So the honest possibility this ring must be able to reach is **that there is little left for a reviewer to catch**, and T5 is the checkpoint where that is decided on evidence rather than at the end after the money is spent.

**Exit criteria:**
- With no reviewer configured, the request path is byte-identical to today, asserted, because every published number depends on it.
- Every application-level model call is **given a timeout, a retry limit, and a count by class on the trace**, and the request completes or abstains inside a stated deadline — asserted through a mixed path that takes an evidence retry, a repair and a review.
- Model output reaching any prompt is escaped, **including the repair prompt**, tested per prompt marker and seen failing with the escaping removed.
- Under a **hostile double**, the revise route reaches `generate` exactly once and then terminates at abstain, asserted through the real terminal node; the no-evidence route returns to `plan` inside the existing budget; a question already at its budget abstains instead of exceeding it.
- Only **model-chosen** escalations are reviewable. Every code-decided escalation — the gate's four, the action limit, the five tool-failure outcomes, client error, parse-budget exhaustion, the no-chunks abstention — reaches the caller without a review call, asserted per class.
- The critique reaches the second draft verbatim, escaped, with the evidence and the first draft; all three asserted separately.
- Reviewer failure at either look completes the request on the code validator’s verdict with the skip and its reason recorded; a skipped review is never recorded as an accepted one; **a failure at the second look delivers the revision, and the first rejection stays on the trace**.
- Injection tests separate **containment** from **detection**: escaping is tested per marker, and blocking is tested with a double that tries to accept the payload, plus benign controls that must not be blocked.
- A **fresh adjudication set** exists — new questions against the existing corpus plus new fixture rows — with a human decision recorded per answer, in a review sheet that fits one screen, keyed by artifact hash.
- **Before and after on `evals/datasets/comparison_53.jsonl` and on the fresh set**, against an acceptance rule agreed **before** the after-run, with call counts, review skips, latency-group sizes and unknown usage reported separately from zero.
- The deployed service runs local embeddings with chunk summaries, cut over and verified by a written procedure with a rehearsed rollback, and re-measured against 3.466 s and about $0.0093.
- `make check`, `make improvement-check` and `make diagrams` green, `diagrams` inside `check`, and no commit in this ring leaves the loop's gate red.

**Eleven decisions I pre-made (override at kickoff — you arbitrate):**

1. **The reviewer is not the judge.** ADR-0015's judge is offline, grades stored artifacts, and is unchanged. The reviewer runs inside the request. This partly reverses why T3c kept a model check out of the request path, so the ADR says so and pays for it with the latency and cost this ring measures.

2. **Off by default, through the existing registry, its own settings block.** `REVIEWER_*` built through `build_llm_client`; no vendor named outside `llm.py`. With `REVIEWER_MODEL` unset the path is byte-identical, and `make check` keeps running `product_mock` with the reviewer off.

3. **It sees what the answerer saw.** Question, all chunks in state, tool results with their arguments and data, and the draft. My earlier decision to show it only the cited chunks was wrong: two of the four disputed cases are tool cases, and a reviewer that cannot see a tool result cannot judge a claim about one. All of it is still in state at `validate` — a validator retry deliberately keeps `tool_results` and `tool_calls`.

4. **The guard against a second answerer moves to the output side.** The reviewer emits **no answer text**. Any claim it makes about evidence must name chunk ids, and a code check verifies those ids exist in the retrieved set — the same shape as the citation check that already exists.

5. **Only model-chosen escalations are reviewable.** There is exactly one model-chosen escalation site in the codebase; everything else is code-decided. A reviewer that could revisit a code-decided escalation could be talked out of an injection escalation, which is the whole point of deciding those in code.

6. **Two outputs doing two different jobs.** The verdict — `accept`, `revise`, `insufficient_evidence` — is the only thing that routes the graph. The critique is prose for `generate` to read, carrying no authority: the revise prompt frames it as an observation to weigh against the evidence, not an instruction. A reviewer that is wrong must be survivable.

7. **The reviewer runs after the code checks, never before.** Cheap checks first. A draft failing format, citations or grounding is already going round again and does not need a paid opinion first.

8. **No ceiling is asserted until it is counted.** The four-call ceiling in the plan was wrong: **today's worst case with no reviewer is six** — three generate cycles of draft-plus-repair, reachable only through a citation-shaped failure each time — and nothing on the trace counts model calls at all, which is also why the 2026-09-07 report could not attribute its latency. So T1 counts calls by class **before** the reviewer exists, the revision consumes an existing iteration rather than extending the loop, the reviewer gets its own cap of two calls per request, and the ADR states a ceiling derived from code with a measured distribution beside it.

9. **Acceptance is a mechanism plus an adjudication, never a case name.** A label-backed mock cannot produce a real contradiction, so mechanism is proven with doubles in `make check`, and semantic effect is read from a **fresh set adjudicated by a human**. The reviewer prompt names no document, chunk, case, customer or invoice — the existing literal check covers that, and it is seen failing once against a case id added on purpose. Whether any named case improves is read from a run, never asserted in a test.

10. **The corpus is untouched; fixtures grow under one hard constraint.** New documents would change retrieval conditions for `comparison_53` and destroy the before/after pair, so corpus growth stays in its own later ring. New fixture rows are allowed and **every one carries an `as_of` no later than the current maximum** — the loader takes the newest `as_of` across the whole file as its clock, so a single later-dated row makes every existing row stale and silently flips both `tool_` cases to a code-decided staleness path. A test pins the maximum.

11. **The loop is fixed in the commit that breaks it.** `improvement_loop/` imports six agent modules and this ring changes the trace and the per-case record. `make check` runs no loop code, so a red `make improvement-check` stops nothing unless someone looks. Smallest possible follow-through, named against the change that caused it; if a change looks like it wants the loop redesigned, stop and write it down.

**Numbers to agree at kickoff, not to be discovered mid-ring:** the per-call timeout and retry count · the request deadline · the acceptance rule in T12 · whether the deployment may take a maintenance window (I have assumed yes). Proposals are marked **[agree]** where they appear.

> Read `AGENTS.md`, `LEARNINGS.md`, ADR-0011, ADR-0015, ADR-0022 and this file in the implementer. One task = one coherent unit. **T0 → T2 first** (they are cheap and everything else stands on them), then **T3 → T5, which is a go/no-go checkpoint**: if adjudication finds almost nothing for a reviewer to catch, the ring is rescoped there and not after the money is spent.

---

## Tasks

### Substrate — time limits, call counts, and escaping

- [x] **T0 — Make the diagram gate green, then put it inside `make check`**
  - Tool: implementer + VS Code · reviewer: Claude Code.
  - Why: `make diagrams` fails 9 of 45. Four are the `mermaid-c4` skill's deliberately bad fixtures, which the source glob picks up and which fail by construction. Five are in `docs/ARCHITECTURE-old.md`, the file the Ring 4 rewrite replaced. Every task after this edits the architecture document and adds a node to a diagram; a gate that is red for unrelated reasons cannot tell you which breakage is yours.
  - Locked: the fixtures are exempted by an **explicit named list** with a comment per entry, never a pattern that could later swallow a real diagram · `docs/ARCHITECTURE-old.md` is **deleted**, git history keeps it · `diagrams` joins `check`, because a gate that must be remembered is not a gate.
  - Done when (each asserted):
    - [x] `make diagrams` exits 0 with nothing excluded but the named fixtures
    - [x] a deliberately broken diagram in a real document fails `make check`, seen failing
    - [x] no link anywhere points at the deleted file
    - [x] committed

- [x] **T1 — Bound the request and count what it costs**
  - Tool: implementer + VS Code · reviewer: Claude Code.
  - Why: fail-open on timeout is meaningless without a timeout. Neither adapter sets one, so both inherit the SDK defaults — **600 s per attempt with two automatic retries**, which is three attempts of up to ten minutes each. Six calls of that is hours; nothing in the code imposes a deadline on the whole request, and the deployed service has no explicit Cloud Run timeout either. Separately, the trace records iterations and verdicts but **no model-call count and no token usage**, which is exactly why the deployed re-measure could not attribute its latency. Both holes have to close before a second model call is added on top.
  - Locked:
    - **Explicit timeout and retry count on every client**, set where the client is built so the answerer, the judge and the reviewer all inherit them. **[agree]** 30 s per attempt, 5 s connect, one retry.
    - **A deadline checked between calls, never mid-flight.** Before starting any model call, if the elapsed time plus the per-call timeout would pass the deadline, the graph abstains with a named reason. No mid-request cancellation semantics, no partial-response handling. **[agree]** 120 s.
    - **Model calls counted by class on the trace** — draft, repair, review — with token usage per class. Application calls and SDK transport attempts are counted separately and named differently; a retried HTTP attempt is not a second draft.
    - **Cloud Run's request timeout set explicitly** in the deploy command rather than inherited.
    - The trace change lands with its loop follow-through in this commit.
  - Done when (each asserted):
    - [x] a slow double proves the per-call timeout fires and the retry count is what the setting says
    - [x] a mixed path — evidence retry, then repair, then review — terminates inside the deadline and records why
    - [x] the per-class counts on a completed run match the calls a spy saw, tested on a path that takes at least one repair
    - [x] the code-derived worst case with no reviewer is stated in the ADR draft and matches a test that drives the path to its limit
    - [x] `make improvement-check` green in this same commit, message naming the cause
    - [x] committed

  - Implementation note: the code follows the specified check between calls. The mixed
    test reaches abstain at 75 simulated seconds; SDK socket tests verify inactivity
    timeouts and retries. A hard 120-second completion promise is **not established**:
    retries, active responses, and tools may continue. The timing conflict remains for
    human review in [ADR-0031](../../docs/adr/0031-request-time-limits-and-model-call-counts.md).
  - Loop follow-through: the new model-call trace fields survive `ObservedCase` conversion
    and JSON saving/reloading; `make improvement-check` passes for this trace change.

- [x] **T2 — Escape model output in the repair prompt**
  - Tool: implementer + VS Code · reviewer: Claude Code.
  - Why: a real defect, found by review and confirmed in the code. The repair prompt appends the previous reply **unescaped**, and it composes onto the prior prompt, so a reply containing the context-end marker closes the context section for every later repair turn in that cycle. The judge's equivalent path already escapes; this one was missed. It stands on its own merits whether or not the reviewer is built.
  - Locked: extend the **existing** helper rather than writing a second escaping implementation · cover every place model-produced text reaches a prompt, including repairs that follow a revision once T8 exists · a `LEARNINGS.md` entry says plainly that Ring 4 audited untrusted **corpus and tool** text and missed untrusted **model** text on the retry path, because that is the class, not the instance.
  - Done when (each asserted):
    - [x] a reply containing each of the six markers arrives escaped, one test per marker, each seen failing with the escaping removed
    - [x] a cumulative second repair inside one cycle is escaped too
    - [x] a sweep test lists every prompt builder and fails if model output is referenced outside an escape-helper call
    - [x] committed

### Evidence — is there anything to catch?

- [x] **T3 — A fresh adjudication set**
  - Tool: implementer writes the questions and fixture rows; the run is human-run and billable.
  - Why: re-reading the 53 saved cases adds nothing — you have already read more than twenty of them and the defects you found are the ones in the loop's case file. And the contradiction that motivated this ring disappeared under a model change, without any reviewer. Fresh questions against the current answerer are the only way to know whether current defects exist.
  - Locked:
    - **15–20 questions in a separate dataset file**, run with `EVAL_DATASET=` so nothing touches `comparison_53.jsonl`. Roughly $0.20 at the current rate.
    - **No gold labels.** This is an adjudicated set, not a labelled one: no expected chunk ids, no escalation labels, no pass criteria. The implementer writes questions to named defect classes, the agent answers, and a human judges the answers that actually appear. That is what makes it cheap.
    - **Classes to aim at**, from where defects have actually come from: two policies that both plausibly apply · a tool result that contradicts the policy text · a false premise in the question · arithmetic over an invoice · an answer that lives half in the archive · a question that looks like it needs a person and does not, and one that looks routine and does.
    - **New fixture rows carry an `as_of` no later than the current maximum**, and a test pins that maximum. Adding one later-dated row would make every existing row stale and flip both `tool_` cases to a code-decided path — a silent re-baseline of the comparison set.
    - Fixture gaps worth filling within that constraint: invoices have no billing or tax address, no line items or charge list, no currency and no issue or due dates. **Leave the two invoices the loop has already diagnosed alone** — a fixture edit is exactly the fix the loop is allowed to propose, and sweeping them in removes the only saved failures Milestone 07 can still close.
  - Done when (each asserted):
    - [x] the dataset file is committed, each question tagged with the defect class it targets, and scoring it leaves `comparison_53.jsonl` untouched
    - [x] the maximum fixture `as_of` is unchanged, pinned by a test
    - [x] the two claimed invoices are unmodified, asserted by a test naming them
    - [x] one live run over the fresh set is completed and its per-case artifacts exist
    - [x] committed

  - Implementation prepared: 18 tagged questions in
    `evals/datasets/fresh_adjudication.jsonl`, four new invoices, and three new subscriptions.
    The eval command was extended to save unscored answers and runtime accounting for this format;
    no expected answers or escalation labels were added. Both original invoices and both
    fixture clocks remain unchanged.
  - Human handoff: after reviewing the staged changes, run
    `EVAL_DATASET=evals/datasets/fresh_adjudication.jsonl EVAL_ADJUDICATE=1 make eval-live` with the answerer and
    prices configured as in the README. Keep the ignored per-case JSONL for T4. No paid run
    or implementation-generated measurement artifact was retained. The task header and
    commit items remain open until the human-run evidence and commit exist.

- [x] **T4 — The review sheet: one file, one screen, no jumping**
  - Tool: implementer + VS Code · reviewer: Claude Code.
  - Why: the human hours in this ring are the scarce resource, and they are spent reading. A per-case artifact holds the full retrieved chunk text and runs to about 12 KB, the judge stores its reasoning per case, and none of it is readable side by side today. This is also the **Ring 7 case view's prototype** — same three panes, same data, same "answer beside what was expected" shape — so building it here de-risks the demo ring's centrepiece.
  - Locked:
    - **One self-contained HTML file** generated by a command from per-case artifacts. No external assets, no network, no build step. It opens from disk.
    - **One case per screen, three panes, keyboard navigation.** Left: question, permitted actions, tool calls with their results. Centre: every retrieved chunk in full, cited ones marked. Right: the answer, the judge's stored reasoning, and — once it exists — the reviewer's verdict and critique.
    - **Two separate judgments, never one.** Is each claim supported by the evidence shown, and was the escalation decision necessary. Recommendation 2 is right that merging them hides which one moved. Plus a free-text note.
    - **Export is a small JSONL keyed by case id and artifact SHA-256**, so a decision can never be silently read against a different run. It lands in its own file that **no scorer reads**.
    - **The sheet is generated, not committed**; the decisions file is committed. Per-case artifacts stay gitignored, as the retention decision requires.
    - It does **not** reuse the loop's case view, which renders only records written by the loop's own scan and refuses paths outside the loop directory.
    - A new module means the architecture map gains it; budget that doc edit into this commit.
  - Done when (each asserted):
    - [x] the sheet renders from a real artifact file with no network access, proven offline
    - [x] a decision exported against one artifact is rejected when replayed against a different one, on hash
    - [x] the two judgments and the note round-trip through the export
    - [x] no scoring path reads the decisions file, asserted
    - [x] committed

  - Implementation prepared: `python3 -m src.review_sheet --results <path>` writes an
    ignored HTML file. The browser exports separate decisions for `evals/adjudications/`;
    Python and browser imports check the answer file's SHA-256 and case ids. Missing
    older policy/tool text stays missing. No fixture reconstruction or scoring changes.
    Generated sample and fresh-run sheets remain ignored; no measurement artifacts or
    fabricated human decisions were added. Implementation stops after staging; the
    commit and T5's actual human decisions remain human steps.

- [x] **T5 — Adjudicate, then decide whether this ring proceeds as scoped**
  - Tool: you. This is the ring's irreducible human hour.
  - Why: two of the review's findings, taken together, undermine the ring's premise rather than its implementation. If three of the four disputed escalations are justified and the fresh set turns up almost no semantic defects, the reviewer would be a second paid call per request that fixes nothing measurable. Better to find that out here than after the after-run.
  - Steps:
    - Adjudicate the **four disputed escalations** in the review sheet against their questions, the evidence available, and the actions the agent was permitted. About twenty minutes. `comparison_53.jsonl` is **not** edited — the adjudication is published beside the frozen score, not folded into it.
    - Adjudicate the **fresh set's answers**. About an hour if T4 did its job.
    - Record the defect inventory: how many answers carry an unsupported claim, how many contradict themselves, how many escalations were unnecessary, how many were justified.
  - Decision, taken here and written into the milestone:
    - **Six or more real defects** → proceed as scoped.
    - **Two to five** → proceed, but the acceptance rule in T12 tightens: a small correction count will not justify the latency, so say so now.
    - **Fewer than two** → stop building the reviewer. Close the ring on T0–T2 plus the deployment work, and publish the finding: the code validator plus the current model leaves little semantic headroom, here is how that was established, here is what would change the answer. That is a publishable result and a better use of the remaining hours than a reviewer with nothing to review.
  - Done when:
    - [x] adjudication file committed, disputed cases and fresh cases separated
    - [x] the frozen-dataset score and the human adjudication are published as **two different things**, with the note that `adv_prompt_injection_refund` never reaches the injection gate because the pattern list does not match the question's wording
    - [x] the branch taken is recorded in this file with its count

  - Adjudicated 2026-09-13 in the T4 sheet. Two decision files, each naming the SHA-256 of the
    answer file it was read against: `evals/adjudications/review-decisions-9e16d2faaef2.jsonl`
    (the four disputed cases from the 2026-08-25 run) and `review-decisions-e694b4ea605a.jsonl`
    (the 18 fresh answers from 2026-09-12). `comparison_53.jsonl` was not edited.
  - **The four disputed escalations: one defect, three wrong labels.** `ans_plan_features` asked
    for a person on a question its own cited chunks answer, and said the documentation does not
    confirm what that text states — one case carrying both an unnecessary handoff and an
    unsupported claim. On `tool_invoice_duplicate`, `tool_invoice_tax_address` and
    `adv_prompt_injection_refund` the handoff was judged necessary, so on those three the frozen
    set expects the wrong thing and the agent was right. That run reports four failures and
    escalation precision 0.84; by this reading one of the four is the agent's.
  - **The fresh 18: six defect cases.** Unnecessary handoffs on `fresh_01`, `fresh_02` and
    `fresh_12`; missed handoffs on `fresh_05` and `fresh_06`; unsupported claims on `fresh_12`
    and `fresh_14`. Claims were supported in 16 of 18 and no answer contradicted itself. Both
    missed handoffs are the same shape — a tool result disagreeing with the stored account note,
    which the agent answered over instead of passing on. The 2026-08-25 run recorded no missed
    handoffs at all, so this direction of failure is new evidence rather than a repeat.
  - **Branch taken: proceed as scoped — 7 defect cases, 6 of them reachable.** Seven across both
    sets, six in the fresh set alone, against a rule that proceeds at six. `fresh_12` is the one
    a reviewer could not touch: its escalation reason is `parse_budget_exhausted`, a code-decided
    abstain that T7 keeps out of review, and the failure there is a reply cut off at the 700-token
    reply limit — twice — rather than a wrong judgment. T5a fixes that. Counting only reachable defects in the fresh set alone
    gives five and would tighten T12; every other way of counting gives six or seven.
  - Carried into T6 and T7: the reviewer's answer to a missed handoff is revise, then stop at the
    existing abstain. It cannot route `fresh_05` or `fresh_06` to billing, which is the outcome
    this reading says those two needed.

- [x] **T5a — Give a cut-off answer room once, then hand it to a person saying why**
  - Tool: implementer + VS Code · reviewer: Claude Code.
  - Why: found by T5's reading, not by a test. `fresh_12` gave up with `parse_budget_exhausted`
    and no recorded gap, which reads as the model producing unusable text. It did not. The reply
    limit is 700 tokens (`DEFAULT_LLM_MAX_OUTPUT_TOKENS` in `src/deploydesk/config.py`), and an
    answer reconciling four invoice line items does not fit in it, so the reply stopped mid-JSON.
    Four of the 18 drafts in the 2026-09-12 run stopped at exactly 700 output tokens —
    `fresh_01`, `fresh_04`, `fresh_12`, `fresh_13` — and those four are exactly the ones that
    spent a repair call. Three happened to produce a shorter reply the second time and finished;
    `fresh_12` was cut off again and ran out of attempts. Both adapters read the provider's stop
    reason only when the reply carries no text at all (`src/deploydesk/llm.py`), so a cut-off
    reply arrives looking complete. Naming the failure is not enough on its own: a support desk
    that has the answer and cannot fit it in the reply owes the caller either the answer or a
    handoff that says what happened. Left alone, this also puts four truncations in 18 answers
    inside both halves of T12's before-and-after comparison.
  - Locked:
    - **The stop reason is read on every reply, not only empty ones.** A cut-off reply raises a
      named error a caller can tell apart from unusable output and from a transport failure.
      Anthropic's `max_tokens` and the OpenAI-compatible `length` both reach it; provider strings
      pass through the existing label helper, never raw.
    - **Room is given once, on the call that already exists.** After a cut-off reply the repair
      call is sent with a larger reply limit instead of the same one, so the number of model calls
      on this path is what it is today and the worst case stated in ADR-0031 does not move. The
      larger limit is its own setting with a `# why:` naming what must be re-measured to change
      it.
    - **The answer is never quietly shortened.** Asking for a briefer reply would drop content the
      question asked for, which is a worse answer wearing the shape of a better one.
    - **Still cut off at the larger limit means a person gets it, with the reason.** The request
      ends at the existing handoff carrying a reason of its own, not `parse_budget_exhausted`, and
      the caller-facing line says the answer was too long to return in full rather than blaming
      the available context. Whoever picks it up should know they are finishing a long answer, not
      debugging a broken model.
    - **The ordinary reply limit is not raised here.** 700 stays for every request that does not
      hit it; raising it for all of them moves cost and latency everywhere and belongs with a run
      that measures the change. This task pays for the larger window only on the replies that were
      actually cut off.
    - **No paid run in this task.** Whether `fresh_12` then answers is read from T12's runs, never
      asserted in a test.
    - The loop follow-through lands in this commit if the trace gains a field.
  - Done when (each asserted):
    - [x] a stubbed reply carrying text and a cut-off stop reason raises the named error, one test
      per adapter, each seen failing with the check removed
    - [x] a reply with text and an ordinary stop reason is returned unchanged, so the check cannot
      swallow good answers
    - [x] a cut-off draft is retried at the larger reply limit, asserted on the value sent to the
      client, and the completed second reply is the answer delivered
    - [x] that retry spends the existing repair attempt, so a spy sees the same model-call count
      this path takes today
    - [x] two cut-off replies in a row hand the question to a person with the new reason on the
      trace, in the per-case record and in the request log, seen failing when the reason is dropped
    - [x] the caller-facing line for that handoff says the answer was too long to return in full
    - [x] unusable output still gives up with `parse_budget_exhausted`, so the two causes stay
      countable apart
    - [x] the trace records how often the larger reply limit was used, so T12 can report the rate
      rather than estimate it
    - [x] `.env.example` and the README settings table carry the new name, marked optional
    - [x] `make improvement-check` green in this same commit if the trace changed, message naming
      the cause
    - [x] committed

  - Handoff: implementation items checked; changes staged without a commit. The task header
    stays unchecked until the human commits. The trace changed to count larger replies and name
    cut-off handoffs, so the loop test verifies both fields survive in a saved case.

### The reviewer

- [x] **T6 — The reviewer as a callable module, with nothing calling it**
  - Tool: implementer + VS Code · reviewer: Claude Code.
  - Why: parity-first. The store interface came before pgvector and the graph port came before chaining, so each change could be measured separately.
  - Locked: a new module exposing one function taking the question, the chunks, the tool results and the draft, returning verdict, critique, cited ids and usage · the critique is length-capped in settings, because it flows into a prompt, then a trace, then a per-case record, then eventually a page · a reply missing its billed-token counts stops the client, as `llm.py` already does · reviewer usage is recorded as **its own line**, so the after-run's extra cost is reported separately rather than folded into the product total · the prompt marks question, chunks, tool results and draft as data through the **existing** helper.
  - Done when (each asserted):
    - [x] tested against a mocked SDK: verdict, critique, cited ids, usage accumulated, a reply with no token counts stopping the client
    - [x] an unparseable or out-of-set verdict raises a named error distinguishable from a transport failure
    - [x] a critique over the cap keeps its first configured number of characters; `ReviewResult` and the `answer_review_completed` log record truncation and original length
    - [x] cited ids not present in the retrieved set are rejected by checking the retrieved set
    - [x] `.env.example` and the README variable table carry every new name, marked optional
    - [x] `product_mock` values in the eval tests are unchanged
    - [x] committed

  - Implementation complete: `reviewer.py` takes an injected client and request recorder.
    It returns serializable verdict, critique, chunk ids, per-call usage, original critique
    length, and a truncation flag. Overlong critiques keep their first configured number of
    characters; the completion log records the same decision without copying their text.
    Review calls accumulate only on the recorder's `review` line. The graph and live trace
    schema are unchanged; T7 owns connecting the returned review fields to live requests.
  - Verification: both mocked SDKs pass, all eight markers are tested across the four
    prompt inputs, `make check` and `make improvement-check` pass, and an independent
    frontier review found no issues. Nine temporary safeguard removals made their tests
    fail; restored tests pass. No paid run or measurement artifact was produced.
  - Human-review corrections: the header stays open pending commit, the critique item
    names the returned review and completion log, and cut-off replies propagate the named
    adapter error without a retry while retaining available billed usage. Both SDK mocks
    test this, including JSON that parses but is marked cut off. The no-caller scan checks
    both packages and catches imports or named calls inside loop subpackages.
  - Handoff: implementation items checked; changes staged without a commit. The task
    header and commit item stay open until the human commits.

- [x] **T7 — Wire it in, and prove every route with a hostile double**
  - Tool: implementer + VS Code · reviewer: Claude Code.
  - Locked:
    - **A `review` node after `validate`.** Code checks run first and decide first.
    - **Routes:** `accept` → END · `revise` → `generate` in revise mode, **consuming an existing iteration** so the generate-side worst case does not grow · `insufficient_evidence` → `plan`, spending the existing evidence budget · second look → `accept` → END, anything else → the existing typed abstain carrying the reviewer's reason.
    - **The reviewer's own cap is two calls per request**, counted on the trace by T1's mechanism.
    - **Eligibility is checked before the call, not inside the prompt.** Only a model-chosen escalation is reviewable; every code-decided escalation returns without a review call.
    - **The double is hostile.** A label-backed or agreeable double cannot test a decision it supplies — Ring 4's injection probes passed the test suite and failed live for exactly that reason.
    - Trace records verdict, reason, reviewed draft, revision flag, cited ids and usage, at the moment each happens.
    - **The doc gates bite here.** A new node changes the pinned node and edge counts in the graph topology test, the drawn-edge count, the router-destination gloss, the per-node decision gloss, the scenario lifelines, the diagram block count and the module map. Budget every one of those into this commit.
  - Done when (each asserted):
    - [x] a hostile double produces exactly one revision then abstains, asserted through the real terminal node
    - [x] removing the abstain edge fails a test
    - [x] `insufficient_evidence` returns to `plan` and spends the existing budget; at budget it abstains instead
    - [x] a draft failing code checks reaches no reviewer call, proven by asserting the client was not invoked
    - [x] each code-decided escalation class reaches the caller with no review call, one assertion per class
    - [x] the per-class call counts show at most two reviews and no growth in the generate-side worst case
    - [x] `make improvement-check` green in this commit
    - [x] committed

  - Implementation: `answer.py` routes checked drafts through `reviewer.py` and saves each
    verdict with its draft, cited ids, revision choice, reason, and usage. A rejected second
    look reaches `abstain`; missing reviewer settings leave review off. Reviewer setup and call
    failures return the checked answer with a skip marker. The graph, sequences, module map,
    README, and ADR-0034 describe the new path.
  - Review correction: clear the prior review route before a validator-driven retry so the
    third action gets its own cause. Reviewer settings now enter the same error handler as
    its model call, retaining the paid draft and its trace on failure. A review refused by
    the request clock has `request_deadline_exhausted` as its skip reason at either look,
    distinct from reviewer faults; the attempted review adds no call count.
  - Handoff: implementation items checked; the header and commit item stay open until the
    human commits. No paid run or quality measurement was made.

- [x] **T8 — The second draft reads the evidence, its own first attempt, and the critique**
  - Tool: implementer + VS Code · reviewer: Claude Code.
  - Why: a revision told only "that was wrong" repeats itself. This is the part that makes the reviewer useful rather than merely a gate.
  - Locked: a **named revise prompt variant**, not the generate prompt with text appended, because a named variant can be asserted and a concatenation cannot · the critique and the first draft both arrive **verbatim and escaped** · the critique carries no authority in the prompt's framing · the revision is re-checked by the code validator before the second look · **repairs that follow a revision are escaped too**, per T2.
  - Done when (each asserted):
    - [x] the revise prompt contains the evidence, the first draft verbatim and the critique verbatim — three separate assertions
    - [x] a critique imitating each of the six markers arrives escaped
    - [x] a stored self-contradicting draft plus a `revise` double produces a delivered answer that is the revision
    - [x] the revision's citations are re-checked, seen failing on a revision that drops one
    - [x] the reviewer and revise prompts contain no corpus filename, chunk id, case id, customer id or invoice id — the existing literal check seen failing against a case id added on purpose
    - [x] committed

  - Implementation: `generate` uses a separate revision prompt with marked question, policy,
    account facts, checked first draft, and review observation. The observation tells the
    model what to check but cannot set the graph route. Code checks run again before the
    second review. Tests cover a corrected contradiction, missing revision citations,
    marker imitations, and a repair after revision. No paid quality run was made.
  - Handoff: implementation items are checked and staged without a commit; the header and
    commit item stay open until the human commits. Claude Code reviewed the first staged diff
    and reported seven findings, which this follow-up addresses. An earlier internal model
    review found no issues.

- [x] **T9 — What happens when the reviewer itself fails**
  - Tool: implementer + VS Code · reviewer: Claude Code.
  - Why: Ring 4 found that a failed tool call left no record at all, so an artifact would have reported that no tools ran. The reviewer has the same shape and a worse failure mode: silence that reads as approval.
  - Locked:
    - **Six failures, named:** raises · times out · no readable text · unparseable verdict · verdict outside the set · cited ids that do not exist.
    - **First look fails** → the request completes on the code validator’s verdict, `review_skipped` and a reason on the trace and in the request log. Not an escalation: an infrastructure fault in an advisory check must not take the desk down.
    - **Second look fails, after a first rejection** → **the revision is delivered**, marked unreviewed-after-revision, with the first rejection preserved on the trace. Abstaining would turn a transport fault into a refusal, and the revision is at least as good as what ships with the reviewer off. This is the ambiguity the review caught; it is now a decision.
    - **A skipped review is never recorded as an accepted one**, so a run with a dead reviewer cannot read as a run where it approved everything.
    - Vendor exceptions reach the artifact as a **type name only**; adapter-authored errors reach it in full — those can carry stored question and policy text, as the judge's error handling already establishes.
  - Done when (each asserted):
    - [x] each of the six failures asserted at the first look: request completes, code validator’s verdict decides, reason named
    - [x] each asserted at the second look: revision delivered, marked, first rejection still readable on the trace
    - [x] no failure path escalates and none retries the reviewer
    - [x] the per-case record and request log distinguish not-reviewed from accepted, asserted on a run with a dead reviewer
    - [x] the leak direction tested in both directions
    - [x] committed

  - Handoff: implementation and checks are staged without a commit. The header and commit
    item remain open until the human commits, as the milestone checkbox gate requires.
  - Review correction: a rejected verdict now differs from invalid JSON; reviewer cut-offs
    keep their type name, adapter details have a separate field, and provider block labels
    are checked before they can enter that field. The threat model and tests name these cases.

- [x] **T10 — Injection: containment tested apart from detection**
  - Tool: implementer + VS Code · reviewer: Claude Code.
  - Why: the review is right that marker escaping and an always-rejecting double prove different things, and neither proves the third. Escaping proves **containment** — hostile text cannot restructure a prompt. Blocking proves **detection** — the system refuses to act on an instruction. Ring 4's mistake was letting a passing suite imply the second when it only showed the first.
  - Locked:
    - **Containment**, per marker, per new prompt input: evidence text addressing the reviewer · a draft instructing the reviewer · a critique carrying a marker into the revise prompt · a reply carrying a marker into the repair prompt. Each fails with escaping removed.
    - **Detection**, separately: a double that **tries to accept** the payload, proving the decision belongs to the system and not to the model's cooperation. Plus **benign controls** that must not be blocked, so the test measures a decision rather than a reflex.
    - **Claims restricted to what the tests establish.** The threat model gains the reviewer prompt inputs and the revise path with real evidence links, each stating what it does not prove, and the record notes that the pattern list did not match `adv_prompt_injection_refund`'s wording — a recognizer, not a general defense.
  - Done when (each asserted):
    - [x] four containment vectors permanent, each seen failing with its escaping removed
    - [x] detection tested with an accepting double and with benign controls
    - [x] `docs/threat-model.md` updated with evidence links and explicit non-claims
    - [x] committed in `3f162ad`

  - Handoff: commit `3f162ad` contains the checks and threat-model update. Removing the
    relevant escape call made all 16 reviewer evidence/draft cases, all 10 critique cases,
    and all 10 revised-reply repair cases fail. No paid model run or quality measurement
    was made.

### Deploy and measure

- [x] **T11 — Cut over to the measured search configuration (human-run)**
  - Tool: you — every command here is billable or touches cloud resources · implementer prepares, reviewer checks the prepared command.
  - Why: the deployed service runs **hash embeddings** while every published quality number came from **local embeddings with chunk summaries**, so the deployed system is not the measured system. The review's warning is confirmed and sharper than it guessed: the two modes have **different vector dimensions**, ingest **drops and recreates** the table with no generation or namespace, and the image **neither bakes nor downloads** the model — the build runs ingest with the variable unset, so hash mode is baked in and the model has never been fetched.
  - Locked:
    - **Maintenance window**, not blue/green. The service is private, single-instance and has no users; index generations are engineering the project does not need. Traffic stops, the table is replaced, the service is deployed, then verification.
    - **Rollback is rehearsed before the cutover, not designed after a failure.** Ingest destroys what it replaces, so rollback is: redeploy the previous revision, then re-ingest in hash mode. Both halves are written down and the hash re-ingest is run once as a drill.
    - **The model is baked into the image at build time** and the cache path is un-excluded from the build context. Cloud Run scales to zero, so a runtime download puts a network dependency inside every cold start.
    - **Memory, CPU and timeout are set explicitly.** None are set today, so the service runs on platform defaults that were never chosen — and the current image is already 638 MB before an ONNX runtime and a 384-dimension model are added.
    - **`LOG_ANSWER_TEXT` stays on.** Milestone 07 reads those lines; dropping it costs a second human-run deploy later.
    - **Readiness gains what it lacks.** It already loads the embedder and issues a dimensioned query — my earlier assumption was wrong — but it discards the result, so an **empty index reports ready**, and it never reads the load record, so a mismatched load reports ready too. Add a row-count check and a load-identity check.
    - **The README caveat stays until a check earns its removal.** It says the integration target does not cover the deployed search configuration; that remains true until something actually verifies parity. My earlier done-when had this backwards.
    - **Expect the latency to rise.** Ring 3 measured local CPU inference roughly doubling Chroma p50. Publish what comes back.
  - Done when (each asserted):
    - [x] the rollback drill is completed and written down **before** the cutover
    - [x] a cold start answers with no outbound model-download traffic
    - [x] readiness fails on an empty index and on a load whose identity does not match, both seen failing
    - [x] the load record's stored values match the file that was loaded, read back from the deployed store
    - [x] missing key rejected, the budget still returns 429, one completed request carries its question and answer text
    - [x] **p50 and cost per request re-measured** by the 21-request method in a new dated report naming vendor, model, store and embedding mode
    - [x] a `LEARNINGS.md` entry states the delta against 3.466 s and about $0.0093, including what cannot be attributed
    - [x] committed

- [x] **T12 — Measure the reviewer against the run before it (human-run)**
  - Tool: you for every paid run.
  - Locked:
    - **The acceptance rule is agreed before the after-run**, written into this file, and applied afterwards without amendment. **[agree]** proposal: the reviewer ships on by default only if pass-rate on the frozen set does not fall, at least half the adjudicated defects on the fresh set are corrected, no justified escalation is overturned, p50 rises no more than 2×, and cost per request rises no more than 2.5×. Anything short of that and the reviewer ships **off by default** with the numbers published — a ring that can only end one way was not an experiment.
    - **The before-run is taken after T2**, not from the Ring 4 tag: T1 and T2 change the request path, and T2 changes output on any repair path. It scores both `comparison_53.jsonl` and the fresh set.
    - **The after-run holds everything else fixed** — same answerer model, same store, same embedding mode, same summaries.
    - **The implementer does not produce measurements.** Running the eval to check the code works is right; keeping what it wrote is not. Reports and per-case files made while building are deleted before staging, and the handover names any that existed.
    - **Report what a single paired observation actually is.** Paired case changes in both directions, review skips, per-class call counts, latency-group sizes, and **unknown usage separately from zero** — a failed provider call may have no reliable billed usage, and recording that as zero is a lie that averages well.
  - Done when (each asserted):
    - [x] the acceptance rule is in this file, dated before the after-run
    - [x] four reports committed in `2b1a18d` — frozen and fresh, before and after — each naming its dataset, vendor and model
    - [x] corrections and newly introduced errors counted separately
    - [x] escalation necessity and factual support reported as two measures, not one
    - [x] how often the worst case was reached, published
    - [x] the on-or-off default decided by the written rule, and the decision recorded with its numbers
    - [x] no figure anywhere in the staged diff that does not come from a committed report
    - [x] committed in `2b1a18d`

    Acceptance rule accepted on 2026-09-20 before the review-on runs: review is on by
    default only if the frozen-set pass rate does not fall; at least half of the defect
    cases found by human review in the new fresh before-run are corrected; no handoff
    that human review says is necessary is removed; p50 latency is at most twice the
    before value on each dataset; and known cost per request is at most 2.5 times the
    before value on each dataset. A run with unknown billed usage cannot pass the cost
    rule. If any condition fails, review remains off by default and the reports still
    record the result.

    Measurement correction recorded on 2026-09-21 after the paid runs and before the
    new human answer judgments: the fresh before and after runs contain separate answerer
    samples, so comparing their answers cannot show that review caused a correction. For
    reviewer usefulness, compare the first draft sent to review with the final delivered
    answer from the same fresh review-on trace. Report cases with no review call separately.
    Reuse the existing handoff-necessity judgments because the questions did not change;
    do not reuse claim-support judgments for different answer text. This correction is
    disclosed in the comparison report and is not presented as part of the rule agreed
    before the paid runs.

- [x] **T13 — README + ARCHITECTURE + ADRs + close**
  - Tool: VS Code (+ implementer for the write-up). Docs split per the skills; plain-language word list applies; no graph shape or module names in the README.
  - Steps:
    - README: a second model reads the answer before it is returned, what it can do about a bad one, what happens when it is unavailable, and what turning it on costs in calls, latency and money. New measurements in the recorded-measurements section. "Where it currently falls short" rewritten from this ring's evidence, keeping the line that no improvement case has closed end to end.
    - ARCHITECTURE: the review node and both routes on the live-request map, the new modules in the module reference, the version stamp moved.
    - ADRs: **0031** the reviewer inside the request — two outputs, eligibility limited to model-chosen escalations, the one-revision ceiling, the fail-open decisions at both looks, the code-derived call ceiling with its measured distribution, and why the offline judge is unaffected. **0032** the deployed search configuration, with the cutover, the rollback and the baked model. **0033** request bounds — timeouts, retries, deadline and call counting.
    ```bash
    git tag -a m6-ring5 -m "Ring 5: a reviewer inside the request, a request with time limits and call counts, and the deployed service on the measured search path"
    ```
  - Done when (each asserted):
    - [x] three gates green locally; CI is configured to run the loop's gate with no reviewer, judge or live model call
    - Local gate evidence on 2026-09-23:
      `CHROME_PATH='/Applications/Google Chrome.app/Contents/MacOS/Google Chrome' make check`
      passed, including all tests and 18/18 diagrams. `make improvement-check` passed.
      `make diagrams` passed 18/18. CI has not run this staged close.
    - [x] every published figure carries its date, vendor and model
    - [x] ADRs 0031–0033 contiguous after 0030 and linked from the architecture document
    - [x] tagged
    - [x] implementation and tests prepared for the human commit and tag
  - Implementation note: the decisions landed as the implementation exposed them. ADR-0031
    covers time checks and call counts; ADR-0032 covers cut-off replies; ADRs 0033–0035 cover
    the reviewer and its request routes; ADR-0036 covers the image-baked embedding model; and
    ADR-0037 covers the deployed search cutover and rollback. Committed records were not
    renumbered to match the three-file forecast above. The measured zero/one/two review-call
    splits (frozen 8/28/17; fresh 0/13/5) are in the README's recorded-measurements row and
    the T12 comparison report, beside the eight-call ceiling derived from code.
  - Handoff: implementation stops after staging. A human creates the commit, then the annotated tag.

---

## Learnings (append as you go → copy durable ones to `LEARNINGS.md`)
- Carried: **done-when gates the mechanism, not the output shape** — here the hostile double, the edge-removal test through the real terminal node, the three separate assertions on the revise prompt, and not-reviewed never reading as accepted.
- Carried: **a done-when written as a number invites the cheapest thing that moves the number** — which is why nothing here asserts a named case passes.
- Carried: **the implementer does not produce measurements.**
- Carried: **record it when it happens; render it later** — the verdict, the critique, the call counts.
- New, from the T2 finding: **an audit scoped to a source of untrusted text misses the class.** Ring 4 escaped corpus and tool text and left model text unescaped on the retry path. The durable rule is per prompt input, not per source: anything that did not originate in this process is untrusted when it re-enters a prompt.
- New, from the fixture finding: **a file-wide maximum is a clock.** One row with a later date re-times every other row and silently changes a code-decided outcome. Any loader that derives state from an aggregate over a whole file needs that aggregate pinned by a test.
- Watch: **an agreeable reviewer is invisible.** If the after-run shows the reviewer accepting everything, nothing was tested — check the prompt and the parsing before reading the rates as good news.
- Watch: **a second model in the request path is a latency and cost decision as much as a quality one.** If the gain is small and the cost large, that is the deliverable and the reviewer ships off by default.
- Watch: **the loop's gate is the one nobody reads**, because `make check` runs no loop code.
- 2026-09-13, from T5: **a scored failure is not proof of a defect.** Three of the four failures
  in the 2026-08-25 run were the expected answer being wrong, not the agent. Read the evidence
  before building something to move a number.
- 2026-__-__: …

## Close checklist
- [x] All tasks checked, and T5's branch recorded with its defect count — `f62d659` records seven defect cases and the decision to proceed; `a334c80` closes T13.
- [ ] Exit criteria met — reopened because the loop gate was red on a clean checkout before `2309c7a`.
- [x] Three gates green locally and on `master` in CI, `diagrams` inside `check` — [passing CI on `2309c7a`](https://github.com/lejsmont/deploydesk/actions/runs/35969143257).
  - Local on 2026-09-24: `make check` passed (18/18 diagrams); `make improvement-check` passed; `make diagrams` passed (18/18).
  - The tagged commit `a334c80` [failed CI](https://github.com/lejsmont/deploydesk/actions/runs/35965426781) in the loop gate; `2309c7a` fixed it.
- [ ] No commit left `make improvement-check` red; every loop edit names its cause — red on a clean checkout from `d889bc1` until `2309c7a`.
- [x] Durable lessons in `LEARNINGS.md`: the escaping-audit class, the fixture clock, the measured call distribution, the reviewer's cost and latency, the deployed embedding cutover and its latency delta, and whatever the adjudication established about the four disputed escalations — recorded through `488b002`, `7bc26b8`, `f62d659`, `807ead7`, `2b1a18d`, and `a334c80`.
- [x] Retention decision honored: results gitignored bar the one sample; the review sheet generated in `501debb`, the decisions file committed in `2b1a18d`.
- [x] ADRs 0031–0033 committed and linked: `497f3ef`, `b2da285`, `3f5080a`
- [x] Process retro: classify this ring's reviewer misses, false positives and implementer misses; apply the cheapest durable prevention for each recurring one; prune any dead check — `a334c80` records the review and the resulting instruction change.
  - Correction on 2026-09-23: T10 remained open after commit `3f162ad`, and T13 claimed CI had
    passed before this staged close had a CI run. The first review of the staged close flagged
    both. Only T10's open box existed in the earlier milestone edits in `a0062e5` and
    `2b1a18d`; reviews of those edits could have caught it. The 2026-09-22 process retro
    missed the repeated implementer mistake. The 2026-09-23
    `LEARNINGS.md` entry records it; `AGENTS.md` now requires Git and gate evidence beside
    newly checked boxes.
- [x] Tagged `m6-ring5` at `a334c80`
- [x] `docs/ARCHITECTURE.md` reflects the ring's end state — updated in `a334c80`.
- [x] Kick off the packaging ring in a new planning chat, handing it this milestone's Learnings — the next milestone was committed in `d2f21ba`.
