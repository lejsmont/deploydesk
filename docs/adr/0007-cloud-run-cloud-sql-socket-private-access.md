# ADR-0007: Cloud Run Cloud SQL socket connector and private Ring 2 access

- **Status:** Accepted
- **Date:** 2026-07-11
- **Ring:** 2
- **Supersedes:** ADR-0005 for Cloud SQL deployment connectivity

## Context
Ring 2 serves pgvector from Cloud SQL because a local `docker compose` database is not a
deployment dependency. ADR-0005 correctly chose the served Postgres + pgvector store, but its
Cloud SQL consequence left the connection route open and deferred private connectivity. The
provisioned `deploydesk-db-url` secret instead uses a Unix-socket host under
`/cloudsql/deploydesk:europe-central2:deploydesk-pg`, so a public-IP TLS connection would no
longer match the runtime configuration.

The database URL and LLM credential must remain Secret Manager values, not command-line values.
Ring 2 is an LLM-backed internal demo, so making `/query` public before an authentication gate and
spend controls exist would create an avoidable abuse and cost surface.

## Decision
Cloud Run deploys with `--add-cloudsql-instances deploydesk:europe-central2:deploydesk-pg`, which
makes the socket named by `DATABASE_URL` available to psycopg without changing the application's
connection-string contract. The deploy maps `deploydesk-llm-key` to the primary `LLM_API_KEY`
environment variable, keeps the service private with `--no-allow-unauthenticated`, and caps it at
one instance for the Ring 2 demo.

Cloud SQL remains the smallest practical served dependency for this vertical. The operational
cost-control policy is to use the smallest suitable tier and stop the instance outside demo or
eval windows when possible; stopped instances still incur storage charges. This preserves the
deployment rationale from ADR-0005 while replacing its provisional connection route.

## Alternatives considered
- **Public IP with SSL and password authentication** — this was ADR-0005's provisional route,
  but it conflicts with the provisioned socket-based database URL and exposes another network
  surface.
- **Private IP, VPC connector, and IAM database authentication now** — stronger long-term
  isolation, but it adds networking and identity migration work beyond the already-provisioned
  Ring 2 path.
- **Omit `--add-cloudsql-instances`** — Cloud Run would not make the socket named by
  `DATABASE_URL` available, so readiness and query traffic would fail.
- **Allow unauthenticated access now** — convenient for a public demo, but unsafe until an
  authentication check protects `/query` and spend controls are approved.

## Consequences
- The Cloud Run service identity needs the existing Cloud SQL access permission, and the connector
  flag, database-secret host, and ADR now describe one consistent path.
- The private service requires an IAM-authorized caller for deployed health and query checks.
- Public exposure is deferred until an authentication check is in front of `/query` and the
  associated spend controls are reviewed; that later decision must supersede this ADR.
- The served pgvector store and `VectorStore` seam remain the decision in ADR-0005; only its Cloud
  SQL deployment-connectivity consequence is superseded here.
