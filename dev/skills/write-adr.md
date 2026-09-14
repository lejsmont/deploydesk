# Skill: write-adr  (maintainer = implementer; enforced by reviewer)

Write `docs/adr/NNNN-title.md` for a stranger who will never open the code and cannot ask you
a question. Load when a task makes a choice a skeptical senior engineer would question.

## What the record owns (and what it does not)
- **Owns:** why this choice and not the obvious one, what it costs, and what would make us
  change it.
- **Does NOT own:** how the parts fit together (`docs/ARCHITECTURE.md`), how to run anything
  (`README.md`), or the working log of the task (`LEARNINGS.md`). Link to those, never restate.
- Once committed, an ADR is never edited; a changed decision gets a new ADR that supersedes it.
  Before it is committed it is a draft like any other file, and review comments apply.

## Rules for the prose
1. **One fact per sentence.** Two facts joined by a semicolon are two sentences.
2. **Name the actor and the action.** "The recorder refuses the settings" beats "settings are
   rejected". A sentence whose subject is an idea hides who does what.
3. **Define a term in the sentence that first uses it** - "a recorder, one counter per request".
4. **Meaning before arithmetic.** Say what the rule protects, then give the formula.
5. **Two names for one thing is one name too many.** Pick "model call" or "application call"
   and use it everywhere, including the field names you quote.
6. **Headings name the thing, not the workflow.** "What the deadline does not promise", not
   "Timing limitation requiring human review".

## Worked examples (required section)
A reader understands a rule by watching it run once. Every ADR carries `## Worked examples`
between the decision and the alternatives, with **at least three**:
- **the ordinary case** - what happens when nothing goes wrong;
- **the case that made the choice hard** - the one that ruled out the obvious option;
- **the case that goes wrong** - what the reader sees when the rule stops something.

Each example is a `###` heading naming the case in plain words, then numbered steps a reader
can follow with no code open. Every step says what happened and what changed: a clock reading,
a count, a saved field. Finish with something the reader could observe - the answer text, the
logged record, the exit code.

Use real numbers from a test that passes, and name that test under the example. A reader can
then run it, and a changed number fails the gate instead of rotting in prose.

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
- Follow **AGENTS.md § Plain language**; the word list lives there and binds this file too.
  Do not restate it here.
- An ADR earns extra care: people read it to decide whether to trust the system, months after
  everyone who built it stopped thinking about it.

## Procedure
1. Write the Decision first, in one sentence. If you cannot, the decision is not made yet.
2. Write the three worked examples next, from tests that already pass. Examples written before
   the prose keep the prose honest.
3. Write Context, Alternatives and Consequences around them.
4. List every term the ADR uses for a part of this system - adapter, recorder, label, trace -
   and point at the sentence that defines it. A term with no defining sentence is a defect, and
   a worked example is where it costs the reader most. Then reread the whole ADR out loud; any
   sentence you have to restart gets rewritten, not defended.
5. Link the ADR from `docs/ARCHITECTURE.md` and commit it in the same change as the code.
