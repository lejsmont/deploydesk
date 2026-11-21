# Skill: write-adr  (maintainer = implementer; enforced by reviewer)

Write `docs/adr/NNNN-title.md` for the reader that `write-for-readers.md` describes, who will
never open the code and cannot ask you a question. Load when a task makes a choice a skeptical
senior engineer would question.

## What the record owns (and what it does not)
- **Owns:** why this choice and not the obvious one, what it costs, and what would make us
  change it.
- **Does NOT own:** how the parts fit together (`docs/ARCHITECTURE.md`), how to run anything
  (`docs/running.md`), or the working log of the task (`LEARNINGS.md`). Link to those, never restate.
- Once committed, an ADR is never edited; a changed decision gets a new ADR that supersedes it.
  Before it is committed it is a draft like any other file, and review comments apply.

## Rules for the prose
1. **Meaning before arithmetic.** Say what the rule protects, then give the formula.
2. **Headings name the thing, not the workflow.** "What the deadline does not promise", not
   "Timing limitation requiring human review".

## Before and after (required section)
From ADR-0049 on, each record shows what its decision changes before walking through one case.
Earlier records with a `## Before and after` section follow this format too.

When the decision changes how a process runs, draw two Mermaid diagrams: before the decision,
then after it. This includes changes to steps, their order, which part does a step, or what it
stores or shows.

- Draw the same process in both diagrams, with the same names and the same direction.
- In both diagrams, give the parts the decision changes the `focus` class. Give everything else
  its usual class.
- After the pair, write one sentence saying what changed, in plain words.

When the decision changes no process, write one line instead. Start it with `No diagram:` and
say why the steps stay the same.

Every diagram follows [the Mermaid skill](mermaid-c4/SKILL.md).

## Worked example (required section)
A reader understands a rule by watching it run once. Show exactly one case: the flow the
decision exists for. A `###` heading names it in plain words. One sentence says why it is the
one to show.

Draw one Mermaid sequence diagram of that flow, separate from the before-and-after pair.
Its participants and messages use the same names as the steps. Follow the Mermaid skill above.
Then write 3 to 8 numbered steps, about six, that a reader can follow with no code open.
Write the steps as a scene from the running system, not as a walk through the test.
Name every actor that does something: the customer, the billing specialist, the module,
and the model it calls.
Never use "a mocked provider", "the fixture", or "this test" as actors. Deleting the
test's actor is not the same as naming the real one: if a model produced the verdict, the module
must not read as though it decided. Every step says what happened and what changed: a clock
reading, a count, a saved field. Finish with something the reader could observe - the answer
text, the logged record, the exit code.

Values in the steps are the ones the system really uses: a configured default, a documented
setting, an id from the corpus. A value chosen to make a test cheap - an 8-character cap, a
chunk called `piece-a` - belongs in the test, not in the scene.
Name the passing test under the example on a `Test:` line so a reader can run it.
Say there when that test pins a smaller value. A changed number then fails the gate instead of
rotting in prose.
Never write a number nobody measured:
where no run has produced one, say which field is set or which count moves instead.

Other cases get one line each under the Decision's edge cases, with their test.
These include the case that made the choice hard and the case the rule stops.

## Structure (in this order)
1. Title, then Status and Date. Leave out the Ring line.
2. **Context** - the problem and what made it awkward. Introduce each code name as
   `write-for-readers.md` §3 says.
3. **Decision** - the rule in one sentence, active voice. Then, as labelled parts or lists: what
   stays the same, edge cases and safeguards, and what it records. Keep it to 450 words or fewer,
   not counting code. From ADR-0054 on, `tests/test_adr_structure.py` fails a longer one.
4. **Before and after** - the two diagrams, or the `No diagram:` line, as above.
5. **Worked example** - one case, its sequence diagram, numbered steps and `Test:` line, as above.
6. **Alternatives considered** - one bullet each, with why it loses here.
7. **Consequences** - what it buys, what it costs, and the event that would replace it.

`tests/test_adr_structure.py` reads these section names from `docs/adr/0000-adr-template.md`
and checks records that use this format. ADRs 0031–0048 without a before-and-after section keep
their original checks: the earlier sections and at least three worked examples.

## Plain language
- Follow `write-for-readers.md`, including its reader test, and the terms table in `AGENTS.md`.
  Do not restate them here. The rules above add to them, for ADRs only.
- An ADR earns extra care: people read it to decide whether to trust the system, months after
  everyone who built it stopped thinking about it.

## Procedure
1. Write the Decision first, in one sentence. If you cannot, the decision is not made yet.
2. Write the worked example and its sequence diagram next, checked against a test that already
   passes.
3. Draw the before-and-after pair next. If the steps stay the same, write the `No diagram:` line
   instead.
4. Write the prose around them: Context, Alternatives considered and Consequences.
   Add the Decision's labelled parts and edge cases.
5. List every term the ADR uses for a part of this system, such as adapter, recorder, label or
   trace. Point at the sentence in the ADR that defines each one. A term with no defining
   sentence in the ADR is a defect.
6. Add the ADR to the list in `docs/adr/README.md`, and explain any new term in its word list.
   Link it from `docs/ARCHITECTURE.md`, and commit it in the same change as the code.
7. Before you hand the change over, run `make review-scan`. While Git shows the ADR as new, the
   scan lists its long sentences and likely passives. Fix each long sentence, and each passive
   that hides who acts.
