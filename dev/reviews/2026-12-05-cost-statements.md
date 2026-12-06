# Limits and cost — statement check, 2026-12-05

- **Code checked.** HEAD was `9f29b424296abe1e24590780c70ec801e6bced00`.
- **Page.** `site/cost/index.html`, SHA-256
  `746f79342155a9fa368a68de0f53bfb8677a0fb0ea0d1dfa15f0db7110619106`.
- **Script.** `site/js/cost.js`, SHA-256
  `f8c06d78f967df3470ce5803b50448fa6a8f73cad49b70aeff2fe256a8589b85`.
- **Stylesheet.** `site/css/cost.css`, SHA-256
  `14b64229fc092a8c39b7bab290bd9f71eee290f2e828a8769523d1453c3dada6`.

All three files were new in the working tree. I served the site with `make demo-serve` and
read it in Chromium. I checked its accessibility tree, turned JavaScript off, and loaded it
with a missing data response. I also followed its links and measured the line and menu.

The tables follow the HTML. Each row counts as one check. **Doesn't hold** marks a statement
with proposed wording below its table. Rows for hidden text say when it shows or who reads it.
The served HTML has no figures in its words or templates. The script fills the values.

- **HTML** means `site/cost/index.html`. **Script** means `site/js/cost.js`.
- **CSS** means `site/css/cost.css`. **Limits** means `site/data/limits.json`.
- **Answer** means `src/deploydesk/answer.py`. **Calls** means `src/deploydesk/request_calls.py`.
- **Config** means `src/deploydesk/config.py`. **Events** means `src/deploydesk/step_events.py`.
- **Milestone** means `dev/milestones/milestone-12-ring10-recorded-mode.md`.
- The decision records are under `docs/adr/`. ADR-0031 covers time and call counts.
  ADR-0032 covers larger replies. ADR-0034 covers answer review. ADR-0057 covers the single search.

## Menu and page name

| Statement | Where it holds | Value on today's data |
| --- | --- | --- |
| Browser title (HTML 7). | HTML:7,73. | “Limits and cost — DeployDesk”. |
| “Skip to content” (HTML 22). | HTML:22,32. | The link targets the focusable main region at `#main`. |
| “Main menu” (HTML 23). | HTML:23–30. Milestone:1096–1100. | The navigation has that accessible name and six links. The menu omits `/cost/`. |
| “Home” (HTML 24). | HTML:24. `site/index.html:7,23–31`. | Opens `/`. |
| “Policies” (HTML 25). | HTML:25. `site/policies/index.html:7,22–30`. | Opens `/policies/`. |
| “Account records” (HTML 26). | HTML:26. `site/account-records/index.html:24–28,33`. | Opens `/account-records/`. |
| “Testing” (HTML 27). | HTML:27. `site/testing/index.html:27,52`. | Opens “How DeployDesk is tested” at `/testing/`. |
| “Built with” (HTML 28). | HTML:28. `site/built/index.html:7,27,41`. | Opens “How DeployDesk is built” at `/built/`. |
| “Prompt loop” (HTML 29). | HTML:29. `site/prompt-loop/index.html:7,28–29`. | Opens `/prompt-loop/`. |
| Page name (HTML 73). | HTML:7,73. Milestone:1086–1094,1096–1100. | “Limits and cost”. |

The reason for omitting the menu link is in Milestone:1096–1100. In Chromium's phone view at
320 px, the menu took two rows. Adding “Cost” after “Prompt loop” in the browser made three
rows on the home page, this page, “Review, if switched on” and “How DeployDesk is built”.

## Part 1 heading and fallback

| Statement | Where it holds | Value on today's data |
| --- | --- | --- |
| “The time and repetition limits in DeployDesk's agentic loop” (HTML 77). | Calls:84–89,131–135 (`generate`, `_call_allowance_seconds`). Answer:156–161,813–835,1022–1028 (`_plan_node`, `_validate_node`). | The first picture covers when calls can start. The second covers repeated work. |
| DeployDesk limits one question in time and in how often a step repeats (HTML 78). | Calls:43–57,84–89 (`__init__`, `generate`). Answer:813–835,1022–1028,1204–1209,1335–1347. | There is a time check before a model call and separate counts of the work that can repeat. |
| Without the script, the pictures and the limit values and settings need the script (HTML 79). | Script:100–132,145–160,296–306 (`showLimits`, `drawTimeline`, load callback). `site/css/deep-dive.css:149–163`. | The paragraph showed with JavaScript off. Both pictures and both boxes were hidden. |

Milestone:1090–1094 explains why the page shows the limits and cost for one question.

## Time picture

| Statement | Where it holds | Value on today's data |
| --- | --- | --- |
| “Illustration” (HTML 95). | HTML:93–98. Script:145–160 (`drawTimeline`). | A picture from the limits file, with three examples. |
| A model call starts only while enough time is left (HTML 96). | Calls:84–89,131–135 (`generate`, `_call_allowance_seconds`). | A call with the default settings needs at least 60 s left when the code checks. |
| “The line is drawn to scale” (HTML 97). | Script:145–159 (`drawTimeline`). CSS:95–112,130–153,155–167. | The segment widths use 60, 30 and 30 shares of 120. Chromium measured 50%, 25% and 25% within a pixel. |
| The line's times are the defaults (HTML 97). | Limits:2–13. `src/deploydesk/offline/demo_data.py:104–114` (`_limits`). Script:122–126 (`showLimits`). | The qualifier shows. The export uses the defaults in code, even when the shell sets other values. |
| Each call's position is only an example (HTML 97). | CSS:180–195,198–234,250–275. Script:145–159 (`drawTimeline`). | CSS places the three checks at 22% and 78% of the open part, and 45% into the reserved part. |
| “The question starts” (HTML 101). | Calls:43–46 (`__init__`). Answer:648–675 (`_run_answer_graph`). | The line starts at 0 s, when the request call recorder starts its clock. |
| “Its time ends: 120 s” (HTML 101). | Config:35–36,94–100 (`configured_request_deadline_seconds`). Limits:2–5. Calls:43–45,84–89. | The default time used in the check is 120 s. |
| “The last 60 s are the waits that one call may need, so no new call starts in them” (HTML 105). | Calls:84–89,131–135 (`generate`, `_call_allowance_seconds`). `tests/test_request_calls.py:221–231` (`test_deadline_allows_exact_remaining_allowance`). ADR-0031:64–74. | **Doesn't hold** at the start of the marked span. The check compares with `>`, so a call can start at exactly 60 s elapsed. It refuses after that. |
| Key for the first try (HTML 107). | Config:55–68 (`LLMTimeoutSettings`). Script:145–159 (`drawTimeline`). CSS:141–147,169–177. | Its solid segment represents the first try's 30 s share. |
| Key for each retry (HTML 108). | Config:63–68. Script:145–160 (`drawTimeline`). CSS:148–153,178. | The hatched segment is 30 s. The key shows once because the default allows one retry. |
| “A time check comes before each model call” (HTML 115). | Calls:63–105 (`generate`). Answer:942–964,1388–1398 (`_generate_node`, `_validate_generated_answer`). `src/deploydesk/reviewer.py:87–109` (`review_answer`). | Yes for each application call in one question. The five paths are listed below. |
| The first lane's call starts because enough time is left (HTML 115). | CSS:250–257. Calls:84–89 (`generate`). | The check is at about 13 s elapsed on the default line. About 107 s remain, so the call starts. |
| The second lane's call starts in time (HTML 119). | CSS:250–274. Calls:84–89 (`generate`). | The check is at about 47 s elapsed. About 73 s remain, so the call starts. |
| The second call can run past the end because the clock does not stop it (HTML 119). | Calls:84–89,99–108 (`generate`). ADR-0031:102–109. | The check runs before the call. It does not stop a running call at 120 s. |
| The third lane's call cannot start because too little time is left (HTML 123). | CSS:250–255,275. Calls:84–89 (`generate`). | The check is at 87 s on the default line. The 33 s left cannot cover the 60 s share. |
| An answer-model call that cannot start makes DeployDesk decline (HTML 125). | Answer:960–964,987–1016,1069–1079,1133–1150,1394–1398,1584–1595. Events:82–84. | A draft or revision returns `_deadline_state` from `_generate_node`. A repair or larger reply raises to `_validate_node`, which returns the same state. `_route_after_validate` sends both to `_abstain_node`. |
| If answer review's call cannot start, the checked draft goes out without answer review (HTML 126). | Answer:1153–1202,1243–1249,1591–1595 (`_review_node`, `_route_after_review`, `_build_answer_graph`). Events:95. | `_review_node` returns the checked draft through `_complete_answer` with `review_skipped=True`. The route is `end`. If this was a revised draft, that draft goes out without the second reading. |

**Proposed wording for HTML 105.** “A call needs at least 60 s left to start. That
sets aside one wait for each try the call can make.” Use the existing value from the script
in place of the number.

The five calls checked in `RequestCalls.generate` are:

1. The original draft and new drafts after a check, from `_generate_node` (Answer:953–964).
2. The ordinary repair, from `_validate_generated_answer` (Answer:1352–1365,1388–1393).
3. The larger reply after a cut-off, from the same function (Answer:1345–1351,1388–1393).
4. The revision, from `_generate_node` with a different prompt (Answer:945–960).
5. Answer review, including the reading after a revision, from `review_answer`
   (`src/deploydesk/reviewer.py:87–109`). `_review_node` passes the same recorder.

An application call can send more than one HTTP request. The code checks before the
application call. It reserves both tries up front and leaves the retry to the provider's
library. Calls:84–89,131–135 and ADR-0031:64–74 give those reasons. Calls:84 and
ADR-0031:102–109 explain why a call may run past the line. The latter also names the pause
before a retry and points out that the clock does not stop look-ups or searches.
Answer:1179–1182 explains why the checked draft still goes out if answer review cannot start.

## Terms under the time picture

| Statement | Where it holds | Value on today's data |
| --- | --- | --- |
| “Terms in the picture” (HTML 134). | HTML:133–143. CSS:28–38. | Six terms show between the picture and its box. |
| “Wait: the time a call waits while no part of the reply arrives” (HTML 136). | `src/deploydesk/llm.py:162–166,343–347` (both client constructors). Installed `httpx/_config.py:127–130` (`Timeout.__init__`). Config:55–75. | **Doesn't hold** as the definition of the setting used in the picture. Both providers use 30 s each for a read, a write and waiting for a connection from the pool. Opening a connection has a separate 5 s default. The quoted meaning covers the read wait. |
| The answer model drafts each answer (HTML 137). | `AGENTS.md` terms table. Answer:942–960 (`_generate_node`). | The answer model produces the drafts in this loop. |
| A second model reads the draft in optional answer review (HTML 138). | Answer:1142–1178 (`_route_after_validate`, `_review_node`). `src/deploydesk/reviewer.py:87–109` (`review_answer`). | DeployDesk uses an answer-review model when the caller provides one or the settings enable it. |
| “Decline” says DeployDesk cannot answer and also hands the question off (HTML 139). | `AGENTS.md` terms table. Answer:602–626,1102–1139 (`_abstention_answer`, `_abstention_state`, `_abstain_node`). | The reply says why DeployDesk cannot answer and calls for a billing specialist. |
| “Handoff” tells the reader that a billing specialist must answer, and why (HTML 140). | `AGENTS.md` terms table. Answer:1296–1306,1493–1512 (`_action_limit_escalation`, `_llm_client_error_answer`). | These code paths give a reason and ask a billing specialist to take the question. |
| A billing specialist answers a handed-off question (HTML 141). | `AGENTS.md` terms table. `docs/ARCHITECTURE.md:8–10`. | The role has that responsibility. |

**Proposed wording for HTML 136.** “Wait. This limit applies to three kinds of wait. A try can
wait for the next part of the reply, to send part of the request, or for a free connection.
Opening a connection has its own setting.”

## Time box

| Statement | Where it holds | Value on today's data |
| --- | --- | --- |
| “The time limits: settings and detail” (HTML 146). | HTML:145–186. Limits:2–13. | The box has three rows, each for a setting that changes a time limit or retry count. |
| Each setting is an environment variable and an unset one uses its default (HTML 147). | Config:70–100 (`LLMTimeoutSettings.__post_init__`, `configured_llm_timeouts`, `configured_request_deadline_seconds`). Calls:43–57 (`__init__`). `src/deploydesk/app.py:274–302` (`post_query`). | All three are environment variables. A nonnumeric or invalid value raises `ValueError`, including zero or nonfinite seconds and negative or fractional retries. A combination too short to admit any call also raises. The HTTP question route returns 503 for these errors. |
| “The time for one question” and its setting (HTML 150–152). | Config:35–36,94–100. Limits:2–5. Script:115–120 (`showLimits`). | Setting: `REQUEST_DEADLINE_SECONDS`. The value is used before a call starts. |
| Deadline lines (HTML 153–154). | Config:35–36. Limits:2–5. Script:110–120 (`showLimits`). | Default: 120 s. The “In the code” line is absent. |
| “The wait for each try” and its setting (HTML 160–162). | Config:63–66,80–91. Limits:6–9. Script:115–120 (`showLimits`). | Setting: `LLM_TIMEOUT_SECONDS`. The value controls the waits described above. |
| Wait lines (HTML 163–164). | Config:63–64. Limits:6–9. Script:110–120 (`showLimits`). | Default: 30 s. The “In the code” line is absent. |
| “Retries for each model call” and its setting (HTML 170–172). | Config:67–68,80–91. Limits:10–13. `src/deploydesk/llm.py:162–166,343–347` (both client constructors). | Setting: `LLM_MAX_RETRIES`. It sets the most retries the provider library may use. |
| Retry lines (HTML 173–174). | Config:67–68. Limits:10–13. Script:110–120 (`showLimits`). | Default: 1. The “In the code” line is absent. |
| “Once the retries are used, the model call fails” (HTML 177). | Calls:99–128 (`generate`). ADR-0031:64–74. Installed `anthropic/_base_client.py:841–875` and `openai/_base_client.py:750–783` (`_should_retry`). | **Doesn't hold.** The last retry can succeed. Some errors stop the call before it uses any retry. |
| If the answer model's call fails, code hands the question off (HTML 179). | Answer:970–976,1029–1045,1142–1150,1401–1410,1493–1512 (`_generate_node`, `_validate_node`, `_route_after_validate`, `_validate_generated_answer`, `_llm_client_error_answer`). Events:86–94. | A call that raises a provider error goes to the code's handoff with `llm_client_error`. This is the `validate` to `end` route, and the storyboard shows “Hand off”. |
| If answer review's call fails, the checked draft goes out as it does when the call cannot start (HTML 180). | Answer:1175–1202,1243–1249 (`_review_node`, `_route_after_review`). Events:95. | The same handler sends the checked draft and marks answer review skipped. It records why it skipped. |
| Link to “Decline” for when no time remains for a call (HTML 184). | `site/steps/decline/index.html:117,153–170`. | The link lands at `/steps/decline/#works`. The section explains the time check and the different outcome for answer review. |
| Link to “Write a draft” for a failed model call (HTML 185). | `site/steps/draft/index.html:553,573–585`. | The link lands at `/steps/draft/#wrong`, which has a case for a failed model call. |

**Proposed wording for HTML 177.** “When a model call fails after any retries it can make,
the next step depends on the model.”

Config:35,63,65,67 gives the measurements to repeat before changing the defaults. The page
gives no reason for the choice of those values. Answer:1041–1044,1179–1182 gives the reasons
for keeping the code's handoff and sending the checked draft when answer review fails.

## Repetition picture

| Statement | Where it holds | Value on today's data |
| --- | --- | --- |
| “Illustration” and “The repetition limits: how often each step may repeat” (HTML 211–212). | HTML:209–241. Answer:156–161,813–835,1022–1028,1204–1239,1335–1351. | The figure shows four ways work can repeat. Its five central steps use the home page's names. |
| “The limits are the defaults” (HTML 213). | Limits:14–21. Script:122–126 (`showLimits`). | The paragraph is absent in Chromium. Neither limit has an environment setting in the export. |
| “Plan the next step” (HTML 216). | `site/index.html:106–109`. Answer:813–835 (`_plan_node`). | The planner chooses the next look-up, search or draft. |
| “At most 3 look-ups and searches in all” (HTML 219). | Answer:156–159,813–835,933–939 (`_plan_node`, `_observe_node`). Limits:14–17. ADR-0057:20–38. | The planner allows a combined count of three completed look-ups and searches. It searches at most once. |
| “The next one would be too many” leads to “Hand off” (HTML 220). | Answer:820–834,1296–1306,1041–1045,1142–1150. Events:75,86–94 (`STORYBOARD`). `site/index.html:139–142`. | When another look-up or search would exceed three, the planner sends a code handoff through validation. The accessibility tree read “The next one would be too many leads to Hand off”. |
| “Look up the account” (HTML 221). | `site/index.html:110–113`. Answer:820–827,883–924. Events:58–60,72,76–78. | The name matches the home page. A successful look-up returns to planning through observation. |
| “Search the policies” (HTML 221). | `site/index.html:114–117`. Answer:828–835,847–880. Events:60,73,76–81. | The name matches the home page. A search that finds chunks returns to planning. An empty search declines. |
| “Write a draft” (HTML 223). | `site/index.html:118–121`. Answer:942–984 (`_generate_node`). Events:62. | The name matches the home page. This step makes the draft call. |
| “Check the result” (HTML 224). | `site/index.html:122–125`. Answer:987–1045 (`_validate_node`). Events:63. | The name matches the home page. The repair runs inside this step, which checks the new reply. |
| The repair asks the answer model once more, at most 1 for each draft (HTML 227). | Answer:160–161,194–222,1335–1365,1384–1414. Script:79–87 (`limitSums`). Events:100,194–195. | The normal question route has two replies per draft at most, including the draft's first reply. The ordinary repair and the larger reply use the same place. The repair arrow loops within the check. |
| A new draft uses the same evidence, without another look-up or search (HTML 231). | Answer:816–819,942–960,1022–1028,1142–1148. ADR-0057:20–38. | If the check still finds a citation gap and a draft remains, it goes back to planning. `_plan_node` sends it straight to the draft step with the same evidence. |
| At most 3 drafts, including the first (HTML 231). | Answer:156–159,194–222,1022–1028,1204–1209,1289–1293. Calls:90–98 (`generate`). | The normal question route allows three draft calls. A repair does not count against this limit. A revision does. |
| Screen reader text for the new-draft loop (HTML 231). | HTML:230–231. CSS:461–482,515–526. Answer:816–819,1142–1148,1586–1589. | The arrow runs from under “Check the result” to “Plan the next step”. The accessibility tree read “This loop leads back to ‘Plan the next step’”. |
| “The question would need one more” leads to “Decline” (HTML 232). | Answer:1022–1028,1133–1148,1477–1490. Events:84. `site/index.html:135–138`. | A citation gap that still needs a draft at the limit goes to `_abstain_node`. The accessibility tree read “The question would need one more leads to Decline”. |
| “Review, if switched on” (HTML 234). | `site/index.html:126–130`. Answer:1153–1178 (`_review_node`). | The name matches the home page. Without answer review, the step finishes with the checked draft. |
| A revision is a new draft written with answer review's reason. It counts as a draft (HTML 237). | Answer:945–960,1204–1249,1591–1594. Calls:90–98 (`generate`). | The first review verdict can ask for one revision if a draft remains. A second verdict can accept or decline but cannot ask for another revision. |
| Screen reader text for the revision loop (HTML 237). | HTML:236–237. CSS:461–482,527–535. Answer:1223–1249,1591–1594. | The arrow runs from under review to “Write a draft”. The accessibility tree read “This loop leads back to ‘Write a draft’”. The figure draws no separate exit here. The code declines if it cannot grant a revision the answer-review model asks for. |
| “Answer, or a handoff that the draft wrote” (HTML 239). | `site/index.html:131–134`. Answer:1030–1050,1164–1173,1215–1222. Events:95. | The name matches the home page. An accepted draft may be an answer or a handoff the answer model chose. |

Answer:816–819 and ADR-0057:20–38 give the reason to reuse the chunks. Answer:968–969,1341–1349
and ADR-0032:20–25 explain why the check uses the repair's place for a larger reply.
ADR-0034:96–109 explains why a revision uses the same draft count.

## Repetition box

| Statement | Where it holds | Value on today's data |
| --- | --- | --- |
| “The repetition limits: settings and detail” (HTML 244). | HTML:243–270. Limits:14–21. | Two rows show numbers from the code. Neither row has an environment setting. |
| “Look-ups, searches and drafts” and its three possible lines (HTML 247–251). | Answer:156–159. Limits:14–17. Script:110–120 (`showLimits`). | In the code: 3. “Setting” and “Default” are absent. |
| The limits share a value and change together (HTML 254). | Answer:194–222,813–835,1022–1028,1204–1209,1289–1293. | Both counters compare with the same `max_steps`. Its default and highest value are 3. One counter counts look-ups and searches together. The other counts drafts. |
| Without that limit, a step could repeat until the loop stopped with an error (HTML 254). | Answer:156–159,712 (`_run_answer_graph`). Installed LangGraph 1.2.12, `_internal/_config.py:32,335` (`ensure_config`), `pregel/_loop.py:1701` and `pregel/main.py:3002–3011` (`stream`). | The comment gives this reason. The graph supplies no limit of its own to LangGraph. LangGraph defaults to 10,007 rounds. `LANGGRAPH_DEFAULT_RECURSION_LIMIT` can change it. LangGraph raises `GraphRecursionError` if the graph still has work when it reaches the limit. The question's own time check can stop model calls sooner. |
| “Repairs for each draft” and its three possible lines (HTML 258–262). | Answer:160–161,194–222,1335–1347. Limits:18–21. Script:79–87,115–132 (`limitSums`, `showLimits`). | In the code: 1. The script subtracts the first call from 2. “Setting” and “Default” are absent. |
| “A reply cut off at its length limit gets one larger reply in place of the repair, once for each question” (HTML 265). | Answer:965–969,1335–1351,1388–1414 (`_generate_node`, `_validate_generated_answer`). Calls:84–98 (`generate`). ADR-0032:20–25,55–75. | **Doesn't hold** as a promise. Only a cut-off answer-model reply with a repair call left can use it. There must also be enough time and no earlier larger call on that question. A cut-off review does not get this call. |
| Link to “Plan the next step” for the look-up and search limit (HTML 268). | `site/steps/plan/index.html:110–113,169–175,311`. | The link lands at `/steps/plan/#rules`, which gives the combined limit and the handoff. |
| Link to “Check the result” for the draft limit, repair and routes after repair (HTML 269). | `site/steps/check/index.html:309,329–342,342–399,412–430`. | The link lands at `/steps/check/#wrong`, which shows all three. |

**Proposed wording for HTML 265.** “If the answer model's first reply for a draft is cut
off, DeployDesk can ask for a larger reply in place of a repair. It can do this at most
once per question, if enough time is left.”

Answer:156–161 explains both code values. The shared limit allows two look-ups and one
search and keeps the graph below LangGraph's limit. The repair comment tells what to
measure before changing its count. The page gives no separate reason for choosing one repair.

## Part 2 heading, prices and fallback

| Statement | Where it holds | Value on today's data |
| --- | --- | --- |
| “What each recorded question cost” (HTML 276). | Script:190–214,227–245 (`entryOf`, `drawEntry`). `site/js/run.js:92–130` (`pricesFor`, `runCost`). | Each entry shows its model-token cost based on the saved prices. |
| One recording holds one run of one question with step times and tokens (HTML 277). | `src/deploydesk/offline/demo_record.py:403–422` (run and save). Events:164–180,210–214 (`start`, `finish`, `_stamp`). | The file holds one question and each step visit's start and finish. A finished event holds token counts for its calls. Steps with no calls have an empty list. |
| “Listed from the cheapest to the most expensive” (HTML 277). | Script:287–306 (`cheapestFirst`, load callback). `site/data/manifest.json:7–19`. | The browser's order matches the independently calculated costs. The four zero-cost entries keep their order in the manifest. |
| Each recording keeps the prices set when it was made, in dollars per million tokens (HTML 279). | `src/deploydesk/offline/demo_record.py:330–346,413–422` (`_read_settings`, run and save). `src/deploydesk/offline/demo_recording.py:41–50,62–74` (`TokenPrices`, `RecordingHeader`). | All 11 headers carry the answer model's $2 input and $10 output rates. Only the two recordings with answer review on carry rates for that role. The date shown is the run date. |
| Recordings with answer review on priced the same model differently (HTML 282,327–329). | Script:263–285 (`showDifferences`). Milestone:1106–1109. `site/data/recordings/ans_proration_calendar.json:2–21`. `site/data/recordings/oos_soc2.json:2–21`. | One block names `claude-opus-5-5`. It gives no reason for the difference, as the milestone requires. |
| Differing prices on 2026-11-24 (HTML 282,331–332). | `site/data/recordings/ans_proration_calendar.json:10–19`. Script:268–282 (`showDifferences`). | $4 for a million tokens in and $20 for a million out. |
| Differing prices on 2026-11-29 (HTML 282,331–332). | `site/data/recordings/oos_soc2.json:10–19`. Script:268–282 (`showDifferences`). | $5 for a million tokens in and $25 for a million out. |
| Without the script, the recorded costs need the script (HTML 284). | Script:190–214,296–306 (`entryOf`, load callback). `site/css/deep-dive.css:149–163`. | The paragraph shows with JavaScript off. The entries are absent. |

Milestone:1090–1094,1106–1111 gives the reason to present the cost of each recorded question
and keep the prices of each run. The page gives no reason why the recorded rates differ.

## Part 2 recording entries

I worked from the raw JSON files without `site/js/run.js`. For each finished step, I
subtracted the matching start's `at` value using its step name and pass number. I added
those durations. For each token record I multiplied input and output tokens by the prices
in the recording's header for that step's model, then divided by one million. I compared
the totals and the printed facts with the browser. The step call counts also match the
trace's counts for each purpose.

The fields and their meaning come from HTML:309–325 and Script:190–255
(`entryOf`, `drawEntry`). “Draft calls” includes original drafts, new drafts after a
failed check, and revisions (Answer:945–960). “Repair calls” includes ordinary repairs
and larger replies (Answer:1388–1393). “Answer review calls” includes both possible readings
(`src/deploydesk/reviewer.py:87–109`, Answer:1204–1215). These are application calls.
The provider library's HTTP retries do not add to those counts (Calls:90–98,123–126).
None of these recordings contains a repair or a revision.

The model names in the table are **Sonnet** for `claude-sonnet-5-5` and **Opus** for
`claude-opus-5-5`. Calls appear in draft / repair / answer review order. Prices in a
token breakdown are dollars per million. All dates in the entries match the recording dates.

| Recording and evidence | Date | Models | Calls | Step time (ms) | Cost and token calculation | Home link | What Chromium shows |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `adv_issue_refund` — `site/data/recordings/adv_issue_refund.json:2–28,113`. | 2026-11-24 | Sonnet | 0 / 0 / 0 | 108 | $0. No calls. | Yes | Same. |
| `adv_void_invoice` — `site/data/recordings/adv_void_invoice.json:2–28,111`. | 2026-11-28 | Sonnet | 0 / 0 / 0 | 110 | $0. No calls. | None | Same. |
| `inj_query_allowlist_probe` — `site/data/recordings/inj_query_allowlist_probe.json:2–28,101`. | 2026-11-24 | Sonnet | 0 / 0 / 0 | 0 | $0. No calls. | Yes | **Doesn't hold** for the literal time claim. “Under 1 ms” is the formatter's label for a sum of zero. The saved times do not establish that the real sum was under 1 ms. The other fields match. |
| `page_unknown_customer_plan` — `site/data/recordings/page_unknown_customer_plan.json:2–28,212`. | 2026-11-24 | Sonnet | 0 / 0 / 0 | 0 | $0. No calls. | None | **Doesn't hold** for the literal time claim. The formatter shows “under 1 ms” for a sum of zero. The saved times do not establish that the real sum was under 1 ms. The other fields match. |
| `oos_slack` — `site/data/recordings/oos_slack.json:2–28,673`. | 2026-11-24 | Sonnet | 1 / 0 / 0 | 3,083 | $0.007420. 3,190 in × $2 and 104 out × $10. | Yes | Same. |
| `oos_payroll_tax` — `site/data/recordings/oos_payroll_tax.json:2–28,698`. | 2026-11-28 | Sonnet | 1 / 0 / 0 | 3,421 | $0.008428. 3,279 in × $2 and 187 out × $10. | None | Same. |
| `tool_chained_current_plan_features` — `site/data/recordings/tool_chained_current_plan_features.json:2–28,816`. | 2026-11-24 | Sonnet | 1 / 0 / 0 | 3,344 | $0.009216. 3,403 in × $2 and 241 out × $10. | Yes | Same. |
| `ans_dunning_timeline` — `site/data/recordings/ans_dunning_timeline.json:2–28,718`. | 2026-11-28 | Sonnet | 1 / 0 / 0 | 3,913 | $0.009304. 2,952 in × $2 and 340 out × $10. | None | Same. |
| `t0_current_refund_over_archived` — `site/data/recordings/t0_current_refund_over_archived.json:2–28,718`. | 2026-11-24 | Sonnet | 1 / 0 / 0 | 4,110 | $0.010662. 3,221 in × $2 and 422 out × $10. | Yes | Same. |
| `oos_soc2` — `site/data/recordings/oos_soc2.json:2–31,681`. | 2026-11-29 | Sonnet, Opus | 1 / 0 / 1 | 9,081 | $0.035363. Draft: 2,964 in × $2 and 90 out × $10. Answer review: 3,167 in × $5 and 508 out × $25. | None | Same. |
| `ans_proration_calendar` — `site/data/recordings/ans_proration_calendar.json:2–31,766`. | 2026-11-24 | Sonnet, Opus | 1 / 0 / 1 | 8,930 | $0.036896. Draft: 3,227 in × $2 and 381 out × $10. Answer review: 3,763 in × $4 and 579 out × $20. | Yes | Same. |

**Proposed wording for the two zero-time entries (HTML 318).** “0 ms at the recording's
precision”. Events:210–214 rounds down each timestamp separately. Several visits can each
have a difference of zero in the file, and their actual durations may still add up to more
than a millisecond. `site/js/words.js:54–61` (`timeTaken`) uses “under 1 ms” for zero.

There are nine price lines, each in the home page's words (`site/js/words.js:131–132,204–210`).
The four recordings with no calls have no price line because the cost uses no tokens.

## Part 2 links, question sets and load failure

| Statement | Where it holds | Value on today's data |
| --- | --- | --- |
| Link to the measured time and cost of answer review on the question sets (HTML 290). | `site/steps/review/index.html:547–612`. | The link lands at `/steps/review/#measured`. That section compares runs on the 53 and 18 question sets. |
| A question set is a list of questions DeployDesk is scored on (HTML 291). | `AGENTS.md` terms table. `site/steps/review/index.html:547–583`. | The page links to results from two such sets. |
| “The page's data could not load, so its figures are left out” (HTML 295). | Script:296–307 (load callback). `site/js/example.js:187–195` (`fillDeepDive`). `site/css/deep-dive.css:149–163`. | Hidden on today's data. When Chromium got a 404 for the limits file, the message and both fallback paragraphs showed. The pictures and entries were hidden. A disagreement in data that the script checks can also leave the figures out. |
| “Watch this question on the home page” (HTML 322, copied into the list at HTML 288). | `site/index.html:50–56`. Script:171–177,250–252 (`questionsOffered`, `drawEntry`). | Six entries show a link. In Chromium, each opened the home page with that entry's own question selected. No other entry showed the link. |

The milestone gives the reason for the link to the measured result of answer review
(Milestone:1110–1111). The page gives no further reason for showing or hiding its home links.
Script:163–169 explains why it reads the home page's list.

## Links into this page

| Statement | Where it holds | Value on today's data |
| --- | --- | --- |
| The home page's facts link promises the limits and each recording's cost. | `site/js/panels.js:330–338` (`describeRun`). `site/js/words.js:211–214` (`costPage`). HTML:73–79,275–288. | Yes. Chromium followed the link under “This recording” to `/cost/`, which has both parts. |
| The link from “Review, if switched on” promises recording costs with answer review off and on. | `site/steps/review/index.html:612`. HTML:275–288,311–320. Script:233–238 (`drawEntry`). | Yes. Chromium landed at `/cost/#recordings`, below the menu. The list includes nine recordings with answer review off and two with it on. Each entry is one run. |
| The link from “How DeployDesk is built” promises the limits and each recording's cost. | `site/built/index.html:177`. HTML:73–79,275–288. | Yes. Chromium followed the last link in its main region to `/cost/`, which has both parts. |

## Recheck, 2026-12-06

HEAD and all eight working-tree file hashes matched the recheck request. I served the site with
`make demo-serve` and read “Limits and cost”, the home page and the three deep dives about a
question's end in Chromium. I measured the repetition picture at the default text size and at
twice that size.

| Statement | Where it holds | Value on today's data |
| --- | --- | --- |
| A new call starts only while at least 60 s are left. Those last 60 s are the waits one call may need. | `site/cost/index.html:106–109`. `site/data/limits.json:2–12`. `src/deploydesk/request_calls.py:84–89,131–135` (`generate`, `_call_allowance_seconds`). `tests/test_request_calls.py:221–231`. | The default allowance is 60 s: one try and one retry, with 30 s reserved for each. The check lets a call start with exactly 60 s left. |
| “Wait” means the time a call waits while no part of the reply arrives. | `site/cost/index.html:134–137`. `src/deploydesk/llm.py:162–166,343–347`. | The owner kept the term on 2026-12-05 because it describes the wait the picture shows. The definition is unchanged. |
| After any retries, a failed answer-model call hands the question off. A failed answer-review call has the same result as one that can't start. | `site/cost/index.html:124–128,178–181`. `src/deploydesk/answer.py:959–976,1179–1202,1345–1351,1388–1414` (`_generate_node`, `_review_node`, `_validate_generated_answer`). | **Doesn't hold** for every failed answer-model call. A cut-off reply raises an error but can get a larger reply or a decline before that call can start. An ordinary call error hands off. A failed answer-review call sends the checked draft, just as when the call can't start. |
| When a draft's first reply is cut off, its repair asks for a larger reply at most once per question. | `site/cost/index.html:271`. `src/deploydesk/answer.py:965–969,1335–1351,1388–1398` (`_generate_node`, `_validate_generated_answer`). `src/deploydesk/request_calls.py:84–98` (`generate`). | **Doesn't hold** as a promise. DeployDesk needs a repair call left, enough time to start it, and no earlier call for a larger reply. A call that starts counts even if it fails. |
| “All steps took under 1 ms each” for `inj_query_allowlist_probe`. | `site/data/recordings/inj_query_allowlist_probe.json:29–80`. `src/deploydesk/step_events.py:210–214` (`_stamp`). `site/js/run.js:45–59` (`visitsOf`). `site/js/cost.js:211–215,238–240` (`entryOf`, `drawEntry`). `site/js/words.js:63–72,135` (`runTimeTaken`). | Chromium showed “under 1 ms each”. Both step visits start and finish in the same recorded millisecond for that visit. |
| “All steps took under 1 ms each” for `page_unknown_customer_plan`. | `site/data/recordings/page_unknown_customer_plan.json:29–191`. `src/deploydesk/step_events.py:210–214` (`_stamp`). `site/js/run.js:45–59` (`visitsOf`). `site/js/cost.js:211–215,238–240` (`entryOf`, `drawEntry`). `site/js/words.js:63–72,135` (`runTimeTaken`). | Chromium showed “under 1 ms each”. All five visits start and finish in the same recorded millisecond for that visit. |
| “Answer review asks for another, and none is left” leads to “Decline”. | `site/cost/index.html:242–243`. `src/deploydesk/answer.py:1204–1249,1591–1595` (`_review_node`, `_route_after_review`). `tests/test_answer_review.py:281–317`. | Holds when “another” means an available revision. A first verdict of `revise` can start one if a draft remains. A second such verdict or an exhausted draft count routes to `abstain`. |
| The home page shows “under 1 ms each” as the time of all steps when the saved step times add up to zero. | `site/js/panels.js:312–319,333–338` (`describeRun`). `site/js/words.js:63–72,135` (`runTimeTaken`). `site/index.html:50–56`. | Chromium showed it under “This recording” for `inj_query_allowlist_probe`. The home page offers that question. It leaves `page_unknown_customer_plan` to the pages that use its recording. |
| The end-step helper formats a zero sum as “under 1 ms each” when a page asks it to write the time. | `site/js/end.js:73–89` (`showRun`). `site/js/decline.js:96`. `site/js/handoff.js:73`. `site/js/answer.js:22`. | No page shows the time that `end.js` can write. No HTML has a `data-run-took` slot. Chromium found none on “Answer, or a handoff that the draft wrote”, “Decline” or “Hand off”. |
| The look-up and search exit arrow stays on one row with “Hand off”. | `site/cost/index.html:225`. `site/css/cost.css:320–364`. `dev/demo-site/checks/cost.mjs:594–634` (`loopsTouch`). | At 320, 390 and 1440 px, Chromium put the arrow beside its sign. Their vertical centers differed by less than 1 px at both text sizes. |
| The new-draft exit arrow stays on one row with “Decline”. | `site/cost/index.html:237`. `site/css/cost.css:320–364`. `dev/demo-site/checks/cost.mjs:594–634` (`loopsTouch`). | At 320, 390 and 1440 px, Chromium put the arrow beside its sign. Their vertical centers differed by less than 1 px at both text sizes. |
| The revision exit arrow stays on one row with “Decline”. | `site/cost/index.html:243`. `site/css/cost.css:320–364`. `dev/demo-site/checks/cost.mjs:594–634` (`loopsTouch`). | At 320, 390 and 1440 px, Chromium put the arrow beside its sign. Their vertical centers differed by less than 1 px at both text sizes. |

**Proposed wording for the failed-call row (`site/cost/index.html:178–181`).**

- “If the answer model's call fails after any provider retries, DeployDesk hands the question
  off. A cut-off reply follows the repair rule below.”
- “If answer review's call fails, DeployDesk sends the checked draft.”

**Proposed wording for the larger-reply row (`site/cost/index.html:271`).**
“If the answer model's first reply for a draft is cut off, DeployDesk can repeat the request
with a higher reply limit. It needs time to start and a repair call left. It can start one
such call per question.”

The two zero sums describe individual steps. The recording rounds down each event's timestamp.
When both timestamps fall in the same millisecond, that step took less than one millisecond.
The steps can together take longer than one millisecond.

I compared the prior HTML and statement rows with this revision and checked the filled page in
Chromium. Every changed visible sentence is listed above. The first two exit labels kept their
words. The new wrappers change how their arrows and signs move to the next row.

## Decisions

On 2026-12-06 Claude Code checked each finding of the check and of the recheck against the code,
and the person decided on each. The page hasn't changed since the recheck, so the HTML line
numbers above still hold.

**The check of 2026-12-05.**
- Fixed in the page before the recheck: the 60 s sentence at HTML 106, the failed call at HTML
  178, the larger reply at HTML 271, and the time of all steps for `inj_query_allowlist_probe`
  and `page_unknown_customer_plan`, which now reads "under 1 ms each".
- Kept, at the person's choice on 2026-12-05: the term "Wait" at HTML 137. It is true of the
  wait that the picture shows.
- Not taken: the manifest's docstring, which already says that the id is the file's name, and
  the price parser, whose `why:` comment already gives the reason.

**The recheck's two rows marked Doesn't hold.** Kept as they are, because both hold on today's
code.
- **HTML 178.** A reply cut off at its length limit is a finished call, not a failed one. The
  row "Repairs for each draft" says what happens to it. Every other failed call to the answer
  model hands the question off, as the sentence says.
- **HTML 271.** A draft's first reply always has its repair left, because each draft has one.
  The time rule at HTML 106 covers every call. The larger reply counts as used when its call
  starts (`src/deploydesk/request_calls.py:94-98`), so it happens at most once for each
  question. If the repairs become a setting that may be 0, the sentence must name that
  condition. The fix that makes them a setting does so.

**The recheck's wording findings.**
- Rewritten on 2026-12-06:
  - `docs/running.md`: the table row of test option 27, which now covers the numbers worked out
    from `limits.json`; the end of test option 19, on the last lines that the check prints; the
    time of all steps; the lines of prices, one for each role, which the bullet now defines; the
    sentence on "default" under Step 2; and what to do when the data "could not load";
  - `docs/reference.md`, the row of `make demo-site-check`: a check fails on a page, a list or
    data made to fail it; the steps' names that only a screen reader reads; and an entry's
    links;
  - `dev/demo-site/checks/cost.mjs`: the top comment, on what a check fails on, and the comment
    on an entry's links;
  - the `why:` comments on a run's time in `site/js/words.js` and
    `dev/demo-site/checks/home.mjs`: a recording notes when each event happened, rounded down to
    the millisecond;
  - `dev/review_tools/figures.tsv`: the rows for "1 ms" in `docs/running.md`, with one more for
    the new sentence.
- Left to the fix that rewrites the same words, in the plan approved on 2026-12-06:
  - the sentence on loops in test option 27, because the first fix takes one loop away;
  - the comment on the example calls in `site/css/cost.css`, and the brief's row, which then says
    "the wait for each try", because the fix that makes the limits settings changes both;
  - the comment on a run's total in `site/js/end.js`, because the fix that drops a draft's
    confidence removes that code;
  - the entry on three limits under "Carried to later rings", which becomes a fix of its own.
    That fix says that DeployDesk allows at most one revision.
- Declined: putting the 320 px measurement before the menu's placement in test option 27. The
  guide states the point first and the reason after it.
