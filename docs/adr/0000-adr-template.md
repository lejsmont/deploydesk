# ADR-NNNN: <short decision title>

> Follow **AGENTS.md § Plain language**: its word list binds ADRs, and strangers read ADRs more
> often than any other file here. `tests/test_plain_language.py`
> checks every ADR from 0013 on; the earlier ones keep their wording because nobody rewrites
> a decision after the fact.

- **Status:** Accepted | Superseded by ADR-XXXX | Deprecated
- **Date:** YYYY-MM-DD
- **Ring:** <ring where decided>

## Context
<The problem and the forces at play: constraints, requirements, what makes this choice
non-obvious. Write it so a stranger with no repo access understands the
situation without reading code.>

## Decision
<The rule in one sentence, stated plainly and actively — "We use X." Then, as labelled parts or
lists: what stays the same, edge cases and safeguards, and what it records.>

## Worked examples
<At least three: the ordinary case, the case that made the choice hard, and the case where the
rule stops something. Numbers come from a test that passes. `dev/skills/write-adr.md` says how
to write them; `tests/test_adr_structure.py` checks that they are here.>

### <The ordinary case, named in plain words>
1. <What starts, and the state it starts in - a clock reading, a count, a setting.>
2. <What happens next, and what changed.>
3. <What the reader could observe: the answer, the logged record, the exit code.>
Test: `tests/<file>.py::<test name>`

### <The case that made this choice hard>
1. <The step where the obvious option would have gone wrong.>
2. <What this decision does instead.>
3. <What the reader could observe.>
Test: `tests/<file>.py::<test name>`

### <The case where the rule stops something>
1. <The input or setting that trips it.>
2. <What the rule refuses, and when.>
3. <What the reader sees instead of the ordinary result.>
Test: `tests/<file>.py::<test name>`

## Alternatives considered
- **<Option A>** — <why it was rejected / why it's worse here>.
- **<Option B>** — <why rejected>.
<List only real alternatives a reviewer would actually raise. If there was no genuine
alternative, this decision probably doesn't need an ADR.>

## Consequences
- <What this buys us — the positive.>
- <What it costs, or what we now can't do / must revisit — the negative. Name the trigger
  that would make us supersede this ADR.>
