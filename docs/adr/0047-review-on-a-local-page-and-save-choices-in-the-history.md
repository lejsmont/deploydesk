# ADR-0047: A person reviews the prompt loop's failures on a local page, and each choice goes into the history file

- **Status:** Accepted
- **Date:** 2026-10-24
- **Ring:** 7

## Context

The prompt loop stops at a person three times. The first stop asks whether each failure the judge
found is real. This repository has a rule for any review of saved model output. A person reads it
on a browser page, and the choices reach the data only through code that checks them. The earlier
review pages here are single HTML files, whose choices stay in the browser until the person exports
a file and imports it. The loop also needs choices from earlier runs, to count how often the person
said the judge was wrong.

## Decision

`make loop-review` starts a small web server that only the person's own machine can reach, at
`127.0.0.1`. Every address it serves starts with a new random token. A request without it gets
`Not found.` The page shows each failure with its evidence. The server saves each
choice the moment the person makes it, after checking the failure, the value and the groups
file's SHA-256. Each choice becomes a row in the history file, which Git keeps. The page counts
the "no" answers among the person's last 20, for the same judge model and judge prompt, from
every run. This record covers page 1. The pages for edits and retests will run on the same server.

Terms used here:
- **Judge:** a language model that grades saved answers, with no answer key.
- **Failure:** one answer the judge failed, named by its position in the answers file.
- **Groups file:** the file `make loop-group` saves beside a judge file. It sorts the failures into
  groups by kind and topic, and lists the flags. `make loop-review` writes it first when it is
  missing.
- **Flag:** a failed answer whose handoff code made, not the answer model. The page lists it,
  with no choice.
- **False alarm:** a failure the person marks not real, so the judge was wrong.
- **History file:** `prompt_loop/data/history.jsonl`, the record of every prompt change, one JSON
  row per line. Rows are only ever added. [`docs/running.md`](../prompt-loop.md#the-history-of-prompt-changes)
  describes it.
- **Token:** 32 random bytes, written as 43 letters, digits, `-` and `_`. The server makes a new one
  each time it starts.

## Worked examples

### A review finished in one sitting

1. The person grades the working set with `make loop-judge CONFIRM=1`, then runs
   `make loop-review`.
2. The newest judge file has no groups file yet. So the command groups it first, and prints the
   groups.
3. Say grouping kept 4 failures and 1 flag. The command prints the page's address, with a free
   port and a new token.
4. It prints `Failures answered on page 1: 0 of 4.`, and opens the browser at that address.
5. Each card shows the question, DeployDesk's answer, the passages, the look-ups and the judge's
   reason. No card shows a choice.
6. On the card `fresh_04 (answer 2)`, the judge found an unneeded handoff. The person reads the
   passages, and chooses "Yes, the problem is real".
7. The server checks three things. Answer 2 is a failure in the groups file, the value is yes or
   no, and the groups file has not changed.
8. It adds a `problem_decision` row to the history file. The card shows `Saved.`, and the page
   shows `Answered: 1 of 4.`
9. After the fourth choice, the progress line includes `Every failure has an answer.` The person
   presses Ctrl+C in the terminal.
10. The command prints `Saved choices: 4.` and the git commands that commit the history file.

Tests: `prompt_loop/tests/test_review.py::test_fresh_page_has_blank_choices_and_all_evidence_once`,
`test_choice_saves_fields_and_survives_new_token` and
`test_main_binds_loopback_prints_progress_and_stop_commands`. They use 2 failures and 1 flag.

### A review continued after closing the browser

1. The person answers 2 of the 4 failures, then closes the browser tab. The server keeps running.
2. They open the printed address again. The page reads the history file, so both choices show
   selected. The other 2 cards show none.
3. They stop the server with Ctrl+C, and run `make loop-review` again the next day.
4. The new server makes a new token, so the old address no longer works. The command prints the
   new address, and `Failures answered on page 1: 2 of 4.`
5. The groups file hasn't changed, so the 2 saved choices still count, and still show selected.
6. The person changes one choice from yes to no. The server adds a second row for that failure,
   and the newest row counts.

Tests: `prompt_loop/tests/test_review.py::test_browser_saves_choice_after_close_and_return` runs
steps 1 and 2 in Chrome, against a real server, with one saved choice among two failures.
`test_main_restart_changes_token_and_reports_saved_progress` restarts the server with a new token.

### The false alarms add up across judge runs

1. The judge is `claude-opus-5-5`, with today's judge prompt. Over two earlier judge runs, the
   person answered 12 failures, 2 of them "no".
2. A third judge run gives a new groups file. Page 1 shows
   `"No" answers: 2 of the last 12 for this judge model and judge prompt.`
3. The person marks one more failure "no". When the page next loads, it shows 3 of the last 13,
   and says the rule says to fix the judge.
4. The 12 earlier answers came from groups files in `evals/results/`, which Git ignores. Only the
   history file kept them, so the count could reach back that far.
5. A person changes the judge's prompt, then runs the judge again. The new groups file names the
   new prompt version, so its page counts from no answers.

Tests: `prompt_loop/tests/test_review.py::test_false_alarm_threshold_and_judge_identity` shows the
message with 3 "no" answers and not with 2. Rows for another judge model or judge prompt don't
count. `test_false_alarm_uses_latest_choice_once_and_twenty_most_recent` counts a changed choice
once, and only the 20 most recent.

### A refused request

1. While the server runs, another program on the machine finds its port. It sends a choice to
   `http://127.0.0.1:<port>/choice`, with no token.
2. The server answers 404 with the body `Not found.`, and saves nothing.
3. A script copies the page's own request, with the right token, but names answer 9. No card
   shows answer 9.
4. The server refuses it with status 400 and
   `This failure isn't in the groups file. Reload the page.` It saves nothing.
5. Then someone edits the groups file while the page is open. The next choice carries the old
   SHA-256.
6. The server refuses it with
   `The groups file changed after this page opened. Run make loop-review again.`

Tests: `prompt_loop/tests/test_review.py::test_routes_without_right_token_are_plain_404`,
`test_choice_refusals_write_nothing` and `test_changed_groups_refuses_open_page_choice`.

## Alternatives considered

- **One HTML file, with an export button.** The earlier review pages work this way. Choices stay in
  the browser until the person exports them, so a closed tab can lose work. The person must also
  move a file and run an import command.
- **Save the choices beside the groups file.** Git ignores that folder, so a fresh checkout loses
  them, and the count can't reach earlier runs. The history file already holds the loop's other
  records.
- **Add the page to DeployDesk's own web service.** That service runs on Cloud Run, and must never
  import the prompt loop. The review is for one person, on their own machine.
- **Listen on every network address, or leave out the token.** Another machine on the network, or a
  web page open in the person's browser, could then send choices.
- **A password.** The person would choose and type one at every start. For one person on their own
  machine, a token in the printed address does the same job, with nothing to remember.

## Consequences

- Closing the browser loses no saved choice. Every choice passes the same three checks before the
  server saves it.
- The false-alarm count reaches across judge runs and survives a fresh checkout. That holds only
  when the person commits the history file after each review.
- Every saved choice adds a row, so a changed choice leaves both rows, and the history file grows with
  each review.
- The printed address holds the token. While the server runs, anyone who can read the terminal or
  the browser's history can send choices. A new start makes a new token, so an old address stops
  working.
- Saved questions, passages and model replies can hold HTML. The page escapes every value, and
  the browser runs only the server's own script. The [threat model](../threat-model.md#the-prompt-loops-review-server)
  lists the server's limits.
- Revisit this when more than one person reviews at once. Their rows would conflict in Git, so the
  choices would need a shared store.
