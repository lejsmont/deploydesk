# Decline — statement check, 2026-11-29

This record follows the browser passage in `dev/reader-tests/decline-deep-dive/passage.md`.
The page is `site/steps/decline/index.html`. The code is at `bf6f328`, with no working-tree
changes under `src/`. The saved run is the fourth `oos_soc2` run.

| Question id | Run at (UTC) | Commit | Data version | Answer model | Answer-review model | Prompt version |
| --- | --- | --- | --- | --- | --- | --- |
| `oos_soc2` | 2026-11-29T16:09:39.652865Z | `2282601` | `5b017edb5c56` | `anthropic/claude-sonnet-5-5` | `claude-opus-5-5` | `cebc4c01a272` |

## Statements and where they hold

“Passage” means the browser passage above. Python paths start at `src/deploydesk/`.
“S” means `site/data/recordings/oos_soc2.json`. Each row counts as one check.
**Doesn't hold** marks a row with proposed wording below.

### Why the step exists

| Row | Statement | Where it holds | Value on today's data |
| --- | --- | --- | --- |
| D01 | Passage 1–9. Page title, “Deep dive”, back link, “Why the step exists” and “Illustration”. | `site/steps/decline/index.html:38–64`, `site/js/back-link.js:13–20` (back link setup). | The home page links its `decline` step here. The back link keeps the question and step. |
| D02 | 11–15. DeployDesk says it can't answer and records what was missing. Picture of missing evidence and a clock. | `answer.py:608–623,1100–1137` (`_abstention_answer`, `_abstention_state`, `_abstain_node`), S:833–838. | The trace records `missing_evidence` and the answer-review model's reason. The picture shows evidence and time as possible reasons. |
| D03 | 17–25. No draft can go out. Evidence is missing, time has run out, or answer review didn't accept a draft. A second model reads it in the optional step. Picture of a stop sign in a reply. | `answer.py:845–879,1013–1027,1067–1077,1151–1237` (`_act_retrieve_node`, `_route_after_retrieve`, `_validate_node`, `_deadline_state`, `_review_node`). | S declines after a usable verdict of `insufficient_evidence`. **Doesn't hold** as a list of sufficient conditions. The next call can be refused with time still available, and a first “revise” can lead to another draft. |
| D04 | 27–37. The picture selects one of three fixed texts. Code picks one by reason. It cites no chunks and sets the handoff flag. Pictures and definitions of the flag, a chunk and a billing specialist. | `answer.py:590–623` (`_escalation_answer`, `_abstention_answer`), `schema.py:101–123` (`Answer`), `AGENTS.md` (terms table), S:673–678. | The missing-evidence text has 0 citations and `needs_escalation=true`. |
| D05 | 39. It saves no ticket request. A decline differs from a handoff in reason and is recorded apart from it. | `answer.py:528–550,608–623,778–800,1100–1128` (`_answer_run`, `_abstention_answer`, `_gate_node`, `_abstention_state`), S:673–678,833–838. | Ticket request id is null. `final_decision=abstained` distinguishes it from `escalated`. The decline still requests a billing specialist. The time and review qualifications are in D03. |

### Four ways into the step and three replies

| Row | Statement | Where it holds | Value on today's data |
| --- | --- | --- | --- |
| D06 | 41–49. Four ways into the step. The reason chooses the reply. Picture of a search with empty chunk outlines. | `answer.py:608–623,875–879,1140–1148,1241–1247,1572–1594` (`_abstention_answer`, `_route_after_retrieve`, `_route_after_validate`, `_route_after_review`, `_build_answer_graph`). | There are four demo arrows: `search-decline`, `check-decline`, `no-time-left` and `review-decline`. In the graph the two check cases go through the same node. |
| D07 | 51–55. An empty search declines at once before a model call. “No chunks found” leads from Search the policies to Decline. | `answer.py:845–879` (`_act_retrieve_node`, `_route_after_retrieve`), `tests/test_step_events.py:583`, `docs/adr/0056-an-empty-search-declines-at-once.md`. | The test reaches `search-decline` with no draft or model call. S found 8 chunks and used another route. |
| D08 | 57–61. Picture of a reply and missing policy. Check the result asks the answer model once more when a draft fails. That is the repair. | `answer.py:192–205,1333–1412` (`answer_with_trace`, `_validate_generated_answer`), `site/steps/check/index.html:309–332`. | **Doesn't hold** for every failed draft. The ordinary default allows one extra call. A cut-off draft can use it for a larger reply, or the time check can prevent it. |
| D09 | 63–69. After repair, a citation still fails or is missing from a draft that doesn't hand off. Three drafts have been made. The limit ends the retry. “Evidence still missing” leads from Check the result to Decline. Link to the repair. | `answer.py:1020–1027,1140–1148,1465–1488` (`_validate_node`, `_route_after_validate`, `_repair_reason`, `_deficiency_from_repair_reason`), `tests/test_step_events.py:599`, `site/steps/check/index.html:309–363`. | **Doesn't hold** as a fixed threshold for all callers. The default is 3 drafts. The step-event test sets the limit to 1 and reaches `check-decline` after the draft and its repair. |
| D10 | 71–79. Picture of a clock and stop sign. A draft or repair might not finish in time. “Each question has 120 seconds by default.” Without such limits the calls could take hours. “The call might not finish in time” leads from Check the result to Decline. | `answer.py:958–962,1013–1014,1067–1077` (`_generate_node`, `_validate_node`, `_deadline_state`), `request_calls.py:84–89,131–135` (`generate`, `_call_allowance_seconds`), `config.py:92–100` (`configured_request_deadline_seconds`), `docs/adr/0031-request-time-limits-and-model-call-counts.md:28–34,102–109`. | The gate reserves 60 seconds for a default call before it starts. **Doesn't hold** as a limit on the question's duration. The clock decides whether to start another call. It does not stop a call already running. The ADR gives the reason for this check. |
| D11 | 81–87. Picture of two crossed-out drafts. The answer-review model gives a verdict. “Not enough evidence” declines, as does “revise” when no revision is left. | `reviewer.py:70–155` (`review_answer`), `answer.py:1173–1207,1221–1237` (`_review_node`), `tests/test_step_events.py:549`. | The saved verdict is `insufficient_evidence` on reading 1. A usable “revise” allows another draft only on reading 1 with a draft left. A failed model call need not give a verdict. |
| D12 | 83, 89–91 and 181. “Answer review didn't accept the draft, and no try remains.” “Not accepted, no tries left” leads from Review, if switched on to Decline. Link to its verdicts and tries. | `answer.py:1202–1237` (`_review_node`), S:640,812–838, `site/steps/review/index.html:285–354`. | **Doesn't hold** for “not enough evidence” on the first reading. S had made 1 draft. A decline followed even with two draft slots unused. |
| D13 | 93. If answer review can't start for lack of time, the checked draft goes out unreviewed. | `answer.py:1173–1200` (`_review_node`), `tests/test_answer_review.py:542` (`test_reviewer_deadline_skip_is_counted_separately_from_reviewer_failure`). | The test preserves the draft and records `request_deadline_exhausted`. S's answer-review model ran, so the exception did not apply. |
| D14 | 95–105. Three fixed replies chosen by reason. No model writes the decline reply. No citation and a handoff flag. Clock for “No time was left”. | `answer.py:590–623,1067–1077,1131–1137` (`_escalation_answer`, `_abstention_answer`, `_deadline_state`, `_abstain_node`). | A blocked answer-model call uses the time-budget text. A decline itself calls no model. |
| D15 | 107–111. Missing-evidence picture and reply. It is used for an empty search, a citation to a chunk that wasn't found, and “not enough evidence”. | `answer.py:611–617,867–879,1230–1235,1475–1482` (`_abstention_answer`, `_act_retrieve_node`, `_route_after_retrieve`, `_review_node`, `_deficiency_from_repair_reason`). | All three use `missing_evidence` when they lead to a decline. The invalid-citation case must also reach the draft limit. |
| D16 | 113–117. Picture of a missed check. The required-check text is for no citations on a draft that doesn't hand off, or for “revise”. | `answer.py:618–623,1020–1027,1202–1235,1483–1488` (`_abstention_answer`, `_validate_node`, `_review_node`, `_deficiency_from_repair_reason`). | Both use `unmet_subquestion` if they decline. **Doesn't hold** without that condition. A “revise” with a revision left returns to drafting, as can a missing citation with a draft left. |

### Recorded question

| Row | Statement | Where it holds | Value on today's data |
| --- | --- | --- | --- |
| D17 | 119–127. One question declined after one reading. “Real data”. The draft handed off, answer review was on, and the answer-review model gave “not enough evidence”. The recording asks who the SOC 2 auditor was. | S:2–29,566–583,812–838, `dev/demo-site/recording-runs.jsonl:21`, `site/js/decline.js:72–94` (`drawExample`). | One recorded reading and one `review-decline`. The question matches the saved text. |
| D18 | 129–149. Eight chunks in the order shown. None says anything about an auditor. | S:707–811 (`retrieved_chunk_ids` and saved hit text), `site/js/decline.js:72–80` (`drawExample`), `site/js/reply.js:72–86` (`showChunks`). | Billing roles 1, Refunds 3, Taxes 1, Archived currency 1, Bank details 3, Card authentication 1, Bank details 2, Purchase orders 2. No saved hit names or discusses a SOC 2 auditor. |
| D19 | 151–163. The quoted draft hands off and cites no chunks. This is allowed, so the check passes. | S:516–535,566–583, `schema.py:125–138` (`Answer.require_citations_when_grounded`), `answer.py:1080–1097,1351–1380` (`_record_checked_reply`, `_validate_generated_answer`). | The text matches. The flag is true, citations are empty and `checked_replies` records `passed`. |
| D20 | 165–175. Model verdict and quoted reason. It says the draft is right to omit a name and no supplied policy requires the handoff. The reading's time, tokens and calls. | S:610–633,812–830, `site/js/decline.js:60–65,86–93` (`showVerdict`, `drawExample`), `site/js/reply.js:153–158` (`showStepFacts`). | The reason matches the stored text. One call took 5,812 ms, with 3,167 input and 508 output tokens. |
| D21 | 177–189. DeployDesk declined. It sent the fixed missing-evidence text, cited nothing and set the handoff flag. The draft stayed out. | S:640–678,833–838, `answer.py:608–623,1228–1237` (`_abstention_answer`, `_review_node`), `site/js/end.js:61–73` (`showReply`). | Text matches the code. No citations. Handoff flag true. The route label's exception is in D12. |
| D22 | 191–199. Draft and reading times, the reading took longer, 2 calls and $0.035363 total. | S:16–23,503–536,610–633, `site/js/end.js:78–84` (`showRun`), `site/js/run.js:100–122` (`costOf`, `runCost`), `dev/reviews/2026-11-29-oos-soc2-recorded-again.md:44–54`. | 1,859 ms and 5,812 ms. Draft: $0.006828. Reading: $0.028535. Each used 1 call. |
| D23 | 201–230. The path, filled step and table of steps, times and calls. | S:31–671, `site/js/example.js:156–178` (`showPath`), `site/js/run.js:35–72` (`visitsOf`). | Read, Plan, Search, Plan, Draft, Check, Review, Decline. Milliseconds: 0, 1, 1,408, 0, 1,859, 0, 5,812, 1. Only Draft and Review have a call. |
| D24 | 232–238. Date, both models and both versions under “This recording”. | S:2–15, `site/js/example.js:138–148` (`showRecording`). | 2026-11-29, claude-sonnet-5-5, claude-opus-5-5, cebc4c01a272, 5b017edb5c56. |

### What can go wrong

| Row | Statement | Where it holds | Value on today's data |
| --- | --- | --- | --- |
| D25 | 240–246. Picture of review and a stop sign. Answer review turns a draft that rightly hands off into a decline. The recording shows that the draft and the reason agree about the missing auditor. | S:717–811,812–838, `answer.py:1208–1237` (`_review_node`), `dev/milestones/milestone-12-ring10-recorded-mode.md:1165–1172`. | The draft hands off. The reason agrees that it should not name an auditor. The verdict still sends the question to Decline. |
| D26 | 248–250. The support agent receives the fixed reply in place of the draft's reason. Definition of support agent. | S:566–583,673–678, `answer.py:608–623,1100–1137` (`_abstention_answer`, `_abstention_state`, `_abstain_node`), `AGENTS.md` (terms table). | The reply says the needed evidence is missing. The draft's explanation about the auditor remains in the recording. |

## The check

### Statements that don't hold

1. **D03.** “DeployDesk declines when the search finds no chunks, or the draft limit is
   reached and the citation check still fails. It also declines when the next answer-model
   call can't start. In answer review, ‘not enough evidence’ declines. So does ‘revise’
   when no revision is left.”
2. **D08.** “Check the result can ask the answer model once to repair a draft. A cut-off
   draft can use that try for a larger reply.”
3. **D09.** “The draft still fails the citation check. The draft limit has been reached.
   By default that limit is 3.”
4. **D10.** “Before an answer-model call, DeployDesk checks whether the call's allowance
   fits in the time left. The budget for starting calls is 120 seconds by default.”
5. **D12.** “Answer review says the evidence isn't enough, or no revision is left.”
   For the arrow use “Evidence missing, or no revision left”.
6. **D16.** “This reply is used when the draft still cites nothing without handing off
   and no draft is left. It is also used when answer review asks for a revision and none is left.”

Rows checked: 26. Hold: 20. Don't hold: 6.

## Decisions

On 2026-11-29 the person asked for each statement that doesn't hold to be fixed where it was
wrong, without adding detail. Claude Code checked each against the page and the code.

**Changed on the page,** in the same change as this record:
- **D03.** "No time is left for a model call" replaces "the time has run out". The rest
  stays: the box for answer review gives its condition.
- **D08.** "When a draft fails a citation check, …". The repair follows a failed citation
  check.
- **D12.** The box and its arrow read "Not enough evidence, or no try left". "Not enough
  evidence" declines with drafts still left.

**Kept as they are:**
- **D09.** "3 drafts" has no "by default", because no setting changes the limit. A test that
  passes another limit in code isn't a setting.
- **D10.** "Each question has 120 seconds by default." The label above it, "The call might not
  finish in time", says that the time is checked before a call.
- **D16.** The page lists each decline reason under its condition, so no reply is claimed for a
  draft that still has a try left.
