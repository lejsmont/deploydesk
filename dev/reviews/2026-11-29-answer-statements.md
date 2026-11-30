# Answer, or a handoff that the draft wrote — statement check, 2026-11-29

This record follows the browser passage in `dev/reader-tests/answer-deep-dive/passage.md`.
The page is `site/steps/answer/index.html`. The code is at `bf6f328`, with no working-tree
changes under `src/`. The examples come from `site/data/recordings/` and the run log.

| Question id | Run at (UTC) | Commit | Data version | Answer model | Answer-review model | Prompt version |
| --- | --- | --- | --- | --- | --- | --- |
| `ans_dunning_timeline` | 2026-11-28T15:32:09.970250Z | `98dcb97` | `5b017edb5c56` | `anthropic/claude-sonnet-5-5` | Off | `cebc4c01a272` |
| `oos_payroll_tax` | 2026-11-28T15:32:19.402680Z | `98dcb97` | `5b017edb5c56` | `anthropic/claude-sonnet-5-5` | Off | `cebc4c01a272` |

## Statements and where they hold

“Passage” means the browser passage above. Python paths start at `src/deploydesk/`.
“A” and “B” mean the recordings above in order. Each row counts as one check and can cover
repeated or related wording. **Doesn't hold** marks a row with proposed wording below.

### Page title and why the step exists

| Row | Statement | Where it holds | Value on today's data |
| --- | --- | --- | --- |
| A01 | Passage 1–9. “Deep dive”, page title, “Back to the same question and step”, “Why the step exists”, “Illustration”. | `site/steps/answer/index.html:38–66`, `site/js/back-link.js:13–20` (back link setup). | The back link keeps the supplied question and step. The home page links the `answer` step here. |
| A02 | 11–19. “This step sends the checked draft out.” A checked draft passed Check the result. The answer model wrote it. Code has checked its citations. Picture of a page with a tick. | `answer.py:414–429,940–982,1333–1380` (`_parse_model_answer`, `_validate_answer_citations`, `_generate_node`, `_validate_generated_answer`). | Both examples show a draft with check verdict `passed`. The tick represents the check. |
| A03 | 21–25. Picture of a page becoming the same speech bubble. The checked draft goes out as it is. The end step adds nothing and calls no model. | `answer.py:1046–1064,1151–1200,1214–1220,1584–1594` (`_complete_answer`, `_review_node`, `_build_answer_graph`), `step_events.py:95,137–180` (route table, `StepEvents.enter`). | Both final replies preserve the checked draft's words, citations and handoff choice. The `answer` visit has 0 model calls in each. |
| A04 | 27–31. Picture of two pages linked to policy and a billing specialist. The draft decides which end it is. The billing specialist answers a handed-off question. | `answer.py:528–534,1028–1042` (`_answer_run`, `_validate_node`), `schema.py:113–122` (`Answer`), `AGENTS.md` (terms table). | A has `needs_escalation=false` and `answered`. B has `needs_escalation=true` and `escalated`. Code uses the field to classify each. |
| A05 | 33–37. Picture of a reply reaching a support agent. The question ends here and the support agent gets the reply. The support agent asks DeployDesk a customer's question. | `answer.py:1584–1594` (`_build_answer_graph`), `app.py:232–303` (`post_query`), `AGENTS.md` (terms table). | Both recordings end at `answer`. The API returns the answer with its fields. |

### How a checked draft goes out

| Row | Statement | Where it holds | Value on today's data |
| --- | --- | --- | --- |
| A06 | 39–53. Two ways in, both from Review, if switched on. A second model can read a checked draft. Answer review is optional and off by default. “Accepted, or review off” leads to this step. Picture of a checked page. | `config.py:534–546` (`configured_reviewer_llm_settings`), `answer.py:1151–1176,1214–1220` (`_review_node`), `step_events.py:95–97` (review transitions). | Both recordings have answer review off and take `review-answer`. Acceptance takes the same arrow, as the `ans_proration_calendar` recording shows. |
| A07 | 55–61. Picture of a missing verdict. If answer review fails or can't start, the checked draft goes out unreviewed. DeployDesk records that and why in the saved information for the question. | `answer.py:1177–1200,535–569` (`_review_node`, `_answer_run`), `schema.py:119–123` (`Answer`), `tests/test_step_events.py:527`. | The two examples have answer review off. The failure test takes `review-fails` and preserves the draft. A failure records `review_skipped` and `review_failure_reason` in the trace. The reply has neither field. |
| A08 | 63–73. “The two ends”, picture linking a marked line to a piece of policy, and the definition of a chunk. A draft that answers has at least one citation and makes no handoff. | `schema.py:119–138` (`Answer.require_citations_when_grounded`), `answer.py:421–429,528–534` (`_validate_answer_citations`, `_answer_run`), `AGENTS.md` (terms table). | A cites 2 chunks and makes no handoff. Both cited pairs occur in the search result. |
| A09 | 65–67 and 75–79. A handoff says that a billing specialist must answer and why, in the draft's own words. Picture of a page linked to a billing specialist. Citations are optional. DeployDesk saves no ticket request here. | `prompts/answer_draft.txt:1–20`, `schema.py:119–138` (`Answer`), `answer.py:414–429,528–534,778–800` (`_parse_model_answer`, `_validate_answer_citations`, `_answer_run`, `_gate_node`). | B gives a reason, cites 1 chunk and has a null ticket request id. **Doesn't hold** as a guarantee about the wording. Code checks the flag and the fields. It can pass a handoff with no explanation in its text. |
| A10 | 81–101. What the support agent gets. Pictures of text, citations, a score from 0 to 1, and a billing specialist. The fields are text, citations, the answer model's confidence and whether to hand off. | `schema.py:101–138` (`Answer`), `site/js/end.js:61–73` (`showReply`), recordings A:701–715 and B:685–695. | A returns 2 citations, confidence 0.97 and no handoff. B returns 1 citation, confidence 0.9 and a handoff. |
| A11 | 103. DeployDesk writes one log line for the question, holding its words, the answer and how it was reached. | `obs.py:21–95` (`log_request_trace`), `config.py:675–683` (`configured_log_answer_text`), `answer.py:552–570` (`_answer_run`), `docs/adr/0046-request-log-carries-the-evidence.md:20–37`. | **Doesn't hold** by default. The dedicated request log is for HTTP. It includes question and answer text only with `LOG_ANSWER_TEXT=true`. The answer path can also emit other log lines. |

### Question 1, then question 2

| Row | Statement | Where it holds | Value on today's data |
| --- | --- | --- | --- |
| A12 | 105–111. Question 1 and “Real data”. Its question asks for the failed-payment retry schedule. | A:2–26, `site/js/answer.js:41–49` (`drawExample`), `dev/demo-site/recording-runs.jsonl:15`. | The question's words match. This is a saved run with a provider call. |
| A13 | 113–129. One draft, its text, two cited chunks of one policy, no handoff and the draft's time and calls. | A:500–540, `site/js/answer.js:47–50` (`drawExample`), `site/js/reply.js:94–105,141–158` (`showDraft`, `showStepFacts`), `data/corpus/dunning-and-failed-payments.md:3–22`. | 2,347 ms, 1 call, 2,952 input and 340 output tokens. The quoted schedule, banner, emails, read-only effects and next scheduled retry match the cited policy. |
| A14 | 131–153. The check passed. Both citations were found. Eight listed chunks, in order, and the first two marked “Cited by the draft”. | A:552–607,744–752, `site/js/answer.js:47–54` (`drawExample`), `data/corpus/dunning-and-failed-payments.md:1` (title). | Eight in the passage's order: Dunning 1 and 2, Card authentication 2, Late payment fees 1, Accepted payment methods 2, Dunning 3, Free trials 2 and Bank transfer payments 2. |
| A15 | 155–159. The checked draft reached this step. Answer review was off. The arrow is “Accepted, or review off”. | A:618–698, `site/js/answer.js:56–59` (`drawExample`), `answer.py:1163–1171` (`_review_node`). | `review_on=false` and `review-answer`. |
| A16 | 161–179. The reply is an answer. Text, 2 citations, confidence 0.97, no handoff and the draft went out unchanged. | A:581–607,701–715, `site/js/end.js:61–73` (`showReply`), `site/js/reply.js:124–139` (`isDraft`, `showWentOut`), `data/corpus/dunning-and-failed-payments.md:3–22`. | The reply's words, cited pairs and flag equal the checked draft's. The policy supports the quoted details as in A13. |
| A17 | 181–210. The filled step, path and table of steps, times and model calls. | A:28–699, `site/js/run.js:35–72` (`visitsOf`), `site/js/example.js:156–178` (`showPath`). | Read, Plan, Search, Plan, Draft, Check, Review (off), Answer. Milliseconds in order: 0, 0, 1,566, 0, 2,347, 0, 0, 0. The draft alone has 1 call. Zero displays as “under 1 ms”. |
| A18 | 212–217. This recording's date, answer model, prompt version and data version. | A:2–12, `site/js/example.js:138–148` (`showRecording`). | 2026-11-28, claude-sonnet-5-5, cebc4c01a272, 5b017edb5c56. |
| A19 | 219–225. Question 2 and “Real data”. Its question is about payroll tax for a team in France. | B:2–26, `site/js/answer.js:41–49` (`drawExample`), `dev/demo-site/recording-runs.jsonl:16`. | The question's words match. This is a saved run with a provider call. |
| A20 | 227–241. One draft, its text and reason for handing off, one citation and the draft's time and calls. | B:500–536, `site/js/answer.js:47–50` (`drawExample`), `site/js/reply.js:94–105,141–158` (`showDraft`, `showStepFacts`), `data/corpus/taxes-and-billing-profile.md:3–16`. | 2,229 ms, 1 call, 3,279 input and 187 output tokens. Taxes and billing profile 1 covers invoice taxes and says to hand off advice on local tax law. The draft's handoff flag is true. |
| A21 | 243–249. The check passed. The citation was found. Eight chunks were found. | B:548–598,724–732, `site/js/answer.js:47–54` (`drawExample`), `answer.py:421–429` (`_validate_answer_citations`). | `passed`. The cited tax chunk is first among the 8. |
| A22 | 251–255. The checked draft reached this step. Answer review was off. The arrow is “Accepted, or review off”. | B:606–682, `site/js/answer.js:56–59` (`drawExample`), `answer.py:1163–1171` (`_review_node`). | `review_on=false` and `review-answer`. |
| A23 | 257–273. The reply hands off. Text, one citation, confidence 0.9 and the draft went out unchanged. | B:573–598,685–695, `site/js/end.js:61–73` (`showReply`), `site/js/reply.js:124–139` (`isDraft`, `showWentOut`), `data/corpus/taxes-and-billing-profile.md:3–16`. | The words, citation and flag equal the checked draft's. “I'm passing this to the appropriate team” and the flag communicate the handoff. The file shows no ticket request. |
| A24 | 275–304. The filled step, path and table of steps, times and model calls. | B:28–683, `site/js/run.js:35–72` (`visitsOf`), `site/js/example.js:156–178` (`showPath`). | Read, Plan, Search, Plan, Draft, Check, Review (off), Answer. Milliseconds in order: 0, 0, 1,192, 0, 2,229, 0, 0, 0. The draft alone has 1 call. |
| A25 | 306–311. This recording's date, answer model, prompt version and data version. | B:2–12, `site/js/example.js:138–148` (`showRecording`). | 2026-11-28, claude-sonnet-5-5, cebc4c01a272, 5b017edb5c56. |

### What can go wrong

| Row | Statement | Where it holds | Value on today's data |
| --- | --- | --- | --- |
| A26 | 313–325. A checked answer can be wrong. Picture of a checked citation with questionable support. Code checks that it found a cited chunk. It checks neither what the chunk supports nor the draft's account facts. The draft goes out as the answer. Only answer review reads it beside the evidence, and that step is off by default. Link to “Check the result”. | `answer.py:414–429,1351–1380,1163–1176,1214–1237` (`_validate_answer_citations`, `_validate_generated_answer`, `_review_node`), `reviewer.py:157–172` (`_build_prompt`), `dev/milestones/milestone-12-ring10-recorded-mode.md:1141–1143`, `site/steps/check/index.html:449–462`. | The milestone records a draft with 99 seats passing against an account record of 12. With answer review off, a draft that passes goes out. **Doesn't hold** as an unconditional outcome. With answer review on, it can be sent for revision or replaced by a decline. |
| A27 | 327–337. The answer model can miss a handoff. Picture of a reply and missing billing specialist. No code checks that the draft should have handed off, so it goes out as an answer. Link to “Write a draft”. | `schema.py:119–138` (`Answer`), `answer.py:1028–1042,1151–1237` (`_validate_node`, `_review_node`), `site/steps/draft/index.html:587–615` (what reads the handoff choice). | B hands off. Code does no meaning check on the handoff choice. **Doesn't hold** as a guaranteed final reply. A draft that misses a handoff still has to pass the check, and answer review can alter the outcome. |
| A28 | 339–349. Picture of the checked draft going past a failed review. The draft goes out unreviewed, DeployDesk records why, and the link lists the failures. | `answer.py:1177–1200` (`_review_node`), `tests/test_step_events.py:527`, `site/steps/review/index.html:482–530`. | A failed or blocked answer-review call preserves the checked draft and records the cause. Neither example uses that arrow. The linked page lists the failure and time cases. |

## The check

### Statements that don't hold

1. **A09.** “The draft's handoff flag says that a billing specialist should answer. The answer
   model is asked to explain why in the draft.”
2. **A11.** “For each completed web API question, DeployDesk logs how it reached the reply.
   An optional setting adds the question and reply text.”
3. **A26.** “With answer review off, the checked draft goes out as the answer. With it on, the
   answer-review model reads the draft beside its evidence.”
4. **A27.** “Code checks whether the draft can go out. It leaves the handoff choice to the
   answer model. A checked draft can go out as an answer even when it should have handed off.”

Rows checked: 28. Hold: 24. Don't hold: 4.

## Decisions

On 2026-11-29 the person asked for each statement that doesn't hold to be fixed where it was
wrong, without adding detail. Claude Code checked each against the page and the code.

**Changed on the page,** in the same change as this record:
- **A11.** The sentence about one log line is removed. By default the log holds neither the
  question nor the answer.
- **A26.** "With answer review off, as by default, the draft goes out as the answer. Only
  answer review reads a draft beside its evidence."
- **A27.** "So, with answer review off, the draft goes out as an answer."

**Kept as it is:**
- **A09.** "The draft says that a billing specialist must answer, and why, in its own words."
  That is what a handoff is in AGENTS.md's terms table, and the recorded draft gives its reason.

After the reader test, the words "ticket request" link to the deep dive "Hand off", because
this page doesn't say what a ticket request is. No words changed.
