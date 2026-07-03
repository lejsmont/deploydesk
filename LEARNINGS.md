# LEARNINGS — code

## 2026-06-30
- Implementer/reviewer split live: Codex implements, Claude Code reviews in Plan Mode.
- AGENTS.md is the single source of truth; CLAUDE.md imports it via @AGENTS.md.
- Skills are tool-agnostic procedures in dev/skills/, referenced from AGENTS.md.

## 2026-07-01
- Ring 1 corpus policy is now a tested fixture: keep the discovery brief's
  read-only action space and escalation contract stable so retrieval, grounded
  answering, and eval tasks measure against a fixed target.

## 2026-07-03
- Ring 1 retrieval uses Chroma for persistence with deterministic local
  embeddings and lexical reranking, keeping tests offline while still verifying
  source-backed retrieval behavior.
- Retrieval keeps Chroma collection-missing details behind a ValueError contract
  and logs metadata only, avoiding customer query text in structured logs.
