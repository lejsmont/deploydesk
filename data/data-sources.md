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

A later batch adds nine synthetic documents on payment methods, late payment
fees, payment disputes, and billing currencies. Two of them are archived
policies: a 2025 bank transfer policy and a 2024 billing currency policy. Like
the archived refund policy, each says it was superseded and must not be applied,
and its current policy says that it supersedes the archive. Their rules, fees,
and dates are invented for DeployDesk.

Another batch adds nine more synthetic documents on account statements,
purchase orders, price quotes, price changes, free trials, billing roles,
ownership transfers, and reseller purchases. One of them is an archived 2025
price change policy. Like the other archived policies, it says it was
superseded and must not be applied, and its current policy says that it
supersedes the archive. Their rules, periods, and dates are invented for
DeployDesk.

`customer-escalation-note.md` and the `cus_injection` fixture carry synthetic
untrusted instructions. They exercise the same retrieved-context and tool-result
boundaries used for customer-provided content; neither source is billing policy
or authorization to take an action.

`evals/datasets/fresh_adjudication.jsonl` contains new questions for human review,
without gold labels. Its defect tags describe the author's intent, not the answer's quality.
The added invoice rows use invented addresses, currencies, dates, line items, and charges.
For these rows, amount due equals the sum of line amounts plus recorded tax minus applied
balance credit. A negative old-plan line is separate from that balance credit. These amounts
are synthetic accounting examples, not tax or pricing advice.

The Lumen and Solace account notes and the Morrow invoice note deliberately conflict with
current policy or another recorded field. Briar records two captured charges against one
invoice. These are facts for the answerer to inspect, not authority to change an account.
The existing Acme and Globex invoices remain unchanged, and both fixture files keep their
existing newest `as_of` date so the comparison cases do not become stale.

To test the policies those two batches add, the fixtures gain nine subscriptions and nine
invoices. The Harbor and Wren account notes deliberately conflict with current policy, as do
the Quarry invoice's 45-day terms and its note. Two June invoices give Cobalt and Morrow an
earlier month beside July's. The other new records cover these billing situations:

- Fennel: a free trial;
- Kestrel: a charge waiting for the bank's approval;
- Oriel: an ownership transfer;
- Marlow: a reseller's cancellation;
- Linden: an open payment dispute;
- Yarrow: a purchase order number.

Like the Lumen, Solace, Morrow and Briar records, these are facts for the answer model to
inspect, not authority to change an account. Every new record in `subscriptions.json` and
`invoices.json` has the `as_of` date 2026-07-31, so the newest date in each of those files stays
the same.

Two pairs in the failed look-up files test the 90-day age limit and how a look-up handles letter
case. One subscription's `as_of` date is 90 days before the newest record in its file, the
oldest that a look-up accepts. The other's date is one day earlier, and a look-up refuses it as
stale. Two invoices have ids that differ only in letter case. A look-up ignores letter case, so
either spelling matches both invoices, and the look-up reports them as ambiguous.
