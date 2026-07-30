# ADR-NNNN: <short decision title>

> Write this under **AGENTS.md § Plain language** — the word list there binds ADRs, and an ADR
> is read by strangers more often than any other file here. `tests/test_plain_language.py`
> checks every ADR from 0013 on; the earlier ones keep their wording because nobody rewrites
> a decision after the fact.

- **Status:** Accepted | Superseded by ADR-XXXX | Deprecated
- **Date:** YYYY-MM-DD
- **Ring:** <ring where decided>

## Context
<The problem and the forces at play: constraints, requirements, what makes this choice
non-obvious. 2–5 sentences. Write it so a stranger with no repo access understands the
situation without reading code.>

## Decision
<What we chose, stated plainly and actively — "We use X." One short paragraph.>

## Alternatives considered
- **<Option A>** — <why it was rejected / why it's worse here>.
- **<Option B>** — <why rejected>.
<List only real alternatives a reviewer would actually raise. If there was no genuine
alternative, this decision probably doesn't need an ADR.>

## Consequences
- <What this buys us — the positive.>
- <What it costs, or what we now can't do / must revisit — the negative. Name the trigger
  that would make us supersede this ADR.>
