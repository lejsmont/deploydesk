# ADR-0038: Keep model instructions in package files and escape inserted text

- **Status:** Accepted
- **Date:** 2026-09-25
- **Ring:** 6

## Context

The answer, review, judge, and summary instructions were embedded in Python string
expressions. A reader had to search several modules to find the text sent to a model.
Each caller also had to remember which customer, corpus, tool, or model fields needed
marker escaping. A missed call could let inserted text imitate a prompt section.
The saved prompt records require the move to preserve every character sent to a model.

## Decision

DeployDesk keeps eight named text files in `src/deploydesk/prompts/`, one for each
model request shape. The shared `render_prompt` function loads them through Python's
package resource loader and fills `@{field}` placeholders. JSON braces remain ordinary
text. The renderer escapes every ordinary string using that prompt's section markers.
A caller wraps only a named field containing fixed syntax or text already escaped
before section markers were added. The renderer raises `PromptTemplateError` for a
missing field, an unknown field, or an unapproved trust label. Python still decides
which evidence and tool results to include before calling the renderer.
The offline loop's meaning-check file also lives in this package so every model call
uses the same package loader and escape rules. The live agent never imports the loop,
though its installed package now carries that loop-only text.

## Worked examples

### An ordinary answer keeps the recorded request

1. A customer asks a billing policy question. The answer graph retrieves policy
   chunks and formats the available account facts.
2. `answer.py` asks `prompting.py` to load `answer_draft.txt`. The renderer inserts
   the question as escaped text and adds the prepared context and tool sections.
3. The model receives the same instruction text, section markers, JSON shape, and
   field order recorded before this move. The answer graph can still check its reply.

Test: `test_all_rendered_prompts_match_recorded_bytes` in
[`tests/test_prompt_snapshots.py`](../../tests/test_prompt_snapshots.py).

### A retrieved chunk imitates a section marker

1. A retrieved policy chunk contains `QUESTION_END` in its text.
2. `answer.py` changes that text to `QUESTION END` before adding the context's own
   `CONTEXT_START` and `CONTEXT_END` markers.
3. The model receives the chunk inside the context section. The chunk cannot form
   the prompt's `QUESTION_END` marker.

Tests: `test_build_prompt_escapes_untrusted_boundary_terminators` in
[`tests/test_answer.py`](../../tests/test_answer.py) and
`test_all_rendered_prompts_match_recorded_bytes` in
[`tests/test_prompt_snapshots.py`](../../tests/test_prompt_snapshots.py).
The judge's retrieved-chunk field is checked by
`test_each_untrusted_field_escapes_each_marker_by_default` in
[`tests/test_prompt_templates.py`](../../tests/test_prompt_templates.py).

### An unapproved trust label stops a request

1. A caller tries to wrap a customer question as trusted text, or a template gains
   `@{surprise}` without a matching reviewed field.
2. `prompting.py` raises `PromptTemplateError` before sending any request to a model.
3. The caller sees an error instead of a prompt whose customer text skipped escaping
   or whose added field was silently left in the instructions.

Tests: `test_untrusted_field_cannot_be_marked_trusted` and
`test_missing_and_unknown_placeholders_raise_named_error` in
[`tests/test_prompt_templates.py`](../../tests/test_prompt_templates.py).

## Alternatives considered

- Keep the text in Python strings: readers must still find it across several modules,
  and each caller can omit the escape.
- Use Python's brace formatting: literal JSON braces in the existing instructions
  would need their own escaping and make the recorded text easier to change by accident.
- Put the files beside the repository root: an installed package or container could
  omit them while source checkout tests still pass.

## Consequences

Readers can open the main text for each model call as one file, and the prompt records
catch text changes. The answer JSON shape and the judge's two repair sentences remain
in Python because the callers select them. The package must include the text files,
so packaging needs a resource check. Answer context and tool sections still need
their data escaped before their own section markers are added. The live package
also carries the loop-only file, adding that file to the deployed image. If future
model calls need different section rules, they must add a reviewed prompt name and
its fields to `prompting.py`.
