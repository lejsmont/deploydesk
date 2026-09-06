# ADR-0029: Optional question and answer text in request logs

## Context

An offline judge cannot grade an answer when the request log withholds both the
question and answer. Cloud Run discards local files, while Cloud Logging retains
the existing HTTP request event.

## Decision

`LOG_ANSWER_TEXT` stays off by default. Only `true`, ignoring case and surrounding
whitespace, adds `question_text` and `answer_text` to that event. All other values
leave text out. Tool argument values are never copied from the trace.

## Alternatives considered

- Always log everything: puts customer text in cloud logs for a check run only occasionally.
- Log no text and use evaluation cases only: misses failures nobody predicted.

## Consequences

Keep this setting off on real customer data and run the loop on evaluation cases.
On synthetic traffic, a person can enable it before a human-run deployment.
Questions and answers are stored verbatim and may themselves include identifiers;
this setting does not redact them. It does not enable log export or case creation.
The CLI still prints its existing human-readable answer and trace.
