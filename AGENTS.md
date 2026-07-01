# AGENTS.md — DeployDesk

## Repository conventions
- Only use commands actually defined in this repo (pyproject / Makefile / README).
  Don't invent build/lint/run commands; if one is missing, say so.
- Canonical layout: `src/` (app) · `tests/` mirroring `src/` (pytest) ·
  `evals/datasets/*.jsonl` + `evals/reports/` · `dev/` (skills, milestones, mcp).

- `AGENTS.md` — single source of truth (architecture, standards, review checklist).
- `LEARNINGS.md` — append-only decision log; read before planning, update after non-trivial changes.
- `dev/skills/*.md` — tool-agnostic procedures (review-pr, write-tests, security-audit, eval-runner); load on demand.
- `dev/milestones/` — current milestone task guide(s).  `dev/mcp/` — placeholder.

Intended layout once code exists: `src/` (app) · `tests/` mirroring `src/` (pytest) ·
`evals/datasets/*.jsonl` + `evals/reports/`.

## Project
DeployDesk: a domain-agnostic enterprise support agent (RAG + tools + evals +
observability + bounded self-improvement) built on PUBLIC data. Portfolio-grade.

## Architecture
FastAPI service → LangGraph agent (Planner → Executor → Validator) → tools
(doc-search via pgvector RAG, ticket-create, escalation) → Langfuse traces.
See /docs/architecture.png. Read /LEARNINGS.md before planning any change.

## How to work (compound loop)
1. PLAN: read the codebase + /LEARNINGS.md + relevant best practices; produce a
   written plan for human review before coding.
2. WORK: implement to the plan; write tests alongside.
3. MODEL REVIEW: a different LLM reviews the diff independently for bugs,
   missing tests, overengineering, security issues, and maintainability.
4. HUMAN REVIEW: human arbitrates the reviewer feedback and approves only
   useful changes.
5. COMPOUND: append the lesson/decision to /LEARNINGS.md; update this file or a
   skill if it's a durable rule.

## Tooling surface
Use VS Code as the stable development environment. Use AI tools through VS Code
extensions or the integrated terminal. Do not switch IDEs casually.

## Engineering standards (enforce these on every change)
- Pragmatic Programmer: DRY, orthogonality/decoupling, tracer-bullet increments,
  no broken windows, prototype before committing to a design.
- Clean Code (the durable parts): meaningful names; small, single-purpose units;
  tests first-class (F.I.R.S.T.); clear module boundaries. Do NOT cargo-cult
  function-length dogma or "comments are failure" — comment the *why*.
- Type hints where they aid clarity. No notebook-only code in the flagship.

## Definition of done (per task)
Tests pass (unit + integration + regression for any fixed bug); lint + type-check
clean; structured logging present; secrets via env vars only; README/AGENTS/
LEARNINGS updated if behavior or rules changed.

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

## Review checklist (reviewer applies this to every non-trivial diff)
Output findings as **blocker / should-fix / nit**.

- **Correctness & scope** — solves the milestone task, and *only* that task; no scope creep. Edge/failure paths handled (empty input, timeouts, tool/LLM errors).
- **Tests** — new/changed logic has tests that assert real behavior, not just "it runs"; any fixed bug has a regression test.
- **Simplicity (Pragmatic / Clean Code)** — smallest change that works; no premature abstraction or dead code; names say what things are; functions do one thing; DRY; comments explain *why*, not *what*.
- **Security & data** — no secrets, keys, PII, or employer data in code/logs/fixtures; LLM and tool inputs validated; tool calls allowlisted; prompt-injection surface considered.
- **Operations** — errors handled and logged (structured); config via env vars; reproducible run.
- **Standards & proof-gate** — matches the AGENTS.md stack/conventions; advances the relevant proof-gate item (eval, metric, or doc) where applicable.

## Skills (load on demand)
- Tests → follow `dev/skills/write-tests.md`
- Code review → follow `dev/skills/review-pr.md`
- Security audit → follow `dev/skills/security-audit.md`
- Evaluations → follow `dev/skills/eval-runner.md`

