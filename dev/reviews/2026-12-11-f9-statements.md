# F9 statement check, 2026-12-11

- **Code checked.** HEAD was `1d1d571`, the new recording. The F9 code is `39286fe`. Historical checks read `a37f623`.
- **Working-tree diff.** SHA-256 `d314b61bae0278ba2e67288007eca66cb6d14501a7125dcf35c05c0d80e487c5` for the scoped diff against `1d1d571`, with zero lines of context and before this record.
- **Committed diff.** SHA-256 `1104f36f969a6bda65c5b12c43eca44fc068e6f632fd0c486cd8f47739d7c378` for the scoped diff from `a37f623` to `39286fe`, with zero lines of context.
- **New ADR.** SHA-256 `8134d1a0aae2e4c69b52975ede1b642aecb85cb15d1d4cc8872850ad8563ebd1`.
- **Statements checked.** Rows: 501. Findings: 10 rows, 9 distinct corrections.

I read the home page, Review, Decline, Answer and Limits and cost in Chromium at `127.0.0.1:8000`. I read both review examples, the unknown-customer decline and both Answer examples. I played all six home choices to completion at 4×. The proration recording is one of those choices. I replayed the four other deep-dive examples through the same player with temporary picker options in isolated browser pages. The served home page offers none of those four. Its `?question=oos_soc2` address selects the current-plan recording. The existing server stayed running.

The SOC 2 replay finished at Answer after step 8. The unknown customer replay finished at Decline after step 5. The dunning reply answered, and the payroll tax reply handed off. Limits and cost showed the new SOC 2 run with 1 draft call, 0 repair calls, 1 answer-review call and a cost of $0.028774.

`ADR-0065` refers to `docs/adr/0065-a-drafts-handoff-stands-when-answer-review-finds-too-little-evidence.md`. A revision before a path identifies a historical copy. The recording stores the model settings used. The history entry supplies the account of the command line and of the preflight refusal, which has no run row.

## `LEARNINGS.md`

| Statement | Where it holds | Value on today’s data |
| --- | --- | --- |
| `LEARNINGS.md:4263` Date and title name the two F9 changes. | `ADR-0065:1–6,31–35` `src/deploydesk/reviewer.py:128–150` | Date 2026-12-11. The handoff route and saved errors both changed. |
| `LEARNINGS.md:4265–4266` A checked handoff goes out unchanged after insufficient evidence, on either reading. | `src/deploydesk/answer.py:1318–1339` `tests/test_answer_review.py:433–489` | First and second readings both keep the checked handoff. |
| `LEARNINGS.md:4266` A draft that does not hand off still declines. | `src/deploydesk/answer.py:1348–1357` `tests/test_step_events.py:1010–1042` | One answering draft, one reading, then review-decline. |
| `LEARNINGS.md:4266–4268` The rule lives in the review step and does not rely on a prompt change. | `src/deploydesk/answer.py:1331–1339` `src/deploydesk/prompts/reviewer.txt:5–6` | The code reads the verdict and the flag. The prompt file has the same contents at both commits. |
| `LEARNINGS.md:4268–4269` The decision links to ADR-0065. | `ADR-0065:29–35` | Link target contains the rule. |
| `LEARNINGS.md:4270` The new recording ran on 39286fe and got the old verdict. | `site/data/recordings/oos_soc2.json:3,808–811` `a37f623:site/data/recordings/oos_soc2.json:814–815` | Both readings gave insufficient_evidence. |
| `LEARNINGS.md:4270–4271` Both reasons say the draft was right, and the new draft went out. | `a37f623:site/data/recordings/oos_soc2.json:814–835` `site/data/recordings/oos_soc2.json:639,672–677,808–830` | Both reasons say the draft correctly avoids naming an auditor. The new reply is the draft. |
| `LEARNINGS.md:4273–4274` A failed answer review now saves each error kind and field in all three records. | `src/deploydesk/answer.py:1289–1315` `src/deploydesk/obs.py:139–154` `tests/test_answer_review.py:599–668` | **Doesn't hold (L2).** Reply-check failures save the pairs. Transport, set-up, cut-off and clock failures have no such pairs. |
| `LEARNINGS.md:4274–4275` Pydantic loc contains the name of an extra field that the model wrote. | `src/deploydesk/reviewer.py:133–143,174–183` `tests/test_answer_review.py:680–689` | The test inserts a model-written key. The mapper drops the key. |
| `LEARNINGS.md:4275–4276` Only the three reply field names can be saved, with none for other places. | `src/deploydesk/reviewer.py:174–183` `src/deploydesk/schema.py:415–424` | Allowed fields are verdict, critique and cited_chunk_ids. Extra and whole-reply errors have null fields. |
| `LEARNINGS.md:4276` Pydantic errors are still read without the input. | `a37f623:src/deploydesk/reviewer.py:122–131` `src/deploydesk/reviewer.py:133–136` | Both calls pass include_input=False and include_context=False. |
| `LEARNINGS.md:4278` Making the recording again took three tries. | `src/deploydesk/offline/demo_record.py:293–315` `dev/demo-site/recording-runs.jsonl:24–25` `.git/info/exclude:18` | Two tries produced run rows. The account places a preflight stop before them, before paid work. Preflight stops have no run row. |
| `LEARNINGS.md:4278–4280` The recording command stops on unrelated untracked files. | `src/deploydesk/offline/demo_record.py:293–315` | Only the permitted recording changes and run log entry pass the clean-worktree check. |
| `LEARNINGS.md:4279–4281` The local settings file had been untracked since December 5 and is now excluded here. | `.git/info/exclude:18` `.claude/settings.json (local metadata)` `Git history` | The file was created on December 5 and has no path history. Git reports the local exclusion. The prior stop is described in the entry. |
| `LEARNINGS.md:4280–4282` The next run had answer review off and the local setting is blank for the prompt loop. | `dev/demo-site/recording-runs.jsonl:24` `.env:15` `src/deploydesk/config.py:631–644` `prompt_loop/answer.py` | The saved run says review_on=false and the current local REVIEWER_MODEL is blank. The entry records why it was left blank. |
| `LEARNINGS.md:4281–4282` The review-off run cost $0.007618 and remains in the run log. | `dev/demo-site/recording-runs.jsonl:24` | The saved row has that cost. The header now belongs to the later run. |
| `LEARNINGS.md:4282` The estimate prints whether answer review is on or off. | `src/deploydesk/offline/demo_record.py:359–362` | It prints off or on with the enabled model's name. |
| `LEARNINGS.md:4282–4283` Check that line before adding CONFIRM=1. | `Makefile:89–99` `src/deploydesk/offline/demo_record.py:236–270,354–373` | The estimate exposes the setting before the run that can spend money. |
| `LEARNINGS.md:4283–4284` The third try supplied the model and prices on the command line. | `dev/demo-site/recording-runs.jsonl:25` `site/data/recordings/oos_soc2.json:10–20` | The saved settings are Opus 5.5 and $4/$20. The command-line source is the entry's account. The artifacts record the resulting settings. |
| `LEARNINGS.md:4286–4287` The November 29 recording used Opus 5 prices for Opus 5.5. | `a37f623:site/data/recordings/oos_soc2.json:10–20` `provider pricing` | The old header says $5 in and $25 out. Anthropic lists those rates for Opus 5. [Anthropic pricing](https://platform.claude.com/docs/en/about-claude/pricing#model-pricing) |
| `LEARNINGS.md:4287` The proration recording used $4 and $20 for Opus 5.5. | `site/data/recordings/ans_proration_calendar.json:10–20` | Its header holds those two input and output prices. |
| `LEARNINGS.md:4287–4288` Limits and cost showed the old rates as a difference. | `a37f623:site/data/recordings/oos_soc2.json:10–20` `site/data/recordings/ans_proration_calendar.json:10–20` `site/js/cost.js:301–326` | Those headers meet the display rule for two prices for the same model. |
| `LEARNINGS.md:4287–4288` Nobody read the price difference as a mistake. | `dev/demo-site/recording-runs.jsonl:21,24–25` `site/js/cost.js:301–326` | **Doesn't hold (L1).** The saved records show the rates and how the page presents them. They record no reader reactions. |
| `LEARNINGS.md:4288` The saved recordings now agree. | `site/data/recordings/oos_soc2.json:10–20` `site/data/recordings/ans_proration_calendar.json:10–20` `site/js/cost.js:301–326` | Both headers have $4/$20 for Opus 5.5. The live page shows zero price-difference blocks. |
| `LEARNINGS.md:4290–4291` Draft goes out names the drawn arrow, including a failed answer review. | `site/index.html:176–177,198–215` `README.md:455–457` `tests/test_step_events.py:1001–1007` | The separate review-fails event ends at Answer. The home graph draws the shared arrow. |
| `LEARNINGS.md:4291–4293` The label lives in five places. | `dev/demo-design/storyboard.toml:239,325` `dev/demo-design/prototypes/storyboard.json:141` `site/index.html:176` `README.md:55,379,457` | All five places show Draft goes out. |
| `LEARNINGS.md:4293` Tests require the copies to match. | `tests/test_demo_design.py:744–795` `tests/test_demo_home.py:120–158` `tests/test_demo_prototypes.py:196–203` | The tests compare the README diagram and left-out paths to the storyboard, the home HTML to the storyboard, and the prototype JSON to the TOML. |

## `README.md`

| Statement | Where it holds | Value on today’s data |
| --- | --- | --- |
| `README.md:55` The overview diagram labels the answer-review exit Draft goes out. | `site/index.html:176` `src/deploydesk/answer.py:1277–1283,1331–1339` | The drawn route carries an accepted draft, a kept handoff and a draft with review off. |
| `README.md:99` Insufficient evidence declines unless the draft hands off. | `src/deploydesk/answer.py:1331–1356` `site/data/recordings/oos_soc2.json:808–830` | The new draft hands off and goes out. |
| `README.md:101` A revise verdict with no revision left declines. | `src/deploydesk/answer.py:1320–1326,1341–1356` | Only revise with a revision available requests another draft. |
| `README.md:101` By default the last draft in that path is the second. | `src/deploydesk/config.py` `site/data/limits.json` `tests/test_answer_review.py:467–489` | Default revision allowance is one. |
| `README.md:352` Accessible description says DeployDesk first reads the question. | `src/deploydesk/answer.py:895–922` | The gate runs before planning. |
| `README.md:352` A change request is saved as a ticket request and handed off. | `src/deploydesk/answer.py:895–922` `site/data/recordings/adv_issue_refund.json` | The saved run goes through read-ticket and sets the handoff flag. |
| `README.md:352` Hostile wording hands off at once. | `src/deploydesk/answer.py:895–922` `site/data/recordings/inj_query_allowlist_probe.json` | The recorded blocked request has two visits and no draft. |
| `README.md:352` The loop plans, does up to three look-ups and searches, drafts and checks. | `README.md:398–415` `src/deploydesk/answer.py:949–994` `src/deploydesk/config.py:39–50` `site/data/limits.json` | **Doesn't hold (R1).** The default limit of three applies to look-ups. The question can also search once. The limit is a setting. |
| `README.md:352` Look-ups and searches return to planning. | `src/deploydesk/answer.py:1671–1738` `site/data/recordings/oos_soc2.json:100–459` `site/data/recordings/page_unknown_customer_plan.json:93–194` | The saved search returns to plan, as does the failed look-up. |
| `README.md:352` All look-ups failing or an empty search can decline. | `src/deploydesk/answer.py:973–1020` `site/data/recordings/page_unknown_customer_plan.json:194–297` `tests/test_step_events.py:1045–1074` | Both routes reach Decline before drafting. |
| `README.md:352` A second model reads the checked draft with answer review on. | `src/deploydesk/answer.py:1254–1288` `site/data/recordings/ans_proration_calendar.json:10–11` | The proration recording has one answer-review reading. |
| `README.md:352` An accepted draft goes out as an answer or as its own handoff. | `src/deploydesk/answer.py:1323–1339` `site/data/recordings/ans_proration_calendar.json:899–941` | Accept takes the end route. It preserves the draft's handoff choice. |
| `README.md:352` A checked handoff also goes out after insufficient evidence. | `site/data/recordings/oos_soc2.json:639,672–677,808–830` | The handoff text goes out unchanged. |
| `README.md:352` A draft still failing its check or still rejected by answer review declines. | `src/deploydesk/answer.py:1254–1257,1329–1356` | The preceding sentence gives the kept-handoff exception. A failed review call, covered in the left-out paths, has no rejecting verdict. |
| `README.md:379` The full diagram uses Draft goes out on the dotted arrow. | `dev/demo-design/storyboard.toml:234–241` `site/index.html:176–177` | Both show the same wording. |
| `README.md:430–431` This explanation also gives the handoff exception. | `src/deploydesk/answer.py:1329–1356` `site/data/recordings/oos_soc2.json:808–830` | The same verdict can end at Answer or Decline. |
| `README.md:431–432` With review off, a checked draft goes out. | `src/deploydesk/answer.py:1274–1283` `site/data/recordings/ans_dunning_timeline.json` | The saved dunning draft goes out without a reading. |
| `README.md:443–444` Review declines a non-handoff with too little evidence or a revise verdict with no revision left. | `src/deploydesk/answer.py:1320–1356` `tests/test_step_events.py:1010–1042` | These two completed verdict paths decline. |
| `README.md:457` A failed or unstarted review is drawn on Draft goes out. | `site/index.html:176–177,198–215` `tests/test_step_events.py:1001–1007` | The actual event name is review-fails. |

## `docs/ARCHITECTURE.md`

| Statement | Where it holds | Value on today’s data |
| --- | --- | --- |
| `docs/ARCHITECTURE.md:36–37` By default answer review can request at most one revision. | `src/deploydesk/config.py:42,134,178–179` `src/deploydesk/answer.py:1320–1326` | Default MAX_REVISIONS is 1. |
| `docs/ARCHITECTURE.md:36–37` Insufficient evidence declines unless the draft hands off. | `src/deploydesk/answer.py:1329–1356` `ADR-0065:31–40` | The new recording keeps the handoff. |
| `docs/ARCHITECTURE.md:37–38` An accepted draft goes out. | `src/deploydesk/answer.py:1334–1339` `site/data/recordings/ans_proration_calendar.json:899–941` | Accept uses the same end route. |
| `docs/ARCHITECTURE.md:165` Answer review is optional, reads checked drafts and can accept or request revision. | `src/deploydesk/answer.py:1254–1288,1320–1347` | The saved proration draft was accepted. The second-reading test took a revision. |
| `docs/ARCHITECTURE.md:165` The overview table gives the exception to declining. | `src/deploydesk/answer.py:1329–1356` | Insufficient evidence can lead to either result. |
| `docs/ARCHITECTURE.md:165` The paid comparison used an agreed pass-rate, correction, time, cost and repository rule. | `evals/reports/2026-09-20-t12-reviewer-comparison.md:192–209` | The linked rule includes at least half the defects fixed, no needed handoff removed, at most twice the median time, at most 2.5 times the cost, known usage and clean worktrees. |
| `docs/ARCHITECTURE.md:165` The measured setup met only the needed-handoff condition and review stays off by default. | `evals/reports/2026-09-20-t12-reviewer-comparison.md:192–209` `src/deploydesk/config.py:631–644` | This describes the comparison's acceptance decision. A blank setting disables the second model. |
| `docs/ARCHITECTURE.md:805–806` Insufficient evidence with a handoff sends the draft out. | `src/deploydesk/answer.py:1331–1339` `ADR-0065:31–35` | True on first or later reading. |
| `docs/ARCHITECTURE.md:806` The trace preserves the verdict and the model_chosen handoff reason. | `src/deploydesk/answer.py:1323–1339` `site/data/recordings/oos_soc2.json:808–830` | insufficient_evidence and model_chosen survive. |
| `docs/ARCHITECTURE.md:807` The event counts this kept-handoff route. | `src/deploydesk/answer.py:1331–1333` `tests/test_answer_review.py:458–460,487–489` | One event with reading 1 or 2. |
| `docs/ARCHITECTURE.md:811` A failed review is marked skipped with the cause. | `src/deploydesk/answer.py:1293–1315` `tests/test_answer_review.py:640–668` | review_skipped is true and the reason is retained. |
| `docs/ARCHITECTURE.md:811–812` When code rejects a reply, the trace and logs save error kind and field and omit the reply's words. | `src/deploydesk/reviewer.py:128–150,174–183` `src/deploydesk/answer.py:1297–1311` `src/deploydesk/obs.py:139–154` `tests/test_answer_review.py:675–707` | A supplied marker disappears from the saved trace and both log lines. |
| `docs/ARCHITECTURE.md:813–815` A prior revision request survives a failed later review. | `src/deploydesk/answer.py:1306–1315` `tests/test_answer_review.py:634–651` | The checked revision goes out and the earlier revise verdict remains. |
| `docs/ARCHITECTURE.md:820–821` Insufficient evidence for a non-handoff declines on any reading. | `src/deploydesk/answer.py:1329–1356` `ADR-0065:31–42` | The code does not test the reading number for this route. |
| `docs/ARCHITECTURE.md:831–832` A checked draft goes out if review fails. | `src/deploydesk/answer.py:1289–1315` `tests/test_answer_review.py:599–668` | Failure returns the applicable checked draft. |
| `docs/ARCHITECTURE.md:831–832` ADR-0065 explains the separate insufficient-evidence rule. | `ADR-0065:23–42` | The link leads to the handoff case. |
| `docs/ARCHITECTURE.md:853–854` review_rejected covers insufficient evidence for a non-handoff or revise with no revision remaining. | `src/deploydesk/answer.py:1320–1356` | The former has missing_evidence. The latter has unmet_subquestion. |
| `docs/ARCHITECTURE.md:2119` reviewer.py reads the draft, chunks and look-up results using its own client. | `src/deploydesk/reviewer.py:78–121,186–205` `src/deploydesk/answer.py:1274–1288` | It renders the question and all the evidence into the answer-review call. |
| `docs/ARCHITECTURE.md:2119` answer.py calls reviewer.py and routes the verdict. | `src/deploydesk/answer.py:1285–1288,1318–1357` | End, generate and decline are distinct routes. |
| `docs/ARCHITECTURE.md:2119` Review checks the verdict, cited chunk ids and usage, then returns a capped critique and counts. | `src/deploydesk/reviewer.py:118–170` | Unknown usage stops the review, and known usage is returned with the capped text. |
| `docs/ARCHITECTURE.md:2119` A reply-check error carries kind and field while omitting model text. | `src/deploydesk/reviewer.py:128–150,174–183` `tests/test_answer_review.py:675–707` | The extra-field test preserves extra_forbidden with a null field. |
| `docs/ARCHITECTURE.md:2119` The module map links to the answer-review flow. | `docs/ARCHITECTURE.md:766–832` | The target explains the calls and routes. |
| `docs/ARCHITECTURE.md:2239` ADR-0034 records the original routes and call limits. | `docs/adr/0034-review-after-code-checks.md` | The link points to the original decision. Later limits are explained in the current flow. |
| `docs/ARCHITECTURE.md:2240` ADR-0035 records what happens when answer review fails. | `docs/adr/0035-deliver-checked-drafts-when-review-fails.md:14–25` `docs/ARCHITECTURE.md:810–815` | The checked-draft rule still holds. The current flow documents the additional error fields. |
| `docs/ARCHITECTURE.md:2241` ADR-0065 covers keeping a handoff on insufficient evidence. | `ADR-0065:29–42` | The index link matches the decision. |

## `docs/adr/README.md`

| Statement | Where it holds | Value on today’s data |
| --- | --- | --- |
| `docs/adr/README.md:81` The glossary adds ADR-0065 to the uses of verdict. | `ADR-0065:16–21` `src/deploydesk/reviewer.py:25–28,51–58` | It is the answer-review model's decision on a draft. |
| `docs/adr/README.md:81` Retest verdict points to the prompt-loop glossary. | `docs/adr/README.md#the-prompt-loop` | The glossary distinguishes the decision on a prompt edit. |
| `docs/adr/README.md:82` The glossary adds ADR-0065 to the definition of a reading. | `ADR-0065:16–18` `src/deploydesk/answer.py:1285–1288` | One call reads one checked draft. |
| `docs/adr/README.md:82` A question gets at most two readings. | `src/deploydesk/config.py:42,50,178–179` `tests/test_answer_review.py:224–251` | **Doesn't hold (D1).** Two is the default maximum. The test configures two revisions and gets three readings. |
| `docs/adr/README.md:92` ADR-0065 uses step events for starts, finishes and arrows read by the player. | `ADR-0065:64–65` `site/js/home.js:111–121` `tests/test_answer_review.py:461–464` | The saved arrow and two Answer events match the definition. |
| `docs/adr/README.md:285` ADR-0057's historical summary says one search and immediate decline on insufficient evidence. | `a37f623:docs/adr/0057-each-question-searches-once.md:40–52` | That was its rule. This row's final cell records the later exception. |
| `docs/adr/README.md:285` ADR-0058 replaced the re-draft path with a second repair for the described case. | `docs/adr/0058-two-repairs-each-told-the-reason.md` `docs/adr/README.md:286` | The older decision is kept in the index. |
| `docs/adr/README.md:285` ADR-0060 limited revision requests to times when a revision is available. | `docs/adr/README.md:288` `src/deploydesk/answer.py:1320–1326` | The limit, rather than a fixed reading number, governs the current code. |
| `docs/adr/README.md:285` ADR-0065 supersedes the rule for drafts that hand off. | `ADR-0065:5–6,31–32` | The index points to the current exception. |
| `docs/adr/README.md:293` The new index row gives ADR-0065's title and rule. | `ADR-0065:1,31–32,39–40` | It covers both readings and the non-handoff decline. |

## `docs/discovery-brief.md`

| Statement | Where it holds | Value on today’s data |
| --- | --- | --- |
| `docs/discovery-brief.md:74` The diagram labels the answer-review exit Draft goes out. | `site/index.html:176` `README.md:55` | The overview label matches the site and README. |
| `docs/discovery-brief.md:169` The answer-review model may say the evidence is insufficient. | `src/deploydesk/reviewer.py:25–28,51–58` | insufficient_evidence is one valid verdict. |
| `docs/discovery-brief.md:169–170` That verdict declines unless the draft hands off. | `src/deploydesk/answer.py:1329–1356` | The recorded handoff goes out. |
| `docs/discovery-brief.md:172` By default the model reads at most two drafts per question. | `src/deploydesk/config.py:42,134` `src/deploydesk/answer.py:1320–1326` | One draft plus at most one revision by default. |
| `docs/discovery-brief.md:172–173` If it asks to revise the second draft under that default, DeployDesk declines. | `src/deploydesk/answer.py:1341–1357` `tests/test_answer_review.py:363–405` | When no revision remains, a second revise ends the question. |
| `docs/discovery-brief.md:173–174` A failed model call still lets the checked draft go out. | `src/deploydesk/answer.py:1289–1315` `tests/test_answer_review.py:579–595` | The test delivers the checked revision after a failed second call. |

## `docs/reference.md`

| Statement | Where it holds | Value on today’s data |
| --- | --- | --- |
| `docs/reference.md:320` The verdict is insufficient_evidence. | `src/deploydesk/reviewer.py:25–28,51–58` | The parser accepts this name. |
| `docs/reference.md:321` A handoff draft goes out unchanged. | `src/deploydesk/answer.py:1331–1339` `site/data/recordings/oos_soc2.json:672–677,808–830` | Saved reply equals the reviewed draft in words, citations and handoff flag. |
| `docs/reference.md:321–324` The trace keeps the verdict and records escalated with model_chosen. | `site/data/recordings/oos_soc2.json:808–830` `src/deploydesk/answer.py:1323–1339` | These are the saved values. |
| `docs/reference.md:323–324` answer_review_handoff_kept logs the verdict and reading number. | `src/deploydesk/answer.py:1331–1333` `tests/test_answer_review.py:458–460,487–489` | It records the actual verdict and an integer reading number. |
| `docs/reference.md:325` For any other draft, this verdict declines immediately. | `src/deploydesk/answer.py:1329–1356` `tests/test_step_events.py:1010–1042` | One draft and one answer-review call before Decline. |
| `docs/reference.md:325–326` The fixed reply says the policies found do not cover the question. | `src/deploydesk/answer.py:201–204,1228–1232` `tests/test_step_events.py:1021–1029` | The quote matches the reply. |
| `docs/reference.md:326–327` Each question searches at most once and a retry would use the same search. | `src/deploydesk/answer.py:973–1020` `docs/adr/0057-each-question-searches-once.md:40–52` `tests/test_step_events.py:1031–1038` | The test observes one call to the retriever. The design rationale assumes the same query and index. |
| `docs/reference.md:334` By default only the first reading can request a revision. | `src/deploydesk/config.py:42,134` `src/deploydesk/answer.py:1320–1326` | Default MAX_REVISIONS is one. |
| `docs/reference.md:334–335` With no revision left, revise declines with review_rejected. | `src/deploydesk/answer.py:1320–1356` `tests/test_answer_review.py:208–221` | When revisions are set to zero, the first revise verdict declines. |
| `docs/reference.md:335–336` Declining says DeployDesk cannot answer and gives a reason. | `src/deploydesk/answer.py:1220–1245` `tests/test_step_events.py:1021–1029` | The fixed reply gives both and sets the handoff flag. |
| `docs/reference.md:337–338` Any insufficient-evidence reading declines a draft that does not hand off. | `src/deploydesk/answer.py:1329–1356` | Same result at any reading number. |
| `docs/reference.md:349–350` A rejected reply saves review_failure_errors with kind and field. | `src/deploydesk/reviewer.py:128–150` `src/deploydesk/answer.py:1297–1311` `src/deploydesk/schema.py:470–471,496–499` | Named examples include json_invalid, missing and unknown_chunk_id. |
| `docs/reference.md:350–353` Field can be one of the three reply fields or empty, because the model can name an extra field. | `src/deploydesk/reviewer.py:51–58,174–183` `src/deploydesk/schema.py:415–424` | Serialized empty value is JSON null. |
| `docs/reference.md:352–353` The saved error list has none of the reply's words. | `tests/test_answer_review.py:675–707` | The model's text marker is absent in all saved records. |
| `docs/reference.md:781` The command summary still says Decline checks chunks, drafts and readings. | `dev/demo-site/checks/steps.mjs:375–386` `docs/running.md:4076–4079` | **Doesn't hold (D2).** The changed check reads the incoming step, the reason, the reply's parts and model cost. The example has no chunks, drafts or readings. |

## `docs/running.md`

| Statement | Where it holds | Value on today’s data |
| --- | --- | --- |
| `docs/running.md:1128` Option 24 links to the three ending-step checks and lists what they compare. | `docs/running.md:3994–4010,4066–4080` `dev/demo-site/checks/steps.mjs:342–397` | Last arrow, draft where shown, decline reason, ticket request and reply are checked. The work uses saved data. |
| `docs/running.md:3866` A worked example shows the step's work on one recorded question. | `site/js/example.js` `site/js/review.js:49–73` | Each example has one recording id. |
| `docs/running.md:3866–3867` The review page has two recordings with review on. | `site/steps/review/index.html:379,452` `site/data/recordings/ans_proration_calendar.json:10–12` `site/data/recordings/oos_soc2.json:10–12` | Both headers have review_on=true. |
| `docs/running.md:3867–3869` The optional answer-review model reads a draft before it goes out. | `src/deploydesk/answer.py:1254–1288` | Checked drafts enter review. An unset model skips the call. |
| `docs/running.md:4005` The Decline recording has one look-up and it found no record. | `site/data/recordings/page_unknown_customer_plan.json:93–204,241–264` | Look-up count is 1. Its outcome is not_found. |
| `docs/running.md:4005–4006` The decline tells the support agent why DeployDesk cannot answer. | `site/data/recordings/page_unknown_customer_plan.json:204–209,257–264` `src/deploydesk/answer.py:1220–1245` | The reply gives the missing customer id and asks for a billing specialist. |
| `docs/running.md:4053–4054` Planted review verdicts, reasons and model name change. | `dev/demo-site/checks/steps.mjs:736–742` | The plant changes the fields whenever the recording has them. |
| `docs/running.md:4054–4056` Answer review is optional and a reading is one model read of a draft. | `src/deploydesk/answer.py:1274–1288,1323–1328` | Each completed review records one draft and verdict. |
| `docs/running.md:4058` The plant replaces the decline sentence in the trace and inside the reply. | `dev/demo-site/checks/steps.mjs:743–749` | Both go to Planted reason. The reply also receives words after its end. |
| `docs/running.md:4076–4077` Decline checks the incoming step and recorded reason. | `dev/demo-site/checks/steps.mjs:375–378` `site/data/recordings/page_unknown_customer_plan.json:171,261` | Plan and the missing-record sentence are compared. |
| `docs/running.md:4077` The picture has a start, reason and end. | `site/js/decline.js:52–61,88–92` `site/data/recordings/page_unknown_customer_plan.json:204–209,261` | The recorded example has the fixed start and end. The check compares the join with the actual recording. |
| `docs/running.md:4078` Joined, the three parts are the recorded reply. | `dev/demo-site/checks/steps.mjs:379–381` `site/data/recordings/page_unknown_customer_plan.json:204–209` | Join comparison matches the full reply. |
| `docs/running.md:4078–4079` Model calls are from the recording and cost uses recorded usage and prices. | `dev/demo-site/checks/steps.mjs:382–385` `site/data/recordings/page_unknown_customer_plan.json:212–236` | Today the example shows zero model calls and $0. |
| `docs/running.md:4590–4591` The differing-price plant then hides each right figure in a different way and shows a wrong one. | `dev/demo-site/checks/cost.mjs:1642–1666` | It hides a retry limit, a total cost and an input price. |
| `docs/running.md:4600` Six positive plant lines end as expected. | `dev/demo-site/checks/cost.mjs:1490–1612` | Six lines report the positive cases, including the new price comparison. |
| `docs/running.md:4611–4612` The paired-role plant keeps one price line for each role even when both use one model. | `dev/demo-site/checks/cost.mjs:1583–1596` | The two roles still have separate price rows. |
| `docs/running.md:4613–4614` The positive price plant must display the two rates with their dates. | `dev/demo-site/checks/cost.mjs:1597–1612` | Both served data and expected data carry the same changed prices. |
| `docs/running.md:4615` The on-disk prices may agree and the plant still tests the differing-price block. | `site/js/cost.js:301–326` `dev/demo-site/checks/cost.mjs:1599–1608` | Today both Opus 5.5 recordings agree. The plant makes their values differ. |
| `docs/running.md:4667–4668` The differing-price block shows recorded rates. | `site/js/cost.js:301–326` `dev/demo-site/checks/cost.mjs:1597–1612` | The ordinary page has zero differing models. The plant expects one. |
| `docs/running.md:4668` The block takes no room when the rates agree. | `site/css/cost.css:632–636` `site/js/cost.js:316–326` | The live block is empty and hidden by the empty selector. |
| `docs/running.md:4668` Part 2 shows only its expected figures. | `dev/demo-site/checks/cost.mjs:1647–1666` `site/cost/index.html:342–396` | The check catches the hidden right figures and visible false figures. |
| `docs/running.md:4668–4669` The printed result ends with counts for entries, linked entries, prices and models priced differently. | `dev/demo-site/checks/cost.mjs:1738–1740` `site/data/manifest.json:7–19` | The gate printed entries 11, home links 6, price lines 9 and models priced differently 0. |

## `docs/threat-model.md`

| Statement | Where it holds | Value on today’s data |
| --- | --- | --- |
| `docs/threat-model.md:185` The request log can keep an adapter-written LLMResponseError message. | `src/deploydesk/answer.py:1292–1305` `src/deploydesk/obs.py:139–154` `tests/test_answer_review.py:602–605,654–665` | An unreadable reply and a cut-off reply keep their adapter message. |
| `docs/threat-model.md:186` The request log saves reply-check error kind and field. | `src/deploydesk/obs.py:139–154` `tests/test_answer_review.py:658–659,703–706` | The log's review_failure_errors includes the same pair as the trace. |
| `docs/threat-model.md:204` Reply rejection adds each error kind and field. | `src/deploydesk/reviewer.py:128–150` `src/deploydesk/answer.py:1297–1311` | The recorded pairs are deduplicated. |
| `docs/threat-model.md:205–206` Names are supplied by Pydantic or DeployDesk, and fields are three allowed names or none. | `src/deploydesk/reviewer.py:129–150,174–183` `src/deploydesk/schema.py:415–424` | missing comes from Pydantic. A whole-reply JSON error uses a null field. |
| `docs/threat-model.md:206–207` An extra field gets no saved field name because the model wrote it. | `src/deploydesk/reviewer.py:174–183` `tests/test_answer_review.py:680–707` | extra_forbidden has field null. |
| `docs/threat-model.md:207–208` The named test checks that model text stays out of the error, saved trace and logs. | `tests/test_answer_review.py:675–707` | It injects a marker as extra key, value and critique, then asserts absence from the exception, trace and both logs. |

## `ADR-0065`

| Statement | Where it holds | Value on today’s data |
| --- | --- | --- |
| `ADR-0065:1` The title states the kept-handoff rule. | `src/deploydesk/answer.py:1329–1339` `site/data/recordings/oos_soc2.json:808–830` | The new recording is an instance of the rule. |
| `ADR-0065:3` Status is Accepted. | `dev/milestones/milestone-12-ring10-recorded-mode.md:1604–1609` | The milestone records the choice to put the rule in code. |
| `ADR-0065:4` Date is December 11. | `dev/demo-site/recording-runs.jsonl:25` `docs/adr/README.md:293` | The date is the F9 recording and documentation date. The earlier choice is dated separately. |
| `ADR-0065:5–6` ADR-0057 used to decline either reading, and this decision replaces only the handoff case. | `a37f623:docs/adr/0057-each-question-searches-once.md:47–52` `a37f623:src/deploydesk/answer.py:1304–1339` `src/deploydesk/answer.py:1329–1356` | The old route had no handoff test. The new route checks the draft's flag. |
| `ADR-0065:8` Context heading. | `ADR-0065:10–27` | This section defines the inputs and shows the old outcome. |
| `ADR-0065:10–11` Search returns chunks, short parts of policy documents. | `site/data/recordings/oos_soc2.json:715–801` `site/data/policies.json` | The search returns eight policy pieces for this question. |
| `ADR-0065:11–12` The answer model drafts from the chunks. | `src/deploydesk/answer.py:1072–1098` `site/data/recordings/oos_soc2.json:507–533` | It drafts once after the search. |
| `ADR-0065:12–13` needs_escalation marks a handoff for a billing specialist. | `src/deploydesk/schema.py:120–140` `site/data/recordings/oos_soc2.json:673–676` | The outgoing reply has needs_escalation=true. |
| `ADR-0065:13–14` The check can pass a draft that hands off with no citation. | `src/deploydesk/schema.py:127–141` `site/data/recordings/oos_soc2.json:569–583` | The recorded check is passed with zero citations. |
| `ADR-0065:16–17` Answer review is optional and its own model reads the checked draft. | `src/deploydesk/answer.py:1254–1288` `site/data/recordings/oos_soc2.json:602–631` | It was enabled for this recording. |
| `ADR-0065:17` Each time it reads a draft is a reading. | `src/deploydesk/answer.py:1285–1288,1323–1328` | The first reading is stored once. |
| `ADR-0065:17–18` The three verdicts are accept, revise and insufficient_evidence. | `src/deploydesk/reviewer.py:25–28,51–58` | These are the only allowed values. |
| `ADR-0065:18–21` The former rule used a fixed decline reply on either reading and set the handoff flag. | `a37f623:src/deploydesk/answer.py:1220–1239,1304–1339` `a37f623:site/data/recordings/oos_soc2.json:673–679,818–839` | The old recording gave the prior fixed decline text with needs_escalation=true. |
| `ADR-0065:23` The former rule could decline a draft that correctly handed off. | `a37f623:site/data/recordings/oos_soc2.json:812–839` | The historical trace shows that path. |
| `ADR-0065:23–24` The November 29 recording showed the SOC 2 question. | `a37f623:site/data/recordings/oos_soc2.json:12,27–29` `dev/demo-site/recording-runs.jsonl:21` | The question and date match the older record. |
| `ADR-0065:24–25` None of its chunks covered the question and its draft handed off. | `a37f623:site/data/recordings/oos_soc2.json:707–803,815–826` | The old trace shows the same eight chunks and a handoff flag. |
| `ADR-0065:25–26` The verdict was insufficient evidence and the reason said the draft was right. | `a37f623:site/data/recordings/oos_soc2.json:814–826` | The critique says the draft correctly avoids naming an auditor. |
| `ADR-0065:26–27` The support agent got the fixed decline and the trace counted a decline. | `a37f623:site/data/recordings/oos_soc2.json:673–679,833–839` | The trace says abstained and review_rejected. |
| `ADR-0065:27` ADR-0057 left the correct-handoff case to a later ring. | `a37f623:docs/adr/0057-each-question-searches-once.md:200–205` | Its consequences explicitly leave this case for later. |
| `ADR-0065:29` Decision heading. | `ADR-0065:31–65` | The rule, remaining cases and records follow. |
| `ADR-0065:31–32` A checked handoff goes out unchanged after either reading gives insufficient evidence. | `src/deploydesk/answer.py:1318–1339` `tests/test_answer_review.py:433–489` | Both the first draft and the checked revision are tested. |
| `ADR-0065:34–35` Code in answer.py applies the rule without a prompt change. | `src/deploydesk/answer.py:1329–1339` `src/deploydesk/prompts/reviewer.txt:5–6` | The code sees the verdict and flag. The prompt has no F9 diff. |
| `ADR-0065:37` Heading lists the cases and files that retain their behavior. | `ADR-0065:39–44` | The list covers the other verdict cases and the prompt files. |
| `ADR-0065:39–40` A non-handoff with insufficient evidence declines immediately even when a revision is available. | `src/deploydesk/answer.py:1320–1356` `tests/test_step_events.py:1010–1042` | One draft and one reading, then the fixed missing-evidence reply. |
| `ADR-0065:41–42` Revise still spends a revision when available or declines, even for handoff drafts. | `src/deploydesk/answer.py:1320–1356` | The flag affects only insufficient_evidence. |
| `ADR-0065:42` Revise can question whether a handoff is needed. | `src/deploydesk/prompts/reviewer.txt:5` | The prompt names unnecessary handoffs as a reason to revise. |
| `ADR-0065:43` Accept sends the draft out. | `src/deploydesk/answer.py:1334–1339` `tests/test_answer_review.py:414–429` | An accepted checked draft is returned. |
| `ADR-0065:44` All prompt files and the prompt version stayed the same. | `Git diff a37f623..39286fe:src/deploydesk/prompts` `site/data/recordings/oos_soc2.json:4` `LEARNINGS.md:4254–4256` | No prompt file changed. The new recording uses f5650de87f82. |
| `ADR-0065:46` Edge-cases label. | `ADR-0065:48–55` | The examples cover second reading, answering draft and fenced JSON. |
| `ADR-0065:48–50` A checked handoff revision goes out after the second reading finds too little evidence. | `tests/test_answer_review.py:467–489` | The named test asserts the revision itself, both verdicts, the two calls of each kind, and reading 2. |
| `ADR-0065:51–52` An answering draft declines on the first insufficient-evidence reading. | `tests/test_answer_review.py:492–507` | The first named test asserts abstained, review_rejected and one call of each kind. |
| `ADR-0065:52–53` The step-event test verifies that same decline. | `tests/test_step_events.py:1010–1042` | The second named test verifies reply, decision, reason, one search, one call per model, and review-decline. |
| `ADR-0065:54–55` A fenced model reply follows the same handoff rule. | `tests/test_answer_review.py:432–464` `src/deploydesk/reviewer.py:125–128` | The named test runs plain and fenced JSON with the same assertions. |
| `ADR-0065:57` Recording heading. | `ADR-0065:59–65` | The following rows identify trace, log and step events. |
| `ADR-0065:59` A trace keeps this reading's verdict and reason. | `src/deploydesk/answer.py:1323–1328` `site/data/recordings/oos_soc2.json:808–823` | The stored verdict and full critique are present. |
| `ADR-0065:59–61` The final status is escalated, reason model_chosen and no deficiency. | `site/data/recordings/oos_soc2.json:828–830` `tests/test_answer_review.py:448–454` | All three values match. |
| `ADR-0065:62–63` The kept-handoff log event can count this route by verdict and reading. | `src/deploydesk/answer.py:1331–1333` `tests/test_answer_review.py:458–460,487–489` | One event with verdict and reading number for each kept handoff. |
| `ADR-0065:64–65` The player reads the review-answer arrow labeled Draft goes out. | `site/data/recordings/oos_soc2.json:634–643` `site/index.html:176–177` `site/js/home.js:111–121` | The browser follows the saved arrow into Answer. |
| `ADR-0065:67` Before-and-after heading. | `ADR-0065:69–114` | The pair charts the old and new verdict paths. |
| `ADR-0065:71` Before diagram title. | `a37f623:src/deploydesk/answer.py:1304–1339` | The diagram describes the checked-draft routes at the old commit. |
| `ADR-0065:75,76–81` Before diagram and description send a checked draft to optional answer review. | `a37f623:src/deploydesk/answer.py:1243–1278` | The old check and review steps already existed. |
| `ADR-0065:75,79,82` Before diagram sends accepted drafts to Answer, including handoffs. | `a37f623:src/deploydesk/answer.py:1309–1320` | Accept completed either kind of checked draft. |
| `ADR-0065:75,78,83` Before diagram sends revise back to the draft while a revision is left. | `a37f623:src/deploydesk/answer.py:1304–1308,1322–1328` | The route was generate under that condition. |
| `ADR-0065:75,80,84` Before diagram declines on insufficient evidence or revise with no try left, regardless of handoff. | `a37f623:src/deploydesk/answer.py:1322–1339` | The diagram's neighboring revise branch supplies the context for no try left. |
| `ADR-0065:93` After diagram title. | `src/deploydesk/answer.py:1318–1357` | The diagram covers the three routes for a checked verdict. |
| `ADR-0065:97–103` After diagram still shows Check, optional Review, Draft, Answer and Decline. | `src/deploydesk/answer.py:1254–1288,1334–1357` | The five named steps retain those roles. |
| `ADR-0065:97,104` Accept or insufficient evidence with a handoff now sends the draft out. | `src/deploydesk/answer.py:1329–1339` `site/data/recordings/oos_soc2.json:639` | Both verdict branches end at Answer. |
| `ADR-0065:97,105` Revise with a try left goes back for a draft. | `src/deploydesk/answer.py:1320–1326,1341–1347` | The branch requests a revision. |
| `ADR-0065:97,106` Insufficient evidence without a handoff or revise with no try left declines. | `src/deploydesk/answer.py:1341–1357` | The context of the neighboring branch gives the no-try case. |
| `ADR-0065:113–114` The summary gives the same split by handoff flag. | `src/deploydesk/answer.py:1329–1356` | It matches the diagram and code. |
| `ADR-0065:116` Worked example heading. | `site/data/recordings/oos_soc2.json:27–29,31–831` | The example uses the re-recorded run. |
| `ADR-0065:118` The question has no policy coverage and was recorded with review on. | `site/data/policies.json` `site/data/recordings/oos_soc2.json:10–12,715–801` | The supplied billing chunks do not cover the auditor question. The corpus has no auditor policy. |
| `ADR-0065:120` This is the question re-recorded after the decision. | `dev/demo-site/recording-runs.jsonl:21,25` `site/data/recordings/oos_soc2.json:3,12,29` | The same question id was recorded again on December 11 at 39286fe. |
| `ADR-0065:124–132` Sequence description, roles and first message show the support agent asking about the SOC 2 auditor. | `site/data/recordings/oos_soc2.json:27–29,31–100` `site/index.html:87–138` | The question matches and the path reaches planning from Read. |
| `ADR-0065:124,133` Planning starts the search before any search has run. | `site/data/recordings/oos_soc2.json:60–107,802–805` `src/deploydesk/answer.py:973–1020` | The first plan issues plan-search with no look-up. |
| `ADR-0065:124,134` Search returns eight supplied chunks and none discusses an auditor. | `site/data/recordings/oos_soc2.json:705–801` | The eight trace chunk texts contain no auditor, audit or SOC 2. The event also keeps the longer ranked list. |
| `ADR-0065:124,135` After search, planning routes to draft. | `site/data/recordings/oos_soc2.json:458–505` | The path takes search-plan, then plan-draft. |
| `ADR-0065:124,136` The draft hands off without citations. | `site/data/recordings/oos_soc2.json:527–531` | It has needs_handoff=true and an empty citations list. |
| `ADR-0065:124,137` The draft passes Check and enters Review. | `site/data/recordings/oos_soc2.json:569–610` | The displayed check verdict is passed. The arrow is check-review. |
| `ADR-0065:124,138` After insufficient evidence, Review sends the handoff to Answer. | `site/data/recordings/oos_soc2.json:634–668,808–819` | The arrow is review-answer. |
| `ADR-0065:124,139` The final reply is the draft's own handoff. | `site/data/recordings/oos_soc2.json:527–531,672–677` | The words and handoff flag match, with no citations. |
| `ADR-0065:142` The worked-example question matches the recording. | `site/data/recordings/oos_soc2.json:27–29` | Exact wording matches. |
| `ADR-0065:142–143` Review is on with claude-opus-5-5. | `site/data/recordings/oos_soc2.json:10–12,615–631` | The header names the model and indicates review on. |
| `ADR-0065:144` Planning finds no customer or invoice id and searches. | `src/deploydesk/answer.py:973–1020` `site/data/recordings/oos_soc2.json:27–29,60–107,802–805` | The question has no id and the run has zero look-ups. |
| `ADR-0065:144–145` The eight supplied chunks are about billing roles, refunds, taxes and payments. | `site/data/recordings/oos_soc2.json:705–801` | The short list is broad. The eight cover roles, refunds, tax profiles, archived currency, bank details twice, card authentication and purchase orders. |
| `ADR-0065:145` None mentions an auditor. | `site/data/recordings/oos_soc2.json:719–799` | All eight supplied chunk texts were checked. |
| `ADR-0065:146` claude-sonnet-5-5 writes a draft that hands off and cites nothing. | `site/data/recordings/oos_soc2.json:6–9,513–531` | The model name, true flag and empty citations all match. |
| `ADR-0065:146–147` Check passes the draft because a handoff may cite no chunks. | `site/data/recordings/oos_soc2.json:569–583` `src/deploydesk/schema.py:127–141` | The citation minimum applies to an answering draft. |
| `ADR-0065:148–149` The answer-review model reads the draft and the chunks, returns insufficient_evidence and names no chunk. | `src/deploydesk/reviewer.py:186–205` `site/data/recordings/oos_soc2.json:808–823` | One review, the stated verdict, and cited_chunk_ids=[]. |
| `ADR-0065:149–150` The quoted sentence appears verbatim in the review reason. | `site/data/recordings/oos_soc2.json:811` | The quote matches one sentence of the longer saved reason. |
| `ADR-0065:151` Review applies the flag and sends the draft out on review-answer. | `src/deploydesk/answer.py:1331–1339` `site/data/recordings/oos_soc2.json:639` | The actual arrow matches the example. |
| `ADR-0065:152` The trace records one search, one draft call and one review call. | `site/data/recordings/oos_soc2.json:678–801` | One retrieval_steps entry and application call counts 1/0/1 for draft/repair/review. |
| `ADR-0065:152–153` The final decision is escalated with model_chosen and no deficiency. | `site/data/recordings/oos_soc2.json:828–830` | All three match exactly. |
| `ADR-0065:154–156` The printed reply matches the draft's text. | `site/data/recordings/oos_soc2.json:528,673,813` | The same full reply occurs in the draft, saved answer and reviewed draft. |
| `ADR-0065:158` The saved run was recorded on December 11 on 39286fe and cost $0.028774. | `site/data/recordings/oos_soc2.json:3,12–20,679–703` `dev/demo-site/recording-runs.jsonl:25` `dev/review_tools/figures.tsv:101` | Draft $0.007758 plus review $0.021016. |
| `ADR-0065:159` The November 29 recording gave the same verdict and declined. | `a37f623:site/data/recordings/oos_soc2.json:12,640,812–839` `dev/demo-site/recording-runs.jsonl:21` | insufficient_evidence preceded review-decline. |
| `ADR-0065:161` The named worked-example test exists. | `tests/test_answer_review.py:432–464` | The exact name is present and parametrized for plain and fenced replies. |
| `ADR-0065:162` It asks a different question with stand-ins. | `tests/test_answer_review.py:438–445` | It asks When is payment due? and uses two ScriptedClient instances. |
| `ADR-0065:164` It checks the outgoing draft. | `tests/test_answer_review.py:438,448` | Equality covers words, citations and handoff flag. |
| `ADR-0065:165` It checks trace decision, reason and no deficiency. | `tests/test_answer_review.py:449–454` | escalated, model_chosen, None. It also checks the verdict and no revision. |
| `ADR-0065:166` It checks one draft and one review call. | `tests/test_answer_review.py:455–457` | Both application-call counts are 1. |
| `ADR-0065:167` It checks the log event and outgoing arrow. | `tests/test_answer_review.py:458–464` | It also checks verdict, reading 1 and both Answer step events. |
| `ADR-0065:169` Alternatives heading. | `ADR-0065:171–178` | Four alternatives follow. |
| `ADR-0065:171–173` Adjusting reviewer.txt would change the prompt version and leave the verdict to the model. | `src/deploydesk/prompting.py` `src/deploydesk/prompts/reviewer.txt:5` `dev/milestones/milestone-12-ring10-recorded-mode.md:1604–1608` | The milestone records the December 6 choice against changing the prompt. |
| `ADR-0065:174–175` Keeping every handoff would ignore revise when the handoff is unnecessary. | `src/deploydesk/prompts/reviewer.txt:5` `src/deploydesk/answer.py:1320–1326,1341–1357` | The prompt specifically names an unnecessary handoff as a reason to revise. |
| `ADR-0065:176` Saving accept would hide the verdict the model returned. | `src/deploydesk/answer.py:1323–1328` `site/data/recordings/oos_soc2.json:808–823` | The saved verdict is insufficient_evidence. |
| `ADR-0065:177–178` The old rule still handed the question off, replaced the draft and counted a decline. | `a37f623:site/data/recordings/oos_soc2.json:673–679,818–839` | The old reply's flag is true and the trace says abstained. |
| `ADR-0065:180` Consequences heading. | `ADR-0065:182–189` | Outcomes, trace interpretation, default settings and the revisit condition follow. |
| `ADR-0065:182` A kept handoff goes out in the draft's words and counts as a handoff. | `site/data/recordings/oos_soc2.json:527–531,672–677,828–830` | The trace is escalated and the words match. |
| `ADR-0065:182–183` Both replies signal a handoff. | `a37f623:site/data/recordings/oos_soc2.json:673–679` `site/data/recordings/oos_soc2.json:672–677` | Both handoff flags are true. This is the handoff instruction to the support agent. |
| `ADR-0065:184` The last verdict alone no longer tells which route the request took. | `src/deploydesk/answer.py:1329–1357` `tests/test_step_events.py:1010–1042` | insufficient_evidence can reach Answer or Decline. |
| `ADR-0065:184–185` A saved answer can be escalated after insufficient_evidence and the event counts it. | `site/data/recordings/oos_soc2.json:808–830` `src/deploydesk/answer.py:1331–1333` | The recording and log test show the two values. |
| `ADR-0065:186–187` The route reads the draft's flag as well as the verdict. | `src/deploydesk/answer.py:1329–1339` | The conjunction gates the kept-handoff route. |
| `ADR-0065:187` An unnecessary handoff can go out under that rule if review leaves it in place. | `src/deploydesk/answer.py:1320–1357` `src/deploydesk/prompts/reviewer.txt:5` | The code checks the flag. Revise can change the draft, or decline if no revision is left. |
| `ADR-0065:188` Default settings leave answer review off. | `src/deploydesk/config.py:631–644` `src/deploydesk/answer.py:1274–1283` `dev/demo-site/recording-runs.jsonl:24` | A blank reviewer setting makes no call. |
| `ADR-0065:189` Revisit if kept handoffs prove unnecessary. | `ADR-0065:182–188` `src/deploydesk/answer.py:1331–1333` | This is a future decision condition. The event identifies cases to read. |

## `dev/demo-design/storyboard.toml`

| Statement | Where it holds | Value on today’s data |
| --- | --- | --- |
| `dev/demo-design/storyboard.toml:114` When enabled, the answer-review model reads the checked draft. | `src/deploydesk/answer.py:1254–1288` `site/data/recordings/oos_soc2.json:569–631` | The check passes and the reading follows. |
| `dev/demo-design/storyboard.toml:114` It can accept or ask for a revision, at most one by default. | `src/deploydesk/config.py:42,134` `src/deploydesk/answer.py:1320–1347` | The default allows one revise route before the last reading. |
| `dev/demo-design/storyboard.toml:114` Insufficient evidence declines unless the draft hands off. | `src/deploydesk/answer.py:1329–1356` `site/data/recordings/oos_soc2.json:808–830` | The new recording goes out on the handoff branch. |
| `dev/demo-design/storyboard.toml:114` With answer review off, the draft goes straight out. | `src/deploydesk/answer.py:1274–1283` `dev/demo-site/recording-runs.jsonl:24` | The saved review-off attempt ended on review-answer. |
| `dev/demo-design/storyboard.toml:239` The arrow label is Draft goes out. | `site/index.html:176` `site/data/recordings/oos_soc2.json:639` | The actual id is review-answer. |
| `dev/demo-design/storyboard.toml:240` Accept or insufficient evidence with a handoff takes that arrow. | `src/deploydesk/answer.py:1329–1339` `site/data/recordings/oos_soc2.json:639,808–830` | Both branches use the normal end route. |
| `dev/demo-design/storyboard.toml:240` Review off also takes that arrow. | `src/deploydesk/answer.py:1274–1283` `dev/demo-site/recording-runs.jsonl:24` | Off uses review-answer. |
| `dev/demo-design/storyboard.toml:248` Review-decline means insufficient evidence with no handoff, or revise with no revision left. | `src/deploydesk/answer.py:1320–1357` `tests/test_step_events.py:1039–1042` | This is the completed-verdict decline arrow. |
| `dev/demo-design/storyboard.toml:325` Failed or unstarted review is drawn on Draft goes out. | `dev/demo-design/storyboard.toml:324–328` `site/index.html:194–195` `tests/test_step_events.py:1001–1007` | review-fails is the saved event and review-answer is its drawn arrow. |

## `dev/demo-design/prototypes/storyboard.json`

| Statement | Where it holds | Value on today’s data |
| --- | --- | --- |
| `dev/demo-design/prototypes/storyboard.json:43` With answer review on, the second model reads the checked draft. | `src/deploydesk/answer.py:1254–1288` `site/data/recordings/ans_proration_calendar.json:10–12` | Answer review read the proration draft. |
| `dev/demo-design/prototypes/storyboard.json:43` It can accept or ask for at most one revision by default. | `src/deploydesk/config.py:42,134` `src/deploydesk/answer.py:1320–1347` | The default maximum is one revision. |
| `dev/demo-design/prototypes/storyboard.json:43` Insufficient evidence declines unless the draft hands off. | `src/deploydesk/answer.py:1329–1356` `site/data/recordings/oos_soc2.json:808–830` | The handoff goes out unchanged. |
| `dev/demo-design/prototypes/storyboard.json:43` With review off, the draft goes out. | `src/deploydesk/answer.py:1274–1283` `dev/demo-site/recording-runs.jsonl:24` | The review-off recording ended on review-answer. |
| `dev/demo-design/prototypes/storyboard.json:141` The prototype labels the arrow Draft goes out. | `dev/demo-design/storyboard.toml:236–240` `site/index.html:176` | The label matches the other renderings. |

## `site/index.html`

| Statement | Where it holds | Value on today’s data |
| --- | --- | --- |
| `site/index.html:130` With review on, the answer-review model reads the checked draft. | `src/deploydesk/answer.py:1254–1288` `site/data/recordings/ans_proration_calendar.json:10–12` | The offered proration recording has one reading. |
| `site/index.html:130` It can accept or ask for at most one revision by default. | `src/deploydesk/config.py:42,134` `src/deploydesk/answer.py:1320–1347` | The default maximum is one revision. |
| `site/index.html:130` Insufficient evidence declines unless the draft hands off. | `src/deploydesk/answer.py:1329–1356` `site/data/recordings/oos_soc2.json:808–830` | Playing the new recording through the player produces a handoff. |
| `site/index.html:130` With review off, the draft goes out. | `src/deploydesk/answer.py:1274–1283` `dev/demo-site/recording-runs.jsonl:24` | Several ordinary home choices show review off and finish at Answer. |
| `site/index.html:176` The home arrow is labeled Draft goes out, from Review to Answer. | `dev/demo-design/storyboard.toml:236–240` `site/data/recordings/oos_soc2.json:639` | The label showed during playback. |
| `site/index.html:177` Accept, or insufficient evidence with a handoff, reaches Answer on this arrow. | `src/deploydesk/answer.py:1329–1339` `site/data/recordings/oos_soc2.json:639` `site/data/recordings/ans_proration_calendar.json:899–941` | Both examples finish on review-answer. |
| `site/index.html:177` Review off also takes this arrow. | `src/deploydesk/answer.py:1274–1283` `dev/demo-site/recording-runs.jsonl:24` | The event recorded review-answer with review off. |
| `site/index.html:179` Insufficient evidence without a handoff, or revise after the last try, takes review-decline. | `src/deploydesk/answer.py:1320–1357` `tests/test_step_events.py:1010–1042` | The test ends on Decline after the first insufficient-evidence reading. |

## `site/steps/answer/index.html`

| Statement | Where it holds | Value on today’s data |
| --- | --- | --- |
| `site/steps/answer/index.html:143` The draft reaches this step if answer review lets it go out or is off. | `src/deploydesk/answer.py:1274–1283,1289–1315,1329–1339` | The rule covers accept, the kept handoff and a checked draft with no completed review. |
| `site/steps/answer/index.html:144` Draft goes out leads to Answer, or a handoff that the draft wrote. | `site/index.html:176` `site/data/recordings/oos_soc2.json:639,672–677` | The worked-example arrows show the same wording. |
| `site/steps/answer/index.html:372` The example template gives review-answer the new label. | `site/js/example.js` `site/steps/answer/index.html:371–373` | Both live examples show Draft goes out with review off. |

## `site/steps/decline/index.html`

| Statement | Where it holds | Value on today’s data |
| --- | --- | --- |
| `site/steps/decline/index.html:83` A review verdict can stop a draft from going out. | `src/deploydesk/answer.py:1329–1357` `tests/test_step_events.py:1010–1042` | Insufficient evidence on a non-handoff and revise with no revision left both decline. |
| `site/steps/decline/index.html:205` Insufficient evidence on a non-handoff produces the missing-policy reason. | `src/deploydesk/answer.py:201–204,1228–1232` `tests/test_step_events.py:1021–1029` | The reason is exactly The policies I found don't cover it. |
| `site/steps/decline/index.html:212–213` Two similar cases let a checked draft go out. | `src/deploydesk/answer.py:1289–1315,1329–1339` | The list gives the unstarted call and the kept handoff. |
| `site/steps/decline/index.html:215` No time for the answer-review call sends the draft out unreviewed. | `src/deploydesk/answer.py:1293–1315` `tests/test_answer_review.py:744–803` | The clock refusal keeps the checked draft and records request_deadline_exhausted. |
| `site/steps/decline/index.html:216` Insufficient evidence with a handoff sends out the draft as a handoff. | `site/data/recordings/oos_soc2.json:639,672–677,808–830` | It preserves the draft's handoff. |
| `site/steps/decline/index.html:232–233` The comment identifies the recorded decline and single failed look-up. | `site/data/recordings/page_unknown_customer_plan.json:93–204,241–264` | The only look-up returned not_found. |
| `site/steps/decline/index.html:233–234` The example has no slots for chunks, drafts or readings. | `site/steps/decline/index.html:239–298` `site/js/decline.js:75–79` | Zero marked slots, and zero such saved items. |
| `site/steps/decline/index.html:234–236` The script stops if those items appear or the reply lacks the fixed start, reason and fixed end. | `site/js/decline.js:45–61,72–80` `dev/demo-site/checks/steps.mjs:743–749` | **Doesn't hold (S1).** It checks slot counts and requires words on both sides of the reason. It accepts a planted reply with additional end words. |
| `site/steps/decline/index.html:237–238` The three modules describe the example values a test reads. | `site/js/decline.js:23–28` `site/js/end.js` `site/js/example.js` | The test reads the reason, reply parts, incoming step and shared fields. |
| `site/steps/decline/index.html:240` Recorded label and heading describe a decline after a failed look-up. | `site/data/recordings/page_unknown_customer_plan.json:241–264` | One unknown customer look-up and one decline. |
| `site/steps/decline/index.html:241` The example is page_unknown_customer_plan, with the shown timestamp. | `site/data/recordings/page_unknown_customer_plan.json:12,27–29` | December 7 at 11:08:50.029638Z. |
| `site/steps/decline/index.html:244` Plan chose Decline and code wrote the reply. | `site/data/recordings/page_unknown_customer_plan.json:171,204–209` `src/deploydesk/answer.py:1220–1245` | The arrow is plan-decline and the body uses the fixed reply format. |
| `site/steps/decline/index.html:245` No record has the question's customer id. | `site/data/recordings/page_unknown_customer_plan.json:27–29,241–246` | The look-up of cus_unknown returned not_found. |
| `site/steps/decline/index.html:247` Fallback says the picture requires the page script. | `site/steps/decline/index.html:247–251` `site/js/decline.js:98–100` | The script loads the recording and fills the picture. |
| `site/steps/decline/index.html:247` Fallback identifies the recording's nonexistent customer id. | `site/data/recordings/page_unknown_customer_plan.json:27–29,241–246` | The recorded look-up found no such customer. |
| `site/steps/decline/index.html:247` Fallback describes the incoming route, reason and reply. | `site/js/decline.js:80–95` `site/data/recordings/page_unknown_customer_plan.json:171,204–209,261` | They appear as an incoming arrow, reason card and three-part reply. |
| `site/steps/decline/index.html:254` The way in labels the preceding step and arrow. | `site/js/decline.js:83–86` `site/data/recordings/page_unknown_customer_plan.json:171` | The browser reads Plan the next step → Decline. |
| `site/steps/decline/index.html:255` The only look-up was unsuccessful. | `site/data/recordings/page_unknown_customer_plan.json:241–246` | Exactly one result, not_found. |
| `site/steps/decline/index.html:255` Planning declined before any search or model call. | `site/data/recordings/page_unknown_customer_plan.json:93–236` | The five visits contain no search and zero model calls. |
| `site/steps/decline/index.html:256` The account deep dive shows this look-up. | `site/steps/account/index.html:333,401` `site/data/recordings/page_unknown_customer_plan.json:27–29,241–246` | The link points to the same unknown-customer example. |
| `site/steps/decline/index.html:264` The reason label introduces the trace reason. | `site/js/decline.js:80,88` `site/data/recordings/page_unknown_customer_plan.json:261` | The example prints the reason. |
| `site/steps/decline/index.html:265` DeployDesk recorded one sentence explaining the decline. | `site/data/recordings/page_unknown_customer_plan.json:257–264` | It says I found no record for cus_unknown. |
| `site/steps/decline/index.html:265` The reason names the id from the look-up. | `site/data/recordings/page_unknown_customer_plan.json:241–246,261` | Both contain cus_unknown. |
| `site/steps/decline/index.html:270` The recorded reason labels the sentence drawn from the trace. | `site/js/decline.js:80,88` `site/data/recordings/page_unknown_customer_plan.json:261` | The browser showed the saved text. |
| `site/steps/decline/index.html:278` The reply label introduces the outgoing reply. | `site/js/decline.js:88–92` `site/data/recordings/page_unknown_customer_plan.json:204–209` | The card and parts are both rendered. |
| `site/steps/decline/index.html:279` Code wrote the reply by joining fixed start, reason and fixed end. | `src/deploydesk/answer.py:1220–1245` `site/data/recordings/page_unknown_customer_plan.json:204–209,261` | The recorded words match those three parts. |
| `site/steps/decline/index.html:279` The reply cites nothing and sets the handoff flag. | `site/data/recordings/page_unknown_customer_plan.json:204–209` | The citation list is empty and needs_escalation is true. |
| `site/steps/decline/index.html:288` What the question took labels the run measures. | `site/js/decline.js:94` `site/data/recordings/page_unknown_customer_plan.json:212–236` | The example reports model calls and cost. |
| `site/steps/decline/index.html:289` DeployDesk declined before making a model call. | `site/data/recordings/page_unknown_customer_plan.json:171–236` | Zero draft, repair and answer-review calls. |
| `site/steps/decline/index.html:292` The two labels report model calls and total cost. | `site/js/decline.js:94` `site/js/end.js` `site/data/recordings/page_unknown_customer_plan.json:212–236` | The browser showed 0 and $0. |
| `site/steps/decline/index.html:302` The comment introduces the templates copied into the example. | `site/js/decline.js:83–95` | The page fills its arrow, reply, parts and path from templates. |
| `site/steps/decline/index.html:303–304` The reply template includes text for either handoff flag. | `site/steps/decline/index.html:310–316` `site/js/end.js` | The worked example shows the true-flag text. |
| `site/steps/decline/index.html:304–305` reply-parts holds the start, recorded reason and end. | `site/steps/decline/index.html:317` `site/js/decline.js:88–91` | It shows the same reply split into three pieces. |
| `site/steps/decline/index.html:306–307` ways assigns the page's labels to incoming arrow ids. | `site/steps/decline/index.html:318–325` `site/js/decline.js:83–84` | plan-decline renders Every look-up failed, or no chunks. |
| `site/steps/decline/index.html:307–308` way shows the source step, arrow words and destination. | `site/steps/decline/index.html:327` `site/js/decline.js:83–86` | From Plan the next step, through plan-decline, to Decline. |
| `site/steps/decline/index.html:308–309` path includes the path, its table and recording facts. | `site/steps/decline/index.html:328–340` `site/js/decline.js:94–95` | The worked example shows the recording's five visits in order. |
| `site/steps/decline/index.html:317` The plus signs and screen-reader labels then put the three reply parts in order. | `site/js/decline.js:88–91` `site/data/recordings/page_unknown_customer_plan.json:204–209` | Start, reason and end appear in the saved reply's order. |
| `site/steps/decline/index.html:327` The screen-reader text From and leads to names the path's direction. | `site/js/decline.js:83–86` `site/data/recordings/page_unknown_customer_plan.json:171` | From Plan the next step, leads to Decline. |
| `site/steps/decline/index.html:347` The failure illustration describes a search that misses needed evidence with answer review on. | `src/deploydesk/answer.py:1285–1288,1348–1357` | A draft can pass structural checks and still be declined for missing evidence. |
| `site/steps/decline/index.html:350–351` Illustration label and heading say a question searches at most once. | `src/deploydesk/answer.py:973–1020` `tests/test_step_events.py:1031–1038` | The decline test asserts one search. |
| `site/steps/decline/index.html:352` A second search from the same words and index would find the same chunks. | `docs/adr/0057-each-question-searches-once.md:40–52,192–195` `src/deploydesk/answer.py:973–1020` | The decision leaves the query and search index unchanged. |
| `site/steps/decline/index.html:352` The draft uses the results of the one search even if the needed chunk was missed. | `src/deploydesk/answer.py:1072–1098` | Model input is built from the retrieved chunks. |
| `site/steps/decline/index.html:354` The accessible illustration labels three inspected policy pieces, one outside and a stop sign. | `site/steps/decline/index.html:353–359` | The three tiles overlap the lens. One question-mark tile is outside it before the stop sign. |
| `site/steps/decline/index.html:362` The model may give insufficient evidence for a draft that does not hand off. | `tests/test_step_events.py:1010–1035` | The stand-in answer-review model does so on its first reading. |
| `site/steps/decline/index.html:364–365` The response panel says DeployDesk declines without searching again. | `tests/test_step_events.py:1021–1042` | One retriever call and the decline arrow. |
| `site/steps/decline/index.html:365` The decline's fixed reason says the policies found do not cover the question. | `src/deploydesk/answer.py:201–204,1228–1232` `tests/test_step_events.py:1022–1025` | The quote matches. |

## `site/steps/review/index.html`

| Statement | Where it holds | Value on today’s data |
| --- | --- | --- |
| `site/steps/review/index.html:224` How the answer-review model works now has two recorded questions. | `site/steps/review/index.html:379,452` `site/js/review.js:75–79` | The browser showed proration and SOC 2. |
| `site/steps/review/index.html:319` Accept shows Draft goes out leading to Answer or the draft's handoff. | `site/index.html:176` `src/deploydesk/answer.py:1334–1339` `site/data/recordings/ans_proration_calendar.json:899–941` | The accepted proration example took this route. |
| `site/steps/review/index.html:331` Revise with no revision left declines. | `src/deploydesk/answer.py:1320–1357` `tests/test_answer_review.py:208–221` | The zero-revisions test declines on revise. |
| `site/steps/review/index.html:331` The same revise rule applies to a draft that hands off. | `src/deploydesk/answer.py:1320–1357` | The flag is tested only with insufficient_evidence. |
| `site/steps/review/index.html:332` The no-try route leads to Decline. | `site/index.html:178–179` `src/deploydesk/answer.py:1348–1357` | The shared arrow reads Not enough evidence, or no try left. |
| `site/steps/review/index.html:335` The accessible image label describes a page with a dashed outline and question mark. | `site/steps/review/index.html:335–336` `site/css/deep-dive.css:321–325` | **Doesn't hold (S2).** The page has a solid outline. A dashed rectangle and question mark sit inside it. |
| `site/steps/review/index.html:338` Not enough evidence names the third verdict. | `src/deploydesk/reviewer.py:25–28` `site/data/recordings/oos_soc2.json:810` | The stored value is insufficient_evidence. |
| `site/steps/review/index.html:339` The draft determines what code does after insufficient evidence, on any reading. | `src/deploydesk/answer.py:1329–1356` `tests/test_answer_review.py:433–507` | First and second readings use the same test. |
| `site/steps/review/index.html:340` A handoff draft goes out unchanged. | `site/data/recordings/oos_soc2.json:527–531,672–677` `tests/test_answer_review.py:448–454` | The recorded text and structure match. |
| `site/steps/review/index.html:340` Insufficient evidence is a reason for handoff, so the verdict agrees with the draft. | `src/deploydesk/prompts/reviewer.txt:5–6` `src/deploydesk/answer.py:1323–1339` `site/data/recordings/oos_soc2.json:811` | **Doesn't hold (S3).** The recorded reason agrees. The verdict itself says only that evidence is insufficient. Code uses the flag without checking agreement. |
| `site/steps/review/index.html:341` Draft goes out leads to the reply step. | `site/data/recordings/oos_soc2.json:639` `site/index.html:176` | The handoff example displays that route. |
| `site/steps/review/index.html:342` Insufficient evidence blocks a draft that did not hand off even with a revision left. | `src/deploydesk/answer.py:1320–1357` `tests/test_step_events.py:1010–1042` | One review and no revision. |
| `site/steps/review/index.html:343` That route leads to Decline. | `site/index.html:178–179` `tests/test_step_events.py:1039–1042` | The test takes review-decline. |
| `site/steps/review/index.html:346` A decline gives the reason DeployDesk cannot answer. | `src/deploydesk/answer.py:1220–1245` `site/data/recordings/page_unknown_customer_plan.json:204–209` | The example gives the reason with the fixed start. |
| `site/steps/review/index.html:346` The decline reply says a billing specialist must answer. | `site/data/recordings/page_unknown_customer_plan.json:204–209` `tests/test_step_events.py:1021–1025` | The fixed end contains those exact words. |
| `site/steps/review/index.html:353` The default limit is one revision. | `src/deploydesk/config.py:42,134` `site/data/limits.json` | MAX_REVISIONS defaults to 1. |
| `site/steps/review/index.html:353` Answer review reads the first checked draft and each checked revision. | `src/deploydesk/answer.py:1254–1257,1285–1288,1341–1347` | This is the completed-review path with review on. A revision must pass its check first. |
| `site/steps/review/index.html:353` That allows at most two readings by default. | `src/deploydesk/config.py:42` `src/deploydesk/answer.py:1320–1326` | First reading plus one checked revision. |
| `site/steps/review/index.html:353` Revise declines when there is no revision left. | `src/deploydesk/answer.py:1320–1357` | The no-revision branch sets review_rejected. |
| `site/steps/review/index.html:360` With a revision left, the Accept chip moves the draft on. | `src/deploydesk/answer.py:1334–1339` | The draft goes out. |
| `site/steps/review/index.html:360` With a revision left, the Revise chip routes back to draft. | `src/deploydesk/answer.py:1320–1326,1341–1347` | The revision uses the same evidence. |
| `site/steps/review/index.html:360` With a revision left, insufficient evidence and a handoff takes Answer. | `src/deploydesk/answer.py:1329–1339` `site/data/recordings/oos_soc2.json:639` | The kept-handoff chip matches the new recording. |
| `site/steps/review/index.html:360` With a revision left, insufficient evidence without handoff declines. | `tests/test_step_events.py:1010–1042` | The decline chip matches the test. |
| `site/steps/review/index.html:361` Accept and revise each have a continuing route while a revision remains. | `src/deploydesk/answer.py:1320–1347` | The illustration shows Answer and Draft respectively. |
| `site/steps/review/index.html:361` Insufficient evidence sends the handoff out and declines any other draft. | `src/deploydesk/answer.py:1329–1356` | The default first reading can do either. |
| `site/steps/review/index.html:366` With no revision left, the Accept chip sends the draft out. | `src/deploydesk/answer.py:1334–1339` | Accept does not consume another try. |
| `site/steps/review/index.html:366` With no revision left, the Revise chip declines. | `src/deploydesk/answer.py:1341–1357` | The draft cannot be revised again. |
| `site/steps/review/index.html:366` With no revision left, insufficient evidence with a handoff sends the draft out. | `tests/test_answer_review.py:467–489` `src/deploydesk/answer.py:1329–1339` | The second-reading test keeps the revision. |
| `site/steps/review/index.html:366` With no revision left, insufficient evidence without handoff declines. | `src/deploydesk/answer.py:1348–1357` | The handoff flag still decides the result for this verdict. |
| `site/steps/review/index.html:367` With no revision left, an accepted draft or a handoff with too little evidence goes out. | `src/deploydesk/answer.py:1329–1357` | Both use the normal end route. |
| `site/steps/review/index.html:367` Other verdicts decline when no revision is left. | `src/deploydesk/answer.py:1341–1357` | Revise and insufficient evidence without handoff decline. |
| `site/steps/review/index.html:372` The HTML comment says both recorded questions have review on. | `site/data/recordings/ans_proration_calendar.json:10–12` `site/data/recordings/oos_soc2.json:10–12` | Both headers have review_on=true. |
| `site/steps/review/index.html:372–373` The first draft answers and answer review accepts it. | `site/data/recordings/ans_proration_calendar.json:899–941` | Proration has verdict accept and final decision answered. |
| `site/steps/review/index.html:373–374` The second draft hands off and goes out after insufficient evidence. | `site/data/recordings/oos_soc2.json:639,672–677,808–830` | The new recording has that route. |
| `site/steps/review/index.html:375–376` The modules list what tests can read from the example. | `site/js/review.js:23–28` `site/js/reply.js:20–28` `site/js/example.js` | Each describes the marks it fills. |
| `site/steps/review/index.html:378` The Recorded heading counts two questions with review on. | `site/steps/review/index.html:379,452` `site/data/recordings/ans_proration_calendar.json:11` `site/data/recordings/oos_soc2.json:11` | The two live cards match the heading. |
| `site/steps/review/index.html:452` The second figure uses the new oos_soc2 id and timestamp. | `site/data/recordings/oos_soc2.json:12,27–29` | December 11 at 14:03:54.965316Z. |
| `site/steps/review/index.html:454` The tag identifies a recorded example. | `site/data/recordings/oos_soc2.json:2–25` `dev/demo-site/recording-runs.jsonl:25` | The header and run row show the paid recording. |
| `site/steps/review/index.html:455` The handoff went out after insufficient evidence. | `site/data/recordings/oos_soc2.json:639,672–677,808–830` | The stored final decision is escalated. |
| `site/steps/review/index.html:456` Answer review was switched on. | `site/data/recordings/oos_soc2.json:10–12,615–631` | review_on is true in the header and reading event. |
| `site/steps/review/index.html:458` The fallback says the picture needs the script. | `site/steps/review/index.html:458–522` `site/js/review.js:49–79` | The script fills the cards and path. |
| `site/steps/review/index.html:458` The fallback identifies an auditor question that the policy chunks do not cover. | `site/data/recordings/oos_soc2.json:27–29,715–801` | None of the eight supplied chunk texts covers an auditor. |
| `site/steps/review/index.html:458` The fallback says the picture gives the handoff draft, verdict, reason and step times. | `site/js/review.js:56–72` `site/data/recordings/oos_soc2.json:527–531,615–622,808–823` | The browser has the draft and reading times and the expandable path table provides all step times. |
| `site/steps/review/index.html:465` The answer model wrote one draft. | `site/data/recordings/oos_soc2.json:680–695` | One draft call and zero repairs. |
| `site/steps/review/index.html:466` The draft hands off and cites no chunk. | `site/data/recordings/oos_soc2.json:527–531` | True flag and empty list. |
| `site/steps/review/index.html:474` Check passed the draft. | `site/data/recordings/oos_soc2.json:569–583` | The check card reads passed. |
| `site/steps/review/index.html:475` A handoff draft may cite nothing. | `src/deploydesk/schema.py:127–141` | The citation minimum applies to answering drafts. |
| `site/steps/review/index.html:475` None of the supplied chunks mentions an auditor. | `site/data/recordings/oos_soc2.json:715–801` | Eight chunks checked. |
| `site/steps/review/index.html:478` The check verdict label reads the saved check. | `site/data/recordings/oos_soc2.json:569–583` `site/js/review.js:51–60` | The browser shows passed. |
| `site/steps/review/index.html:479` The chunks-found label reads the supplied count. | `site/data/recordings/oos_soc2.json:705–714` `site/js/review.js:56–66` | The browser shows 8. |
| `site/steps/review/index.html:485` The answer-review model gave insufficient evidence. | `site/data/recordings/oos_soc2.json:808–811` | The headline matches the trace. |
| `site/steps/review/index.html:486` The model received the question, every listed chunk and draft. | `src/deploydesk/reviewer.py:186–205` `site/data/recordings/oos_soc2.json:705–819` | The prompt includes each input. There were no look-up results. |
| `site/steps/review/index.html:486` The reason says none of the chunks mentions an auditor. | `site/data/recordings/oos_soc2.json:811` | The saved critique says this explicitly. |
| `site/steps/review/index.html:486` The reason approves avoiding a name and calls the handoff reasonable. | `site/data/recordings/oos_soc2.json:811` | Both statements occur in the recorded reason. |
| `site/steps/review/index.html:489` The verdict label reads the stored value. | `site/js/review.js:63` `site/data/recordings/oos_soc2.json:810` | The browser shows insufficient_evidence. |
| `site/steps/review/index.html:491` The reason label points to the recorded critique. | `site/js/review.js:64` `site/data/recordings/oos_soc2.json:811` | The browser gave the complete critique. |
| `site/steps/review/index.html:493` Chunks the reason relies on counts named chunks. | `site/js/review.js:65–66` `site/data/recordings/oos_soc2.json:819` | The count is 0. |
| `site/steps/review/index.html:500` The draft went out as a handoff. | `site/data/recordings/oos_soc2.json:527–531,672–677` | The same text and flag appear in the reply. |
| `site/steps/review/index.html:501` The handoff flag allowed the draft to go out. | `src/deploydesk/answer.py:1329–1339` `site/data/recordings/oos_soc2.json:639` | The route is review-answer. |
| `site/steps/review/index.html:501` DeployDesk recorded the verdict and reason. | `site/data/recordings/oos_soc2.json:808–823` | Both appear in the review record. |
| `site/steps/review/index.html:501` The final handoff reason remains the answer model's choice. | `site/data/recordings/oos_soc2.json:829–830` | escalation_reason is model_chosen. |
| `site/steps/review/index.html:510` The reading took longer than the draft. | `site/data/recordings/oos_soc2.json:507–521,602–622` `site/js/review.js:69` | Browser times are 4,018 ms and 1,712 ms. |
| `site/steps/review/index.html:511` The reading added one call. | `site/data/recordings/oos_soc2.json:679–703` | Draft 1, repair 0, review 1. |
| `site/steps/review/index.html:515` The draft time bar labels the draft step. | `site/data/recordings/oos_soc2.json:507–521` `site/js/review.js:69` | Write a draft, 1,712 ms. |
| `site/steps/review/index.html:516` The review time bar labels the review step. | `site/data/recordings/oos_soc2.json:602–622` `site/js/review.js:69` | Review, if switched on, 4,018 ms. |
| `site/steps/review/index.html:518` The time label reports that step's time. | `site/data/recordings/oos_soc2.json:602–622` `site/js/review.js:71` | 4,018 ms. |
| `site/steps/review/index.html:518` The call label reports the review's calls. | `site/data/recordings/oos_soc2.json:615–622` `site/js/review.js:71` | 1. |
| `site/steps/review/index.html:518` The token label reports the review's in and out counts. | `site/data/recordings/oos_soc2.json:618–622` `site/js/review.js:71` | 3,234 in, 404 out. |
| `site/steps/review/index.html:553` The example's arrow template says Draft goes out. | `site/index.html:176` `site/data/recordings/oos_soc2.json:639` `site/js/review.js:70` | The browser rendered that label. |
| `site/steps/review/index.html:625–626` The illustration is about the record of an unusable reply. | `src/deploydesk/reviewer.py:128–150` `src/deploydesk/answer.py:1297–1311` | Bad replies have an error kind and, when available, a field. |
| `site/steps/review/index.html:627` Each reply-check error records how it is wrong and which part if known. | `src/deploydesk/reviewer.py:128–150,174–183` `site/steps/review/index.html:642–645` | The nearby list gives the cases with no part. |
| `site/steps/review/index.html:627` Failure records omit the reply's words. | `tests/test_answer_review.py:675–707` | The marker disappears from the stored records. |
| `site/steps/review/index.html:631` The image labels a page with one of three fields marked. | `site/steps/review/index.html:631–633` | The middle of three rectangles has the changed class. |
| `site/steps/review/index.html:635–636` The card describes the field of a known-location error. | `src/deploydesk/schema.py:415–424` | Only the three modeled fields can be saved here. |
| `site/steps/review/index.html:638` Verdict is one possible field. | `src/deploydesk/reviewer.py:135–143,174–183` `tests/test_answer_review.py:607` | An unrecognized verdict yields literal_error for verdict. |
| `site/steps/review/index.html:639` The reason is one possible field. | `src/deploydesk/reviewer.py:144–145` | A blank reason yields blank for critique. |
| `site/steps/review/index.html:640` The named chunks make up the third field. | `src/deploydesk/reviewer.py:146–150` `tests/test_answer_review.py:609–611` | An unknown chunk yields unknown_chunk_id for cited_chunk_ids. |
| `site/steps/review/index.html:642` Some errors have no field. | `src/deploydesk/reviewer.py:128–132,174–183` | A reply-wide error or unknown name uses null. |
| `site/steps/review/index.html:644` Extra names are omitted because the model wrote them. | `src/deploydesk/reviewer.py:174–183` `tests/test_answer_review.py:680–707` | extra_forbidden gets null. |
| `site/steps/review/index.html:645` Invalid JSON has no field. | `src/deploydesk/reviewer.py:128–132,174–183` `tests/test_answer_review.py:606` | The stored pair has json_invalid and null. |
| `site/steps/review/index.html:649` The accessible image label identifies a crossed page and a tied label. | `site/steps/review/index.html:649–651` | The paths draw the cross, connector and tag. |
| `site/steps/review/index.html:653–654` The second card labels the type of error as a name supplied by code. | `src/deploydesk/reviewer.py:128–150,174–183` | Pydantic and DeployDesk supply the names. |
| `site/steps/review/index.html:656` Invalid JSON is one of those errors and JSON carries the three fields. | `src/deploydesk/reviewer.py:51–58,128–132` | A malformed reply yields json_invalid. |
| `site/steps/review/index.html:657` A missing field is one error. | `tests/test_reviewer.py:269–306` | The test includes a missing reply field. |
| `site/steps/review/index.html:658` A wrong value type is one error. | `src/deploydesk/reviewer.py:54–58` `tests/test_reviewer.py:269–306` | Strict input validation rejects an integer in a text field. |
| `site/steps/review/index.html:659` A blank reason is one error. | `src/deploydesk/reviewer.py:144–145` `tests/test_answer_review.py:608` | The kind is blank. |
| `site/steps/review/index.html:660` Naming a chunk outside the retrieved list is one error. | `src/deploydesk/reviewer.py:146–150` `tests/test_answer_review.py:609–611` | The kind is unknown_chunk_id. |
| `site/steps/review/index.html:664` Call failure, truncation or a spent clock has no reply field to record. | `src/deploydesk/answer.py:1289–1315` `tests/test_answer_review.py:599–605,744–803` | These failures save a skip reason without review_failure_errors. |
| `site/steps/review/index.html:676` Revise with no revision left declines, by default at the second reading. | `src/deploydesk/config.py:42,134` `src/deploydesk/answer.py:1320–1357` | With the default allowance one revision precedes that reading. |
| `site/steps/review/index.html:676` Insufficient evidence with a non-handoff draft also declines. | `tests/test_step_events.py:1010–1042` | The first-reading test demonstrates this route. |

## `site/js/decline.js`

| Statement | Where it holds | Value on today’s data |
| --- | --- | --- |
| `site/js/decline.js:2–4` The script fills the question, incoming route, reason, reply parts, full reply, cost and path. | `site/js/decline.js:72–99` `site/data/recordings/page_unknown_customer_plan.json:171,204–264` | The browser showed all seven items. |
| `site/js/decline.js:6–7` The page names one declined recording with data-recording. | `site/steps/decline/index.html:241` `site/data/recordings/page_unknown_customer_plan.json:27–29` | One worked example, page_unknown_customer_plan. |
| `site/js/decline.js:9` The script reads the incoming arrow and source step. | `site/js/decline.js:73,83–86` `site/data/recordings/page_unknown_customer_plan.json:171` | plan-decline from plan. |
| `site/js/decline.js:10` The script uses the trace deficiency's detail for the reason. | `site/js/decline.js:80,88` `site/data/recordings/page_unknown_customer_plan.json:261` | I found no record for cus_unknown. |
| `site/js/decline.js:11` The script reads reply text, citation count and the handoff choice. | `site/js/decline.js:92` `site/js/end.js` `site/data/recordings/page_unknown_customer_plan.json:204–209` | Exact reply, zero citations and true handoff flag. |
| `site/js/decline.js:14–16` The example depends on a decline before search and the recorded three-part reply. | `site/steps/decline/index.html:240–292` `site/data/recordings/page_unknown_customer_plan.json:93–264` | The displayed example has no search and uses the fixed three-part reply. |
| `site/js/decline.js:17–19` The script rejects reported chunks, draft visits or readings with no matching slot. | `site/js/decline.js:45–49,75–79` | One chunk container is required for a nonempty chunk list, one slot per draft and one per saved reading. All expected counts are zero today. |
| `site/js/decline.js:18–19` The example provides none of the three named marks. | `site/steps/decline/index.html:239–298` | The example has zero marks of those kinds. |
| `site/js/decline.js:20–21` It stops if there is no reason, or the reply lacks text on either side. | `site/js/decline.js:57–61,80` | The reason must occur with nonempty trimmed start and end. |
| `site/js/decline.js:23–24` Tests can read the reason under data-decline-reason. | `site/js/decline.js:88` `dev/demo-site/checks/steps.mjs:244,378` | The check reads the same sentence as the page. |
| `site/js/decline.js:25–26` data-from names the source step on data-way. | `site/js/decline.js:83–86` `dev/demo-site/checks/steps.mjs:174,377` | The data mark is plan today. |
| `site/js/decline.js:27–28` data-reply-parts contains marked start, reason and end. | `site/steps/decline/index.html:317` `site/js/decline.js:89–91` | It exposes three parts by name. |
| `site/js/decline.js:41–43` holdPlaces requires matching counts and needs maps each mark to its count. | `site/js/decline.js:45–49,75–79` | It compares count by mark and throws on mismatch. |
| `site/js/decline.js:48` The mismatch error reports the mark, actual slots and required slots. | `site/js/decline.js:45–49` | Its arguments are the counts and mark from the comparison. |
| `site/js/decline.js:53–54` partsOf returns the words before, the reason and the words after. | `site/js/decline.js:57–61` `site/data/recordings/page_unknown_customer_plan.json:204–209,261` | The example yields the fixed start, missing-record reason and fixed end. |
| `site/js/decline.js:54–55` partsOf throws when the reason is absent or either side has no words. | `site/js/decline.js:57–61` | It requires a match and two nonempty trimmed strings. |
| `site/js/decline.js:60` Its error says the recorded reply lacks the described three parts. | `site/js/decline.js:57–61` | The error is from the three-part check. |
| `site/js/decline.js:65–66` drawExample draws the question, route, reason and reply. | `site/js/decline.js:72–95` | The live example drew all four. |
| `site/js/decline.js:68–70` It throws for the wrong terminal step, missing slots or an unsplittable reply. | `site/js/decline.js:72–80` `site/js/end.js` | endOf, holdPlaces and partsOf enforce their respective conditions. |

## `site/js/review.js`

| Statement | Where it holds | Value on today’s data |
| --- | --- | --- |
| `site/js/review.js:2–6` The module fills each recorded example with evidence, verdict, reason, draft comparison, times and path. | `site/js/review.js:49–73,75–79` | Both figures filled in the browser. |
| `site/js/review.js:9–10` Each figure names an on-review recording in data-recording. | `site/steps/review/index.html:379,452` `site/data/recordings/ans_proration_calendar.json:11` `site/data/recordings/oos_soc2.json:11` | Both headers have review_on=true. |
| `site/js/review.js:43–44` drawExample draws one question and its checked draft and reading. | `site/js/review.js:49–73` | The module draws each example in its own figure. |

## `site/js/reply.js`

| Statement | Where it holds | Value on today’s data |
| --- | --- | --- |
| `site/js/reply.js:2–5` Four step pages share the draft view beside the chunks found for a question. | `site/steps/draft/index.html` `site/steps/check/index.html` `site/steps/review/index.html:462–495` `site/steps/answer/index.html:205–320` | Decline no longer imports the draft drawing code. The other four still show drafts. |
| `site/js/reply.js:5–6` The module loads policy documents to give chunks a title and number. | `site/js/reply.js:31–69` | The browser displays Billing roles, chunk 1, for billing-roles.md::chunk-0. |

## `site/css/cost.css`

| Statement | Where it holds | Value on today’s data |
| --- | --- | --- |
| `site/css/cost.css:632` The differing-price place takes no room when empty. | `site/css/cost.css:636` `site/js/cost.js:316–326` | The empty element has display none and the live page has zero differing models. |
| `site/css/cost.css:633–634` The script adds no differing-price block when recorded prices agree. | `site/js/cost.js:301–326` `site/data/recordings/oos_soc2.json:17–20` `site/data/recordings/ans_proration_calendar.json:17–20` | Both answer-review recordings price Opus 5.5 at $4/$20. |
| `site/css/cost.css:633–635` Hiding the empty place avoids the stack gap. | `site/cost/index.html:352–356` `site/css/cost.css:636` | An empty element with display none does not occupy a position in the layout. |

## `dev/demo-site/checks/steps.mjs`

| Statement | Where it holds | Value on today’s data |
| --- | --- | --- |
| `dev/demo-site/checks/steps.mjs:32–33` The Decline check compares source step, reason, reply parts and cost. | `dev/demo-site/checks/steps.mjs:375–386` | The example's expected source is plan and its model cost is zero. |
| `dev/demo-site/checks/steps.mjs:377` The diagnostic labels the source step. | `dev/demo-site/checks/steps.mjs:174,375–377` `site/data/recordings/page_unknown_customer_plan.json:171` | Its expected value comes from the previous visit, plan. |
| `dev/demo-site/checks/steps.mjs:378` The diagnostic labels the decline reason. | `dev/demo-site/checks/steps.mjs:244,376–378` `site/data/recordings/page_unknown_customer_plan.json:261` | The trace detail is compared with the visible reason. |
| `dev/demo-site/checks/steps.mjs:379` The comment says the reason is between the start and end and the three make the reply. | `dev/demo-site/checks/steps.mjs:380–381` `site/data/recordings/page_unknown_customer_plan.json:204–209,261` | Both the middle part and join are compared. |
| `dev/demo-site/checks/steps.mjs:380` The reason inside the reply has its own diagnostic. | `dev/demo-site/checks/steps.mjs:376–380` | It checks parts.reason independently of the reason card. |
| `dev/demo-site/checks/steps.mjs:381` The reply's three parts, joined, has its own diagnostic. | `dev/demo-site/checks/steps.mjs:381` `site/data/recordings/page_unknown_customer_plan.json:204–209` | The join with spaces is the saved reply. |
| `dev/demo-site/checks/steps.mjs:679` The plant changes the decline reason in both the trace and the reply. | `dev/demo-site/checks/steps.mjs:743–749` | The new reason is Planted reason. |
| `dev/demo-site/checks/steps.mjs:743` Both values change because the page stops if the recorded reason is missing in the reply. | `site/js/decline.js:57–61,80` `dev/demo-site/checks/steps.mjs:743–749` | Changing only the trace would cause a load error instead of the expected value differences. |
| `dev/demo-site/checks/steps.mjs:924–925` The expected negative diagnostics cover incoming arrow, decline reason, reason inside reply, joined parts and full words. | `dev/demo-site/checks/steps.mjs:342–354,375–386,924–925` | Those five messages are required for the Decline plant. |

## `dev/demo-site/checks/cost.mjs`

| Statement | Where it holds | Value on today’s data |
| --- | --- | --- |
| `dev/demo-site/checks/cost.mjs:1152–1153` The priced apart plant changes only the selected recording's answer-review prices. | `dev/demo-site/checks/cost.mjs:1204–1207` | The plant adds 1 to each rate. It does not edit the file. |
| `dev/demo-site/checks/cost.mjs:1597–1598` Different prices for one answer-review model should display with their dates. | `site/js/cost.js:301–326` `dev/demo-site/checks/cost.mjs:1601–1608` | The expected data gets the same rate change as the served data. |
| `dev/demo-site/checks/cost.mjs:1599–1600` On-disk prices can agree, leaving no difference block. | `site/data/recordings/oos_soc2.json:17–20` `site/data/recordings/ans_proration_calendar.json:17–20` `site/css/cost.css:636` | The ordinary page showed no such block. |
| `dev/demo-site/checks/cost.mjs:1600` Serving altered rates exercises the difference block anyway. | `dev/demo-site/checks/cost.mjs:1601–1612` | The test requires the prices to differ before viewing the page. |
| `dev/demo-site/checks/cost.mjs:1606` The error explains that the plant needs two recordings with review on and a shared model. | `dev/demo-site/checks/cost.mjs:1601–1608` `site/data/recordings/oos_soc2.json:10–20` `site/data/recordings/ans_proration_calendar.json:10–20` | The two present recordings share Opus 5.5. The error is not used on today's data. |
| `dev/demo-site/checks/cost.mjs:1610` The error reports a mismatch with the page served the differing-price data. | `dev/demo-site/checks/cost.mjs:1608–1612` | It fires if entriesShown finds problems under the plant data. |
| `dev/demo-site/checks/cost.mjs:1612` The positive message reports that the page showed the differing prices as expected. | `dev/demo-site/checks/cost.mjs:1608–1612` | The requested gate printed this line. |
| `dev/demo-site/checks/cost.mjs:1645` The third hidden figure is one of the differing prices. | `dev/demo-site/checks/cost.mjs:1655–1658` | It hides the original row with opacity 0. |
| `dev/demo-site/checks/cost.mjs:1645–1646` The test serves altered rates and also tells the checker the altered expectation. | `dev/demo-site/checks/cost.mjs:1647–1660` | pricedApart is passed to entriesShown. |
| `dev/demo-site/checks/cost.mjs:1647` The failure line names three hidden right figures with a visible wrong one beside each. | `dev/demo-site/checks/cost.mjs:1649–1666` | The planted wrong figures are 999, $9.99 and a rate of 999. The gate detected all three substitutions. |

## `src/deploydesk/answer.py`

| Statement | Where it holds | Value on today’s data |
| --- | --- | --- |
| `src/deploydesk/answer.py:1261` The review step can send a checked draft, request an available revision or decline. | `src/deploydesk/answer.py:1266–1288,1320–1357` | End, generate and decline are separate routes. Off and failed review also complete the checked draft. |
| `src/deploydesk/answer.py:1263` A handoff draft goes out on any insufficient-evidence reading. | `src/deploydesk/answer.py:1329–1339` `tests/test_answer_review.py:433–489` | Tests assert both first and second readings. |
| `src/deploydesk/answer.py:1305` The answer_review_skipped event name is retained for failed reviews. | `src/deploydesk/answer.py:1292–1315` `tests/test_answer_review.py:664–668` | The event adds the error pairs when available. |
| `src/deploydesk/answer.py:1329–1330` The comment says the verdict agrees with a draft that already hands off. | `src/deploydesk/prompts/reviewer.txt:5–6` `src/deploydesk/answer.py:1323–1339` `site/data/recordings/oos_soc2.json:811` | **Doesn't hold (S3).** An insufficient-evidence verdict supports keeping a handoff under the rule. It does not certify agreement with the decision or wording. |
| `src/deploydesk/answer.py:1333` answer_review_handoff_kept is emitted for a handoff plus insufficient evidence. | `src/deploydesk/answer.py:1331–1339` `tests/test_answer_review.py:458–460,487–507` | The test asserts the event on readings 1 and 2, and its absence for a draft that answers. |

## `src/deploydesk/reviewer.py`

| Statement | Where it holds | Value on today’s data |
| --- | --- | --- |
| `src/deploydesk/reviewer.py:35` ReviewResponseError carries a reason and each error's kind and field. | `src/deploydesk/reviewer.py:40–48,128–150` | The error records those fields for bad replies. |
| `src/deploydesk/reviewer.py:37` The saved reason and pairs contain no reply text. | `src/deploydesk/reviewer.py:133–150,174–183` `tests/test_answer_review.py:678–707` | Neither the exception's text nor the pairs contains the supplied marker. |
| `src/deploydesk/reviewer.py:41` The initializer uses the reason as message and keeps reported order. | `src/deploydesk/reviewer.py:40–48` `tests/test_reviewer.py:289–309` | The first position of a kind-field pair survives repeats. |
| `src/deploydesk/reviewer.py:44` Saving one of each kind and field shortens the list without a cap. | `src/deploydesk/reviewer.py:44–47` `tests/test_reviewer.py:289–291,304–306` | The test gives duplicate extra-field and citation-item errors and expects one of each pair. |
| `src/deploydesk/reviewer.py:107–108` ReviewResponseError covers failed checks or unknown usage, with diagnostics for reply checks. | `src/deploydesk/reviewer.py:118–150` `tests/test_reviewer.py:217–227,269–309` | Unknown usage has no pairs. Rejected replies get the expected pairs. |
| `src/deploydesk/reviewer.py:134` Pydantic diagnostics can include model text, kept out of saved errors. | `src/deploydesk/reviewer.py:133–143,174–183` `tests/test_answer_review.py:675–707` | The code omits input and context and restricts field names. |
| `src/deploydesk/reviewer.py:135` Pydantic marks an unknown verdict as literal_error and the test checks it. | `src/deploydesk/reviewer.py:133–143` `tests/test_reviewer.py:276,279–280,303–306` | Both an unexpected string and integer give literal_error at verdict. |
| `src/deploydesk/reviewer.py:175` The adapter copies the error type and allows only one of the three fields. | `src/deploydesk/reviewer.py:174–183` | A nested citation-item failure is associated with cited_chunk_ids. |
| `src/deploydesk/reviewer.py:178` An extra name is written by the model so only expected names can be saved. | `src/deploydesk/reviewer.py:174–183` `tests/test_answer_review.py:680–707` | The marker-as-key appears only as extra_forbidden with a null field. |

## `src/deploydesk/schema.py`

| Statement | Where it holds | Value on today’s data |
| --- | --- | --- |
| `src/deploydesk/schema.py:416` ReviewReplyError records why the reply failed using code names. | `src/deploydesk/reviewer.py:128–150,174–183` `src/deploydesk/schema.py:415–424` | Only named codes are passed on the answer-review path. |
| `src/deploydesk/schema.py:419` kind comes from Pydantic or a DeployDesk check. | `src/deploydesk/reviewer.py:129–150,174–183` | Examples are missing, blank and unknown_chunk_id. |
| `src/deploydesk/schema.py:420` field is one of the three named fields or None. | `src/deploydesk/schema.py:423–424` `src/deploydesk/reviewer.py:174–183` | A reply-wide error has field null in JSON. |
| `src/deploydesk/schema.py:431` verdict identifies the model's decision for this draft. | `src/deploydesk/schema.py:427–443` `src/deploydesk/answer.py:1323–1328` | The trace stores the actual model verdict alongside the draft. |
| `src/deploydesk/schema.py:470–471` review_failure_errors carries reply-check pairs and is None for other failures. | `src/deploydesk/answer.py:1292–1311` `tests/test_answer_review.py:599–668` | Transport, adapter and clock failure examples omit the list. |
| `src/deploydesk/schema.py:496` Older traces and requests without these errors retain their JSON shape. | `src/deploydesk/schema.py:496–499` `tests/test_schema.py:44–59` `tests/test_answer_review.py:568,793–801` | Exclude-if-None omits the new key. |

## Committed tests and request log

| Statement | Where it holds | Value on today’s data |
| --- | --- | --- |
| `prompt_loop/tests/test_read_logs.py:159–163` The skip-count test now includes a skipped answer-review row with errors. | `prompt_loop/tests/test_read_logs.py:170–174,185–198` | Adding a structured pair leaves it counted under answer review on. |
| `prompt_loop/tests/test_read_logs.py:185–192` The added row is counted once for answer review and zero times as unreadable. | `prompt_loop/read_logs.py:184–230` `prompt_loop/tests/test_read_logs.py:185–198` | The test asserts answer review on 1, unreadable 0 and no saved answer. |
| `src/deploydesk/obs.py:142–149` The optional request log fields include the new saved error pairs. | `src/deploydesk/obs.py:64,139–154` `tests/test_answer_review.py:652–668` | request_completed carries actual pairs and omits the field if it is None. |
| `tests/offline/test_demo_data.py:230` The recording check and export accept the new kind and field. | `tests/offline/test_demo_data.py:227–248` | The test reads the altered recording, checks the pair and successfully exports site data. |
| `tests/test_answer_review.py:432,436` The first reading keeps a handoff and shows the answer step. | `tests/test_answer_review.py:438–464` | Both plain and fenced replies return the original draft, then the expected arrow and Answer events. |
| `tests/test_answer_review.py:458–460` The log name and first reading are pinned. | `src/deploydesk/answer.py:1331–1333` `tests/test_answer_review.py:458–460` | Exactly one answer_review_handoff_kept event, verdict insufficient_evidence, reading 1. |
| `tests/test_answer_review.py:470` The second reading keeps a revision that hands off. | `tests/test_answer_review.py:472–489` | It tests revise then insufficient_evidence and the outgoing revised handoff. |
| `tests/test_answer_review.py:487–489` The same event is pinned for the second reading. | `src/deploydesk/answer.py:1331–1333` `tests/test_answer_review.py:487–489` | Verdict insufficient_evidence and reading 2. |
| `tests/test_answer_review.py:495` An answering draft declines on the first reading without a revision. | `tests/test_answer_review.py:497–507` | The trace says abstained and review_rejected. Only one call of each kind. |
| `tests/test_answer_review.py:507` The kept-handoff event must be absent for an answering draft. | `src/deploydesk/answer.py:1331–1333` `tests/test_answer_review.py:497–507` | The test checks its absence in the captured log. |
| `tests/test_answer_review.py:618` Each tested unusable reading saves its cause without retry or approval. | `tests/test_answer_review.py:599–672` | Cases cover first and second readings, with exactly the expected prior verdicts and model calls. |
| `tests/test_answer_review.py:664–672,701–707` Tests name the skip event and check the new fields. | `src/deploydesk/answer.py:1297–1315` `tests/test_answer_review.py:644–707` | The skip event is answer_review_skipped. The smaller answer_trace log keeps its existing fields. The request JSON and skip event carry the new pairs. |
| `tests/test_answer_review.py:678` The test keeps the extra field name, value and critique out of failure records. | `tests/test_answer_review.py:680–707` | The marker is absent in the exception diagnostics, saved trace and both logs. |
| `tests/test_obs.py:268–270` The request-log key allowlist accounts for review_failure_errors. | `tests/test_obs.py:242–277` `src/deploydesk/obs.py:139–154` | The log formatting test permits the optional field and rejects full trace and unwanted fields. The integration test checks the actual pair. |
| `tests/test_reviewer.py:223–227` A usage-unavailable reply has no error pairs. | `src/deploydesk/reviewer.py:118–124` `tests/test_reviewer.py:217–227` | Zero pairs and one call with unknown usage. |
| `tests/test_reviewer.py:297` The test keeps billed usage and records each kind-field pair once in report order. | `tests/test_reviewer.py:269–309` | It checks 11 in and 7 out plus the ordered error tuple in every case. |
| `tests/test_schema.py:45` Older traces load and newer traces keep error kinds and fields. | `tests/test_schema.py:44–59` | The old shape has no new key. The newer shape round-trips the two pairs. |
| `tests/test_step_events.py:1012` The first reading can decline an answering draft for missing evidence. | `tests/test_step_events.py:1010–1042` | Both reply formats give the fixed reply, review_rejected, missing_evidence and review-decline. |

## Recording, history and milestone

| Statement | Where it holds | Value on today’s data |
| --- | --- | --- |
| `site/data/recordings/oos_soc2.json:721–729` First supplied chunk. | `site/data/recordings/oos_soc2.json:706,721–729` | billing-roles.md::chunk-0 covers billing roles and permissions. |
| `site/data/recordings/oos_soc2.json:731–739` Second supplied chunk. | `site/data/recordings/oos_soc2.json:707,731–739` | refunds-policy.md::chunk-2 covers duplicate charges, credits and the replacement of the 2024 refund policy. |
| `site/data/recordings/oos_soc2.json:741–749` Third supplied chunk. | `site/data/recordings/oos_soc2.json:708,741–749` | taxes-and-billing-profile.md::chunk-0 covers invoice tax and billing profiles. |
| `site/data/recordings/oos_soc2.json:751–759` Fourth supplied chunk. | `site/data/recordings/oos_soc2.json:709,751–759` | billing-currencies-2024-archived.md::chunk-0 covers archived currency rules. |
| `site/data/recordings/oos_soc2.json:761–769` Fifth supplied chunk. | `site/data/recordings/oos_soc2.json:710,761–769` | deploydesk-bank-details.md::chunk-2 covers transfers already sent to the wrong account and handoff. |
| `site/data/recordings/oos_soc2.json:771–779` Sixth supplied chunk. | `site/data/recordings/oos_soc2.json:711,771–779` | card-authentication.md::chunk-0 covers card-payment authentication. |
| `site/data/recordings/oos_soc2.json:781–789` Seventh supplied chunk. | `site/data/recordings/oos_soc2.json:712,781–789` | deploydesk-bank-details.md::chunk-1 covers suspected bank-detail fraud and verifying the correct account. |
| `site/data/recordings/oos_soc2.json:791–799` Eighth supplied chunk. | `site/data/recordings/oos_soc2.json:713,791–799` | purchase-orders.md::chunk-1 covers purchase order numbers on invoices and limits of tracking and invoice changes. |
| `site/data/recordings/oos_soc2.json:719–799` None of the eight supplied chunk texts mentions an auditor. | `site/data/recordings/oos_soc2.json:705–801` | I found no auditor, audit or SOC 2 in the eight text fields. The reason and the question mention the auditor separately. |
| `docs/adr/0065-a-drafts-handoff-stands-when-answer-review-finds-too-little-evidence.md:144–153` What the stand-in test exercises from the worked example. | `tests/test_answer_review.py:75–79,432–464` | The test supplies different evidence, with a different question and no provider model names. It asserts the handoff reply, verdict, decision, reason, deficiency, counts, log event and arrow. The eight chunks, exact review critique and named models are checked against the recording. |
| `docs/threat-model.md:188–189` The named opt-in logging test checks permitted evidence and omitted review words. | `tests/test_obs.py:29–153` | It asserts the entire request record and absence of review draft, critique and private retrieval text. Its fixture does not inject a key. |
| `docs/threat-model.md:194–195` The named answer-model failure test checks a decline after a client error. | `tests/test_answer.py:761–798` | The test asserts the fixed failure reply and an error-type log field without the private failure text. |
| `docs/threat-model.md:202` The named skipped-review test checks cause, draft preservation and no false approval. | `tests/test_answer_review.py:599–672` | The test checks transport, cut-off, invalid JSON, unknown verdict, blank reason and unknown chunk. It checks both readings. |
| `docs/threat-model.md:203` The named adapter test checks unreadable replies after recording usage. | `tests/test_llm.py:292–320` | The Anthropic stand-in returns unreadable content with usage at the SDK level. The adapter raises while retaining the billed tokens. |
| `dev/review_tools/figures.tsv:101` The new line names the ADR price and source file. | `ADR-0065:158` `dev/demo-site/recording-runs.jsonl:25` `site/data/recordings/oos_soc2.json:13–20,679–703` | Exact price $0.028774. The figure tool passed 100 entries. |
| `site/data/recordings/oos_soc2.json:17–20` Standard Claude Opus 5.5 input and output prices per million tokens. | `site/data/recordings/oos_soc2.json:17–20` `provider pricing` | $4 input and $20 output. The old $5/$25 matches the provider's Opus 5 rates. [Anthropic pricing](https://platform.claude.com/docs/en/about-claude/pricing#model-pricing) |
| `dev/demo-site/recording-runs.jsonl:18–19` Earlier unusable reviews saved invalid_reply without a diagnostic list. | `dev/demo-site/recording-runs.jsonl:18–20` `a37f623:src/deploydesk/reviewer.py:116–136` `a37f623:src/deploydesk/answer.py:1279–1301` | The run log names invalid_reply for both fenced failures. At a37f623, the trace and skip event saved the cause and no reply-check pairs. Other failure causes already had other names. |
| `dev/demo-site/recording-runs.jsonl:21` The November 29 version declined on the same verdict. | `a37f623:site/data/recordings/oos_soc2.json:640,673–679,812–838` `a37f623:docs/adr/0057-each-question-searches-once.md:47–52` | Old verdict insufficient_evidence, arrow review-decline, decision abstained and reason review_rejected. The old recording predates the current fixed wording. |
| `dev/demo-site/recording-runs.jsonl:21` The historical run's price is $0.035363. | `dev/demo-site/recording-runs.jsonl:21` `a37f623:site/data/recordings/oos_soc2.json:13–20,681–705` | Answer rates $2/$10 and review rates $5/$25 yield the recorded total. |
| `LEARNINGS.md:4278–4281` New try 1, before the paid run. | `src/deploydesk/offline/demo_record.py:229–270,293–315` `.git/info/exclude:18` `dev/demo-site/recording-runs.jsonl:24–25` | The preflight stop costs $0 because it precedes any model call. No row records a preflight refusal. The attribution to that local file comes from the work log. |
| `dev/demo-site/recording-runs.jsonl:24` New try 2, review off. | `dev/demo-site/recording-runs.jsonl:24` `.env:15` | $0.007618, saved with review_on=false and review-answer. |
| `dev/demo-site/recording-runs.jsonl:25` New try 3, review on. | `dev/demo-site/recording-runs.jsonl:25` `site/data/recordings/oos_soc2.json:3,10–20,679–703` | $0.028774. The row and header match by commit, timestamp and review enablement. |
| `dev/demo-design/inventory.md:8,64` The old arrow label describes the snapshot at f3aaa0f. | `dev/demo-design/inventory.md:8,64` | Accepted, or review off is the historical label and is outside the working-tree diff. |
| `docs/adr/0057-each-question-searches-once.md:47–52,200–205` Historical insufficient-evidence rule and current cross-reference. | `a37f623:src/deploydesk/answer.py:1304–1339` `ADR-0065:5–6,31–42` `docs/adr/README.md:285` | The old rule declined on either reading. ADR-0065 and the current index state the exception. |
| `docs/adr/0035-deliver-checked-drafts-when-review-fails.md:14–25` Historical failure logging and where the additional fields are documented. | `docs/ARCHITECTURE.md:810–815,2119` `docs/reference.md:349–353` `docs/threat-model.md:204–208` | Returning the checked draft still holds. Current docs carry the additional reply-check kind and field. |
| `dev/milestones/milestone-12-ring10-recorded-mode.md:1596–1597` F9's heading says a correct handoff is no longer called not enough evidence. | `ADR-0065:31–35` `site/data/recordings/oos_soc2.json:808–830` | **Doesn't hold (M1).** The verdict still says insufficient_evidence. Code changes what happens after that verdict. |
| `dev/milestones/milestone-12-ring10-recorded-mode.md:1610–1611` Check whether the home page plays oos_soc2. | `site/index.html:51–58` `site/js/home.js:34–53` `site/data/manifest.json:15` | The ordinary picker has six choices, none for oos_soc2. The direct URL falls back to the first option. The milestone makes this home-page check conditional. |
| `dev/milestones/milestone-12-ring10-recorded-mode.md:1610–1611` Check the three changed step pages. | `site/steps/review/index.html:379,452` `site/steps/decline/index.html:241` `site/steps/answer/index.html:144,372` | All three opened in Chromium and their recorded examples rendered. |
| `dev/milestones/milestone-12-ring10-recorded-mode.md:1611` Limits and cost must show the new recording's calls and cost. | `site/cost/index.html:342–385` `site/js/cost.js:274–280,339–346` `site/data/recordings/oos_soc2.json:679–703` `dev/demo-site/recording-runs.jsonl:25` | Live entry dated 2026-12-11 showed 1 draft call, 0 repair calls, 1 answer-review call and $0.028774. It has no home player link. |
| `dev/milestones/milestone-12-ring10-recorded-mode.md:1615–1616` Saved-cause and kept-handoff tests exist, and the new recording is committed. | `tests/test_reviewer.py:269–310` `tests/test_answer_review.py:432–507,599–707` `Git 1d1d571` | The tests passed as part of make check. Commit 1d1d571 contains the new recording and run rows. |

## Wording to change

- **L1 · Should-fix.** `LEARNINGS.md:4287–4288`. Replace the sentence about reader reactions with “Limits and cost showed the two rates as a price difference. The November 29 recording used Opus 5's rates for Opus 5.5.”
- **L2 · Should-fix.** `LEARNINGS.md:4273–4274`. “When code rejects an answer-review reply, DeployDesk saves each error's kind and field in the trace, the skip log and the request log.”
- **R1 · Should-fix.** `README.md:352`. “Otherwise DeployDesk plans the next step. It tries up to three account look-ups by default and searches the policies at most once. It then writes a draft and checks it.”
- **D1 · Should-fix.** `docs/adr/README.md:82`. “One time the answer-review model reads a draft. By default, a question gets at most two readings.”
- **D2 · Should-fix.** `docs/reference.md:781`. “On Decline, it checks the step the question came from, the recorded reason, the reply's three parts, the model calls and the cost.”
- **S1 · Should-fix.** `site/steps/decline/index.html:234–236`. “The script stops if the recording holds one of them. It also stops if the reply lacks the recorded reason or has no words before or after it.”
- **S2 · Nit.** `site/steps/review/index.html:335`. “A page with a question mark inside a dashed rectangle.”
- **S3 · Should-fix.** `site/steps/review/index.html:340` and `src/deploydesk/answer.py:1329–1330`. Use “Code keeps a checked handoff when answer review finds too little evidence.” The worked example can still say that its recorded reason agrees with the handoff.
- **M1 · Should-fix.** `dev/milestones/milestone-12-ring10-recorded-mode.md:1596–1597`. “Answer review saves why it failed, and a checked handoff stands after ‘not enough evidence’.”

ADR-0057 and ADR-0035 describe the earlier decisions. The new handoff route belongs in ADR-0065 and the current ADR index. The extra failure details belong in Architecture, Reference and the threat model.

## Checks

- `ORT_DISABLE_TELEMETRY=1 caffeinate -d -i make check` exited 0 on the rerun with sandbox approval. The first attempt exited 2 at the default uv cache. A temporary-cache attempt exited 2 when uv could not open macOS system configuration inside the sandbox.
- Statement coverage was 99.34%. Mermaid rendered 78 of 78 diagrams, including all three in ADR-0065. The browser check took 299.2 seconds.
- `.venv/bin/python -m dev.review_tools.figures --check` exited 0 and checked all 100 figures.


## Decisions

On 2026-12-12 Claude Code checked each row marked Doesn't hold against the code and the tests.
The fixes changed the files after Codex wrote the table, so some of its line numbers have moved.
Codex didn't recheck these changes.

**Fixed in Claude Code's new wording: 8 rows.**

- L2, 1 row: LEARNINGS says that the kind and field are saved "when code rejects the
  answer-review model's reply". A failed call, a cut-off reply or no time left saves none.
- L1, 1 row: no record shows what anyone read. LEARNINGS now says the price difference made
  "the wrong price look like a choice". That keeps the lesson, which Codex's wording dropped.
- R1, 1 row: the README diagram's description says that DeployDesk looks up the account "up to
  three times by default" and "searches the policies at most once", as README's step list does.
- D1, 1 row: the word list says "By default, a question gets at most two" readings.
  `MAX_REVISIONS` can be set to 2, which allows three.
- D2, 1 row: `docs/reference.md`'s Decline sentence now matches `docs/running.md`. The F9 docs
  had updated only `running.md`, so LEARNINGS now notes that the two copies change together.
- S1, 1 row: the HTML comment says the script stops when the reply "doesn't hold the recorded
  reason with words before it and after it", as `partsOf` in `decline.js` checks.
- S2, 1 row: the picture's label is Codex's wording.
- M1, 1 row: approved. F9's heading becomes ADR-0065's title, "a draft's handoff stands after
  'not enough evidence'", when F9 is ticked. "Checked handoff" would suggest the step Check the
  result.

**Hold as written: 2 rows.**

- S3, 2 rows: `reviewer.txt:5` says "Use insufficient_evidence when the available evidence
  cannot support an answer". A draft that hands off says the same, so the verdict agrees with it.
  The sentence gives the reason for the rule and doesn't claim that code compares the two.
  Codex's wording says what code does. On the page, the sentence before already says it. In
  `answer.py`, it would turn a `# why:` comment into one that restates the code.

**Changed after proofreading, outside the table.**

- On Review, if switched on, the card "Not enough evidence" now says why a draft that doesn't
  hand off can't go out: "A revision would read the same chunks, so it couldn't add the missing
  evidence." ADR-0057 rejected a new draft for the same reason.
- On Decline, the heading "Seven ways into the step" stood over five cards. It became "Five steps
  that can decline". The caption says that the arrows at the foot of the cards are the seven ways,
  and that the quoted words are the reason "that DeployDesk puts in its reply to the support
  agent".
- Line 44 of this record used a word from AGENTS.md's list of category words, which the
  plain-language test rejects. It now says "places".

After the fixes, the README's three diagrams rendered, and the figure check passed 100 of 100.
The plain-language, architecture, ADR and demo tests passed.
