# Architecture wording review — 2026-10-10

Codex read ARCHITECTURE and the threat model in full, including their diagrams.
The review also covered changed README, running-guide and architecture-skill lines, and the plain-language test's module docstring.
Claims were compared with the current source, tests and linked measurement reports.
The rules used were AGENTS.md's terms table, sentence limits and “Claim only what was checked.”

No requested document was edited. No commit was created. Every finding below awaits a person's decision.
Claude Code still needs to review the code changes.

## Checks and counts

- `make check`: passed, including all 24 diagrams.
- `make review-scan`: passed; no unused-code or similar-code candidates; DeployDesk coverage 96%, loop coverage 99%.
- The terms check passes for all five existing reader documents, including ARCHITECTURE. The optional walkthrough is absent and skipped.
- Eight planted Mermaid errors failed against the old reader, then passed after the fix.
  Each fixture also checks that replacing the retired term passes.
- A separate fixture confirms that diagram ids, comments and code names stay out of the terms check.
- The graph tests retain their comparisons with the compiled graph and the five worked request paths.

The sentence counts below use the same reader as `make review-scan`, comparing HEAD with the current checkout.
They omit tables, headings and fenced blocks. They count a bold lead-in as a separate sentence.

| File | HEAD | Current checkout |
| --- | --- | --- |
| `docs/ARCHITECTURE.md` | 27 | 3 |
| `docs/threat-model.md` | 1 | 0 |

The three current ARCHITECTURE entries are ADR link lists, at lines 1441, 1448 and 1456.
They contain 28, 33 and 33 words. They are lists rather than prose sentences; a person should read the advisory output accordingly.
The complete scan also lists README line 274, discovery-brief line 186 and running-guide line 788.
The first two sentences were outside this review's changed-line scope.

## Blocker

None found.

## Should-fix

- **S1 — `docs/ARCHITECTURE.md:89`:** “The same answering code” incorrectly includes MCP; `mcp_server.py:74–119` calls search, reads and ticket persistence directly.
  Suggested wording: “Options 1–4 run the answer graph. A local MCP client calls policy search and account tools directly.”
- **S2 — `docs/ARCHITECTURE.md:91`:** “Only the relevant ones” promises relevance that ranking and citation-id checks do not establish.
  Suggested wording: “The documents are split into short passages. Search selects the highest-ranked passages for each question; they can still be irrelevant.”
- **S3 — `docs/ARCHITECTURE.md:106`:** The time check admits calls using configured allowances; `request_calls.py:79–99` cannot guarantee that a call finishes before the deadline.
  Suggested wording: “Before each model call, DeployDesk checks that its timeout and retry allowance fit the remaining request time.”
- **S4 — `docs/ARCHITECTURE.md:107`:** Logs contain passage ids and look-up outcomes, rather than passage text or account results; see `obs.py:43–44` and `obs.py:83–86`.
  Suggested wording: “Structured logs record passage ids, look-up names and outcomes, retries, final decisions and timings.”
- **S5 — `docs/ARCHITECTURE.md:468`:** A decline can follow a deadline or a rejected revision, with evidence present; the surrounding graph already shows those routes.
  Suggested wording: “Record why DeployDesk cannot return a checked answer, then decline.”
- **S6 — `docs/ARCHITECTURE.md:824`:** History events do not each contain action, person and result; creation stores action, while approval stores person and result.
  Suggested wording: “Creation records the action. Approval and rejection record the supplied billing specialist name and result. Execution also records the ticket result.”
- **S7 — `docs/ARCHITECTURE.md:1193`:** The summary requirement belongs to HTTP readiness; the loader also permits plain passages or another checked summary file.
  Suggested wording: “PostgreSQL readiness with the bge-small search model also requires the adopted summary file’s current hash.”
- **S8 — `docs/ARCHITECTURE.md:1356`:** The module row calls review rejection a handoff, while the worked graph and `answer.py:1204–1212` route it to a decline.
  Suggested wording: “Its review step accepts a checked draft, or sends it to one revision, more evidence, or a decline.”
  The matching assertion in `tests/test_architecture_doc.py:411` must then expect “decline” instead of “handoff”; this review leaves both unchanged.
- **S9 — `docs/ARCHITECTURE.md:1383`:** “Both use the same paid answering path” includes scored runs that use no paid model; see `offline/eval.py:1230–1250`.
  Suggested wording: “Unscored questions use the paid runner and the same index checks. Scored runs also support the stand-in answer model and baseline.”
- **S10 — `docs/ARCHITECTURE.md:1474`:** “Answer reviewer” and “local-embedding search” depart from the terms table.
  Suggested wording: “It includes request time checks, model-call accounting, optional answer review and its revision routes, saved review evidence, and the deployed bge-small search path.”
- **S11 — `tests/test_plain_language.py:1`:** “Every file” overstates the check; `_checked_markdown()` and the Python folder list restrict which files it reads.
  Suggested wording: “Check the Markdown returned by `_checked_markdown()` and Python prose in `src/`, `tests/` and `improvement_loop/`. Check reader documents against the terms table.”
- **S12 — `tests/test_plain_language.py:7`:** The Mermaid description now omits the unquoted text added by this fix.
  Suggested wording: “The terms check also reads Mermaid titles, descriptions, messages, aliases and quoted labels.”
- **S13 — `tests/test_plain_language.py:10`:** “Two records” omits the finished task guides skipped through `SEALED_MILESTONES`.
  Suggested wording: “The category-word check skips sealed ADRs, finished task guides and old learning entries named by the constants below.”

## Nit

- **N1 — `docs/threat-model.md:25`:** The first mention of `ingest` does not distinguish the loop command from the policy loader.
  Suggested wording: “The loop’s `ingest` command runs the implementer’s source and tests with `make check` before a person reads the diff.”
- **N2 — `docs/ARCHITECTURE.md:1360`:** The provider-registry sentence has 26 words, including its code names.
  Suggested wording: “Owns the `anthropic` and `openai` provider registry behind `LLMClient`, and extracts JSON from replies. The listed callers build clients through it.”
  Keep the five caller links with the second sentence.
- **N3 — `docs/ARCHITECTURE.md:1389`:** The summary-writer sentence has 28 words.
  Suggested wording: “After a person confirms, it asks the configured model for one line per passage. It saves calls for restarting and replaces the final file only when all succeed.”
- **N4 — `docs/running.md:788`:** The terms-check sentence has 28 words.
  Suggested wording: “They check the README, this guide, ARCHITECTURE, the threat model and the brief against AGENTS.md’s terms table. Its ‘Don’t write’ column names the retired terms.”
- **N5 — `dev/skills/update-architecture.md:35`:** Steps at lines 35, 36, 49 and 51 exceed the 20-word instruction limit.
  Suggested wording: “Say what the page covers and who it is for. Walk through one question in the README’s terms.”
  Then: “Explain RAG and the answer graph in everyday language. Say what approving a ticket request does in this demo.”
  For line 49: “Compare the five run options in a table. Explain each option’s purpose, request path, data and access in short bullets.”
  For line 51: “Separate the calling method, hosting, search store and search model.”
- **N6 — `dev/skills/update-architecture.md:40`:** The table instruction has 22 words and requires every reader term, including terms with no code name.
  Suggested wording: “Add a table explaining code names that differ from reader terms.”
- **N7 — `tests/test_plain_language.py:4`:** The word-list sentence has 35 words and uses an absolute drift claim.
  Suggested wording: “The tests read the word list and terms table from AGENTS.md’s Plain language section. That section defines both lists.”

No finding arose from the changed README wording. The diagram routes match the tested graph and worked paths.
The claims at S1, S5 and S8 need wording aligned with the diagrams already present.

## Decisions

Claude Code checked each finding against the code named in it, then applied it on 2026-10-10.

| Finding | Decision | What changed |
| --- | --- | --- |
| S1 | Accepted | The "Five ways to run it" row says that options 1–4 run the answer graph, and that an MCP client calls search and the account tools directly. |
| S2 | Accepted | The "Small passages" row says that search picks the highest-ranked passages, and that one can still be irrelevant. |
| S3 | Accepted | The time-check row says that DeployDesk checks that a call's timeout and retries fit in the time left. |
| S4 | Accepted | The traces row says that logs hold passage ids and look-up names and outcomes. |
| S5 | Accepted, extended | The `abstain` row records why no checked answer can go out. `_abstention_answer` in `answer.py` always points the question to a billing specialist, so the row says that too. The decline row in "Words and code names" now covers declines after a deadline or a rejected review, not only missing evidence. |
| S6 | Accepted | The history bullet says which event records the action, the name and the ticket. |
| S7 | Accepted | The summary-hash requirement is described as part of the PostgreSQL readiness check. |
| S8 | Accepted, reworded | The `answer.py` row says "a decline with a handoff". A decline's reply always names a billing specialist, and it sets the handoff flag, so both words are true. The test's "handoff" assertion stays as it is. |
| S9 | Accepted | The `eval.py` row separates unscored questions, which use the paid runner, from scored runs, which can also use the stand-in answer model or the baseline. |
| S10 | Accepted | The version section says "optional answer review" and "bge-small search path". Its pinned sentences are unchanged. |
| S11, S12, S13, N7 | Accepted | The module docstring of `tests/test_plain_language.py` names what each check reads, lists the Mermaid text read, and names all three kinds of sealed record. |
| N1 | Accepted | The threat model names "the loop's `ingest` command". |
| N2, N3 | Accepted | The `llm.py` and `chunk_summaries.py` rows are split into shorter sentences. |
| N4 | Accepted | The running guide's terms-check sentence is split in two. |
| N5, N6 | Accepted | The steps in `dev/skills/update-architecture.md` at items 1, 2, 3 and 6 are split into instructions of at most 20 words. The table is asked for only where a code name differs. |

Claude Code also reviewed the code changes: the Mermaid reader in `dev/review_tools/markdown.py`,
its eight planted-error tests, and the updates to `tests/test_architecture_doc.py`,
`tests/test_container.py` and `tests/test_readme.py`. It found nothing to change.

## After the review

The person asked for "Features at a glance" to list the features that set DeployDesk apart,
rather than every function. Claude Code replaced the 35-row table with ten rows, each with a
longer description and a link.

Codex then reviewed the new table, the "Prefer current policy" bullet and the skill's item 3. It
found no blockers, 9 should-fix findings and 5 nits, and none for the skill. Claude Code checked
each against the code, and accepted all 14:

- **Ticket requests:** only wording that matches `STATE_CHANGING_PATTERNS` is saved before a model
  call. Other wording reaches the model, which can't make the change. Testing the patterns showed
  that "please refund" doesn't match, so the example is now "please issue a refund".
- **Look-ups:** an id selects a look-up only together with an account or invoice word.
- **Search:** `_plan_node` checks whether search has run, not whether it found a passage.
- **Citations:** declines, handoffs and ticket-request replies can have no citation, so the row is
  now "Answers show their sources".
- **Retries:** another search happens only while the limits allow it.
- **Replaced passages:** they move after every passage that hasn't been replaced, keeping their
  own order. One drops out of the answer window only when at least eight passages come before it.
- **Measuring:** answers and reports are saved with `--report`. The review page and the labelling
  worksheet are separate steps. Only the reports and decisions behind published numbers are
  committed.
- **Logs:** the HTTP request log, not the trace, records the time taken.
- **Wording:** "in seconds" is gone, and the 29-word sentence is split.

On 2026-10-11 the person asked for "Answering a question" to walk through the graph box by box,
because it explained the same routes from several angles. Claude Code replaced the reading
bullets, the step table, "Rules behind those steps" and "Request limits" with one walk-through.
Each box says what it does, lists each next box with the conditions that lead there, and names the
functions that do the work. Each rule and limit appears once, in the box that applies it. The
"Answer review" section moved into the `review` box, and the call counts moved to "Returned data
and logs". The `plan` box now says that the planner checks only which records were read and
whether a search has run; it doesn't judge the evidence. Every claim was checked against `answer.py`,
`request_calls.py`, `tools.py`, `obs.py` and the `/query` route. The architecture skill's item 8
and its graph bullets now ask for this shape.

Codex updated the two tests in `tests/test_architecture_doc.py` that read the old step table. The
route test now reads each box's "Where it goes" list and requires a "- `<destination>`:" line for
every compiled route. It fails when the gate's "- `plan`:" line is removed. `make check` passed
afterwards, with 24 of 24 diagrams.

The `plan` box also says how rule 1 recognizes an id: by its `cus_` or `inv_` prefix, together
with a word from a fixed list. That word can appear inside a longer word, so "explanation"
counts as "plan". Claude Code checked both with `select_tool_calls`.

On 2026-10-11 the person also decided four things:

- **Crash wording:** the ticket section now says what a crash does today, and what a real ticket
  system would add. `PostgresProposalStore.approve` was checked: the template ticket is built
  inside the approval's database transaction.
- **Worked requests:** each diagram shows who asks. Requests 1 and 2 come from a support agent, and
  requests 3 and 4 from a developer running a Python test. In request 5, a support agent asks and a
  billing specialist approves.
- **MCP:** the section on a local MCP client saving a ticket request is removed. The Level 2
  diagram and the run options still cover the MCP server.
- **Loop and judge:** ARCHITECTURE leaves out the self-improvement loop and the offline judge until
  the loop's first full run. The text is deleted, and Git history keeps it. "Running evaluations"
  keeps the runners, `--adjudicate`, what a run saves and the offline review page. Every ADR link
  stays. AGENTS.md, the architecture skill and `LEARNINGS.md` record the exemption.

The person then asked for pictures in place of the evaluation bullets. "Running evaluations" now
opens with a diagram of one run, in six numbered steps, each explained below it. A second diagram
shows how saved answers reach the offline review page, including `--adjudicate`. Claude Code
checked each step against `offline/eval.py`. It looked at both diagrams in light and dark renders.
