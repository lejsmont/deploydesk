# AGENTS.md — DeployDesk

## Repository conventions
- Only use commands actually defined in this repo (pyproject / Makefile / `docs/running.md`).
  Don't invent build/lint/run commands; if a needed one is missing, add it to the
  Makefile/pyproject (and `docs/running.md`) rather than fabricating an invocation — or say so.
- Canonical layout: `src/deploydesk/` (request code, shared helpers, and `offline/` commands) ·
  `src/*.py` (stable command shims) · `tests/` mirroring `src/` (pytest) ·
  `improvement_loop/` (the coding-agent loop, parked: CI doesn't run it and no test keeps it
  working; its modules, `tests/`, and `data/loop/` + `data/proposals/` +
  `data/regression_cases.jsonl`) · `prompt_loop/` (the prompt loop, which may edit only the
  prompt files: its modules and `tests/`) ·
  `evals/datasets/*.jsonl` + `evals/reports/` · `dev/` (skills, milestones, prompts/,
  review_tools/, reviews/) ·
  `docs/` (ARCHITECTURE.md, adr/, threat-model.md).
  `deploydesk` never imports `improvement_loop` or `prompt_loop`; both loops reuse `deploydesk`,
  and `prompt_loop` never imports `improvement_loop`. See ADR-0028 and ADR-0043.
- `AGENTS.md` — single source of truth (architecture, standards, review checklist).
  Tool-specific agent files (e.g. `CLAUDE.md`) stay thin: import this file and add only
  their tool-specific role. Never duplicate AGENTS.md content into them.
- `LEARNINGS.md` — decision log; append new entries at the bottom, never edit or delete old ones.
  Read before planning, update after non-trivial changes. Engineering decisions only.
- `dev/skills/*.md` — tool-agnostic procedures (review-pr, write-tests, security-audit, eval-runner); load on demand.
- `dev/milestones/` — current milestone task guide(s).
- `docs/adr/` — architecture decision records + ADR template.

## Commands
Python project. Canonical commands are Makefile targets (backed by pyproject config);
they live here, never in tool-specific agent files.
- `make check` — the quality gate: Python lock check + lint (**ruff**) + type-check (**mypy**) + tests (**pytest**)
  with a 98.50% floor on statement coverage of `src/deploydesk/` and `prompt_loop/` + diagrams.
- `make test` · `make lint` · `make typecheck` · `make diagrams` — the individual steps.
- `make lock` updates `uv.lock`; `make lock-check` checks it against `pyproject.toml`.
- `make secrets-scan` scans every commit on every local branch and tag; `make history-scan` runs it and lists committed `.env*`, `*.log`, large blobs, and `evals/results/` paths.
- `make review-scan` — advisory review: unused code, similar code, untested lines, sentences over
  25 words and likely passives.
  Run it before each milestone's close tag and before anyone makes a repository public;
  record decisions in `dev/reviews/<date>-code.md` following
  `dev/skills/pre-publication-review.md`.
The gate must be defined in the Makefile and pass on every change (see Definition of done).

## Project
DeployDesk: an enterprise support-ops agent built as one concrete vertical — a
fictional B2B SaaS billing/subscription support desk — on PUBLIC/synthetic data.
RAG + tools + evals + observability + limited autonomy (any action that changes an
account waits for human approval, and every action is written to the audit log) + a
self-improvement loop that also stops at a human. A reusable engine sits underneath
but is infrastructure, not the headline — lead with the customer problem, baseline
metrics, and failure modes. Portfolio-grade.

## Architecture (target end-state — built incrementally in rings)
Target: FastAPI service → LangGraph agent (Planner → Executor → Validator) → tools
(doc-search via RAG, ticket-create, escalation) → Langfuse traces. See
/docs/ARCHITECTURE.md.
This is the destination, not the starting point. Adopt each piece of infrastructure
only in the ring that introduces it; follow the current `dev/milestones/` file for
what is in scope now, and do NOT pull forward later-ring technology (orchestration
framework, served/managed vector store, deployment) before its ring — early rings
use the simplest implementation of the *specified behavior*, not a simpler behavior. Read /LEARNINGS.md before planning any change.

## Decision records (ADRs)
When a task makes an architectural choice a public reader would question — a stack pick,
a pattern, a deliberate non-obvious tradeoff — add a short ADR in `docs/adr/`
(NNNN-title.md). Bar: would a skeptical senior engineer raise an eyebrow? If there was no
real alternative, skip it. Nobody rewrites a committed ADR — when a decision changes, add a
new ADR that supersedes the old one (don't edit the original). Follow
`dev/skills/write-adr.md` for the sections, the worked example, and how to write them. Keep
the *why* here, not in ARCHITECTURE.md (owns structure) or LEARNINGS.md (private working
log); link to the ADR from both.

## How to work (compound loop)
1. PLAN: read the codebase + /LEARNINGS.md + relevant best practices; produce a
   written plan for human review before coding.
2. WORK: implement to the plan; write tests alongside.
3. MODEL REVIEW: a different LLM reviews the diff independently for bugs,
   missing tests, overengineering, security issues, and maintainability.
4. HUMAN REVIEW: human arbitrates the reviewer feedback and approves only
   useful changes. This arbitration is also the *signal* for step 5.
5. COMPOUND: improve the loop, not just the record. Step-4 arbitration is the signal —
   reviewer *miss* (human caught what review didn't), reviewer *false-positive* (human
   overrode a finding as noise), or implementer *miss* (human fixed an implementer error);
   a bug that escapes to a later ring is a miss for everyone who saw it. Anyone may propose
   a fix, and the reviewer especially should — finding gaps is its job, so it proposes changes
   in any file, not only its own checklist. Land each fix where the cheapest *durable prevention*
   lives, preferring upstream over more detection:
     1. AUTOMATE — a test, a ruff/mypy rule, or a `make check`/CI gate. Nothing to remember;
        strongest fix. Prefer it even when the reviewer caught the miss — a gate can't be missed.
     2. FIX THE SOURCE — one positive-obligation rule (assert a required presence, not "don't
        do X") in the instructions the implementer reads (engineering standards / `write-tests` /
        `security-audit`) so the error isn't produced in the first place.
     3. ADD A REVIEWER CHECK (review checklist / `review-pr.md`) only when prevention isn't
        feasible — a check is one more thing that can itself be missed.
     4. LOG a one-off in /LEARNINGS.md, no rule.
   A reviewer miss can't be self-diagnosed — if the reviewer could catch it, it wouldn't have
   missed it — so the human proposes the fix there. Anti-bloat gate: a new rule needs evidence
   of a real miss it would have caught; a false-positive gets a rule REMOVED or softened, not
   added; prune dead checks so net instruction length stays roughly flat. Human approves every
   instruction change; a rule set that only grows degrades the agents as surely as missing rules do.

## Tools we work in
Use VS Code as the stable development environment. Use AI tools through VS Code
extensions or the integrated terminal. Do not switch IDEs casually.

## Engineering standards (enforce these on every change)
- Pragmatic Programmer: DRY, orthogonality/decoupling, tracer-bullet increments,
  no broken windows, prototype before committing to a design.
- Clean Code (the durable parts): meaningful names; small, single-purpose units;
  tests first-class (F.I.R.S.T.); every module owns one clear job. Do NOT cargo-cult
  function-length dogma or "comments are always failure."
- Comments & docstrings (Pragmatic Programmer stance): explain *why*, never *what*.
  - Every module and every public function/class gets a docstring: purpose, contract
    (args / returns / raises), and any non-obvious assumption (units, ranges, ordering).
  - Add an inline comment wherever a decision is non-obvious — a tradeoff, a workaround,
    a deviation from the obvious approach, or a subtle edge case. Prefix rationale with `# why:`.
  - DRY applies to comments: never restate the code. A redundant or stale comment is worse
    than none — omit it.
- Which things exist is data; the rule over them is code. Names of corpus documents, eval cases,
  and fixture ids used by `src/` are read from data at run time; a reviewed code list may
  name the data file it reads.
  Decide where a fact belongs by asking three questions:
  1. Who owns it, and would changing it need an engineer?
  2. Does it already exist somewhere else?
  3. When the tenth case arrives, is that a data edit or another source edit?
  One more source edit for each new case is the defect.
- A list stays in code when adding an item must be reviewed. Changing that list needs a reviewed
  diff and a test.
- A done-when that names a metric also requires the rule to name no case id and no document from
  the eval set.
- Every numeric constant in `src/` carries a `# why:` comment naming what must be re-measured to
  change it.
- Type hints where they aid clarity (enforced by mypy). No notebook-only code in the flagship.
- A person reviews saved model output on a browser page, never by editing a data file. The page
  shows the evidence beside the choices, and its choices reach the data file only through code
  that checks them.

## Plain language (every file)
Binds everything written here: `README.md`, `docs/`, `dev/`, `AGENTS.md`, `LEARNINGS.md`, and
every docstring and comment in `src/`, `improvement_loop/`, `prompt_loop/` and `tests/`. No file
is exempt. The rules for writing for a reader live in `dev/skills/write-for-readers.md`; this
section keeps the word list, the terms table and the rule for printed counts. Where an older
wording rule in another file conflicts with the skill, the skill wins, except over the terms table.
- **Name the concrete thing, never the category word standing in for it:** *bounded, idempotent,
  fail closed, seam, boundary, surface, provenance, deterministic, discriminating, attributable,
  governed, immutable, predicate, entailment, typed abstention, replace-on-ingest, append-only*.
  Say "at most three look-ups", "safe to run twice", "stops instead of guessing", "the history
  can't be edited afterwards".
- **A count comes after a label.** In a line a command prints, or on a page, write
  "Answers saved: 3.", not "Saved 3 answers." Then a count of 1 reads correctly.
- **One term for one thing.** Use the term from the table below every time, in full, never a
  synonym. A shortened term is a synonym: "edit" for "prompt edit", "judge" for "judge model".
  To a reader, the short word already means something else. A comment or docstring may use the
  code's own name. A document puts the code name in backticks and explains it the first time.
  Use "answer" only for a reply to a question.
- `tests/test_plain_language.py` enforces this and reads the italic list above, so that list is
  the only place the words are defined. Wording written before this rule is sealed rather than
  exempt, because it lives in records nobody may rewrite: ADRs 0001-0012, `LEARNINGS.md` from
  the "Persisted trace schemas" entry downwards, and the finished Ring 1-3 task guides. Each
  seal is a named constant in that test. Everything written after them is checked.

| Term | What it means | Don't write | Code name |
| --- | --- | --- | --- |
| DeployDesk | The system that answers billing questions | the agent | `deploydesk` |
| support agent | The person who asks DeployDesk a customer's question | | |
| billing specialist | The person who answers a handed-off question, and who approves or rejects a ticket request | billing operator, approver | `actor` |
| ticket request | A request to create a ticket, saved until a billing specialist decides | saved action, pending action, proposal | `proposal`, `/proposals/` |
| handoff, hand off | DeployDesk says a billing specialist must answer, and why | escalation, escalate | `needs_escalation` |
| decline | DeployDesk says it can't answer: it found no evidence, ran out of time before a model call, or answer review didn't accept a draft and no try remains. A decline also sets the handoff flag. | abstain, abstention | the `abstain` step |
| answer model | The language model that drafts each answer | | `DEPLOYDESK_LLM_MODEL` |
| answer review | The optional step where the answer-review model reads a draft before it goes out | | the `review` step, `reviewer.py` |
| answer-review model | The second language model, used only in answer review | the reviewer, reviewer model | `REVIEWER_MODEL` |
| question set | The questions DeployDesk is scored on, each with its answer key | dataset, eval set | `evals/datasets/`, `--dataset` |
| question | One entry in a question set | | `case`, `case_id` |
| answer key | What a good answer to one question must do: its documents, its handoff, its look-ups | expected answer | `expected_docs`, `expected_chunk_ids`, `expects_escalation`, `expected_tool_names` |
| judge model | The language model that grades saved answers | grader | `judge`, `JUDGE_MODEL` |
| label | A person's own grade for one saved answer, used to check the judge model | | |
| stand-in answer model | A test replacement for the answer model, with replies chosen in advance. A test may use a wrong reply to check how DeployDesk handles it. | stand-in model, fake model | |
| offline fallback | The comparison point for DeployDesk's scores. From the retrieved chunks, it copies at most 4 sentences: those that share the most words with the question. It calls no language model, so it is free and works offline | baseline | `baseline_extract`, `--baseline` |
| chunk | One piece of a policy document, stored in the search index. The search returns chunks, and the answer model reads them as its evidence | passage | `chunk`, `chunk_id` |
| bge-small search model | A small open model that turns text into numbers, so that chunks with a similar meaning can be found | real search model, local search model, local embedding model | `EMBEDDINGS=local`, `BAAI/bge-small-en-v1.5` |
| hash search model | Turns each word into numbers with a hash function, so it matches words, not meanings; free and fast, for tests | stand-in search model | `EMBEDDINGS=hash`, `deploydesk-token-hash-v1` |
| improvement plan | In the self-improvement loop, the reviewable fix for one failed question | | `plan`, `approve-plan`, `improvement_loop/data/proposals/` |
| code-review model | In the self-improvement loop, the language model that reviews a fix's code | code reviewer | |
| DeployDesk's prompt files | The 4 prompt files DeployDesk uses to answer a question: `answer_draft.txt`, `answer_repair.txt` and `answer_revision.txt` for the answer model, and `reviewer.txt` for the answer-review model. The prompt loop may edit only these | answer prompt | `ANSWER_PROMPT_FILES` |
| prompt loop | The loop that may edit only DeployDesk's prompt files, with a person deciding at three points | | `prompt_loop` |
| saved answer | One answer DeployDesk gave, saved with its chunks, look-ups, prompt version and answer model, for the judge model to grade | | `SavedAnswer`, `*-answers.jsonl` |
| held-out question | One of the 6 questions kept out of the failures sent to the proposer model. A retest checks that an edit doesn't break them | | `loop_held_out.jsonl` |
| frozen 53 eval questions | The 53 questions in `comparison_53.jsonl`, a copy of the question set that never changes. A retest answers each of them once with a prompt edit. A question that passed without the prompt edit and fails with it gets 1 more answer with it, because one failure can be chance. Without the prompt edit, it reuses the newest saved run made with the same prompt files and answer model, from a checkout with no uncommitted changes. If there is none, it answers each question once without the prompt edit too. Code checks score the answers against their answer keys. Where a person has judged whether a question needs a handoff, the handoff check uses that judgment instead. Older records and page 3 call them "the 53" | | `comparison_53.jsonl` |
| proposer model | In the prompt loop, the language model that suggests prompt edits | | `PROPOSER_MODEL`, `propose.py` |
| prompt edit | One exact change to one of DeployDesk's prompt files: the file, the old and new text, and the target questions it should fix. The proposer model suggests it. A person approves it, then keeps or rejects it after its retest | | the `suggested` row, `change_id` |
| target question | A question that a prompt edit aims to fix | | `targets` |
| history file | `prompt_loop/data/history.jsonl`: every change to DeployDesk's prompt files, one row per step. Rows are only added | prompt history | `history.jsonl` |

## Definition of done (per task)
Tests pass (unit + integration + regression for any fixed bug); `make check` clean;
structured logging present; secrets via env vars only;
README/AGENTS/LEARNINGS updated if behavior or rules changed.
Before handing off a milestone edit, compare its boxes with Git history and gate results.
For each committed or gate box you tick, put its evidence beside it: the commit hash for `committed`, the command
and result for a local gate, or the passing CI run for CI green.
Once docs/ARCHITECTURE.md exists, update it in the *same change* when a task
adds/removes/renames a module, changes a cross-module interaction, or changes a public
function's signature/contract — update the module map, the affected flow, and the worked
example if it moved. (Its one-time creation is a milestone task, not this rule.) A task
that touches none of these leaves the doc untouched; never record a no-op update.
While the coding-agent loop is parked, ARCHITECTURE leaves out `improvement_loop/`. Until the
prompt loop's first proof run from `docs/prompt-loop.md` alone, it also leaves out `prompt_loop/` and
the grading code. Both enter ARCHITECTURE after that run. The grading code grades saved answers
with the judge model, and checks those grades against people's labels. It is
`src/deploydesk/offline/judge.py`, `validation.py` and `cited_chunks.py`, with `src/judge.py`
and `src/validate.py`. Changes to those files don't need an ARCHITECTURE update.
Likewise update `docs/running.md` in the *same change* when a task adds/removes/renames a
command, adds/changes an env var, or changes how the system is run or tested — update the
affected option's steps end to end, not just the new flag. If the change touches the README's
three-command path, rerun it and update it too. A task that touches none of these leaves
it untouched.

## Security & governance (always)
No secrets or proprietary data in code or logs. Validate/allowlist tool calls.
Test for prompt injection. Require human escalation paths. Map risks to OWASP
LLM Top-10 in /docs/threat-model.md.

## Model routing
Routine work (tests, boilerplate, docs) → cheap router model. Hard multi-file
refactors / agent logic → implementer frontier model. Non-trivial changes must
be reviewed by a different frontier model before human approval. Note residency:
never send sensitive data to third-party APIs; prefer managed/self-hosted when
residency matters.

## Guardrails
Never auto-commit or auto-merge. Human approval gate on all PRs and on any
self-improvement change.
The implementer prepares deploy/publish commands but does not execute them. Any command that
publishes a public resource or creates/changes a billable cloud resource (e.g. `gcloud run
deploy`, resource provisioning) is human-run: the implementer writes the exact command with
all flags resolved and verifies the artifact locally first; the human reviews and runs it.

## Review checklist (reviewer applies this to every non-trivial diff)
Output findings as **blocker / should-fix / nit**.

- **Correctness & scope** — solves the milestone task, and *only* that task; no scope creep. Edge/failure paths handled (empty input, timeouts, tool/LLM errors).
- **Tests** — new/changed logic has tests that assert real behavior, not just "it runs"; any fixed bug has a regression test.
- **Simplicity (Pragmatic / Clean Code)** — smallest change that works; no premature abstraction or dead code; names say what things are; functions do one thing; DRY.
- **Comments & docstrings** — public functions / classes / modules carry docstrings (purpose + contract); non-obvious logic carries a `# why:` comment. Flag missing rationale on any non-trivial code as should-fix. Reject redundant or stale comments, and any wording that § Plain language or `dev/skills/write-for-readers.md` rules out.
- **Security & data** — no secrets, keys, PII, or employer data in code/logs/fixtures; LLM and tool inputs validated; tool calls allowlisted; prompt injection considered.
- **Operations** — errors handled and logged (structured); config via env vars; reproducible run; `make check` green. Deploy/publish or billable-resource commands are *prepared and locally verified, not executed* by the implementer — flag any diff that runs one as a blocker.
- **Standards & conventions** — matches the AGENTS.md stack/conventions; advances the relevant convention item (eval, metric, or doc) where applicable.
- **Architecture doc** — if the diff changes what a module owns, cross-module calls, or a
  public signature, `docs/ARCHITECTURE.md` is updated to match in the same change (mermaid +
  affected flow). Structure changed but doc unchanged → should-fix. Prose that restates a
  function's docstring contract → nit (DRY: link, don't duplicate).
- **Architecture Decision Records** — task makes a questionable architectural choice but no ADR
  added → should-fix. From ADR-0049 on, and for earlier ADRs with a "Before and after" section:
  a worked example that isn't the flow the decision exists for → should-fix;
  a missing before-and-after pair when the decision changes how a process runs → should-fix.
  An ADR whose worked example names a part of the system the ADR never defines → should-fix.

## Skills (load on demand)
- Tests → follow `dev/skills/write-tests.md`
- Code review → follow `dev/skills/review-pr.md`
- Pre-publication review → follow `dev/skills/pre-publication-review.md`
- Security audit → follow `dev/skills/security-audit.md`
- Evaluations → follow `dev/skills/eval-runner.md`
- Architecture → follow `dev/skills/update-architecture.md`
- Anything a person reads, including comments and docstrings → follow `dev/skills/write-for-readers.md`
- Decision records → follow `dev/skills/write-adr.md`
- README and `docs/running.md` → follow `dev/skills/write-readme.md`
- Mermaid diagrams → follow `dev/skills/mermaid-c4/SKILL.md`
