# Notes for the next planning chat: the judge, the loop, and question categories

These notes keep a discussion from 2026-10-13 and 2026-10-14, held while milestone 08 was closing.
They are input for the chat that plans the next milestones. A point is decided only where it
says **Decided**; everything else is a proposal or an open question.

## 1. The objective

**Decided on 2026-10-13:** anyone can run the judge and the self-improvement loop from the guide,
step by step. Running the judge once proves nothing until that is true.

An easy path has five properties. Milestone 07's carried note holds the same list.

1. **Settings once.** `.env` holds the keys, models and prices, and one free command says in
   plain words what is missing.
2. **One short command per step, with no paths to copy.** Each step finds the newest output of
   the step before, and prints the next command.
3. **A browser page for every human review.** Decided on 2026-10-13, and written into
   `AGENTS.md`: a person reviews saved model output on a page, never by editing a data file.
4. **A guide entry per step:** the command, what it costs, what success looks like, and what to
   do if it fails.
5. **Proof.** The person follows only the guide, start to finish, with no help from Claude Code or
   Codex.

**Decided on 2026-10-13:** milestone 08's T14, the check of the `claude-opus-5` judge against a
person's labels, moved to milestone 07. There it becomes the run that proves the easy path.

## 2. Where things stand

Checked in the repository on 2026-10-13 and 2026-10-14.

- **The loop has never closed a case.** Each stage exists and has tests, but no failure has gone
  from diagnosis to a measured, closed fix.
- **The judge path is hard to follow today.** It needs many exported settings, file paths copied
  from earlier runs, a Markdown worksheet, and a label file edited by hand.
- **Two judge files can pair wrongly.** A second judge run on the same day replaces that day's
  JSONL file, and `python3 -m src.validate report` reads the day's first report.
  `docs/running.md` now says to run the judge at most once a day. Milestone 07 carries the fix.
- **The 53 questions have few real failures left.** The latest scored run passed 50 of 53. In the
  earlier run, the person judged that three of the four failures were mistakes in the answer key.
  The person and the coding models tuned DeployDesk against these questions over several
  milestones.
- **New questions find failures.** In the 18 new questions, six answers had seven defects: two
  missed handoffs, three unneeded handoffs and two claims without support.
- **So the two kinds of question do different jobs.** New questions find failures; the fixed 53
  measure whether a fix helped and broke nothing. Milestone 07's L1 already says this.

## 3. The loop, end to end

| Stage | Who acts | Cost | Today | The easy version |
| --- | --- | --- | --- | --- |
| 0. Set up | The person, once | Free | Install, download the search model, keys and prices in `.env` or exported, Node and Chrome | `make eval-check` says what is missing |
| 1. Score the 53: the "before" run | The person | About $0.45 | `EVAL_DATASET=… make eval-live` | `make eval-comparison`, or reuse a recent run on unchanged code |
| 2. The judge grades the answers | The person | About $1.43 | About ten exported settings and a copied path | `make judge`, on the newest run |
| 2a. Check the judge against labels | The person, only when the judge's model or prompt changes | About $1.90, plus an hour of labelling | A worksheet and a hand-edited label file | `make label` opens a page; `make judge-rates` gives the rates |
| 3. Sort failures into classes | Code | Free | `python3 -m improvement_loop.diagnose` with two paths | `make diagnose` |
| 4. Decide which to fix | The person | Free | A YAML file with `TODO` values | A page with approve and reject |
| 5. Write the improvement plan | A coding model in a Codex session | Subscription | `/dd-plan <case-id>` | Open: one command that starts it |
| 6. Approve the plan | The person | Free | `improve approve-plan` with a case id | A page with approve and send back |
| 7. Write the code | A coding model in a Codex session | Subscription | `improve brief`, then `/dd-implement <brief-path>` | Open: one command that starts it |
| 8. Review the code | The person | Free | `improve ingest`, then `git diff master` | The editor's diff view |
| 9. Score again: the "after" run | The person | About $0.45 | The same run, then `improve measure` with two paths | `make eval-comparison`, then `make measure` |
| 10. Close, or send back | The person | Free, or a few cents | `improve close` with the required sentence; `improve replan` makes the person type the next plan | A page: close with the sentence, or send back with a reason |
| 11. The failure becomes a test | Code | Free | `regression_cases.jsonl`, run by `make improvement-check` | Unchanged |

`improve next` already prints every open case, who acts next, and the exact command. In the easy
version, every command uses the case that waits on the person, so nobody copies a case id.

A pass through the loop costs about $2.35 in paid runs, or about $1.90 when the person reuses a recent
"before" run. The person makes four decisions in it: which failures, the plan, the code, and the close.

## 4. The production flow

Real use needs a step before stage 1: failures must come from traffic, not only from the 53.

| Step | What happens | What exists, and what is missing |
| --- | --- | --- |
| 1. Traffic | Questions reach the deployed service, and it logs each answer with its text | **Exists:** with `LOG_ANSWER_TEXT=true`, one log line holds the question, the answer, the passage ids, the look-ups and their outcomes. **Missing:** traffic itself, the passage text, and the look-up values, which stay out of the logs on purpose. |
| 2. Export | A period's log lines become cases | **Missing:** milestone 07's L1 plans it. No code reads the logs back yet. |
| 3. Grade | The judge grades each answer | **Missing:** a judge mode for questions without an answer key, also in L1. Five of the six code checks need an answer key, so the judge carries the grading. This makes the judge check (stage 2a) essential. |
| 4. Diagnose and decide | As stages 3 and 4 | **Exists:** diagnosis. **Missing:** the page. |
| 5. Plan, approve, write, review | As stages 5 to 8 | **Exists**, though not easy yet |
| 6. Measure | The 53 before and after, plus the failed traffic question answered and judged again | **Exists:** `measure`, and the paid pending-regression check |
| 7. Close | The traffic question joins the permanent tests | **Exists** |
| 8. Deploy | New traffic shows whether that kind of failure stopped | **Missing:** a report that compares failure classes between periods |

**Open: where traffic comes from.**

1. **Generated questions.** A model writes realistic support questions, and a script sends them.
   It is cheap and safe to log. But models would then write both the questions and the answers,
   and real people may ask differently.
2. **The public demo page.** Visitors' questions become real traffic. The page needs its own
   design first: limits per visitor, a spending cap, and a notice that the service logs questions.
3. **Both.**

## 5. A declarative improvement loop

**Proposal.** Most fixes become changes to data, not code: prompts, and the rules and words that
the graph's steps use. One model call proposes the change, code checks it, and a retest measures
it. Coding models stay for fixes that data can't make.

### What is declarative today

| Area | Where it lives | Examples |
| --- | --- | --- |
| Prompts | Files under `src/deploydesk/prompts/` | `answer_draft.txt`, `answer_repair.txt`, `answer_revision.txt`, `reviewer.txt` |
| Look-up trigger words | Python, `tools.py` | `ACCOUNT_TERMS`, `INVOICE_TERMS`, the `cus_` and `inv_` id patterns |
| Planning rules | Python, `answer.py` | `PLAN_CONTEXT_PATTERN`; at most three searches and look-ups |
| Gate wording | Python, `tools.py` | `STATE_CHANGING_PATTERNS`, `TOOL_SOLICITATION_PATTERN` |
| Search settings | Python constants with `# why:` comments | 8 passages shown; how the two rankings combine |
| Policy documents | `data/corpus/` | The refund policy |

The loop already knows two declarative kinds of fix: `prompt_patch` and `retrieval_parameter`.

### The flow

1. **Collect.** Traffic or generated questions become cases.
2. **Grade.** The judge grades each answer, with a reason for each failure.
3. **Group.** Code sorts failures into classes. The proposer then sees a group, not one question,
   so its fix is less likely to fit one question only.
4. **Propose: one model call.** It gets the group's questions, answers, evidence and the judge's
   reasons, plus the current text of the files it may change. It returns one change, naming the
   file, the exact old and new text, and the reason. It also names the failures it should fix,
   and the rate it expects to move.
5. **Check the proposal (code, free).** The file is one it may change, and the old text matches.
   Prompt placeholders stay intact, and safety lists only grow. The prompt stays within a length
   budget, and `make check` passes with the prompt snapshots recorded again.
6. **Retest (paid, automatic, within a budget the person sets).** The failed questions, the 53,
   the regression cases, and a held-out set that the proposer never sees.
7. **Report page.** It shows the change, every question that moved, and the cost. The person
   approves, then commits and deploys, as today.
8. **Try again.** If the retest shows no gain, the proposer gets the result, up to a set number
   of attempts.

### The judge or a separate call

**Proposal: a separate call.**

- Stage 2a checks the judge's grades against a person's labels. Adding fix suggestions to
  its prompt would void that check.
- A judge that also proposes the fix may shape its grade to suit the fix.
- The proposer needs the data files and a group of failures; the judge needs neither. The judge
  grades every answer, while the proposer runs only on failures, so the split is also cheaper.

### What the loop may change

| Tier | What | The loop may |
| --- | --- | --- |
| Prompts | The answer, repair, revision and answer-review prompts | Propose edits |
| Recognition and search | Look-up trigger words, planning rules, search settings | Propose changes |
| Safety lists | The gate's wording for requests to change an account, and for hostile text | Open: propose additions only, always reviewed by a person, or stay outside the loop |
| Never | Answer keys, question sets, the judge's prompt, scoring code, regression cases | Nothing. Milestone 07 already says the loop may not edit its own evaluation criteria. |
| Policy documents | `data/corpus/` | Flag a gap only. What a policy says is the business's decision. |

### Risks

- **Tuning to the test.** If the loop tests every fix on the same 53, they become training data. A
  held-out set that the proposer never sees keeps the results honest.
- **Run-to-run noise.** The same code passed 49 of 53 in one run and 50 in another. A change must
  fix its target failures and break nothing; one question's difference proves nothing.
- **The judge's blind spots.** The loop optimizes toward whatever the judge rewards, so the judge
  check becomes regular work.
- **Prompts that keep growing.** Each fix adds a sentence. A length budget, plus an occasional
  tidying pass, keeps prompts readable.
- **Cost.** Each attempt costs about $0.45 to $1.90, so automation needs a cap per cycle.

### Fit with the repository's rules

- `AGENTS.md` keeps a reviewed list in code. A data file in Git still gets a reviewed diff, so
  that rule can hold with one rewording.
- The guardrails require a person to approve every self-improvement change. Automation stops at
  the report page.
- `deploydesk` still never imports the loop: the loop writes data files, and DeployDesk reads
  them.
- It replaces part of the loop's design, the planner and implementer records (ADR-0024 and
  ADR-0025), so it needs a new ADR.

## 6. Question categories

**Proposal, from the person on 2026-10-14:**

1. Support questions fall into categories: a refund question, a billing-policy question, a
   question about one invoice, a cancellation request, a prompt attack, and so on. A few
   categories cover at least 90% of traffic, and a catch-all takes the rest.
2. Start with a first list, and add a category when a new kind of question keeps coming.
3. Tune the declarative parts to each category: the plan (which look-ups), the prompt, and the
   checks. For example: did the category's look-ups run, and did the passages come from the
   category's documents?
4. Classify each question with rules in code, as the gate does today, or with a small, cheap
   classifier that gives a confidence score.
5. The loop and the judge then look for improvements in one category at a time. A fix stays
   inside its category, so it is less likely to break others.

### What exists

- **DeployDesk already routes questions four ways.** Blank or hostile questions stop. A request
  to change an account becomes a ticket request. An account question with an id gets a look-up
  and a search. A policy question gets a search.
- **The question sets have a `category` field, but it describes the test.** In the 53, 21 are
  `answerable`, 17 `adversarial`, 9 `needs_tool` and 6 `out_of_scope`.
- **Intent categories follow the 12 policy documents.** Of the 53, eight expect
  `plans-and-pricing.md`, six refunds and five invoices. Cancellation, failed payments, taxes and
  proration have three each. Fourteen expect no document: the handoffs, attacks and out-of-scope
  questions.

A first list could have about ten categories. Policy topics: refunds, cancellation, invoices and
payments, plans and pricing, proration and seats, failed payments, taxes and billing profile.
Others: a request for a change, an attack, and a catch-all.

### What it would gain

- **Accuracy: probably little overall on today's sets, more where the failures are.** The 53
  leave at most three questions to fix. In the 18 new questions, five of the seven defects were
  handoff decisions, which category rules target directly. The two claims without support are a
  grounding problem, which routing helps less. Phase 0 shows where failures sit; only a test of
  category prompts shows how much they help.
- **Flexibility: the main gain.**
  - A new category becomes data: its look-ups, a prompt addition, a handoff rule, its documents,
    its checks and its questions.
  - Code can score traffic without answer keys, using what each category expects. This closes
    the gap in section 4, step 3.
  - A fix stays inside one category, so its retest covers that category fully and samples the
    rest. That is cheaper and safer.
  - A growing catch-all, or clusters inside it, shows that a new category is due.

### Risks

- **A wrong category is a quiet failure.** The wrong look-ups and prompt give a confident wrong
  answer. A low-confidence guess goes to the catch-all, which is today's flow, and the judge
  also grades whether the category was right.
- **Questions with two intents.** "Refund the duplicate charge on inv_123 and cancel" needs a
  precedence rule: a request for a change first, then account questions, then policy questions.
- **Too few questions per category.** 53 questions over ten categories is about five each, so one
  question moves a category's rate by 20%. Per-category rates need about 20 questions each.
- **Changing the categories breaks the history.** The category list needs a version number, and
  the person approves each change.
- **Attacks.** A classifier must never be the only defence. Today's gate runs first, costs nothing
  and stops attacks before any model call. A category never grants an action.

### One category or several

**The person's question, 2026-10-16:** many questions span two categories. Would one category
stop DeployDesk from using passages from the other? The person proposed one to three categories in
order of importance, with look-ups and checks taken from all of them.

- **Today, no.** Categories are labels that `make category-rates` counts. Search still reads
  passages from all 12 policy documents.
- **In phase 1, it could.** A category that narrowed search would hurt the questions that fail most.
  On the 18, questions where a look-up result disagrees with a policy had defects in 3 of 3.
  Questions that span two policies had defects in 2 of 3.
- **Claude Code's proposal:** a category only ever adds, and search always covers every document.
  Split the list into two fields:
  - one intent: a question, a request for a change, an attack, or out of scope. It picks the route.
  - one to three topics, in order. Each adds its look-ups, prompt text and checks. The first topic
    wins a conflict.
- **The second look supports the split.** The person moved two requests for a change under their
  topics: waiving failed-payment fees, and paying out a proration credit.
- **Costs:**
  - A fix to one topic reaches every question that lists it, so its retest covers those too.
  - Each question gets more prompt text.
  - A ranked set of topics is harder to score than one label.
  - A failure counts against the first topic, and questions with several topics get their own row.
- **To decide** in the planning chat, before phase 1. Version 1 stays as it is: its single tag
  serves as the first topic.

### The classifier

1. **Rules in code,** as today: free, instant, and easy to check.
2. **The bge-small search model that DeployDesk already runs.** Compare a question with a few
   labelled example questions per category, and use the closeness score as the confidence. It
   costs nothing extra, and the data stays local.
3. **Jev,** TypeSafe's hosted classifier. It returns a label with a probability, not generated
   text. Early access opened on 2026-09-15. One article reports $0.042 per million input tokens;
   that comes from a single source, and the speed claims are the vendor's. Its API sits at
   typesafe.ai. The person has early access. **Proposal:** test the local classifier first. In
   phase 2, compare Jev with it on the same tagged questions: accuracy, and how well each
   confidence score matches reality. A hosted classifier adds a vendor, and a call on every request, with a
   fallback for when it's down. It also sends questions to a third party, which `AGENTS.md` asks
   to avoid when data residency matters.

### Phases

Sizes are rough. Milestone 08 has about 20 tasks.

| Phase | Work | Size |
| --- | --- | --- |
| 0. The experiment | Tag 71 questions; failure rates per category from saved runs | 1 task, plus the person's review of the tags; free |
| 1. Categories as data | A file per category: look-ups, prompt addition, handoff rule, documents, checks. Today's rules become the classifier, with behaviour unchanged. | 3 to 4 tasks |
| 2. Classifier and reports | The local classifier with confidence, the catch-all fallback, the judge grading the category, results per category, and the Jev comparison | About 3 tasks, plus an ADR |
| 3. Enough questions | About 20 per category, with answer keys the person reviews on a page | 2 to 3 tasks, plus most of the person's time |
| 4. The loop per category | The proposer changes one category's data; retests stay inside it | Part of the declarative loop redesign |

## 7. Phase 0: the next step

**Decided on 2026-10-14:** close milestone 08 first, then run phase 0, then plan.

- **What:** tag the 71 questions, the 53 and the 18 new ones, with intent categories. Then
  compute each category's failure rate from the saved runs. No model call is needed.
- **What it shows:** where failures sit today, so the first test of category prompts starts with
  the categories that fail most.
- **What it can't show:** whether categories help. **Corrected by the person on 2026-10-15:**
  even when failures spread evenly, a prompt written for one category may fix that category's
  failures. It may also improve answers that pass the scoring but could be better. Only a test
  shows this: change one category's prompt, then compare that category and the others before
  and after.
- **Constraints:**
  - `evals/datasets/comparison_53.jsonl` must stay byte for byte the same; milestone 08 asserts
    its hash. The categories go in a separate file, keyed by question id.
  - Where the answer key decides the category (its documents, look-ups and handoff), a rule
    tags the question, and no model is involved. A tag that a model proposes falls under the
    browser-page rule, so the person reviews it on a page.
- **Result, 2026-10-15:** [failures per question category](../../evals/reports/2026-10-15-question-categories.md).
  - The fixed 53 no longer fail on the deployed setting.
  - On the 18 new questions, refunds and service credits hold four of the five defective answers
    in the newest reading.
  - The first test of a category prompt should start there.
  - After the person's second look on 2026-10-16, the 18 cover only four categories. A zero
    elsewhere means untested.

## 8. The labelling page

**Decided on 2026-10-13:** a local labelling server, not a page that the person exports from and
imports again.

Codex's revised plan, reviewed by Claude Code:

- `make label` samples the questions when needed, starts a server on `127.0.0.1` only, with a
  random token in the address, and opens the browser.
- Each choice goes straight to the label file, after checks: a known case id, an allowed value,
  and unchanged source files. The write can't lose a change.
- The page shows the question, the answer, every passage found with the cited ones marked, and
  the account records. It hides the judge's verdicts, the answer key, and why a question was
  chosen.
- Completed labels stay editable. Running `make label` again continues the work.
- The judge's file and its report pair through a recorded link, not a date. This fixes the
  same-day defect.
- The plan retires the Markdown worksheet. FastAPI and Uvicorn, which the project already has, run the
  server.

Claude Code's review asked for six changes:

1. Split the work into three tasks, each passing `make check` on its own. They are the run-file
   pairing and `make` targets, then the server and page with an ADR and a threat-model line,
   then the proof run.
2. Use `make <step>` for every step.
3. `make eval-check` checks every setting, including the judge's and both models' prices.
4. Keep the August label files readable, because the published "3 of 25" rate comes from them.
5. Save a note when the person pauses or leaves the field, not on every keystroke.
6. Decide whether `run_files.py` goes into ARCHITECTURE or onto `AGENTS.md`'s list of judge
   files that ARCHITECTURE leaves out.

**Not done yet:** nobody has written these tasks into milestone 07.

## 9. Open questions for the planning chat

1. **When milestone 07 runs.** Its header says it runs last, after Rings 6 to 9. The objective in
   section 1 may move it earlier.
2. **The traffic source:** generated questions, the demo page's visitors, or both.
3. **Safety lists:** additions only, always reviewed by a person, or outside the loop entirely.
4. **Starting the coding models with one command,** for example by running Codex without its
   chat window, as the cold-reader script did. A newcomer would then need Codex's command-line
   tool installed and signed in.
5. **Where the loop starts:** the 53 fixed questions, as in L2, or traffic, as in L1.
6. **How much belongs in milestone 07:** the easy judge path only, or the declarative loop and
   categories too.
7. **The answer review sheet:** whether it also moves to the local server.

## Sources about Jev

- [InfoQ: TypeSafe AI Jev released](https://infoq.com/news/2026/10/typesafe-ai-jev-released)
- [LangChain: TypeSafe provider](https://docs.langchain.com/oss/javascript/integrations/providers/typesafe)
- [Promptfoo: TypeSafe provider](https://www.promptfoo.dev/docs/providers/typesafe/)
- [LiteLLM: TypeSafe pass-through](https://docs.litellm.ai/docs/pass_through/typesafe.md)
- [Pipecat: JevClassifier](https://reference-server.pipecat.ai/en/latest/api/pipecat.classifiers.jev.classifier.html)
- [innFactory: Jev, a classifier, not an LLM](https://innfactory.ai/en/blog/jev-system-one-model-classifier-not-llm/)
