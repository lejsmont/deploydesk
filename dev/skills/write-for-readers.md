# Skill: write for a reader who has never seen the repo

Load this before writing or revising anything a person will read:

- ADRs, the README, and every file under `docs/`;
- milestone and skill files in `dev/`, `AGENTS.md` and `LEARNINGS.md`;
- every code comment and docstring.

Use it together with `dev/skills/write-adr.md`, `dev/skills/write-readme.md` or `dev/skills/update-architecture.md`, not instead of them.

## Why this skill exists

Text written by models in this repo has been correct and still hard to read. Three tendencies cause it, and each step below counters one:

- You default to a dense style: actions turned into nouns, clauses stacked inside clauses. Step 3 counters this sentence by sentence.
- You cannot make yourself forget what you know, so "imagine a newcomer" does not work. Step 1 lists what the reader does not know, and step 5 tests the text on a reader that really knows less.
- Making text exactly right for a strong reviewer makes it harder for a person to follow, because each fix adds another qualifier. Steps 2, 3 and 6 put precision in list items or separate sentences, not in extra clauses.

A list of banned words did not fix this; an unreadable ADR passed it. What worked was a structure the writer must fill in, and a reader who must understand the result.

## 1. Know the reader

Unless the task names someone else, the reader is **an engineer, junior or senior, who has never opened this repo**. Readers who don't write code read `docs/discovery-brief.md` instead.

- **They know**, in general terms: Python, Docker, web services, DNS, HTTPS, Google Cloud Run, CI, ADRs, and what an LLM is.
- **They may not know** a specialist term such as embeddings, retrieval ranking, eval metrics, C4 or MCP. Explain each one in the sentence that first uses it.
- **They do not know** anything this repo named or numbered itself. Examples: "the 53", the five code checks, the handoff check, the proposer model, the judge model, ring numbers, ADR numbers and file names. Say what changed instead of naming a ring or task number.
- **They may not follow a complex mechanism in one pass.** Build it up one step at a time: one part per sentence or list item.
- **They read once, carefully, and may act on what they read.**

Rules that follow from this:

- **Define a project term the first time it appears in each document**, in one plain clause, then use the term.
- **Use the ordinary technical word, not a description of it.** Write "label", "question", "answer key", "repeat run". A description such as "the answers given again" makes the reader translate it back.
- If this conflicts with the terms table in `AGENTS.md`, do not write a paraphrase. Flag the conflict to the person.

## 2. Fill in the structure before writing sentences

For each decision, rule or behaviour, write short notes under these five headings first. Then turn each note into a sentence or a list.

1. **Why.** The problem or the evidence, in one or two sentences, in the reader's words. This comes first.
2. **The rule.** One sentence: who does what, and when.
3. **Scope.** What the rule applies to, and what stays the same. Use a list when there are two or more items.
4. **Edge cases and safeguards.** One line each.
5. **What it records.** Files, rows, fields, and why each one is kept.

A section is not finished until a reader could answer "why does this exist?" from its first two sentences.

After the reason, show a worked example, a before-and-after or a diagram wherever it gets the idea across faster than prose.

## 3. Write each sentence for the reader

- **Make the actor the subject and the action the verb.** "The retest uses the label", not "label use occurs in the retest".
- **Put what the reader already knows first and the new information last.** Readers take the start of a sentence as context and the end as the point.
- **Keep the verb close to its subject.** Do not put a long phrase between them.
- **One idea per sentence.** When a sentence needs a qualifier such as "where X exists", "as before" or "the same way", the qualifier is usually a separate case. Make it its own sentence or list item.
- **Claim only what was checked.** Say what the check covered: "the README test does not run it", not "nothing runs it". Put that limit in its own sentence or list item.
- **Keep sentences short.** A step gives one instruction in at most 20 words, with any condition first: "If the check fails, read the reason." Any other sentence has at most 25 words. `make review-scan` lists the longer ones in `README.md`, `docs/` and any ADR that Git shows as changed.
- **Use a list for three or more parallel items, and a numbered list for steps that happen in order.**
- **Use numbers and names instead of vague words.** "3 times", not "again". "`comparison_53.jsonl`", not "the old set".
- **When you mention a file, a row or a check, say what it is before you name it, and what it is for.** Say it earlier in the same sentence, or in the sentence before: "the frozen 53 eval questions in `comparison_53.jsonl`".
- **Give every command in a code block a `#` line saying what it does.**

There is no length target for the whole text. A clear version is often longer than a dense one, and that is fine.

The sentence limits come from ASD-STE100, a standard for plain technical English. This repo uses only these limits and `AGENTS.md`'s "one term for one thing" from it, so no file claims to follow the standard.

## 4. Example: ADR-0048, before and after

**Before** (correct, hard to read), from [ADR-0048](../../docs/adr/0048-score-handoffs-against-a-persons-judgment.md):

> In a retest, a person's judgment replaces the answer key in the handoff check of a question of the 53, where a judgment exists. The retest scores the other four code checks, and every question without a judgment, as before. It scores this way the run before the edit, the run with it, and the answers given again. When it reuses a saved run from before the edit, it scores that run's saved answers again the same way. If two judgments for one question disagree, the retest refuses before it prints the cost estimate. It never changes an answer key or a label, and `make category-rates` still counts against the answer keys. The `retested` row lists each question a judgment scored. It also names each file that held one of those judgments, with its SHA-256, a fingerprint of the file's bytes.

What goes wrong:

- The paragraph never says why the rule exists.
- "A question of the 53", "the other four code checks" and "a person's judgment" assume the reader already knows the system.
- "The answers given again" describes a retry instead of using the word.
- "It scores this way the run before the edit, the run with it, and…" puts the object after the adverb. It also hides a list inside a sentence.
- The main rule, the exceptions, the safeguards and the record-keeping all sit at the same level in one paragraph.

**After:**

> **Why.** A retest measures one prompt edit: a change to one of DeployDesk's prompt files. Part of the retest answers the frozen 53 eval questions in `comparison_53.jsonl`, without and with the prompt edit. Five code checks score each answer against the question's answer key, written in advance. In the first paid retest, the answer keys gave the wrong verdict on 3 of those questions. On each, the answer key disagreed with a judgment a person had recorded after reading the evidence. That judgment is more trustworthy than an answer key written in advance.
>
> **Rule.** One of the five code checks, the handoff check, asks: did DeployDesk correctly decide to hand the question to a billing specialist? In a retest, the handoff check uses a person's judgment instead of the answer key.
>
> A judgment is a person's recorded decision on whether a question needs a handoff. It comes from one of two places:
> - a label in `evals/labels/` whose `needs_escalation` is `true` or `false`;
> - a review decision in `evals/adjudications/` whose `escalation_necessary` is `necessary` or `unnecessary`.
>
> **What stays the same.**
> - The other four code checks score each of the frozen 53 eval questions as before.
> - A question without a judgment has its handoff scored against the answer key, as before.
>
> **Which answers this applies to.** The answers to the frozen 53 eval questions that the retest compares:
> 1. the run without the prompt edit (when the retest reuses a saved run, it rescores the saved answers rather than asking the questions again);
> 2. the run with the prompt edit;
> 3. the retry: one more answer for each question that passed without the prompt edit and fails with it.
>
> **Safeguards.**
> - If two judgments for the same question disagree, the retest stops before it prints the cost estimate, so no paid call has been made.
> - A retest never changes an answer key or a label in any file. `make category-rates`, the command that counts failures by question category, still counts against the answer keys.
>
> **What it records.** Each retest adds a `retested` row to the history file, `prompt_loop/data/history.jsonl`, which records every change to DeployDesk's prompt files. That row lists:
> - every question that a judgment scored;
> - every file those judgments came from;
> - each of those files' SHA-256 hash, so anyone can check later that the file has not changed since the retest.

## 5. Test the text with a reader who knows less

A strong model that can see the repo understands dense text. It cannot make itself forget what it knows. A smaller model that sees only the passage is a closer stand-in for a first-time reader. It is still a stand-in. Before anything goes public, a person reads it once, as `dev/skills/pre-publication-review.md` already requires.

Run this test before handing off any ADR, README section or doc page.

1. **Write 3–5 questions** that a reader must be able to answer after reading, with the correct answers. Include at least one "why" question and one question about an edge case. For the example above:
   - "Why does a person's judgment beat an answer key?"
   - "What happens when two judgments disagree?"
   - "Does a retest ever edit an answer key?"
   - "Which runs are rescored?"

   Keep the answers in a separate file the test reader never sees.
2. **Give the test reader only the passage.** Use a smaller model, `claude-haiku-5-5`, and give it only the passage, the questions and the prompt below. Give it no repo, no other files, and no glossary beyond what the passage defines. Save the passage as `passage.md` and the questions as `questions.md` in `dev/reader-tests/<name>/`, a folder Git ignores. Save your answers as `answers.md` there too; the command never reads that file. The person runs `make reader-test TEST=<name>` to see the cost, then `make reader-test TEST=<name> CONFIRM=1`. The second command saves the model's reply there as `reply.md`.
3. **Compare its answers with yours.** A wrong or missing answer means the text failed, not the reader. Fix the passage itself; do not add an explanation somewhere else. Then run the test again.
4. **Record the result** in the hand-off: model, date, questions, and pass or fail per question.

This is a paid model call, so the person runs it. No coding assistant runs it.

Test-reader prompt:

```text
You are reading a short passage from the documentation of a software project
you have never seen. You have no other information about the project.

<passage>
{passage}
</passage>

1. Explain in your own words, in plain sentences, what the passage says
   and why.
2. Quote every sentence you had to read twice, and every term you could not
   work out from the passage alone.
3. Answer these questions using only the passage. If the passage does not
   answer a question, say "not stated" rather than guessing.

<questions>
{questions}
</questions>
```

## 6. Instructions for the wording reviewer

Answer these three questions, in order, before anything else:

1. **Which sentence would a newcomer have to read twice?** Quote it.
2. **Which term is used before it is explained?**
3. **Does the reason come before the rule?**

Then check correctness. When a statement needs more precision, put the precision in a list item or a separate sentence. Do not add a qualifying clause to an existing sentence.
