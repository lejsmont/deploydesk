# DeployDesk threat model

## Scope

This record covers the served Cloud Run service, its Cloud SQL pgvector and
governance tables, and the LLM-backed `/query` endpoint. It records operational
controls; the agent's bounded-autonomy behavior remains documented in ADR-0004.

## Deployment risks

| OWASP LLM Top 10 | Risk | Current control | Residual risk / next trigger |
| --- | --- | --- | --- |
| LLM06: Sensitive Information Disclosure | Database URLs or API keys could leak through source, command history, or logs; a persisted proposal can retain raw support-request arguments needed for human review. | `DATABASE_URL`, `LLM_API_KEY`, and `API_KEY` are injected from Secret Manager; README commands contain only secret resource names; request logs exclude raw questions and tool argument values. Authenticated proposal-read, approval, and rejection routes are the only HTTP surface for `deploydesk_proposals` content; `proposal_created` and later audit metadata store an action, bounded actor identifier, and safe result rather than raw arguments. | The shared API key establishes service access, not a verified human identity; the actor is operator-supplied attribution. Add identity-bound authorization and retention controls before granting multi-user or broad operator access. |
| LLM10: Unbounded Consumption | A caller could abuse the LLM endpoint to generate model and database spend. | Cloud Run uses `--no-allow-unauthenticated` and `--max-instances 1`; `auth.py` checks `API_KEY` before `/query` dependencies and enforces `RATE_LIMIT_REQUESTS` per `RATE_LIMIT_WINDOW_SECONDS`. | The limiter is process-local, so its budget is valid only while Cloud Run stays at one instance; use shared state before scaling out. |
| LLM01: Prompt Injection | Untrusted support questions or retrieved content could try to override the support workflow. | The answer loop validates citations and fails closed for unsupported or write requests; read-only tools remain allowlisted below the transport boundary. | Retrieval content is still untrusted data. Keep injection cases in the eval and test suite when changing prompts, tools, or corpus sources. |
