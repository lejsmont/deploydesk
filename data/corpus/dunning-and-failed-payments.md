# Dunning and failed payments

DeployDesk retries failed card payments over a 14-day dunning window. The first
retry happens 24 hours after the failed charge, followed by retries on day 4,
day 8, and day 14.

During dunning, the workspace remains active. Workspace owners see a billing
banner and receive payment-failure emails. Non-owner users are not shown card
details or billing failure reasons.

If payment is still unresolved after day 14, the workspace moves to read-only
status. Read-only status blocks new tickets, workflow edits, and new agent
invites. Existing tickets and exports remain available.

Support agents may explain the dunning timeline and direct owners to update the
payment method. Agents must escalate requests to waive failed-payment fees,
extend the dunning window, or manually retry a charge.

Payment updates are owner-controlled. When a workspace owner updates the card
or bank payment method during dunning, DeployDesk attempts collection on the
next scheduled retry. Support may explain the schedule but cannot trigger an
immediate retry from the Ring 1 support desk.

Invoices remain visible during dunning. A workspace owner or billing admin can
download finalized invoice PDFs, review the failed payment status, and change
invoice email recipients for future notifications. Non-owner users can continue
working but should not receive card details from support.

If the workspace enters read-only status after day 14, existing tickets remain
searchable and exports remain available. New ticket creation, workflow edits,
new agent invites, and plan upgrades are blocked until payment is resolved.

Requests to pause dunning, suppress payment notices, remove late fees, or
promise continued write access after day 14 require escalation. Suspected fraud,
chargebacks, and legal threats also leave the standard dunning path.
