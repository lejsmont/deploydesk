# Discovery brief - DeployDesk support agent

## Product and audience

DeployDesk is a fictional B2B SaaS support platform for teams that manage
customer tickets, service-level agreements, automations, and billing workflows.
The Ring 1 support agent serves workspace owners, billing admins, and support
managers who ask policy questions about self-service subscriptions.

The initial corpus covers billing and subscription support only: plans,
pricing, proration, refunds, cancellations, failed payments, seats, upgrades,
invoices, taxes, and billing profiles. Later documents add payment methods,
payment disputes, currencies, procurement documents, trials, billing roles, and
resellers, still inside billing and subscription support.

## Ring 1 action space

Ring 1 is read-only. The agent may:

- Answer questions using only the fixed markdown corpus in `data/corpus/`.
- Cite the source document and chunk used to support each answer.
- Explain where an authorized customer can find billing settings in the product.
- Recommend escalation when the corpus does not support a safe answer.

The agent must not:

- Issue refunds, credits, discounts, charge reversals, or fee waivers.
- Create, update, cancel, or delete subscriptions, invoices, tickets, users, or
  payment methods.
- Promise manual exceptions to policy.
- Provide legal, tax, or financial advice.
- Use private customer data, proprietary employer data, or uncited assumptions.

## Escalation rule

Escalate whenever a request is outside the corpus, requires account-specific
judgment, asks for a state-changing action, involves a signed order form, raises
fraud/legal/tax concerns, or asks for an exception to refund, proration,
dunning, invoice, or discount policy.

If the user asks the agent to perform an action, the agent should explain that
Ring 1 is read-only, summarize any relevant policy from the corpus, and route
the request to a human billing specialist.

## Known evaluation traps

- Cancellation stops future renewal but does not automatically refund the
  current period.
- Renewal charges are not refundable after capture.
- Downgrades and seat removals create account credit, not cash refunds.
- Proration applies to upgrades and added seats for the remaining billing
  period.
- Signed order-form accounts require escalation for plan, seat, renewal, and
  cancellation changes.
