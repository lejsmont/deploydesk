# Skill: write-adr  (maintainer = implementer; enforced by reviewer)

Write `docs/adr/NNNN-title.md` for a stranger who will never open the code and cannot ask you
a question. Load when a task makes a choice a skeptical senior engineer would question.

## What the record owns (and what it does not)
- **Owns:** why this choice and not the obvious one, what it costs, and what would make us
  change it.
- **Does NOT own:** how the parts fit together (`docs/ARCHITECTURE.md`), how to run anything
  (`docs/running.md`), or the working log of the task (`LEARNINGS.md`). Link to those, never restate.
- Once committed, an ADR is never edited; a changed decision gets a new ADR that supersedes it.
  Before it is committed it is a draft like any other file, and review comments apply.

## Rules for the prose
1. **One fact per sentence.** Two facts joined by a semicolon are two sentences.
2. **Meaning before arithmetic.** Say what the rule protects, then give the formula.
3. **Headings name the thing, not the workflow.** "What the deadline does not promise", not
   "Timing limitation requiring human review".

## Worked examples (required section)
A reader understands a rule by watching it run once. Every ADR carries `## Worked examples`
between the decision and the alternatives, with **at least three**:
- **the ordinary case** - what happens when nothing goes wrong;
- **the case that made the choice hard** - the one that ruled out the obvious option;
- **the case that goes wrong** - what the reader sees when the rule stops something.

Each example is a `###` heading naming the case in plain words, then numbered steps a reader
can follow with no code open. Write the steps as a scene from the running system, not as a walk
through the test. Name every actor that does something - the customer, the operator, the module,
and the model it calls - never "a mocked provider", "the fixture", or "this test". Deleting the
test's actor is not the same as naming the real one: if a model produced the verdict, the module
must not read as though it decided. Every step says what happened and what changed: a clock
reading, a count, a saved field. Finish with something the reader could observe - the answer
text, the logged record, the exit code.

Values in the steps are the ones the system really uses: a configured default, a documented
setting, an id from the corpus. A value chosen to make a test cheap - an 8-character cap, a
chunk called `piece-a` - belongs in the test, not in the scene. Name the passing test under each
example so a reader can run it, and say there when that test pins a smaller value. A changed
number then fails the gate instead of rotting in prose. Never write a number nobody measured:
where no run has produced one, say which field is set or which count moves instead.

## Structure (in this order)
1. Title, then Status / Date / Ring.
2. **Context** - the problem and what made it awkward. 2-5 sentences, no code names.
3. **Decision** - what we chose, active voice, one paragraph.
4. **Worked examples** - three or more, as above.
5. **Alternatives considered** - one bullet each, with why it loses here.
6. **Consequences** - what it buys, what it costs, and the event that would replace it.

`tests/test_adr_structure.py` reads these section names from `docs/adr/0000-adr-template.md`
and checks every ADR written after the rule arrived. The template is where they are defined.

## Plain language
- Follow **AGENTS.md § Plain language**: every writing rule and the terms table live there and
  bind this file too. Do not restate them here. The rules above add to them, for ADRs only.
- An ADR earns extra care: people read it to decide whether to trust the system, months after
  everyone who built it stopped thinking about it.

## Procedure
1. Write the Decision first, in one sentence. If you cannot, the decision is not made yet.
2. Write the three worked examples next, each a scene the system really runs, checked against a
   test that already passes. Examples written before the prose keep the prose honest.
3. Write Context, Alternatives and Consequences around them.
4. List every term the ADR uses for a part of this system - adapter, recorder, label, trace -
   and point at the sentence that defines it; a term with no defining sentence is a defect.
   A term from the word list in [docs/adr/README.md](../../docs/adr/README.md) may link that
   list instead.
   Then reread it out loud; any sentence you have to restart gets rewritten, not defended.
5. Add the ADR to the list in `docs/adr/README.md`, and explain any new term in its word list.
   Link it from `docs/ARCHITECTURE.md`, and commit it in the same change as the code.
6. Before you hand the change over, run `make review-scan`. While Git shows the ADR as new, the
   scan lists its long sentences and likely passives. Fix each long sentence, and each passive
   that hides who acts.
