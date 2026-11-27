# Look up the account — statement check, 2026-11-27

This record checks `site/steps/account/index.html` in the reading order of the browser passage in
`dev/reader-tests/account-deep-dive/passage.md`. Quotes come from the page and its recordings.

- **Code checked.** HEAD was `8ec3e41a2c228ab5fcd3ec549ca8cceb0f334d92`.
  `git status --short -- src/` returned no lines. The page, its scripts and its checks are
  working-tree changes.
- **Recordings.** Each row names a file in `site/data/recordings/` by its question id.

| Question id | Run at (UTC) | Commit | Data version | Answer model | Prompt version |
| --- | --- | --- | --- | --- | --- |
| `tool_chained_current_plan_features` | `2026-11-24T12:17:07.882178Z` | `55ebb511afa9235259bde66252c741d882d3a084` | `5b017edb5c56` | `anthropic/claude-sonnet-5-5` | `cebc4c01a272` |
| `page_unknown_customer_plan` | `2026-11-24T12:17:42.419356Z` | `55ebb511afa9235259bde66252c741d882d3a084` | `5b017edb5c56` | `anthropic/claude-sonnet-5-5` | `cebc4c01a272` |

## Statements and where they hold

Python paths start at `src/deploydesk/`. “Plan question” and “Unknown customer” refer to the
recording files above in that order. A row counts as one check and can group repeated claims.
**Doesn't hold** marks a row with a proposed wording below.

A look-up reads one account record. A chunk is one piece of a policy document. A handoff asks
a billing specialist to take over and gives a reason. The data version identifies the policy
documents, their summary file and every file in `data/fixtures/`. Running `data_version.py:16–36`
(`data_version`) gave `5b017edb5c56`. The recorded commit and HEAD have the same `src/`
and `data/` files.

I ran both look-ups on the files in `data/fixtures/` and used the recordings for times. The page
subtracts the saved start time from the finish time and counts calls from the finish event
(`site/js/run.js:45–59`, `visitsOf`). A difference of 0 whole milliseconds displays as
“under 1 ms” (`site/js/words.js:58–60`, `timeTaken`).

### Page title and why the step exists

| Statement | Where it holds | Value on today's data |
| --- | --- | --- |
| “Look up the account”, “Deep dive” and “Back to the same question and step”. “Skip to content”, “Main menu”, “Home”, “Policies”, “Account records”, “How it's tested” and “Prompt loop”. | `site/steps/account/index.html:19–53`<br>`site/js/back-link.js:13–20` (`question`, `step`). | The back link opens Home. It keeps a valid question id and also keeps a positive whole step number when supplied. |
| “Some answers depend on one customer's account”. “This step reads one customer's subscription or one invoice from the account records. Each such reading is a look-up.” | `tools.py:169–226,480–490` (`get_subscription`, `get_invoice`, `_get_fixture_record`)<br>`answer.py:904–911` (`_act_tool_node`). | A successful call returns 1 record. The plan question makes 1 successful subscription look-up. The other recording attempts 1 look-up and returns 0 records. |
| “A speech bubble with a question mark and a small label for a customer's id.” “A question about one customer”. “Such as which plan a customer is on. No policy document says that.” | `site/steps/account/index.html:65–74`<br>`tools.py:191–196` (`get_subscription`)<br>`data/fixtures/subscriptions.json:2–11` (`cus_acme`)<br>`data/corpus/plans-and-pricing.md:3–9,19–23` and plan question lines 24–26 (`question`). | The drawing shows 1 customer id. The corpus describes plans. The actual plan for `cus_acme` comes from its subscription. The corpus mention of that id is a quoted customer message in `data/corpus/customer-escalation-note.md:3` and supplies no plan. |
| “The label for a customer's id, an arrow, and a pile of record cards. One card in the pile carries the same label.” “Code finds the record with that id. A look-up only reads: it changes no record.” | `site/steps/account/index.html:76–88`<br>`tools.py:444–451,480–490,516–527` (`_load_records`, `_get_fixture_record`, `_find_record`). | The drawing shows 1 matching card. For a successful look-up, code reads one JSON file, matches the id without regard to case, and returns 1 record. It makes 0 record changes. |
| “A record card, an arrow, and a sign in the colour of the planning step.” “The record goes back to planning”. “Plan the next step, the step that chose the look-up, then chooses what comes next.” | `site/steps/account/index.html:90–102`<br>`answer.py:820–829,929–955,1637–1642` (`_plan_node`, `_act_tool_node`, `_route_after_action`, `_observe_node`, `_build_answer_graph`). | The illustration shows 1 record returning to planning. The plan question goes back once after its successful look-up. |
| “A record card beside a page being written.” “The answer model reads the record”. “The answer model is the language model that drafts each answer. It is told to use the record only as account facts.” | `site/steps/account/index.html:104–116`<br>`answer.py:341–348,393–403,959–979` (`_build_prompt`, `_format_tool_results`, `_generate_node`)<br>`prompts/answer_draft.txt:2–5,12–16`. | One record stands beside the draft. Code includes the record under the look-up results in the prompt. The instructions limit its use to account facts. |

### What it reads: the account records

| Statement | Where it holds | Value on today's data |
| --- | --- | --- |
| “Real data”. “Two files of sample account records”. “Each record carries an ‘as of’ date. DeployDesk serves a fictional company, so every record is made up.” | `tools.py:174–178,191–195,204–208,221–225,570–590` (`get_subscription`, `get_invoice`, `_record_as_of`)<br>`data/fixtures/subscriptions.json:1–184` and `data/fixtures/invoices.json:1–287` (`as_of`). | The 2 ordinary source files have 30 dates. All 30 are `2026-07-31`. Every sample failure record also has a date. Both tool functions describe the account data as synthetic. |
| “This picture needs the page's script. It shows how many subscriptions and how many invoices the account records hold.” | `site/steps/account/index.html:134–153`<br>`site/js/account.js:39–45,108–112` (`drawPiles`)<br>`site/js/example.js:184–192` (`fillDeepDive`). | The fallback is in the HTML. The script reads and counts the 2 ordinary lists in the site's copy of the account files. |
| “A pile of record cards. Each card has a name and lines.” “Subscriptions: 15”. “A look-up finds one by its customer id.” | `site/steps/account/index.html:137–144`<br>`tools.py:169–196,516–527` (`get_subscription`, `_find_record`)<br>`data/fixtures/subscriptions.json:1–184` and `site/data/fixtures.json:614–797` (`subscriptions.json`). | I counted 15 subscriptions in both files and compared their contents. The look-up selects 1 by `customer_id`. The picture illustrates the list. |
| “A pile of invoices. Each is a page with lines and a total.” “Invoices: 15”. “A look-up finds one by its invoice id.” | `site/steps/account/index.html:147–154`<br>`tools.py:199–226,516–527` (`get_invoice`, `_find_record`)<br>`data/fixtures/invoices.json:1–287` and `site/data/fixtures.json:2–613` (`invoices.json`). | I counted 15 invoices in both files and compared their contents. The look-up selects 1 by `invoice_id`. The picture illustrates the list. |
| “See every record on the Account records page”. | `site/steps/account/index.html:157`<br>`site/js/account-records.js:34–37,76–89,112–127` (`KINDS`, `recordBox`, `build`)<br>`offline/demo_data.py:276–285` (`_load_fixtures`). | The two ordinary lists show 15 subscriptions and 15 invoices. A separate section shows 12 sample records for failures, and the page also shows the sample ticket template. |
| “Two look-ups are allowed, and both only read”. “Code checks each look-up against this list before it runs.” | `tools.py:34,169–226,260–263,270–281` (`READ_ONLY_TOOL_ALLOWLIST`, `get_subscription`, `get_invoice`, `READ_ONLY_TOOLS`, `assert_read_only_tool`)<br>`answer.py:904–911` (`_act_tool_node`). | The graph checks the name before it even takes the function from the registry. Of its 2 allowed look-ups, both read account files. |
| “A record card with a tick beside it.” “A customer's subscription, by customer id”. | `site/steps/account/index.html:168–175`<br>`tools.py:34,169–196` (`READ_ONLY_TOOL_ALLOWLIST`, `get_subscription`). | This is 1 of the 2 allowed names, `get_subscription`. The checkmark marks approval to read. |
| “An invoice with a tick beside it.” “An invoice, by invoice id”. | `site/steps/account/index.html:177–184`<br>`tools.py:34,199–226` (`READ_ONLY_TOOL_ALLOWLIST`, `get_invoice`). | This is 1 of the 2 allowed names, `get_invoice`. The checkmark marks approval to read. |
| “A dashed outline with a cross beside it.” “Anything else”. “It doesn't run, and code hands the question off.” | `site/steps/account/index.html:186–193`<br>`tools.py:112–136,270–281` (`ToolNotAllowedError`, `tool_failure_details`, `assert_read_only_tool`)<br>`answer.py:897–928,941–944,1061–1065,1187–1195` (`_act_tool_node`, `_route_after_action`, `_validate_node`, `_route_after_validate`). | I gave the look-up step a stand-in candidate outside those 2 names. Its function was called 0 times. The recorded outcome of that local check was `unavailable`, and the graph handed off. Neither page example requests a disallowed name. |

### How a look-up works

| Statement | Where it holds | Value on today's data |
| --- | --- | --- |
| “How a look-up works, on one recorded question”. “This question is one of the questions the site replays from a recorded run”. “For customer *cus_acme*, which feature of their current plan provides service-level agreement tracking?” “The customer id”. | `site/steps/account/index.html:197–223`<br>`site/js/account.js:75–83` (`drawExample`)<br>plan question lines 24–26,963–971 (`question`, `tool_evidence`). | The question matches the recording exactly. The script marks the 1 customer id that the look-up received, `cus_acme`. |
| “Real data”. “One look-up, from the id to the answer”. “This part needs the page's script. It follows a recorded question about one customer's plan: the look-up it needed, the record that came back, and the answer that used the record.” | `site/steps/account/index.html:214–217`<br>`site/js/account.js:75–105` (`drawExample`)<br>plan question lines 117–136,799–813,963–980 (`result.look_up_record`, `answer`, `tool_evidence`). | 1 look-up returned 1 record. The final reply uses values from it. The fallback is in the HTML. |
| “Planning names the look-up”. “Plan the next step finds a customer id in the question, with a word that asks about the account. So it asks for that customer's subscription.” | `tools.py:41,56–64,393–409` (`CUSTOMER_ID_PATTERN`, `ACCOUNT_TERMS`, `select_tool_calls`)<br>`answer.py:820–829,1310–1321` (`_plan_node`, `_next_tool_call`). | Code finds 1 customer id and matches 2 of its listed terms, “customer” and “plan”. The selector picks the subscription. |
| “Look-up: Get subscription”. “Customer id: cus_acme”. “Outcome: ok”. | `site/js/account.js:49–55,79–83` (`showLookUp`, `drawExample`)<br>plan question lines 939–947,963–980 (`trace.tool_calls`, `tool_evidence`). | The one call is `get_subscription`, with `customer_id=cus_acme` and outcome `ok`. |
| “Code checks the look-up against the list”. “It is one of the two allowed, so it runs.” “A record card, an arrow, a short list with one row marked, and a tick.” | `site/steps/account/index.html:242–254`<br>`tools.py:34,270–281` (`READ_ONLY_TOOL_ALLOWLIST`, `assert_read_only_tool`)<br>`answer.py:904–911` (`_act_tool_node`). | The picture marks 1 row to show the successful name check. `get_subscription` is 1 of 2 names. The graph runs it after that check. |
| “The look-up returns the record with that id”. “It reads the file of subscriptions, and returns the one record with the id.” | `tools.py:191–196,444–451,480–527,547–564` (`get_subscription`, `_load_records`, `_get_fixture_record`, `_find_record`, `_newest_fixture_as_of`, `_ensure_record_is_fresh`). | Today's file has 1 match for `cus_acme`. Its date is 0 days older than the newest record in that file. The code returned it. |
| “The record it returned”. “Customer id: cus_acme”. | `data/fixtures/subscriptions.json:3` (`customer_id`)<br>plan question lines 121–124,963–971 (`look_up_record`, `tool_evidence`)<br>`site/js/account.js:85–89` (`drawExample`). | `cus_acme`. All 9 fields matched across the current return, the saved step and the saved look-up. |
| “Workspace name: Acme Support”. | `data/fixtures/subscriptions.json:4` (`workspace_name`)<br>plan question lines 124,972 (`workspace_name`). | Acme Support. |
| “Plan: Growth”. | `data/fixtures/subscriptions.json:5` (`plan`)<br>plan question lines 125,973 (`plan`). | Growth. |
| “Status: active”. | `data/fixtures/subscriptions.json:6` (`status`)<br>plan question lines 126,974 (`status`). | active. |
| “As of: 2026-07-31”. | `data/fixtures/subscriptions.json:7` (`as_of`)<br>plan question lines 127,975 (`as_of`). | 2026-07-31. |
| “Billing period: monthly”. | `data/fixtures/subscriptions.json:8` (`billing_period`)<br>plan question lines 128,976 (`billing_period`). | monthly. |
| “Renewal date: 2026-08-01”. | `data/fixtures/subscriptions.json:9` (`renewal_date`)<br>plan question lines 129,977 (`renewal_date`). | 2026-08-01. |
| “Seat count: 12”. | `data/fixtures/subscriptions.json:10` (`seat_count`)<br>plan question lines 130,978 (`seat_count`). | 12. |
| “Signed order form: false”. | `data/fixtures/subscriptions.json:11` (`signed_order_form`)<br>plan question lines 131,979 (`signed_order_form`). | `false`. The file holds a Boolean value. |
| “See this record among the account records”. | `site/js/account.js:85–89` (`drawExample`)<br>`site/js/parts.js:74–83` (`recordLink`)<br>`site/js/account-records.js:76–89` (`recordBox`, `build`). | The link goes to `/account-records/#subscription-cus_acme`, the address formed from the recorded customer id. |
| “The record goes back to planning”. “The look-up counts as one of the question's 3 look-ups and searches.” “The record leads to Plan the next step”. “Took: under 1 ms. Model calls: 0.” | `answer.py:158,929–955,1637–1642` (`MAX_PLAN_STEPS`, `_act_tool_node`, `_route_after_action`, `_observe_node`, `_build_answer_graph`)<br>plan question lines 102–164,939–948 (`events`, `trace`). | The look-up uses 1 of 3 slots and takes `account-plan`. It took under 1 ms (4 − 4) with 0 model calls. With the search, the run uses 2 of 3 slots. |
| “The search includes the plan found”. “This question asks about the customer's current plan. So the search that follows adds the plan to the question's words.” “Added to the search: plan=Growth”. | `answer.py:166–171,831–839,1324–1344` (`PLAN_CONTEXT_PATTERN`, `_plan_node`, `_policy_retrieval_query`)<br>`site/js/account.js:97–101` (`drawExample`)<br>plan question lines 852–855 (`trace.retrieval_steps`). | “current plan” fits the pattern. The subscription gives “Growth”. The actual query ends with `Observed account facts: plan=Growth`. |
| “The answer uses the record”. “The answer model read the record with the policy chunks. The marked words in its answer are values from the record.” “**cus_acme** is on the **Growth** plan (**active**, **monthly** billing, no signed order form). Per the plans and pricing policy, **Growth** workspaces add service-level agreement (SLA) tracking, so SLA tracking is the feature that comes with their current plan. The **Growth** plan also adds operational reporting (standard reporting) and customer satisfaction surveys.” | `answer.py:341–348,379–403,959–979` (`_build_prompt`, `_format_context`, `_format_tool_results`, `_generate_node`)<br>`site/js/account.js:30,62–65,103–105` (`SHORTEST_MARKED_VALUE`, `valueSpans`, `drawExample`)<br>plan question lines 799–813,852–938,963–980 (`answer`, `trace.retrieval_steps`, `tool_evidence`). | The draft received 1 account record and 8 policy chunks. There are 6 marks for 4 distinct record values. `customer_id`, `status` and `billing_period` each appear once. `plan` appears 3 times. “No signed order form” also agrees with the record's `false`. The site marks strings of at least 4 characters, so it skips that Boolean. The cited pricing policy gives Growth workspaces service-level agreement tracking, reporting and customer satisfaction surveys (`data/corpus/plans-and-pricing.md:6–8,19–23`). |
| “The path this question took. The filled step is this page's.” “Read this picture as a table”. “The steps this question took, in order”. | `site/steps/account/index.html:308–325`<br>`site/js/example.js:153–175` (`showPath`)<br>plan question lines 29–797 (`events`). | In order, with time and model calls. Read the question, under 1 ms and 0. Plan the next step, under 1 ms and 0. Look up the account (filled), under 1 ms and 0. Plan the next step, under 1 ms and 0. Search the policies, 1,382 ms and 0. Plan the next step, under 1 ms and 0. Write a draft, 1,962 ms and 1. Check the result, under 1 ms and 0. Review, if switched on (off), under 1 ms and 0. Answer, or a handoff that the draft wrote, under 1 ms and 0. The final reply answered the question. |
| “This recording”. “Recorded on: 2026-11-24”, “Answer model: claude-sonnet-5-5”, “Prompt version: cebc4c01a272”, “Data version: 5b017edb5c56”. | `site/js/example.js:136–144` (`showRecording`)<br>plan question lines 2–12 (`header`). | 2026-11-24, `claude-sonnet-5-5`, `cebc4c01a272`, `5b017edb5c56`. The day comes from the saved UTC time. |
| “The page's data could not load, so the pictures that need it are described in words.” | `site/steps/account/index.html:134,217,302,393`<br>`site/js/account.js:108–112` (`drawPiles`, `drawExample`)<br>`site/js/example.js:184–192` (`fillDeepDive`). | The page has 3 fallback paragraphs. The warning appears if the script fails to load the data or fill the pictures. |

### What can go wrong, and what DeployDesk does then

| Statement | Where it holds | Value on today's data |
| --- | --- | --- |
| “A look-up fails”. “The five ways a look-up fails”. | `site/steps/account/index.html:331–379`<br>`tools.py:116–136` (`tool_failure_details`)<br>`answer.py:912–928` (`_act_tool_node`). | The picture has 5 cards for the 5 reported outcomes: `not_found`, `ambiguous`, `stale`, `unavailable` and `timeout`. Refused tools and other unclassified errors also use `unavailable`. |
| “A dashed outline where a record card would be, with a question mark.” “No record has that id”. | `site/steps/account/index.html:340–344`<br>`tools.py:133–134,516–522` (`tool_failure_details`, `_find_record`). | The picture represents 0 matches. Today's subscription file has 0 matches for `cus_unknown`. The local look-up returned `not_found`. |
| “Two record cards that carry the same label.” “More than one record has it”. | `site/steps/account/index.html:347–352`<br>`tools.py:128–129,516–526` (`tool_failure_details`, `_find_record`)<br>`data/fixtures/tool-failures/ambiguous/subscriptions.json:1–24` and `data/fixtures/tool-failures/ambiguous/invoices.json:1–42` (account ids). | The picture shows 2 records. The sample subscription file has 2 records for `cus_ambiguous`. The invoice file has 2 per duplicated id, including the case-only pair. Code reports `ambiguous`. |
| “A record card whose date is marked, beside a clock.” “The record is out of date”. “It is more than 90 days older than the newest record in its file.” | `site/steps/account/index.html:355–362`<br>`tools.py:93,130–131,480–490,530–567` (`MAX_FIXTURE_AGE_DAYS`, `tool_failure_details`, `_get_fixture_record`, `_newest_fixture_as_of`, `_ensure_record_is_fresh`)<br>`data/fixtures/tool-failures/stale/subscriptions.json:1–46` and `data/fixtures/tool-failures/stale/invoices.json:1–22` (`as_of`). | Code compares two dates from the same file. The example files' newest date is 2026-07-31. Their old records dated 2026-04-01 lag by 121 days. The subscription at 91 days old fails and the one at exactly 90 days passes. The ordinary Acme record lags by 0 days. |
| “A page with a cross on it.” “The file can't be read, or a record has no usable date”. | `site/steps/account/index.html:365–369`<br>`tools.py:431–451,480–489,530–547,570–590` (`_load_records`, `_get_fixture_record`, `_newest_fixture_as_of`, `_record_as_of`). | These conditions stop the look-up. A file that cannot open or contains bad JSON normally yields `unavailable`. Code checks every record's date before it matches the id. A local check with a missing date returned `unavailable`. A file with unreadable text bytes also stopped, but reported `not_found`. |
| “A clock beside a stop sign.” “The look-up times out”. | `site/steps/account/index.html:372–376`<br>`tools.py:116–127,431–451` (`tool_failure_details`, `_load_records`)<br>`answer.py:904–928` (`_act_tool_node`). | The graph handles a look-up that reports a timeout. No timer wraps the ordinary file reader. A stand-in look-up that raised `TimeoutError` yielded `timeout`, a handoff and 0 model calls. |
| “The Account records page shows the records that make a look-up fail”. | `site/steps/account/index.html:379`<br>`site/js/account-records.js:42–43,95–119` (`ONE_ID`, `OUT_OF_DATE`, `build`). | The link opens the section with 6 ambiguous sample records and 6 records used to illustrate dates, including newer records for comparison. The missing-id case has no card to show. |
| “What DeployDesk does then”. “Code hands the question off, with no draft and no answer review.” “A handoff means DeployDesk says that a billing specialist must answer, and why. Answer review is an optional step, where a second language model reads a draft before it goes out.” | `answer.py:918–928,941–944,1009–1013,1061–1065,1187–1223` (`_act_tool_node`, `_route_after_action`, `_validate_node`, `_route_after_validate`, `_review_node`). | The look-up supplies a code-written handoff. Check the result finishes that decision with 0 drafts and 0 answer reviews. Answer review can run on a checked model draft on other routes. |
| “So DeployDesk never invents account facts.” | `prompts/answer_draft.txt:2–5`<br>`schema.py:122–135` (`require_citations_when_grounded`)<br>`answer.py:421–429,1013–1065,1210–1223` (`_validate_answer_citations`, `_validate_node`, `_review_node`). | **Doesn't hold** as a general guarantee. The failed look-up yields no draft. On the success route with answer review off, a stand-in draft claimed 99 seats where the looked-up record said 12. The draft used returned policy citations and passed Check the result. |
| “Real data”. “A recorded look-up that found no record”. “No subscription has the customer id that this question names.” “What plan is customer *cus_unknown* on?” “The customer id”. | `site/steps/account/index.html:387–398`<br>`site/js/account.js:75–83` (`drawExample`)<br>unknown customer lines 24–26,239–258 (`question`, `trace`)<br>`data/fixtures/subscriptions.json` (`customer_id`). | 1 id is marked, `cus_unknown`. All 15 ordinary subscriptions have other ids. The file yields 0 matches. |
| “This picture needs the page's script. It shows a recorded question that names a customer id no record has, the look-up that failed, and the handoff that followed.” | `site/steps/account/index.html:393`<br>`site/js/example.js:41–46,184–192` (`loadExamples`, `fillDeepDive`)<br>unknown customer lines 24–28,102–211,239–266 (`question`, `events`, `answer`, `trace`, `tool_evidence`). | The fallback is in the HTML. The recording shows 1 attempt and 1 handoff. |
| “Look-up: Get subscription”. “Customer id: cus_unknown”. “Outcome: not_found”. “The look-up fails leads to Check the result”. | `tools.py:133–134,516–522` (`tool_failure_details`, `_find_record`)<br>`site/js/account.js:49–55,79–91` (`showLookUp`, `drawExample`)<br>unknown customer lines 125–135,239–266 (`events`, `trace.tool_calls`, `tool_evidence`). | The call is `get_subscription` with `customer_id=cus_unknown`. Outcome `not_found` and arrow `account-check` match today's run. |
| “Took: under 1 ms. Model calls, in every step together: 0.” “The step that follows, Check the result, had no draft to check. Code handed the question off, and no model was called.” | `site/js/account.js:91–95` (`drawExample`)<br>`site/js/example.js:117` (`modelCalls`)<br>`step_events.py:80,87–94` (`STORYBOARD`)<br>unknown customer lines 102–210,212–238 (`events`, `answer`, `trace.model_calls`). | The look-up took under 1 ms (3 − 3). After `account-check`, the recorded route takes `check-handoff`. Draft, repair and answer-review model calls: 0 each. The reply asks a billing specialist to take over. |
| “The path this question took. The filled step is this page's.” “Read this picture as a table”. “The steps this question took, in order”. | `site/steps/account/index.html:308–325`<br>`site/js/example.js:153–175` (`showPath`)<br>unknown customer lines 29–202 (`events`). | Five rows, in order: Read the question, Plan the next step, Look up the account (filled), Check the result, Hand off. Each row took under 1 ms and had 0 model calls. |
| “This recording”. “Recorded on: 2026-11-24”, “Answer model: claude-sonnet-5-5”, “Prompt version: cebc4c01a272”, “Data version: 5b017edb5c56”. | `site/js/example.js:136–144` (`showRecording`)<br>unknown customer lines 2–12 (`header`). | 2026-11-24, `claude-sonnet-5-5`, `cebc4c01a272`, `5b017edb5c56`. The saved model name identifies the run's setting. The run made 0 model calls. |

## The check

### Statements that don't hold

- **“So DeployDesk never invents account facts.”** A failure stops before drafting. After a
  successful look-up, a draft with valid policy citations can still get a record value wrong.
  Proposed wording, “When a look-up fails, DeployDesk hands the question off without drafting
  account facts.”

### For the code

- **A file with unreadable text bytes looks like a missing id.** I gave the subscription
  reader a temporary file that could not be decoded as UTF-8. `_load_records` let
  `UnicodeDecodeError` through, and `tool_failure_details` treated it as `not_found`.
  Report the unreadable file as `unavailable` and test that case.
- **A draft can give a wrong account value after a successful look-up.** With answer review
  off, the check accepted a stand-in draft that said 99 seats while the record said 12.
  A later change should compare stated account facts with the returned record before the
  reply goes out.

Statements checked: 52. Hold: 51. Don't hold: 1. For the code: 2.

## Decisions

On 2026-11-27 the person decided the statement that doesn't hold, after Claude Code checked the
finding against the page and the code.

**Changed on the page,** in the same change as this record:
- **What a failed look-up prevents.** "So no model guesses the account facts that the look-up
  didn't find." After a successful look-up, nothing checks that a draft states the record's
  values correctly, so "never invents account facts" was too broad.

**For the code:** both findings are under "Carried to later rings", added on 2026-11-27: "An
account file that isn't valid text reads as a missing record" and "Nothing checks the account
facts in a draft".
