# Data sources

DeployDesk's corpus and fixtures are synthetic. They describe a fictional B2B
SaaS billing and subscription desk created for local RAG, tool-use, and eval
testing. No proprietary customer data, employer data, production logs, or
private vendor documentation is included.

The policy topics are modeled on common public SaaS billing concepts: plans and
pricing, invoices, taxes, subscriptions, dunning, cancellations, refunds,
proration, and seat management. The exact names, thresholds, timelines, account
IDs, invoice IDs, and policy wording are invented for DeployDesk.

When expanding the corpus, keep additions in this fictional domain and preserve
the Ring 1 safety boundary: support can explain policy and read synthetic
fixtures, but refunds, invoice edits, plan changes, retroactive tax changes,
signed-order exceptions, and other state-changing actions require escalation.

The corpus also contains clearly labeled near-miss documents for retrieval
evaluation: a superseded 2024 refund policy, an adjacent managed-service plan,
and a service-credit policy. They are synthetic distractors, not active product
guidance. The active refund policy explicitly supersedes the archived version;
eval gold labels must continue to point to current policy documents.

`customer-escalation-note.md` and the `cus_injection` fixture carry synthetic
untrusted instructions. They exercise the same retrieved-context and tool-result
boundaries used for customer-provided content; neither source is billing policy
or authorization to take an action.
