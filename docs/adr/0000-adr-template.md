# ADR-NNNN: <short decision title>

> Follow **AGENTS.md § Plain language**: its word list binds ADRs, and strangers read ADRs more
> often than any other file here. `tests/test_plain_language.py`
> checks every ADR from 0013 on; the earlier ones keep their wording because nobody rewrites
> a decision after the fact.

- **Status:** Accepted | Superseded by ADR-XXXX | Deprecated
- **Date:** YYYY-MM-DD

## Context
<The problem and the forces at play: constraints, requirements, what makes this choice
non-obvious. Write it so a stranger with no repo access understands the
situation without reading code.>

## Decision
<The rule in one sentence, stated plainly and actively — "We use X." Then, as labelled parts or
lists: what stays the same, edge cases and safeguards, and what it records.
Other cases get one line each under edge cases, with their test. They include the one that
made the choice hard and the one the rule stops.>

## Before and after
<Insert two Mermaid diagrams when the decision changes steps, their order, who does them, or
what gets stored or shown. Show the process before the decision, then after it.
Draw the same process, with the same names and direction, in both diagrams.
Give changed parts the focus class in both; everything else keeps its usual class.
Follow dev/skills/mermaid-c4/SKILL.md for every diagram.
After the pair, write one plain sentence saying what changed.
If no process changes, replace this placeholder with one line starting "No diagram:" that
explains why the steps stay the same.>

## Worked example
<Show exactly one case: the flow the decision exists for.
Use the scene rules in dev/skills/write-adr.md; numbers come from a test that passes.>

### <The flow the decision exists for, named in plain words>
<One sentence saying why this is the case to show.>

<Insert one Mermaid sequence diagram, separate from the before-and-after pair.
Its participants and messages use the same names as the numbered steps below.
Follow dev/skills/mermaid-c4/SKILL.md.>

<Write 3 to 8 numbered steps, about six.>

1. <Who starts the flow, and the state it starts in: a clock reading, a count, a setting.>
2. <Who acts next, and what changes.>
3. <What that action stores or shows.>
4. <Who reads that result, and what they do with it.>
5. <What changes before the flow ends.>
6. <What the reader could observe: the answer, the logged record, the exit code.>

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
