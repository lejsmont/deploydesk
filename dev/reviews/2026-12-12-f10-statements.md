# F10 statement check, 2026-12-12

- **Code checked.** `git diff 93d48e7 HEAD` at `7f73ac1`. The tree was clean before this check.
- **Diff.** SHA-256 `81712a53833c251e7952a44eec5e9ad9a9ba9efc889ffda8290d2b2366abb7ed`.
- **Statements checked.** Rows: 64. Findings: 4.

The tables use `93d48e7` for the old behaviour and `7f73ac1` for the new behaviour.
A search here means a request to the index. A skipped search can also leave the trace with no chunks.

## `docs/running.md`

| Statement | Where it holds | Value on today’s data |
| --- | --- | --- |
| `docs/running.md:183` The flag `--k <n>` sets how many chunks DeployDesk reads for the answer. | `src/deploydesk/cli.py:79–85,94–99` `src/deploydesk/retrieve.py:227–231,260–261` | **Doesn't hold (A).** It sets a maximum. The index has 79 chunks (`site/data/manifest.json:4`). Asking for 80 cannot supply 80. |
| `docs/running.md:183` The default is 8. | `src/deploydesk/config.py:28` `src/deploydesk/cli.py:142` `tests/test_cli.py:236–258` | Without the flag the search receives 8, even when it returns nothing. |
| `docs/running.md:183–184` The value must be a positive whole number. | `src/deploydesk/cli.py:117–127,139–143` `tests/test_cli.py:61–76,138,168–169` | 1 passes. 0, −1 and `eight` fail. |
| `docs/running.md:184–185` For any other value the command prints `argument --k: must be a positive integer` and stops before answering. | `src/deploydesk/cli.py:59,117–127,172` `tests/test_cli.py:70–76` Python 3.12 `argparse.py:1408,2255,2320` | **Doesn't hold (B).** All three tested values give that error. With `--k -1e2`, argparse treats the second word as an option and prints `argument --k: expected one argument`. Both errors stop the command before answering. |
| `docs/running.md:2002` Step 5 shows a decline because DeployDesk has nothing to answer from. | `src/deploydesk/answer.py:976–982` `site/data/recordings/page_unknown_customer_plan.json:238–249,259–264` | The only look-up failed. DeployDesk has no account facts for the requested plan. |
| `docs/running.md:2002–2003` No account record has that customer id. | `data/fixtures/subscriptions.json:1–184` `data/fixtures/invoices.json:1–287` | Subscriptions: 15. Invoices: 15. Matches for `cus_unknown`: 0. |
| `docs/running.md:2003–2004` The look-up finds no record, so planning declines before any search or model call. | `src/deploydesk/tools.py:606–617` `src/deploydesk/answer.py:976–993,1687–1689` `tests/test_cli.py:214–215` | The failed look-up goes back to planning. Searches: 0. Calls to the answer model: 0. |
| `docs/running.md:2009` Ask about a customer with no account record to see a decline. | `src/deploydesk/tools.py:487–500,205–230` `tests/test_cli.py:196–215` | The plan question selects `get_subscription`. The reply names the missing id. |
| `docs/running.md:2010` Run `python3 -m src.cli "What plan is customer cus_unknown on?"`. | `src/deploydesk/cli.py:94–101,113–114` `tests/test_cli.py:201–205` | The command ran with both provider keys set to `invalid`. Exit code: 0. See the output below. |
| `docs/running.md:2013` The first line starts “I can't answer this question.” | `src/deploydesk/answer.py:185,1231` `src/deploydesk/cli.py:60–62,243–244` | This starts standard output. The guide identifies the two earlier `INFO` lines as logs at `docs/running.md:106–108`. |
| `docs/running.md:2013` “I found no record for cus_unknown.” | `src/deploydesk/answer.py:205–206,766–773` `src/deploydesk/tools.py:166–167` | The reason for `not_found` includes the id passed to the look-up. The second sentence matches exactly. |
| `docs/running.md:2013–2014` “A billing specialist must answer it.” | `src/deploydesk/answer.py:185,751–756,1231` | The last sentence matches. The recording sets `needs_escalation` to true at `site/data/recordings/page_unknown_customer_plan.json:205–208`. |
| `docs/running.md:2014–2015` The last line holds `decision=abstained deficiency=account_record_unreadable`. | `src/deploydesk/answer.py:682–688,976–982` `src/deploydesk/cli.py:255,265–273` | These are the last two fields of the printed trace. |
| `docs/running.md:2015–2016` The trace shows `retrieved=[none]` and `tools=[get_subscription(customer_id=cus_unknown)]`. | `src/deploydesk/cli.py:265–280` `site/data/recordings/page_unknown_customer_plan.json:238–248` | Both fields match. No search ran. The trace names the only look-up and its argument. |
| `docs/running.md:2016–2017` The failed look-up counts, giving `iterations=1`. | `src/deploydesk/answer.py:1073–1079,1687–1689` | The count rises once after the look-up, even for `not_found`. |
| `docs/running.md:2019` Every decline is also a handoff. | `src/deploydesk/answer.py:751–756,1222–1236` | Every decline sets the handoff flag. The unknown customer recording has it set. |
| `docs/running.md:2019` An ordinary handoff records no reason for a decline. | `src/deploydesk/answer.py:682–688,703–704` `src/deploydesk/cli.py:268–272` | A handoff without a decline prints `deficiency=none`. |
| `docs/running.md:2019–2021` Step 3's payroll question can give `decision=escalated deficiency=none` in the terminal. | `site/data/recordings/oos_payroll_tax.json:26,694,830–831` `src/deploydesk/cli.py:265–273` | The recording has the same question, a true handoff flag, `escalated` and a null reason for decline. No new model call was needed. |

## `docs/reference.md`

| Statement | Where it holds | Value on today’s data |
| --- | --- | --- |
| `docs/reference.md:148` The setting `RETRIEVE_K` is optional and defaults to 8. | `src/deploydesk/config.py:28,789` `tests/test_config.py:772–777` | Removing the setting gives 8. |
| `docs/reference.md:148` How many chunks the web service gives the answer model for each question. | `src/deploydesk/app.py:276–280` `src/deploydesk/answer.py:976–993` `src/deploydesk/retrieve.py:260–261` | **Doesn't hold (C).** It caps each search. Step 5 needs no search. The payroll question returned 8 chunks (`site/data/recordings/oos_payroll_tax.json:724–733`). |
| `docs/reference.md:148` Changing it changes the evidence, so it changes the answers. | `site/data/manifest.json:4` `src/deploydesk/retrieval/chroma_store.py:66–77` `src/deploydesk/retrieve.py:136–146,261` | **Doesn't hold (D).** Limits of 79 and 80 both allow all 79 chunks. A question that stops before search uses neither limit. |
| `docs/reference.md:148` It must be a positive whole number. | `src/deploydesk/config.py:789–796` `tests/test_config.py:780–787,828–838` | 5 passes. 0, −1 and `not-int` fail. |
| `docs/reference.md:148` Otherwise `POST /query` answers 503. | `src/deploydesk/app.py:211–222,231–240` `tests/test_app.py:159–170` | With valid authentication and a limit of 0, the response is 503 with `RETRIEVE_K must be a positive integer`. |
| `docs/reference.md:148` Only the web service reads it. | `src/deploydesk/config.py:779–796` `src/deploydesk/app.py:211–216` | The only call to `configured_retrieve_k()` in the running code is in the web service. |
| `docs/reference.md:148` The command uses `--k`, which must also be positive. | `src/deploydesk/cli.py:97,117–127,139–143` | The command takes its own argument and shares the default constant. |
| `docs/reference.md:148` Scoring runs always use 8. | `src/deploydesk/offline/eval.py:102,1314–1346` `src/deploydesk/answer.py:268–270,331–333` | The answer model path takes the default of 8. The offline fallback search takes the explicit limit of 8. |
| `docs/reference.md:148` The command `make loop-answer` also uses 8. | `prompt_loop/answer.py:116,145–149` `src/deploydesk/offline/eval.py:472,518–526` `src/deploydesk/answer.py:270` | The prompt loop passes no override. The search limit stays at 8. |

## `docs/adr/README.md`

| Statement | Where it holds | Value on today’s data |
| --- | --- | --- |
| `docs/adr/README.md:284` ADR-0057 removed the search after answer review asks for more evidence. | `src/deploydesk/answer.py:1687–1702` | Answer review can finish, request another draft or decline. It has no route to another search. |
| `docs/adr/README.md:284` Under ADR-0059, an empty search returns to Plan the next step, which declines and says why. | `src/deploydesk/answer.py:988–993,1225–1231,1687–1689` | An empty search gives `missing_evidence`. The reply uses the reason for `empty_search`. |
| `docs/adr/README.md:284` No new ADR replaced the `--k 0` example. The command refuses it since 2026-12-12. | `docs/adr/0056-an-empty-search-declines-at-once.md:57` `7f73ac1:src/deploydesk/cli.py:125–126,141` | The commit dated 2026-12-12 changed the ADR index only under `docs/adr/`. Zero exits 2. |

## `LEARNINGS.md`

| Statement | Where it holds | Value on today’s data |
| --- | --- | --- |
| `LEARNINGS.md:4299` The command line refuses a limit that isn't positive. | `src/deploydesk/cli.py:117–127,141` | 0 and −1 fail before the question reaches DeployDesk. |
| `LEARNINGS.md:4301` With `--k 0` the search returned no chunks without reading the index. | `93d48e7:src/deploydesk/cli.py:94–99,126–131` `93d48e7:src/deploydesk/retrieve.py:196–207` | The old parser accepted 0. The search returned an empty list before choosing a store. |
| `LEARNINGS.md:4301–4302` DeployDesk then declined as if the policies held nothing. | `93d48e7:tests/test_cli.py:194–217` `src/deploydesk/answer.py:988–993` | The old test expected one search, `missing_evidence` and no draft. |
| `LEARNINGS.md:4302–4303` The command now rejects 0, negative numbers and text that isn't a whole number before answering. | `tests/test_cli.py:61–76` `src/deploydesk/cli.py:59,94,117–127` | All three inputs exit 2. Calls to the answer function: 0. |
| `LEARNINGS.md:4303` The web service already rejected those settings for `RETRIEVE_K`. | `93d48e7:src/deploydesk/config.py:789–796` `93d48e7:src/deploydesk/app.py:211–222` | The parent already converted invalid settings into HTTP 503. |
| `LEARNINGS.md:4303–4304` Only an empty index can empty a search from the command line or web service. | `src/deploydesk/retrieve.py:196–207,227–261` `src/deploydesk/answer.py:900–903,918–925,1384–1404` | Both paths require a positive limit. A blank question stops before the index. Even the offline fallback logs `retrieval_skipped` for blank input. |
| `LEARNINGS.md:4304–4305` ADR-0056's `--k 0` example no longer happens. | `docs/adr/0056-an-empty-search-declines-at-once.md:57,164–165` `tests/test_cli.py:61–76` | No trace or decline follows the argument error. |
| `LEARNINGS.md:4307` The guide used `--k 0` to show a decline. | `93d48e7:docs/running.md:2000–2013` | The old example paired the HIPAA question with 0 and showed `missing_evidence`. |
| `LEARNINGS.md:4307–4308` The new example asks about a missing customer and also makes no model call. | `tests/test_cli.py:196–215` `site/data/recordings/page_unknown_customer_plan.json:211–237` | Calls for drafts, repairs and answer review: 0 each. |
| `LEARNINGS.md:4308–4309` Two tests check the step, one for facts and one for the quoted reply. | `tests/test_readme.py:591–601,790–817` | One checks five strings and excludes the old flag. The other compares the complete reply after joining wrapped lines. |
| `LEARNINGS.md:4309–4310` Searching that file for `--k 0` finds only the first test, so run the whole file. | `tests/test_readme.py:601,796,804` | Literal matches: 1. The second test finds the reply by its introduction. The full suite includes both. |

## Command and tests

| Statement | Where it holds | Value on today’s data |
| --- | --- | --- |
| `src/deploydesk/cli.py:118` Return the text after `--k` as an integer. | `src/deploydesk/cli.py:121–127` `tests/test_cli.py:138,168–169` | The text `1` reaches the search as the integer 1. |
| `src/deploydesk/cli.py:118` Raise `ArgumentTypeError` unless the integer is positive. | `src/deploydesk/cli.py:122–126` | A word fails conversion. Integers at or below zero fail the next check. Both raise the named error. |
| `src/deploydesk/cli.py:120` The error reads `must be a positive integer`. | `src/deploydesk/cli.py:124–126` `tests/test_cli.py:72–73` | Argparse adds `argument --k:` to this message. |
| `src/deploydesk/cli.py:143` “Maximum number of chunks to retrieve.” | `src/deploydesk/retrieve.py:227–231,260–261` | The search can consider more candidates but returns at most the requested number. |
| `src/deploydesk/cli.py:143` “Must be a positive integer (default: %(default)s).” | `src/deploydesk/config.py:28` `src/deploydesk/cli.py:125–127,141–143` | The help output reads “Must be a positive integer (default: 8).” |
| `tests/test_cli.py:65` Refuse 0, a negative number or a word before answering. | `tests/test_cli.py:61,67–76` `src/deploydesk/cli.py:58–59,89–94` | For 0, −1 and `eight`, the test checks that answering, search and generation never start. |
| `tests/test_cli.py:72–73` Exit 2 and print `argument --k: must be a positive integer` on standard error. | `src/deploydesk/cli.py:120–126,139–143,172` | All three cases match the exit code and message. |
| `tests/test_cli.py:131` The smallest accepted limit is 1. | `src/deploydesk/cli.py:122–127` `tests/test_cli.py:138,168–169` | The search checks 1 directly. The refusal test covers its neighbour 0. |
| `tests/test_cli.py:197` The decline names the missing record and the trace shows the look-up. | `src/deploydesk/answer.py:185,206,766–773` `src/deploydesk/cli.py:265–280` | The command printed `cus_unknown` in the reply and in the argument to `get_subscription`. |
| `tests/test_cli.py:202–209` The plan question exits 0 and prints the three quoted sentences. | `site/data/recordings/page_unknown_customer_plan.json:204–208` `src/deploydesk/cli.py:113–114,243–244` | The first line of standard output matches the complete reply below. |
| `tests/test_cli.py:210–215` The trace names one failed look-up and no retrieved chunks. Neither search nor generation runs. | `site/data/recordings/page_unknown_customer_plan.json:211–264` `src/deploydesk/answer.py:976–982` | The trace below matches every field. The test checks both unused calls separately. |
| `tests/test_cli.py:219` DeployDesk counts an empty search and declines without calling the answer model. | `src/deploydesk/answer.py:988–993,1073–1079,1687–1689` `tests/test_cli.py:245–258` | The trace gives one iteration and `missing_evidence`. Calls to `generate`: 0. |
| `tests/test_cli.py:257` The empty search receives 8 without an explicit limit. | `src/deploydesk/config.py:28` `src/deploydesk/cli.py:97,142` | The test checks one call with the original question, 8 and the chosen directory. |
| `tests/test_readme.py:592` Keep the missing customer example and the handoff in the manual checks. | `docs/running.md:2002–2021` | Step 5 shows the decline and contrasts it with the possible handoff from step 3. |
| `tests/test_readme.py:596–597` The guide gives the plan question and `python3 -m src.cli`. | `docs/running.md:2010` | The command and question occur together on one line. |
| `tests/test_readme.py:597–598` The decline has `decision=abstained` and `deficiency=account_record_unreadable`. | `docs/running.md:2015` `site/data/recordings/page_unknown_customer_plan.json:259–264` | Both strings match the command output. |
| `tests/test_readme.py:598` The handoff can show `decision=escalated deficiency=none`. | `docs/running.md:2021` `site/data/recordings/oos_payroll_tax.json:830–831` | The two fields appear together in the guide. The recording supports both. |
| `tests/test_readme.py:601` The manual checks omit `--k 0`. | `docs/running.md:2002–2021` `tests/test_readme.py:594–601` | Matches across Test option 5: 0. |
| `tests/test_readme.py:804` The reply after “The first line is the reply” uses the missing record reason. | `docs/running.md:2013–2014` `src/deploydesk/answer.py:185,206` `tests/test_readme.py:795–796,803–804` | The quote matches the reply below. The architecture quote still uses the reason for an empty search. |

## Requested checks on unchanged text

| Statement | Where it holds | Value on today’s data |
| --- | --- | --- |
| `site/steps/search/index.html:754–766` “This happens when the search index holds no chunks.” | `src/deploydesk/retrieval/chroma_store.py:59–83` `src/deploydesk/retrieval/pgvector_store.py:85–115` `src/deploydesk/retrieve.py:227–261` `tests/test_answer.py:1940–1975` | Complete for a working index on both paths. Both stores return nothing for an empty index. No minimum score removes results. A missing Chroma collection raises an error. |
| The command line cannot send a blank question or a limit below 1 to the index. | `src/deploydesk/cli.py:79–85,117–127,214–224` `src/deploydesk/answer.py:900–925` `src/deploydesk/retrieve.py:196–201` | The ordinary path stops blank questions at the first step. With `--baseline` and a space, the command logged `retrieval_skipped` and printed `iterations=0`. |
| The web service also rules out both causes. | `src/deploydesk/app.py:211–222,276–280` `src/deploydesk/answer.py:900–925,1384–1404` `tests/test_app.py:159–170,1193–1211` | Zero gives 503. The search receives 3 when configured for 3. Planning keeps the nonblank question even when it adds account facts. |
| No current guide or page still says the command accepts zero or a negative limit. | `docs/running.md:183–185,1944–2021` `docs/reference.md:148` `docs/adr/README.md:284` `src/deploydesk/cli.py:125–126,141` | Matches claiming acceptance in current guidance: 0. The milestone's F10 reason describes the bug at `dev/milestones/milestone-12-ring10-recorded-mode.md:1643–1644`. |

I searched the README, guides and site for the flag, zero limits and negative limits.
I treated ADR-0056, earlier findings and dated reports as records of the behaviour at the time.

## Proposed wording

- **A · `docs/running.md:183`** — “`--k <n>` sets the maximum number of chunks DeployDesk reads for the answer.”
- **B · `docs/running.md:184–185`** — “An invalid limit stops the command before it answers. For example, `--k 0` prints `argument --k: must be a positive integer`.”
- **C · `docs/reference.md:148`** — “The maximum number of chunks the web service gives the answer model for one question.”
- **D · `docs/reference.md:148`** — “Changing this limit can change the evidence the answer model sees and the answer it gives.”

## Local comparisons

I ran step 5 in the project's Python environment with `ANTHROPIC_API_KEY` and `OPENAI_API_KEY` both set to `invalid`.
The first two lines went to standard error. The rest went to standard output. Exit code: 0.

```text
INFO deploydesk.answer answer_look_up_failed
INFO deploydesk.answer answer_trace
I can't answer this question. I found no record for cus_unknown. A billing specialist must answer it.

Citations:
- none

Trace: retrieved=[none] tools=[get_subscription(customer_id=cus_unknown)] iterations=1 decision=abstained deficiency=account_record_unreadable
```

## Checks

- `ORT_DISABLE_TELEMETRY=1 make test` exited 0.
- `.venv/bin/python -m dev.review_tools.figures --check` exited 0. Figures checked: 100.

## Decisions

On 2026-12-12 Claude Code checked each row marked Doesn't hold by running it. The fixes changed
the files after Codex wrote the table, so some of its line numbers have moved. Codex didn't
recheck these changes.

**Fixed in Claude Code's new wording: 4 rows.**

- A and C, 2 rows: `--k` and `RETRIEVE_K` set a maximum. On today's index of 79 chunks, a search
  that asks for 80 or 200 returns 79. Both docs now say "the most chunks".
- B, 1 row: `--k -1e2`, `--k -x` and `--k` with no value print "expected one argument", not "must
  be a positive integer". `docs/running.md` now says that any other value stops the command, and
  gives the message for `--k 0` as an example.
- D, 1 row: asking for 79 or 80 gives the same chunks. `docs/reference.md` now says that changing
  the number "can change the evidence, and so the answers".

The new wording doesn't call the number a limit, as Codex's did. The docs already use "limit" for
look-ups, repairs and revisions.

After the fixes, the plain-language and README tests and the figure check passed.
