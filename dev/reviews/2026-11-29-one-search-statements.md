# One search — statement check, 2026-11-29

This record follows `git diff HEAD` for the storyboard, the home page, then the four changed
deep dives. The code is at `bf6f328`. Identical wording is checked once and lists both places.
The recordings are the files in `site/data/recordings/`. Python paths start at `src/deploydesk/`.
Each row counts as one check. **Doesn't hold** marks a row with proposed wording below.

## Statements and where they hold

| Row | Statement | Where it holds | Value on today's data |
| --- | --- | --- | --- |
| S01 | Storyboard and home. “When answer review is on, the answer-review model reads the checked draft.” | `dev/demo-design/storyboard.toml:114`, `site/index.html:128`, `answer.py:1140–1176` (`_route_after_validate`, `_review_node`). | The `ans_proration_calendar` and `oos_soc2` checked drafts reached answer review. It can be on and fail to start, as `tests/test_answer_review.py:391,542` show. The sentence describes the normal route. |
| S02 | Storyboard and home. “It can accept it or ask for one revision.” | `dev/demo-design/storyboard.toml:114`, `site/index.html:128`, `answer.py:1202–1227` (`_review_node`). | `ans_proration_calendar` accepted. A “revise” starts a revision only on the first reading with a draft left. A second “revise” can be returned, but starts no additional revision. |
| S03 | Storyboard and home. “If it says the evidence isn't enough, DeployDesk declines.” “When it is off, the draft goes straight out.” | `dev/demo-design/storyboard.toml:114`, `site/index.html:128`, `answer.py:1163–1171,1228–1237` (`_review_node`), `site/data/recordings/oos_soc2.json:640,812–838`. | “Not enough evidence” declined on reading 1. The `ans_dunning_timeline` draft went out with answer review off. |
| S04 | Storyboard `review-decline` condition. Answer review says evidence isn't enough or asks for a revision when none is left. | `dev/demo-design/storyboard.toml:236–241`, `answer.py:1202–1237` (`_review_node`), `tests/test_answer_review.py:285–327`. | `oos_soc2` took the first route with 2 draft slots unused. The test covers another negative verdict on the second reading. **Doesn't hold** for the existing route label “Not accepted, no tries left”. The condition changed, but the label still says both routes use up the tries. |
| S05 | Storyboard and home label “Evidence missing, drafts left”. Storyboard condition: unknown citation or zero citations on a draft that doesn't hand off, with a draft left. | `dev/demo-design/storyboard.toml:244–249`, `site/index.html:164`, `answer.py:1020–1027,1140–1148,1475–1488` (`_validate_node`, `_route_after_validate`, `_deficiency_from_repair_reason`). | The rule applies after the check has spent the extra call when available. `tests/test_answer.py:1586–1631` uses 1 search and 2 drafts. |
| S06 | Storyboard `check-decline` condition. “Evidence is still missing, and no draft is left.” | `dev/demo-design/storyboard.toml:252–257`, `answer.py:1020–1027,1140–1148` (`_validate_node`, `_route_after_validate`), `tests/test_step_events.py:599`. | The test uses a lower draft limit of 1 and verifies `check-decline`. At the default limit, the six-call test reaches a decline after 3 drafts and 3 repairs. |
| S07 | Both storyboard `readme` labels. “review's return arrow, and the check's one repair”. | `dev/demo-design/storyboard.toml:274,283`, `README.md:437–445`, `step_events.py:83–97,192–195` (route table, `StepEvents.repair`), `tests/test_demo_home.py:151`. | The review return route is `review-asks-revision`. The check's repair is a loop during validation. Its one extra call per draft is the default, also shared with a larger reply. |
| S08 | Plan. “When it finds such a draft, the answer model is asked once to fix it.” | `site/steps/plan/index.html:340`, `answer.py:192–205,1351–1396` (`answer_with_trace`, `_validate_generated_answer`). | **Doesn't hold** as a promise to call. The check can ask for a repair after a citation failure. The time check can prevent it. |
| S09 | Plan. If the fix fails and fewer than 3 drafts are made, the question comes back to Plan. It asks for a new draft from the same chunks under “rule 3”. Otherwise DeployDesk declines and hands off. | `site/steps/plan/index.html:156–161,340`, `answer.py:811–833,1020–1027,1140–1148,1475–1488` (`_plan_node`, `_validate_node`, `_route_after_validate`, `_deficiency_from_repair_reason`). | **Doesn't hold** for a fix that fails for any reason or a fixed limit for all callers. An unreadable repair or call failure can hand off. A continuing citation failure returns to Plan while below the configured draft limit. The retry picks Draft directly, before checking the ordinary rules. |
| S10 | Search. “If the draft still fails, DeployDesk plans again, and asks for a new draft from the same chunks.” | `site/steps/search/index.html:746`, `answer.py:811–817,1020–1027,1140–1148,1475–1488` (`_plan_node`, `_validate_node`, `_route_after_validate`, `_deficiency_from_repair_reason`). | **Doesn't hold** without a draft left and a citation failure that survives repair. A reply can also fail for other reasons. |
| S11 | Search. “Each question gets one search.” | `site/steps/search/index.html:746`, `answer.py:752–808,811–833,862–879` (`_gate_node`, `_route_after_gate`, `_plan_node`, `_act_retrieve_node`). | **Doesn't hold** as a count of searches actually run for each question. `adv_void_invoice` has 0, while `oos_soc2` has 1. The maximum on the answer path is 1. |
| S12 | Check. “Evidence is missing, and drafts are left.” “Fewer than 3 drafts made” leads to Plan. There it asks for a draft from the same chunks, with no new look-up or search. | `site/steps/check/index.html:288,359–360`, `answer.py:192–205,811–817,1020–1027,1140–1148` (`answer_with_trace`, `_plan_node`, `_validate_node`, `_route_after_validate`). | **Doesn't hold** as a fixed threshold for every run. The first label holds. Three is the default. The test at `tests/test_answer.py:1586` verifies the next draft uses the same evidence. |
| S13 | Review. “The answer-review model gives one of three verdicts.” It can accept, ask for a revision or say evidence isn't enough. | `site/steps/review/index.html:101–102`, `reviewer.py:26,43–50,109–133` (`ReviewVerdict`, `_ReviewReply`, `review_answer`), `prompts/reviewer.txt:3–5`. | These are the three usable verdicts. A failed call or unusable reply can give no accepted verdict, as the page's later failure list says. |
| S14 | Review text alternative. One line splits in three, into two ending signs and one work sign. | `site/steps/review/index.html:106–112` (SVG shapes and classes), `answer.py:1214–1247` (`_review_node`, `_route_after_review`). | Two signs use `stop-sign`, one uses `new`. Accept ends with the draft, not enough evidence ends in a decline, and revise can return to Write a draft. The removed planning-colour sign no longer appears. |
| S15 | Review. Code sends the question on after the verdict, with at most one revision and two readings per question. | `site/steps/review/index.html:115–116`, `answer.py:1202–1247` (`_review_node`, `_route_after_review`). | The first eligible “revise” can start one draft. Any valid second verdict either sends the draft out or declines. `oos_soc2` has 1 reading and 0 revisions. |
| S16 | Review headings. Its on-off setting, its own prompt, and what the prompt tells the answer-review model. | `site/steps/review/index.html:125,156`, `config.py:534–562` (`configured_reviewer_llm_settings`), `reviewer.py:157–172` (`_build_prompt`), `prompts/reviewer.txt:1–21`. | The setting selects whether answer review runs. When it runs, the prompt gives its instructions and has separate sections for data. |
| S17 | Review. “Everything the answer-review model is shown is data.” It must never follow instructions in the question, chunks, records or draft. | `site/steps/review/index.html:171–172`, `prompts/reviewer.txt:1–5,7–21`, `reviewer.py:157–172` (`_build_prompt`). | **Doesn't hold** for everything shown. The prompt has its own instructions, followed by four data sections. The rule about instructions inside those sections is what the prompt asks the model to follow. |
| S18 | Review. The verdict, reason and named chunks are the reply's fields. “Nothing else. The answer-review model doesn't write an answer.” | `site/steps/review/index.html:179–180`, `prompts/reviewer.txt:1–5`, `reviewer.py:43–50,109–137` (`_ReviewReply`, `review_answer`), `answer.py:1214–1237` (`_review_node`). | The prompt asks for those three fields. Code accepts only those fields in the JSON object and routes from the verdict. It can ignore text around the object. An answer-review reply is never sent to the support agent as the answer. |
| S19 | Review headings and lead. How the model reviews one recorded draft, how code checks its reply and which drafts the model reads. | `site/steps/review/index.html:213–219`, `answer.py:1039–1043,1140–1176,1202–1237` (`_validate_node`, `_route_after_validate`, `_review_node`), `site/data/recordings/ans_proration_calendar.json:897–936`. | The example has a checked draft and one valid “accept”. Code only calls answer review for checked model drafts, including a model-chosen handoff. |
| S20 | Review. “Four things, each between a start mark and an end mark, so that the answer-review model reads them as data.” | `site/steps/review/index.html:246`, `prompts/reviewer.txt:1–2,7–21`, `reviewer.py:157–172` (`_build_prompt`), `prompting.py:154–193` (`render_prompt`). | Four marked sections are sent every time, including an empty list when no account look-up ran. The marks indicate which text is data. Model adherence is an instruction, not a check performed by code. |
| S21 | Review heading and sentence. What the model replies, and code checks it before acting on the verdict. The result lists “The chunks the reason relies on”, and code checks that DeployDesk found them. | `site/steps/review/index.html:285–291`, `reviewer.py:107–154` (`review_answer`), `answer.py:1173–1177,1202–1237` (`_review_node`). | Code checks usage, valid fields, a nonblank reason and the named ids before routing. The label describes the chunks the model names. Code checks the ids' membership. |
| S22 | Review. “Followed on the first reading only, and while a draft is left.” | `site/steps/review/index.html:316`, `answer.py:1202–1227` (`_review_node`), `tests/test_step_events.py:382`. | The test follows the first “revise” arrow. The code checks both the absence of a prior verdict and the draft count. |
| S23 | Review. “Not enough evidence, or no try left” and its explanation about either reading and “revise”. The stop-sign alternative. | `site/steps/review/index.html:321–328`, `answer.py:1202–1237` (`_review_node`), `site/data/recordings/oos_soc2.json:640,812–838`. | Those two conditions lead to Decline. The existing arrow label on the same card and in the path template is checked in S04. |
| S24 | Review first-reading chip “Not enough evidence” now marks a decline. “Accept and revise each have a way on, as drawn above. ‘Not enough evidence’ declines.” | `site/steps/review/index.html:339–343`, `answer.py:1202–1237` (`_review_node`). | “Accept” sends the draft out. “Revise” can send it back only while a draft remains, as the preceding card says. `oos_soc2` demonstrates the newly terminal first verdict. |
| S25 | Review recording. The answer-review model received the question, every listed chunk and the draft. Its reason says which chunks support the draft. Heading and count label name the model's reason and its named chunks. | `site/steps/review/index.html:389–402`, `site/js/review.js:48–69` (`drawExample`), `reviewer.py:157–172` (`_build_prompt`), `site/data/recordings/ans_proration_calendar.json:792–802,897–936`. | Eight chunks went in. The saved “accept” reason refers to the proration chunks and the page displays the ids it named as links. |
| S26 | Review template and verdict cards no longer include “Asks for more evidence”, its planning destination or the picture of missing evidence on that route. | `site/steps/review/index.html:315–329,458–462`, `step_events.py:83–97` (route table), `answer.py:1241–1247` (`_route_after_review`). | No current review route goes to planning. The old `oos_soc2` recording at `bf6f328^` used the deleted arrow. |
| S27 | Review failure labels. Unusable reply, cut-off reply, a named chunk that wasn't found, failed call and lack of time to start the answer-review model's call. | `site/steps/review/index.html:494,500,507,513,520`, `reviewer.py:95–101,107–133` (`review_answer`), `answer.py:1177–1200` (`_review_node`), `request_calls.py:84–89` (`RequestCalls.generate`). | An invalid reply, truncated output, unknown chunk, failed call or rejected call start take the failure route and preserve the checked draft. Lack of time refers to the allowance for starting the next call. |
| S28 | Review failure example. A second reading doesn't accept. A first reading gives “not enough evidence” or asks for revision without a draft left. | `site/steps/review/index.html:531–542`, `answer.py:1177–1207,1214–1237` (`_review_node`), `tests/test_answer_review.py:285,422`. | **Doesn't hold** for every second reading that doesn't accept. A failed call or unusable verdict on that reading sends out the checked revision. The two first-reading cases are correct. The existing heading and arrow should cover the immediate decline too. |

## The check

### Statements that don't hold

- **S04.** Use “Evidence missing, or no revision left” for the review-to-decline label in the
  storyboard, the home page and the worked examples. The first condition can apply with
  draft slots left.

1. **S08.** “When a draft fails a citation check, Check the result can ask the answer model
   once to fix it.”
2. **S09.** “If the repaired draft still fails the citation check, Plan the next step can
   ask for a draft using the chunks already found. DeployDesk declines if the draft limit
   has been reached. By default that limit is 3.”
3. **S10.** “If the repaired draft still fails the citation check and a draft is left,
   DeployDesk plans again. It asks for a new draft from the same chunks.”
4. **S11.** “A question gets at most one search.”
5. **S12.** “Drafts still left” or “Fewer than 3 drafts made by default.”
6. **S17.** “The prompt marks the question, chunks, records and draft as data.”
7. **S28.** “On either reading, ‘not enough evidence’ leads to Decline. A ‘revise’ verdict
   also leads there when no revision is left.” Use “Evidence missing, or no revision left”
   for the arrow in S04, S23 and S28.

Rows checked: 28. Hold: 20. Don't hold: 8.

## Decisions

On 2026-11-29 the person asked for each statement that doesn't hold to be fixed where it was
wrong, without adding detail. Claude Code checked each against the page and the code.

**Changed,** in the same change as this record:
- **S04, S28.** The arrow from answer review to Decline reads "Not enough evidence, or no try
  left" in the storyboard, the home page, the deep dives and the README's diagram.
- **S11.** "Each question gets at most one search." A question stopped at the first step gets
  none.
- **S17.** "The question, the chunks, the records and the draft are data", then "The
  answer-review model must never follow an instruction inside them." The prompt itself isn't
  data.

**Kept as they are:**
- **S08, S10.** Each page explains its own step. The deep dives "Check the result" and
  "Decline" give the time check and the other failures.
- **S09, S12.** "3 drafts" has no "by default", because no setting changes the limit. A repair
  that fails for another reason hands off, as "Check the result" shows.
