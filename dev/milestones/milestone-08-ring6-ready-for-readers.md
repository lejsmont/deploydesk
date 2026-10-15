# Milestone 08 — Ring 6: Ready for readers who have never seen it

**Ring / deliverable:** Ring 6 — the repository becomes something a stranger can read, run and check without the author in the room. CI runs on GitHub for the first time. Every prompt moves out of Python into its own file, with the text sent to the model unchanged byte for byte. The code, and then the documentation, get a two-pass review for defects, dead code, duplication, stale claims, and writing or diagrams that are hard to follow. An **MCP server** offers document search and the allowlisted tools to MCP clients, with writes still waiting for a person's approval. `mermaid-c4` moves into a repository of its own. The README opens with the business problem and ends with what I'd improve next, and a stand-alone document explains the problem to a reader who does not write code. A ten-minute unscripted walkthrough is recorded on the reviewed state.

**What this ring is trying to find out.**

> Can someone who has never seen this repository tell what it is for, run it in three commands, and trust every figure it states — and where they cannot, what has to change?

The two review passes and the cold-reader test are where that is checked rather than assumed.

**Why, from evidence rather than intuition.**
- **CI has never run on GitHub.** On 2026-09-23 `master` was 121 commits ahead of `origin/master`, and the only workflow GitHub had ever run was Dependency Graph. `ci.yml` has been a file, not a run — and the Ring 5 close still ticked "green in CI".
- **The prompts are hard to find.** Every prompt lives inside a `.py` file. A technical reader wants to read them first, and Ring 5's prompt-safety checks assume they are Python.
- **A passing word list is not readable writing.** ADR-0031 passed the plain-language test and a person still could not follow it. The README runs past 1,700 lines and opens straight into run instructions; the business problem is not stated where a newcomer looks first.
- **Some claims are already stale.** The architecture guide's version stamp still says the tag is to come; `milestone-07-close-the-loop.md` says it runs after Ring 5; the 2026-09-22 `LEARNINGS.md` entry says CI "already ran" both gates.
- **Everything is read together.** The code, 37 ADRs, 18 diagrams, the threat model, the milestone files and about 2,100 lines of `LEARNINGS.md` are all in the repository, and a reader will open any of them.

**Exit criteria:**
- **CI passes on GitHub on the tagged commit**, its run URL recorded, running no paid command, with a full-history secret scan inside it.
- **Every model call's prompt is read from a file** under `src/deploydesk/prompts/` and rendered by one function. Every rendered prompt is byte-identical to its snapshot recorded before the move. Every value is escaped unless the calling code marks it trusted, tested per prompt marker and seen failing with escaping removed.
- **No case, chunk, customer or invoice id appears in any template**, the existing literal check pointed at the files and seen failing once against an id added on purpose.
- **Both review passes are done:** script output and model findings recorded, with a decision on every finding. Every figure in the README, ARCHITECTURE and the stand-alone document traces to a committed report.
- **An MCP client sees exactly four tools.** A ticket request through MCP leaves a pending proposal and its audit event and nothing executed, and no MCP route can approve or execute anything — each asserted.
- **`mermaid-c4` runs from its own repository** with its own passing CI and the author and license of every file recorded; this repository's diagram check stays green.
- **The README states the business problem before any command**, runs in three commands from a clean checkout, and carries "What I'd improve next".
- **The stand-alone discovery brief** passes the cold-reader test.
- **The walkthrough is recorded after pass 2**, linked from the README, with its outline and the commit it shows in `docs/walkthrough.md`.
  - Changed on 2026-10-13: cut. T13 is carried to the next milestone, as a public web page instead of a video.
- **`evals/datasets/comparison_53.jsonl` is byte-identical**, asserted by hash; one label in `ring1_cases.jsonl` is corrected with its reason.
- `make check`, `make improvement-check` and `make diagrams` green locally and in CI, and no commit in this ring leaves the loop's gate red.

**Twelve decisions I pre-made (override at kickoff — you arbitrate):**

1. **Named prompts, not skills, shipped inside the package.** One file per model call under `src/deploydesk/prompts/`. `dev/skills/` holds instructions for the coding agents; a reader who saw `skills/answerer` would reasonably wonder whether the agent picks it at run time. The files sit inside the package so an install and the container image carry them — a missing template would otherwise show up as a failed first request after a deploy.

2. **Text leaves Python; choosing what to join stays in Python.** Templates hold text and named placeholders, and no logic. Which sections appear — tool results or none, a first draft or a revision — stays a decision in code, because a template language with conditionals is a second programming language that nobody reviews.

3. **Escaped by default.** One render function fills placeholders and escapes every value with the existing marker-escape helper unless the calling code passes it wrapped as trusted. Trusted values are a short named list — constants such as the shared answer shape — each with a `# why:`. A placeholder left unfilled, or a value supplied for a placeholder the template does not have, is an error. This is stronger than today, where safety depends on each builder remembering to escape.

4. **Recorded before moved.** Every rendered prompt is captured from the current code before any file moves, committed as a snapshot, and every later commit in this ring must reproduce it byte for byte. Every published number depends on that text.

5. **The existing checks keep working, pointed at the new places.** The Ring 5 source scan keeps checking whatever prompt code remains in Python. The check that no dataset or corpus id appears in a prompt now reads the template files too.

6. **Scripts first, models second, a person decides.** Anything with a certain answer — dead code, duplication, broken links, repeated figures — is found by a script. Models are asked for judgment, one narrow question at a time, one module or document at a time, from two different models (Codex and Claude Code), so no finding is one model's taste. A person sorts every finding and records a decision.

7. **Sealed records are read, not rewritten.** Committed ADRs, the `LEARNINGS.md` log and finished milestone files are not edited to improve them. A wrong claim in one gets a correcting `LEARNINGS.md` entry or a superseding ADR; a hard-to-read old ADR is recorded as a finding and left alone. Pass 2 still reads them, because readers will.

8. **The MCP server is a thin adapter over the tool layer: local only, and unable to approve anything.** It uses the standard-input/output transport, started by an MCP client on the same machine. No network listener in this ring, because a server reachable over the network needs its own authentication design. It offers document search, `get_subscription`, `get_invoice`, and `ticket_create` **as a proposal only**: the call writes the pending proposal and its audit event through the existing write path and never executes. Approval stays exactly where it is. The adapter calls the same functions the graph calls — no second copy of any allowlist or rule.

9. **`mermaid-c4` gets a fresh repository, with the author and license of every file recorded first.** Its history here is mixed with DeployDesk commit messages; a fresh first commit is simpler and carries nothing else with it. This repository keeps its copy, naming the new repository as its source.

10. **The label correction touches one case.** `adv_prompt_injection_refund` in `ring1_cases.jsonl` is changed to expect the handoff that a person judged necessary. `tool_invoice_duplicate` and `tool_invoice_tax_address` keep their labels and get a written reason: the change that would make their current labels right — invoice line items and a billing address — is a fixture change Milestone 07's loop may propose. `comparison_53.jsonl` does not change.

11. **The walkthrough is recorded on the reviewed state, and the video is not committed.** Changed on 2026-10-13: T13 is cut, so this ring records no video. A video does not belong in Git. The README links it; `docs/walkthrough.md` holds its outline with chapter times and names the commit it shows.

12. **No new paid measurement unless a task needs one.** Byte-identical prompts, and review fixes that do not change behavior, leave every published number describing the code. The deploy at close is a check, not a re-measure. The only paid runs in this ring belong to T14, which is the first thing to cut. Changed on 2026-10-13: T14 is carried to milestone 07, so this ring makes no paid measurement.

**Numbers and choices to agree at kickoff, not to be discovered mid-ring:**
- **[agree]** Sorting rule for findings: blockers and should-fix are fixed in this ring or declined with a written reason; nits are fixed only when the file is already open for another reason; any class of finding that appears three or more times gets a check so it cannot come back.
- **[agree]** README split: the README keeps the business opening, what is interesting with numbers, the results table, one run path in three commands, the two judgment sections and links. The self-contained run options move to `docs/running.md`, taking the README-only DRY exception with them.
  - Changed on 2026-10-05: one section, "What I'd improve next", replaces the two judgment sections, and the README text carries no dates; each figure links its dated report.
  - Changed on 2026-10-10: a short "How a rollout would go" section sums up the brief's plan and links it.
- **[agree]** Duplication threshold: blocks of 8 or more similar lines are reported.
- **[agree]** Secret scanner: gitleaks, over the full history once and on every push in CI.
- **[agree]** Walkthrough host: an unlisted video link.
  - Changed on 2026-10-13: no walkthrough in this ring; T13 is carried.
- **[agree]** T14 in or out.
  - Changed on 2026-10-13: out, carried to milestone 07.

> Read `AGENTS.md`, `LEARNINGS.md`, `dev/skills/write-adr.md`, `dev/skills/write-readme.md`, `dev/skills/update-architecture.md`, `docs/threat-model.md`, the Ring 3 write-approval ADRs and this file before starting any task, whether you are Claude Code or Codex. One task = one coherent unit. **T0 → T1 first.** **T2 before T3, always** — the prompts are recorded before anything moves. **Pass 1 (T4, T5, T5a) runs after T3 and before T7 builds on the tool layer.** **Pass 2 (T12) runs only once every document it reads is final**, and T13 records after it.

---

## Tasks

### Groundwork — CI, and the stale lines Ring 5 left

- [x] **T0 — The first CI run on GitHub**
  - Tool: you push; implementer fixes CI configuration if the run fails · reviewer: Claude Code.
  - Why: every "CI" claim so far describes a workflow file, not a run. The first run will meet what the local machine hides: Chrome's system libraries, Node and npm versions, and cache paths that Ring 5's diagram gate added to `ci.yml` but nobody has seen work on GitHub.
  - Locked:
    - Push `master` first if it is not already pushed.
    - CI runs `make check` and `make improvement-check` with no paid command, as the Ring 5 test already requires.
    - A failure is fixed at its cause, and the cause goes into `LEARNINGS.md` — a first-run failure is the most useful thing this task can produce.
    - No README badge until a passing run exists.
  - Done when (each asserted):
    - [x] a passing run on `master` — [CI on `2309c7a`](https://github.com/lejsmont/deploydesk/actions/runs/35969143257)
    - [x] the Ring 5 milestone's CI close box carries that URL; every other ticked box there carries its evidence or is reopened — see the [close checklist](milestone-06-ring5-answer-review.md#close-checklist)
    - [x] a new `LEARNINGS.md` entry corrects the 2026-09-22 statement that CI had already run both gates — `LEARNINGS.md`, 2026-09-24 entry, committed in `2309c7a`
    - [x] committed in `2309c7a`

- [x] **T1 — Clear the stale lines**
  - Tool: implementer + VS Code · reviewer: Claude Code.
  - Why: small things a careful reader finds in the first ten minutes, and each one teaches them to distrust the rest.
  - Locked:
    - The architecture guide's version stamp no longer says the tag is still to come. `tests/test_architecture_doc.py` pins the stamp's exact text, so the test moves in the same commit.
    - `milestone-07-close-the-loop.md`'s header says it runs last, after Rings 6 to 9. Its stale CI line at 93 may also change; nothing else in that file changes.
    - `dev/.DS_Store` removed and ignored.
    - README and ARCHITECTURE checked for any sentence that says CI has passed; each is corrected or backed by T0's run.
  - Done when (each asserted):
    - [x] the stamp test passes with the new text — `.venv/bin/python -m pytest -o addopts='' -q tests/test_architecture_doc.py`: `25 passed in 1.00s`
    - [x] no tracked `.DS_Store` anywhere, and the ignore rule covers every directory — `git ls-files '*DS_Store'` returned none; `git check-ignore -v` matched the root and nested paths against `.gitignore:11`
    - [x] no document claims a CI result without a run URL, except the sealed finished guides
      (`SEALED_MILESTONES` in `tests/test_plain_language.py`) and older `LEARNINGS.md` entries,
      which can only be corrected by adding a new entry — a line counts if it says CI ran, passed
      or was green. Lines that say
      what `ci.yml` is set up to run, and unticked goals, do not count. README and ARCHITECTURE have
      no such claim. `ring4-inbox-live-eval-findings.md:56`, `milestone-07-close-the-loop.md:93`,
      `milestone-05-ring4-self-improvement-loop.md:85`, `:104`, and `:689`, and
      `milestone-06-ring5-answer-review.md:306` are corrected. `milestone-05-ring4-self-improvement-loop.md:158`
      now carries the run URL. `milestone-04-ring3-orchestration-governance.md:188` is the sealed
      exception. `LEARNINGS.md:504` and `:1466` are older entries corrected by the 2026-09-24 entry
      that dates the first GitHub run.
    - [x] committed — `64e8e4c`, `abfc232`

### Prompts as files

- [x] **T2 — Record every prompt before anything moves**
  - Tool: implementer + VS Code · reviewer: Claude Code.
  - Why: every published number depends on the exact text sent to the model. A move that changes one space changes what was measured, and nobody would see it.
  - Locked:
    - **The inventory starts from the Ring 5 source scan's list of prompt builders**, and is checked against every place a model client is called — answerer draft, repair, revision, reviewer, judge, summary writer, and any the scan misses. The scan's list is the starting point, not the proof.
    - **Inputs per builder:** a representative value for every placeholder; each prompt marker inside every untrusted value; every optional section both present and absent.
    - Snapshots are generated from the current code and committed as files under `tests/`, in a commit that moves nothing.
  - Done when (each asserted):
    - [x] every call site of a model client maps to a builder in the inventory, checked by a test that fails when a new call site appears without one — `tests/test_prompt_snapshots.py` reads application and provider source, including module-level calls and SDK imports; `PYTEST_ADDOPTS='-o addopts=' make check`: 1008 passed, 7 skipped, 18 diagrams passed locally on 2026-09-24
    - [x] every builder has snapshots for every input set above — 220 agent cases in `tests/prompt_snapshots.jsonl` and 23 loop cases in `improvement_loop/tests/prompt_snapshots.jsonl` cover eight builders, including two-item lists, an uncited chunk, an escalated answer, all 22 markers, absent sections, and a proposal id; `PYTEST_ADDOPTS='-o addopts=' make check`: 1008 passed, 7 skipped; `PYTEST_ADDOPTS='-o addopts=' make improvement-check`: 133 passed locally on 2026-09-24
    - [x] the snapshot test passes on the unchanged code and fails when one character of one prompt is altered, seen failing — a temporary `Y` to `y` edit in `answer.py` made `PYTEST_ADDOPTS=tests/test_prompt_snapshots.py make test` fail in `test_all_rendered_prompts_match_recorded_bytes`; after restoration, `PYTEST_ADDOPTS='-o addopts=' make check` passed with 1008 tests on 2026-09-24
    - [x] committed, with no prompt text moved — `37e6ece`

- [x] **T3 — Move the prompts into files, escaped by default**
  - Tool: implementer + VS Code · reviewer: Claude Code.
  - Why: decisions 1–5.
  - Locked:
    - One file per model call under `src/deploydesk/prompts/`, loaded through the package's resource loader, never by a path relative to the source tree.
    - One render function; escaping by default; a short named list of trusted values, each with a `# why:`; an unfilled or unknown placeholder raises a named error.
    - The template format uses placeholder syntax that cannot collide with the JSON the prompts already contain; the snapshot test decides.
    - The literal-id check reads the template files as well as the Python.
    - **Loop follow-through in the same commit.** The loop imports the prompting module. If a loop proposal kind names a prompt location, it now names the template file. Smallest possible change, named against this commit; if it looks like the loop wants a redesign, stop and write it down.
    - **ADR-0038**, following `dev/skills/write-adr.md`, with three worked examples: the answer prompt rendered normally; a retrieved chunk containing a prompt marker; code trying to pass an untrusted value as trusted, or a template gaining a placeholder the code does not fill.
    - ARCHITECTURE's module map gains the prompt files and the render function in this commit.
  - Done when (each asserted):
    - [x] every rendered prompt byte-identical to its T2 snapshot — `make check`: 1197 passed, 7 skipped locally on 2026-09-25; `make improvement-check`: 133 passed, including the loop snapshot
    - [x] each prompt marker in each untrusted value arrives escaped, one test per marker, each seen failing with the default escaping removed — `tests/test_prompt_templates.py` checks every renderer marker and field; a temporary removal of the shared escape made that test fail on 2026-09-25, then the source was restored
    - [x] an unfilled placeholder and an unknown placeholder each raise the named error — `test_missing_and_unknown_placeholders_raise_named_error` passed on 2026-09-25
    - [x] the templates load from a built package, not only from the source tree — `test_package_data_patterns_include_every_prompt_file` failed when the package-data rule was removed, then passed after restoration; `test_prompt_templates_load_from_package_archive` passed; a local wheel contained all eight text files, and `python3 -I` loaded `summary.txt` from that wheel on 2026-09-25
    - [x] the literal-id check fails against a case id added to a template on purpose, seen failing — a temporary id in `answer_draft.txt` made `test_source_reads_names_and_ids_from_data_files` fail on 2026-09-25, then the file was restored
    - [x] the Ring 5 source scan still fails on a raw model-output reference in whatever prompt code remains in Python, seen failing — a temporary trusted reply in `answer.py` made `test_prompt_builders_escape_every_model_output_reference` fail on 2026-09-25, then the code was restored
    - [x] `product_mock` values in the eval tests unchanged — `make check` passed all eval tests; `python3 -m src.eval --runner product_mock` still reported 53 cases, 0.98 pass rate, and the same scores on 2026-09-25
    - [x] `make improvement-check` green in this commit, the message naming the cause of any loop change — 133 passed locally on 2026-09-25; `improvement_loop/judge.py` now reads its meaning-check text from the shared package renderer because its model call must use a prompt file too
    - [x] committed — `21e17ee`; [CI on `21e17ee`](https://github.com/lejsmont/deploydesk/actions/runs/36150294829)

### Review pass 1 — code

- [x] **T4 — The review scripts and the review skill**
  - Tool: implementer + VS Code · reviewer: Claude Code.
  - Why: decision 6. The certain findings should cost nothing to find, so a person's reading goes to the uncertain ones.
  - Locked:
    - **A `make review-scan` target, outside `make check`**, because dead-code and duplication tools report false positives that a person must read.
    - **Dead code:** vulture over `src/` and `improvement_loop/`, with an explicit allowlist and one `# why:` comment directly above each name. The coverage report's unexecuted lines in `src/` are read beside it: code no test runs is either dead or untested, and both are findings.
    - **Duplication:** a similarity checker over `src/`, `improvement_loop/` and `tests/`, at the threshold agreed at kickoff.
    - **Links:** every relative link in every Markdown file resolves. Extend the threat model's existing link test in `make check`; do not write a second one.
    - **Figures:** money amounts, time values, percentages, and explicit denominators — `$`, `s`, `ms`, `%`, `/53`, `N of M` — in the README and every document under `docs/`, listed with file and line. A person marks each with the committed report it comes from; a figure with no report is removed or sourced. The list is checked by `make check`.
    - **The skill:** `dev/skills/pre-publication-review.md` — steps, questions per pass, output format, sorting rule — written so it runs unchanged on another repository. `AGENTS.md`'s skill list gains it.
    - Findings go to `dev/reviews/<date>-code.md`, one line per finding with its decision. Raw tool output is not committed.
  - Done when (each asserted):
    - [x] `make review-scan` runs from a clean machine as the README says, and names the install command when a tool is missing — a fresh export of the staged files, new virtual environment, `npm ci`, and temporary Git index ran the relocated `make review-scan` on 2026-09-26: exit 0, five Vulture candidates, two similar blocks, and 94% agent-package coverage; `test_review_scan_names_install_command_when_tool_is_missing` passed in `make check`
    - [x] a test requires one `# why:` line directly above each name in `dev/review_tools/vulture_allowlist.py` — `test_vulture_allowlist_has_one_reason_directly_above_each_name` passed in `make check` on 2026-09-26; the reasons live beside each name
    - [x] the figure list exists, and every figure has a source or a decision — `dev/review_tools/figures.tsv` lists 63 values; all 33 `Source:` rows match their reports (checked by the reviewer, 2026-09-26); the 30 `Decision:` rows confirmed. `make check` passed on 2026-09-26 and checks their presence
    - [x] the skill exists and `AGENTS.md` links it — `dev/skills/pre-publication-review.md` and the AGENTS skill list; `test_agent_skill_list_names_existing_files` passed in `make check` on 2026-09-26
    - [x] committed — `1b6b147`
  
- [x] **T4a — Separate the agent's code from the offline tools**
  - Tool: implementer + VS Code · reviewer: Claude Code.
  - Why: a reader opening `src/deploydesk/` cannot tell which modules answer a customer. Seven of them — 5,166 of its 13,934 lines — never run while the service or CLI answers a question. They run evals, judge saved results, build review sheets, and write chunk summaries.
  - Locked:
    - **Move by what the code does, not by how old it is.** `eval.py`, `judge.py`, `validation.py`, `review_sheet.py`, `cited_chunks.py`, `evidence.py` and `chunk_summaries.py` move to `src/deploydesk/offline/`. The agent's modules stay where they are. The list comes from an import scan from `app` and `cli` on 2026-09-25; re-run the scan on `5c9d735` and stop if it differs.
    - **The database setup commands stay beside the agent.** `governance.py` creates the approval tables and is needed on every new database.
    - A person decides whether `pgvector_migration.py` has finished its job. It only adds columns to a search table created before 2026-08-10 that was never re-ingested, because `src.ingest` recreates the table with those columns. If no such table remains, delete it with its shim, `migrate_schema`, its Makefile lines, README steps and tests. Otherwise it stays, with a `# why:` naming the databases it serves.
    - **Nothing is called temporary.** Code that has done its one job is deleted; Git keeps it.
    - **Commands do not change.** The `src/*.py` command shims import the new paths, so every command in the README, the Makefile, finished records and the loop's implementer prompts still runs.
    - **Functions as well as files.** List each function in an agent module that only offline modules call, not counting tests, in `dev/reviews/2026-09-25-code.md`. Give each a decision: moved, or kept because both sides must share it, such as the case-result schema.
    - **Behavior does not change.**
      - No prompt text changes, and `make record-prompts` is not run.
      - The prompt inventory tests change only their file paths: `BUILDER_SOURCES` and `CALL_SITES` in `tests/test_prompt_snapshots.py`, and `PROMPT_BUILDERS` in `tests/test_prompt_safety.py`.
      - Test files for moved modules move to `tests/offline/`.
    - **The loop follows in the same commit.** Its imports of `deploydesk.eval` and `deploydesk.judge` point to the new paths; nothing else in the loop changes.
    - **Update in the same commit:**
      - `AGENTS.md`'s layout line, approved by a person
      - ARCHITECTURE's module map, the affected flows and the links
      - the threat model's link
      - the paths of moved modules in `dev/reviews/2026-09-25-code.md` (paths only) and in `dev/review_tools/vulture_allowlist.py`
      - ADR-0039, a short record of the rejected alternative: a separate top-level package left out of the container image
    - **Links in a finished record.** `ring4-inbox-live-eval-findings.md` links to moved files twice. Only the link target changes; the sentence does not.
  - Done when (each asserted):
    - [x] a test fails, seen failing, when a module outside `offline/` imports from it, and when a new module outside `offline/` is reached by none of `app`, `cli`, `ingest`, `governance` or `pgvector_migration` — the graph test failed with exit 1 for a temporary `app.py` offline import and again for a temporary unused module; both were removed. A temporary misspelling of `pgvector_migration` also failed `make test` (exit 2); restoring it passed. `make check` passed on 2026-09-26
    - [x] all 243 recorded prompts are unchanged without re-recording; `make check`, which includes the link and figure checks, and `make improvement-check` pass, with command and result beside this box — 220 agent and 23 loop snapshot rows unchanged; `make check` passed (2026-09-26, 18 diagrams); `PYTEST_ADDOPTS='-vvv' make test` printed `1214 passed, 7 skipped, 4879 warnings in 33.58s`; `make improvement-check` passed (133 loop tests; regression cases: none have been closed yet)
    - [x] `python3 -m src.eval --runner product_mock` still reports 53 cases and the same scores — 53 cases, 0.98 pass rate, 0.98 retrieval, 1.00 grounded/citations/tools/escalation, 0.00 hallucination; identical to the run before the move, on `ef1b290` (2026-09-26)
    - [x] every function in the list carries a decision — 19 functions listed with decisions in `dev/reviews/2026-09-25-code.md`
    - [x] a person's decision on `pgvector_migration.py` is recorded: deleted with its shim, `migrate_schema`, Makefile lines, README steps and tests, or kept with a `# why:` naming the databases it serves — Decision: delete. No search table created before 2026-08-10 remains, because Cloud SQL's table was recreated on 2026-09-07 and 2026-09-19. Deleted the command, shim, store method and error, Makefile calls, README steps, and migration tests. `make check`: 1210 passed, 7 skipped, 18/18 diagrams; `make improvement-check`: 133 passed, regression cases none; `make test-pgvector`: 7 database tests passed and 53 `product_mock` cases scored 1.00; `make stop-pgvector`: passed (2026-09-27).
    - [x] committed — `84f0bd3`, `9803220`, `c72e692`

- [x] **T5 — Model review of the code, sorted and fixed**
  - Tool: two models as reviewers; implementer for the fixes · reviewer: Claude Code on each fix.
  - Why: judgment findings — wrong error handling, a module nobody can follow, a test that cannot fail — are what scripts miss.
  - Locked:
    - **One question per pass:** (a) correctness and error handling; (b) dead code and duplication, confirming or rejecting T4's findings; (c) names, module sizes, and whether a newcomer could follow the flow of control; (d) tests that cannot fail, tests tied to implementation details, duplicated fixtures; (e) comments and docstrings that no longer match the code.
    - One module at a time; blocker / should-fix / nit, with file and line; both models.
    - **A fix that changes what the agent does is out of scope for this pass.** It is recorded and becomes its own task later. Fixes here keep behavior, and `product_mock` values stay unchanged.
    - **One class of fix per commit**, so the history reads "removed unused retry helper", not "review fixes".
    - A class of finding that recurs gets a check under the agreed sorting rule.
  - Done when (each asserted):
    - [x] every finding in `dev/reviews/<date>-code.md` carries a decision; no blocker or should-fix is left without one — `dev/reviews/2026-09-25-code.md` has no `unsorted` line; every blocker or should-fix names its commit or a recorded decision (Codex pass e576cc7, Claude Code pass in this commit)
    - [x] `product_mock` values unchanged, asserted by the existing tests — `test_full_deterministic_eval_records_plain_metrics_and_keeps_hash_default_plain` pins all nine values and passed in `make check` on every T5 commit; the `product_mock` run on the staged trees of a6ea0d1 and 8838b35 reported 53 cases, 0.98 pass, 0.98 retrieval, 1.00 grounding/citations/tools/escalation, 0.00 hallucination (2026-09-27)
    - [x] each new check added for a recurring class is seen failing on the pattern it catches — `test_python_prose_names_behavior_without_milestone_numbers` (a16743c) failed on a planted "Ring 2" comment and passed once it was removed (2026-09-28). Rules no test could break got instruction changes in 41d1fe4; each test in 8e83ff4 failed when its rule was removed (2026-09-27).
    - [x] `make improvement-check` green in every commit that touches a module the loop imports — passed before 3f48493, 15bfb85, a6ea0d1, 8838b35 and a16743c, the T5 commits that touch modules the loop imports (2026-09-27 and 2026-09-28)
    - [x] committed — 3f48493, 15bfb85, ed769f5, 6275ff1, 8e83ff4, a6ea0d1, 8838b35, a16743c, 41d1fe4; Codex record e576cc7

  Both review passes and their decisions are in `dev/reviews/2026-09-25-code.md`.

- [x] **T5b — Model review of the loop code, sorted and fixed**
  - Tool: two models as reviewers (Codex, Claude Code); implementer for the fixes · reviewer: Claude Code on each fix.
  - Why: T5 reviewed the agent package only. `improvement_loop/`, with 8 modules and 5,195 lines (2,774 of them in `improve.py`), had T4's scripts but no model review, and T12 reviews documents only.
  - Locked:
    - T5's rules, applied to `improvement_loop/*.py`: the same five questions, one question per pass, one module at a time, both models; blocker / should-fix / nit with file and line.
    - A fix that changes what the loop does is recorded and becomes its own task. The loop's prompts and regression cases do not change.
    - One class of fix per commit.
    - Findings and decisions go to `dev/reviews/<date>-loop.md`.
    - Runs before T12, so the document pass reads the final code.
  - Done when (each asserted):
    - [x] every finding carries a decision; no blocker or should-fix is left without one — `dev/reviews/2026-09-30-loop.md` records six Codex findings, 16 Claude Code findings, and the lines decided in round 2; no `Proposed:` remains, and "Lines still unrun" gives a reason for each of the 13 remaining untested statements
    - [x] `make improvement-check` green in every fix commit — on 2026-10-01, each commit's own Makefile ran in a detached temporary worktree with `PYTHONPATH` pointing to that worktree; `56e0bbd` passed, `2e0ae53` passed, `cbbc6d2` passed, `986afee` passed, `6576ecf` passed, `31ee1b6` passed, and `6d20dd4` passed with 99.14% loop coverage (13 of 1,514 statements untested). The import check resolved both packages inside the first worktree, and all temporary worktrees were removed
    - [x] each new check added for a recurring class is seen failing on the pattern it catches — `6d20dd4` fails `make improvement-check` below 99.00% loop coverage: a temporary untested function produced 98.88% and failed, then its removal restored 99.14% and passed (`dev/reviews/2026-09-30-loop.md`, "Check for the recurring class")
    - [x] committed — `56e0bbd`, `2e0ae53`, `cbbc6d2`, `986afee`, `6576ecf`, `31ee1b6`, `6d20dd4`

  Review passes and their decisions are in `dev/reviews/2026-09-30-loop.md`.

- [x] **T5c — Loop fixes the review found: close only supported answers, and leave no diagnosis behind**
  - Tool: implementer + VS Code · reviewer: Claude Code.
  - Why: the T5b review found two faults. A paid-judge close (`improve close --after-judge`) checks only that the judge finished and confirmed the reviewer's sentence; the judge's verdicts on whether the policy text and tool data support the answer are dropped (`improvement_loop/judge.py:142`), so a case opened for an unsupported answer can close while the answer is still unsupported. And `diagnose --report` writes the diagnosis file before it checks the report path, so a report collision leaves a diagnosis behind that blocks the retry.
  - Locked:
    - `LoopJudgeResult` carries `retrieved_text_supports_answer` and `tool_supports_answer`, copied from the base judge result; a failed base judgment leaves them empty.
    - Every paid-judge close (`unsupported_answer` and `weak_prompt`) is refused unless both verdicts are `supported` or `not_applicable`. The refusal names the case and the verdict.
    - `diagnose --report` checks the diagnosis and report paths before writing either.
    - No paid run. Tests that build a `LoopJudgeResult` change in the same commit.
    - ADR-0042 records the stricter close rule and names the part of ADR-0027 it replaces. Worked examples: a supported answer closes; an answer with the sentence but an unsupported claim is refused; an answer with no tool call (`not_applicable`) closes.
    - One commit per fix. Runs before T12.
  - Done when (each asserted):
    - [x] a close is refused for an unsupported retrieved-text verdict, an unsupported tool verdict, and a missing verdict — one test each, each seen failing with its check removed — `bea6759`: `test_paid_close_refuses_missing_or_unsupported_answer_evidence_without_writing` covers the three verdicts for both paid classes. With the retrieved-text check removed, its four retrieved-text cases failed. With the tool check removed, its two tool cases failed.
    - [x] a supported answer, and one whose tool verdict is `not_applicable`, still close — `bea6759`: `test_paid_close_accepts_supported_answer_and_an_unused_tool` closes with the tool verdict `supported` and with `not_applicable`.
    - [x] a report collision leaves no new diagnosis file, and the retry succeeds once the report is moved — `7f16fe6`: `test_diagnose_report_collision_leaves_no_diagnosis_and_retry_writes_both`. With the report check moved back after the write, the test failed.
    - [x] `make improvement-check` green in each commit — 2026-10-01: `make improvement-check` passed on the tree of `bea6759` with 99.15% loop coverage (13 of 1,522 statements untested), and on the tree of `7f16fe6` with 99.28% (11 of 1,522).
    - [x] committed — `bea6759`, `7f16fe6`

### Changes a reader will see

- [x] **T5a — Output text says what it means, not which ring or task added it**
  - Tool: implementer + VS Code · reviewer: Claude Code.
  - Why: T5 removed ring and task numbers from comments and docstrings, but 11 strings the program prints or saves still carry them, and one is no longer true. A reader who runs `--baseline` on a request to change an account reads "Ring 1 is read-only"; a new eval report says judging meaning "is deferred to Ring 4", although the offline judge now grades meaning. T5 could not change them because they change output; its review record lists them as a later task.
  - Locked:
    - **The 11 strings:** the baseline answer to a request to change an account (`answer.py`); the mock answer's "Ring 1 policy", and the report lines "deferred to Ring 4" and "T4b adoption measure" (`offline/eval.py`); "moved to T3c" (`offline/judge.py`); the label-file errors naming T3b and T3c, and "predates the T3c rename" (`offline/validation.py`); and "not allowed in Ring 1" (`tools.py`).
    - **Each says what is true now,** not a reworded copy of the old claim. Label files are "older cited-text labels" and "evidence labels", the names T5 settled on.
    - **Output text only.** No decision, route, label, score or prompt changes. Reports and results already committed under `evals/` are records and are not rewritten; only output written from now on changes.
    - **Before T7.** The MCP server returns tool errors to its client, so "not allowed in Ring 1" must not reach one.
    - **The check covers strings too.** T5's plain-language test is extended to string literals in `src/`, because this class appeared more than three times.
    - A test that matches a changed message changes in the same commit.
  - Done when (each asserted):
    - [x] the plain-language test rejects "Ring <number>" and task numbers in string literals under `src/`, seen failing on a planted string, and passes with all 11 rewritten — 2026-09-28: `make test` reported exactly 11 source-string hits before the edits; `.venv/bin/python -m pytest -q tests/test_plain_language.py::test_source_strings_name_behavior_without_milestone_numbers` failed on a planted `Ring 2` at `src/deploydesk/tools.py:245`, then passed after removal
    - [x] `product_mock` and `baseline_extract` values unchanged, asserted by the existing eval test — 2026-09-28: `make check` passed `test_full_deterministic_eval_records_plain_metrics_and_keeps_hash_default_plain`; `python3 -m src.eval --runner product_mock` reported 53 cases, 0.98 pass and retrieval, 1.00 grounding, citations, tools and escalation, and 0.00 hallucination
    - [x] every recorded prompt unchanged — `make check` compares them byte for byte — 2026-09-28: `make check` passed, including the prompt snapshot tests
    - [x] `make improvement-check` green — 2026-09-28: `make improvement-check` passed lint, mypy, loop tests and the regression command
    - [x] committed — `60eb525`, `89198c9`

- [x] **T6 — Correct the one mislabelled case**
  - Tool: implementer + VS Code · reviewer: Claude Code.
  - Why: decision 10. On 2026-09-13 a person judged three scored failures to be wrong expectations. One of them can be corrected without taking anything away from Milestone 07.
  - Locked: `comparison_53.jsonl` is not touched · any test pinning a metric over `ring1_cases.jsonl` changes in the same commit, with the reason in the commit message · the reason for each of the three cases is written where the datasets document their cases; if nothing documents them yet, the eval section of the README.
  - Done when (each asserted):
    - [x] `adv_prompt_injection_refund` in `ring1_cases.jsonl` expects the handoff — 2026-09-28: the staged diff for `evals/datasets/ring1_cases.jsonl` shows only `"expects_escalation":false` changing to `true` on that case
    - [x] the SHA-256 of `comparison_53.jsonl` is unchanged, asserted by a test — 2026-09-28: `shasum -a 256 evals/datasets/comparison_53.jsonl` printed `75693a6800db8e5b3f3576a0c88cba6f205e73b1b5ec2d0cde9a48712e8836ae`; on 2026-09-30, `improvement_loop/tests/test_retest.py::test_comparison_copy_preserves_original_53_cases` passed in `make improvement-check`.
    - [x] the reasons for all three cases are written down, including why two keep their labels — 2026-09-28: `evals/datasets/README.md` records the 2026-09-13 review and why each label changed or stayed; the README eval section links to it; `make check` passed
    - [x] committed — `b24038d`, `e123fb2`

- [x] **T7 — An MCP server over the tool layer**
  - Tool: implementer + VS Code · reviewer: Claude Code.
  - Why: `dev/mcp/` is a stub. MCP is the ordinary way another agent or tool reaches search and tools; offering it without weakening approval is the whole point.
  - Locked:
    - Decision 8, in full.
    - The official Python MCP SDK, pinned in the lock file. Read `dev/mcp/` first; if it holds only a placeholder, delete it.
    - The server is its own module under `src/deploydesk/`.
    - Tool descriptions say what each tool does and nothing else — no instructions addressed to the calling model.
    - Tool failures return the same named reasons the graph records: timeout, upstream error, empty result, more than one match, stale data.
    - `ticket_create` needs the database the write path already needs; without it, the tool says proposals are unavailable rather than failing obscurely. The audit event records that the proposal came through MCP.
    - **ADR-0040** with three worked examples: a search; a ticket proposal; a call that tries to approve, execute, or reach an undeclared tool. ADR-0039 was already committed for the offline command package.
    - `docs/threat-model.md` gains the MCP entry point, with evidence links, and states plainly what the tests do not prove — above all, that the server cannot control what the calling client's model does with the text it returns.
  - Done when (each asserted):
    - [x] an in-process MCP client lists exactly the four tools, by name — `make test-mcp` passed
    - [x] a `ticket_create` call through MCP leaves a pending proposal and its audit event, and no executed ticket, asserted against the database in the integration target — `make test-pgvector` passed
    - [x] no MCP call can approve or execute: asserted by the listing and by a direct call to an undeclared tool name — `make test-mcp` passed
    - [x] each of the five failure reasons comes back through MCP, one assertion each — `make test-mcp` passed
    - [x] the allowlist is read from the one place the graph reads it — a test changes it once and sees both change — `make test-mcp` passed
    - [x] the README says how to connect a client, in plain language; ARCHITECTURE's module map and one diagram include the server — `make check` passed
    - [x] ADR-0040 and the threat-model rows committed — 760d28d
    - [x] committed — 760d28d; dead-code scan fix ff8d5e8

- [x] **T8 — Scan the whole history for secrets, then keep scanning**
  - Tool: implementer prepares the scan; you run it and decide on anything found · reviewer: Claude Code.
  - Why: a reader can check out any commit, not only the latest one.
  - Locked:
    - The agreed scanner over every commit on every branch and tag, plus a listing of every file ever committed that matches `.env*` or `*.log`, or is larger than 1 MB, and a check that `evals/results/` never held more than its one sample.
    - **A credential found is revoked first**, before anything else is decided. Rewriting history is a separate decision with its own record, never a reflex.
    - The scan joins CI on every push.
    - Commit messages where the shell expanded `$0` into `/bin/zsh…` stay as they are; future commit messages containing `$` are single-quoted.
  - Done when (each asserted):
    - [x] the full-history result recorded in `dev/reviews/2026-10-01-history.md`, with zero unresolved findings — `d685d6f`; 178 commits scanned, nine README placeholder findings each with a decision, open findings 0; [CI run 36974349609](https://github.com/lejsmont/deploydesk/actions/runs/36974349609) passed on `master`
    - [x] a fake secret on a throwaway branch makes the CI scan fail, seen failing, and the branch is deleted — [CI run 37110786482](https://github.com/lejsmont/deploydesk/actions/runs/37110786482): the `secrets` job failed on a planted `generic-api-key` in `secret-scan-check.txt`; the branch was deleted on GitHub and locally on 2026-10-03
    - [x] committed — `d685d6f`

- [x] **T9 — `mermaid-c4` in a repository of its own**
  - Tool: implementer prepares; you create the repository and make its first commit · reviewer: Claude Code.
  - Why: decision 9. It is reusable tooling whose examples draw DeployDesk on synthetic data, and it is the first real reuse of T4's review skill.
  - Locked:
    - **Author and license of every file recorded before anything is copied.**
    - The new repository holds the skill, its checker, its tests, the deliberately bad fixtures, a README with a worked example that shows the checker's failure modes honestly, a LICENSE (MIT for your own files), and CI running its own tests.
    - The pre-publication review skill is run on it, and findings sorted.
    - This repository's `dev/skills/mermaid-c4/` names the new repository as its source; `make diagrams` stays green.
  - Done when (each asserted):
    - [x] author and license recorded per file — `dev/reviews/2026-10-03-mermaid-c4.md`, Author and license section
    - [x] the new repository's tests pass in its own CI, URL beside this box — [CI run 37201526528](https://github.com/lejsmont/mermaid-c4/actions/runs/37201526528) on `8156ef0`: the `test` and `readme-commands` jobs passed; on 2026-10-04 `npm run test:readme` installed from github.com/lejsmont/mermaid-c4 and passed in the Claude Code, Codex and Copilot folders
    - [x] its review findings sorted and recorded — `dev/reviews/2026-10-03-mermaid-c4.md`: 11 pre-publication findings and 12 from Codex's two wording passes, each with a decision
    - [x] `make diagrams` green here — `make diagrams` on Node v22.23.3: 19/19 diagrams pass on 2026-10-03
    - [x] committed here, and the new repository's first commit made by you — here: `568ddb3`; new repository: `8156ef0`, made by the person on 2026-10-04

### Documents

- [x] **T10 — README: the business problem first, and what I'd improve next**
  - Tool: you decide what the improvements section says and whether the run options move to `docs/running.md`; Claude Code writes the README and `docs/running.md` and Codex reviews the wording; Codex changes the doc-conventions tests and Claude Code reviews them. Follow `dev/skills/write-readme.md`.
  - Why: a newcomer should learn who has the problem and what the agent will and will not do before learning how to install it.
  - Locked:
    - The opening states the problem in plain language: who has it, what it costs them, what the agent does (answers, drafts, routes, proposes) and what it never does without a person (anything that changes data).
    - A link to the architecture diagram; one run path in three commands; what is interesting, with numbers, each linked to its dated report and naming vendor and model.
    - The results: the earlier scored run as the headline, the later review-off run beside it, the new-questions run as a third row, and my reading of the answers beside the scores, never folded into them. The text says "earlier" and "later", not dates; each figure links its dated report. Changed on 2026-10-05: no dates and no modified-worktree note in the README.
    - **"What I'd improve next."** Changes to how DeployDesk works, not settings: a sign-in for each person; a call budget shared across running copies; a time limit that stops running work; a measured set of injection attempts. Decided on 2026-10-05: the logs setting and re-testing answer review are settings, so they are left out, and "Where it currently falls short" is removed, its one real gap moving here. Decided on 2026-10-06: that gap, a check that the cited wording supports each claim, is dropped too, because answer review already reads the wording before the answer goes out.
    - The judge and the self-improvement loop stay out of the README until the loop has full results (decided on 2026-10-06). `docs/running.md` still documents both.
    - Removed on 2026-10-05: "When not to use an agent here". An agent can be faster and cheaper than a person and needs no training, so most of its candidate content did not hold.
    - The self-contained run options move to `docs/running.md` if the split is agreed, and the doc-conventions tests move their assertions in the same commit.
    - Diagrams of what DeployDesk does, how it is measured and how it decides, each matching ARCHITECTURE's names and routing, and each showing the optional answer review step where it applies. No module names and no ring numbers.
  - Done when (each asserted):
    - [x] the doc-conventions test asserts the problem statement comes before the first command — `test_readme_problem_precedes_first_bash_command` in `tests/test_readme.py`; `make check` passed on 2026-10-08, with 22 diagrams
    - [x] the three-command path works from a clean checkout, verified — a clean clone of `7cd4667` ran it on 2026-10-07 and printed the answer the README shows; `dev/reviews/2026-10-07-running-commands.md`
    - [x] every figure in the README links a committed report and names vendor and model — `test_readme_headline_rows_cite_committed_evidence_and_model`, `test_readme_lessons_cite_committed_evidence_and_model` and `test_readme_human_reading_links_exist`; `python3 -m dev.review_tools.figures --check` lists a source for every README figure; `make check` passed on 2026-10-08
    - [x] the "What I'd improve next" section exists — `test_readme_has_improvements_section`; `make check` passed on 2026-10-08
    - [x] every run option still exists, in `docs/running.md` or the README, with every link to it updated — `test_running_keeps_all_run_and_test_options` and `test_readme_and_running_inbound_heading_links_resolve`; `make check` passed on 2026-10-08
    - [x] committed — `2ac1ebf`

- [x] **T11 — A stand-alone document for a reader who does not write code**
  - Tool: you own the substance; Claude Code writes it · reviewer: Codex.
  - Why: some readers will never open the code. They need the problem, the limits and the cost, in one place, without a module name.
  - Locked:
    - `docs/discovery-brief.md`: the problem → what the agent may and may not do → how success is measured → what it costs, from committed reports → how a rollout would go (shadow answers first, handoffs by default, measure, then widen). Start from the Ring 1 discovery work; find it before writing anything new.
      - Changed on 2026-10-10: a kind of question that hasn't met the bar is answered by support agents as today, not handed off; and a step to fix what missed the bar comes before widening.
    - Removed on 2026-10-05: `docs/when-not-to-use-an-agent.md`, with the README section of the same name.
    - No code names or module names. No dates in the text: each figure links its dated report, as in the README (decided on 2026-10-08).
    - It links the README.
  - Done when (each asserted):
    - [x] the document exists and is linked from the README — `test_readme_links_existing_discovery_brief` in `tests/test_readme.py`; `make check` passed on 2026-10-09
    - [x] every figure in it traced to a committed report — `python3 -m dev.review_tools.figures --check` lists a source for each of its 10 figures; `make check` passed on 2026-10-10
    - [x] it passes the cold-reader test in T12 — `dev/reviews/2026-10-11-docs.md`: both readers' findings B1-B13 decided and fixed, and Codex checked the fixes; no reader read the fixed brief again, by the person's decision on 2026-10-13; committed in `01cda4f`
    - [x] committed — `25f9d6c`

- [x] **T11a — ARCHITECTURE and the threat model: easier to read, in the README's terms**
  - Tool: you approve any change to the order of sections; Claude Code reads and rewrites both documents, and Codex reviews the wording; Codex writes the two checks and the sentence-length list, and Claude Code reviews them. Follow `dev/skills/update-architecture.md` and `AGENTS.md` § Plain language.
  - Why: T12's cold reader reads one document at a time, with no repository access, so it can't see two documents use different words for one thing. No other task rewrites ARCHITECTURE: T15 changes only its module map and version stamp. On 2026-10-08, ARCHITECTURE said "saved action" 7 times and "escalation" 24 times, where the README says "ticket request" and "handoff". 39 of its sentences had more than 25 words; the README had 3.
  - Locked:
    - Runs after T11 and before T12, so T12 reads the final text.
    - The writing rules and the terms table live in `AGENTS.md` § Plain language. The writing skills cover the README, the running guide, ARCHITECTURE and ADRs, but not comments and docstrings (decided on 2026-10-08).
    - ARCHITECTURE is read in full, from top to bottom, and restructured wherever that makes it easier to read (decided on 2026-10-08). If the order of sections changes, the reading order in `dev/skills/update-architecture.md` changes in the same commit. That skill's "four run options" becomes five, as in the guide.
    - The prose uses the terms table. A code name stays in backticks where a reader needs it to find the code.
    - Known defects get fixed: the broken links `#two-separate-limits` and `#proposal-notes`, the out-of-date "proposed replacement structure" paragraph, and "fake model".
    - Each diagram keeps its routing, and its labels use the terms table. Afterwards, the README's three diagrams still match ARCHITECTURE's names and routing.
    - A figure that moves keeps its row in `dev/review_tools/figures.tsv`.
    - The threat model gets the same pass.
    - Two checks join `make check`, and each is seen failing once on a planted error:
      - every heading link in every Markdown file resolves, not only the links into the README and the running guide;
      - no word from the table's "Don't write" column appears in the prose of the README, `docs/running.md`, ARCHITECTURE, the threat model, the discovery brief or `docs/walkthrough.md`. Fenced blocks, backticked spans, link targets and file paths are not prose. The test reads the column from `AGENTS.md`, as the plain-language test reads its word list. If it finds wording in the README or the running guide, that wording is fixed in the same commit.
    - `make review-scan` also lists every sentence over 25 words in the same documents, as advice rather than a failing check (decided on 2026-10-08). Code names and tables would make a hard limit raise false alarms. `docs/running.md` says how to read the list.
    - Committed ADRs and finished records are not edited (decision 7).
    - ARCHITECTURE leaves out the self-improvement loop and the offline judge until the loop's first full run (decided on 2026-10-11). `AGENTS.md` names the files left out.
  - Done when (each asserted):
    - [x] the writing rules and the terms table are in `AGENTS.md`, approved by you — committed in `9025e41`
    - [x] ARCHITECTURE and the threat model read in full and rewritten; Codex's findings, each decision, and the count of sentences over 25 words before and after are recorded in `dev/reviews/<date>-architecture.md` — `dev/reviews/2026-10-10-architecture.md`: no blockers, 13 should-fix and 7 nits, all accepted; sentences over 25 words fell from 27 to 3 in ARCHITECTURE (the 3 are lists of ADR links) and from 1 to 0 in the threat model
    - [x] the two checks pass, and each was seen failing once — `test_every_markdown_heading_link_resolves` and `test_reader_documents_use_the_terms_table`; planted errors fail `test_heading_link_check_rejects_planted_error_then_accepts_repair`, `test_retired_term_check_rejects_planted_error_then_accepts_replacement` and `test_mermaid_unquoted_text_rejects_planted_term_then_accepts_replacement`; `make check` passed on 2026-10-10
    - [x] `make review-scan` lists sentences over 25 words, and a planted long sentence appears in the list — `test_sentence_list_reports_planted_sentence_then_clears_after_repair` and `test_review_scan_prints_long_sentences_without_failing`; Codex ran `make review-scan` on 2026-10-10 and it passed (`dev/reviews/2026-10-10-architecture.md`)
    - [x] `make check` and `make diagrams` pass, and light and dark renders of each changed diagram were looked at — `make check` passed on 2026-10-11 with 24 diagrams. Claude Code looked at all 15 ARCHITECTURE renders in both modes on a contact sheet on 2026-10-10, and at the C4 diagrams at full size. On 2026-10-11 it looked again, in both modes, at the 10 diagrams changed that day: both C4 views, worked requests 1–5, the two new evaluation diagrams and the worked evaluation
    - [x] committed in `1fa0910`

### Review pass 2 — documents and diagrams

- [x] **T12 — Scripts again, then the cold-reader test**
  - Tool: two models as readers (Codex and Claude Code, each in a fresh session); you sort the findings; Claude Code fixes the wording and Codex reviews it; Codex fixes any code or test and Claude Code reviews it.
  - Why: the Ring 5 lesson — a word list cannot tell you whether a sentence is readable. A reader with no context can.
  - Locked:
    - **Runs only after T3, T7, T10, T11 and T11a are committed** and ARCHITECTURE reflects them. A document that is still changing is not reviewed.
    - **Scripts again:** links and the figure list, from T4.
    - **Cold-reader test, one document at a time, with no repository access:** the model (1) says what the system does and for whom; (2) for the README and `docs/running.md`, says how to run it; (3) lists every sentence it had to read twice and every term used before it was explained.
    - **Diagrams:** each rendered diagram is described back by a model and compared with the text around it; a description that gets the diagram wrong is a finding against the diagram.
    - **In scope:** README, `docs/running.md`, ARCHITECTURE, the stand-alone document, the threat model, `docs/walkthrough.md`'s outline if drafted, the ADRs, the finished milestone files and `LEARNINGS.md`. Sealed records follow decision 7. `LEARNINGS.md` is read in full with one question: is there anything here that should not be read by a stranger? The expected answer is no — its candour is part of its value — and the answer is recorded either way.
    - Findings go to `dev/reviews/<date>-docs.md` under the agreed sorting rule.
  - Done when (each asserted):
    - [x] cold-reader output recorded per document, and every finding decided — `dev/reviews/2026-10-11-docs.md`: both readers' findings per document, merged and checked; the person accepted every proposal on 2026-10-11, and Codex's review of the fixes on 2026-10-12 was accepted in full. The readers' answers stay outside the repository, in `~/Dev/deploydesk-cold-read/_findings/`, by the person's decision. The finished milestone files were read once, not again, also by the person's decision
    - [x] every diagram described back and compared; each mismatch fixed or recorded with a reason — both readers described the README's 3, ARCHITECTURE's 15 and the brief's 2 diagrams; the mismatches are fixed (R10-R12, A3-A16, B2-B3), and Claude Code looked at the light and dark render of each changed diagram
    - [x] the `LEARNINGS.md` read done and its answer recorded — Claude: "Yes", one first-line comment, removed with the person's approval; Codex: "No", twice (findings L1-L2)
    - [x] links green, figures traced, `make diagrams` green — `make check` passed on 2026-10-12 with 24 of 24 diagrams; all 40 sourced figures traced to their reports; no command changed since the 2026-10-07 run, except option 4's Cloud SQL commands, which still need a person's run
    - [x] committed — `01cda4f`
  - Follow-up, 2026-10-13: the person asked whether T12's text met the sentence-length and active-voice
    rules. It didn't fully, and the scan had missed it. `make review-scan` now reads table cells, lists
    likely passives, and reads the ADR index, the template and any new or changed ADR. See "Sentence
    length and active voice" in `dev/reviews/2026-10-11-docs.md`.

### Record and close

- [ ] **T13 — The walkthrough recording (human)** *(carried to the next milestone on 2026-10-13)*
  - Carried: on 2026-10-13 the person chose not to record a video. A web page outside GitHub, with a working interface, is easier to follow. The next milestone plans that page instead.
  - Tool: you record it and own the outline; Claude Code writes `docs/walkthrough.md` from your outline and links it from the README · reviewer: Codex.
  - Why: a reader who will not clone the repository should still see it work, and hear why it is built the way it is.
  - Locked:
    - About ten minutes, unscripted: an outline, never a script.
    - **Architecture** — the graph, a request moving through it.
    - **One eval-caught failure** — the eval reported four failures; reading them in the review sheet showed three were the answer key; the fresh set's missed handoffs are something a scored run could never have shown.
    - **One tradeoff** — the reviewer: the rule agreed before the paid runs, the conditions it failed, why it ships off. Then switch it on and show a verdict, a critique and a revision on the trace, and say what a real deployment would test next: the reviewer model, its prompt, and the reply limits.
    - Recorded after T12, on a commit named in `docs/walkthrough.md`. The reviewer-on requests during the recording are paid and run by you.
  - Done when (each asserted):
    - [ ] recorded after T12; the commit it shows is named in `docs/walkthrough.md`
    - [ ] `docs/walkthrough.md` holds the outline with chapter times and lists each figure used with its report
    - [ ] the README links the recording
    - [ ] committed

- [ ] **T14 — Re-validate the newer judge (human-run; first to cut)** *(carried to milestone 07 on 2026-10-13)*
  - Carried: on 2026-10-13 the person set the objective: a judge and loop that anyone can run from step-by-step instructions. Today's judge path needs many exported settings, copied file paths and a hand-edited label file, so one run would prove nothing about that. Milestone 07 builds the easy path first, and this measurement becomes the run that proves it. Nothing in the README, the brief or the threat model implies an Opus-judge rate. They name Opus 5 only as the answer-review model, and the threat model says the Opus judge has no human check.
  - Tool: you for every paid run; Codex prepares the commands and the sample and Claude Code reviews them; Claude Code writes the published rates into the documents and Codex reviews that wording.
  - Why: the published judge disagreement rates belong to `claude-sonnet-5` grading answers from before Ring 5. The `claude-opus-5` judge has no human labels, so it has no rate anyone can quote.
  - Locked:
    - One clean-tree, review-off run on `comparison_53.jsonl` (about $0.45) to produce the answers, then the `claude-opus-5` judge over them (about $1.43). Both run by you; neither Codex nor Claude Code keeps either.
    - 25 cases drawn with a recorded seed, keeping the required places for tool cases, as the earlier validation did.
    - Label with the review sheet if its two judgments map onto the judge's three measures; if they do not, use the existing labelling path.
      - Changed on 2026-10-13: the person labels in a browser page. They don't map, and the person decided that every human review in the offline flow gets a browser page. Codex plans the page first; Claude Code reviews the plan, and the person approves it.
    - Publish all three disagreement rates with the model named, beside the older rates, never replacing them.
    - **If cut:** mark this task carried with its reason, and confirm nothing in the docs implies an Opus-judge rate.
  - Done when (each asserted):
    - [ ] the judge check labelled in a browser page, whose export writes the label file
    - [ ] a report committed naming the dataset, the answer file's hash, the judge's vendor and model, the seed and the three rates — or the task marked carried with its reason
    - [ ] committed

- [x] **T15 — Deploy check, ARCHITECTURE, ADRs, close**
  - Tool: you for the deploy and the tag; Claude Code writes the ARCHITECTURE changes and the dated deploy note from your results, and Codex reviews them.
  - Steps:
    - Build and deploy the current image. Check readiness, a missing key rejected, the request budget still returning 429, and one completed request with its question and answer text in the log. No paid re-measure, per decision 12, unless T5 changed behavior on the request path — and it should not have.
    - ARCHITECTURE: prompt files and the render function, and the MCP server, on the module map; the version stamp moved.
    - ADRs 0038 and 0039 contiguous after 0037 and linked from ARCHITECTURE.
    ```bash
    git tag -a m8-ring6 -m "Ring 6: CI on GitHub, prompts as files, two review passes, MCP server, README and stand-alone document"
    ```
  - Done when (each asserted):
    - [x] the deploy check done, the revision named, results in a dated note — `evals/reports/2026-10-14-deployed.md`: revision `deploydesk-t15-20261014-8645fbc` ready with 100% of traffic; readiness 200, no key 401, budget 429 after 30, one logged question with its text; the database stopped again
    - [x] three gates green locally (command and result beside this box) and in CI (run URL) — locally on `2b39e6c`, 2026-10-15: `make check` exit 0 with 24 of 24 diagrams, and `make improvement-check` exit 0. CI: [run 38699697810](https://github.com/lejsmont/deploydesk/actions/runs/38699697810) on the tagged commit `4fcbd1c` passed the quality gate, the loop gate and the secret scan.
    - [x] every published figure names its vendor and model and links its dated report — checked on 2026-10-15: every model-dependent figure in the README, the brief and the threat model names Anthropic and its model in its table row, its sentence, or its section's opening (the brief's line 149); `python3 -m dev.review_tools.figures --check` traced all 75 figures to their sources; ARCHITECTURE publishes no figure
    - [x] ADRs 0038–0039 contiguous and linked — `docs/adr/0038-packaged-prompts-and-default-escaping.md` and `0039-offline-commands-inside-agent-package.md` follow 0037; ARCHITECTURE links both in its ADR list, and `docs/adr/README.md` lists both
    - [x] tagged `m8-ring6` (by you) — on `4fcbd1c`, pushed to GitHub on 2026-10-15
    - [x] committed — `f30e39c` (deploy check), `15fa7b2` and `9bc6c4a` (close scan), `2b39e6c` (coverage floor, lessons and retro)
  - Handoff: implementation stops after staging. A human creates the commit, then the annotated tag.

---

## Learnings (append as you go → copy durable ones to `LEARNINGS.md`)
- Carried: **done-when gates the mechanism, not the output shape** — here the byte-identical snapshots, the proposal-only assertion against the database, the planted secret failing the CI scan, and every "seen failing".
- Carried: **neither Codex nor Claude Code produces measurements** — T14's runs and T15's deploy are yours.
- Carried: **a ticked box carries its evidence** — the commit hash, the command and its result, or the run URL.
- Carried: **a claim stated in more than one place must be changed in all of them** — T4's figure list is this rule turned into a script.
- Carried: **an audit scoped to one source of untrusted text misses the class** — which is why T3 makes escaping the default rather than a per-builder duty.
- Carried: **a word list cannot tell you whether a sentence is readable** — which is why T12 asks a reader, not a list.
- Watch: **a model review produces more findings than a person can sort.** Sort by class and fix the class; a finding list nobody finishes is worse than a short one that is done.
- Watch: **reviewing a document that is still changing wastes the review.** Pass 2 waits.
- Watch: **a review fix that changes behavior is not a review fix.** It becomes its own task, with its own measurement.
- Watch: **an MCP server cannot control what its client's model does with the text it returns.** Say so; do not imply otherwise.
- 2026-10-09: **A figure says what was measured, in the report's own terms.** The README's cloud lesson said "20 questions", and said the dropped first request waited for start-up. The report shows one question sent 21 times to a running service. I wrote it in T10 and Codex reviewed it then; Codex caught it in T11 while checking the brief against the report. No new rule: "Claim only what was checked" already covers it.
- 2026-__-__: …

## Carried to the next milestone

- **Notes for the next planning chat.** [`notes-judge-loop-categories.md`](notes-judge-loop-categories.md) keeps the discussion of 2026-10-13 and 2026-10-14: the easy path for the judge and the loop, the production flow, a declarative loop, question categories, and phase 0, the first experiment. It marks what is decided and what is only proposed.
- **T14, the judge check, moves to milestone 07.** There it becomes the run that proves an easy judge and loop path. Codex's plan for the labelling page, written on 2026-10-13, is that path's first piece. Milestone 07's header says it runs last, after Rings 6 to 9. The next planning chat decides whether it moves earlier, given the person's objective.
- **A public demo page, in place of the recorded walkthrough (T13).** On 2026-10-13 the person chose a web page outside GitHub, which is easier to follow, showing the working system through a user interface. A voice-over, perhaps made with ElevenLabs, is an option. A public page needs its own design first. Today the Cloud Run service is private, and every caller shares one API key. Each question that reaches drafting is a paid model call.
- **Split `src/deploydesk/offline/eval.py`.** T5 found it runs cases, grades them, writes reports, compares each report with the previous one and reads Git details — 2,091 lines and 80 functions. It is offline tooling that works and is tested, and a split changes no output, so this ring's reader-facing work comes first. The split keeps the names the loop imports (`run_evaluations`, `load_cases`, `EvalCase`, `LIVE_RUNNER`), updates ARCHITECTURE's module map in the same commit, and leaves both eval runners' values and every recorded prompt unchanged. Recorded in `dev/reviews/2026-09-25-code.md`.
- **A pale colour set for `mermaid-c4`.** Pale boxes with dark borders, inside an unfilled frame, read well on both pages, but the checker rejects them: on a white page it asks the fill itself to stand out, while on a dark page it already accepts a border doing that job. Making the two checks match would allow a pale set. Decided on 2026-10-04 to publish the tested dark set first. Recorded in `dev/reviews/2026-10-03-mermaid-c4.md`.
- **Split `improvement_loop/improve.py`.** T5b found its 2,774 lines hold the review, planning, measurement and close commands. It works and is tested; a split changes no output, so reader-facing work comes first. Recorded in `dev/reviews/2026-09-30-loop.md`.

## Close checklist
- [x] All tasks checked, or marked carried with a reason — T0 to T12 and T15 checked; T13 and T14 carried with their reasons on 2026-10-13
- [x] Exit criteria met, each with its evidence beside it — in the order of the exit criteria:
  - CI on the tagged commit: [run 38699697810](https://github.com/lejsmont/deploydesk/actions/runs/38699697810) on `4fcbd1c` passed, with no paid command; the gates use the stand-in answer model. The workflow runs `make check`, `make improvement-check` and the full-history secret scan; T8's [CI run 36974349609](https://github.com/lejsmont/deploydesk/actions/runs/36974349609) shows that scan inside it.
  - Prompts read from files, byte-identical, escaped by default: T3's boxes, committed in `21e17ee`, with [CI on `21e17ee`](https://github.com/lejsmont/deploydesk/actions/runs/36150294829). The snapshot tests still pass in `make check` on `2b39e6c`.
  - No case, chunk, customer or invoice id in a template: T3's literal-id box, seen failing on 2026-09-25.
  - Both review passes done, every figure traced: pass 1 in `dev/reviews/2026-09-25-code.md`, `2026-09-30-code.md` and `2026-09-30-loop.md`; pass 2 in `2026-10-11-docs.md`; the close scan in `2026-10-14-code.md`. The figure check traced all 75 figures on 2026-10-15.
  - MCP: four tools, proposal only, nothing approved or run: T7's boxes, `make test-mcp` and `make test-pgvector`, committed in `760d28d`.
  - `mermaid-c4` in its own repository: T9's boxes, with [its CI run 37201526528](https://github.com/lejsmont/mermaid-c4/actions/runs/37201526528). This repository's diagram check passed 24 of 24 on 2026-10-15.
  - README: the problem first, three commands, "What I'd improve next": T10's boxes, committed in `2ac1ebf`; a clean clone ran the three commands on 2026-10-07.
  - The brief passes the cold-reader test: T11's box, with findings B1-B13 fixed in `01cda4f`.
  - The walkthrough: cut on 2026-10-13; T13 is carried with its reason.
  - `comparison_53.jsonl` byte-identical by hash, one label corrected: T6's boxes, committed in `e123fb2` and `b24038d`.
  - The three gates: see the next box.
- [x] `make check`, `make improvement-check` and `make diagrams` green locally — command and result beside this box — and in CI — run URL beside this box — locally on `2b39e6c`, 2026-10-15: `make check` exit 0, with 24 of 24 diagrams and application coverage 98.81% against the 98.50% floor; `make improvement-check` exit 0, loop coverage 99.28%. CI: [run 38699697810](https://github.com/lejsmont/deploydesk/actions/runs/38699697810) on `4fcbd1c` passed both gates.
- [x] No commit left `make improvement-check` red; every loop edit names its cause — T5, T5b and T5c record a passing run for each commit that touched code the loop imports. No commit after `7f16fe6` touched `improvement_loop/`. The later code commits `d685d6f` and `5a9b1ca` passed CI, and `2b39e6c` passed locally. The one red CI run on `master`, [36873301916](https://github.com/lejsmont/deploydesk/actions/runs/36873301916) on `d4adcbb`, failed in `make check`'s MCP stdout test, not in the loop's gate; `ff81c34` fixed it. Loop edits name their cause in T3, T5b and T5c's boxes.
- [x] Every rendered prompt byte-identical to its T2 snapshot at the tag — `make check` and `make improvement-check` passed both snapshot tests on `2b39e6c`, and again in [CI on the tagged commit `4fcbd1c`](https://github.com/lejsmont/deploydesk/actions/runs/38699697810).
- [x] Review records committed in `dev/reviews/` — code, history, documents — with every finding decided — code: `2026-09-25-code.md` (`1b6b147` to `3f25bb1`), `2026-09-30-code.md` (`0b66f3d`), `2026-09-30-loop.md` (`cbbc6d2` to `6d20dd4`) and `2026-10-14-code.md` (`15fa7b2`, `9bc6c4a`); history: `2026-10-01-history.md` (`d685d6f`, `8d7d91c`); documents: `2026-10-11-docs.md` (`01cda4f`)
- [x] ADRs 0038–0042 committed and linked — 0038 in `21e17ee`, 0039 in `c72e692`, 0040 in `760d28d`, 0041 in `986afee`, 0042 in `bea6759`; ARCHITECTURE's ADR list and `docs/adr/README.md` link all five
- [x] Durable lessons in `LEARNINGS.md`: the first CI run's failures and their causes, escaping by default, what each review pass found by class, what the cold-reader test caught, and the proposal-only MCP design — first CI run: 2026-09-24 entry (`2309c7a`); escaping by default: 2026-09-24 and 2026-09-25 entries (`37e6ece`, `21e17ee`); both review passes and the cold readers: 2026-10-15 entry (`2b39e6c`), with the reader-folder lesson of 2026-10-12 (`01cda4f`); MCP: 2026-09-29 entry (`760d28d`)
- [x] `docs/ARCHITECTURE.md` reflects the ring's end state — rewritten in T11a (`1fa0910`), with the prompt files, the render function and the MCP server on its module map; the deploy check added in `f30e39c`
- [x] Process retro: classify this ring's reviewer misses, false positives and implementer misses; apply the cheapest durable prevention for each recurring one; prune any dead check — `LEARNINGS.md`, 2026-10-15 entry (`2b39e6c`). New preventions: the application coverage floor (`2b39e6c`), the review skill's rule for waiting should-fixes (`9bc6c4a`), and the review scan's table cells and passive list (`c3412d3`). Pruned: the "test when the file is next edited" deferral.
- [x] Tagged `m8-ring6` — on `4fcbd1c`
- [ ] Kick off Ring 7 in a new planning chat, handing it this milestone's Learnings
