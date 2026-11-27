# Plan the next step — statement check, 2026-11-27

This record checks `site/steps/plan/index.html` in the reading order of the browser passage in
`dev/reader-tests/plan-deep-dive/passage.md`. Quotes come from the page and its recordings.

- **Code checked.** HEAD was `8ec3e41a2c228ab5fcd3ec549ca8cceb0f334d92`.
  `git status --short -- src/` returned no lines. The page, its scripts and its checks are
  working-tree changes.
- **Recordings.** Each row names a file in `site/data/recordings/` by its question id.

| Question id | Run at (UTC) | Commit | Data version | Answer model | Prompt version |
| --- | --- | --- | --- | --- | --- |
| `tool_chained_current_plan_features` | `2026-11-24T12:17:07.882178Z` | `55ebb511afa9235259bde66252c741d882d3a084` | `5b017edb5c56` | `anthropic/claude-sonnet-5-5` | `cebc4c01a272` |
| `t0_current_refund_over_archived` | `2026-11-24T12:17:17.685768Z` | `55ebb511afa9235259bde66252c741d882d3a084` | `5b017edb5c56` | `anthropic/claude-sonnet-5-5` | `cebc4c01a272` |

## Statements and where they hold

Python paths start at `src/deploydesk/`. “Question 1” and “Question 2” refer to the recording
files above in that order. A row counts as one check and can group repeated claims.
**Doesn't hold** marks a row with a proposed wording below.

A chunk is one piece of a policy document. A look-up reads an account record. A handoff asks
a billing specialist to take over and gives a reason. The data version identifies the policy
documents, their summary file and every file in `data/fixtures/`. Running `data_version.py:16–36`
(`data_version`) gave `5b017edb5c56`. The recorded commit and HEAD have the same `src/`
and `data/` files.

I ran both questions with today's account files, the saved search results and a stand-in answer
model that returned the recorded reply. For the times I used the saved events. The page subtracts
the start from the finish and counts calls from the finish event
(`site/js/run.js:45–59`, `visitsOf`). A difference of 0 whole milliseconds displays as
“under 1 ms” (`site/js/words.js:58–60`, `timeTaken`).

### Page title and why the step exists

| Statement | Where it holds | Value on today's data |
| --- | --- | --- |
| “Plan the next step”, “Deep dive” and “Back to the same question and step”. “Skip to content”, “Main menu”, “Home”, “Policies”, “Account records”, “How it's tested” and “Prompt loop”. | `site/steps/plan/index.html:19–54`<br>`site/js/back-link.js:13–20` (`question`, `step`). | The back link opens Home. It keeps a valid question id and also keeps a positive whole step number when supplied. |
| “Rules in code, not a model, choose the next step”. “The step chooses one of three things to do next.” | `answer.py:813–853,1622–1630` (`_plan_node`, `_route_after_plan`, `_build_answer_graph`). | **Doesn't hold** as a count of every outcome. Code has 3 normal choices and a 4th route when it hands off at the limit. The 2 recordings only use the 3 normal choices. |
| “It runs again after each look-up that returns a record, and after each search that finds chunks.” | `answer.py:873–894,918–955,1632–1642` (`_act_retrieve_node`, `_route_after_retrieve`, `_act_tool_node`, `_route_after_action`, `_observe_node`, `_build_answer_graph`). | A successful action returns to planning. Question 1 returns twice and question 2 once. A failed look-up goes to Check the result and then Hand off. A search with 0 chunks goes straight to Decline. Both failure routes skip drafting, as confirmed with today's code. |
| “A sign in the colour of the planning step. An arrow leads from it to a record card, and an arrow leads back.” “Look up the account”. “A look-up reads one account record. The record comes back to this step.” | `site/steps/plan/index.html:67–78`<br>`answer.py:904–944,1637–1642` (`_act_tool_node`, `_route_after_action`, `_build_answer_graph`). | The picture shows 1 record and a return arrow. Question 1's 1 look-up returned 1 subscription. |
| “A sign in the colour of the planning step. An arrow leads from it to 6 pieces of policy, and an arrow leads back.” “Search the policies”. “A search finds chunks: pieces of the policy documents. The chunks come back to this step.” | `site/steps/plan/index.html:80–91`<br>`answer.py:856–894,1632–1642` (`_act_retrieve_node`, `_route_after_retrieve`, `_build_answer_graph`). | The drawing shows 6 pieces to illustrate the route. Each recorded search returned 8 chunks and went back to planning. |
| “A sign in the colour of the planning step. An arrow leads from it to a page being written. No arrow leads back.” “Write a draft”. “The answer model, the language model that drafts each answer, writes from the question and the evidence.” | `site/steps/plan/index.html:93–103`<br>`answer.py:341–348,959–1001,1642–1647` (`_build_prompt`, `_generate_node`, `_build_answer_graph`). | Drafting goes to Check the result. There is no direct return arrow. The draft gets the question, the policy chunks and any account records. Each example drafts once. |
| “The answer model only writes text. It can't choose a look-up or add a step.” | `request_calls.py:63–82,100–107` (`generate`)<br>`answer.py:820–853,904–911,959–1001,1607–1653` (`_plan_node`, `_route_after_plan`, `_act_tool_node`, `_generate_node`, `_build_answer_graph`). | The model client returns text and has 0 look-ups it can call. Code builds the steps and chooses how to route them. A later check can route again based on what the model wrote. |

### How it chooses

| Statement | Where it holds | Value on today's data |
| --- | --- | --- |
| “How it chooses, on two recorded questions”. “The step tries three rules in this order. The first rule that fits decides.” “The three rules”. | `site/steps/plan/index.html:109–123,197,227`<br>`answer.py:820–844` (`_plan_node`). | The 3 rules are look up, search, draft. Each branch that fits returns before the next one. The page has 2 recordings. |
| “It doesn't judge whether the evidence is good enough. The check after the draft does that.” | `answer.py:820–844,1004–1053,1198–1223` (`_plan_node`, `_validate_node`, `_review_node`)<br>`answer.py:414–429` (`_parse_model_answer`, `_validate_answer_citations`)<br>`schema.py:122–135` (`require_citations_when_grounded`). | **Doesn't hold** for the claim about the check. Planning checks which work remains. Check the result verifies reply format and citation ids. It does not read the cited text for support. The optional answer-review model can judge whether the evidence supports the draft. It was off for both recordings. |
| “Rule 1: a look-up the question needs hasn't run”. “Then the step looks it up.” “Invoice look-ups come first.” | `answer.py:820–829,1310–1321` (`_plan_node`, `_next_tool_call`)<br>`tools.py:393–411` (`select_tool_calls`). | The first chosen look-up that hasn't yet returned a record runs next, if the limit leaves room. Code puts invoice ids ahead of customer ids even when they occur later in the question. I ran the selector on both types of id together and it put the invoice first. |
| “A question needs a look-up when it names an id together with a word that asks about that record.” | `tools.py:41–42,393–409,603–612` (`CUSTOMER_ID_PATTERN`, `INVOICE_ID_PATTERN`, `select_tool_calls`, `_unique_matches`). | **Doesn't hold** as a word or meaning check. Code needs a matching id and a character match anywhere in the lowercased question. A term can occur inside a longer word. “Can I mention airplanes in a note for cus_acme?” selected 1 subscription look-up because “airplanes” contains “plan”. |
| “an invoice id with one of credit, invoice, payment or status”. “Look up that invoice leads to Look up the account”. | `site/steps/plan/index.html:132–134`<br>`tools.py:42,65,393–403` (`INVOICE_ID_PATTERN`, `INVOICE_TERMS`, `select_tool_calls`)<br>`step_events.py:69–77` (`STORYBOARD`). | All 4 terms match the code. The selector chooses `get_invoice`. The 2 recordings contain 0 invoice look-ups. |
| “a customer id with one of account, customer, plan, renewal, seat, subscription or workspace”. “Look up that customer's subscription leads to Look up the account”. | `site/steps/plan/index.html:136–138`<br>`tools.py:41,56–64,393–409` (`CUSTOMER_ID_PATTERN`, `ACCOUNT_TERMS`, `select_tool_calls`)<br>`step_events.py:69–77` (`STORYBOARD`). | All 7 terms match the code. The selector chooses `get_subscription`. Question 1 makes 1 subscription look-up. |
| “Rule 2: no search has run yet”. “Then the step searches the policies.” | `answer.py:831–839,873–880,1122–1144` (`_plan_node`, `_act_retrieve_node`, `_validator_retry_state`). | **Doesn't hold** on a retry. The rule checks `has_retrieved`, which code can clear after a search has already run. Each recording searches once. I also ran a question whose citation failure remained after repair. Code reset the flag and searched a 2nd time. |
| “When the question asks about the customer's current plan, the search also includes the plan that the account look-up found.” “The question's own words and, for such a question, the plan found”. “Search with them leads to Search the policies”. | `answer.py:166–171,831–839,1324–1344` (`PLAN_CONTEXT_PATTERN`, `_plan_node`, `_policy_retrieval_query`)<br>question 1 lines 852–855 and question 2 lines 754–757 (`trace.retrieval_steps`). | **Doesn't hold** for all ways to ask. The original question always goes into the search. The code adds plan text only for a match like “current plan”, “existing plan”, “their plan”, or “plan the customer is on”. A successful subscription must supply a text value for `plan`. Question 1 adds `plan=Growth`. Question 2 adds 0 plan facts. I also tried “What plan is customer cus_acme on?” with the Acme record. The query stayed the same. |
| “Rule 3: otherwise”. “The look-ups and the search are done, so the step asks for a draft.” “Hand over the evidence leads to Write a draft”. | `answer.py:820–844,959–979,1622–1630` (`_plan_node`, `_generate_node`, `_build_answer_graph`). | The final plan pass of each example asks for 1 draft. The earlier look-ups and search for that pass have finished. |
| “Look-ups and searches share one limit”. “A question gets at most 3 look-ups and searches in all. Rules 1 and 2 check the limit before they act. If the next one would be the fourth, code hands the question off.” “Three filled slots, then a fourth slot with a cross on it.” “It would be the fourth leads to Hand off”. | `site/steps/plan/index.html:168–185`<br>`answer.py:158,191–205,820–839,941–955,1347–1364` (`MAX_PLAN_STEPS`, `answer_with_trace`, `_plan_node`, `_observe_node`, `_validate_max_steps`, `_action_limit_escalation`). | The illustration fills 3 slots and crosses out slot 4. The default and maximum limit is 3. Both action rules check the completed count before starting work. A failed action ends the question before it adds to that count. |
| “The limit means no question can keep looking things up without end, so each question's time and cost have a ceiling.” | `answer.py:820–839,947–955,1040–1049` (`_plan_node`, `_observe_node`, `_validate_node`)<br>`request_calls.py:43–57,84–105,131–135` (`RequestCalls`, `generate`, `_call_allowance_seconds`)<br>`config.py:53–66,92–100` (`LLMTimeoutSettings`, `configured_request_deadline_seconds`). | **Doesn't hold** for the claimed time and cost ceiling. The rule caps look-ups and searches at 3. Separate settings control model calls. The default 120-second clock controls whether a call may start. It does not stop a slow look-up, search or ongoing reply. The look-up and search count alone sets no price. |
| “A handoff means DeployDesk says that a billing specialist must answer, and why. A billing specialist is the person who answers a handed-off question.” | `answer.py:590–605,1354–1364` (`_escalation_answer`, `_action_limit_escalation`). | The limit reply says the support checks could not finish within the allowed number of actions and asks a billing specialist to take over. |
| “Question 1: A question that needs a look-up”. “Question 1 · Real data”. “What the step chose each time it ran”. “Each card is one pass: one time the step ran. The look-up came first, then the search, then the draft.” | `site/steps/plan/index.html:195–224`<br>`site/js/plan.js:115–134` (`drawExample`)<br>question 1 lines 63–603,939–948 (`events`, `trace`). | The 3 plan passes choose 1 look-up, then 1 search, then 1 draft. The local replay with saved search results followed the same order. |
| “This picture needs the page's script. It shows a recorded question that names a customer. The step ran once to choose the look-up, again to choose the search, and again to ask for a draft.” | `site/steps/plan/index.html:203`<br>`site/js/example.js:41–46,184–192` (`loadExamples`, `fillDeepDive`)<br>question 1 lines 24–26,63–603 (`question`, `events`). | 3 plan passes, in the order stated. The fallback is in the HTML. |
| “For **customer** *cus_acme*, which feature of their current **plan** provides service-level agreement tracking?” “A word that asks about the account”. “The customer id”. | `site/js/plan.js:49–54,115–117` (`lookUpSpans`, `drawExample`)<br>`tools.py:41,56–64,405–409` (`CUSTOMER_ID_PATTERN`, `ACCOUNT_TERMS`, `select_tool_calls`)<br>question 1 lines 24–26,939–947 (`question`, `trace.tool_calls`). | The code's list includes both marked terms, “customer” and “plan”. It finds 1 customer id, `cus_acme`. |
| “Pass 1”. “Look-ups and searches so far: 0 of 3”. “Rule 1: A look-up the question needs hasn't run. — Fits. Look-up: The subscription of cus_acme”. “Rule 2: No search has run yet. — Not reached.” “Rule 3: Otherwise. — Not reached.” “Needs account facts leads to Look up the account”. “Took: under 1 ms.” | `answer.py:820–829` (`_plan_node`)<br>`site/js/plan.js:62–65,80–110,119–132` (`detailOf`, `passCard`, `passRow`, `drawExample`)<br>question 1 lines 63–117,963–980 (`events`, `tool_evidence`). | Pass 1 and the matching table row show 0 of 3 used. Rule 1 fits, 2 and 3 are unreached. `plan-account` runs `get_subscription` for `cus_acme`. Took under 1 ms (4 − 4). |
| “Pass 2”. “Look-ups and searches so far: 1 of 3”. “Rule 1: A look-up the question needs hasn't run. — Doesn't fit.” “Rule 2: No search has run yet. — Fits. Added to the search: plan=Growth”. “Rule 3: Otherwise. — Not reached.” “No search yet leads to Search the policies”. “Took: under 1 ms.” | `answer.py:820–839,1324–1344` (`_plan_node`, `_policy_retrieval_query`)<br>`site/js/plan.js:67–69,80–110,119–132` (`detailOf`, `passCard`, `passRow`, `drawExample`)<br>question 1 lines 137–215,852–855 (`events`, `trace.retrieval_steps`). | Pass 2 and the row show 1 of 3 used. Rule 1 does not fit, 2 fits, 3 is unreached. `plan-search` goes to Search the policies with the question plus `plan=Growth`. Took under 1 ms (5 − 5). |
| “Pass 3”. “Look-ups and searches so far: 2 of 3”. “Rule 1: A look-up the question needs hasn't run. — Doesn't fit.” “Rule 2: No search has run yet. — Doesn't fit.” “Rule 3: Otherwise. — Fits.” “Search done leads to Write a draft”. “Took: under 1 ms.” | `answer.py:820–844` (`_plan_node`)<br>`site/js/plan.js:80–110,119–132` (`passCard`, `passRow`, `drawExample`)<br>question 1 lines 544–610 (`events`). | Pass 3 and the row show 2 of 3 used. Rules 1 and 2 do not fit, 3 fits. `plan-draft` goes to Write a draft. Took under 1 ms (1,389 − 1,389). |
| “Look-ups and searches this question used: 2 of 3”. “Read this picture as a table”. “Pass”, “Look-ups and searches so far”, “The rule that decided”, “The next step”, “Took”. | `site/steps/plan/index.html:211–220,275–280`<br>`site/js/plan.js:30,37–41,106–134` (`COUNTED`, `showUsed`, `passRow`, `drawExample`)<br>question 1 lines 852–855,939–948 (`trace`). | 2 of 3 used in all. The 3 table rows report the winning rule, route and times checked in the cards above. |
| “The path this question took. The filled steps are this page's.” “The steps this question took, in order”. | `site/js/example.js:153–175` (`showPath`)<br>question 1 lines 29–797 (`events`). | In order, with time and model calls. Read the question, under 1 ms and 0. Plan the next step (filled), under 1 ms and 0. Look up the account, under 1 ms and 0. Plan the next step (filled), under 1 ms and 0. Search the policies, 1,382 ms and 0. Plan the next step (filled), under 1 ms and 0. Write a draft, 1,962 ms and 1. Check the result, under 1 ms and 0. Review, if switched on (off), under 1 ms and 0. Answer, or a handoff that the draft wrote, under 1 ms and 0. The final reply answered the question. |
| “This recording”. “Recorded on: 2026-11-24”, “Answer model: claude-sonnet-5-5”, “Prompt version: cebc4c01a272”, “Data version: 5b017edb5c56”. | `site/js/example.js:136–144` (`showRecording`)<br>question 1 lines 2–12 (`header`). | 2026-11-24, `claude-sonnet-5-5`, `cebc4c01a272`, `5b017edb5c56`. The day comes from the saved UTC time. |
| “Question 2: A question with no look-up”. “Question 2 · Real data”. “What the step chose each time it ran”. “The question names no id, so rule 1 never fits. The search came first, then the draft.” “A tenant's inaugural payment happened eleven calendar days ago, with two dozen resolved conversations. Does reimbursement remain available?” | `site/steps/plan/index.html:225–247`<br>`tools.py:393–411` (`select_tool_calls`)<br>question 2 lines 24–26,63–117,457–512,841–842 (`question`, `events`, `trace`). | There are 0 matching ids and look-ups. Its 2 plan passes choose search, then draft. The question quotes 11 days and 24 conversations. |
| “This picture needs the page's script. It shows a recorded question about a refund policy. The step ran once to choose the search, and again to ask for a draft.” | `site/steps/plan/index.html:233`<br>`site/js/example.js:41–46,184–192` (`loadExamples`, `fillDeepDive`)<br>question 2 lines 24–26,63–117,457–512 (`question`, `events`). | The fallback is in the HTML. Both recorded plan passes match it. |
| “Pass 1”. “Look-ups and searches so far: 0 of 3”. “Rule 1: A look-up the question needs hasn't run. — Doesn't fit.” “Rule 2: No search has run yet. — Fits.” “Rule 3: Otherwise. — Not reached.” “No search yet leads to Search the policies”. “Took: under 1 ms.” | `answer.py:820–839` (`_plan_node`)<br>`site/js/plan.js:80–110,119–132` (`passCard`, `passRow`, `drawExample`)<br>question 2 lines 63–117,754–757 (`events`, `trace.retrieval_steps`). | Pass 1 and the row show 0 of 3 used. Rule 1 does not fit, 2 fits, 3 is unreached. `plan-search` searches the original question. Took under 1 ms (3 − 3). |
| “Pass 2”. “Look-ups and searches so far: 1 of 3”. “Rule 1: A look-up the question needs hasn't run. — Doesn't fit.” “Rule 2: No search has run yet. — Doesn't fit.” “Rule 3: Otherwise. — Fits.” “Search done leads to Write a draft”. “Took: under 1 ms.” | `answer.py:820–844` (`_plan_node`)<br>`site/js/plan.js:80–110,119–132` (`passCard`, `passRow`, `drawExample`)<br>question 2 lines 446–512 (`events`). | Pass 2 and the row show 1 of 3 used. Rules 1 and 2 do not fit, 3 fits. `plan-draft` goes to Write a draft. Took under 1 ms (1,150 − 1,150). |
| “Look-ups and searches this question used: 1 of 3”. “Read this picture as a table”. “Pass”, “Look-ups and searches so far”, “The rule that decided”, “The next step”, “Took”. | `site/steps/plan/index.html:240–247,275–280`<br>`site/js/plan.js:30,37–41,106–134` (`COUNTED`, `showUsed`, `passRow`, `drawExample`)<br>question 2 lines 754–757,841–842 (`trace`). | 1 of 3 used in all. The 2 rows agree with the cards above. |
| “The path this question took. The filled steps are this page's.” “The steps this question took, in order”. | `site/js/example.js:153–175` (`showPath`)<br>question 2 lines 29–699 (`events`). | In order, with time and model calls. Read the question, 1 ms and 0. Plan the next step (filled), under 1 ms and 0. Search the policies, 1,146 ms and 0. Plan the next step (filled), under 1 ms and 0. Write a draft, 2,963 ms and 1. Check the result, under 1 ms and 0. Review, if switched on (off), under 1 ms and 0. Answer, or a handoff that the draft wrote, under 1 ms and 0. The final reply answered the question. |
| “This recording”. “Recorded on: 2026-11-24”, “Answer model: claude-sonnet-5-5”, “Prompt version: cebc4c01a272”, “Data version: 5b017edb5c56”. | `site/js/example.js:136–144` (`showRecording`)<br>question 2 lines 2–12 (`header`). | 2026-11-24, `claude-sonnet-5-5`, `cebc4c01a272`, `5b017edb5c56`. |
| “The recordings could not load, so the pictures that need them are described in words.” | `site/steps/plan/index.html:203,233,252`<br>`site/js/example.js:184–192` (`fillDeepDive`). | The page has 2 fallback paragraphs and reveals the warning if the script fails to draw the examples. |

### What can go wrong, and what DeployDesk does then

| Statement | Where it holds | Value on today's data |
| --- | --- | --- |
| “Rule 1 makes one look-up for each id it finds.” | `tools.py:393–411,603–612` (`select_tool_calls`, `_unique_matches`)<br>`answer.py:820–829,941–944,1310–1321` (`_plan_node`, `_route_after_action`, `_next_tool_call`). | **Doesn't hold** for every id as written. Code selects 1 candidate per distinct id of the required kind. The matching term must also be present. A limit or earlier failure can stop it before it runs all candidates. I ran the selector with a repeated id and got 1 candidate for it. |
| “A question that names three customer ids, with the word ‘plan’, makes 3 look-ups. The search would then be the fourth.” | `tools.py:405–409` (`select_tool_calls`)<br>`answer.py:820–839,912–944` (`_plan_node`, `_act_tool_node`, `_route_after_action`). | **Doesn't hold** for every such question. Three distinct ids with matching records can use all 3 slots. With the unknown customer first, the local run stopped after 1 failed look-up and made 0 searches. |
| “A question needs a fourth look-up or search”. “No recording holds such a question, so this picture is drawn, not recorded.” “A look-up” (3 cards). “The search, which doesn't run”. “What DeployDesk does then”. “Code hands the question off leads to Hand off”. | `site/steps/plan/index.html:303–321`<br>`tools.py:405–409` (`select_tool_calls`)<br>`answer.py:820–839,947–955,1354–1364` (`_plan_node`, `_observe_node`, `_action_limit_escalation`)<br>`step_events.py:75,87–94` (`STORYBOARD`). | I ran the example with `cus_acme`, `cus_globex` and `cus_lumen`. The graph made 3 successful look-ups, 0 searches and 0 model calls. Plan pass 4 went to Hand off. An earlier failed look-up would stop sooner. Of 7 site recordings, 0 select 3 customer ids. |
| “The evidence found doesn't answer the question”. “A question mark, 6 pieces of policy, none marked as fitting, and an arrow on to a page being written.” “This step doesn't read the chunks.” | `site/steps/plan/index.html:326–337`<br>`answer.py:820–844` (`_plan_node`). | The drawing shows 6 unmarked pieces. Planning checks whether search work is done without reading the chunks. Both recordings returned 8 pieces. |
| “Once a search has run, it asks for a draft.” | `answer.py:831–844,873–894,1632–1642` (`_plan_node`, `_act_retrieve_node`, `_route_after_retrieve`, `_build_answer_graph`). | **Doesn't hold** for an empty search. There is no return to planning if the result has 0 chunks. The stand-in empty search went straight to Decline with 0 drafts. |
| “What DeployDesk does then”. “After the draft, a later step, Check the result, looks for missing evidence. That is a draft that doesn't hand off and cites no chunk, or a draft that cites a chunk DeployDesk didn't find.” | `schema.py:122–135` (`require_citations_when_grounded`)<br>`answer.py:414–429,1411–1423,1525–1548` (`_parse_model_answer`, `_validate_answer_citations`, `_validate_generated_answer`, `_deficiency_from_repair_reason`). | These are the 2 citation failures that can send planning back for more evidence. An answer without a handoff needs at least 1 citation. Every citation must name a document and chunk returned by the search. A citation check does not compare the claim with the chunk's words. |
| “When it finds some and DeployDesk's limits allow, the question comes back to this step.” “Otherwise DeployDesk declines.” | `answer.py:191–205,1023–1049,1147–1195,1393–1491` (`answer_with_trace`, `_validate_node`, `_abstention_state`, `_route_after_validate`, `_validate_generated_answer`). | **Doesn't hold** at the first failed check. The checker can try to repair the reply first. The default permits 2 tries to parse and check, including the original draft. If either citation failure remains at the end, a return to planning requires room for another action and another draft. With no room, that failure causes a decline. A timely repair can pass, and unreadable output, a cut-off reply or a call error can take another route. |
| “The earlier search's chunks are set aside, so rule 2 fits and the step searches again.” | `answer.py:831–844,1039–1049,1122–1144,1310–1344` (`_plan_node`, `_validate_node`, `_validator_retry_state`, `_next_tool_call`, `_policy_retrieval_query`). | The retry clears old chunks and the flag that a search ran. It keeps prior account records. In local runs, each of the 2 citation failures caused a 2nd search with the same query when the limit was 3. With the limit set to 2 after the look-up and first search, each run declined. |

## The check

### Statements that don't hold

- **“The step chooses one of three things to do next.”** It also ends the work if the next
  action would use too many look-ups and searches. Proposed wording, “The step normally chooses
  a look-up, a search or a draft. It can also hand the question off at the limit.”
- **“The check after the draft does that.”** The check reads the reply's structure and
  citation ids. Proposed wording, “Check the result checks the reply's format and its citation
  ids. When answer review is on, a second language model can assess how well the evidence supports the draft.”
- **“A question needs a look-up when it names an id together with a word that asks about that
  record.”** The term can be part of a longer word. Proposed wording, “The code looks for an
  id and any of the terms below. It also matches a term inside a longer word.”
- **“Rule 2: no search has run yet”.** A later check can clear the search result and send the
  question back. Proposed wording, “Rule 2: There are no chunks from a search to use yet.”
- **“When the question asks about the customer's current plan, the search also includes the
  plan that the account look-up found.”** Code checks for particular phrases. Proposed wording,
  “For wording such as ‘current plan’ or ‘their plan’, the search adds the plan when a
  subscription look-up found one.”
- **“Each question's time and cost have a ceiling.”** The 3-action limit caps how much account
  and search work the code can request. Model-call settings work separately. Proposed wording,
  “The limit stops the question after at most 3 look-ups and searches in all.”
- **“Rule 1 makes one look-up for each id it finds.”** The planner selects one per distinct
  id of the right kind and checks the limit before each call. Proposed wording, “Rule 1 gives
  each distinct id of the needed kind one turn. An earlier failure or the limit can end the
  question first.”
- **“A question that names three customer ids, with the word ‘plan’, makes 3 look-ups.”**
  A failed call can stop the others. Proposed wording, “If the look-ups for 3 distinct customer ids
  all succeed, the search would be the fourth action.”
- **“Once a search has run, it asks for a draft.”** A search with 0 chunks goes to Decline.
  Proposed wording, “When the needed look-ups are done and the search returns chunks, this step
  asks for a draft.”
- **“When it finds some and DeployDesk's limits allow, the question comes back to this step.”
  “Otherwise DeployDesk declines.”** The code tries to fix the draft first when it can.
  Proposed wording, “Check the result can ask the answer model to fix its citations. If the
  citation problem remains, DeployDesk searches again when both a search and a draft fit the
  limits. If either is at its limit, DeployDesk declines.”

### For the code

- **Known, 2026-11-27. A question that needs three or more look-ups is always handed off.**
  The three-account example confirmed 3 look-ups and no room to search. The milestone guide
  already carries this under “Carried to later rings”.
- **Part of a word can trigger a look-up the question did not ask for.** “Airplanes” matches
  “plan” today. Match whole terms and include any wanted plurals in the list. Test that an
  unrelated word containing a term leaves the question free to search.

Statements checked: 44. Hold: 34. Don't hold: 10. For the code: 2.

## Decisions

On 2026-11-27 the person decided each statement that doesn't hold, after Claude Code checked
the findings against the page and the code.

**Changed on the page,** in the same change as this record:
- **What judges the evidence.** "It doesn't judge whether the evidence is good enough. The
  answer model decides that, when it writes the draft." Check the result checks only that the
  draft cites chunks DeployDesk found, as the deep dive "Search the policies" says.
- **The fix before the question comes back.** "When it finds some, the answer model is asked
  once to fix the draft. If the fix fails and DeployDesk's limits allow, the question comes back
  to this step." The wording follows "Search the policies".

**Kept as they are:**
- **"The step chooses one of three things to do next."** The picture of the limit, just below,
  shows the handoff at the limit.
- **A look-up word inside a longer word.** This is a finding for the code, now carried.
- **"Rule 2: no search has run yet".** The card "The evidence found doesn't answer the question"
  says how the rule fits again after a retry.
- **Current-plan wording.** "Asks about the customer's current plan" is what that wording does.
- **"Each question's time and cost have a ceiling."** The sentence gives this limit's purpose.
  The limits on drafts and on time belong to other deep dives.
- **"Rule 1 makes one look-up for each id it finds."** The same id twice is one id. A failed
  look-up hands the question off, as "Look up the account" shows.
- **Three customer ids.** When a look-up fails, the question is still handed off, so the ending
  is the same.
- **"Once a search has run, it asks for a draft."** "Why the step exists" says that the step
  runs again only after a search that finds chunks.

**For the code:** both findings are under "Carried to later rings": the known one, and "A word
that contains a look-up word starts a look-up", added on 2026-11-27.
