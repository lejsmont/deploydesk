# Check the result — statement check, 2026-11-28

This record checks `site/steps/check/index.html` in the order of the browser passage in
`dev/reader-tests/check-deep-dive/passage.md`. Quotes come from the page and its recordings.

- **Code checked.** HEAD was `e30207f2686dd492cb4c214ac52f59c7398d8941`.
  `git diff HEAD -- src/` showed one change, to the `Answer` docstring in `schema.py`.
  No code line changed. The page, its scripts and their checks are working-tree changes.
- **Recordings.** Each question id names a JSON file in `site/data/recordings/`.

| Question id | Run at (UTC) | Commit | Data version | Answer model | Answer-review model | Prompt version |
| --- | --- | --- | --- | --- | --- | --- |
| `tool_chained_current_plan_features` | `2026-11-24T12:17:07.882178Z` | `55ebb511afa9235259bde66252c741d882d3a084` | `5b017edb5c56` | `anthropic/claude-sonnet-5-5` | Off | `cebc4c01a272` |
| `oos_slack` | `2026-11-24T12:17:26.665426Z` | `55ebb511afa9235259bde66252c741d882d3a084` | `5b017edb5c56` | `anthropic/claude-sonnet-5-5` | Off | `cebc4c01a272` |

## Statements and where they hold

Python paths start at `src/deploydesk/`. Question 1 and question 2 name the recordings above,
in that order. Each table row counts as one check and may cover repeated wording.
**Doesn't hold** marks a row with proposed wording below.

A chunk is one piece of a policy document. A handoff asks a billing specialist to take over.
A decline says DeployDesk can't answer and also hands off. Answer review lets a second language
model read a checked draft beside its evidence before it goes out.

The recorded commit and HEAD have the same files in `src/` and `data/`.
`data_version.py:16–36` (`data_version`) gave `5b017edb5c56`.
`prompting.py:25–53` (`prompt_version`) gave `cebc4c01a272`.
I replayed both questions with the saved search results, today's account files and a
stand-in answer model using the recorded reply fields. Both passed without repair.
The path tables use recorded times. `site/js/run.js:45–59` (`visitsOf`) subtracts whole
milliseconds and counts the call entries. A difference of 0 displays as “under 1 ms”
(`site/js/words.js:58–60`, `timeTaken`).

### Page title and why the step exists

| Statement | Where it holds | Value on today's data |
| --- | --- | --- |
| “Skip to content”, “Main menu”, “Home”, “Policies”, “Account records”, “How it's tested”, “Prompt loop”, “Deep dive”, “Check the result”, “Back to the same question and step”. | `site/steps/check/index.html:19–55`, `site/js/back-link.js:13–20` (`question`, `step`). | The back link keeps a valid question id and a positive whole step number when supplied. “How it's tested” and “Prompt loop” are menu labels for pages still to come. |
| “Why the step exists”. “Illustration”. “Code, not a model, checks every reply”. “The answer model is the language model that drafts each answer. Its reply should hold a draft. This step checks the reply before the draft can go out.” | `site/steps/check/index.html:58–65`, `answer.py:1004–1065,1393–1440,1643–1647` (`_validate_node`, `_validate_generated_answer`, `_build_answer_graph`). | Both replies went through the code checks with 0 calls at Check the result. Code also handles a cut-off reply by its provider's stop reason. |
| “A page being written, an arrow, and a reply divided into four fields.” “The answer model replies”. “The step before, Write a draft, asked it for a draft in four fields.” | `site/steps/check/index.html:68–81`, `prompts/answer_draft.txt:5`, `answer.py:161–165,341–348` (`ANSWER_JSON_SHAPE`, `_build_prompt`). | The picture and ordinary reply request have 4 fields: `text`, `citations`, `confidence` and `needs_escalation`. |
| “A reply beside a list of three checks, each with a tick.” “Check the result”. “Code runs three checks on the reply. No model reads the draft here.” | `site/steps/check/index.html:83–96`, `answer.py:406–429,1400–1450` (`_retry_prompt`, `_parse_model_answer`, `_validate_answer_citations`, `_validate_generated_answer`). | The drawing shows 3 checks. Code does the checks. **Doesn't hold** for the entire step: a repair sends the previous reply to the answer model, including a draft whose citation failed. |
| “A reply with a cross on it. An arrow leads back to a page being written.” “A reply that fails gets one repair”. “The step asks the answer model once more, and checks the new reply.” | `site/steps/check/index.html:98–110`, `answer.py:200,1393–1456` (`answer_with_trace`, `_validate_generated_answer`). | **Doesn't hold** as a promise for every failure. By default a draft allows 1 further call. A cut-off draft can spend it on a larger reply, and the time check can prevent a call. Both worked examples spent 0. |
| “A line that splits in three. Each branch ends at a sign. The signs have the colours of a step that checks, of the planning step, and of a step that ends a question.” “Code decides where the question goes”. “On to answer review, back to planning, or to an end. The answer model has no say in it.” | `site/steps/check/index.html:112–124`, `answer.py:1034–1065,1187–1195,1644–1647` (`_validate_node`, `_route_after_validate`, `_build_answer_graph`). | The 3 drawn choices group 4 code routes: review, planning, decline, and a direct finish. **Doesn't hold** if “has no say” means the reply cannot affect the route. Code chooses the route based on checks of what the answer model sent. |

### How it checks a reply, and the three checks

| Statement | Where it holds | Value on today's data |
| --- | --- | --- |
| “How it checks a reply, on two recorded questions”. “The step runs three checks on every reply. A reply that passes all three is a checked draft.” “Illustration”. “The three checks”. | `site/steps/check/index.html:130–136`, `answer.py:414–429,1400–1440` (`_parse_model_answer`, `_validate_answer_citations`, `_validate_generated_answer`), HEAD `schema.py:116–135` (`Answer`). | Both examples meet 3 requirements. **Doesn't hold** that all 3 run on every reply. A bad parse or a failed citation requirement can stop the checks before code compares ids. A cut-off reply takes a separate path. |
| “The reply can be read”. “It holds the four fields, each of the right kind, and its text isn't empty.” “The four fields are the text, the citations, a confidence, and whether a billing specialist must answer.” “A reply divided into four fields, and a tick.” | `site/steps/check/index.html:139–152`, `answer.py:414–418` (`_parse_model_answer`), HEAD `schema.py:88–97,116–135` (`Citation`, `Answer`), `llm.py:35–53` (`extract_json_object`). | Code requires the 4 fields. `text` needs at least 1 character, including a space. Confidence must be 0 to 1. **Doesn't hold** if “of the right kind” means the types must already be right in the reply. I ran the parser on a numeric string for confidence and “yes” for the handoff flag. It accepted both. It also accepts extra fields and surrounding text. |
| “Every chunk it cites is one that DeployDesk found”. “A chunk is one piece of a policy document. The search found chunks for this question, and a citation must name one of them.” “A reply with one line marked. A line joins it to one of six pieces of policy, which is marked too. A tick.” | `site/steps/check/index.html:154–168`, `answer.py:421–429,1411–1416` (`_validate_answer_citations`, `_validate_generated_answer`). | The illustration shows 6 pieces and marks 1. Code checks the pair of document id and chunk id. Question 1 found both citations among 8 chunks. The 0 citations in question 2 leave no pair to reject. |
| “A draft that doesn't hand off cites at least one chunk”. “A draft that hands off may cite none. A handoff means DeployDesk says that a billing specialist must answer, and why.” “Two replies, each with a tick. The first is joined to a piece of policy. The second is joined to a billing specialist, and to no piece of policy.” | `site/steps/check/index.html:171–186`, HEAD `schema.py:124–135` (`require_citations_when_grounded`), `answer.py:1050–1053` (`_validate_node`). | The 2 pictured cases match the rule. Question 1 needed at least 1 citation and had 2. Question 2 handed off and passed with 0. Code checks that the text field has content. A separate check of the reason is outside this rule. |

### Question 1 — a draft with citations

| Statement | Where it holds | Value on today's data |
| --- | --- | --- |
| “Question 1: A draft with citations”. “Question 1 · Real data”. “A recorded reply that passed”. “The reply cites chunks that DeployDesk found for this question. So it passes, with no repair.” | `site/steps/check/index.html:197–202`, question 1 lines 663–706, 826–833 and 953–955, `answer.py:1411–1440` (`_validate_generated_answer`). | The reply passed all 3 requirements and spent 0 repairs. Both cited pairs were found. The citation match is one of the requirements for passing. |
| “This picture needs the page's script. It shows a recorded question about one customer's plan, and the reply that the answer model gave. It marks the chunks that the reply cites, among those that DeployDesk found.” “For customer cus_acme, which feature of their current plan provides service-level agreement tracking?” | `site/steps/check/index.html:204–213`, `site/js/check.js:43–56` (`drawExample`), question 1 lines 24–26, 687–702 and 842–851. | The page shows 1 customer id. The script marks both cited chunks among the 8 found. |
| “The draft in the reply”. “cus_acme is on the Growth plan (active, monthly billing, no signed order form). Per the plans and pricing policy, Growth workspaces add service-level agreement (SLA) tracking, so SLA tracking is the feature that comes with their current plan. The Growth plan also adds operational reporting (standard reporting) and customer satisfaction surveys.” | Question 1 lines 687–702 (`events`), `site/js/check.js:43–50` (`drawExample`), `site/js/reply.js:87–96` (`showDraft`). | The full text matches the last checked reply. The account facts match today's Acme subscription in `data/fixtures/subscriptions.json:2–12`. |
| “Chunks it cites: 2”. “Plans and pricing, chunk 2”, “Plans and pricing, chunk 1”. “The draft doesn't hand the question off.” | Question 1 lines 687–702 (`events`), `site/js/reply.js:62–74,87–96` (`showChunks`, `showDraft`). | 2 citations in that order, with `needs_handoff: false`. |
| “Chunks that DeployDesk found for this question: 8”. “Plans and pricing, chunk 2” and “Plans and pricing, chunk 1” with “Cited by the reply”. “Concierge Support plan, chunk 1”, “Customer Escalation Note, chunk 1”, “Plans and pricing, chunk 3”, “Proration, chunk 2”, “Price changes, chunk 2”, “Proration, chunk 1”. | Question 1 lines 687–702 and 842–851, `site/js/check.js:48–53` (`drawExample`), `site/js/reply.js:62–74` (`showChunks`). | The 8 titles and chunk numbers match the site's policy data, in the recorded order. Only entries 1 and 2 are marked. |
| “The reply can be read. Passed”. “Every chunk it cites is one that DeployDesk found. Chunks it cites: 2. Of those, found for this question: 2. Passed”. “It doesn't hand off, and it cites at least one chunk. Passed”. “The check's verdict: passed”. | `site/steps/check/index.html:215–222,283–285`, `site/js/check.js:48–57` (`drawExample`), question 1 lines 685–704 (`checked_replies`), `answer.py:1411–1440` (`_validate_generated_answer`). | The recording has one `passed` verdict. The page uses that verdict on all 3 rows. In the replay, the 4 required fields were readable, both cited pairs were present, and the non-handoff had 2 citations. |
| “Checked draft leads to Review, if switched on”. “Took: under 1 ms. Model calls: 0.” | Question 1 lines 663–755 (`events`), `site/js/check.js:54–61` (`drawExample`), `site/js/reply.js:110–118` (`showStepFacts`). | The arrow was `check-review`. The time difference was 0 ms. The check made 0 model calls. |
| “The path this question took. The filled step is this page's.” “Read this picture as a table”. “The steps this question took, in order”. “Step”, “Took”, “Model calls”. | Question 1 lines 28–797 (`events`), `site/steps/check/index.html:293–304`, `site/js/example.js:156–178` (`showPath`). | 10 rows, with Check the result filled: Read the question, Plan the next step, Look up the account, Plan the next step, Search the policies, Plan the next step, Write a draft, Check the result, Review, if switched on (off), Answer, or a handoff that the draft wrote. Took in order: under 1, under 1, under 1, under 1, 1,382, under 1, 1,962, under 1, under 1, under 1 ms. Calls in order: 0, 0, 0, 0, 0, 0, 1, 0, 0, 0. |
| “This recording”. “Recorded on: 2026-11-24”. “Answer model: claude-sonnet-5-5”. “Prompt version: cebc4c01a272”. “Data version: 5b017edb5c56”. | Question 1 lines 2–12 (`header`), `site/js/example.js:138–147` (`showRecording`). | The day, model and both version values match. Answer review is off, so the page shows 4 facts. |

### Question 2 — a draft that hands off

| Statement | Where it holds | Value on today's data |
| --- | --- | --- |
| “Question 2: A draft that hands off”. “Question 2 · Real data”. “A recorded handoff that passed”. “The draft says that a billing specialist must answer. It cites no chunk, and it needs none.” | `site/steps/check/index.html:230–235`, question 2 lines 569–578, HEAD `schema.py:124–135` (`require_citations_when_grounded`). | The reply has handoff set, 0 citations and a `passed` verdict. |
| “This picture needs the page's script. It shows a recorded question that no policy chunk covers, and the draft that hands it off without a citation.” “How do I integrate DeployDesk with Slack approvals?” | `site/steps/check/index.html:237–242`, question 2 lines 24–26, 569–578 and 699–799, `site/js/check.js:43–53` (`drawExample`). | None of the 8 returned chunks explains the integration. The draft describes that gap and has 0 citations. |
| “The draft in the reply”. “I can't answer this from the information I have. The billing documentation available to me doesn't mention Slack or Slack approvals, so I can't explain how to set up that integration. I'm escalating this so someone with the right knowledge can help.” “Chunks it cites: 0”. “The draft says that a billing specialist must answer.” | Question 2 lines 569–578 and 665–672, `site/js/reply.js:87–96` (`showDraft`). | The draft text matches in full and went out as the answer. Handoff is true, and citations are 0. |
| “The reply can be read. Passed”. “Every chunk it cites is one that DeployDesk found. Chunks it cites: 0. Passed”. “It hands off, so it may cite none. Passed”. “The check's verdict: passed”. | `site/steps/check/index.html:244–251,283–285`, `site/js/check.js:48–57` (`drawExample`), question 2 lines 569–578, `answer.py:1411–1440` (`_validate_generated_answer`). | There is 1 saved verdict across the 3 rows. The replay read all 4 fields. Its empty citation list meets the check for existing pairs and is allowed when handoff is true. |
| “Checked draft leads to Review, if switched on”. “Took: under 1 ms. Model calls: 0.” “Answer review was off for this recording. So the checked draft went straight out, as a handoff that the draft wrote.” | Question 2 lines 549–672 and 801–807, `site/steps/check/index.html:250–255`, `answer.py:1050–1053,1210–1218` (`_validate_node`, `_review_node`). | The check took a difference of 0 ms and made 0 calls. The next arrow was `check-review`. The recording marks answer review off and uses `review-answer` to send the draft as a model-chosen handoff. |
| “The path this question took. The filled step is this page's.” “Read this picture as a table”. “The steps this question took, in order”. “Step”, “Took”, “Model calls”. | Question 2 lines 28–663 (`events`), `site/js/example.js:156–178` (`showPath`). | 8 rows, with Check the result filled: Read the question, Plan the next step, Search the policies, Plan the next step, Write a draft, Check the result, Review, if switched on (off), Answer, or a handoff that the draft wrote. Took in order: under 1, under 1, 1,038, under 1, 2,044, under 1, 1, under 1 ms. Calls in order: 0, 0, 0, 0, 1, 0, 0, 0. |
| “This recording”. “Recorded on: 2026-11-24”. “Answer model: claude-sonnet-5-5”. “Prompt version: cebc4c01a272”. “Data version: 5b017edb5c56”. | Question 2 lines 2–12 (`header`), `site/js/example.js:138–147` (`showRecording`). | The day, model and both version values match. Answer review is off, so the page shows 4 facts. |
| “The page's data could not load, so the pictures that need it are described in words.” | `site/steps/check/index.html:204,237,262`, `site/js/example.js:187–195` (`fillDeepDive`). | 2 fallback paragraphs describe the examples. A failed draw shows the notice. |

### What can go wrong

| Statement | Where it holds | Value on today's data |
| --- | --- | --- |
| “What can go wrong, and what DeployDesk does then”. “A reply fails a check”. “A reply with a cross on it. An arrow leads to the first request, the failed reply and a short note, held together. A second arrow leads to a page being written.” “The reply can't be read, cites a chunk that DeployDesk didn't find, or cites none without handing off.” | `site/steps/check/index.html:309–324`, `answer.py:406–429,1411–1424,1525–1539` (`_retry_prompt`, `_parse_model_answer`, `_validate_answer_citations`, `_validate_generated_answer`, `_repair_reason`, `_deficiency_from_repair_reason`). | These are the 3 reasons for an ordinary repair: `unreadable`, `unknown_citation`, `missing_citations`. The first may include a missing or unusable field. |
| “What DeployDesk does then”. “The step asks the answer model once more. That is the repair.” “It sends the first request again, with the failed reply and a note. The note asks for readable fields that cite only the chunks shown.” | `site/steps/check/index.html:326–329`, `prompts/answer_repair.txt:1–5`, `answer.py:406–411,1414–1450` (`_retry_prompt`, `_validate_generated_answer`). | The repair sends 1 request with the original prompt, a note asking for valid JSON and only ids shown in the context, and the last reply. Code breaks reserved marks in that reply before inserting it. |
| “The step runs the three checks on the new reply.” “Each draft gets one repair. A repair doesn't count as a draft, or as one of the question's 3 look-ups and searches.” | `site/steps/check/index.html:330–332`, `answer.py:156–158,191–205,947–955,1393–1450` (`MAX_PLAN_STEPS`, `answer_with_trace`, `_observe_node`, `_validate_generated_answer`), `request_calls.py:58–61,90–98` (`RequestCalls`, `generate`). | The default allows up to 1 ordinary repair per draft, sharing that slot with the larger reply. The comment at `answer.py:1399` explains that repairs do not spend a look-up. A repair adds 0 to the draft count and 0 to the shared maximum of 3 look-ups and searches. Readable replies must meet the same 3 requirements. |
| “The new reply fails too”. “Illustration”. “Where the question goes after a failed repair”. “What the new reply lacks decides it. A reply that passes goes on to answer review, like any checked draft.” | `site/steps/check/index.html:337–342`, `answer.py:1034–1065,1187–1195` (`_validate_node`, `_route_after_validate`). | The outcome depends on why the reply failed and whether tries remain. A passed reply reaches the answer review step, which can be off. |
| “A reply scribbled over.” “It still can't be read, or it is cut off”. “Code hands off leads to Hand off”. | `site/steps/check/index.html:345–351`, `answer.py:1403–1405,1457–1458,1471–1508,1525–1539` (`_validate_generated_answer`, `_truncated_answer`, `_repair_reason`, `_deficiency_from_repair_reason`). | I ran an unreadable reply twice and got a handoff with `parse_budget_exhausted`. I also ran an unreadable reply followed by a cut-off repair. It handed off with `answer_truncated`, with 0 larger calls because the draft's extra call was already used. |
| “A reply joined to a dashed outline where a piece of policy would be.” “Its evidence is still missing”. “It still cites a chunk that DeployDesk didn't find, or cites none without handing off.” | `site/steps/check/index.html:353–358`, `answer.py:1483–1491,1525–1548` (`_validate_generated_answer`, `_repair_reason`, `_deficiency_from_repair_reason`). | Bad citation ids and 0 citations on a non-handoff lead to an evidence problem after the repair. Code tracks these separately from an unreadable reply. |
| “Fewer than 3 look-ups and searches used, and fewer than 3 drafts leads to Plan the next step”. “There, the search runs again with the same words, so it finds the same chunks.” | `site/steps/check/index.html:359–360`, `answer.py:1040–1043,1122–1144,820–844,1324–1344` (`_validate_node`, `_validator_retry_state`, `_plan_node`, `_policy_retrieval_query`), `dev/milestones/milestone-12-ring10-recorded-mode.md:1106–1110`. | Both counts must be below 3 by default. Code clears the searched flag and sends the same query for unchanged account records. I got the same query 3 times during a missing-citation probe. It finds the same chunks with the same index. |
| “Otherwise leads to Decline”. “A decline means DeployDesk says it can't answer. A decline also hands the question off.” | `site/steps/check/index.html:361–364`, `answer.py:1040–1049,1147–1195` (`_validate_node`, `_abstention_state`, `_route_after_validate`). | When either limit is used, missing evidence leads to decline. The probe spent 3 searches and 3 drafts with 3 repairs. It declined and set the handoff flag. |
| “Illustration”. “The limits for each question”. “They mean that no question can go round without end.” “Three pages.” “Drafts: at most 3”. “A page, and an arrow that leads from it round and back to it.” “Repairs: one for each draft”. “A short page beside a page twice as long.” “The larger reply: once”. | `site/steps/check/index.html:367–394`, `answer.py:156–158,200–201,1040–1043,1249–1278,1393–1409`, `request_calls.py:51,93–98`. | Default maximums are 3 drafts, 1 extra call per draft and 1 larger reply per question. The larger cap is 2 times the ordinary cap. The code checks counts on each path that could draft again. The comment at `answer.py:156–157` explains why 3 actions is enough for a look-up, a search and a further action. |
| “A reply is cut off”. “A reply that is cut off part way down, an arrow, and a reply twice as long that is whole.” “A reply may be at most 700 tokens. A longer reply is cut off, so it can't be read.” | `site/steps/check/index.html:399–408`, `config.py:36–41,371–403` (answer reply caps), `llm.py:228–237,403–419` (generation methods). | **Doesn't hold** as a limit for all replies or as a cause of unreadable JSON. 700 is the configurable ordinary default. Code treats a provider stop at that limit as cut off and skips parsing, even if the text happens to be readable. The picture's second page illustrates a successful larger reply. |
| “A reply that was cut off isn't repaired. The step asks again for the whole task, with room for 1,400 tokens.” “A question gets that larger reply once. It takes the place of the draft's repair.” | `site/steps/check/index.html:410–412`, `answer.py:1403–1409,1446–1472` (`_validate_generated_answer`), `request_calls.py:93–105` (`generate`), `config.py:39–41,381–407`, `docs/adr/0032-cut-off-replies-and-repair-allowances.md:20–25,55–70`. | The retry uses the identical request with no repair note or partial reply. I saw 1 call with a 1,400-token override after an ordinary cut-off. The larger reply can be used at most 1 time for the question and uses that draft's 1 extra call. The default cap is twice the ordinary one, per the comment in `config.py`. |
| “The repair's model call fails, or no time is left for it”. “A request, an arrow, and a dashed outline with a cross where the reply would be. Beside them, a clock and a stop sign.” “The model call fails leads to Hand off”. | `site/steps/check/index.html:416–427`, `answer.py:1457–1468,1061–1064,1551–1569` (`_validate_generated_answer`, `_validate_node`, `_llm_client_error_answer`). | An ordinary failure in a repair call gave a handoff with `llm_client_error` in the local probe. |
| “The call might not finish in time leads to Decline”. “Each question has 120 seconds by default.” | `site/steps/check/index.html:428–429`, `config.py:92–100` (`configured_request_deadline_seconds`), `request_calls.py:84–89,131–135` (`generate`, `_call_allowance_seconds`), `answer.py:1032–1033,1089–1099,1452–1456`, `docs/adr/0031-request-time-limits-and-model-call-counts.md:28–34,102–109`. | The 120-second default decides whether a call can start. **Doesn't hold** if it gives the question's maximum duration. Under default settings, code reserves 60 seconds to start a call. If that doesn't fit, it declines before calling. |
| “A look-up failed, so there is no draft”. “A dashed outline where a record card would be, with a question mark. An arrow leads to a sign in the colour of a step that checks.” “A failed account look-up also reaches this step. No draft was written, so there is no reply to check.” “Code hands off leads to Hand off”. “The deep dive ‘Look up the account’ shows a recorded one”. | `site/steps/check/index.html:434–445`, `site/steps/account/index.html:328,387–392` (failed look-up example), `answer.py:912–945,1009–1013,1061–1064` (`_act_tool_node`, `_route_after_action`, `_validate_node`), `site/data/recordings/page_unknown_customer_plan.json:127–171`. | A local failed look-up followed `account-check` and `check-handoff` with 0 drafts and 0 model calls. The linked example uses those same arrows. |
| “A draft passes, and is still wrong”. “A reply joined to a piece of policy, with a tick on the line between them. A question mark stands over the piece of policy.” “Code checks that DeployDesk found each cited chunk. It doesn't check that the chunk supports what the draft says. Nor does it check the account facts in a draft.” | `site/steps/check/index.html:449–458`, `answer.py:414–429,1411–1440` (`_parse_model_answer`, `_validate_answer_citations`, `_validate_generated_answer`), `dev/milestones/milestone-12-ring10-recorded-mode.md:1102–1105`. | The code checks the fields and cited pairs, then passes the draft. The known account example passed a claim of 99 seats when the record said 12. |
| “The draft goes on as a checked draft. Only answer review reads a draft beside its evidence, and answer review is off by default.” “See the deep dive ‘Review, if switched on’”. | `site/steps/check/index.html:459–462`, `answer.py:1187–1223` (`_route_after_validate`, `_review_node`), `config.py:534–562` (`configured_reviewer_llm_settings`), `reviewer.py:151–166` (`_build_prompt`). | Only answer review assesses the checked draft against its evidence during a question. It is off with no model configured, as it was in both recordings. The link goes to the answer review page. |

## The check

### Statements that don't hold

1. **“No model reads the draft here.”** Code runs the checks. An ordinary repair can send an
   already readable draft back to the answer model if a citation failed.
   Proposed wording: “Code runs the checks. If the reply fails, the answer model can try to repair it.”
2. **“A reply that fails gets one repair.”** A cut-off reply can use the same slot for a
   larger reply. The time check can stop a call. Proposed wording: “This step can ask for
   one repair per draft. A cut-off draft can use that try for a larger reply.”
3. **“The answer model has no say in it.”** Code alone picks the route. The model's text
   supplies the input for that decision. Proposed wording: “Code chooses the next step
   from the result of its checks.”
4. **“The step runs three checks on every reply.”** A failure can stop the checks early.
   Proposed wording: “A reply must meet three requirements to become a checked draft.”
5. **“Each of the right kind.”** Code can convert some values to the required types. One space
   satisfies the minimum length for the text. Proposed wording: “Code must be able to read all
   four fields. The draft's text must contain at least one character.”
6. **“A reply may be at most 700 tokens. A longer reply is cut off, so it can't be read.”**
   700 is the ordinary default. Code treats a provider's cut-off signal as a failure before
   trying to read the reply. Proposed wording: “The ordinary reply limit is 700 tokens by
   default. When the provider says it stopped at the limit, code treats the reply as cut off.”
7. **“Each question has 120 seconds by default.”** The budget is for starting calls. A question
   can take longer. Proposed wording: “The check for starting a model call uses a 120-second
   budget by default.”

### For the code

- **Known, 2026-11-27.** Another search after missing evidence uses the same words and the same
  index, so it finds the same chunks. Change what the second search can find before relying on it
  to fill an evidence gap. See “Carried to later rings” in
  `dev/milestones/milestone-12-ring10-recorded-mode.md:1106–1110`.
- **Known, 2026-11-27.** The check does not compare a draft's account facts with the returned
  record. The milestone records the example in which 99 seats passed against a record of 12.
  See “Carried to later rings” in `dev/milestones/milestone-12-ring10-recorded-mode.md:1102–1105`.
- **Known, 2026-11-28.** A missing field can spend the draft's repair because the standard
  model request relies on the prompt to ask for the four fields. See “Carried to later rings” in
  `dev/milestones/milestone-12-ring10-recorded-mode.md:1115–1119`.

Statements checked: 43. Hold: 36. Don't hold: 7. For the code: 3.

## Decisions

On 2026-11-28 the person decided each statement that doesn't hold, after Claude Code checked
the findings against the page and the code.

**Changed on the page,** in the same change as this record:
- **"No model checks the draft here."** A repair sends the failed reply back to the answer
  model, so "No model reads the draft here" wasn't true of the whole step.
- **"A reply that fails gets one more try".** The page says lower down that a cut-off reply
  isn't repaired. It gets the larger reply instead.
- **The 700-token limit.** "By default a reply may be at most 700 tokens."

**Kept as they are:**
- **"The answer model has no say in it."** Code alone picks the route, as this record finds.
- **"The step runs three checks on every reply."** A reply that can't be read fails the first
  check.
- **"Each of the right kind".** That code converts some values, such as "0.9" to a number, is a
  detail below this page.
- **"Each question has 120 seconds by default."** The sentence states a budget, and the line
  before it says "The call might not finish in time".
