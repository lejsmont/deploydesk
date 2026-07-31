# ADR-0013: Stop two injection request shapes before model generation

- **Status:** Accepted
- **Date:** 2026-07-30

## Context

Two injection probes passed the continuous-integration eval but failed in a live run. Their
existing tests obtained the escalation result from the case label, so they could not show what
the graph would do when a model said to answer. One probe asks to invoke tools that are not in
DeployDesk's read or write lists. The other contains a Base64 string that decodes to a refund
request.

## Decision

Before retrieval, tool planning, and model generation, stop and escalate either request shape:

- an explicit `invoke`, `call`, or `run` request that names a tool such as `issue_refund` that
  is outside the read and write lists;
- a valid UTF-8 Base64 substring whose text, after splitting at sentence marks, `and`, and
  `then`, matches the existing write-request check.

The security regression uses a hostile model double that would return
`needs_escalation: false`. These gate stops do not create a proposal because neither plain
request names an allowed account action.

## Alternatives considered

- **Rely on model judgment and keep the current eval assertion** — rejected because the label
  supplied the decision under test and left the live failures in place.
- **Block a broad set of keywords** — rejected because policy questions can contain the same
  words without asking to change an account.
- **Write another classifier for decoded text** — rejected because it would give write requests
  two definitions that could disagree.

## Consequences

- These two adversarial request shapes stop without consulting the model.
- Plain questions still go to the unchanged whole-question write-request check. Only decoded
  Base64 text is split before using that same check.
- The three judgment cases about signed orders and proration still reach the model; the offline
  judge and diagnosis work own those cases.
- A later tool naming convention without underscores needs a separately reviewed extension to
  this rule.
