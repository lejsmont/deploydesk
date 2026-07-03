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
