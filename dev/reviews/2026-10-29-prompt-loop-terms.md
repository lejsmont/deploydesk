# Prompt-loop wording changes — 2026-10-29

The approved task changes text people read in the prompt loop's commands and review pages.
Page 3 explains the target questions, held-out questions, and frozen 53 eval questions.
Its rule-3 sentence spells out when a second failed answer breaks the rule.

The complete table lists every changed string constant or f-string in the implementation, compared with the starting revision.
Expressions remain as templates. HTML markup remains so the list matches the source.
Adjacent literal parts are joined. A new explanation has no old text.
Source locations refer to the current files; old line numbers refer to the starting revision.

JSON field names, history row kinds, refusal check ids, log event names, command names, and existing identifiers stay unchanged.
New retests save the full status wording where the status is written. Page 3 displays that saved value without rewriting it.
Existing saved retests and the history file are not rewritten. Hand edits keep their separate meaning.
No prompt file or model instruction changes. The JavaScript files needed no wording changes.
The same commit updates every quote of this output in `docs/running.md`.

## Verification

- The new three-group test failed before the page change and passed afterwards.
- Removing each group explanation, or the rule-3 sentence, made that test fail again.
- The updated saved-status assertion failed while the writer still returned the old wording.
- The obsolete display-conversion checks and the uncommitted LEARNINGS entry about that decision were removed.
- Focused follow-up cases passed: 9.
- `make check` passed for the follow-up: statement coverage 99.14%; diagrams passed 24/24. Lock check, lint, type checks, and tests passed.
- Independent review found no blocker, should-fix, or nit findings.

## Follow-up corrections

These nine strings changed from the previously staged version to this follow-up.
The page title also supplies its main heading. The legend and navigation link are listed separately.
The display-only status rewrite and its comment were removed; the status row below is the writer's saved value.

| Current location | Previously staged string | Follow-up string |
| --- | --- | --- |
| `prompt_loop/retest.py:147` | ``not reproduced: it passed before the edit`` | ``not reproduced: it passed without the prompt edit`` |
| `prompt_loop/result.py:113` | ``Judge model without the prompt edit`` | ``Judge model grading, without the prompt edit`` |
| `prompt_loop/result.py:115` | ``Judge model with the prompt edit`` | ``Judge model grading, with the prompt edit`` |
| `prompt_loop/retest.py:410` | ``With the prompt edit: answering once more the frozen 53 eval questions that started failing.`` | ``With the prompt edit: a second answer for each frozen 53 eval question that started failing.`` |
| `prompt_loop/judge.py:121` | ``Estimated judge model cost: ${cost:.4f}. Answers to grade: {count}; {provider}/{model}.`` | ``Estimated judge model cost: ${cost:.4f}. Answers to grade: {count}. Judge model: {provider}/{model}.`` |
| `prompt_loop/propose.py:214` | ``The proposer model step supports only PROPOSER_PROVIDER=anthropic; set it in .env, or leave it blank.`` | ``make loop-propose supports only PROPOSER_PROVIDER=anthropic; set it in .env, or leave it blank.`` |
| `prompt_loop/review.py:222` | ``Is this fix right?`` | ``Is this prompt edit right?`` |
| `prompt_loop/review.py:253` | ``Is this fix right?`` | ``Is this prompt edit right?`` |
| `prompt_loop/review_server.py:48` | ``Page 2: is this fix right?`` | ``Page 2: is this prompt edit right?`` |

The estimate row uses `{count}`, `{provider}`, and `{model}` for the number of answers and the configured judge model.

## Complete old and new string list

String entries: 139.

| Current location | Old string and old line | Current string |
| --- | --- | --- |
| `prompt_loop/check.py:38` | line 38: ``provider for the judge`` | ``provider for the judge model`` |
| `prompt_loop/check.py:40` | line 40: ``key for the judge`` | ``key for the judge model`` |
| `prompt_loop/check.py:41` | line 41: ``judge price per million input tokens`` | ``judge model price per million input tokens`` |
| `prompt_loop/check.py:42` | line 42: ``judge price per million output tokens`` | ``judge model price per million output tokens`` |
| `prompt_loop/check.py:43` | line 43: ``provider for the model that suggests prompt edits`` | ``provider for the proposer model`` |
| `prompt_loop/check.py:44` | line 44: ``name of the model that suggests prompt edits`` | ``name of the proposer model`` |
| `prompt_loop/check.py:45` | line 45: ``key for the model that suggests prompt edits`` | ``key for the proposer model`` |
| `prompt_loop/check.py:46` | line 46: ``price per million input tokens for the model that suggests prompt edits`` | ``price per million input tokens for the proposer model`` |
| `prompt_loop/check.py:47` | line 47: ``price per million output tokens for the model that suggests prompt edits`` | ``price per million output tokens for the proposer model`` |
| `prompt_loop/edit_checks.py:104` | line 104: ``No target answer used this prompt file.`` | ``No answer to a target question used this prompt file.`` |
| `prompt_loop/edit_checks.py:121` | line 121: ``One edit may add at most 300 characters.`` | ``One prompt edit may add at most 300 characters.`` |
| `prompt_loop/edit_checks.py:151` | line 151: ``Every edit needs at least one target.`` | ``Every prompt edit needs at least one target question.`` |
| `prompt_loop/group.py:144` | line 144: ``Judge rows need one answers-file SHA-256`` | ``Verdict rows need one answers-file SHA-256`` |
| `prompt_loop/group.py:147` | line 147: ``Judge rows disagree on the judge settings`` | ``Verdict rows disagree on the judge model settings`` |
| `prompt_loop/group.py:149` | line 149: ``The newest judge file can't be read, or doesn't match its answers file; run make loop-judge CONFIRM=1 again.`` | ``The newest verdicts file can't be read, or doesn't match its answers file; run make loop-judge CONFIRM=1 again.`` |
| `prompt_loop/group.py:158` | line 158: ``No answers file matches the judge's SHA-256`` | ``No answers file matches the verdicts file's SHA-256`` |
| `prompt_loop/group.py:160` | line 160: ``No readable answers file matches the newest judge file; run make loop-judge CONFIRM=1 to grade the newest answers.`` | ``No readable answers file matches the newest verdicts file; run make loop-judge CONFIRM=1 to grade the newest answers.`` |
| `prompt_loop/group.py:166` | line 166: ``The newest judge file can't be read, or doesn't match its answers file; run make loop-judge CONFIRM=1 again.`` | ``The newest verdicts file can't be read, or doesn't match its answers file; run make loop-judge CONFIRM=1 again.`` |
| `prompt_loop/group.py:169` | line 169: ``The newest judge file can't be read, or doesn't match its answers file; run make loop-judge CONFIRM=1 again.`` | ``The newest verdicts file can't be read, or doesn't match its answers file; run make loop-judge CONFIRM=1 again.`` |
| `prompt_loop/group.py:305` | line 305: ``These groups were saved earlier for the newest judge file; nothing was rewritten.`` | ``These groups were saved earlier for the newest verdicts file; nothing was rewritten.`` |
| `prompt_loop/history.py:144` | line 144: ``f'Fix row {number}: targets must list non-empty question ids.'`` | ``f'Fix row {number}: list target questions as non-empty question ids.'`` |
| `prompt_loop/history.py:255` | line 255: ``History already exists; keep it and use make loop-record-edit for outside edits.`` | ``History already exists; keep it and use make loop-record-edit for hand edits.`` |
| `prompt_loop/history.py:266` | line 266: ``History already exists; keep it and use make loop-record-edit for outside edits.`` | ``History already exists; keep it and use make loop-record-edit for hand edits.`` |
| `prompt_loop/history.py:301` | line 301: ``f'Fix row {number}: no applied edit remains for this change.'`` | ``f'Fix row {number}: no applied prompt edit or hand edit remains for this change.'`` |
| `prompt_loop/history.py:318` | line 318: ``f'Fix row {number}: this change already has an applied edit.'`` | ``f'Fix row {number}: this change already has an applied prompt edit or hand edit.'`` |
| `prompt_loop/history.py:331` | line 331: ``f'{name} differs; run make loop-record-edit FILE={name} REASON="explain the edit".'`` | ``f'{name} differs; run make loop-record-edit FILE={name} REASON="explain the hand edit".'`` |
| `prompt_loop/history.py:377` | line 377: ``This change already has an applied edit; use a new change id.`` | ``This change already has an applied prompt edit or hand edit; use a new change id.`` |
| `prompt_loop/history.py:386` | line 386: ``Set CHANGE to an accepted change or an outside edit from make loop-history.`` | ``Set CHANGE to an accepted change or a hand edit from make loop-history.`` |
| `prompt_loop/history.py:451` | line 451: ``Revert only an accepted change or an outside edit; finish its retest first.`` | ``Revert only an accepted change or a hand edit; finish its retest first.`` |
| `prompt_loop/judge.py:51` | line 51: ``f'No {suffix} file in {directory}; run make loop-{('answer' if suffix == 'answers' else 'judge')} first.'`` | ``f'No {('verdicts' if suffix == 'judge' else suffix)} file in {directory}; run make loop-{('answer' if suffix == 'answers' else 'judge')} first.'`` |
| `prompt_loop/judge.py:121` | line 121: ``f'Estimated judge cost: ${cost:.4f} for {len(answers)} answers; {configuration.provider}/{configuration.model}.'`` | ``f'Estimated judge model cost: ${cost:.4f}. Answers to grade: {len(answers)}. Judge model: {configuration.provider}/{configuration.model}.'`` |
| `prompt_loop/judge.py:127` | line 127: ``No verdicts requested. Run with CONFIRM=1 to call the judge.`` | ``No verdicts requested. Run with CONFIRM=1 to call the judge model.`` |
| `prompt_loop/judge.py:132` | line 132: ``f'The judge failed {len(result.failures)} of {len(answers)} answers: {', '.join(result.failures)}.'`` | ``f'Answers failed by the judge model: {len(result.failures)} of {len(answers)}. Failures: {', '.join(result.failures)}.'`` |
| `prompt_loop/judge.py:133` | line 133: ``f'The judge failed none of the {len(answers)} answers.'`` | ``f'Answers failed by the judge model: 0 of {len(answers)}.'`` |
| `prompt_loop/judge.py:135` | line 135: ``f'Judge results: {path}. {result.failed} of {len(answers)} answers have no verdict; run make loop-judge CONFIRM=1 again.'`` | ``f'Judge model results: {path}. Answers with no verdict: {result.failed} of {len(answers)}; run make loop-judge CONFIRM=1 again.'`` |
| `prompt_loop/judge.py:138` | line 138: ``f'Judge results: {path}'`` | ``f'Judge model results: {path}'`` |
| `prompt_loop/judge.py:138` | line 138: ``No usable judge verdicts; check the judge settings with make loop-check.`` | ``No usable judge model verdicts; check the judge model settings with make loop-check.`` |
| `prompt_loop/judge.py:177` | line 177: ``f'Partial judge results: {path}, {completed} of {len(answers)} answers.'`` | ``f'Partial judge model results: {path}. Answers graded: {completed} of {len(answers)}.'`` |
| `prompt_loop/next_step.py:34` | line 34: ``f'make loop-record-edit FILE={name} REASON="explain the edit"'`` | ``f'make loop-record-edit FILE={name} REASON="explain the hand edit"'`` |
| `prompt_loop/next_step.py:60` | line 60: ``The newest saved answers have no judge file`` | ``The newest saved answers have no verdicts file`` |
| `prompt_loop/next_step.py:77` | line 77: ``A suggested edit has no choice on page 2`` | ``A suggested prompt edit has no choice on page 2`` |
| `prompt_loop/propose.py:133` | line 133: ``f'Proposer client error: {type(exc).__name__}.'`` | ``f'Proposer model client error: {type(exc).__name__}.'`` |
| `prompt_loop/propose.py:200` | line 200: ``No groups for the newest judge file; run make loop-review first.`` | ``No groups for the newest verdicts file; run make loop-review first.`` |
| `prompt_loop/propose.py:214` | line 214: ``The proposer step supports only PROPOSER_PROVIDER=anthropic; set it in .env, or leave it blank.`` | ``make loop-propose supports only PROPOSER_PROVIDER=anthropic; set it in .env, or leave it blank.`` |
| `prompt_loop/propose.py:229` | line 229: ``No failure is marked real, so no edit is needed.`` | ``No failure is marked real, so no prompt edit is needed.`` |
| `prompt_loop/propose.py:233` | line 233: ``Every group already has a usable reply. Review the edits with make loop-review.`` | ``Every group already has a usable reply. Review the prompt edits with make loop-review.`` |
| `prompt_loop/propose.py:246` | line 246: ``No edits requested. Run with CONFIRM=1 to call the model.`` | ``No prompt edits requested. Run with CONFIRM=1 to call the proposer model.`` |
| `prompt_loop/propose.py:253` | line 253: ``f'Proposer client error: {type(exc).__name__}.'`` | ``f'Proposer model client error: {type(exc).__name__}.'`` |
| `prompt_loop/propose.py:267` | line 267: ``Proposer usage counters moved backwards.`` | ``Proposer model usage counters moved backwards.`` |
| `prompt_loop/propose.py:269` | line 269: ``f'Proposer client error: {type(exc).__name__}.'`` | ``f'Proposer model client error: {type(exc).__name__}.'`` |
| `prompt_loop/propose.py:302` | line 302: ``f'{prefix} Edits suggested: {count}. Edits refused: {len(changes) - count}. Not addressed: {len(not_addressed)}.'`` | ``f'{prefix} Prompt edits suggested: {count}. Prompt edits refused: {len(changes) - count}. Not addressed: {len(not_addressed)}.'`` |
| `prompt_loop/propose.py:309` | line 309: ``f'Record suggested edits for {groups_path.name}'`` | ``f'Record suggested prompt edits for {groups_path.name}'`` |
| `prompt_loop/propose.py:311` | line 311: ``Next: review the edits with make loop-review.`` | ``Next: review the prompt edits with make loop-review.`` |
| `prompt_loop/result.py:36` | line 36: ``Accept the edit`` | ``Accept the prompt edit`` |
| `prompt_loop/result.py:37` | line 37: ``Reject the edit`` | ``Reject the prompt edit`` |
| `prompt_loop/result.py:53` | line 53: ``f'Accept {change_id}, an edit to {file}'`` | ``f'Accept {change_id}, a prompt edit to {file}'`` |
| `prompt_loop/result.py:60` | line 60: ``Verdict: failed. A prompt snapshot changed beyond the edit, so the retest stopped before answering again.`` | ``Verdict: failed. A prompt snapshot changed beyond the prompt edit, so the retest stopped before answering again.`` |
| `prompt_loop/result.py:62` | line 62: ``Verdict: failed. make check failed with the edit applied, so the retest stopped before answering again.`` | ``Verdict: failed. make check failed with the prompt edit applied, so the retest stopped before answering again.`` |
| `prompt_loop/result.py:64` | line 64: ``Verdict: passed. The edit met all three rules.`` | ``Verdict: passed. The prompt edit met all three rules.`` |
| `prompt_loop/result.py:72` | line 72: ``No verdict. The judge couldn't grade these answers: `` | ``No verdict. The judge model couldn't grade these answers: `` |
| `prompt_loop/result.py:73` | line 73: ``No verdict. No target failed in at least 2 of its 3 answers before the edit, so there was nothing to fix.`` | ``No verdict. No target question failed in at least 2 of its 3 answers without the prompt edit, so there was nothing to fix.`` |
| `prompt_loop/result.py:83` | line 83: ``Answered again with the edit`` | ``Answered once more with the prompt edit`` |
| `prompt_loop/result.py:84` | line 83: ``f'{side.capitalize()} the edit'`` | ``f'{('Without' if side == 'before' else 'With')} the prompt edit'`` |
| `prompt_loop/result.py:97` | line 96: ``f'<h5>The judge&#x27;s reason</h5><pre>{escape(judges[index]['reason'])}</pre>'`` | ``f'<h5>The judge model&#x27;s reason</h5><pre>{escape(judges[index]['reason'])}</pre>'`` |
| `prompt_loop/result.py:113` | line 112: ``Answers before the edit`` | ``Answers without the prompt edit`` |
| `prompt_loop/result.py:113` | line 112: ``Judge before the edit`` | ``Judge model grading, without the prompt edit`` |
| `prompt_loop/result.py:114` | line 113: ``The 53 before the edit`` | ``The frozen 53 eval questions without the prompt edit`` |
| `prompt_loop/result.py:114` | line 113: ``Answers after the edit`` | ``Answers with the prompt edit`` |
| `prompt_loop/result.py:115` | line 114: ``Judge after the edit`` | ``Judge model grading, with the prompt edit`` |
| `prompt_loop/result.py:115` | line 114: ``The 53 after the edit`` | ``The frozen 53 eval questions with the prompt edit`` |
| `prompt_loop/result.py:116` | line 115: ``The 53 answered again`` | ``The frozen 53 eval questions answered once more`` |
| `prompt_loop/result.py:146` | line 145: ``f'<p>Rule 1: more than half the targets that failed before must be fixed. Targets fixed: {summary['fixed']} of {summary['reproduced']}.</p>'`` | ``f'<p>Rule 1: more than half the target questions that failed without the prompt edit must be fixed. Target questions fixed: {summary['fixed']} of {summary['reproduced']}.</p>'`` |
| `prompt_loop/result.py:148` | line 147: ``f'<p>Rule 3: no question of the 53 that passed before may fail twice with the edit. Questions that failed twice: {len(summary['failed_twice'])}.</p>'`` | ``f'<p>Rule 3: no frozen 53 eval question may go from passing to failing. If one fails with the prompt edit, the retest answers it once more, and it breaks this rule only if that answer fails too. Questions that failed twice: {len(summary['failed_twice'])}.</p>'`` |
| `prompt_loop/result.py:150` | line 148: ``Targets`` | ``Target questions`` |
| `prompt_loop/result.py:150` | (new text) | ``The questions this prompt edit aims to fix. The judge model grades each answer.`` |
| `prompt_loop/result.py:151` | (new text) | ``The proposer model never sees these questions. The judge model grades each answer, so it can see a statement the passages don't support.`` |
| `prompt_loop/result.py:154` | line 150: ``f'<h2>{label}</h2>'`` | ``f'<h2>{label}</h2><p>{explanation}</p>'`` |
| `prompt_loop/result.py:156` | line 152: ``f'<article><h3>{escape(case_id)}</h3><p>Passes before: {count['before']} of 3. Passes after: {count['after']} of 3.</p><p>{escape(count['status'])}</p>'`` | ``f'<article><h3>{escape(case_id)}</h3><p>Passes without the prompt edit: {count['before']} of 3. Passes with the prompt edit: {count['after']} of 3.</p><p>{escape(count['status'])}</p>'`` |
| `prompt_loop/result.py:162` | line 158: ``f'<h2>The 53</h2><p>Passes before the edit: {comparison['before_passes']} of 53. Passes after: {after_passes}.</p><p>Run before the edit: {escape(comparison['before_run'])}. Reused: {('yes' if comparison['reused'] else 'no')}.</p>'`` | ``f'<h2>The frozen 53 eval questions</h2><p>Code checks score each answer, with no model. They can catch a changed handoff, citation or look-up that the judge model misses.</p><p>Passes without the prompt edit: {comparison['before_passes']} of 53. Passes with the prompt edit: {after_passes}.</p><p>Run without the prompt edit: {escape(comparison['before_run'])}. Reused: {('yes' if comparison['reused'] else 'no')}.</p>'`` |
| `prompt_loop/result.py:166` | line 161: ``f'Passed before the edit: {('yes' if count['before'] else 'no')}. Passed after: {('yes' if count['after'] else 'no')}.'`` | ``f'Passed without the prompt edit: {('yes' if count['before'] else 'no')}. Passed with the prompt edit: {('yes' if count['after'] else 'no')}.'`` |
| `prompt_loop/result.py:168` | line 163: ``f' Passed when answered again: {('yes' if count['retry'] else 'no')}.'`` | ``f' Passed when answered once more: {('yes' if count['retry'] else 'no')}.'`` |
| `prompt_loop/result.py:173` | line 168: ``Targets and held-out questions`` | ``Target questions and held-out questions`` |
| `prompt_loop/result.py:174` | line 169: ``The 53`` | ``The frozen 53 eval questions`` |
| `prompt_loop/result.py:177` | line 172: ``f'<h3>{label}: cut-off replies</h3><p>Answers whose first reply was cut off, before the edit: {before['first']}. After: {after['first']}.</p><p>Answers cut off twice, before the edit: {before['twice']}. After: {after['twice']}.</p>'`` | ``f'<h3>{label}: cut-off replies</h3><p>Answers whose first reply was cut off, without the prompt edit: {before['first']}. With the prompt edit: {after['first']}.</p><p>Answers cut off twice, without the prompt edit: {before['twice']}. With the prompt edit: {after['twice']}.</p>'`` |
| `prompt_loop/result.py:186` | line 181: ``<fieldset><legend>Decide on this edit</legend>`` | ``<fieldset><legend>Decide on this prompt edit</legend>`` |
| `prompt_loop/result.py:189` | line 184: ``f'''</fieldset><label>Reason (optional). The proposer reads a reject reason the next time it writes an edit for these targets, so don't quote a held-out question.<textarea maxlength="{MAX_REASON_CHARS}"></textarea></label><button id="save" type="button">Save decision</button><p id="status" role="status"></p><pre id="commands"></pre>'''`` | ``f'''</fieldset><label>Reason (optional). The proposer model reads a reject reason the next time it writes a prompt edit for these target questions. Don't quote a held-out question.<textarea maxlength="{MAX_REASON_CHARS}"></textarea></label><button id="save" type="button">Save decision</button><p id="status" role="status"></p><pre id="commands"></pre>'''`` |
| `prompt_loop/retest.py:116` | line 116: ``Commit the history file first, so the base commit holds this edit:\ngit add -- prompt_loop/data/history.jsonl\ngit commit -m 'Record approved prompt edit'`` | ``Commit the history file first, so the base commit holds this prompt edit:\ngit add -- prompt_loop/data/history.jsonl\ngit commit -m 'Record approved prompt edit'`` |
| `prompt_loop/retest.py:147` | line 147: ``not reproduced: it passed before the edit`` | ``not reproduced: it passed without the prompt edit`` |
| `prompt_loop/retest.py:181` | line 181: ``f'The snapshot {old['case']} changed outside the edit.'`` | ``f'The snapshot {old['case']} changed outside the prompt edit.'`` |
| `prompt_loop/retest.py:276` | line 276: ``make check failed with the edit applied, so the retest stopped. The last 20 lines of its output:`` | ``make check failed with the prompt edit applied, so the retest stopped. The last 20 lines of its output:`` |
| `prompt_loop/retest.py:297` | line 297: ``f'{side.capitalize()} the edit: answering the targets and held-out questions.'`` | ``f'{('Without' if side == 'before' else 'With')} the prompt edit: answering the target questions and held-out questions.'`` |
| `prompt_loop/retest.py:303` | line 303: ``f'{side.capitalize()} the edit: the judge grades those answers.'`` | ``f'{('Without' if side == 'before' else 'With')} the prompt edit: the judge model grades those answers.'`` |
| `prompt_loop/retest.py:374` | line 374: ``Before the edit: reusing the saved run of the 53.`` | ``Without the prompt edit: reusing the saved run of the frozen 53 eval questions.`` |
| `prompt_loop/retest.py:377` | line 377: ``Before the edit: answering the 53.`` | ``Without the prompt edit: answering the frozen 53 eval questions.`` |
| `prompt_loop/retest.py:379` | line 379: ``Applying the edit.`` | ``Applying the prompt edit.`` |
| `prompt_loop/retest.py:383` | line 383: ``Recording the prompt snapshots, and checking that only the edit changed them.`` | ``Recording the prompt snapshots, and checking that only the prompt edit changed them.`` |
| `prompt_loop/retest.py:391` | line 391: ``Running make check with the edit applied.`` | ``Running make check with the prompt edit applied.`` |
| `prompt_loop/retest.py:403` | line 403: ``After the edit: answering the 53.`` | ``With the prompt edit: answering the frozen 53 eval questions.`` |
| `prompt_loop/retest.py:410` | line 410: ``After the edit: answering again the questions of the 53 that started failing.`` | ``With the prompt edit: a second answer for each frozen 53 eval question that started failing.`` |
| `prompt_loop/retest.py:470` | line 470: ``Next: make loop-result, to decide on the edit.`` | ``Next: make loop-result, to decide on the prompt edit.`` |
| `prompt_loop/retest.py:510` | line 510: ``No approved edit is waiting. Run make loop-next to see the next step.`` | ``No approved prompt edit is waiting. Run make loop-next to see the next step.`` |
| `prompt_loop/retest.py:519` | line 519: ``f"Target {target} isn't in evals/datasets/loop_working.jsonl, so the retest can't ask it again. Reject the edit on page 2 with make loop-review."`` | ``f"Target question {target} isn't in evals/datasets/loop_working.jsonl, so the retest can't ask it again. Reject the prompt edit on page 2 with make loop-review."`` |
| `prompt_loop/retest.py:536` | line 536: ``f'Edit to retest: {edit['change_id']}, {edit['file']}.'`` | ``f'Prompt edit to retest: {edit['change_id']}, {edit['file']}.'`` |
| `prompt_loop/retest.py:537` | line 537: ``f'Targets: {len(edit['targets'])}. Held-out questions: {len(held)}. Answers for each, before and after the edit: {REPEATS}.'`` | ``f'Target questions: {len(edit['targets'])}. Held-out questions: {len(held)}. Answers for each, without and with the prompt edit: {REPEATS}.'`` |
| `prompt_loop/retest.py:538` | line 538: ``f'Run of the 53 before the edit: reused {history.display_path(reused)}.'`` | ``f'Run of the frozen 53 eval questions without the prompt edit: reused {history.display_path(reused)}.'`` |
| `prompt_loop/retest.py:539` | line 539: ``Run of the 53 before the edit: none saved for these prompts and this answer model, so the retest answers them.`` | ``Run of the frozen 53 eval questions without the prompt edit: none saved for these prompts and this answer model, so the retest answers them.`` |
| `prompt_loop/retest.py:540` | line 540: ``f'Estimated cost: about ${estimate:.2f}; each question of the 53 answered again adds about ${unit_answer:.2f}. Answer model: {live.provider}/{live.model}. Judge: {configuration.provider}/{configuration.model}.'`` | ``f'Estimated cost: about ${estimate:.2f}; each frozen 53 eval question answered once more adds about ${unit_answer:.2f}. Answer model: {live.provider}/{live.model}. Judge model: {configuration.provider}/{configuration.model}.'`` |
| `prompt_loop/review.py:34` | line 34: ``The answers or judge file is missing or has changed since grouping; run make loop-judge CONFIRM=1 again.`` | ``The answers or verdicts file is missing or has changed since grouping; run make loop-judge CONFIRM=1 again.`` |
| `prompt_loop/review.py:36` | line 36: ``Edits were already suggested from these answers, so the choices below can't change.`` | ``Prompt edits were already suggested from these answers, so the choices below can't change.`` |
| `prompt_loop/review.py:37` | line 37: ``Edits were already suggested from these answers, so this choice can't change.`` | ``Prompt edits were already suggested from these answers, so this choice can't change.`` |
| `prompt_loop/review.py:38` | line 38: ``The suggested edits changed after this page opened. Run make loop-review again.`` | ``The suggested prompt edits changed after this page opened. Run make loop-review again.`` |
| `prompt_loop/review.py:86` | line 86: ``f'"No" answers: {count} of the last {len(recent)} for this judge model and judge prompt.'`` | ``f'"No" answers: {count} of the last {len(recent)} for this judge model and its prompt.'`` |
| `prompt_loop/review.py:87` | line 87: ``No answers yet for this judge model and judge prompt.`` | ``No answers yet for this judge model and its prompt.`` |
| `prompt_loop/review.py:88` | line 88: ``More than 2 of the last 20 answers are "no", so the rule says to fix the judge before you trust its failures. A person changes the judge's prompt or model; the loop never does.`` | ``More than 2 of the last 20 answers are "no", so the rule says to fix the judge model before you trust its failures. A person changes the judge model or its prompt; the loop never does.`` |
| `prompt_loop/review.py:91` | line 91: ``The rule says to fix the judge when more than 2 of the last 20 answers are "no".`` | ``The rule says to fix the judge model when more than 2 of the last 20 answers are "no".`` |
| `prompt_loop/review.py:92` | line 92: ``f'<h2>Judge check</h2><p>{_escape(line)}</p><p>{_escape(rule)}</p>'`` | ``f'<h2>Judge model check</h2><p>{_escape(line)}</p><p>{_escape(rule)}</p>'`` |
| `prompt_loop/review.py:112` | line 112: ``f'<p>What the judge found: {_escape('; '.join(failure.kinds))}.</p>'`` | ``f'<p>What the judge model found: {_escape('; '.join(failure.kinds))}.</p>'`` |
| `prompt_loop/review.py:117` | line 117: ``f'<p>The judge says a person was needed: {('yes' if judge.judge_needs_escalation else 'no')}.</p>'`` | ``f'<p>The judge model says a person was needed: {('yes' if judge.judge_needs_escalation else 'no')}.</p>'`` |
| `prompt_loop/review.py:118` | line 118: ``f'<h3>The judge&#x27;s reason</h3><pre>{_escape(judge.reason)}</pre>'`` | ``f'<h3>The judge model&#x27;s reason</h3><pre>{_escape(judge.reason)}</pre>'`` |
| `prompt_loop/review.py:147` | line 147: ``<p>The judge failed each answer below. Read the evidence, then choose yes or no. The model that suggests prompt edits sees only the failures you mark real. The page saves each choice as soon as you make it. Once the card shows &quot;Saved.&quot;, you can close this page and come back.</p>`` | ``<p>The judge model failed each answer below. Read the evidence, then choose yes or no. The proposer model suggests prompt edits and sees only the failures you mark real. The page saves each choice as soon as you make it. Once the card shows &quot;Saved.&quot;, you can close this page and come back.</p>`` |
| `prompt_loop/review.py:151` | line 151: ``f'<p>Groups file: {_escape(history.display_path(groups_path))}. Judge: {_escape(saved.judge_provider)}/{_escape(saved.judge_model)}.</p>'`` | ``f'<p>Groups file: {_escape(history.display_path(groups_path))}. Judge model: {_escape(saved.judge_provider)}/{_escape(saved.judge_model)}.</p>'`` |
| `prompt_loop/review.py:164` | line 164: ``f'<p>{_escape(flag.question_id)} (answer {flag.answer_index + 1}): {_escape(flag.reason)}. What the judge found: {_escape('; '.join(flag.kinds))}.</p>'`` | ``f'<p>{_escape(flag.question_id)} (answer {flag.answer_index + 1}): {_escape(flag.reason)}. What the judge model found: {_escape('; '.join(flag.kinds))}.</p>'`` |
| `prompt_loop/review.py:192` | line 192: ``This edit has been retested, or is being retested, so its choice can't change here.`` | ``This prompt edit has been retested, or is being retested, so its choice can't change here.`` |
| `prompt_loop/review.py:212` | line 212: ``f'<p>Why the model suggests it: {_escape(edit['reason'])}</p>'`` | ``f'<p>Why the proposer model suggests it: {_escape(edit['reason'])}</p>'`` |
| `prompt_loop/review.py:219` | line 219: ``f'<p>{_escape(failure.question_id)} (answer {failure.answer_index + 1}): {_escape('; '.join(failure.kinds))}. The judge&#x27;s reason: {_escape(judges[failure.answer_index].reason)}</p>'`` | ``f'<p>{_escape(failure.question_id)} (answer {failure.answer_index + 1}): {_escape('; '.join(failure.kinds))}. The judge model&#x27;s reason: {_escape(judges[failure.answer_index].reason)}</p>'`` |
| `prompt_loop/review.py:222` | line 222: ``<fieldset><legend>Is this fix right?</legend>`` | ``<fieldset><legend>Is this prompt edit right?</legend>`` |
| `prompt_loop/review.py:223` | line 223: ``Approve: retest this edit`` | ``Approve: retest this prompt edit`` |
| `prompt_loop/review.py:223` | line 223: ``Reject: don't use this edit`` | ``Reject: don't use this prompt edit`` |
| `prompt_loop/review.py:249` | line 249: ``No edit passed the checks, so there is nothing to decide here.`` | ``No prompt edit passed the checks, so there is nothing to decide here.`` |
| `prompt_loop/review.py:251` | line 251: `` Every edit has a decision. Stop the server with Ctrl+C in its terminal.`` | `` Every prompt edit has a decision. Stop the server with Ctrl+C in its terminal.`` |
| `prompt_loop/review.py:253` | line 253: ``Is this fix right?`` | ``Is this prompt edit right?`` |
| `prompt_loop/review.py:254` | line 254: ``<p>The model that suggests prompt edits wrote each edit below, and code checked it. Read the old and new text and the failures it should fix, then approve or reject it. Only an approved edit goes on to a retest, which costs money. The page saves each choice as soon as you make it. Once the card shows &quot;Saved.&quot;, you can close this page and come back.</p>`` | ``<p>The proposer model suggests prompt edits. It suggested each prompt edit below, and code checked it. Read the old and new text and the failures it should fix, then approve or reject it. Only an approved prompt edit goes on to a retest, which costs money. The page saves each choice as soon as you make it. Once the card shows &quot;Saved.&quot;, you can close this page and come back.</p>`` |
| `prompt_loop/review.py:259` | line 259: ``f'<p>Groups file: {_escape(history.display_path(groups_path))}. Model that suggested the edits: {_escape(', '.join(models))}.</p><p id="progress">{progress}</p>'`` | ``f'<p>Groups file: {_escape(history.display_path(groups_path))}. Proposer model: {_escape(', '.join(models))}.</p><p id="progress">{progress}</p>'`` |
| `prompt_loop/review.py:268` | line 268: ``<section><h2>Failures without an edit</h2>`` | ``<section><h2>Failures without a prompt edit</h2>`` |
| `prompt_loop/review.py:273` | line 273: ``<section><h2>Refused edits</h2><p>Code refused these edits before review, so they take no choice.</p>`` | ``<section><h2>Refused prompt edits</h2><p>Code refused these prompt edits before review, so they take no choice.</p>`` |
| `prompt_loop/review.py:278` | line 278: `` This edit names a file the loop may not edit, so it needs a person.`` | `` This prompt edit names a file the loop may not edit, so it needs a person.`` |
| `prompt_loop/review.py:369` | line 369: ``This edit isn't waiting for a decision. Reload the page.`` | ``This prompt edit isn't waiting for a decision. Reload the page.`` |
| `prompt_loop/review.py:452` | line 452: ``f'Record {('edit decisions' if page_two else 'page 1 answers')} for {path.name}'`` | ``f'Record {('prompt edit decisions' if page_two else 'page 1 answers')} for {path.name}'`` |
| `prompt_loop/review_server.py:48` | line 48: ``f' <a href="{prefix}edits">Page 2: is this fix right?</a>'`` | ``f' <a href="{prefix}edits">Page 2: is this prompt edit right?</a>'`` |
