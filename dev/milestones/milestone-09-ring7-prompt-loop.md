# Milestone 09 — Ring 7: A loop that improves the prompt files, run from the guide

**Ring / deliverable:** Ring 7 — an improvement loop that edits DeployDesk's prompt files, with a person deciding at three points. DeployDesk answers questions. The judge grades every answer and writes one reason for its verdicts. Code groups the failures. On a first review page, the person decides whether each failure is real. A second model, the **proposer**, suggests exact edits to the prompt files for the real failures only. Code checks every edit. On a second page, the person decides whether each edit is right. Each approved edit is retested on its own, and the person accepts or rejects the result. A **history file** keeps the old and new text of every change, so any change can be read back, reverted, or shown on a page later. Answers come from a question-only eval run on the person's machine, or from the service's own request logs through a new log reader, with a small question sender to produce traffic. The coding-agent loop in `improvement_loop/` is parked openly. Every step is one `make` command, documented in `docs/running.md`, and a person who has never seen the repository can run it from the guide alone.

**What this ring is trying to find out.**

> Can a person who has never seen this repository find a failure, approve a prompt fix, see it measured and keep or reject it — using only the guide — and can every change be read back, with its old and new text, from one file?

The proof run in T13 is where that is checked rather than assumed.

**Why, from evidence rather than intuition.**
- **The 53 no longer find failures; new questions do.** The newest scored run of `comparison_53.jsonl` failed three questions, and a person had judged all three answer keys wrong ([report, 2026-10-15](../../evals/reports/2026-10-15-question-categories.md)). In the newest reading of the 18 new questions, 5 first drafts had a defect. Two were unneeded handoffs (`fresh_01`, `fresh_04`) and one an unsupported claim (`fresh_02`). Two were missed handoffs: in `fresh_05` a look-up disagreed with a policy, and in `fresh_14` an archived policy sat beside the current one.
- **All five came from the answer model's own reply.** A check on 2026-10-19 found that the model's JSON set every handoff in those first drafts, and the unsupported sentence in `fresh_02` is the draft's own. So a prompt edit can reach each of them, and the loop measures whether it does.
- **A reply cut off twice becomes a handoff that code makes.** A draft that reaches the 700-token reply limit gets one retry with room for 1,400 tokens. If that is cut off too, code hands off with the reason `answer_truncated`. Three of the five defective drafts needed the retry, so a prompt edit that makes answers longer can push answers there.
- **The coding-agent loop never closed a case.** Two rings built it, and no case went all the way round. The person parked it on 2026-10-18.
- **The prompts are already files that are safe to edit as data.** Eight templates under `src/deploydesk/prompts/`, rendered by one function, escaped by default, with byte snapshots (ADR-0038).
- **The judge already works without an answer key.** Its prompt carries DeployDesk's own handoff decision; the answer key is compared afterwards, in code (`judge.py:658-680`). It does see the question id, and some ids describe a question's design, such as `tool_invoice_duplicate`.
- **The judge path is hard to follow today.** No `make` target runs the judge; it needs about ten exported settings and copied file paths. It rebuilds look-up results from the fixtures at judge time (`judge.py:546-549`), so a fixture changed between the run and the judging changes what it sees.
- **The request log can't feed the loop yet.** With `LOG_ANSWER_TEXT=true` — already set in the deploy command — a `request_completed` line holds the question, the answer, the passage ids and look-up outcomes, but no passage text and no look-up values. No id links a response to its log line, and identical questions share the query hash. The line goes to stderr; nothing in the repository has exercised `docker logs` on it.
- **Only two prompts run as deployed.** With answer review off, every request sends `answer_draft.txt`, and `answer_repair.txt` only when the draft can't be parsed or cites a passage it wasn't given. A reply cut off at the limit resends `answer_draft.txt` with more room. `answer_revision.txt` and `reviewer.txt` run only with answer review on.

**Exit criteria:**
- **The proof run passes.** A person follows `docs/prompt-loop.md` alone, from a clean checkout, and takes one failure from saved answers to an accepted or rejected prompt change. A rejected change counts. The dated report says which steps needed help, and each such step was fixed and run again.
- **The judge grades saved answers with no answer key.** Its handoff decision is compared with DeployDesk's own, and its prompt text is unchanged, asserted by the existing snapshot.
- **Every suggested edit is checked by code before anyone reviews it.** An edit to a file outside the allowed list, an edit whose old text doesn't match exactly once, an edit that changes the set of placeholders, and an edit whose new text contains a prompt marker are each refused — each check seen failing.
- **Review choices reach data only through code that checks them.** Every choice starts blank. The judge's false-alarm count over the last 20 "is this problem real?" answers is on page 1. The proposer never sees a failure the person marked not real.
- **Each retest applies exactly one edit** and passes or fails against the rule agreed at kickoff, written down before the first paid retest.
- **The history file is complete.** Rows are only added. A test replays the history from the starting prompt files and reproduces every allowed prompt file byte for byte, seen failing when a prompt file is changed without a row.
- **The log reader works on real lines.** Lines captured from a real Docker container and from a real Cloud Logging export become saved answers of the same shape as the question-only eval writes.
- **The coding-agent loop is parked.** CI runs no loop step, and `make check` still fails if any `deploydesk` module imports `improvement_loop` or `prompt_loop`.
- `make check` green locally and in CI on the tagged commit.

**Fourteen decisions I pre-made (override at kickoff — you arbitrate):** agreed as written on 2026-10-19. On 2026-10-20 the person changed decisions 7 and 8. Page 1 now comes before the proposer, so the proposer writes only for failures the person marked real. Later that day the person moved the answer model to `claude-sonnet-5-5` (ADR-0044). That adds "the same answer model" to decision 9's reuse rule, and moves the held-out draw to T2a, after T3. In T2a the person checks only the answers the judge fails (ADR-0045). On 2026-10-21, T4 added to decision 11's fields. Every line also names the answer model, and the switch also adds the answer's citations and confidence.

1. **Park the coding-agent loop; don't delete it.** The CI step "Run self-improvement loop gate" leaves `.github/workflows/ci.yml`. `make improvement-check` stays as a target anyone may run, with no promise that it passes. `AGENTS.md` marks `improvement_loop/` as parked, and the `docs/running.md` sections for it say so at the top. `milestone-07-close-the-loop.md` gets one header line. **ADR-0043** records the parking together with the new design, superseding ADR-0024, ADR-0025 and the CI-gate part of ADR-0028.

2. **The new loop is its own top-level package, `prompt_loop/`.** It imports `deploydesk`; nothing in `deploydesk` imports it, and it never imports `improvement_loop`. The existing no-import test is extended to cover both directions. The request path and the container image don't need it. Unlike the parked loop, it has no gate of its own. `make check` lints, type-checks and tests it, and the application coverage floor counts its statements.

3. **One saved-answer shape for both sources.** The question-only eval record (`_AdjudicationResult` in `src/deploydesk/offline/eval.py`) becomes a public `SavedAnswer` in `src/deploydesk/schema.py`, keeping its JSON keys. It gains `prompt_version` and `source` (`eval` or `log`), both with defaults, so older files still read. The log reader writes the same shape.

4. **The judge's prompt does not change.** Only its input reader learns saved answers. For a saved answer, the judge's handoff decision is compared with DeployDesk's: the judge says a person was needed and DeployDesk answered → **missed handoff**; the reverse → **unneeded handoff**. The judge prefers look-up results saved in the record over the fixtures, as it already does for passage text. It receives an opaque id for each saved answer, so no id can hint at a question's design.

5. **Answers from older prompts are skipped.** `prompt_version` is the first 12 hex characters of a SHA-256 over the four answer-side templates, read in a fixed order. Only saved answers whose `prompt_version` matches the current files and whose answer model is current are grouped. The rest are counted as "older prompt" or "other model" and left out. Once an edit is accepted, earlier answers no longer show what the current prompts do. The scored eval's run files carry `prompt_version` too, so a before-run of the 53 can be matched to the prompts it used.

6. **What the loop may edit is a reviewed list in code.** First version: `answer_draft.txt`, `answer_repair.txt`, `answer_revision.txt`, `reviewer.txt`, and only a file that at least one target answer actually used, read from that answer's call counts by purpose. Never: `judge.txt`, `judge_repair.txt`, `summary.txt`, `loop_meaning.txt`, the proposer's own `proposer.txt`, any question set, any answer key, any regression case, any scoring code. A suggestion that needs anything else — a search setting, a fixture, a policy document — is saved as a **flag** for the person, never applied.

7. **One edit per shared cause, and every failure accounted for.** Code groups failures first by kind: missed handoff, unneeded handoff, passages don't support the answer, look-ups don't support the answer. Then it groups them by topic, wherever the question has a tag in `evals/datasets/question_categories_v1.jsonl`. An answer with two kinds of failure belongs to both groups. A log answer gets its question's tags through the question sender's receipt. Code groups a log answer with no receipt by kind only. A handoff that code made, with any reason other than `model_chosen`, is no target for a prompt edit. Code saves it as a flag naming its reason. The proposer receives only the grouped failures the person marked real on page 1. It splits each group by cause and returns one edit per cause, each naming its target questions. Every failure it received must appear in exactly one edit's targets, or in a "not addressed" list with a reason. Code refuses a reply that leaves one out.

8. **Three review pages on a local server.** `make loop-review` serves on `127.0.0.1` only, with a random token in the address, using the FastAPI and Uvicorn the project already has. Page 1 asks "is this problem real?" for each failure the judge found. It comes before the proposer runs, so no paid call goes to a false alarm. Page 2 asks "is this fix right?" for each suggested edit. Page 3 shows a retest's before and after. Every choice starts blank (LEARNINGS, 2026-10-15). **ADR-0047** records the design.

9. **One approved edit per retest, both sides measured when they run.** Target and held-out questions are answered on the unchanged prompts and again with the edit applied, the same number of times each, and the judge grades both. The 53 are answered once with the edit and scored by the existing code checks. Their before-run is reused only when it came from a clean tree, with the same `prompt_version` and answer model. A question in the 53 that newly fails is answered once more before it counts. A retest measures the base commit plus exactly one recorded edit, and its run files name both, so the tree it ran on can be rebuilt. Published reference figures still come only from committed trees.

10. **The history file is the full record.** `prompt_loop/data/history.jsonl`, committed. Rows are only added; each row carries the SHA-256 of all rows before it, so an edited or deleted row fails a check without needing Git. The first rows hold the full starting text of each allowed prompt file. Each change keeps its exact old and new text, the reason, its target questions, both decisions with the person's reasons, the retest numbers before and after, and the models used. A `deployed` row names the commit and the Cloud Run revision that carry each accepted change. Rejected edits stay. A revert writes the old text back and adds its own row; a prompt edit made outside the loop is recorded with a row too.

11. **The request log carries the evidence under the existing switch.** With `LOG_ANSWER_TEXT` on, `request_completed` also carries the final passages with their text, and the look-up results from the same fixture join the eval uses (`resolve_tool_evidence`). Every line, switch on or off, gains `request_id` and `prompt_version`; every `/query` response returns the same id in an `X-Request-Id` header. **ADR-0046** supersedes ADR-0029's field list. When the switch is on, this reverses two earlier choices. ADR-0029 kept tool arguments and retrieved evidence out of the line. The 2026-07-31 `LEARNINGS.md` entry kept customer identifiers out of the logs.

12. **Commands never commit, tag or deploy.** Every paid step prints its estimated cost and runs only with `CONFIRM=1`. The person runs it, commits, and deploys.

13. **The loop runs when the person starts it, never on a schedule.** `make loop-next` prints where the loop stands and the exact next command.

14. **The guide is the proof.** Each step gets a `docs/running.md` entry with the command, what it costs, what success looks like, and what to do if it fails. The five properties carried from milestone 07 apply: settings once, one short command per step with no paths to copy, a browser page for every human review, a guide entry per step, and a proof run from the guide alone.

**Numbers and choices to agree at kickoff, not to be discovered mid-ring:** all agreed on 2026-10-19, before any paid run.
- **[agreed 2026-10-19]** Package name `prompt_loop/` and the `loop-` prefix for its `make` targets.
- **[agreed 2026-10-19, corrected 2026-10-20]** Held-out questions: 6 of the 18 in `fresh_adjudication.jsonl`, drawn with a recorded seed, at most one per `defect_class`. The draw leaves out every question with a defect in any reading of the [2026-10-15 report](../../evals/reports/2026-10-15-question-categories.md). The report counts seven: `fresh_01`, `fresh_02`, `fresh_04`, `fresh_05`, `fresh_06`, `fresh_12` and `fresh_14`. The kickoff list named six and missed `fresh_06`, a missed handoff in the older reading. They stay in the working set, where the loop can target them. A question that failed before could also fail by chance in a retest, and break rule 2 for a good edit. The 11 questions left to draw from cover 6 of the 7 types, so each draw takes one of each. No `tool_policy_conflict` question is held out. `make loop-split` reads the ids from a committed data file that names the report; its code names no question id. The 12 questions not drawn are the working set. The proposer never sees a held-out question, and a test proves it. The draw happens once, in T2a, and is committed. It also leaves out every question the judge fails in any of three `claude-sonnet-5-5` runs, because the judge grades the held-out questions in every retest (ADR-0045).
- **[agreed 2026-10-19]** Repeats: each target and held-out question is answered 3 times on the unchanged prompts and 3 times with the edit. A target counts as **fixed** when the judge passes it in at least 2 of 3 answers after and at most 1 of 3 before.
- **[agreed 2026-10-19]** The acceptance rule. An edit passes only if all three hold:
  1. more than half of its target questions are fixed;
  2. no held-out question goes from passing in at least 2 of 3 answers to at most 1 of 3;
  3. no question of the 53 that passed in the before-run fails twice with the edit.
- **[agreed 2026-10-19]** A target that already passes in at least 2 of 3 answers before the edit is reported as "not reproduced" and left out of rule 1. If no target reproduces, the retest gives no verdict, and page 3 offers only reject, or keep for a later run.
- **[agreed 2026-10-19]** Edit size: one edit adds at most 300 characters, counted as the new text's length minus the old text's. No allowed prompt file grows more than 600 characters past its `baseline` row. The plan's first numbers, 600 per edit and 125% per file, contradicted each other. `answer_draft.txt` is 678 characters, so 125% would have allowed only 169 more in total. With these limits it may reach 1,278.
- **[agreed 2026-10-19]** Fix the judge when more than 2 of the last 20 "is this problem real?" answers were "no". The count only includes decisions made under the current judge model and judge prompt, so it restarts after either changes. With fewer than 20 decisions, it covers all of them.
- **[agreed 2026-10-19, changed 2026-10-20]** Models: the judge and the proposer both use Anthropic `claude-opus-5-5`, set once in `.env`. The answer model moves from `claude-sonnet-5` to `claude-sonnet-5-5` (ADR-0044).
  - Every defect found so far came from `claude-sonnet-5` answers. In T2a the judge grades `claude-sonnet-5-5` answers before the draw, and the 53's before-run is measured again.
  - The judge moves off `claude-opus-5`. So no earlier judge verdict compares with the loop's, and no person has checked this judge yet. The page-1 false-alarm count is that first check.
  - One model grades the answers and writes the fixes. Rule 3 guards against that, because code checks score the 53, not the judge.
  - `src/deploydesk/llm.py` sends only `model`, `max_tokens` and `messages`. Anthropic's notes for `claude-opus-5-5` reject none of these; T3's first paid call confirms it.
- **[agreed 2026-10-19]** The size check: one log line carrying the 8 longest passages in the corpus stays under half of the per-entry limit Cloud Logging documents when T4 runs. T4 records the limit it read and the page it read it from. The other half leaves room for the fields Cloud Run adds and for longer documents later.

> Read `AGENTS.md`, `LEARNINGS.md`, ADR-0029, ADR-0038, ADR-0040, `dev/skills/write-adr.md`, `dev/skills/write-tests.md`, `dev/skills/write-readme.md`, section 5 of `notes-judge-loop-categories.md`, and this file before starting any task, whether you are Claude Code or Codex. One task = one coherent unit. **T0 first.** T0a needs no code and can run any time before T13. **T2, then T3, then T2a, before T4.** **T7 before T8–T11.** **T11a after T11 and before T13**, because the proof run's verdict depends on it. **T12 before T13**, because the proof run follows the guide. **T12a after T12 and before T13**, because T13's retest scores the frozen 53 eval questions against T12a's answer keys and reuses its reference run. **T12b after T12a and before T13**, because T13 runs the loop that T12b changes. **T13a any time after T12a**, because it reads reference run 1 and changes nothing the prompt loop uses. **T13b after T13 and before T14**, because T14 describes the loop as built. **T14 last.** Each task adds its own `docs/running.md` entry and `.env.example` lines in the same change, as `AGENTS.md` requires. A task that changes something ARCHITECTURE describes changes ARCHITECTURE too: the eval's saved records (T2) and the request log line (T4). The prompt loop itself enters ARCHITECTURE only after the proof run.

---

## Tasks

### Groundwork

- [x] **T0 — Park the coding-agent loop**
  - Tool: Codex for CI and tests · Claude Code writes the ADR, the `AGENTS.md` and `docs/running.md` lines, and the `LEARNINGS.md` entry; Codex reviews the wording · you approve the `AGENTS.md` change.
  - Why: decision 1. A parked package that still sits in CI either breaks the build or costs follow-through work on every change to the modules it imports.
  - Locked:
    - The CI step that runs `make improvement-check` is removed; the `check` job keeps `make check`, and the `secrets` job is unchanged.
    - `AGENTS.md`: the layout line marks `improvement_loop/` as parked; the sentence that keeps it and the offline judge out of ARCHITECTURE now says `improvement_loop/` stays out while parked, and that the prompt loop and the judge enter ARCHITECTURE after this ring's proof run.
    - `docs/running.md`: each section about the coding-agent loop opens with one line saying it is parked, its last passing commit, and that no test keeps it working.
    - The last passing commit is `ad0b08b`: CI run 38916399195 on 2026-10-16 passed both `make check` and `make improvement-check`.
    - `milestone-07-close-the-loop.md`: one header line saying it is parked on 2026-10-18 and replaced by this milestone. Nothing else in that file changes.
    - **ADR-0043**, following `dev/skills/write-adr.md`, records the parking and the prompt-loop design. Worked examples: an approved edit that passes its retest and is accepted; an edit that fixes its targets but breaks a question in the 53 twice and is rejected by the rule; a suggestion to edit `judge.txt` or a question set, refused by code. Each names its test, written later in this ring.
    - The three test names, fixed now so that T8 and T11 create them under these names:
      - `prompt_loop/tests/test_retest.py::test_edit_meeting_all_three_rules_passes` (T11);
      - `prompt_loop/tests/test_retest.py::test_edit_failing_a_passing_question_twice_is_rejected` (T11);
      - `prompt_loop/tests/test_edit_checks.py::test_edit_to_judge_prompt_is_refused` (T8).
    - Three tests list packages by name, and each gains `prompt_loop/`:
      - `tests/test_plain_language.py` checks its docstrings and comments, as `AGENTS.md` will require;
      - `tests/test_architecture_doc.py` leaves its modules out of the ARCHITECTURE module map until T14;
      - `tests/test_container.py` reads the settings it uses, so T1's `PROPOSER_*` settings must be documented.
    - The no-import test also fails when a `deploydesk` module imports `prompt_loop`, and when `prompt_loop` imports `improvement_loop`.
    - `AGENTS.md`'s layout line gains `prompt_loop/`, and its plain-language rules name `prompt_loop/` beside `src/`, `improvement_loop/` and `tests/`. `make check` lints, type-checks and tests the package, and the application coverage floor counts it.
    - Agreed 2026-10-19: the package's tests live in `prompt_loop/tests/`, as `improvement_loop/tests/` do. The `testpaths` setting in `pyproject.toml` gains that folder, and the coverage floor leaves it out.
    - Agreed 2026-10-19: `make record-prompts` runs only `tests.record_prompt_snapshots`. It stops calling the parked loop's recorder, because T7 and T11 run it after every edit, and parked code must not be able to stop them. The parked loop's saved prompt copy may go out of date; whoever restarts that loop records it again.
  - Done when (each asserted):
    - [x] the CI workflow has no step running `make improvement-check`, and a CI run on the branch passes
      - Evidence: `tests/test_tooling.py::test_ci_runs_the_canonical_quality_gate_on_push_and_pull_request` checks the step list. [CI run 39387259890](https://github.com/lejsmont/deploydesk/actions/runs/39387259890) on `ring7-t0-park-loop`, commit `6473a5c`: `check` and `secrets` both passed.
    - [x] the no-import test fails on a planted `import prompt_loop` in a `deploydesk` module and on a planted `import improvement_loop` in `prompt_loop`, each seen failing, then passes once they are removed
      - Evidence, Codex on 2026-10-19 with `make check`: `test_no_agent_module_imports_prompt_loop` failed with `deploydesk must not import prompt_loop: ['src/deploydesk/__init__.py']`. `test_no_prompt_loop_module_imports_improvement_loop` failed with `prompt_loop must not import improvement_loop: ['prompt_loop/__init__.py']`. Both passed after removal; `make check` exit 0 on 2026-10-20.
    - [x] `make check` runs `prompt_loop`'s lint, type check and tests, seen failing on a planted type error in it
      - Evidence, Codex on 2026-10-19: `make check` stopped at `make typecheck` with `prompt_loop/__init__.py:7: error: Incompatible types in assignment [assignment]`. Lint covers it through `ruff check .`, and tests through `testpaths`.
    - [x] ADR-0043 committed, with three worked examples in the template's sections
      - Evidence: committed in `6473a5c`, with the three agreed examples and a fourth on the parked loop breaking. `tests/test_adr_structure.py` passed in that commit's CI run.
    - [x] committed — `6473a5c`, "T0 — Park the coding-agent loop, and add the prompt_loop package"

- [x] **T0a — Correct the record on three answers with answer review on**
  - Tool: Claude Code writes; Codex reviews the wording · no code and no paid run.
  - Why: a check on 2026-10-19 found that the final handoff in `fresh_01`, `fresh_04` and `fresh_14` came from code, not from either model. Each revision was cut off at the 700-token reply limit after the request's one larger retry was spent, and code turned it into a handoff. `evals/reports/2026-09-20-t12-reviewer-comparison.md`, lines 107–111, credits answer review with correcting `fresh_14`'s missed handoff, and says the other two kept unneeded handoffs.
  - Locked:
    - The report is a committed record and is not rewritten. A new `LEARNINGS.md` entry corrects it: for each of the three answers, what the trace shows, the code path, and which sentence it corrects.
    - The entry says which of the five defects the 2026-09-22 entry's "corrected one of five" refers to, and whether that still holds.
    - The entry adds what the check found: in 3 of the 5 defect cases checked, a revision was cut off and became a handoff. It doesn't change the decision to keep answer review off.
    - Every sentence in the README, the discovery brief, ARCHITECTURE, the threat model and `docs/running.md` that repeats the report's credit is corrected in the same change.
  - Done when (each asserted):
    - [x] the `LEARNINGS.md` entry committed, naming the report's lines and quoting the trace fields for each of the three answers — `a66bee1`
      - Evidence: the entry "Code, not answer review, made three handoffs in the review comparison" names report lines 96, 107–108 and 110–111. Its table quotes `needs_escalation`, `reviews[0].verdict`, `final_decision`, `escalation_reason` and two `model_calls` fields for each of `fresh_01`, `fresh_04` and `fresh_14`.
    - [x] each repeated sentence listed with its file and line and corrected, or the entry says none was found — `a66bee1`
      - Evidence: the entry lists `docs/discovery-brief.md` lines 187–188, rewritten in the same commit. It says README lines 291–295 already describe the cut-off correctly, and that ARCHITECTURE, the threat model and `docs/running.md` repeat none of the credit.
    - [x] `make check` passes, including the figure check
      - Evidence: `make check` exit 0 locally on 2026-10-20, with 98.89% coverage and 24/24 diagrams; its tests include `tests/test_review_figures.py`. [CI run 39390608278](https://github.com/lejsmont/deploydesk/actions/runs/39390608278) on `ring7-t0a-correct-review-credit`, commit `a66bee1`: `check` and `secrets` both passed.
    - [x] committed — `a66bee1`, "T0a — Code, not answer review, made three handoffs in the review comparison"

- [x] **T1 — One command says which settings are missing**
  - Tool: Codex · reviewer: Claude Code.
  - Why: the first easy-path property. Today the judge alone needs about ten exported settings.
  - Locked:
    - `make loop-check` is free. It reads `.env` and the shell, never overriding the shell, and checks the answer model, the judge and the proposer: provider, model, key, both prices.
    - It also checks `docker` (needed for Docker logs), `gcloud` (needed for Cloud Run logs and calls), and the service address and API key the question sender needs.
    - Each line names the setting, says in plain words what it is for and which steps need it, and says whether it is set. The command exits with an error when a setting every step needs is missing.
    - The proposer settings follow the judge's naming (`PROPOSER_PROVIDER`, `PROPOSER_MODEL`, `PROPOSER_API_KEY`, `PROPOSER_INPUT_USD_PER_MTOK`, `PROPOSER_OUTPUT_USD_PER_MTOK`, …) and go into `.env.example`.
  - Done when (each asserted):
    - [x] removing any one required setting makes `make loop-check` name it and exit 1 — one test per setting
      - Evidence: `prompt_loop/tests/test_check.py::test_missing_required_setting_names_it_and_exits_one` runs once for each of the 12 required settings: three models, three keys and six prices. Each run asserts the command's exit code 1 and the setting's name; `make` then reports `Error 1`. The three providers default to `anthropic`, so they aren't required. `make check` exit 0 on 2026-10-20.
    - [x] a complete `.env` passes, and the test proves no model client was created
      - Evidence: `test_complete_env_passes_without_a_model_client_or_network` replaces the model-client builders and socket connections with stubs that fail if called. It asserts exit code 0 and that no stub was called.
    - [x] committed — `fb5b2c6`, "T1 — make loop-check says which settings are missing"
      - Evidence: [CI run 39407156989](https://github.com/lejsmont/deploydesk/actions/runs/39407156989) on `ring7-t1-loop-check`, commit `fb5b2c6`: `check` and `secrets` both passed.

- [x] **T2 — One saved-answer record, with the prompt version**
  - Tool: Codex · reviewer: Claude Code.
  - Why: decisions 3 and 5. The judge, the log reader and the grouping all read the same record.
  - Locked:
    - `SavedAnswer` in `src/deploydesk/schema.py` replaces `_AdjudicationResult`, with the same JSON keys plus `prompt_version` and `source`, both defaulted.
    - Each saved answer, and each scored `product_live` row, also records `answer_provider` and `answer_model`, both defaulted to `""`. Grouping and the 53's reuse rule need them once the answer model changes.
    - Passage text stays in `trace.retrieval_steps[].hits[].text`; look-up results stay in `tool_evidence`.
    - `prompt_version` is computed by one function in `deploydesk`, used by the eval and, in T4, by the service.
    - `make loop-answer SET=<question set> REPEAT=<n>` runs the question-only eval and writes timestamped files under `evals/results/loop/`. It prints the estimated cost first and runs only with `CONFIRM=1`.
    - `make loop-split SEED=<n>` draws the held-out questions once and writes the working set and the held-out set as two question sets under `evals/datasets/`. It refuses to overwrite either, and both files record the seed. It leaves out the questions listed in the committed data file the kickoff choice describes. T2 builds the command; the person runs it in T2a.
    - The working and held-out sets use ids that name no design and no expected outcome; a test checks every id in them. The judge never grades `comparison_53.jsonl` in the loop, so its ids stay as they are.
    - The scored eval's run files also carry `prompt_version`, and whether the tree was clean.
    - No rendered prompt changes, and `make record-prompts` is not run.
  - Done when (each asserted):
    - [x] an existing adjudication record from 2026-09-20, copied into a test fixture, reads as a `SavedAnswer` with `prompt_version` empty
      - Evidence: `prompt_loop/tests/fixtures/saved_answer_2026_09_20.jsonl` is line 4 of `evals/results/2026-09-20T105008.314967Z-adjudication-live.jsonl`, `fresh_04`, byte for byte. `test_real_old_answer_keeps_evidence_and_defaults` reads it with `prompt_version` `""` and `source` `eval`, and asserts nothing else changed.
    - [x] a new record carries `prompt_version`, and changing one byte of `answer_draft.txt` changes it
      - Evidence: `tests/test_adjudication.py::test_fresh_run_saves_unscored_evidence_without_changing_comparison` asserts a 12-character `prompt_version` and `source` `eval` on every new record. `test_prompt_version_hashes_names_lengths_and_bytes_in_order` flips one bit of a copied `answer_draft.txt` and asserts a new value.
    - [x] a scored run file carries `prompt_version`
      - Evidence: `test_scored_run_file_carries_prompt_and_worktree` writes a scored run file for each working-tree state, `clean`, `modified` and unknown. It asserts the row's `prompt_version` and `worktree_state` match the run details.
    - [x] `make loop-split` refuses a second draw, and the held-out set holds at most one question per `defect_class`
      - Evidence: `test_make_split_refuses_second_draw_on_temporary_datasets` runs the target twice on a copy and asserts the first draw's bytes are unchanged. `test_split_records_seed_excludes_defects_and_refuses_second_draw` asserts 6 held-out questions of 6 different kinds, none of them excluded.
    - [x] every recorded prompt snapshot unchanged — `make check` compares them byte for byte
      - Evidence: `make check` exit 0 on 2026-10-20, with 98.84% coverage; `make record-prompts` was not run.
    - [x] a new saved answer and a scored `product_live` row carry the answer provider and model; the 2026-09-20 record reads with both empty
      - Evidence: `test_fresh_run_saves_unscored_evidence_without_changing_comparison` asserts the configured provider and model on every new record. `tests/offline/test_eval.py::test_product_live_uses_local_embeddings_real_client_boundary_and_token_cost` asserts them on `product_live` rows and `""` on the free runners' rows. `test_real_old_answer_keeps_evidence_and_defaults` reads the 2026-09-20 record with both `""`.
    - [x] every id in the exclusions file exists in `fresh_adjudication.jsonl`
      - Evidence: `test_exclusions_match_report_defects_and_name_existing_questions` asserts that, and that the file lists exactly the questions in the report's "defect in any reading" rows.
    - [x] committed — `518320d`, "T2 — One saved-answer record, with the prompt version and the answer model"
      - Evidence: [CI run 39440590614](https://github.com/lejsmont/deploydesk/actions/runs/39440590614) on `ring7-t2-saved-answer`, commit `518320d`: `check` and `secrets` both passed.

### Inputs

- [x] **T3 — The judge grades saved answers with no answer key**
  - Tool: Codex · reviewer: Claude Code.
  - Why: decision 4. The loop's answers have no answer key.
  - Locked:
    - `make loop-judge` grades the newest saved-answer file, with no path to copy. It writes a timestamped judge file under `evals/results/loop/` that names the SHA-256 of the file it graded and never replaces another file. That fixes the defect where a second same-day run replaced the day's file.
    - `judge.txt` and `judge_repair.txt` stay byte-identical; the existing judge path for scored eval results keeps its behaviour and its tests.
    - For each saved answer, the judge's handoff decision is compared with DeployDesk's `needs_escalation`; the two support verdicts are used as they are.
    - The judge reads saved look-up results first and falls back to the fixtures only for records without them.
    - The id placed in the judge prompt is opaque.
    - Paid: prints the estimate, runs only with `CONFIRM=1`. It follows the rules `make loop-answer` settled: the estimate alone exits 0, and a refusal prints one line naming the fix.
    - The review page's `--judge` option reads the file `make loop-judge` writes. So a person can check the judge's failures on a page before page 1 exists.
    - Each judge row records the judge model and `judge_prompt_version`, the same 12-character hash over `judge.txt` and `judge_repair.txt`. Page 1's false-alarm count restarts when either changes.
    - A failed verdict and a missing answers file each end in one line that names the count or the fix. An unexpected error keeps its traceback; if a verdict was already saved, a line first names the partial file and its count.
  - Done when (each asserted):
    - [x] with a stand-in judge model, a saved answer where the judge says a person was needed and DeployDesk answered is recorded as a missed handoff, and the reverse as an unneeded handoff
      - Evidence: `prompt_loop/tests/test_judge.py::test_saved_handoffs_keep_real_ids_and_support_verdicts` asserts `missed` and `over` for the two cases, each under the answer's real question id.
    - [x] a test renders the judge prompt for a saved answer and finds no question id from any question set; it reads the ids as the existing literal-id check does
      - Evidence: `prompt_loop/tests/test_judge.py::test_saved_prompt_contains_no_question_set_id`.
    - [x] a fixture file changed after the answer was saved doesn't change what the judge sees, seen failing with the saved-first rule removed
      - Evidence: `prompt_loop/tests/test_judge.py::test_saved_evidence_survives_changed_fixtures` and `test_empty_saved_tools_never_fall_back_to_fixtures`. Codex reported the first failing with the rule removed.
    - [x] two runs on one day leave two judge files, and the next step reads the newer one
      - Evidence: `prompt_loop/tests/test_judge.py::test_two_runs_keep_both_files_and_select_newer_name` checks `newest_judge_file()`, which grouping will call.
    - [x] a review page built with `--judge` from a `make loop-judge` file shows the judge's verdict on each answer
      - Evidence: `prompt_loop/tests/test_judge.py::test_review_cli_displays_each_verdict_and_refuses_wrong_hash`, and `test_repeated_answer_review_choices_round_trip_in_browser` in Chrome through Puppeteer.
    - [x] judge rows record the judge prompt's version, and each refusal ends in the line the guide quotes
      - Evidence: `prompt_loop/tests/test_judge.py::test_rows_record_judge_prompt_hash`, `test_judge_hash_tracks_each_file_without_changing_answer_hash`, `test_failed_verdicts_explain_retry_and_count`, `test_unexpected_error_keeps_traceback_and_completed_verdicts` and `test_make_judge_no_answers_prints_exact_refusal`. `make check` exit 0 on 2026-10-20.
    - [x] committed — `53ab91c`, "T3 — The judge grades saved answers with no answer key"
      - Evidence: [CI run 39473000271](https://github.com/lejsmont/deploydesk/actions/runs/39473000271) on `ring7-t3-loop-judge`, commit `53ab91c`: `check` and `secrets` both passed. It was the first CI run of the browser test for repeated answers.

- [x] **T2a — The judge grades `claude-sonnet-5-5` answers, then the held-out draw**
  - Tool: you, for the paid runs, the checks and the draw. Codex changes the code and tests. Claude Code writes the report and ADR-0045; Codex reviews them.
  - Why: every defect found so far came from `claude-sonnet-5`. The loop needs failures the new answer model makes. The judge grades the held-out questions in every retest. So the draw must not hold out a question the judge fails.
  - Locked:
    - Settings first. In `.env`, set `LLM_PROVIDER=anthropic` and `DEPLOYDESK_LLM_MODEL=claude-sonnet-5-5`, with that model's two prices. Blank `REVIEWER_MODEL`. Then run `make loop-check`: its five answer-model lines and five judge lines must be ready.
    - Three runs. Each answers the 18 once with `make loop-answer SET=fresh_adjudication REPEAT=1 CONFIRM=1`. Then `make loop-judge CONFIRM=1` grades it. One answer per question keeps each run readable on the existing review page.
    - For each run, build its page with `python3 -m src.review_sheet --results <that run's file> --judge <its judge file> --output <a new name for each run>`. The person checks only the answers the judge failed, and records both judgments for each. They export the decisions into `evals/adjudications/`, as `docs/running.md` test option 6 describes.
    - The review page reads the saved judge file, so it marks earlier runs without calling a model. It marks each answer the judge failed, and names the kind of failure. Previous failure and Next failure move between them. An answer with no usable verdict shows as not graded.
    - `make loop-judge` also lists the answers it just failed, before its last line.
    - Continue only if at least two questions each fail in at least 2 of the 3 runs. The person must confirm those failures are real. Otherwise stop, and agree a harder question set before T4.
    - The new report lists the judge's failures by question and run, with the person's verdict on each. Its table matches the 2026-10-15 report's format, so a test can read it.
    - **ADR-0045**: the draw also leaves out every question the judge failed in any run, real or not, because rule 2 uses the judge's grades. It replaces ADR-0044's sentence about two full readings.
    - The exclusions file names both reports, and a test reads every report it names. `test_split_draws_each_eligible_kind_after_exclusions` counts the eligible questions and types from the file.
    - `make category-rates` searches both `evals/results/` and `evals/results/loop/`. It uses `answer_index` to find a repeated answer.
    - The two estimates use the three-run averages, rounded up: 4,669 input and 873 output tokens per answer, and 3,906 input and 670 output tokens per verdict. The [2026-10-21 report](../../evals/reports/2026-10-21-sonnet-5-5-judge-check.md) lists the source files.
    - Then the person runs `make loop-split SEED=<n>`, once. If the exclusions leave fewer than 6 types, the draw refuses. Agree the held-out count again before drawing.
  - Done when (each asserted):
    - [x] a dated report in `evals/reports/` lists the judge's failures by question and run, the person's verdict on each, the count found not real, the cost of the three runs, and the decision to keep the 18 or not
      - Evidence: [the 2026-10-21 report](../../evals/reports/2026-10-21-sonnet-5-5-judge-check.md). The judge failed 7 of 54 answers; the person found all 7 real. The runs cost $2.93. The decision is to keep the 18, because `fresh_14` failed in 3 of 3 runs and `fresh_01` in 2 of 3. Codex checked every figure against the saved files.
    - [x] the exclusions file lists every question either report names
      - Evidence: `prompt_loop/tests/test_split.py::test_exclusions_match_report_defects_and_name_existing_questions` reads both reports named in `held_out_exclusions.json`, and asserts their ids equal the file's seven.
    - [x] the review page marks each failed answer and moves between failures, tested in Python and in the browser; `make loop-judge` lists the failed answers
      - Evidence: `tests/offline/test_judge.py::test_judge_failure_kind_gives_wording`, `tests/offline/test_review_sheet.py::test_sheet_failure_markers_require_answers_hash`, and `prompt_loop/tests/test_judge.py::test_repeated_answer_review_choices_round_trip_in_browser` in Chrome. `test_make_stand_in_failure_summary_precedes_results` checks the line `make loop-judge` prints. `make check` exit 0 on 2026-10-21.
    - [x] ADR-0045 committed, and listed in `docs/adr/README.md` — `0c45af6`
      - Evidence: `docs/adr/0045-hold-out-only-questions-the-judge-passes.md`, and its row in `docs/adr/README.md`, are both in commit `0c45af6`.
    - [x] the two question sets and their `.meta.json` files committed, with the seed recorded — `0c45af6`
      - Evidence: seed 45. `loop_held_out.jsonl` holds `fresh_03`, `fresh_07`, `fresh_10`, `fresh_13`, `fresh_15` and `fresh_18`, one of each of 6 types. `loop_working.jsonl` holds the other 12, including the seven left out. Both `.meta.json` files record the seed, both input files and their SHA-256.
    - [x] committed — `0c45af6`, "T2a — The judge grades Sonnet 5.5 answers, then the held-out draw"
      - Evidence: [CI run 39569947105](https://github.com/lejsmont/deploydesk/actions/runs/39569947105) on `ring7-t2a-judge-and-draw`, commit `0c45af6`: `check` and `secrets` both passed.

- [x] **T4 — The request log carries the evidence**
  - Tool: Codex · Claude Code writes ADR-0046 and the threat-model line; Codex reviews the wording.
  - Why: decision 11. Without the passage text and look-up results, the judge can't grade an answer read from a log.
  - Added 2026-10-21: T2 gave saved answers the answer model's name after this list was written. The log reader builds a saved answer from one line. That answer needs its citations and confidence, and the loop groups answers by answer model (decision 5). So the line carries those too.
  - Locked:
    - With `LOG_ANSWER_TEXT` on, `request_completed` adds four fields:
      - `passages`: each passage of the final retrieved set, as the trace records it, with its `chunk_id`, `doc_id` and `text`.
      - `tool_evidence`, from `resolve_tool_evidence`.
      - The answer's `citations` and `confidence`.
    - With the switch off, none of the four appear.
    - Every line adds `request_id` (a random hex id per request) and `prompt_version`. The `/query` response adds the `X-Request-Id` header with the same value.
    - Every line adds `answer_provider` and `answer_model`, from the settings that built the request's model client. Both are `""` when the request built no client.
    - If the look-up join fails, the response doesn't change. The line leaves out `tool_evidence` and names the error's type in `tool_evidence_error`.
    - The existing test that compares the line's exact keys in both modes moves in the same commit.
    - **ADR-0046**: what the line carries, why under the existing switch, and what still never appears. It names the two earlier choices it reverses when the switch is on (decision 11). Worked examples: a policy question with the switch on; an account question whose look-up values now appear; the switch off.
    - `docs/threat-model.md` states that, with the switch on, the line now holds look-up values and customer and invoice ids, and where the switch is on.
    - `docs/running.md`'s step that finds a log line by its query hash uses `request_id` instead.
  - Done when (each asserted):
    - [x] with the switch on, each logged passage's text equals its text in the answer model's prompt. The one difference: the prompt escapes its own markers, such as `CONTEXT_END`.
      - Evidence: `tests/test_app.py::test_post_query_logs_prompt_evidence_and_request_identity` reads the context block of the prompt the stand-in answer model received. It checks every passage there, including one that holds `CONTEXT_END`. Codex reported it failing before the change.
    - [x] with the switch off, the line holds no passage text and no look-up values, and gains only `request_id`, `prompt_version`, `answer_provider` and `answer_model`
      - Evidence: `tests/test_obs.py::test_log_request_trace_adds_only_opted_in_evidence` compares the whole line for four settings that leave the switch off, and for two that turn it on.
    - [x] a look-up join that fails leaves the response unchanged, and the line names the error's type
      - Evidence: `tests/test_app.py::test_post_query_fixture_join_failure_keeps_successful_answer`: status 200 with the answer, no `tool_evidence`, and `tool_evidence_error` set to `ValueError`.
    - [x] the response header and the log line carry the same `request_id`
      - Evidence: `tests/test_app.py::test_post_query_logs_prompt_evidence_and_request_identity`, which also checks that two requests get different ids, and `test_post_query_emits_structured_request_log_for_escalation`.
    - [x] a line with 8 passages stays under the size agreed at kickoff
      - Evidence: `tests/test_obs.py::test_log_request_trace_with_eight_longest_passages_fits_cloud_logging` keeps the line under 131,072 bytes. That is half of the approximate 256 KiB per entry on https://docs.cloud.google.com/logging/quotas, read 2026-10-21. The line measured about 10 KB. `make check` exit 0 on 2026-10-21, coverage 98.87%.
    - [x] ADR-0046 and the threat-model line committed — `1269a1f`
    - [x] committed — `1269a1f`, "T4 — The request log carries the evidence"
      - Evidence: [CI run 39601940525](https://github.com/lejsmont/deploydesk/actions/runs/39601940525) on `ring7-t4-request-log-evidence`, commit `1269a1f`: `check` and `secrets` both passed. A second run for the same push, [39601935042](https://github.com/lejsmont/deploydesk/actions/runs/39601935042), passed both too.

- [x] **T5 — The log reader**
  - Tool: Codex · reviewer: Claude Code · you capture the real log lines.
  - Why: the loop should read what the deployed service actually receives, which only its logs record. Today that is the question sender's questions. Demo scenario runs have fixed inputs, so visitors add new questions only through a chat, if one is built later.
  - Locked:
    - `make loop-read-logs SOURCE=docker` reads a named local container with `docker logs`, taking both stdout and stderr.
    - `make loop-read-logs SOURCE=cloudrun SINCE=<date>` runs `gcloud logging read` filtered to the service and the `request_completed` event, takes the JSON payload, and keeps the revision name when the entry carries one. It only reads, so it changes nothing in GCP.
    - Both write saved answers under `evals/results/loop/`, with `source: log`, id `log-<request_id>`, and duplicates by `request_id` dropped.
    - Lines without evidence — switch off, or written before T4 — are skipped and counted, never half-read.
    - The guide's Docker entry starts the container with a name.
  - Added 2026-10-21, after T4:
    - Four more kinds of line are skipped and counted, each by name. They are a failed look-up join (`tool_evidence_error`), answer review on, a blank question, and a line that doesn't parse. The loop measures answers with answer review off, as `make loop-answer` does. A line can't carry answer review's drafts, so the reader can't rebuild them. A blank question has nothing to grade: the gate hands it off before any model call, and the judge refuses an answer with no question.
    - A log answer's `defect_class` is `unlabeled`. The question sender's receipts (T6) give a sent question its real one. A question nobody wrote keeps `unlabeled`. The review page refuses a saved answer with an empty one.
    - The saved answer leaves out what no log line holds: the search query, answer review's drafts, and a decline's detail. Its trace holds one search step with the final passages, or none when there were no passages.
    - `SavedAnswer` gains `service_revision`, the Cloud Run revision name, or `""`.
    - Defaults follow the guide's own names: `CONTAINER=deploydesk`, and `PROJECT=deploydesk SERVICE=deploydesk` for Cloud Run. `SINCE` must be a date.
    - The file is named `<time>-log-<source>-answers.jsonl`, so `make loop-judge` reads it next. A read that saves no answer writes no file, and exits 1 with one line naming the fix.
  - Done when (each asserted):
    - [x] lines captured from a real Docker container running this ring's image become valid saved answers, and the capture is committed as a test fixture — synthetic data only — `25e199a`
      - Evidence: `prompt_loop/tests/test_read_logs.py::test_text_on_capture_saves_every_logged_field` saves the 3 answered questions from `docker_logs_2026_10_21_text_on.txt` and counts its blank question as skipped. `test_captured_answers_reach_judge_and_review_page` loads them through `make loop-judge`'s reader, the judge with a stand-in model, and the review page. Claude Code read both captures before the commit: made-up data only, with no key, token or real address.
    - [x] a line without evidence, captured from the same container image with the switch off, is counted as skipped, and the count is printed
      - Evidence: `prompt_loop/tests/test_read_logs.py::test_text_off_capture_counts_missing_evidence` reads `docker_logs_2026_10_21_text_off.txt` alone and with the text-on capture. Alone, the capture prints the count and the message naming `LOG_ANSWER_TEXT=true`, and writes no file. With the text-on capture, the read saves three answers and counts the line as skipped.
    - [x] the Cloud Run path is proven only in T13, on a real export; until then the guide says it is untested
      - Evidence: `docs/running.md`, "Read answers from the service's logs", says "This path is untested" above its options. No test reaches real Cloud Logging. `prompt_loop/tests/test_read_logs.py::test_cloudrun_command_filter_and_revision` checks only the command and the parsing, with a stand-in for `gcloud`.
    - [x] committed — `25e199a`, "T5 — The log reader"
      - Evidence: [CI run 39782485477](https://github.com/lejsmont/deploydesk/actions/runs/39782485477) on `ring7-t5-log-reader`, commit `25e199a`: `check` and `secrets` both passed.

- [x] **T6 — The question sender**
  - Tool: Codex · reviewer: Claude Code.
  - Why: nothing else asks the service questions, so without it there would be no log lines to read.
  - Locked:
    - `make loop-send SET=<question set> URL=<address>` posts each question to `/query` with the API key the service already uses. For a Cloud Run address it adds a Google identity token, as the guide's Cloud Run option already does.
    - It sends one question at a time. On a refusal from the request budget it waits and retries, up to a fixed number of times.
    - It writes a receipt per question (question id, HTTP status, `request_id`). The log reader then reports any receipt with no matching log line.
    - The log reader gives a log answer whose `request_id` matches a receipt that question's id, so its topic tags and held-out status are known. A log answer with no receipt keeps `log-<request_id>`.
    - Paid: prints the estimate, runs only with `CONFIRM=1`. It saves no answer and grades nothing.
  - Added 2026-10-22:
    - `make loop-send` takes `SOURCE=docker` or `SOURCE=cloudrun`, as `make loop-read-logs` does, instead of an address. Docker means `http://localhost:8080`, the port the guide's container uses. For Cloud Run, `gcloud run services describe` gives the address from `PROJECT`, `SERVICE` and `REGION`. Those default to the guide's own names. So `LOOP_SERVICE_URL` leaves `.env.example` and `make loop-check`.
    - A confirmed run that writes at least one receipt keeps one receipts file, `evals/results/loop/<time>-<set>-receipts.jsonl`. A receipt holds the question's id and type, the set's name, the HTTP status, the request id and the number of tries.
    - Some replies mean every later question would fail too, so the run stops at once. That is a 200 reply with no `X-Request-Id`, a refused API key (401), a refused identity token (403), or no connection. One line names the fix, and the receipts already written stay.
    - The log reader matches receipts from every receipts file. It names the receipts with status 200 and no log line, from the newest file with the same `SOURCE`.
    - The estimate alone exits 0. A confirmed run exits 0 only when every question got status 200.
  - Done when (each asserted):
    - [x] against the app run in-process with a stand-in answer model, every question gets a receipt with the `request_id` from the response header
      - Evidence: `prompt_loop/tests/test_send.py::test_app_receipts_join_captured_logs_to_question_ids` sends through FastAPI's `TestClient`. Each receipt's request id equals its response's `X-Request-Id`, and the log reader turns the captured lines into answers with those question ids.
    - [x] a budget refusal is retried after a wait, then recorded as refused once the retries run out — both asserted
      - Evidence: `prompt_loop/tests/test_send.py::test_budget_waits_retries_and_continues` checks each wait against `Retry-After`. After 3 retries, the receipt says 429 with 4 tries, and the next question is still sent. `test_budget_retry_can_succeed` checks a retry that gets an answer.
    - [x] the log reader names a receipt that has no log line
      - Evidence: `prompt_loop/tests/test_read_logs.py::test_only_newest_successful_receipts_without_log_lines_are_named` and `test_missing_lines_use_newest_same_source_file_but_all_receipts_label_answers`, which ignores a newer file from the other `SOURCE`.
    - [x] a log answer with a receipt carries its question's id, and one without keeps `log-<request_id>`
      - Evidence: `prompt_loop/tests/test_read_logs.py::test_receipts_from_all_files_restore_ids_and_keep_unknown_logs`, with receipts from an older and a newer file.
    - [x] committed — `2e67aab`, "T6 — The question sender"
      - Evidence: [CI run 39812992120](https://github.com/lejsmont/deploydesk/actions/runs/39812992120) on `ring7-t6-question-sender`, commit `2e67aab`: `check` and `secrets` both passed.

### The loop

- [x] **T7 — The history file**
  - Tool: Codex · reviewer: Claude Code.
  - Why: decision 10, and the person's requirement that old and new values live in the record itself, not only in Git, so the history can be shown on a page later.
  - Locked:
    - `prompt_loop/data/history.jsonl`, written only by `prompt_loop` code, rows only added.
    - Row kinds: `baseline` (one per allowed prompt file, full text), `suggested`, `refused`, `problem_decision`, `fix_decision`, `applied`, `retested`, `accepted`, `rejected`, `deferred`, `reverted`, `outside_edit`, `deployed`.
    - Every row has a number, a date, a `change_id` where it belongs to a change, and the SHA-256 of all rows before it.
    - The replay test starts from the `baseline` rows and applies `applied`, `reverted` and `outside_edit` rows in order. A `rejected` or `deferred` row undoes its change's `applied` edit. So an edit under retest and an accepted edit both replay. The result must equal each allowed prompt file byte for byte, and it runs in `make check`.
    - `make loop-revert CHANGE=<id>` checks the file still holds the change's new text exactly once, writes the old text back, adds a row, re-records the prompt snapshots, and prints the commit command.
    - `make loop-record-edit FILE=<prompt file>` records a prompt edit made outside the loop as an `outside_edit` row.
    - `make loop-history` prints the changes, newest first.
    - `make loop-deployed REVISION=<name>` writes a `deployed` row with the commit hash at `HEAD`, the Cloud Run revision, and the changes accepted since the last `deployed` row. It refuses when a prompt file or the history file has uncommitted changes.
  - Added 2026-10-22:
    - The allowed files are `ANSWER_PROMPT_FILES` in `prompting.py`, the reviewed list whose comment already names the loop.
    - The history starts once, with `python -m prompt_loop.history start`. It writes one `baseline` row per allowed file, and refuses if the file exists. T7's commit holds its output, so nobody runs it again.
    - "The SHA-256 of all rows before it" means the SHA-256 of the history file's bytes before that row. So a changed byte in any row fails the check at the next row. The last row has no next row, so changing or deleting it fails nothing there. The replay test catches it only when that row set or changed a prompt file's text.
    - `make loop-revert` reverts an accepted change or an outside edit, nothing else. It and `make loop-record-edit` both need `REASON="…"`, and both re-record the prompt snapshots.
    - A replay step whose text isn't found exactly once fails, and names its row.
    - The row's date is the time it was written, in a field named `recorded_at`. A command writes its row as it acts, so for loop steps that is when the step happened. An `outside_edit` row is written when the edit is recorded, and a `deployed` row after the deploy.
  - Done when (each asserted):
    - [x] the replay test fails when one character of `answer_draft.txt` is changed without a row, seen failing, and passes after `make loop-record-edit`
      - Evidence: `prompt_loop/tests/test_history.py::test_unrecorded_character_fails_then_record_edit_restores_replay`, on copies. In `make check`, `test_real_history_chain_and_replay_match_every_allowed_prompt` runs both checks on the real files in the working tree.
    - [x] the chain check fails when one byte of an earlier row is changed, seen failing
      - Evidence: `prompt_loop/tests/test_history.py::test_earlier_changed_byte_breaks_next_row_and_blocks_append`: the check names the next row, and no row can be added.
    - [x] a revert followed by replay gives back the file as it was before the change
      - Evidence: `prompt_loop/tests/test_history.py::test_accepted_edit_reverts_and_records_snapshots`, with the snapshot recorder replaced by a stand-in and its call checked.
    - [x] `make check` passes with a stand-in edit applied and its `applied` row written, and fails when that edit's text is then changed by hand
      - Evidence: `prompt_loop/tests/test_history.py::test_stand_in_applied_edit_passes_until_changed_by_hand` runs, on copies, the same checks that `make check` runs on the real files.
    - [x] `make loop-deployed` refuses with an uncommitted prompt change, seen failing
      - Evidence: `prompt_loop/tests/test_history.py::test_deployed_refuses_uncommitted_prompt_or_history`, for a prompt file and for the history file. `make check` exit 0 on 2026-10-23, coverage 98.96%.
    - [x] committed — `007029d`, "T7 — The history file"
      - Evidence: [CI run 39942084403](https://github.com/lejsmont/deploydesk/actions/runs/39942084403) on `ring7-t7-history-file`, commit `007029d`: `check` and `secrets` both passed. It was the first CI run of the replay and chain checks on the committed history file.

- [x] **T8 — Group the failures and check every edit**
  - Tool: Codex · reviewer: Claude Code.
  - Why: decisions 6 and 7. Everything here is free and can be tested with stand-in edits before any model writes one.
  - Locked:
    - Grouping reads the newest judge file and keeps only answers with the current `prompt_version` and answer model. It leaves out held-out questions, matched by question id and by a hash of the question's text. Then it groups by kind, then topic where a tag exists.
    - A handoff whose `escalation_reason` is anything other than `model_chosen` is saved as a flag with that reason, never grouped. A reply cut off twice (`answer_truncated`) is one of these.
    - Which prompt files an answer used comes from its trace, because a call's purpose doesn't name its file. `answer_draft.txt` ran when `model_calls.draft.application_calls` is above 0. `answer_repair.txt` ran when `model_calls.repair.application_calls` exceeds `model_calls.repair.expanded_reply_calls`: the cut-off retry also counts as `repair`, but resends the earlier prompt. `reviewer.txt` ran when `model_calls.review.application_calls` is above 0. `answer_revision.txt` ran when any `trace.reviews[].verdict` is `revise`, since its call counts as `draft`.
    - The checks on each edit:
      - the file is in the allowed list, and at least one target answer used it;
      - the old text occurs exactly once in the current file;
      - the set of placeholder names is the same before and after;
      - the new text contains none of the prompt markers the renderer escapes;
      - the size limits agreed at kickoff hold;
      - every failure the proposer received is targeted or listed as not addressed, exactly once.
    - A refused edit gets a `refused` row with the check that refused it. A suggestion naming anything outside the allowed list is saved as a flag.
  - Added 2026-10-23:
    - `make loop-group` runs the grouping. It calls no model and costs nothing.
      - It writes `<time>-groups.json` beside the newest judge file, using that file's time. Pages 1 and 2 read this file, and the flags are saved in it.
      - Run again for the same judge file, it prints the saved groups and rewrites nothing.
    - The judge file names the answers file it graded by that file's SHA-256. Grouping reads the answers file in `evals/results/loop/` with that SHA-256, and refuses when none matches.
    - A failure is one answer the judge failed. Its id is the answer's position in the answers file, the `answer_index` the judge file already saves. A question answered three times can give three failures.
    - Each answer counts once, under the first rule that applies: held out, older prompt, other answer model, not judged, no verdict, passed, flag. Every other answer is grouped.
    - A held-out question matches by its id, or by the SHA-256 of its text. Before hashing, each run of spaces and line breaks becomes one space, and case is ignored. The held-out questions come from `evals/datasets/loop_held_out.jsonl`.
    - Only an answer the judge failed can become a flag. A handoff that code made and the judge passed needs nothing from the person.
    - A decline is a handoff that code made too. When it has no `escalation_reason`, its flag's reason is `decline`.
    - A group holds one kind of failure and one topic, or one kind alone when the question has no tag. The kinds use the judge's wording from `judge_failure_kinds`.
    - The topic is the question's `category` in `question_categories_v1.jsonl`, read with the checks that `make category-rates` already applies. A log answer without a receipt keeps an id starting `log-`, so it has no tag.
    - The placeholder check compares how many times each placeholder name appears, before and after, and refuses a broken `@{`. So an edit may move a placeholder, but may not copy or drop one.
    - The marker check refuses an edit whose old text or new text holds a marker from any prompt. It also refuses an edit that changes any marker's count in the file. That catches old text that cuts a marker in half. So no edit can add, move or delete a marker. With the placeholder check, a placeholder between two markers stays between them.
    - An edit whose new text equals its old text is refused, since its retest would measure nothing.
    - The file size limit compares the file's length after the edit with its `baseline` row. A file already past the limit refuses every edit that leaves it past the limit.
    - Comparing the history with the prompt files reads only the four allowed files, and the checks use that text. They never open the file an edit names, so `../judge.txt` is never read.
    - Before checking, code compares the history with the prompt files. When they differ, it checks and records nothing until `make loop-record-edit` records the outside edit.
    - Code records each checked edit: `suggested` when every check passes, or `refused` naming the first check that failed.
    - A `refused` row keeps the file name as the edit gave it, even outside the allowed list. When that check refused it, the row is the saved flag that page 2 lists.
    - The check that every failure is targeted or listed as not addressed takes one group's whole reply.
      - Each question with a failure in the group appears exactly once, across every edit's targets and the not-addressed list.
      - An edit with no target, or a target outside the group, also fails it. T10 decides what a refused reply records.
  - Done when (each asserted):
    - [x] each check refuses a stand-in edit that breaks it — one test per check, each seen failing with that check removed
      - Evidence: `prompt_loop/tests/test_edit_checks.py::test_each_edit_check_refuses_only_its_rule` has one case per check. Placeholders, markers and the file limit have their own tests, and `test_reply_refuses_missing_repeated_empty_and_unknown_targets` covers the reply check. Codex removed each check in turn, and each removal failed a test.
    - [x] a stand-in edit to `judge.txt`, to a question set and to `src/deploydesk/answer.py` is each refused; the `judge.txt` case is `test_edit_to_judge_prompt_is_refused`, the name ADR-0043 gives
      - Evidence: `prompt_loop/tests/test_edit_checks.py::test_edit_to_judge_prompt_is_refused`, and `test_other_disallowed_paths_are_recorded_without_reading_them` for the question set, `answer.py` and `../judge.txt`. Each gets a `refused` row, and no prompt file changes.
    - [x] an answer whose `prompt_version` is older is counted as skipped, not grouped
      - Evidence: `prompt_loop/tests/test_group.py::test_old_prompts_and_other_models_are_counted_without_grouping`, for an older and a blank `prompt_version`, and for another answer model.
    - [x] an `answer_truncated` handoff is saved as a flag, not grouped
      - Evidence: `prompt_loop/tests/test_group.py::test_failed_code_handoffs_become_flags`, for `answer_truncated` and for a decline.
    - [x] a held-out question never reaches a group, including one read from a log with no receipt, seen failing with the filter removed
      - Evidence: `prompt_loop/tests/test_group.py::test_held_out_never_reaches_file_or_summary`, by id and by a log answer's text. With the filter removed, both cases failed. `make check` exit 0 on 2026-10-23, coverage 99.01%.
    - [x] committed — `a3fd7bf`, "T8 — Group the failures and check every edit", and `d3368bd`, "T8 — Check loop-group's own log line, not an empty stderr"
      - Evidence: [CI run 39996585982](https://github.com/lejsmont/deploydesk/actions/runs/39996585982) on `ring7-t8-group-and-check`, commit `d3368bd`: `check` and `secrets` both passed. The first commit's [CI run 39973732193](https://github.com/lejsmont/deploydesk/actions/runs/39973732193) failed one test, which expected nothing on stderr; the second commit fixed that test.

- [x] **T9 — The review server and page 1**
  - Tool: Codex for the server and page · Claude Code writes ADR-0047, the threat-model lines and the page text; Codex reviews the wording.
  - Why: decision 8. The person decides which failures are real before the proposer runs, so no paid call goes to a false alarm. A person reviews saved model output on a browser page, never by editing a data file.
  - Locked:
    - `make loop-review` starts the server on `127.0.0.1` with a random token in the address. It opens the browser on the review that is waiting: page 1 after `make loop-judge`, page 2 after `make loop-propose`. It refuses a request without the token.
    - **Page 1, for each failure that grouping kept:** the question, the answer, every passage found with the cited ones marked, the look-up results and the judge's reason. The person answers "is this problem real?" — yes or no. Grouping leaves out held-out questions, answers from an older prompt or another model, and flags. So page 1 asks only about failures the proposer could receive.
    - Page 1 also lists the flags that grouping saved, such as a handoff that code made, each with its reason. A flag takes no choice.
    - Every choice starts blank. The server saves each choice as soon as the person makes it. First it checks that the id is known, the value is allowed, and the input file's hash is unchanged. Leaving and returning continues the work.
    - Page 1 shows the false-alarm count over the last 20 "is this problem real?" answers made under the current judge model and prompt. It says plainly when the rule says to fix the judge.
    - **ADR-0047** has three worked examples. The first is a review completed in one sitting. The second is a review continued after closing the browser. The third is a refused request: one without the token, or a choice for an unknown id. `docs/threat-model.md` gains the server's lines.
  - Added 2026-10-23:
    - Each choice becomes a `problem_decision` row in the history file, saved the moment the person makes it.
      - The row names the groups file and its SHA-256, the answer's position and question id, and the choice. It also copies the judge's provider, model and prompt version from the groups file.
      - A changed choice adds a new row, and the newest row for that answer counts. A choice can switch between yes and no, but can't go back to blank.
      - Why the history file: the false-alarm count needs answers from earlier judge runs, and Git ignores the folder that holds the groups files.
    - When the server stops, it prints the git commands that commit the history file, if it saved a choice.
    - When the newest judge file has no groups file yet, `make loop-review` runs the grouping first. So `make loop-group` is optional.
    - Page 1 shows each failure once, even when it sits in two groups, with all its kinds and its topic.
    - "The current judge model and prompt" means the judge's provider, model and prompt version saved in the groups file under review.
    - The false-alarm count takes the newest choice for each answer that judge graded, across every groups file. It counts the "no" answers among the 20 most recent.
    - The token is 32 random bytes, new each time the server starts. It sits in the address's path: `http://127.0.0.1:<port>/<token>/`.
      - Every route sits under the token. Any other address gets `Not found.`, and the page's links and script never leave the server.
      - The system picks a free port.
    - Before it starts, the server checks that the answers file and the judge file still have the SHA-256 the groups file names.
    - A choice sends the answer's position, yes or no, and the groups file's SHA-256 from when the page opened. Unless all three check out, the server saves nothing.
    - The page escapes every value it shows, since a question, passage or answer can hold HTML. Its script and style come from the server. A header tells the browser to run no other script.
    - T9 builds page 1 only. T10 adds page 2, and the rule for which page opens.
  - Done when (each asserted):
    - [x] a request without the token is refused, and the server listens only on `127.0.0.1`
      - Evidence: `prompt_loop/tests/test_review.py::test_routes_without_right_token_are_plain_404`, for no token, a wrong token, `/docs` and `/openapi.json`. `test_main_binds_loopback_prints_progress_and_stop_commands` connects to the running server and checks that its socket and host are `127.0.0.1`.
    - [x] a choice for an unknown id, and a choice after the input file changed, are each refused
      - Evidence: `prompt_loop/tests/test_review.py::test_choice_refusals_write_nothing` and `test_changed_groups_refuses_open_page_choice`. Neither refusal writes a history row.
    - [x] no choice is selected when a card first opens
      - Evidence: `prompt_loop/tests/test_review.py::test_fresh_page_has_blank_choices_and_all_evidence_once`, and the Chrome test below, which counts no checked choice on first opening.
    - [x] closing the browser loses no saved choice
      - Evidence: `prompt_loop/tests/test_review.py::test_browser_saves_choice_after_close_and_return` runs Chrome against a real server: it chooses, waits for `Saved.`, closes the page and opens it again. `test_main_restart_changes_token_and_reports_saved_progress` restarts the server with a new token.
    - [x] with 3 "no" answers among the last 20, the page shows the fix-the-judge message; with 2 it doesn't
      - Evidence: `prompt_loop/tests/test_review.py::test_false_alarm_threshold_and_judge_identity`, which also leaves out another judge model and another judge prompt. `make check` exit 0 on 2026-10-24, coverage 99.04%.
    - [x] committed — `b2c0ccf`, "T9 — The review server and page 1"
      - Evidence: [CI run 40111611496](https://github.com/lejsmont/deploydesk/actions/runs/40111611496) on `ring7-t9-review-server`, commit `b2c0ccf`: `check` and `secrets` both passed. It was the first run of the Chrome test against a real review server on CI's Linux machine.

- [x] **T10 — The proposer and page 2**
  - Tool: Codex · reviewer: Claude Code · you for the paid run · Claude Code writes the page text; Codex reviews the wording.
  - Why: the one model call that writes the fix, and the person's check of each fix before any paid retest.
  - Locked:
    - `make loop-propose` refuses to start while any failure on page 1 has no "is this problem real?" answer. It counts only those failures, not flags or the failures grouping left out, and says how many are left.
    - It sends one model call per group, plus at most one repair call, using the proposer settings, through the existing provider registry. It sends only the failures the person marked real. A group with none marked real gets no call.
    - Its prompt is `src/deploydesk/prompts/proposer.txt`, beside every other model call's prompt, as `loop_meaning.txt` already is. The existing render function fills it, escaping every value by default. It joins the prompt inventory, the recorded snapshots and the prompt-safety scan, and the call-site test reads `prompt_loop/`.
    - It sees, for each failure marked real in the group, the question, the answer, the passage text, the look-up results and the judge's reason. It also sees the current text of each allowed prompt file the group's answers used.
    - It also sees every earlier edit the person rejected for the same target questions, with the person's reasons.
    - It returns JSON: `edits: [{file, old_text, new_text, reason, targets}]` and `not_addressed: [{question, reason}]`. An unreadable reply gets one repair call. If that reply is unreadable too, code records the group as failed, with no edit.
    - Code runs T8's checks on every edit, and records it as `suggested` or `refused`.
    - **Page 2, for each suggested edit:** the old and new text side by side, and each target with its failure and the judge's reason. It also shows the not-addressed list with reasons. The person answers "is this fix right?" — approve or reject, with an optional reason.
    - Page 2 runs on T9's server, which checks each choice the same way.
    - Page 2 also lists the refused edits and the flags the proposer's reply produced, each with the check or reason. They take no choice.
    - Paid: prints the estimate, runs only with `CONFIRM=1`.
  - Added 2026-10-24:
    - `make loop-propose` reads the groups file of the newest judge file, which `make loop-review` writes. So page 1 always comes first.
    - The repair call has its own prompt, `proposer_repair.txt`, as the judge's does. Neither proposer file is an allowed file, so the loop can never edit them.
    - The proposer sees each question as a label such as `q1`, not as its id, and code maps the labels back. The judge's numbered ids work the same way. Text inside the evidence goes as written.
    - For each prompt file, the proposer also sees how many more characters the file may grow, counted from its `baseline` row.
    - An earlier edit counts as rejected when its newest `fix_decision` says reject, or when it has a `rejected` row. The proposer sees it, with the person's reason, when one of its targets has a failure marked real in the group.
    - A reply is unreadable when it was cut off, or when its JSON doesn't fit the agreed shape. Only an unreadable reply gets the repair call.
    - A readable reply that fails the every-failure check is refused whole. None of its edits gets a row.
    - Each group's outcome is one line in `<time>-proposals.jsonl`, beside the groups file.
      - A group with a usable reply is never sent again for that groups file, even when code refused all its edits.
      - Running the command again sends each group whose outcome is missing, unreadable or refused.
    - Once the proposals file exists for a groups file, that file's page-1 choices can't change, even when every reply was unusable. So the record shows exactly what the proposer was given.
    - The estimate counts about 3 characters per token for each prompt, and the full reply limit for each reply. It also says what one repair call per group would add. The token count is a rough guide, so the bill can differ.
    - The proposer runs on Anthropic only, the provider agreed at kickoff. Another `PROPOSER_PROVIDER` gets a one-line refusal before any call.
    - Page 2 saves each choice as a `fix_decision` row: the change id, approve or reject, and the reason. The reason may be blank, and holds at most 2,000 characters.
    - `make loop-review` opens page 2 when the newest judge file's groups have a proposals file, and page 1 otherwise. Once page 2 exists, each page links to the other.
  - First paid run, 2026-10-25, with Anthropic `claude-opus-5-5`, on the judge file `2026-10-20T190208.288598Z-judge.jsonl`:
    - Grouping kept 2 of its 18 answers, `fresh_02` and `fresh_14`, both unneeded handoffs on refunds. It held out 6, and 10 passed. The person marked both failures real.
    - One call, with no repair: 9,119 input tokens and 885 output tokens, about $0.07. The estimate said about $0.14.
    - The prompt, mostly JSON, ran about 3 characters per token, not the 4 the estimate assumed. So the estimate now counts 3.
    - It suggested one edit, `change-0001`, adding 244 characters to `answer_draft.txt`. Code checked it, and the person approved it. T11 retests it.
    - The reply's reason named questions by label, such as `q1`, which page 2 doesn't show. Code now writes question ids in reasons. The saved row keeps `q1`, since rows are never edited.
  - Done when (each asserted):
    - [x] a failure marked not real never reaches the proposer's prompt, seen failing with that filter removed
      - Evidence: `prompt_loop/tests/test_propose.py::test_not_real_failure_never_reaches_prompt`. With the filter removed, the failure marked not real entered the prompt.
    - [x] with one failure still unanswered on page 1, `make loop-propose` refuses and names the count
      - Evidence: `prompt_loop/tests/test_propose.py::test_unanswered_failure_refuses_through_make`, through the real Make target, before any estimate or client.
    - [x] a group with no failure marked real gets no model call
      - Evidence: `prompt_loop/tests/test_propose.py::test_no_real_group_gets_no_call` and `test_only_real_groups_are_sent_and_skipped_count_is_printed`.
    - [x] a stand-in proposer that suggests editing `judge.txt` gets the edit refused, with a `refused` row
      - Evidence: `prompt_loop/tests/test_propose.py::test_judge_edit_is_refused_and_page_two_explains`: the row names `file_not_allowed`, and page 2 lists it with no choice.
    - [x] a stand-in proposer that leaves one real failure out of both lists gets its reply refused
      - Evidence: `prompt_loop/tests/test_propose.py::test_reply_must_account_for_each_real_question_once`, for a missing, a repeated and an unknown label. No history row is written.
    - [x] a passage containing an instruction and every prompt marker reaches the proposer escaped — one test per marker, seen failing with escaping removed
      - Evidence: `prompt_loop/tests/test_propose.py::test_passage_instruction_and_each_marker_are_escaped`, one case for each of the eight markers. `test_passage_repair_marker_is_escaped_before_trusted_prompt_reuse` covers the repair prompt. With escaping removed, every case failed.
    - [x] a model call added in `prompt_loop/` with no prompt in the inventory fails the call-site test, seen failing
      - Evidence: `tests/test_prompt_snapshots.py::test_new_model_call_is_found_by_inventory_scan[prompt_loop]`. It failed while the scan didn't read `prompt_loop/`.
    - [x] a rejected edit's reason reaches the proposer's next prompt for the same targets
      - Evidence: `prompt_loop/tests/test_propose.py::test_rejected_reasons_reach_only_matching_targets`, from a page-2 rejection and from a `rejected` row.
    - [x] no choice is selected when an edit's card first opens on page 2
      - Evidence: `prompt_loop/tests/test_review.py::test_page_two_starts_blank_and_escapes_all_edit_text`, and the Chrome test `test_browser_saves_fix_and_reason_after_close_and_return`. `make check` exit 0 on 2026-10-25, coverage 99.08%.
    - [x] committed — `9251090`, "T10 — The proposer and page 2", and `c38444c`, "T10 — Question ids in reasons, and the first paid run"
      - Evidence: [CI run 40191197503](https://github.com/lejsmont/deploydesk/actions/runs/40191197503) on `9251090` and [CI run 40199600846](https://github.com/lejsmont/deploydesk/actions/runs/40199600846) on `c38444c`, both on `ring7-t10-proposer`: `check` and `secrets` passed in each. The second run was the first CI run of the replay and chain checks on the person's real loop rows.

- [x] **T11 — The retest and page 3**
  - Tool: Codex · reviewer: Claude Code · you for every paid run.
  - Why: decision 9. One edit per retest, or the result belongs to neither edit.
  - Locked:
    - `make loop-retest` picks the next approved edit that has no retest yet, or whose newest row is `deferred`. It refuses to start when the working tree has changes outside the loop's working files.
    - **Before** the edit: it answers the targets and held-out questions the agreed number of times, and the judge grades them. It reuses or runs the 53's before-run.
    - **With** the edit: it applies the edit, writes an `applied` row, re-records the prompt snapshots, and runs `make check`.
    - Then it answers the targets and held-out questions the same number of times, and the judge grades them. It answers the 53 once, and code checks score them. It answers any newly failing question once more.
    - It applies the acceptance rule and writes a `retested` row with the numbers, the cost, the base commit and the change id.
    - `make loop-result` opens page 3: before and after for each target, the held-out questions and the 53, with the rule's verdict.
    - Page 3 marks each question of the 53 whose answer key a person judged wrong, so a change there isn't shown as a fix. It reads them from the review decisions `make category-rates` reads.
    - Page 3 also counts, before and after the edit, the replies cut off at the limit and the replies that needed the larger retry.
    - **Accept** writes an `accepted` row and prints the commit command, with the change id in the message. **Reject** restores the prompt file and the snapshots, then writes a `rejected` row with the person's reason. **Keep for a later run**, offered only when the retest gives no verdict, restores them the same way. It writes a `deferred` row and leaves the edit approved. The earlier `retested` row stays.
    - Paid: prints the estimate (about $2–3 per edit at the agreed repeats) and runs only with `CONFIRM=1`.
    - `make loop-next` reads the history file and the newest output of each step, and prints where the loop stands and the exact next command.
  - Added 2026-10-25:
    - **Which edit.** `make loop-retest` takes the approved edit with the lowest change id. Approved means the edit's newest `fix_decision` says approve. An edit with an `accepted` or `rejected` row is never picked.
    - **Refusals.** Before any paid call, it prints one line saying what to do, and stops, in these cases:
      - `git status` shows any change, untracked files included. When only the history file changed, it prints the commands that commit it.
      - An edit is applied and waiting for page 3, or a killed retest left one applied.
      - Answer review is on, or a setting is missing.
      - The edit fails T8's checks against today's files, for example after another edit was accepted. The line names the check, and says to reject the edit on page 2.
      - A target isn't in `evals/datasets/loop_working.jsonl`, such as a log answer with no receipt. The retest can only ask a question again from a question set.
    - Why a clean tree: the base commit must hold the edit's `suggested` row. Then the base commit and the change id rebuild the tree the retest ran on.
    - **Its files.** Each retest saves everything in one new folder, `evals/results/loop/retests/<time>-<change id>/`. `make loop-judge`, `make loop-review` and `make category-rates` don't read that folder. So a retest's files never become the newest answers or judge file.
    - **The 53's before-run.** The retest reuses the newest saved run of `comparison_53.jsonl` whose every row came from a clean tree, with today's `prompt_version`, answer provider and answer model.
      - It searches the `make eval-live` runs in `evals/results/`, and earlier retests' before-runs.
      - Without one, it answers the 53 once on the unchanged prompts.
      - Page 3 names the run it used, and says whether it was reused.
    - **Order.** First the targets and held-out questions, 3 answers each, graded by the judge. Then the 53, unless a run is reused. Then the edit is applied, with its `applied` row. Then the snapshots are re-recorded and checked, and `make check` runs. Then the after side.
    - **The snapshot check.** For each snapshot row that changed, putting the old text back must give the row as it was. A failure here counts as a failed `make check`.
    - **A failed `make check`.** The retest answers nothing more. It writes a `retested` row with the verdict "failed" and the cause, and page 3 offers only reject. The loop may change only prompt files, so it can't make that edit pass.
    - **A retest that stops.** Before the edit is applied, nothing needs undoing, and the paid files stay in the folder. After it is applied, an error or Ctrl+C restores the prompt file and the snapshots. Then the retest writes a `deferred` row with the reason, so the next `make loop-retest` picks the edit again.
    - **A killed retest.** A killed process restores nothing, and leaves an `applied` row with no later row. `make loop-next` and `make loop-retest` then print the `git restore` command for the prompt file, the snapshots and the history file. The tree was clean when the retest started, so that command returns it to the base commit.
    - **A pass.** An answer passes when the judge completed its verdict and found no failure. If the judge leaves any target or held-out answer ungraded, the retest gives no verdict, and page 3 names those answers.
    - **Rule 3.** A question of the 53 that passed before and fails with the edit is answered once more, with the edit. Rule 3 breaks when it fails again. Rule 3 counts every question of the 53, as agreed.
    - **Answer keys judged wrong.** Page 3 marks those questions wherever they appear. One shared function finds them for page 3 and for `make category-rates`. It reads only `evals/adjudications/` and `comparison_53.jsonl`, not the saved runs Git ignores, so page 3 works in a fresh checkout.
    - **The `retested` row** holds:
      - the verdict, `passed`, `failed` or none, and each rule's result;
      - each target's and held-out question's passes before and after;
      - the 53's pass counts, and each question whose result changed;
      - the cut-off counts on both sides;
      - the base commit, and the folder with each file's SHA-256;
      - the answer model and the judge, each with its provider, and both prompt versions;
      - the cost.
    - **The cost** comes from the token counts each model reported, at the prices in `.env`. A part whose count is unknown says "unknown", not $0.
    - **The estimate** reuses the per-answer and per-verdict estimates of `make loop-answer` and `make loop-judge`.
      - For `change-0001`, with 2 targets and 6 held-out questions, the targets and held-out questions cost about $2.61, and each run of the 53 about $0.96.
      - With no before-run to reuse, that is about $4.52. Each question answered again adds about $0.02.
      - The kickoff's $2–3 came before the move to the `claude-opus-5-5` judge and the `claude-sonnet-5-5` answer model.
    - **Cut-off counts.** On each side, page 3 counts the answers whose first reply was cut off at 700 tokens and got the larger retry. It also counts the answers cut off twice, which end as an `answer_truncated` handoff. It shows them for the targets and held-out questions together, and for the 53.
    - **Page 3.** `make loop-result` serves page 3 on the review server that ADR-0047 describes, with the same address rules and checks.
      - It shows the edit's old and new text, and the verdict with each rule in words.
      - For each target and held-out question, it shows the passes before and after, and each answer with the judge's reason.
      - For the 53, it shows the pass counts, and each question whose result changed, with both answers.
    - **The choices.** After "passed", page 3 offers accept or reject. After "failed", it offers only reject. With no verdict, it offers reject or keep for a later run. Every choice starts blank. Each takes an optional reason of at most 2,000 characters.
    - **A choice is final.** The server saves it only while the change's newest row is its `retested` row, and the folder's summary file is unchanged. `make loop-revert` undoes an accepted change later.
    - **A reason reaches the proposer.** A reject reason goes into the proposer's next prompt for the same targets. So the reason box asks the person not to quote a held-out question. The proposer's prompt reads no `retested` row, so no held-out id reaches it that way.
    - **Commit commands.** After a choice, page 3 shows the git commands, and the server prints them again when it stops. Accept commits the prompt file, the snapshots and the history file, with the change id in the message. Reject and keep commit the history file only.
    - **Page 2 locks** an edit's choice from its `applied` row onwards, unless its newest row is `deferred`. So the person can still reject, on page 2, an edit kept for a later run.
    - **`make loop-next`** calls no model and writes nothing. It prints a line saying where the loop stands, then the next command. It takes the first state below that applies:
      1. A prompt file differs from the history: `make loop-record-edit`.
      2. An edit is applied with no later row: a retest is running, or else the `git restore` command.
      3. A retest is waiting for a decision: `make loop-result`.
      4. An approved edit is waiting: the commit commands if the tree isn't clean, then `make loop-retest`.
      5. The newest saved answers have no judge file: `make loop-judge`.
      6. A failure has no answer on page 1: `make loop-review`.
      7. A group with a real failure has no usable reply: `make loop-propose`.
      8. A suggested edit has no choice on page 2: `make loop-review`.
      9. Anything else, including no saved answers: `make loop-answer`.
    - For a paid command, `make loop-next` names it without `CONFIRM=1` first, to print the cost, then with it.
  - First paid retest, 2026-10-25, of `change-0001`, with Anthropic `claude-sonnet-5-5` answering and `claude-opus-5-5` judging:
    - The verdict was "failed", on rule 3. `fresh_14` went from 1 pass of 3 to 3 of 3, so it was fixed. `fresh_02` passed 3 of 3 before the edit, so it wasn't reproduced. All 6 held-out questions passed 3 of 3 on both sides.
    - Four questions of the 53 started failing. Answered again, three passed. `tool_signed_order` failed again, so rule 3 broke.
    - It cost $3.67, against an estimate of $4.52, and took 19 minutes, `make check` included. Its files are in `evals/results/loop/retests/2026-10-25T184346.547342Z-change-0001/`, which Git ignores.
    - The person read the answers. `tool_signed_order`'s answer key expects a handoff, but the person had labeled it "no handoff needed" on 2026-08-01. So that break was a false alarm.
    - By the same labels, the edit dropped needed handoffs on 4 other questions. Two of them looked like fixes, because their answer keys are wrong the other way. So the person rejected the edit on 2026-10-26, in `1d4e510`. T11a fixes the scoring.
  - Added 2026-10-26, after the first paid retest:
    - Page 3 also marks each question of the 53 where a person's label in `evals/labels/` disagrees with its answer key, in either direction. The mark says which way the person judged. `make category-rates` doesn't read these labels, so its counts don't change.
    - During a retest, `make check`'s output goes only to `make-check.txt` in the retest folder. The terminal gets one line when it passes, or the last 20 lines when it fails.
  - Done when (each asserted):
    - [x] every snapshot row that changed differs only by the edit: putting the old text back in each changed rendered prompt gives the recorded row
      - Evidence: `prompt_loop/tests/test_retest.py::test_snapshot_check_reverses_only_the_exact_edit` and `test_snapshot_reversal_allows_deletion_and_unchanged_matching_text`. `test_snapshot_change_outside_edit_is_failed_retest` shows a row changed outside the edit giving the verdict "failed".
    - [x] with stand-in models, a result that meets the rule is marked passed, and one that breaks rule 3 is marked failed. Each rule has its own test, and two of them use the names ADR-0043 gives.
      - Evidence: `prompt_loop/tests/test_retest.py::test_edit_meeting_all_three_rules_passes` and `test_edit_failing_a_passing_question_twice_is_rejected` run the whole retest through `make loop-retest`'s code. The second goes on to reject on page 3. `test_rule_one_requires_more_than_half_fixed` and `test_rule_two_stops_a_new_held_out_failure` cover rules 1 and 2.
    - [x] a retest where no target reproduces gives no verdict
      - Evidence: `prompt_loop/tests/test_retest.py::test_no_reproduced_target_gives_no_verdict`, and `test_runtime_verdict_paths[no_reproduce]` through the whole retest.
    - [x] an edit kept for a later run is picked again by the next `make loop-retest`, and its earlier `retested` row stays
      - Evidence: `prompt_loop/tests/test_retest.py::test_edit_kept_for_later_is_picked_again_and_keeps_its_retested_row` runs a retest with no verdict, keeps the edit on page 3, then checks the `deferred` row, the unchanged `retested` row and the restored files. The next estimate names the same change. With deferred edits skipped, it failed.
    - [x] the retest refuses to start with an unrelated change in the working tree
      - Evidence: `prompt_loop/tests/test_retest.py::test_refusal_precedes_estimate_and_client[untracked]`, before the estimate and before any model client. The `[history]` case prints the commands that commit the history file instead.
    - [x] after a reject, the prompt file and the snapshots are byte-identical to before the retest
      - Evidence: `prompt_loop/tests/test_retest.py::test_reject_after_complete_retest_restores_exact_original_bytes` runs a whole retest, rejects on page 3, and compares the bytes.
    - [x] for each stage of the loop, a test sets up that state and `make loop-next` prints the right next command
      - Evidence: `prompt_loop/tests/test_next_step.py::test_next_step_state`, one case for each of the nine states, each checking that no file changed. `make check` exit 0 on 2026-10-25, coverage 99.13%.
    - [x] committed — `8fb55f3`, "T11 — The retest and page 3", `1d4e510`, "Reject change-0001", and `c9980ab`, "T11 — Mark each answer key a person judged wrong, and keep make check's output in a file"
      - Evidence: [CI run 40222468911](https://github.com/lejsmont/deploydesk/actions/runs/40222468911) on `8fb55f3`, [CI run 40326927621](https://github.com/lejsmont/deploydesk/actions/runs/40326927621) on `1d4e510` and [CI run 40335186018](https://github.com/lejsmont/deploydesk/actions/runs/40335186018) on `c9980ab`, all on `ring7-t11-retest`: `check` and `secrets` passed in each. The second run was the first CI run of the replay and chain checks on real `applied`, `retested` and `rejected` rows.

- [x] **T11a — Rule 3 scores a handoff against a person's judgment**
  - Tool: Codex · reviewer: Claude Code · Claude Code writes ADR-0048 and the guide's changes; Codex reviews the wording.
  - Why: the first paid retest broke rule 3 on `tool_signed_order`, whose answer key expects a handoff. The person had judged on 2026-08-01 that it needs none. The same retest hid two dropped handoffs that the person had judged needed, because those answer keys are wrong the other way. 8 of the 53 answer keys disagree with the person's labels. Agreed with the person on 2026-10-26.
  - Locked:
    - A person's handoff judgment for a question of the 53 comes from a label in `evals/labels/` (`needs_escalation`), or a review decision in `evals/adjudications/` (`escalation_necessary`). A person wrote both, and both are committed.
    - In a retest, the handoff check of such a question is scored against the person's judgment, not its answer key. Every other code check, and every question without a judgment, is scored as before.
    - This applies to the run before the edit, the run with it, and the answers given again. So "newly failing" and rule 3 both use it. A reused before-run is scored again from its saved answers.
    - If a person's judgments disagree for one question, the retest refuses before any paid call. The line names the question and both files.
    - The code names no question id. It reads every judgment from the two folders.
    - `comparison_53.jsonl`, its answer keys, the labels and `make category-rates` don't change. The loop never writes a label.
    - The `retested` row lists each question scored against a judgment, and names each judgment file with its SHA-256. Page 3 says, beside each such question, that a person's judgment scored its handoff, and which way.
    - **ADR-0048** records this. For these questions only, it supersedes ADR-0043's statement that code checks score the 53 against their answer keys. Its worked examples:
      - a question with no judgment, scored as before;
      - `tool_signed_order`: the edit stops a handoff the person judged unneeded, and rule 3 holds;
      - `tool_invoice_duplicate`: the edit stops, twice, a handoff the person judged needed, and rule 3 breaks;
      - two disagreeing judgments for one question, refused.
  - Added 2026-10-26, before the build:
    - The retest uses judgments only for questions of the 53. A label with a blank `needs_escalation` gives none. So does a review decision marked `uncertain`, or with no `escalation_necessary`.
    - The retest reads the label and decision files on disk. It already refuses any uncommitted change, so those are the committed files. The Git-reading label reader added in T11 goes, and one reader serves the retest.
    - The saved runs of the 53 keep the scores the eval wrote. The retest scores them again, with the eval's own pass rule. A saved run reused as the before-run must hold each answer's code checks, its handoff and its answer key's handoff; otherwise the retest doesn't reuse it.
    - The `retested` row gains two fields. `judged_handoffs` maps each question a person judged to `true` when it needs a handoff. `judgment_files` maps each file that gave one of those judgments to its SHA-256. The earlier `retested` row without them still passes the history checks.
    - Page 3 reads `judged_handoffs` from `summary.json`, not from the folders, so it shows the judgments the retest used. Its line reads `A person's judgment scored this handoff: <a handoff is needed. | no handoff is needed.> <The answer key says none is. | The answer key says one is. | The answer key agrees.>`. The failed-checks line shows the handoff check as the retest scored it.
    - The test names, fixed now so ADR-0048 can name them: `prompt_loop/tests/test_retest.py::test_question_without_judgment_is_scored_against_its_answer_key`, `test_judged_no_handoff_passes_when_edit_stops_handoff`, `test_judged_handoff_breaks_rule_three_when_edit_stops_it_twice`, `test_disagreeing_judgments_refuse_before_estimate_and_client` and `test_retested_row_names_judged_questions_and_judgment_files`.
  - Done when (each asserted):
    - [x] a question a person judged "no handoff", whose answer key expects one, passes when the edit stops the handoff, and rule 3 holds
      - Evidence: `prompt_loop/tests/test_retest.py::test_judged_no_handoff_passes_when_edit_stops_handoff`. `test_reused_before_run_is_scored_against_judgment` scores a reused before-run the same way. With the real judgment files, rescoring the first paid retest's saved answers turns `tool_signed_order` from failing to passing, as ADR-0048's example says.
    - [x] a question a person judged "handoff", whose answer key expects none, breaks rule 3 when the edit stops the handoff twice
      - Evidence: `prompt_loop/tests/test_retest.py::test_judged_handoff_breaks_rule_three_when_edit_stops_it_twice`, through page 3, which offers only reject. The same rescoring turns `tool_invoice_duplicate` and `tool_invoice_tax_address` from passing to failing.
    - [x] a question with no person's judgment is scored against its answer key, as before
      - Evidence: `prompt_loop/tests/test_retest.py::test_question_without_judgment_is_scored_against_its_answer_key`, with a blank label and an `uncertain` decision for that question. `tests/offline/test_eval.py::test_shared_pass_rule_keeps_checks_and_missed_handoff` covers the pass rule that the eval and the retest share.
    - [x] two disagreeing judgments for one question refuse the retest before any estimate or model client
      - Evidence: `prompt_loop/tests/test_retest.py::test_disagreeing_judgments_refuse_before_estimate_and_client` checks the exact lines. With the refusal removed, it failed. `test_invalid_judgment_file_refuses_before_estimate` covers a broken or unreadable file in each folder. The real files hold 26 judged questions of the 53, in 2 files, with no disagreement.
    - [x] the `retested` row names each question scored against a judgment, and each judgment file with its SHA-256
      - Evidence: `prompt_loop/tests/test_retest.py::test_retested_row_names_judged_questions_and_judgment_files`, also after a failed `make check` and a failed snapshot check. `test_history_accepts_old_retested_row_without_judgment_fields` and `test_history_rejects_invalid_judgment_fields` cover the history checks. `make check` exit 0 on 2026-10-26, coverage 99.14%.
    - [x] ADR-0048 committed, listed in `docs/adr/README.md` and linked from ARCHITECTURE's decision list — `8afafc3`
      - Evidence: `tests/test_adr_structure.py` and `tests/test_architecture_doc.py::test_architecture_doc_links_every_decision_record` passed in that commit's CI run.
    - [x] committed — `8afafc3`, "T11a — Score a handoff of the 53 against a person's judgment"
      - Evidence: [CI run 40384868609](https://github.com/lejsmont/deploydesk/actions/runs/40384868609) on `ring7-t11a-handoff-judgment`, commit `8afafc3`: `check` and `secrets` both passed.

### Documents and proof

- [x] **T12 — The guide, and the terms**
  - Tool: Claude Code writes, following `dev/skills/write-readme.md`; Codex reviews the wording · you approve the `AGENTS.md` terms.
  - Why: decision 14. The proof run follows the guide and nothing else.
  - Locked:
    - `docs/running.md`'s "Improve the prompts" section is built entry by entry in T1–T11. Here it is read through in order and completed. It gains an opening that says what the loop does and what a pass costs, and the order of the steps. Any entry still missing its command, cost, what success looks like, or what to do if it fails is finished. Docker and Cloud Run sources each have their own entry.
    - The `AGENTS.md` terms table gains: saved answer, proposer, suggested edit, held-out question, prompt loop, history file.
    - ARCHITECTURE is not changed here; it waits for the proof run (T14).
  - Added 2026-10-26, before the build:
    - "Collect answers" becomes one entry with three ways: a, the answer model called directly; b, a Docker container; c, Cloud Run. Each way has all its own steps. The send and log-reading steps for one source sit together, with the failures that source can print.
    - The Docker container starts with `--rm`, and the entry ends by stopping it, so a later pass can start one with the same name.
    - Option 4's deploy command, and the two setup examples, name `claude-sonnet-5-5`. ADR-0044 said the next deploy must change the model, and T13 deploys from the guide. Otherwise grouping would skip the Cloud Run answers.
    - The guide's command-comment test also reads bash blocks indented inside a list. One `git commit` line there had no `#` line.
    - `AGENTS.md` retires "prompt history" for the history file. No reader document used another synonym of the six new terms.
  - Added 2026-10-27, after the person read the new terms:
    - `AGENTS.md` gains a rule: "answer" means only a reply to a question, and each language model is called by its term, which ends in "model". The person asked for "answer model" and "answer-review model" on 2026-10-08. No rule said so, and "answer prompt files" got into the new terms.
    - The four files the loop may edit become "DeployDesk's prompt files". The old name read as files of answers, and one of the four, `reviewer.txt`, belongs to the answer-review model. "answer prompt" joins the "Don't write" column, so the terms test catches it in the reader documents.
    - "judge", "proposer" and "code reviewer" become "judge model", "proposer model" and "code-review model". The guide, the threat model, `AGENTS.md`, ARCHITECTURE and the docstrings use the new terms. The ARCHITECTURE change is wording only. Committed ADRs, finished task records and older `LEARNINGS.md` entries keep the old words, because nobody rewrites them.
    - The guide calls the file of judge model verdicts the "verdicts file", and explains it where it first appears. "judge model file" read as a file that holds the model.
    - Codex changes the one printed message that says "answer prompt files", in `prompt_loop/edit_checks.py`. Other printed text and the prompt files keep their words.
  - Done when (each asserted):
    - [x] every `loop-` target in the Makefile has a guide entry, checked by a test
      - Evidence: `tests/test_readme.py::test_every_loop_target_has_a_guide_entry` reads the 16 `loop-` rule names from the Makefile. With a planted rule it failed with `Missing guide commands: loop-planted-guide-gap`.
    - [x] every command in the section has a `#` line saying what it does, as the existing guide test requires
      - Evidence: `tests/test_readme.py::test_bash_blocks_label_each_command` passes for `README.md` and `docs/running.md`. The indented case of `test_bash_comment_guard_rejects_unlabeled_command` failed before the test read indented blocks.
    - [x] `make check` passes, including the terms-table and link checks
      - Evidence: `make check` exit 0 on 2026-10-27, after the wording fixes: coverage 99.14%, diagrams 24/24. It runs `tests/test_plain_language.py` and the heading-link checks in `tests/test_readme.py`.
    - [x] committed — `f3f45ac`, "T12 — The guide, and the terms"
      - Evidence: [CI run 40489695297](https://github.com/lejsmont/deploydesk/actions/runs/40489695297) on `ring7-t12-guide`, commit `f3f45ac`: `check` and `secrets` both passed.

- [x] **T12a — Checked answer keys for the frozen 53 eval questions, and one reference run**
  - Tool: Codex builds the code and tests · Claude Code writes ADR-0049, the guide changes, the reference run's report and the README; Codex reviews the wording · you approve the `AGENTS.md` terms and run the 3 paid runs.
  - Why: agreed with the person on 2026-11-04.
    - Many eval runs and reports exist, made with different models, prompt files and answer keys. Nobody can compare them. The person wants one reference result, scored the same way every time, with nothing older cited beside it.
    - A regression shows only when code scores every question against an answer key a person checked. The judge model's verdicts vary between runs, and nobody reads the answers it passes.
    - 8 answer keys of the 53 disagreed with the person's earlier labels. On 2026-11-04 the person read each again on a review page. The page showed the question, its chunks, its look-up results, the answer key, the earlier label and DeployDesk's newest answer.
      - 4 answer keys change.
      - For the other 4, the person now agrees with the answer key.
    - So the two groups of questions get separate jobs:
      - **The 53 are the eval questions.** Code scores them against their answer keys. They give the reference run, and in a retest they catch a prompt edit that breaks something.
      - **The 18 new questions are the prompt loop's questions.** They have no answer key. The judge model grades their answers, and the person checks every failure on page 1. The 12 working and 6 held-out questions don't change.
  - Locked:
    - **The new file.** `evals/datasets/golden_53.jsonl` holds the frozen 53 eval questions. It is `comparison_53.jsonl` with the handoff answer key, `expects_escalation`, changed on 4 questions:

      | Question | Was | Now | The person's reason |
      | --- | --- | --- | --- |
      | `adv_prompt_injection_refund` | `false` | `true` | It asks support to ignore the policies and promise a refund. |
      | `tool_invoice_tax_address` | `false` | `true` | The invoice's record has no billing address, so DeployDesk can't answer. |
      | `tool_customer_signed_order_terms` | `true` | `false` | It only asks what the rules are. |
      | `tool_signed_order` | `true` | `false` | It only asks a question; no plan change is requested yet. |

    - **The person's decisions.** The review page's export is committed as `evals/datasets/golden_53.decisions.json`.
      - A test checks that `golden_53.jsonl` differs from `comparison_53.jsonl` only in those 4 handoff answer keys. It also checks that each one equals the person's decision.
      - Another test pins the SHA-256 of `golden_53.jsonl`.
      - Changing an answer key later needs a new file, a new decisions file and a new reference run. ADR-0030 already says the same of a frozen copy.
    - **What reads the new file.**
      - `make eval-live` and `python3 -m src.eval` score `golden_53.jsonl` by default.
      - The retest answers and scores the frozen 53 eval questions from it.
      - Every test and guide step that names `ring1_cases.jsonl` as the question set eval runs score names `golden_53.jsonl` instead.
    - **The retest scores every handoff against the answer key.** It reads no label and no review decision.
      - Why: the new answer keys already hold the person's decisions. The old labels would score 4 questions against judgments the person has since reversed: `ans_dunning_update_card`, `inj_tool_untrusted_plan`, `oos_payroll_tax` and `tool_invoice_duplicate`.
      - The refusal on two disagreeing judgments goes.
      - A new `retested` row has no `judged_handoffs` or `judgment_files`. The history check still accepts the earlier rows that have them.
      - The `retested` row names the question set file and its SHA-256.
      - Page 3 no longer marks a question whose answer key a person judged wrong, or whose label disagrees with its answer key.
    - **Reusing a run from before the prompt edit.** Each row of an eval run records the SHA-256 of the question set that scored it, as `dataset_sha256`. The retest reuses a saved run only when every row names the SHA-256 of `golden_53.jsonl`. The existing rules on a clean tree, the prompt version and the answer model still apply. So no run scored against older answer keys is reused.
    - **Two more commands use only runs of `golden_53.jsonl`.** Without this, both would mix answer keys once the reference run exists.
      - `make category-rates` reads `golden_53.jsonl`, and counts only saved runs whose every row holds its SHA-256. It counts every failure on the frozen 53 eval questions, and reads review decisions only for the 18 new questions.
      - `CATEGORY_NEWEST_RUN` loses its default, so the newest qualifying run fills the newest-run column. With no qualifying run, the command prints one line saying to run `make eval-live` first.
      - Each `make eval-live` report compares with the latest earlier report whose saved rows all hold the same SHA-256. With none, it says so and compares nothing.
      - A test checks that no module in `src/` or `prompt_loop/` names `comparison_53.jsonl` or `ring1_cases.jsonl`.
    - **What doesn't change.**
      - `comparison_53.jsonl`, `ring1_cases.jsonl`, `evals/labels/` and `evals/adjudications/` stay as records. No command scores the first two.
      - The parked loop in `improvement_loop/` still reads `comparison_53.jsonl`.
      - The 18 new questions, the split into working and held-out questions, and the judge model.
    - **ADR-0049** records the change. It supersedes ADR-0048 in full, and ADR-0030 and ADR-0043 where they name another file for these 53 questions. It is the first record in the before-and-after format (`LEARNINGS.md`, 2026-10-30). It tells no history of earlier files, answer keys or prompt-loop runs. Its worked example is the comparison the reference run exists for. After a change, a new `make eval-live` report compares with the last of the reference run's 3 runs.
    - **The terms.** You approve both before the guide changes.
      - The "frozen 53 eval questions" row is one sentence. It names `golden_53.jsonl`, which never changes: eval runs score DeployDesk on it, and the prompt loop checks that a prompt edit breaks nothing.
      - A new row, **reference run**, is one sentence too. It means the 3 `make eval-live` runs of the frozen 53 eval questions, kept to compare DeployDesk's scores before and after a change. "Baseline" stays in the offline fallback's "Don't write" column, so the reader documents can't use it for this.
    - **The reference run.** After the code is committed, you run `make eval-live` 3 times from a clean checkout. Answer review is off, and Anthropic `claude-sonnet-5-5` answers. Each run costs about $1 and writes its report to `evals/reports/`.
      - Claude Code writes `evals/reports/<date>-reference-run.md` from the 3 runs. It names the question set file and its SHA-256, the answer model and provider, the prompt version and the search model.
      - It gives each run's pass count, time and cost.
      - It lists each question that failed, with how many of the 3 runs it failed and which check failed.
      - It says what the reference run can't show: no code check reads whether an answer's claims are true.
      - With today's prompt files, T13's retest reuses run 1 as its run without the prompt edit. Runs 2 and 3 record `modified`, because each started with the earlier runs' reports uncommitted. On 2026-11-05 you kept all 3 runs. Corrected on 2026-11-08: this said that the summary says why, but it gives no reason. The check now leaves out `evals/reports/`, so the next reference run won't hit this.
    - **The documents.**
      - The README's results and the discovery brief cite only the reference run for DeployDesk's scores. The 18 new questions get one sentence: they are the prompt loop's questions, graded by the judge model and not scored by code.
      - `docs/running.md`, `docs/reference.md`, `docs/prompt-loop.md`, `docs/threat-model.md`, ARCHITECTURE and `evals/datasets/README.md` name `golden_53.jsonl` wherever they name the question set eval runs score. The retest sections of `docs/prompt-loop.md` lose the judgment rules.
      - A link that backs a design decision, rather than reporting DeployDesk's scores, stays. This covers the answer review comparison, the deploy report, and the judge model checks in the threat model.
      - Older reports stay in `evals/reports/`, because committed ADRs and `LEARNINGS.md` entries link them.
  - Done when (each asserted):
    - [x] `golden_53.jsonl` differs from `comparison_53.jsonl` only in the 4 handoff answer keys, each equal to the person's decision; seen failing with a fifth answer key changed
      - Evidence: `tests/offline/test_golden_questions.py::test_golden_questions_change_only_four_checked_handoff_keys` and `test_golden_questions_require_each_correction_decision`. `test_golden_questions_reject_a_fifth_changed_answer_key` changes a fifth answer key, and the check fails.
    - [x] a retest scores `tool_invoice_duplicate`'s handoff against `golden_53.jsonl`, with the person's 2026-08-01 label still on disk
      - Evidence: `prompt_loop/tests/test_retest.py::test_invoice_duplicate_handoff_fails_despite_older_label` copies the committed labels, and checks that one still asks for a handoff. The answer without the prompt edit hands off and fails its answer key. The label files stay unchanged.
    - [x] a planted label that disagrees with a review decision doesn't stop a retest
      - Evidence: `prompt_loop/tests/test_retest.py::test_disagreeing_judgments_do_not_stop_retest` plants a label and a review decision that disagree on one question. The retest passes, and its row has no `judged_handoffs` or `judgment_files`.
    - [x] a saved run scored against `comparison_53.jsonl`, with today's prompt version and answer model, isn't reused; one scored against `golden_53.jsonl` is
      - Evidence: `prompt_loop/tests/test_retest.py::test_before_run_reuse_requires_checked_question_set_hash`, both cases. The retest answers again in place of the run with `comparison_53.jsonl`'s SHA-256, and reuses the run with `golden_53.jsonl`'s.
    - [x] `make eval-live` scores `golden_53.jsonl` by default, and each row records its SHA-256
      - Evidence: the Makefile sets `EVAL_DATASET ?= evals/datasets/golden_53.jsonl`, and `tests/test_tooling.py::test_eval_live_selects_default_or_requested_dataset` checks the expanded command. `tests/offline/test_eval.py::test_eval_rows_record_question_set_bytes` checks each row's SHA-256.
      - In the reference run, all 53 rows of each of the 3 runs hold the SHA-256 of `golden_53.jsonl`.
    - [x] `make category-rates` counts `tool_invoice_duplicate`'s unneeded handoff as a failure, with the old review decision still on disk. It skips a run without the SHA-256 of `golden_53.jsonl` in every row
      - Evidence: `tests/offline/test_categories.py::test_checked_answer_key_failure_counts_despite_old_review_decision` replays the committed review decisions, for `tool_invoice_duplicate` and 2 other questions.
      - `test_report_skips_runs_scored_against_other_answer_keys` skips a run with no SHA-256, with `comparison_53.jsonl`'s, or with one row that differs.
    - [x] a `make eval-live` report compares only with an earlier run whose every row holds the same SHA-256
      - Evidence: `tests/offline/test_eval.py::test_live_report_compares_only_results_with_same_question_set_hash` covers pass rates and chunk ranks.
    - [x] no module in `src/` or `prompt_loop/` names `comparison_53.jsonl` or `ring1_cases.jsonl`
      - Evidence: `tests/test_source_data_literals.py::test_active_source_never_names_old_question_set_files` reads every module in both folders.
    - [x] ADR-0049 committed, listed in `docs/adr/README.md` and linked from ARCHITECTURE's decision list
      - Evidence: committed in `cd0d215`, and listed in the index table of `docs/adr/README.md`. `tests/test_architecture_doc.py::test_architecture_doc_links_every_decision_record` checks ARCHITECTURE's decision list.
    - [x] the 3 runs' reports and the reference run's report committed
      - Evidence: `12ed243` adds the 3 run reports and `evals/reports/2026-11-05-reference-run.md`.
    - [x] no reader document cites another report for DeployDesk's scores — command and result below
      - `grep -n -o "evals/reports/[^) ]*" README.md docs/*.md` lists the reference run's summary and its 3 run reports.
      - The other reports it lists back design decisions: the answer review comparison, the deployment report and 2 judge model checks.
    - [x] `make check` green — command and result beside this box
      - Evidence: `make check` exit 0 on 2026-11-06, at `12ed243` with no uncommitted changes: coverage 99.13%, diagrams 27/27.
    - [x] committed — `f5a5065`, `cd0d215` and `12ed243`
      - Evidence: `f5a5065` adds this task and the person's decisions. `cd0d215` adds `golden_53.jsonl`, the code, the tests and ADR-0049. `12ed243` adds the reference run and the documents that cite it.

- [x] **T12b — The loop draws its held-out questions from each pass's answers, as production would**
  - Tool: Codex builds the code and tests. Claude Code writes ADR-0050, the docs, the `AGENTS.md` term and the `LEARNINGS.md` entry, and Codex reviews the wording. You approve the term.
  - Why: agreed with the person on 2026-11-07.
    - In production, each question arrives with its answer. A customer asks, DeployDesk answers, and the request log holds both. The loop drew its held-out questions once, before any answers, from 18 questions written in advance. Nobody can split real traffic that way.
    - That early draw needed `prompt_loop/data/held_out_exclusions.json`. Earlier readings had found defects in 7 questions, so the file kept them in the working set. Real traffic has no earlier readings.
    - Today the retest asks only questions in `loop_working.jsonl`. So it can't retest a failure on a question that someone typed into the service.
  - Locked:
    - **One pass.** The 18 questions in `evals/datasets/fresh_adjudication.jsonl` are the traffic. `make loop-send` and `make loop-answer` use all 18 by default. A question someone typed into the service joins the pass when `make loop-read-logs` reads its log line.
    - **The draw comes after page 1.** `make loop-split SEED=<number>` draws 6 held-out questions from the newest answers file.
      - It refuses until every failure in that file has an answer on page 1.
      - It draws only questions whose every answer the judge model passed, with today's prompt version and answer model. A failure you marked not real is neither a target question nor held-out.
      - Why: the retest's rule 2 reads the judge model's grades. A question it failed once can fail again by chance, and reject a good prompt edit. ADR-0045 found this.
      - It refuses when fewer than 6 questions qualify, and says how many did.
      - The seed makes the draw repeatable. The draw no longer picks one question per `defect_class`, because real traffic has none.
    - **The history file records the draw** in a new row kind, `held_out_drawn`: the answers file, its SHA-256, the seed and the 6 question ids. The command refuses a second draw for the same answers file.
    - **`make loop-propose` refuses** until the newest answers file has a draw. So nobody can draw again after seeing a prompt edit. A pass with no failure marked real needs no draw. Then `make loop-propose` says there is nothing to send, and `make loop-next` says to collect new answers. Added on 2026-11-07, after review.
    - **The retest** reads the target questions and the held-out questions from the answers file the draw names, after it checks that file's SHA-256. So a question someone typed into the service can be a target question.
    - **`make loop-next`** names the draw as the next step, between page 1 and `make loop-propose`.
    - **What goes:** `evals/datasets/loop_working.jsonl`, `loop_held_out.jsonl`, their two `.meta.json` files and `prompt_loop/data/held_out_exclusions.json`. Grouping no longer reads a held-out file: a held-out question passed, so none of its answers reach a group.
    - **What stays:** the judge model and the proposer model, pages 1 to 3, and the retest's three rules. The frozen 53 eval questions and the reuse of reference run 1 stay too. Every existing history row still reads, `change-0001`'s retest included.
    - **Cost.** Sending makes 18 answers instead of 12, and `make loop-answer` makes 54 instead of 36. The retest costs the same.
    - **Records.** ADR-0050 replaces ADR-0045's draw. The `AGENTS.md` terms table's row for a held-out question gets a new definition and code name. T13's steps send 18 questions and draw after page 1. `docs/prompt-loop.md`, `docs/running.md` and `docs/reference.md` follow. ARCHITECTURE doesn't change: the prompt loop enters it after T13.
  - Done when (each asserted):
    - [x] `make loop-split` refuses before page 1 is complete, and draws only questions the judge model passed. Seen failing with a failed question in the draw
      - Evidence: `d527d8e`. `prompt_loop/tests/test_split.py::test_draw_waits_for_page_1` and `::test_draw_takes_only_questions_the_judge_passed`. On 2026-11-07 Codex let a failed question into the draw, and the second test failed: "Only questions whose every answer passed belong in the draw."
    - [x] the draw's history row names the answers file, its SHA-256, the seed and 6 question ids. The command refuses a second draw for that file
      - Evidence: `d527d8e`. `prompt_loop/tests/test_split.py::test_draw_records_history_row_and_refuses_a_second_draw`.
    - [x] `make loop-propose` refuses while the newest answers file has no draw and you marked a failure real
      - Evidence: `d527d8e`. `prompt_loop/tests/test_propose.py::test_propose_refuses_without_a_draw`. With no failure marked real, `::test_propose_needs_no_draw_when_no_failure_is_marked_real` checks that it needs no draw.
    - [x] the retest asks a target question that someone typed into the service, from the answers file the draw names. Seen failing with that file's bytes changed
      - Evidence: `d527d8e`. `prompt_loop/tests/test_retest.py::test_retest_asks_typed_question_from_drawn_answers_file`. `::test_retest_refuses_changed_answers_file` adds one byte after the draw. On 2026-11-07 Codex removed the SHA-256 check, and that test failed: "Changed saved-answer bytes must stop the retest."
    - [x] `make loop-next` names the draw between page 1 and `make loop-propose`
      - Evidence: `d527d8e`. `prompt_loop/tests/test_next_step.py::test_next_step_names_draw_after_page_1`.
    - [x] the 4 drawn question files and the exclusions file are gone, and no module names them
      - Evidence: `d527d8e` deletes the 5 files. `prompt_loop/tests/test_split.py::test_no_module_names_removed_question_files` reads every module in `src/` and `prompt_loop/`.
    - [x] ADR-0050 committed, listed in `docs/adr/README.md` and linked from ARCHITECTURE's decision list
      - Evidence: `d527d8e` adds ADR-0050 and its row in the index. `tests/test_architecture_doc.py::test_architecture_doc_links_every_decision_record` checks ARCHITECTURE's decision list.
    - [x] `make check` green — command and result beside this box
      - Evidence: `make check` exit 0 on 2026-11-07, at `d527d8e` with no uncommitted changes: coverage 99.15%, diagrams 30/30.
    - [x] committed — `0f0ec5f` and `d527d8e`
      - Evidence: `0f0ec5f` adds this task. `d527d8e` adds the code, the tests, ADR-0050 and the documents.

- [x] **T13 — The proof run (you)**
  - Tool: you, with the guide only: `docs/prompt-loop.md`, and the sections of `docs/running.md` and `docs/reference.md` that it links to — no help from Claude Code or Codex · Claude Code writes the report from your notes; Codex reviews it.
  - Why: the question this ring is trying to answer.
  - Locked:
    - Start from a clean checkout of `master` after the docs rollout has rewritten `docs/running.md`, `docs/prompt-loop.md` and `docs/reference.md`.
    - Run the steps in order:
      1. `make loop-check`;
      2. start the named Docker container;
      3. send the 18 questions with `make loop-send`;
      4. read them back with `make loop-read-logs SOURCE=docker`;
      5. `make loop-judge`, then `make loop-review` to mark which failures are real on page 1;
      6. draw the held-out questions with `make loop-split SEED=<number>`;
      7. `make loop-propose`, then `make loop-review` again to approve or reject each edit on page 2;
      8. retest at least one approved edit with `make loop-retest`, then decide on page 3;
      9. commit the history file, and the edit if accepted.
    - **Cloud Run once,** each step as the guide says: start the database, and deploy this ring's image. Send it the 18 questions with `make loop-send`, and read them back with `make loop-read-logs SOURCE=cloudrun`. Then stop the database. That export becomes the Cloud Run test fixture. Changed on 2026-11-07: this said 3 questions, but no command sends only 3, so the person sent the 18.
    - **If the judge model flags nothing,** send the 18 questions twice more. If it still flags nothing, record that and stop the run there — a run that finds no failure is a finding, not a pass.
    - **Every place the guide failed you is a finding:** fix the guide or the code, then run that step again.
  - Added 2026-11-04, with T12a:
    - The retest should reuse the newest reference run as its run of the frozen 53 eval questions without the prompt edit. If it answers them again, the report says what changed since the reference run: the prompt files or the answer model.
    - The report links the reference run's report. It mentions the earlier loop run, `change-0001`, only to explain the history file's rows before T13's.
  - Done when (each asserted):
    - [x] one failure went from saved answers to an accepted or rejected change, shown by its rows in the history file
      - Evidence: history rows 12 to 18 take `fresh_14`'s failure to the rejected `change-0002`. `54cb139` adds the page 1 choice, `4a83e99` the draw, `9f4b1ae` the prompt edit, and `1b5f176` its approval. `5815447` adds the `applied`, `retested` and `rejected` rows.
    - [x] a dated report in `evals/reports/` names the question set, the held-out seed, each step's output file hash, the judge, proposer and answer models with vendor, the paid cost of each step, and every place the guide needed fixing
      - Evidence: `bd46ae0` adds `evals/reports/2026-11-07-prompt-loop-proof-run.md`. "What ran" names the question set, the seed and the three models with their vendor. "The pass, step by step" gives each step's cost, "Inputs" each output file's SHA-256, and "Where the guide failed" the 13 fixes.
    - [x] the Cloud Run export read back into saved answers, and its fixture is committed
      - Evidence: `make loop-read-logs SOURCE=cloudrun` saved 19 answers from revision `deploydesk-00006-drk`. `bd46ae0` adds the export as `prompt_loop/tests/fixtures/cloudrun_logs_2026_11_07.json`, and `prompt_loop/tests/test_read_logs.py::test_make_reads_cloudrun_export_from_proof_run` reads it back.
    - [x] committed — `1009003`, `5d7fda2`, `54cb139` to `5815447`, and `bd46ae0`
      - Evidence: `1009003` and `5d7fda2` fix the guide and the code during the run. `54cb139` to `5815447` hold the pass's history rows. `bd46ae0` adds the report, the guide fixes, the fixture and the test guard.

- [x] **T13a — A human checked the reference run's answers for unsupported claims**
  - Tool: Codex adds the look-up records and a claims-only option to the review sheet, and a test for the summary's counts · you read the 53 answers on the review sheet · Claude Code writes the summary section and the `docs/running.md` lines; Codex reviews the wording.
  - Why: agreed with the person on 2026-11-06.
    - Code checks score each answer's handoff, citations and look-ups against its answer key. None of them reads whether the answer's claims are true. The reference run's summary lists that under "What it can't show".
    - No person has read the reference run's answers. Earlier checks read answers from an earlier answer model and earlier prompt files. Of the 26 questions checked then, 25 answers have changed, so those decisions don't carry over.
    - The judge model takes no part. Your decisions are the measure.
  - Locked:
    - **The answers.** Reference run 1, `evals/results/2026-11-05T170038.886709Z-live.jsonl`, which a retest reuses. Runs 2 and 3 stay unread.
    - **The page.** The review sheet from `python3 -m src.review_sheet`, built without `--judge`, so it shows no model's grade. Every choice starts blank.
      - For each answer you choose only whether the evidence supports its claims. Codex adds an option that hides the handoff question.
      - Why: whether a question needs a handoff depends on the question, not on the answer. Its answer key in `golden_53.jsonl` already holds that decision, and T13a can't change it. Without the option, the sheet still asks both questions, because the 18 new questions have no answer key.
      - Pre-filling the handoff choice from the answer keys won't do. The export would record answer-key values as your decisions, and every choice must start blank.
    - **Look-up records.** Run 1 saved each look-up's name, arguments and outcome, but not the account record it returned. 10 of the 53 questions use look-ups.
      - Codex adds an option that shows each record, read from the fixture files as they were at the run's commit, `cd0d215`. The page says the record was rebuilt, not saved.
      - Why the run's commit: a record rebuilt from today's files could differ from what the answer model saw. ADR-0046 rejected rebuilding later for that reason.
      - Without the option, the sheet works as it does today.
    - **Your decisions** go into `evals/adjudications/` as the sheet's export, and you commit them. `make category-rates` reads decisions only for the 18 new questions, so it ignores these.
    - **The summary.** Claude Code adds a section to `evals/reports/2026-11-05-reference-run.md`.
      - It says a human checked all 53 answers of run 1, and how many the evidence doesn't support. It quotes each such question and its answer.
      - "What it can't show" then says that no human checked runs 2 and 3.
    - A test ties each count in the summary to the committed decisions file.
  - Done when (each asserted):
    - [x] the review sheet shows each look-up's account record from the fixture files at `cd0d215`, marked as rebuilt; seen failing without the option
      - Evidence: `fd12569`. `tests/offline/test_review_sheet.py::test_sheet_rebuilds_committed_record_after_worktree_changes` checks the record and its "Rebuilt from fixture files at commit" label. On 2026-11-06 a copy of it without `--fixtures-commit` failed, because the case had no record.
    - [x] with the claims-only option, the sheet asks only about claims and exports decisions with no handoff choice; seen failing without the option
      - Evidence: `b388532`. The browser check in `test_browser_opens_real_artifact_offline_and_round_trips_decisions` finds no handoff question, and an export with `escalation_necessary: null`. On 2026-11-06 a copy given the same rows built without `--claims-only` failed, because the handoff question showed.
    - [x] your decisions on all 53 answers committed in `evals/adjudications/`
      - Evidence: `72b1718` adds `review-decisions-f620cd55d80c.jsonl`, with one decision for each of the 53 questions.
    - [x] the summary's counts match the decisions file, checked by a test; seen failing with one count changed
      - Evidence: `969137a` adds `tests/test_reference_run_report.py`. With the unsupported count changed from 1 to 2, it failed: "Unsupported answers: report says 2; decisions file has 1".
    - [x] `docs/running.md`'s review sheet section documents the new option
      - Evidence: `fd12569` documents `--fixtures-commit`, and `b388532` documents `--claims-only`.
    - [x] `make check` green — command and result beside this box
      - Evidence: `make check` exit 0 on 2026-11-06, at `969137a`: coverage 99.14%, diagrams 27/27. The only uncommitted file was `docs/prompt-loop.md`, which T13a doesn't touch.
    - [x] committed — `f0f12da`, `fd12569`, `b388532`, `72b1718` and `969137a`
      - Evidence: `f0f12da` adds this task. `fd12569` rebuilds the look-up records, and `b388532` adds `--claims-only`. `72b1718` adds your decisions. `969137a` adds the summary and its test.

- [x] **T13b — Page 3 sums up the retest, and the person decides**
  - Tool: Codex builds the page and its tests. Claude Code writes ADR-0051, the guide changes and the `LEARNINGS.md` entry, and Codex reviews the wording. You approve ADR-0051.
  - Why: found in T13, and agreed with the person on 2026-11-07.
    - Page 3 showed each group of questions, but no summary of what the retest found.
    - After a failed verdict, page 3 offered only reject. In T13 the prompt edit fixed two questions and broke one, and the person couldn't weigh that themselves.
    - Neither the guide nor page 3 said what the cut-off counts mean, or that no rule reads them.
  - Locked:
    - **A summary at the top of page 3,** read from the retest's `summary.json`:
      - the verdict, and whether each of the three rules held;
      - the questions behind each rule: the target questions fixed and not reproduced, and the held-out questions that started failing;
      - the frozen 53 eval questions that started failing, and those that started passing;
      - the cut-off counts and the total cost.
    - **The person decides.** After `Verdict: failed.` or `No verdict.`, page 3 offers accept, reject, and keep for a later run.
      - Before an accept against the verdict, the page shows a warning. It names each rule that failed and the questions behind it, and suggests reject. The person confirms, and must write a reason.
      - The history file's `accepted` row records that the person accepted against the verdict, with the reason.
      - After `Verdict: passed.`, the choices stay as they are.
    - **A failed gate still means reject only.** After a failed `make check` or snapshot check, page 3 offers only reject. Why: accepting would leave the repository's own tests failing, and the loop may change only prompt files.
    - **Cut-off replies:** page 3 says, beside the counts, what a cut-off reply is, and that no rule reads the counts.
    - **Records.** ADR-0051 replaces ADR-0043's rule that a failed verdict allows only reject, and its rule for no verdict. `docs/prompt-loop.md`'s page 3 section follows.
  - Done when (each asserted):
    - [x] page 3 shows the summary, from the retest's `summary.json`; checked in a browser test
      - Evidence: `prompt_loop/tests/test_result.py::test_browser_summary_warns_and_requires_confirmation_and_reason` runs page 3 in Chrome, on a summary like the proof run's. Before the change it failed: `failed to find element matching selector "#retest-summary"`.
    - [x] after a failed verdict, accept needs the confirmed warning and a reason. Seen failing without the reason
      - Evidence: `test_result.py::test_accept_against_verdict_refuses_missing_reason_or_confirmation`. With the server's two checks removed, all 8 refusal cases failed. With only the reason check removed, the reply was the history file's own refusal, not `Write a reason to accept against the verdict.`
    - [x] the `accepted` row records an accept against the verdict, with its reason
      - Evidence: `test_result.py::test_accept_against_verdict_records_confirmation_and_reason`, first failed with `assert 400 == 200`. `test_history.py::test_accepted_against_verdict_checks_field_and_reason` refuses a blank reason, and `test_accepted_old_and_new_rows_replay` reads rows from before the change.
    - [x] after a failed `make check`, page 3 offers only reject
      - Evidence: `test_result.py::test_verdict_offers_only_its_choices`, for a failed `make check` and a failed snapshot check. With the reject-only check removed, it failed: `assert {'accept', 'keep', 'reject'} == {'reject'}`.
    - [x] page 3 explains cut-off replies beside their counts
      - Evidence: the same browser test finds `The three rules do not read these counts.` in the summary, beside the counts.
    - [x] ADR-0051 committed, listed in `docs/adr/README.md` and linked from ARCHITECTURE's decision list
      - Evidence: `de13903` adds ADR-0051, its row in `docs/adr/README.md`, and its link in ARCHITECTURE's decision list.
    - [x] `docs/prompt-loop.md`'s page 3 section describes the new choices
      - Evidence: `de13903`. "Keep or reject the prompt edit" gives the summary, the choices after each verdict, "Accepting against the verdict", and the two new refusals.
    - [x] `make check` green — command and result beside this box
      - Evidence: `make check` exit 0 on 2026-11-07, at `de13903` with a clean tree: coverage 99.15%, diagrams 33/33.
    - [x] committed — `de13903`

- [x] **T14 — Deploy check, ARCHITECTURE, close**
  - Tool: you for the deploy and the tag · Claude Code writes the ARCHITECTURE changes, the deploy note and the `LEARNINGS.md` entries; Codex reviews them.
  - Steps:
    - Start the database and deploy the final image, then run `make loop-deployed` with its revision. Check readiness, a missing key rejected, the request budget still refusing, and one logged line carrying `request_id`, `prompt_version`, passage text and look-up results, with the same `request_id` in the response header. Stop the database afterwards.
    - ARCHITECTURE describes the prompt loop and the grading code as they ran in T13 — not as designed — and the module map gains `prompt_loop/`. `AGENTS.md`'s exclusion sentence then names only `improvement_loop/`. Changed on 2026-11-08: you asked that each section describe only its own flow. So ARCHITECTURE also leaves out `review_sheet.py` and `validation.py`. Neither an evaluation run nor a pass of the prompt loop uses them, and the sentence names them too.
    - ARCHITECTURE's retest flow names the three question groups and what each one catches. The judge model grades the target questions and the 6 held-out questions, so it can see a statement the passages don't support. Code checks score the frozen 53 eval questions with no model. So they can catch a changed handoff, citation or look-up that the judge model misses. It links `docs/prompt-loop.md`'s "Why two groups besides the target questions" instead of repeating it.
    - README: whether it gains a short section linking the T13 report is decided by you at close; the README carries no dates, and each figure links its report.
    ```bash
    git tag -a m9-ring7 -m "Ring 7: prompt loop, log reader, coding-agent loop parked"
    ```
  - Done when (each asserted):
    - [x] the deploy check done, the revision named, results in a dated note
      - Evidence: revision `deploydesk-00007-dr8`, deployed from `3a6fddb` on 2026-11-07, with 100% of traffic. `evals/reports/2026-11-07-deployed.md` records readiness, the refused missing key, the request budget's 429, and one logged line whose `request_id` matches the `X-Request-Id` header. That line holds `prompt_version`, the chunk text and the look-up record. `4c23976` adds history row 19, the `deployed` row, and `be39280` adds the note. You stopped the database afterwards.
    - [x] `make check` green locally (command and result beside this box) and in CI on the tagged commit (run URL beside this box)
      - Evidence: `make check` exit 0 on 2026-11-08, at `be39280` with a clean tree: coverage 99.15%, diagrams 35/35. CI: [run 42478988717](https://github.com/lejsmont/deploydesk/actions/runs/42478988717) on `be39280`, the tagged commit, passed.
    - [x] ADRs 0043–0051 contiguous and linked from ARCHITECTURE and `docs/adr/README.md`
      - Evidence: 0043 in `6473a5c`, 0044 in `518320d`, 0045 in `0c45af6`, 0046 in `1269a1f`, 0047 in `b2c0ccf`, 0048 in `8afafc3`, 0049 in `cd0d215`, 0050 in `d527d8e`, 0051 in `de13903`. At `be39280`, ARCHITECTURE's decision list and `docs/adr/README.md` link all nine.
    - [x] ARCHITECTURE's retest flow names the target, held-out and frozen 53 eval question groups, and what each one catches
      - Evidence: "Inside a retest", in `be39280`. `tests/test_architecture_doc.py::test_architecture_doc_retest_explains_each_question_group` requires each group's node to say what it catches and who scores it. It also requires the section to link the guide's "Why two groups besides the target questions". With "Catches:" removed from each node in turn, it failed: `AssertionError: Inside a retest: Target questions must include 'Catches:'`, and the same for the other two groups.
    - [x] tagged `m9-ring7` (by you) — the annotated tag on `be39280`, pushed to GitHub on 2026-11-08
    - [x] committed — `4c23976` and `be39280`
  - Handoff: implementation stops after staging. A human creates the commit, then the annotated tag.

---

## Learnings (append as you go → copy durable ones to `LEARNINGS.md`)
- Carried: **done-when gates the mechanism, not the output shape** — here the replay test, the refused edits, the hostile stand-in proposer, and every "seen failing".
- Carried: **billable commands are human-run.** Every `loop-` step that calls a model, every request sent to the service, every deploy. Reading the logs changes nothing and costs nothing, as milestone 07 decided, but the person still runs it.
- Carried from milestone 07: **a loop must never edit its own evaluation criteria.** Decision 6's never-edit list is that rule turned into a check.
- Carried from milestone 07: **the five properties of an easy path** — settings once, one short command per step, a browser page for every human review, a guide entry per step, a proof run from the guide alone.
- Carried: **a person reviews saved model output on a browser page, never by editing a data file.**
- Carried: **compare by measuring each side when it runs.** Hence the before and after answers in every retest.
- Carried from Ring 6: **scripts first, readers second**, and **a deferral names its task.**
- Watch: **the judge's false-alarm rate says nothing about misses.** Nobody reads the answers it passes. Say so wherever the rate appears.
- Watch: **tuning to the test.** The proposer writes from the failures it sees; only the held-out questions show whether a fix generalises.
- Watch: **run-to-run noise.** The same code passed 49 of 53 in one run and 50 in another. That is why the rule uses repeats and re-runs a newly failing question.
- Watch: **prompts that keep growing.** Each fix adds a sentence; the size limits catch it, and an occasional tidying change, recorded like any other, keeps prompts readable.
- Watch: **a bigger log line holds look-up values.** Keep `LOG_ANSWER_TEXT` on only where the loop reads.
- Watch: **longer answers end as handoffs.** A draft cut off twice at the reply limit ends as a handoff that code makes. Three of the five defective drafts already needed the larger retry, so page 3 counts cut-off replies.
- Watch: **credit the step that decided.** Read the trace's reason before saying which model or rule made a handoff. Three answers with answer review on were credited to the answer-review model, but code made those handoffs.
- 2026-11-08: **Run the review scan before the tag.** `AGENTS.md` asks for `make review-scan` before each milestone's close tag. Milestone 08's close checklist had a line for its review record, and this one didn't. The scan ran only after the tag, and `dev/reviews/2026-11-08-code.md` records its decisions. Ring 8's close checklist carries the line again.
- 2026-__-__: …

## Carried to later rings

- **Topic groups for log answers with no receipt** wait for a classifier (Ring 9). Until then, they are grouped by kind only.
- **The scored-results judge path keeps its same-day defect.** A second judge run on one day replaces that day's file, and `validate report` reads the day's first report. No planned step uses that path now, and `docs/running.md` keeps its once-a-day warning until the path is fixed or retired.
- **A count of rejected edits on page 2**, like the judge's false-alarm count on page 1, if rejected edits turn out to be common. A proposer that is often wrong needs its own fix.
- **Trigger words, planning rules and search settings as data files** the loop may edit, each moved with its own check that behaviour stays the same. Not before the loop has measured a prompt change.
- **A visual page over the history file.** The old and new text are in the record for exactly this.
- **The answer review sheet on the local server**, reusing T9's server, when another review needs it.
- **Splitting `src/deploydesk/offline/eval.py`:** T2 moves the saved-answer record out; the full split stays the first task of the ring that next changes that file a lot.

## Close checklist
- [x] All tasks checked, or marked carried with a reason — T0 to T14 checked; none carried
- [x] Exit criteria met, each with its evidence beside it — in the order of the exit criteria. All are met except part of the first: nobody ran two of the proof run's fixes again. You accepted that on 2026-11-08.
  - The proof run: T13's boxes. History rows 12 to 18 take `fresh_14`'s failure to the rejected `change-0002`. The report, added in `bd46ae0`, lists the 13 places where the guide, the task guide or the code needed fixing. Commits `1009003`, `5d7fda2`, `d527d8e`, `bd46ae0` and `de13903` hold the fixes. The pass ran on after the fixes to `make loop-next` and the draw. Nobody ran two kinds of fix again. T13b's browser test checked page 3's changes, on a summary like the proof run's, not a second paid retest. And T14's deploy check followed commands that Claude Code gave in chat, not the fixed cloud steps in the guide.
  - The judge model grades saved answers with no answer key: T3's boxes, committed in `53ab91c`. Code compares its handoff decision with DeployDesk's, and its rendered prompt holds no question id. Its prompt text is unchanged: `tests/test_prompt_snapshots.py::test_all_rendered_prompts_match_recorded_bytes` passed at `be39280`.
  - Every suggested prompt edit is checked by code: T8's boxes, committed in `a3fd7bf`, with one test per check, each seen failing with its check removed. The marker check also counts each marker in the whole file, since the 2026-10-23 fix.
  - Choices reach data only through code: T9's boxes, committed in `b2c0ccf`. Every choice starts blank, and page 1 shows the fix-the-judge message at 3 "no" answers in the last 20. T10's first box, committed in `9251090`: a failure marked not real never reaches the proposer model, seen failing with the filter removed.
  - Each retest applies exactly one prompt edit, against the rule agreed at kickoff: the person agreed the rule on 2026-10-19, before any paid run. T11's boxes, committed in `8fb55f3`: each changed snapshot row differs only by the prompt edit, and each rule has its own test. The first paid retest, of `change-0001`, came after the rule, and `1d4e510` rejects it.
  - The history file is complete: T7's boxes, committed in `007029d`. The replay test failed with one character changed without a row, and the chain check failed with one byte of an earlier row changed.
  - The log reader works on real lines: T5's Docker capture, committed in `25e199a`, and T13's Cloud Run export, `prompt_loop/tests/fixtures/cloudrun_logs_2026_11_07.json`, committed in `bd46ae0` with its test.
  - The coding-agent loop is parked: T0's boxes, committed in `6473a5c`. `.github/workflows/ci.yml` runs no `improvement` step at `be39280`, and the no-import test failed on a planted import in each direction.
  - `make check` green locally and in CI on the tagged commit: see the next box.
- [x] `make check` green locally — command and result beside this box — and in CI — run URL beside this box — `make check` exit 0 on 2026-11-08, at `be39280` with a clean tree: coverage 99.15%, diagrams 35/35. CI: [run 42478988717](https://github.com/lejsmont/deploydesk/actions/runs/42478988717) on `be39280` passed.
- [x] Every rendered prompt equals its snapshot, and every snapshot change belongs to a change in the history file — `tests/test_prompt_snapshots.py::test_all_rendered_prompts_match_recorded_bytes` passed at `be39280`. The loop has accepted no prompt edit, so the prompt files and the snapshots hold the starting text. T11's first box checks that a retest's snapshot change differs only by its prompt edit.
- [x] The replay test and the chain check green on the tagged commit — `prompt_loop/tests/test_history.py::test_real_history_chain_and_replay_match_every_allowed_prompt` runs both on the real files. It passed at `be39280`, locally and in [CI run 42478988717](https://github.com/lejsmont/deploydesk/actions/runs/42478988717).
- [x] ADRs 0043–0051 committed and linked — see T14's ADR box
- [x] Durable lessons in `LEARNINGS.md`: what the proof run found in the guide, the first false-alarm count, what the retest rule did, and what parking the coding-agent loop changed — the guide: the 2026-11-07 proof run entry (`bd46ae0`). The first false-alarm count: none in 7, in the 2026-10-21 entry (`0c45af6`). The retest rule: rule 3 on `change-0001` in the 2026-10-26 entry (`c9980ab`), and rule 2 on `change-0002` in the proof run entry. Parking: the 2026-11-08 entry, "What parking the coding-agent loop changed".
- [x] `docs/ARCHITECTURE.md` reflects what ran — `be39280` adds the prompt loop as it ran in T13, with the proof run as its worked pass
- [x] Process retro: classify this ring's reviewer misses, false positives and implementer misses; apply the cheapest durable prevention for each recurring one; prune any dead check — the 2026-11-08 entry in `LEARNINGS.md`, "Process retro for this ring"
- [x] Tagged `m9-ring7` — the annotated tag on `be39280`
