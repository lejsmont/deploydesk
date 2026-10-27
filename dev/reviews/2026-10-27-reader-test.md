# Reader-test implementation and wording review — 2026-10-27

1. **Which sentence needs a second reading?**
   “The history file's `retested` row lists every question a judgment scored, and every file those judgments came from, each with its SHA-256 hash.”
   This is the last paragraph of the writing skill's “After” example, at line 101.
2. **Which term appears before its explanation?**
   The example uses “judgment” before defining it. It never explains “the other four code checks” or identifies “the history file”.
3. **Does the reason come before the rule?**
   Yes in the “After” example. No in section 5: its explanation of the smaller model follows the instructions and prompt.

## Implementation

`make reader-test TEST=<name>` reads two files: `passage.md` and `questions.md`.
It gets the prompt from section 5 of the working writing skill.
Without confirmation, it estimates cost and creates no client.
With confirmation, it uses the existing Anthropic client and saves a completed reply.

The existing client has one new option, `require_finished_reply`, which defaults to false.
The reader-test command selects it. Other callers keep their behavior.
The adapter records billed tokens before refusing an unfinished reply.

No paid command was run. No real `.env` was read. No commit was made.
This implementation leaves `AGENTS.md`, `docs/`, and `dev/skills/` untouched.
The first draft of the writing skill remains staged as it was.

The independent review used the `gpt-6-astra` model.
It found no actionable code defect, including after the final test additions.
The wording findings below include its findings and the implementer's checks.
No wording fix below has been applied; the person decides which to accept.

## Tests

Each row names a function in `tests/test_reader_test.py`.
“Failed without check” means an actual test failure was observed after removing or changing the named code.
All temporary source changes were restored.

| Test function, after `test_reader_` | Cases | Failed without check |
| --- | ---: | --- |
| `estimate_never_creates_client` | 6 | Yes: confirmation, estimate, or success return removed |
| `call_sends_exact_skill_prompt_and_saves_reply` | 1 | Yes: prompt source, either input, system-prompt exclusion, reply write, printed label, or success return changed |
| `replaces_reply_without_reading_it` | 1 | Yes: private answers read, replacement notice removed, or success return changed |
| `placeholder_text_in_inputs_is_preserved` | 1 | Yes: a second placeholder replacement pass added |
| `refuses_unusable_name` | 12 | Yes: folder-name check or `..` check removed |
| `accepts_plain_names` | 4 | Yes: estimate success return changed |
| `refuses_missing_folder` | 1 | Yes: missing-folder check removed |
| `refuses_linked_folder` | 1 | Yes: folder-link check removed |
| `refuses_unreadable_input` | 12 | Yes: input read, link check, or empty-input check removed |
| `refuses_prompt_marker` | 8 | Yes: marker check removed |
| `refuses_missing_skill_prompt_parts` | 6 | Yes: section, prompt label, placeholder checks, or skill read changed |
| `refuses_missing_or_invalid_price` | 14 | Yes: either price read replaced with a constant |
| `refuses_missing_key_and_ignores_answer_key` | 1 | Yes: required-key check removed |
| `uses_anthropic_key_fallback` | 3 | Yes: provider-key fallback removed |
| `refuses_unfinished_reply` | 8 | Yes: strict option or strict stop check removed |
| `refuses_provider_errors_without_saving_reply` | 4 | Yes: error return, usage read, or empty-reply check removed |
| `refuses_unwritable_reply` | 2 | Yes: reply-link check removed |
| `default_model_matches_skill` | 1 | Yes: default model changed |
| `strict_adapter_retains_usage_and_other_callers_keep_their_behavior` | 1 | Yes: strict stop check removed |
| `adapter_preserves_cutoff_error_and_usage` | 2 | Yes: existing token-limit check removed |
| `make_target_rejects_shell_text_without_running_it` | 1 | Yes: TEST inserted into the shell recipe |
| `make_target_exports_inputs_to_the_module` | 1 | No: see the equivalent removal below |

Focused cases: 91. They use synthetic inputs and a stand-in provider client, with no network.
The Makefile tests use either an invalid name or a stand-in executable; neither makes a paid call.

Detected source changes: 38. Raw outputs are in `/tmp/deploydesk-reader-test-mutations/`.
Two initial removals need explanation:

- Removing the existing token-limit check still left the strict check refusing the reply.
  A new test checks the distinct cutoff error and retained usage, with and without the strict option.
  Both cases then failed when the token-limit check was removed.
- Removing the explicit TEST export preserved behavior: Make already exports command-line variables.
  A behavior test should pass after that equivalent removal.
  Putting TEST into the shell recipe did make the shell-text test fail.

The command used for focused checks was:

```bash
# Run only the new tests, with no network or paid calls
make test TEST_COMMAND='.venv/bin/python -m pytest -q tests/test_reader_test.py'
```

`make check` passed after retrying outside the sandbox.
Statement coverage: 99.14% (7,534 statements, 65 unrun; required floor: 98.50%).
Diagrams passed: 24/24. Lock check, lint, type checks, and the full test suite passed.
Raw gate output: `/tmp/deploydesk-reader-check.txt`.

The first sandbox attempt could not access uv's cache.
A temporary cache then hit a macOS system-configuration error.
The successful retry used the unchanged canonical gate, with no paid calls.

## Wording findings

### Should-fix

1. **`dev/skills/write-for-readers.md:34`:** “A description such as ‘a person's judgment’ … makes the reader translate it back.”
   ADR-0048 uses judgment for either a label or a review decision; replacing it with label changes the meaning.
   **Fix:** retain the instruction to use a term consistently, while allowing a defined term for those two sources together.
2. **`dev/skills/write-for-readers.md:86`:** “A judgment is a label in `evals/labels/`, or a review decision in `evals/adjudications/`.”
   This includes blank labels and uncertain review decisions, which the retest excludes.
   **Fix:** use separate items for labels with `needs_escalation` true/false and decisions with `escalation_necessary` necessary/unnecessary.
3. **`dev/skills/write-for-readers.md:92`:** “All the answers the retest compares”.
   Target questions and held-out questions are graded by the judge model.
   **Fix:** say “The answers to the 53 fixed questions”, then keep the three cases.
4. **`dev/skills/write-for-readers.md:114`:** “The person runs `make reader-test TEST=<name>`, which saves the model's reply there as `reply.md`.”
   That command prints an estimate and saves nothing.
   **Fix:** show the estimate command, then the person-run command with confirmation that saves the reply.
5. **`dev/skills/pre-publication-review.md:23`:** “on each document; its questions include what the product does and how to run it.”
   Run instructions are not every document's job; the ADR skill assigns them to the running guide.
   **Fix:** choose questions for each document's purpose and restore “where relevant” for run instructions.
6. **`dev/skills/pre-publication-review.md:25`:** “Save each reader's answer outside the folder that any reader reads.”
   Section 5 puts both the inputs and the reply in one folder. The command reads only the two named inputs.
   **Fix:** require excluding correct answers and earlier replies from the supplied context, rather than requiring another folder.
7. **`tests/test_plain_language.py:52`:** “the reader … doesn't know ring or task numbers, so comments name the behavior.”
   This accurately states the rationale. But section 1 now says only that readers do not know the numbers.
   It does not retain the explicit instruction that the test enforces.
   **Fix:** restore that instruction in the writing skill: comments and docstrings name behavior instead of ring or task labels.

### Nit

8. **`dev/skills/write-for-readers.md:114`:** “give it the passage and nothing else.”
   The prompt also supplies questions and instructions.
   **Fix:** say “Give it only the passage, questions, and prompt below.”
9. **`dev/skills/write-for-readers.md:89`:** “The other four code checks score every question as before.”
   The example never introduces those checks, and “every question” extends beyond the 53 fixed questions.
   **Fix:** introduce the checks and their purpose, and state that this applies to the 53 fixed questions.
10. **`dev/skills/write-for-readers.md:101`:** the sentence quoted at the start of this review.
    It combines the questions, source files, and hashes without first identifying the history file.
    **Fix:** introduce `prompt_loop/data/history.jsonl`, then use separate items for the questions, source files, and hashes.
11. **`dev/skills/write-for-readers.md:58`:** “`make review-scan` lists the longer ones.”
    The scan reads README, selected documents, and changed ADRs. It excludes skills, AGENTS, comments, and docstrings.
    **Fix:** state that limit beside the command.
12. **`dev/skills/write-for-readers.md:105`:** “Run this before handing off any ADR, README section or doc page.”
    The reason for testing with a smaller model comes after the instructions, despite section 2 requiring the reason first.
    **Fix:** move the explanation at line 142 before the steps.
13. **`dev/skills/write-adr.md:45`:** “A code name may appear once its sentence, or the sentence before, says what it is.”
    This repeats the introduction rule in the writing skill's section 3.
    **Fix:** point to that section. In lines 67–69, retain the ADR terminology-check step and refer to section 1 for the rule.
14. **`dev/skills/review-pr.md:8`:** “Output findings only”.
    The preceding line now requires three answers before the findings.
    **Fix:** say “After those three answers, output findings grouped …”.
15. **`dev/skills/write-for-readers.md:84`:** “before and after the edit”.
    The latest AGENTS wording requires the full term “prompt edit”; the same shortened term appears throughout this example.
    **Fix:** use “prompt edit” consistently in the example, including lines 86 and 93–95.

## Removed AGENTS rules and their current homes

Line numbers below refer to the working writing skill, not its staged first draft.

| Removed rule | Current home or missing text |
| --- | --- |
| First-time reader, possibly new to the field | Lines 23–33 define the reader and require first-use explanations |
| Explain specialist terms in the first sentence using them | Line 26 |
| Assume zero patience | No direct replacement; line 29 instead assumes one careful reading |
| Show an example or diagram before explanation | Line 49 deliberately changes the order: reason first, then example |
| Comment before each command in a code block | Line 62 |
| Every sentence names a count, file, behavior, or failure | Lines 60–61 cover numbers, names, files, rows, and checks; no exact universal replacement |
| Claim only what was checked | Line 57 |
| Use active voice | Line 53 |
| One instruction per step, at most 20 words, condition first | Line 58 |
| Other sentences at most 25 words | Line 58 |
| Limited adoption of ASD-STE100 | Line 66 |
| Ring and task numbers are internal; say what changed | Line 27 describes the reader's ignorance; the explicit instruction is missing, as finding 7 records |
| Read every sentence aloud to a newcomer; rewrite unclear sentences | No direct replacement; sections 5–6 replace self-assessment with a separate reader and review |
| Shorter and plainer always wins | No direct replacement; line 64 explicitly allows a longer clear version |
| Each language model's term ends in “model” | No equivalent sentence in the skill; the current AGENTS full-term rule and existing table supply the model names |

The concrete-word list, printed-count rule, and terms table remain in AGENTS.
The new precedence sentence would hide the conflicting answer-storage instruction in the pre-publication skill.
Finding 14 also makes the review-output exception explicit instead of relying on precedence.

## Other requested checks

- The introductory references to steps 1, 2, 3, 5, and 6 match what those sections do.
- Section 5's model, prompt, two input filenames, output filename, and human-run paid call match the implementation.
  Findings 4 and 8 record its command and context mismatches.
- ADR-0048 and the running guide agree on rescoring reused runs, retry answers, unchanged answer keys, and disagreements stopping before an estimate.
  The “After” example keeps those behaviors. Findings 2 and 3 identify its changed meaning.
- The “After” example's first-retest count of three affected questions matches ADR-0048's Context.
  The ADR separately records eight answer-key disagreements overall; those are different counts.
- The pointers to sections 5 and 6 exist. The other edited pointers name the correct skill.
- `write-readme.md` and `update-architecture.md` add no copied general writing rule in their edited lines.
  Their remaining rules concern document structure, tables, and diagrams.
- `write-adr.md` still repeats general wording rules at the locations in finding 13.
- The ADR template and ADR skill agree on Context and Decision. Neither sets a Context length.
- The AGENTS Skills entry and wording-review checklist point to the working writing skill correctly.

## Documentation handoff

The user reserved the running guide and other documents for Claude Code.
That handoff needs the reader-test target, four settings, estimate output, refusal output, and confirmed-call output.
The architecture guide also needs the new Anthropic client option's contract and the development command's use of it.
These document changes were not made, as requested.

## Decisions

Claude Code checked each finding against the code and the documents, then changed the wording.

- **Applied:** findings 1 to 15, and the three answers to section 6's questions.
  - Finding 7: section 1 of the skill again says to describe the change instead of naming a ring
    or task number.
  - Finding 11: the scan reads `README.md`, `docs/` and changed ADRs, and the skill now says so.
  - Finding 12: section 5 now gives the reason for a smaller model before its steps.
  - Finding 13: the ADR skill's Context item points to section 3 of the writing skill.
- **Also changed:** the person named the 53 questions "frozen 53 eval questions". `AGENTS.md` gains
  that term, and the skill's example uses it.
- **Not changed:** ARCHITECTURE. The new client option is used only by a developer command, which
  ARCHITECTURE doesn't describe. No module, flow or worked example there changes.
- **`.env.example`:** `READER_TEST_MODEL` is now blank, so the default lives only in code and in the
  skill, which a test keeps equal.
