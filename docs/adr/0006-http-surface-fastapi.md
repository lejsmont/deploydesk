# ADR-0006: Thin FastAPI HTTP surface

- **Status:** Accepted
- **Date:** 2026-07-09
- **Ring:** 2

## Context
Ring 2 needs DeployDesk reachable over HTTP, containerized, and deployable to Cloud Run. Cloud
Run also needs a health endpoint that can report whether the service and backing vector store
are ready. The support loop is still single-pass: it retrieves context, optionally reads
fixture-backed account facts, calls one model boundary, validates citations, and escalates
fail-closed when needed.

## Decision
We use FastAPI as a thin HTTP wrapper over the existing answer loop. `POST /query` delegates to
`answer_query`, so HTTP and CLI callers share the same bounded-autonomy gate and citation
validation. `GET /health` probes the configured vector-store adapter and reports readiness.
Ready responses return HTTP 200; degraded readiness returns HTTP 503 with the same readiness body
so Cloud Run can avoid routing traffic to an instance whose store is unavailable. An orchestration
framework remains deferred.

## Alternatives considered
- **Adopt LangGraph now** — it would add branching infrastructure before the product path has
  real write paths or multi-tool chaining. Ring 3 is the right trigger for that complexity.
- **Flask** — smaller conceptually, but FastAPI gives typed request/response models and OpenAPI
  without adding meaningful complexity for this surface.
- **Bare ASGI handler** — fewer dependencies, but it would push validation, serialization, and
  dependency override patterns into project code that FastAPI already handles.

## Consequences
- The deployed service has a stable HTTP contract without changing answer behavior.
- Fail-closed bounded autonomy remains below the transport layer and can be tested over HTTP.
- Store readiness is represented in the HTTP status line as well as the response body.
- FastAPI becomes a runtime dependency now; LangGraph should land only when Ring 3 write-path or
  tool-chaining requirements make branching real enough to justify it.
