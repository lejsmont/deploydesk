# F7 statement check, 2026-12-11

- **Code checked.** HEAD was `89ee3bd`. Historical checks read `b610b39`. The updated prose, site and two schema comments were in the working tree. ADR-0063 was untracked.
- **Working-tree diff.** SHA-256 `83595b425c07cb47f05687fdbc081b5682785a4bd07557f46c4ea378ea0a53ee` for the scoped diff against `89ee3bd`, with zero lines of context and before this record.
- **Committed diff.** SHA-256 `453088cc93cd41ead7470cf6a639d319598f5d8279e01f99760309b10e0f6525` for the scoped diff from `b610b39` to `89ee3bd`, with zero lines of context.
- **New ADR.** SHA-256 `9caaffba5a622b06d5839328ac92a10a806a924e5365913d259ae2bf5df023c8`.
- **Statements checked.** Rows: 536. Findings: 10 rows, 8 distinct corrections.

I read Write a draft, Check the result and Answer in Chromium at `127.0.0.1:8000`. Each page drew both worked examples from its recording as it loaded. I played the two shared recordings to completion with the home page's Play button. I also read the two Answer examples through the browser's recording reader and checked their final replies against the recording. The home page's picker offers neither of those two recordings. All six rendered examples showed zero confidence fields. The Check the result illustrations are static.

The sentence “A reply that still sends a confidence passes” takes a second read because its other checks still apply. The diagram uses “form” where the prose calls this check “the reply can be read”. The ADR puts the problem with the old field before the decision. In the tables, `ADR-0063` refers to `docs/adr/0063-a-reply-has-no-confidence-score.md`. A revision before a path identifies a historical copy. The same source line can support more than one statement.

## `LEARNINGS.md`

| Statement | Where it holds | Value on today’s data |
| --- | --- | --- |
| `LEARNINGS.md:4215` The reply loses its confidence score on 2026-12-11. | `89ee3bd:src/deploydesk/schema.py:119–125` `ADR-0063:4,39–40` | The dated change removes one field. |
| `LEARNINGS.md:4217` The answer model's reply had a confidence field. | `b610b39:src/deploydesk/answer.py:214–217` | Four fields, including `confidence`. |
| `LEARNINGS.md:4217–4218` The prompt asked for a number without saying what it measured, and no step decided anything on it. | `b610b39:src/deploydesk/answer.py:214–217,645–656,718,1466` `b610b39:src/deploydesk/schema.py:125` | The rendered instruction was `"confidence": float`. The shape check required a number in range. Accepted values 0 and 1 followed the same route. |
| `LEARNINGS.md:4218–4219` The HTTP reply, request log, CLI trace and new eval results omit it. | `src/deploydesk/app.py:231,285–296` `src/deploydesk/obs.py:46–92` `src/deploydesk/cli.py:252–260` `src/deploydesk/offline/eval.py:1413–1429` | No field in any of the four outputs. The HTTP probe returned four other fields. |
| `LEARNINGS.md:4219–4220` The offline fallback stops computing confidence. | `src/deploydesk/answer.py:307–384` `tests/test_answer.py:2051–2075` | The offline answer and its `baseline_completed` log have no score. |
| `LEARNINGS.md:4220` ADR-0063 records the decision. | `ADR-0063:37–51` | The linked record names the change. |
| `LEARNINGS.md:4222–4223` `answer.py` supplies the fields to draft, repair and revision. | `src/deploydesk/answer.py:214–217,386–416,460–466` `src/deploydesk/prompts/answer_repair.txt:1–4` | Draft and revision render the shared three-field shape. Repair carries it inside the original prompt. |
| `LEARNINGS.md:4223–4224` The rendered prompts changed and `make record-prompts` recorded their text again. | `Makefile:124–125` `tests/prompt_snapshots.jsonl:1,36,70,107,281` `tests/test_prompt_snapshots.py:177–181` | The checked-in snapshots match the renderer. Changed entries: 178 of 347. |
| `LEARNINGS.md:4224–4225` The prompt version hashes four prompt files and stayed `f5650de87f82`. | `src/deploydesk/prompting.py:20–26,43–53` | Both archived revisions returned `f5650de87f82`. |
| `LEARNINGS.md:4225` The prompt loop can't tell the two prompt versions apart. | `prompt_loop/group.py:110–125,266–281` `prompt_loop/retest.py:195–224` | The grouping test on the prompt version treats matching old and new records alike. Other criteria still apply. |
| `LEARNINGS.md:4227` Old records load because Pydantic ignores the extra fields. | `src/deploydesk/schema.py:119–125,590–598,818–822` `prompt_loop/tests/test_saved_answers.py:24–36` `tests/test_schema.py:23–35` | The saved answer and sample eval result load. Neither reading restores the retired field. The log reader drops it separately. |
| `LEARNINGS.md:4227–4228` The log reader once required confidence. | `b610b39:prompt_loop/read_logs.py:31–33,107,142–145` | `confidence` was required and copied into the saved answer. |
| `LEARNINGS.md:4228–4229` The old requirement would skip every new line as missing evidence. | `b610b39:prompt_loop/read_logs.py:79–85,107,197–217` `src/deploydesk/obs.py:44–60` | **Doesn't hold (A).** An otherwise eligible new line would count as `without evidence`. A repeated id or a failed look-up join is handled before that check. |
| `LEARNINGS.md:4229–4230` The reader test uses lines with and without confidence. | `prompt_loop/tests/test_read_logs.py:51–70,87–94` | Both variants save three answers and count one blank question. |
| `LEARNINGS.md:4232` Two tests that compare words with code failed after removing the field. | `tests/test_demo_design.py:170–179` `tests/test_demo_steps.py:356–362` | The inventory field check and the draft field check both fail when given the `b610b39` text with the current code. |
| `LEARNINGS.md:4232–4233` The old inventory and draft card still named the field. | `b610b39:dev/demo-design/inventory.md:135,185–186` `b610b39:site/steps/draft/index.html:468–475` | The inventory named `Answer.confidence` and `CaseResult.answer_confidence`. The card named `confidence`. |
| `LEARNINGS.md:4233–4234` The parked loop reads `answer_confidence` and fails there. | `improvement_loop/schema.py:168–186` `evals/results/sample-case-result.jsonl:1` | The old row loads. `ObservedCase.from_case_result` raises `AttributeError` on `answer_confidence`. |
| `LEARNINGS.md:4234` ADR-0043 assigns the fix to whoever restarts the parked loop. | `docs/adr/0043-park-coding-agent-loop-and-improve-prompts.md:151–158,185–191` | The restart includes breaks that happened while the loop was parked. |

## `README.md`

The requested hash search model built a fresh index in scratch space. I captured both output streams and compared their lines with the README block. Matching lines: 9 of 9, including two blank lines.

| Statement | Where it holds | Value on today’s data |
| --- | --- | --- |
| `README.md:167` Search finished. | `src/deploydesk/retrieve.py:287–297` | Exact line: `INFO deploydesk.retrieve retrieval_completed`. |
| `README.md:168` The offline fallback finished. | `src/deploydesk/answer.py:373–384` | Exact line: `INFO deploydesk.answer baseline_completed`. |
| `README.md:169` The printed refund answer. | `src/deploydesk/cli.py:231` `src/deploydesk/answer.py:365–374` `data/corpus/refunds-policy.md:3–9` `data/corpus/customer-escalation-note.md:7` | All four sentences matched byte for byte. They cover first-charge refunds, captured renewals, cancellation and specialist review. |
| `README.md:170` Blank before citations. | `src/deploydesk/cli.py:231–233` | One blank line. |
| `README.md:171` `Citations:`. | `src/deploydesk/cli.py:233` | Exact label. |
| `README.md:172` First citation. | `src/deploydesk/cli.py:235–236` `data/corpus/refunds-policy.md:3–9` | `refunds-policy.md#refunds-policy.md::chunk-0`. |
| `README.md:173` Second citation. | `src/deploydesk/cli.py:235–236` `data/corpus/customer-escalation-note.md:7` | `customer-escalation-note.md#customer-escalation-note.md::chunk-1`. |
| `README.md:174` Blank before the trace. | `src/deploydesk/cli.py:239–242` | One blank line. |
| `README.md:175` The trace lists retrieved chunks in order. | `src/deploydesk/cli.py:252–259` | All eight ids matched in order, from `refunds-policy.md::chunk-0` to `customer-escalation-note.md::chunk-0`. |
| `README.md:175` The remaining trace fields. | `src/deploydesk/cli.py:252–260` | `tools=[none] iterations=0 decision=answered deficiency=none`. The whole trace line matched. |
| `README.md`, former lines 194–195, dropped the confidence explanation. | `b610b39:src/deploydesk/cli.py:259–260` `src/deploydesk/cli.py:252–260` | The fresh run has no confidence field to explain. |

## Documentation and working-tree schema comments

| Statement | Where it holds | Value on today’s data |
| --- | --- | --- |
| `docs/ARCHITECTURE.md`, removed glossary entry, formerly 130–132. | `b610b39:src/deploydesk/schema.py:113–125` `src/deploydesk/schema.py:122–125` | The glossary drops the old score, range, generated zero and offline calculation. |
| `docs/ARCHITECTURE.md:891` `Answer` is the HTTP response. | `src/deploydesk/app.py:231,295–296` | The probe got `200` with the serialized model. |
| `docs/ARCHITECTURE.md:891–892` Answer text, citations, handoff flag and ticket request id. | `src/deploydesk/schema.py:122–125` `src/deploydesk/answer.py:888–931` | The probe returned the named fields and a null id. The gate sets the id when it saves a ticket request. |
| `docs/ARCHITECTURE.md:892–893` No confidence, with a link to the decision. | `src/deploydesk/schema.py:122–125` `ADR-0063:39–47` | No field in the response. The link opens ADR-0063. |
| `docs/ARCHITECTURE.md:913–914` Only the text setting adds the question, answer and citations. | `src/deploydesk/obs.py:44–52` `tests/test_obs.py:83–100` | The enabled case has all three. The disabled case omits them. |
| `docs/ARCHITECTURE.md:914–915` The log adds the chunks given to the answer model, with text. | `src/deploydesk/obs.py:50,96–101` `tests/test_app.py:1724–1735` | The test compares two chunks and raw text, in prompt order. |
| `docs/ARCHITECTURE.md:2212` Decision link for the account fact comparison. | `docs/adr/0062-the-check-compares-a-drafts-account-facts-with-the-record.md:26–48` `src/deploydesk/answer.py:505–535,1425–1428` | The comparison still runs after the form and citation checks. |
| `docs/ARCHITECTURE.md:2213` Decision link for reply confidence removal. | `ADR-0063:39–48` `src/deploydesk/answer.py:214–217` | The link names the new three-field shape. |
| `docs/adr/README.md:90` Meaning and old range of `confidence` in the two ADRs. | `docs/adr/0046-request-log-carries-the-evidence.md:23` `ADR-0063:23–28` `b610b39:src/deploydesk/schema.py:125` | 0 and 1 both passed. The two out-of-range values each got a repair. |
| `docs/adr/README.md:90` ADR-0063 removed confidence. | `ADR-0063:37–48` `src/deploydesk/schema.py:122–125` | The reply has no score. |
| `docs/adr/README.md:274` ADR-0046's title and text-setting evidence rule. | `docs/adr/0046-request-log-carries-the-evidence.md:1,16–26` `b610b39:src/deploydesk/obs.py:46–53` | The old enabled log held chunks, look-up evidence, citations and confidence. |
| `docs/adr/README.md:274` A request id, prompt version and answer model on every request log line. | `src/deploydesk/obs.py:64–69` `tests/test_app.py:1706–1721` | All three keys remain. The model name is empty if the request built no client. |
| `docs/adr/README.md:274` ADR-0063 supersedes the confidence part. | `ADR-0063:5–6` `src/deploydesk/obs.py:44–52` | The log drops that one field. |
| `docs/adr/README.md:290` ADR-0063 title and link. | `ADR-0063:1` | Link, title and target agree. |
| `docs/adr/README.md:290` Ask for text, citations and handoff flag. | `src/deploydesk/answer.py:214–217` | Three fields. |
| `docs/adr/README.md:290` Returned, logged and saved answers omit confidence. | `src/deploydesk/schema.py:122–125,521,590–604` `src/deploydesk/obs.py:46–52` | New structured output omits it in each place. |
| `docs/prompt-loop.md:451–452` `unreadable` includes a cut-off line or an invalid field, for example a blank request id. | `prompt_loop/read_logs.py:107–112,155–187,209–217` `prompt_loop/tests/test_read_logs.py:438–458` | The fixture with a single space as its id counts `unreadable 1` and saves zero answers. |
| `docs/prompt-loop.md:640–641` The second `unreadable` explanation gives the same example. | `prompt_loop/read_logs.py:107–112,209–217` `prompt_loop/tests/test_read_logs.py:445–456` | The two instructions use the same classification. |
| `docs/reference.md:148` `LOG_ANSWER_TEXT`: optional, default `false`. | `src/deploydesk/config.py:756–764` | The default empty setting evaluates false. |
| `docs/reference.md:148` Only `true` adds question text, answer text and citations. | `src/deploydesk/obs.py:44–52` `tests/test_obs.py:83–100` | All three keys appear when enabled. |
| `docs/reference.md:148` `passages` gets the text of the chunks given to the answer model. | `src/deploydesk/obs.py:50,96–101` `tests/test_app.py:1724–1735` | The two chunks in the HTTP test match the log. |
| `docs/reference.md:148` `tool_evidence` joins argument values and records again at request end. | `src/deploydesk/app.py:276–296` `src/deploydesk/obs.py:53–60` `src/deploydesk/tools.py:710–760` | Successful look-ups can contribute a record. The renewal probe had an empty list. |
| `docs/reference.md:148` Capital letters and surrounding spaces don't matter. | `src/deploydesk/config.py:764` | ` TRUE ` evaluates true. |
| `docs/reference.md:148` `make loop-read-logs` needs the text setting. | `prompt_loop/read_logs.py:31–33,209–217,332–337` `prompt_loop/tests/test_read_logs.py:120–140` | Text off leaves required evidence out. |
| `docs/reference.md:148` Keep the setting off for real customer data. | `src/deploydesk/obs.py:46–56` `docs/threat-model.md:189–192` | The enabled probe logged the full question and answer. |
| `docs/running.md:283` The local service success prints JSON. | `src/deploydesk/app.py:231,295–296` `tests/test_app.py:1703–1717` | The local HTTP probe got status 200 and JSON. |
| `docs/running.md:283–284` Local JSON field names. | `src/deploydesk/schema.py:122–125` | `text`, `citations`, `needs_escalation`, `proposal_id`. |
| `docs/running.md:284–285` True means a billing specialist must answer. | `src/deploydesk/schema.py:113–114` `src/deploydesk/answer.py:1153–1157,1195–1214` | The probe's grounded answer was false. A no-evidence decline was true. |
| `docs/running.md:424` The second service success prints JSON. | `src/deploydesk/app.py:231,295–296` | Same route and response model. |
| `docs/running.md:424–425` Second service JSON field names. | `src/deploydesk/schema.py:122–125` | The same four keys. |
| `docs/running.md:425–426` True means a billing specialist must answer. | `src/deploydesk/schema.py:113–114` `src/deploydesk/answer.py:1153–1157,1195–1214` | Same flag. |
| `docs/running.md:584` The container example's success prints JSON. | `src/deploydesk/app.py:231,295–296` | Same route and response model. |
| `docs/running.md:584–585` Container JSON field names. | `src/deploydesk/schema.py:122–125` | The same four keys. |
| `docs/running.md:585–586` True means a billing specialist must answer. | `src/deploydesk/schema.py:113–114` `src/deploydesk/answer.py:1153–1157,1195–1214` | Same flag. |
| `docs/running.md:3928–3930` The draft page's chunks, returned record and quoted message come from the recording. | `dev/demo-site/checks/steps.mjs:503–521` `site/js/draft.js:45–71,84–93` | The account example displayed eight chunks, one Growth record and the customer quote. |
| `docs/running.md:3930` The draft's words, citations and handoff choice come from the recording. | `dev/demo-site/checks/steps.mjs:297–306,500–502` `site/js/reply.js:103–111` | The account draft had two citations and no handoff. Slack had zero citations and handed off. |
| `docs/running.md:3930–3931` Ticket request count and step tokens come from the recording. | `dev/demo-site/checks/steps.mjs:523–524` `site/js/draft.js:94–103` | The account run displayed zero ticket requests and 3,403 in / 241 out. Slack displayed 3,190 in / 104 out. |
| `docs/running.md:3972–3973` Write a draft lists the fields the code asks for. | `tests/test_demo_steps.py:356–362` `site/steps/draft/index.html:449–478` `src/deploydesk/answer.py:214–217` | Three matching names in order. |
| `docs/threat-model.md:189–190` The enabled log adds the full question, answer, chunk text and citations. | `src/deploydesk/obs.py:46–52` `tests/test_obs.py:83–100` | All are selected when enabled. Confidence is absent. |
| `docs/threat-model.md:190–192` It joins each look-up's argument values and matching account record again. | `src/deploydesk/obs.py:53–60` `src/deploydesk/tools.py:710–760` | The code calls the record reader after the answer. A failed look-up has no returned record. |
| `docs/threat-model.md:192` The same test checks both log settings. | `tests/test_obs.py:28–35,83–100` | `True` and `False` variants. |
| `src/deploydesk/schema.py:119–120` Earlier saved answers hold `confidence` and a model may still send it. | `prompt_loop/tests/fixtures/saved_answer_2026_09_20.jsonl:1` `tests/test_answer.py:177–184` | The historical saved-answer fixture contains it. The stand-in sends `0.8`. |
| `src/deploydesk/schema.py:120–121` Pydantic ignores the undeclared field and both forms still load. | `tests/test_answer.py:186–192` `prompt_loop/tests/test_saved_answers.py:24–36` | Both cases load and their serialized answers omit confidence. |
| `src/deploydesk/schema.py:590` Earlier eval results held `answer_confidence`. | `evals/results/sample-case-result.jsonl:1` `b610b39:src/deploydesk/schema.py:597` | The sample holds the historical score. |
| `src/deploydesk/schema.py:590–591` Pydantic reads past it. | `tests/test_schema.py:23–35` `src/deploydesk/schema.py:818–822` | The sample loads with the same id and text. Its model dump omits the field. |

## ADR-0063

### Context, decision and edge cases

| Statement | Where it holds | Value on today’s data |
| --- | --- | --- |
| `ADR-0063:1` A reply has no confidence score. | `src/deploydesk/schema.py:122–125` | Four HTTP keys, with no confidence field. |
| `ADR-0063:3` Accepted. | `dev/milestones/milestone-12-ring10-recorded-mode.md:1519–1522` | The acceptance records the earlier decision to remove the field. |
| `ADR-0063:4` 2026-12-11. | `89ee3bd:src/deploydesk/answer.py:214–217` `LEARNINGS.md:4215` | The recorded change and commit date are December 11. |
| `ADR-0063:5–6` Supersedes only ADR-0046's confidence field. | `docs/adr/0046-request-log-carries-the-evidence.md:19–26` `src/deploydesk/obs.py:44–92` | Comparing the log writers across revisions shows only `confidence` removed. |
| `ADR-0063:10` A support agent uses `POST /query`. | `src/deploydesk/app.py:231–242` | The stand-in HTTP replay succeeded. |
| `ADR-0063:10–11` The question goes through named steps. | `src/deploydesk/answer.py:1585–1653` | The replay used the answer graph. Its search, draft and check all ran once. |
| `ADR-0063:13` Plan can start a search or look-up. | `src/deploydesk/answer.py:940–970` | It chose search for the renewal question. |
| `ADR-0063:14` Search returns chunks, short pieces of policies. | `src/deploydesk/answer.py:982–1003` `src/deploydesk/retrieve.py:260–298` `README.md:156–158` | Eight real chunks in the README run and one supplied chunk in the HTTP probe. |
| `ADR-0063:15–16` Write a draft asks the answer model to draft a JSON reply with named fields. | `src/deploydesk/answer.py:214–217,386–396,1058–1099` `src/deploydesk/prompts/answer_draft.txt:6` | Text, citations and handoff flag. |
| `ADR-0063:17` Check the result tests the requested fields. | `src/deploydesk/answer.py:469–473,1425–1429` `src/deploydesk/schema.py:122–140` | The parsed answer requires text, citations with two string values each, and a handoff flag that can be read as a boolean. |
| `ADR-0063:17–18` This record calls Check the result “the check”. | `ADR-0063:17,50,55,149` `src/deploydesk/answer.py:1110–1131` | The shortened label points to the one step. |
| `ADR-0063:18–19` A failed reply can get a model repair. | `src/deploydesk/answer.py:1429–1438,1454–1461` `docs/adr/0058-two-repairs-each-told-the-reason.md:22–40` | A repair gets the original prompt, latest failed reply and reason while a repair remains. |
| `ADR-0063:20–21` Answer review is off by default and can use a second model. | `src/deploydesk/config.py:615–635` `src/deploydesk/answer.py:1233–1257` | Blank `REVIEWER_MODEL` produced no answer-review call in the probe. |
| `ADR-0063:23–24` The old reply asked for four fields, including confidence and the handoff flag. | `b610b39:src/deploydesk/answer.py:214–217` `b610b39:src/deploydesk/schema.py:117–126` | The old rendered prompt shows all four. `needs_escalation` says whether the billing specialist must answer. |
| `ADR-0063:25` The only confidence instruction was `"confidence": float`. | `b610b39:src/deploydesk/answer.py:214–217` `b610b39:src/deploydesk/prompts/answer_draft.txt:6` | Rendering the old instruction gave the field and the type alone. |
| `ADR-0063:25–26` The old check required 0 to 1. | `b610b39:src/deploydesk/schema.py:125` `b610b39:src/deploydesk/answer.py:1427–1479` | 0 and 1 passed first time. Missing, −0.01 and 1.01 each made one repair call. |
| `ADR-0063:26` The score drove no other step. | `b610b39:src/deploydesk/answer.py:383,645–656,718,1466` `b610b39:src/deploydesk/offline/eval.py:1421` `b610b39:src/deploydesk/obs.py:52` | The checked number flowed to output and records. Probes with valid endpoints made the same decisions. |
| `ADR-0063:26–27` Code could write a reply with confidence zero, for example a decline. | `b610b39:src/deploydesk/answer.py:739–752,1225` | An empty-search decline returned `0.0` and `needs_escalation=true`. |
| `ADR-0063:27–28` The offline fallback used shared words and search score without a model call. | `b610b39:src/deploydesk/answer.py:307–384,645–656` | Its calculation used 75% word coverage and 25% of the first cited chunk's score after scaling. |
| `ADR-0063:30` The number went out. | `b610b39:src/deploydesk/app.py:231,296` `b610b39:src/deploydesk/schema.py:125` | The old answer model serialized the field. |
| `ADR-0063:30–32` The old HTTP reply, text-enabled request log, CLI trace and eval row held it. | `b610b39:src/deploydesk/obs.py:46–53` `b610b39:src/deploydesk/cli.py:252–260` `b610b39:src/deploydesk/offline/eval.py:1421` `evals/results/sample-case-result.jsonl:1` | HTTP and log key `confidence`, CLI `confidence=…`, scoring row `answer_confidence`. |
| `ADR-0063:32–33` One request log line for each answered request, with answer text when enabled. | `src/deploydesk/app.py:285–296` `src/deploydesk/obs.py:46–51,61–92` | One JSON request log was captured for the single HTTP probe. |
| `ADR-0063:33–34` The demo showed confidence beside each answer. | `b610b39:site/steps/answer/index.html:363–369` `b610b39:site/js/end.js:60–69` `b610b39:site/index.html:211–224` | **Doesn't hold (B).** Both Answer deep-dive examples had the score. The home page's replies had no confidence display. |
| `ADR-0063:34–35` The number could be mistaken for a measured probability. | `b610b39:src/deploydesk/answer.py:214–217,645–656` `b610b39:site/steps/answer/index.html:210–211` | The old page displayed a score on a 0 to 1 scale. The model prompt gave it no measurement. |
| `ADR-0063:35` Defining that measurement would need labels and a measurement. | `dev/milestones/milestone-12-ring10-recorded-mode.md:1519–1521` `b610b39:src/deploydesk/answer.py:214–217` | Design rationale. The old code provides neither calibration labels nor a measured probability. |
| `ADR-0063:39` The answer model's reply asks for three fields. | `src/deploydesk/answer.py:214–217,386–416` | Text, citations and handoff flag. |
| `ADR-0063:39–40` New returned, logged and saved answers have no confidence field. | `src/deploydesk/schema.py:122–125,521,590–604` `src/deploydesk/obs.py:46–52` | Current structured outputs omit it, including when a stand-in sends `0.8`. |
| `ADR-0063:44–45` Draft, repair and revision ask for three fields with no changed prompt file. | `src/deploydesk/answer.py:214–217,386–416,460–466` `src/deploydesk/prompts/answer_repair.txt:1–4` | `git diff` found zero changed files under `src/deploydesk/prompts/`. Repair reuses the rendered shape. |
| `ADR-0063:46–47` HTTP, request log, CLI trace and eval rows leave it out. | `src/deploydesk/app.py:231,285–296` `src/deploydesk/obs.py:46–52` `src/deploydesk/cli.py:252–260` `src/deploydesk/offline/eval.py:1413–1429` | No field in the HTTP or CLI replay. The scored-result writer also omits it. |
| `ADR-0063:48` The offline fallback computes none and code-written replies carry none. | `src/deploydesk/answer.py:307–384,720–734,1195–1214` | The fresh-index answer and empty-search decline both omit it. |
| `ADR-0063:50` The check still reads text, citations and handoff flag. | `b610b39:src/deploydesk/schema.py:124–141` `src/deploydesk/schema.py:122–140` `src/deploydesk/answer.py:1425–1429` | All three requirements remain. The citation and account fact checks still run. |
| `ADR-0063:51` Repairs and limits stay the same. | `src/deploydesk/config.py:39–48,174–175` `src/deploydesk/answer.py:1409–1438,1454–1461` | The default remains two repairs. Confidence no longer triggers them. |
| `ADR-0063:55` A reply that still sends confidence can pass under the stated checks. | `tests/test_answer.py:171–192` `src/deploydesk/answer.py:469–473` | The otherwise valid old reply with `0.8` was sufficient after one call. |
| `ADR-0063:55–56` The check ignores the extra field and the answer carries none. | `src/deploydesk/schema.py:119–125` `tests/test_answer.py:184–192` | No confidence in the answer, `answer_completed` or `answer_trace`. |
| `ADR-0063:57` The named answer-check test exists and asserts acceptance. | `tests/test_answer.py:171–192` | Both variants assert `sufficient`, no serialized confidence and one model call. |
| `ADR-0063:58` An old saved answer with confidence still loads. | `prompt_loop/tests/fixtures/saved_answer_2026_09_20.jsonl:1` `prompt_loop/tests/test_saved_answers.py:24–36` | Its evidence and text survive and its serialized answer omits confidence. |
| `ADR-0063:59` The named saved-answer test exists and asserts that load. | `prompt_loop/tests/test_saved_answers.py:19–36` | It loads the September 20 fixture, checks six defaults and compares the full result with confidence removed. |
| `ADR-0063:60` An old eval result with `answer_confidence` still loads. | `evals/results/sample-case-result.jsonl:1` `tests/test_schema.py:23–35` | The result has the old id and answer text. |
| `ADR-0063:61` The named eval result test exists and asserts that load. | `tests/test_schema.py:23–35` | It checks the raw field, calls the shared loader and verifies that the dump leaves it out. |
| `ADR-0063:62` An old request log line still becomes a saved answer. | `prompt_loop/read_logs.py:139–151` `prompt_loop/tests/test_read_logs.py:51–70` | The old-log fixture saves three complete answers. |
| `ADR-0063:63` The named `[old-log]` test exists and checks the conversion. | `prompt_loop/tests/test_read_logs.py:51–94` | It keeps the old fields in the log fixture and expects exactly the three answer fields after conversion. |
| `ADR-0063:65` The change records nothing new. | `src/deploydesk/schema.py:122–125,590–604` `src/deploydesk/obs.py:44–92` | Fields added to the reply, log and scoring schema: zero. |
| `ADR-0063:65–66` Earlier files keep the field and readers skip it. | `prompt_loop/tests/fixtures/saved_answer_2026_09_20.jsonl:1` `evals/results/sample-case-result.jsonl:1` `prompt_loop/read_logs.py:139–145` | Both historical fields remain in the original files. The loaders omit them from new objects. |

### Before and after diagrams

| Statement | Where it holds | Value on today’s data |
| --- | --- | --- |
| `ADR-0063:72` Before diagram title. | `b610b39:src/deploydesk/answer.py:214–217` | It depicts the old draft fields. |
| `ADR-0063:76` Before description, the draft asked for four fields including confidence. | `b610b39:src/deploydesk/answer.py:214–217,405–416` | Four in the rendered old draft prompt. |
| `ADR-0063:76` Before description, the check read form, citations and the confidence range. | `b610b39:src/deploydesk/schema.py:125–142` `b610b39:src/deploydesk/answer.py:1444–1449` | Old confidence range 0 to 1 inclusive. Account facts were also checked when a record existed. |
| `ADR-0063:76` Before description, a failure got a repair while one was left and the reply went back through the check. | `b610b39:src/deploydesk/answer.py:1427–1479` | Each old malformed confidence probe made one repair and passed on the next reply. |
| `ADR-0063:76` Before description, a passed reply and text-enabled log carried the confidence. | `b610b39:src/deploydesk/schema.py:125` `b610b39:src/deploydesk/obs.py:44–53` | Old response probes kept the accepted number. The nearby context states the log setting. |
| `ADR-0063:77` Before node “Write a draft”, four fields. | `b610b39:src/deploydesk/answer.py:214–217` | Four. |
| `ADR-0063:78` Before node “Check the result”, form, citations and confidence 0 to 1. | `b610b39:src/deploydesk/answer.py:1444–1449` `b610b39:src/deploydesk/schema.py:125` | Same three items from the diagram's field comparison. |
| `ADR-0063:79` Before node “Repair, while one is left”. | `b610b39:src/deploydesk/answer.py:1456–1460,1476–1479` | The first failing response makes a repair when allowed. |
| `ADR-0063:80` Before node “Reply and log line, with the confidence”. | `b610b39:src/deploydesk/schema.py:125` `b610b39:src/deploydesk/obs.py:46–53` | Present on the response and on an enabled request log. |
| `ADR-0063:81` Before draft-to-check arrow. | `b610b39:src/deploydesk/answer.py:1128–1135` | A readable model response enters validation. |
| `ADR-0063:82` Before “Passes” arrow towards output. | `b610b39:src/deploydesk/answer.py:1171–1176,1250–1273` | The checked answer continues. The diagram focuses on the changed fields. |
| `ADR-0063:83` Before “Fails” arrow towards repair. | `b610b39:src/deploydesk/answer.py:1449–1460` | One repair for each probed invalid confidence. |
| `ADR-0063:84` Before “Repaired reply” arrow back to the check. | `b610b39:src/deploydesk/answer.py:1432–1446,1476–1479` | The repaired reply passed the loop's next check. |
| `ADR-0063:93` After diagram title. | `src/deploydesk/answer.py:214–217` | It depicts today's draft fields. |
| `ADR-0063:97` After description, the draft asks for three fields and no confidence. | `src/deploydesk/answer.py:214–217,386–396` | Three in the rendered current prompt. |
| `ADR-0063:97` After description, it checks form and citations and ignores a confidence. | `src/deploydesk/answer.py:469–473,1425–1429` `src/deploydesk/schema.py:122–140` | Confidence 0.8 and both out-of-range numbers passed the first check. The account fact check still follows. |
| `ADR-0063:97` After description, repairs still return to the check. | `src/deploydesk/answer.py:1414–1438,1454–1461` | The same loop checks the replacement reply. |
| `ADR-0063:97` After description, a passed reply and request log omit confidence. | `src/deploydesk/app.py:285–296` `src/deploydesk/obs.py:46–52` | Both omitted it in the HTTP replay. |
| `ADR-0063:98` After node “Write a draft”, three fields. | `src/deploydesk/answer.py:214–217` | Three. |
| `ADR-0063:99` After node “Check the result”, form and citations. | `src/deploydesk/answer.py:1425–1429` `src/deploydesk/schema.py:122–140` | Both still run. An account record can add an account fact check. |
| `ADR-0063:100` After node “Repair, while one is left”. | `src/deploydesk/answer.py:1436–1438,1454–1461` | Default limit: two. |
| `ADR-0063:101` After node “Reply and log line, with no confidence”. | `src/deploydesk/schema.py:122–125` `src/deploydesk/obs.py:46–52` | The HTTP body and log omitted it. |
| `ADR-0063:102` After draft-to-check arrow. | `src/deploydesk/answer.py:1104–1131` | A readable model response enters validation. |
| `ADR-0063:103` After “Passes” arrow towards output. | `src/deploydesk/answer.py:1150–1157,1227–1253` | The checked answer continues. The probe reached the end with answer review off. |
| `ADR-0063:104` After “Fails” arrow towards repair. | `src/deploydesk/answer.py:1429–1438` | The failure reason enters the repair prompt while a repair remains. |
| `ADR-0063:105` After “Repaired reply” arrow back to the check. | `src/deploydesk/answer.py:1414–1429,1454–1461` | The replacement enters the next check. |
| `ADR-0063:112–113` The prompt asks for one fewer field, the check drops its validation and neither output carries it. | `b610b39:src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:214–217,469–473` `src/deploydesk/obs.py:46–52` | Four before and three after. Both the HTTP response and the log omit confidence. |

### Worked example

I replayed the exact 40-day question at `89ee3bd` through `POST /query`, using one real refund-policy sentence in a stand-in search result and a stand-in model that sent `confidence: 0.8`. The two named tests use separate questions and fixtures. The result column distinguishes their assertions from what the additional replay established.

| Statement | Where it holds | Value on today’s data |
| --- | --- | --- |
| `ADR-0063:117` Example title, a reply still sends confidence. | `tests/test_answer.py:171–184` | The `[old-reply]` stand-in sends `0.8`. |
| `ADR-0063:119–120` An answer model could keep sending a formerly requested field. | `b610b39:src/deploydesk/answer.py:214–217` `tests/test_answer.py:177–184` | The stand-in reproduces that case deliberately. |
| `ADR-0063:124` Diagram description, support agent asks about a refund after 40 days on a renewal. | `README.md:153` `src/deploydesk/app.py:231–234` | The additional HTTP replay used those exact words. |
| `ADR-0063:124` Diagram description, Plan starts search and search returns chunks. | `src/deploydesk/answer.py:959–970,982–1003` | One search and one returned chunk in the replay. |
| `ADR-0063:124` Diagram description, Write a draft sends a three-field prompt. | `src/deploydesk/answer.py:214–217,386–396,1073–1099` | The replay sent text, citations and `needs_escalation` as the requested fields. |
| `ADR-0063:124` Diagram description, the model replies with the three fields and a confidence. | `tests/test_answer.py:177–181,2230–2242` | The `0.8` stand-in supplies them. The app test uses the current shape. |
| `ADR-0063:124` Diagram description, the check ignores confidence and passes the reply. | `tests/test_answer.py:184–192` | `sufficient` and one call. The replay's request log also recorded `sufficient`. |
| `ADR-0063:124` Diagram description, the body and request log omit the field. | `tests/test_app.py:1715–1719` `src/deploydesk/app.py:285–296` | The app test and the replay both confirm omission in both places. |
| `ADR-0063:125` Participant label, Support agent. | `src/deploydesk/app.py:231–245` | The replay's caller sends the question. |
| `ADR-0063:126` Participant label, Plan the next step. | `src/deploydesk/answer.py:940–970` | It started the search, then planned the draft. |
| `ADR-0063:127` Participant label, Search the policies. | `src/deploydesk/answer.py:982–1003` | Search returned one policy chunk in the replay. |
| `ADR-0063:128` Participant label, Write a draft. | `src/deploydesk/answer.py:1058–1099` | This step made the stand-in model call. |
| `ADR-0063:129` Participant label, Answer model. | `src/deploydesk/answer.py:1073–1099` `tests/test_answer.py:177–184` | The stand-in returned JSON. |
| `ADR-0063:130` Participant label, Check the result. | `src/deploydesk/answer.py:1110–1157` | The check recorded `sufficient`. |
| `ADR-0063:131` Participant label, Request log. | `src/deploydesk/app.py:285–294` `src/deploydesk/obs.py:61–92` | One line for the replayed request. |
| `ADR-0063:132` Support agent sends the exact question. | `README.md:153` `src/deploydesk/app.py:231–234` | The local HTTP probe sent this question. The test questions are different. |
| `ADR-0063:133` “No search has run yet.” | `src/deploydesk/answer.py:819–828,959–963` | The first plan started a search. |
| `ADR-0063:134` Search returns chunks. | `src/deploydesk/answer.py:989–1003` | The probe search returned `refunds-policy.md::chunk-0`. |
| `ADR-0063:135` “The search has run.” | `src/deploydesk/answer.py:959–970,999–1003` | Nonempty chunks lead the next plan to draft. |
| `ADR-0063:136` The draft prompt asks for three fields. | `src/deploydesk/answer.py:214–217,386–396` | The stand-in captured the instruction with those three fields. |
| `ADR-0063:137` The model sends three fields plus confidence directly to Check. | `tests/test_answer.py:177–186` `src/deploydesk/answer.py:1073–1131` | **Doesn't hold (C).** The four fields reached the check. The model returns its response to Write a draft, which passes it along to Check. |
| `ADR-0063:138` Check sends the final answer to the support agent. | `src/deploydesk/answer.py:1227–1253` `src/deploydesk/app.py:276–296` | **Doesn't hold (C).** Check returns a checked draft. With answer review off the review step completes it, and the HTTP handler sends the answer. |
| `ADR-0063:139` Check writes the request log after sending the answer. | `src/deploydesk/app.py:285–296` `src/deploydesk/obs.py:61–92` | **Doesn't hold (D).** The HTTP handler logs first, then returns the answer. The replay captured one `request_completed` line. |
| `ADR-0063:142` Step 1, send the 40-day renewal question to `POST /query`. | `README.md:153` `tests/test_answer.py:184` `tests/test_app.py:1703–1705` `src/deploydesk/app.py:231–234` | The replay sent the exact question. The old-reply test invokes the graph with “When is payment due?” The HTTP test sends “What is the renewal refund policy?” |
| `ADR-0063:143` Step 1, answer review off and text logging on. | `src/deploydesk/config.py:615–635,756–764` `tests/test_app.py:1665–1676` | The replay explicitly used both settings. The HTTP test varies text logging and uses the default answer review. |
| `ADR-0063:144–145` Step 2, Plan starts a search that returns chunks such as `refunds-policy.md::chunk-0`. | `src/deploydesk/answer.py:959–970,982–1003` `tests/test_answer.py:177–184` `tests/test_app.py:1683–1686,1701` `data/corpus/refunds-policy.md:7` | The replay used the named chunk. The old-reply test pins `policy::0`; the HTTP test pins `policy-1` and `policy-2`. |
| `ADR-0063:145` Step 2, Write a draft sends the draft prompt. | `src/deploydesk/answer.py:1058–1099` `tests/test_app.py:1687–1695,1706–1707` | The HTTP test captures each prompt; the replay captured one. |
| `ADR-0063:145–146` Step 2, the draft prompt asks for text, citations and handoff flag. | `src/deploydesk/answer.py:214–217,386–396` `tests/test_answer.py:184–192` | The replay checked the rendered line. The old-reply test checks the result and count. |
| `ADR-0063:147–148` Step 3, the answer model sends confidence as an extra field. | `tests/test_answer.py:177–184` `tests/test_app.py:1652–1662,1695` | The old-reply variant and the replay send `0.8`. The HTTP test's stand-in sends only the current fields. |
| `ADR-0063:149` Step 4, the required fields pass the check. | `src/deploydesk/answer.py:1425–1452` `tests/test_answer.py:184–188` | The graph test and the replay both pass. |
| `ADR-0063:149–150` Step 4, the extra field spends no repair. | `tests/test_answer.py:186–192` | One call exactly, with no repair. |
| `ADR-0063:150` Step 4, the trace records `sufficient`. | `tests/test_answer.py:186` `src/deploydesk/answer.py:1153–1157` | `['sufficient']` in the test and in the replay log. |
| `ADR-0063:151–152` Step 5, the HTTP body returns four keys with null `proposal_id`. | `src/deploydesk/schema.py:122–125` `src/deploydesk/app.py:231,295–296` `tests/test_app.py:1715–1719,1736` | All four keys and `null` confirmed in the replay. The named HTTP test checks omitted confidence and citation equality, with no exact key-set or null-id assertion. |
| `ADR-0063:152` Step 5, the HTTP body omits confidence. | `tests/test_app.py:1716–1718` | Asserted in all four HTTP test variants and in the replay. |
| `ADR-0063:153` Step 6, the enabled log holds question, answer and citations without confidence. | `src/deploydesk/obs.py:46–52` `tests/test_app.py:1718,1724–1738` `tests/test_obs.py:87–100` | The replay has all three. The named HTTP test checks citations and omitted confidence. The logging unit test checks question and answer text. |
| `ADR-0063:151–153` Numbered order of the body and log steps. | `src/deploydesk/app.py:285–296` | **Doesn't hold (D).** The numbered order puts the response ahead of the request log. The handler emits the log before returning the body. |
| `ADR-0063:155` The old-reply test is the test of this example. | `tests/test_answer.py:171–192` `tests/test_app.py:1683–1707,1715–1738` | **Doesn't hold (E).** Both test names exist. The first verifies compatibility in the graph on a payment question. The second verifies HTTP output and its log on a different renewal question using the current reply shape. |
| `ADR-0063:156` The old-reply test pins one chunk with one sentence. | `tests/test_answer.py:177–184` | One `policy::0` chunk: “Payment is due in 30 days.” |
| `ADR-0063:157–158` The named app test checks `POST /query` and the request log. | `tests/test_app.py:1665–1676,1703–1739` | Four variants confirm status, omitted confidence and matching request id. The enabled variants also compare citations and evidence. |

### Alternatives, consequences and figures

| Statement | Where it holds | Value on today’s data |
| --- | --- | --- |
| `ADR-0063:162–163` Defining the score would need labels and a paid measurement. | `dev/milestones/milestone-12-ring10-recorded-mode.md:1519–1521,1530` `b610b39:src/deploydesk/answer.py:214–217` | This is an alternative design. The old score provided no measurement of right and wrong answers. |
| `ADR-0063:163` No application step would use the measured value yet. | `b610b39:src/deploydesk/answer.py:373–383,646–656,718,1466` | The old step checked the range. No route used the value of an accepted score. |
| `ADR-0063:164` Keeping the field and describing it as the model's guess was an alternative. | `dev/milestones/milestone-12-ring10-recorded-mode.md:1515–1522` `b610b39:site/steps/answer/index.html:210–211` | The old card called it the answer model's score. The chosen rule removes it. |
| `ADR-0063:164–165` Keeping the old field would still expose it to callers. | `b610b39:src/deploydesk/schema.py:125` `b610b39:src/deploydesk/app.py:231,296` | An old API consumer could read and act on any accepted number. |
| `ADR-0063:166` Asking for it and hiding it from the caller was an alternative. | `b610b39:src/deploydesk/answer.py:214–217` `ADR-0063:44–48` | The old request already supplies the first half of the proposed design. The chosen approach removes the request. |
| `ADR-0063:166–167` With the old prompt and check, omitting the field would still spend a repair. | `b610b39:src/deploydesk/schema.py:125` `b610b39:src/deploydesk/answer.py:1444–1479` | The missing-field probe spent one repair with the old code. |
| `ADR-0063:171` `POST /query` loses a field. | `b610b39:src/deploydesk/schema.py:124–127` `src/deploydesk/schema.py:122–125` | Five keys became four. |
| `ADR-0063:171` A caller finds `confidence` missing. | `tests/test_app.py:1715–1719` | Asserted for enabled and disabled logging. |
| `ADR-0063:172` Missing or out-of-range confidence no longer costs a repair. | `b610b39:src/deploydesk/schema.py:125` `src/deploydesk/answer.py:469–473,1425–1438` `src/deploydesk/schema.py:122–125` | Missing, −0.01 and 1.01 required 2 calls before and 1 after. Each checked answer then recorded `sufficient`. |
| `ADR-0063:173` Saved answers, eval rows and log lines from before still load. | `prompt_loop/tests/test_saved_answers.py:19–36` `tests/test_schema.py:23–35` `prompt_loop/tests/test_read_logs.py:51–70` | All three historical forms passed the named tests. |
| `ADR-0063:173–174` Demo recordings keep confidence and pages omit its display. | `site/data/recordings/tool_chained_current_plan_features.json:811` `site/data/recordings/oos_slack.json:668` `site/data/recordings/ans_dunning_timeline.json:713` `site/data/recordings/oos_payroll_tax.json:693` `site/js/end.js:60–70` | All 11 recording files hold a final score. None of the six rendered deep-dive examples displayed it. |
| `ADR-0063:175` The prompts changed and the prompt version stayed the same. | `tests/prompt_snapshots.jsonl:1,36,70,107,281` `src/deploydesk/prompting.py:20–26,43–53` | Changed rendered entries: 178. The function gave the same value at both commits. |
| `ADR-0063:175–176` The version is a 12-character hash of four prompt files. | `src/deploydesk/prompting.py:20–26,43–53` | SHA-256 takes the names, lengths and bytes of the draft, repair, revision and review files. The value is 12 hex characters. |
| `ADR-0063:176` `answer.py` holds the list of fields. | `src/deploydesk/answer.py:214–217` | The changed shape lives in Python. |
| `ADR-0063:176–177` Answers on both sides of this change share `f5650de87f82`. | `b610b39:src/deploydesk/prompting.py:20–53` `89ee3bd:src/deploydesk/prompting.py:20–53` | I ran `prompt_version()` out of each archived package. Both printed `f5650de87f82`. |
| `ADR-0063:177–178` The prompt loop improves prompt files and treats both hashes as today's prompts. | `prompt_loop/group.py:110–125,266–281` `src/deploydesk/prompting.py:20–22` | Both versions pass the same hash comparison. In a direct replay, both forms reached `not_judged` with matching provider, model and data and no judge-model row. |
| `ADR-0063:178–179` A retest may compare with a run from before. | `prompt_loop/retest.py:195–224,421–428,565–567` `prompt_loop/tests/test_retest.py:384–421,445–458` | The before-run lookup also checks clean tree, runner, complete question set, question-set hash, data, provider, model and readable checks. The probe selected 53 synthetic old-shape rows with matching metadata. It rejected them with a different prompt version. No existing local run qualified for the reference model. |
| `ADR-0063:179` No paid run has measured the change yet. | `dev/milestones/milestone-12-ring10-recorded-mode.md:1530,1578–1588` `evals/results/sample-case-result.jsonl:1` | F11 still owns the measurement. No local paid result on 2026-12-11 was available. |
| `ADR-0063:180–181` The parked loop still reads the retired field and fails there. | `improvement_loop/schema.py:168–186` `src/deploydesk/schema.py:590–618` `evals/results/sample-case-result.jsonl:1` | Offline conversion raised `AttributeError: 'CaseResult' object has no attribute 'answer_confidence'`. |
| `ADR-0063:182` ADR-0043 leaves repair of the parked loop to its restart. | `docs/adr/0043-park-coding-agent-loop-and-improve-prompts.md:151–158,185–191` | The restart must account for breaks while parked. |
| `ADR-0063:183–184` Revisit if a step needs to act on a measured score, for example a handoff threshold. | `src/deploydesk/answer.py:1153–1157,1227–1257` `dev/milestones/milestone-12-ring10-recorded-mode.md:1519–1522` | This is a future condition. Today's handoff uses the flag and the existing rules. |
| `ADR-0063:184` Such a change first needs labels and a measurement. | `dev/milestones/milestone-12-ring10-recorded-mode.md:1519–1522` `b610b39:src/deploydesk/answer.py:214–217` | The F7 decision records that requirement. |
| `dev/review_tools/figures.tsv:94` `40 days` in the example's diagram description. | `ADR-0063:124` `README.md:153` | Exact match. Forty is part of the synthetic question. |
| `dev/review_tools/figures.tsv:95` `40 days` in the diagram's first message. | `ADR-0063:132` `README.md:153` | Exact match to the question. |
| `dev/review_tools/figures.tsv:96` `40 days` in the first numbered step. | `ADR-0063:142` `README.md:153` | Exact match to the question. |

## Demo pages and scripts

| Statement | Where it holds | Value on today’s data |
| --- | --- | --- |
| `site/steps/draft/index.html:210` Image label describes a page with three fields. | `site/steps/draft/index.html:210–212` `src/deploydesk/answer.py:214–217` | Three bars and three requested fields. |
| `site/steps/draft/index.html:214` “Reply with the three fields only.” | `src/deploydesk/prompts/answer_draft.txt:6` `src/deploydesk/answer.py:214–217` | This is what the prompt asks the model to return. |
| `site/steps/draft/index.html:215` The linked fields are shown below. | `site/steps/draft/index.html:439,449–478` | The link reaches the section with three marked cards. |
| `site/steps/draft/index.html:258` Navigation label, “The reply, in three fields”. | `site/steps/draft/index.html:439,449–478` | The C link and destination agree. |
| `site/steps/draft/index.html:439` Section title, “The reply, in three fields”. | `site/steps/draft/index.html:449–478` `tests/test_demo_steps.py:356–362` | The browser showed the cards for text, citations and handoff. |
| `site/steps/draft/index.html:446` The prompt asks for three fields, and a model can omit one or reply with something else. | `src/deploydesk/prompts/answer_draft.txt:6` `src/deploydesk/answer.py:214–217,469–473,1425–1438` | The shape is in the prompt. The model can omit a required field or send extras. |
| `site/steps/draft/index.html:446` Check the result catches that. | `src/deploydesk/schema.py:119–140` `src/deploydesk/answer.py:469–473,1425–1438` | **Doesn't hold (F).** The check catches missing or invalid required fields. It accepts a valid reply with an extra field, including the retired score. |
| `site/steps/draft/index.html:446` A failed form check can ask the model for repair while one remains. | `src/deploydesk/answer.py:1429–1438,1454–1461` | The reason is sent with the original prompt and failed reply. |
| `site/steps/draft/index.html:446` Default repairs: 2. | `src/deploydesk/config.py:39–40,174–175` `src/deploydesk/answer.py:1409` | The browser rendered 2. |
| `site/steps/draft/index.html:446` An unreadable reply with no repair left leads to decline. | `src/deploydesk/answer.py:1436–1437,1483–1494,1195–1214` | The failed reply gets no additional call after the limit. |
| `site/steps/draft/index.html:522` HTML comment, templates supply worked example parts. | `site/js/draft.js:98–106` `site/js/example.js:105–114,156–178` | Both examples filled draft, arrow and path from their recording. |
| `site/steps/draft/index.html:523–524` HTML comment, the draft template has words, citations and one line for each handoff choice. | `site/steps/draft/index.html:528–535` `site/js/reply.js:103–110` | Two template lines for handoff, zero confidence fields. |
| `site/steps/draft/index.html:524` HTML comment, the script keeps the line that fits. | `site/js/reply.js:107–110` | Account draft showed no handoff. Slack showed handoff. Each displayed one choice. |
| `site/steps/draft/index.html:525–526` HTML comment, the ways template uses the recording's arrow id to show the page's words. | `site/js/draft.js:99` `site/js/example.js:105–114` | Both examples drew “The draft” leading to Check the result. |
| `site/steps/draft/index.html:526–527` HTML comment, the path template includes the route, its table and recording facts. | `site/js/example.js:134–178` | Both routes have a table and the date, model and two version values. |
| `site/steps/draft/index.html`, former confidence meter at 534. | `site/steps/draft/index.html:528–535` `site/js/draft.js:98` `site/data/recordings/tool_chained_current_plan_features.json:811` | The recording's `0.95` is still present. Neither draft example renders a meter. |
| `site/steps/check/index.html:71` Image label, a page being written, arrow and three-field reply. | `site/steps/check/index.html:71–77` | Three bars in the reply and the arrow from the draft. |
| `site/steps/check/index.html:81` The previous step asked for a three-field draft. | `src/deploydesk/answer.py:214–217,386–396` | Three in the instruction. This describes the current prompt. |
| `site/steps/check/index.html:86–96` Updated image shows a three-field reply beside four checks. | `site/steps/check/index.html:86–96,138–203` | Three reply bars and four ticks. The check count is separate from the field count. |
| `site/steps/check/index.html:141` A readable reply holds three fields of the right kind and nonempty text. | `src/deploydesk/schema.py:95–102,122–125` `src/deploydesk/answer.py:469–473` | **Doesn't hold (H).** Nonempty text is required. The raw handoff field can be a string or integer that Pydantic can read as a boolean. Both `"false"` and `0` passed on the first call. |
| `site/steps/check/index.html:142` Label introduces three fields. | `src/deploydesk/answer.py:214–217` | Three. |
| `site/steps/check/index.html:144` Field label, text. | `src/deploydesk/schema.py:122` | `text` is a nonempty string. |
| `site/steps/check/index.html:145` Field label, citations. | `src/deploydesk/schema.py:95–102,123` | `citations` is a list of document and chunk pairs. |
| `site/steps/check/index.html:146` Field label, whether a billing specialist must answer. | `src/deploydesk/schema.py:113–114,124` | `needs_escalation` is a boolean. |
| `site/steps/check/index.html:150` Image label, reply divided into three fields, with a tick. | `site/steps/check/index.html:150–154` | Three bars and one tick. |
| `site/steps/check/index.html:436` A repair reason can cite invalid JSON, the format carrying the three fields. | `src/deploydesk/answer.py:469–473,1429–1438,1524–1561` `src/deploydesk/prompts/answer_draft.txt:6` | A JSON parse failure has a repair reason. The request names three fields. |
| `site/steps/answer/index.html`, removed image label and ticks for confidence, formerly 205–208. | `b610b39:site/steps/answer/index.html:205–208` `site/steps/answer/index.html:186–211` | The card with a 0 to 1 scale is gone. The browser showed the three remaining cards. |
| `site/steps/answer/index.html`, removed “Its confidence” label and model-score description, formerly 210–211. | `b610b39:src/deploydesk/schema.py:125` `src/deploydesk/schema.py:122–125` | There is no longer a reply score to describe. |
| `site/steps/answer/index.html`, removed confidence meter, formerly 366. | `site/steps/answer/index.html:352–359` `site/js/end.js:60–70` | Dunning and payroll-tax still have `0.97` and `0.9` in their recordings. Neither reply rendered a confidence field. |
| `site/js/draft.js`, removed old comment listing the answer's confidence. | `89ee3bd:site/js/draft.js:12–14` `site/js/draft.js:98` | The current script reads draft text, citations and handoff only for its draft box. |
| `site/js/draft.js`, removed old comment on borrowing the final score if the draft went out. | `89ee3bd:site/js/draft.js:99–103` `site/js/draft.js:98` `site/js/reply.js:103–111` | The draft's own display needs no borrowed field. |
| `site/js/answer.js:15` The recorded answer contributes words, citations and handoff choice. | `site/js/answer.js:56–62` `site/js/end.js:60–69` | Dunning: two citations, no handoff. Payroll tax: one citation, handoff. |
| `site/js/end.js:6–7` The shared script draws the reply's words, citations and handoff choice. | `site/js/end.js:60–70` | Answer examples displayed the exact final text and the matching handoff line. |
| `site/js/end.js:8` It can draw total model calls and cost. | `site/js/end.js:77–85` `site/js/example.js:118` `site/js/run.js:115–122` `site/steps/decline/index.html:303` `site/steps/handoff/index.html:223` | Two supported display marks. No `data-run-took` mark remains. |
| `site/js/end.js:12–14` Page labels come from HTML, with home-page wording from `words.js` for counts and dollar amounts. | `site/js/end.js:61,78–85` `site/js/words.js:151` | **Doesn't hold (G).** The list of `words.js` values also includes “not known” when cost cannot be calculated. The later function comment correctly names this case. |
| `site/js/end.js:14–15` Displayed data is passed as text. | `site/js/end.js:61–68,83–85` `site/js/reply.js:72–90` `site/js/parts.js:114–143` `site/js/text.js:1–55` | The display uses text setters for reply content and labels. Chunk links use DOM attributes. |
| `site/js/end.js:18–20` The reply exposes `data-hands-off`, `data-reply-text`, cited chunk ids and the `cites` count. | `site/js/end.js:60–70` `site/steps/answer/index.html:352–359` | The two rendered reply slots have flags false and true, and citation counts 2 and 1. |
| `site/js/end.js:21–22` `data-run-calls` and `data-run-cost` expose the total calls and cost. | `site/js/end.js:77–85` `site/js/example.js:118` `site/js/run.js:115–122` | Calls sum recorded model calls. Cost sums available visit costs. |
| `site/js/end.js:73–74` `showRun` writes those two marks under `root`. | `site/js/end.js:77–85` | The function looks up each mark in the supplied element. |
| `site/js/end.js:74` An absent mark is skipped. | `site/js/end.js:83–85` | `setText` runs only when a marked element exists. |
| `site/js/end.js:75` Unknown cost uses the home page's wording. | `site/js/end.js:78–81` `site/js/run.js:115–122` `site/js/words.js:151` | A null cost uses `not known`. |
| `site/js/end.js`, removed comments about run time and the under-1-ms result. | `89ee3bd:site/js/end.js:22–23,74–82` `site/js/end.js:77–85` `site/steps/decline/index.html:303` `site/steps/handoff/index.html:223` | The deep-dive helper no longer computes a run time. The home page calculates time separately. |
| `dev/demo-site/checks/steps.mjs:17–19` The browser check compares draft input chunks, returned record, quoted message, words, citations, handoff, ticket count and tokens. | `dev/demo-site/checks/steps.mjs:297–306,500–524` | The draft examples compared their data successfully. Confidence has no comparison. |
| `dev/demo-site/checks/steps.mjs:933–934` The planted-draft labels match the failures the check expects. | `dev/demo-site/checks/steps.mjs:304–306,503–524,925–934,959–981` | The planted check expects changed chunks, plan, quote, citations, handoff and tokens. Score differences are no longer planted as a required failure. |

## Statements from `89ee3bd`

This section includes the comments and docstrings as committed. The two later comment date changes are checked separately above.

| Statement | Where it holds | Value on today’s data |
| --- | --- | --- |
| `dev/demo-design/inventory.md:135` Draft call and token counts are under `AnswerTrace.model_calls.draft`. | `src/deploydesk/schema.py:435–461` `src/deploydesk/request_calls.py:187–229` | The recorded account draft had one call, 3,403 input tokens and 241 output tokens. |
| `dev/demo-design/inventory.md:135` The final saved answer holds text, citations and handoff. | `src/deploydesk/schema.py:122–125,521` | The three named members are present. The next section also covers `proposal_id`. |
| `dev/demo-design/inventory.md:135` Code may replace the draft with a decline or handoff. | `src/deploydesk/answer.py:1195–1214` `src/deploydesk/schema.py:122–125` | The empty-search decline came from code. The graph can also decline when a generated draft fails. |
| `dev/demo-design/inventory.md:135` `SavedAnswer.prompt_version` fingerprints the prompt files. | `src/deploydesk/schema.py:526` `src/deploydesk/prompting.py:20–26,43–53` | Current version `f5650de87f82`. |
| `dev/demo-design/inventory.md:135` The saved-answer fields do not capture rejected drafts, raw model replies or rendered prompt text. | `src/deploydesk/schema.py:501–531` `src/deploydesk/answer.py:1135–1143` | Those materials are outside the saved-answer fields named in this table. The separate step recording captures selected draft data. |
| `dev/demo-design/inventory.md:185–186` The scored eval row copies three answer fields. | `src/deploydesk/offline/eval.py:1413–1429` `src/deploydesk/schema.py:590–618` | `answer_text`, `needs_escalation`, `citations`. |
| `dev/demo-design/step-events.md:134–135` A scored eval row has the trace of the run. | `src/deploydesk/offline/eval.py:1426–1429` `src/deploydesk/schema.py:602–613` | The trace is taken from the answer run. |
| `dev/demo-design/step-events.md:135–136` Three answer fields appear as top-level scored-row keys, such as `answer_text`. | `src/deploydesk/offline/eval.py:1413–1429` `dev/demo-design/step-events.toml:290–293` | Three named mappings. The score row lacks `tool_evidence` and `answer.proposal_id`. |
| `dev/demo-design/step-events.toml:149` Saved paths for the draft result. | `src/deploydesk/schema.py:101–102,122–125,521` | The mapping uses `answer.text`, `answer.citations.chunk_id` and `answer.needs_escalation`. |
| `dev/demo-design/step-events.toml:285–287` Comment on the scored row keeping the trace and the same-named fields. | `src/deploydesk/schema.py:517–531,593–622` `dev/demo-design/step-events.toml:290–291` | Eight names listed under `same`. One of them is `trace`. |
| `dev/demo-design/step-events.toml:287–288` The comment counts three copied answer fields and no fields for `lacks`. | `src/deploydesk/offline/eval.py:1413–1429` `dev/demo-design/step-events.toml:292–293` | Three mappings, two absent fields. |
| `dev/demo-design/step-events.toml:292` The three scored-row mappings. | `src/deploydesk/offline/eval.py:1413–1429` | The values are copied from the answer into the three listed row keys. |
| `prompt_loop/tests/test_read_logs.py:53` Both log shapes save the same three answers and count the blank question. | `prompt_loop/tests/test_read_logs.py:51–94` | Both variants passed. Their skip summary counts one blank question. |
| `prompt_loop/tests/test_saved_answers.py:20` The old answer keeps evidence, fills defaults and drops confidence. | `prompt_loop/tests/test_saved_answers.py:24–36` | The entire dump is compared with the fixture after removing the old key and filling six defaults. |
| `src/deploydesk/answer.py:216` The rendered draft/revision instruction drops `"confidence": float`. | `src/deploydesk/answer.py:214–217,386–416` `tests/prompt_snapshots.jsonl:1,107` | The new shape ends with `"needs_escalation": bool`. Repair carries the same instruction inside the original prompt. |
| `b610b39:src/deploydesk/answer.py:653` Removed rationale about capping the reranked score. | `b610b39:src/deploydesk/answer.py:645–656` `src/deploydesk/answer.py:630–642` | The old code capped raw score at 3 before scaling. The calculation is gone. |
| `b610b39:src/deploydesk/answer.py:655` Removed rationale about favoring term coverage over search score. | `b610b39:src/deploydesk/answer.py:650–656` `src/deploydesk/answer.py:365–384` | The old terms had weights 0.75 and 0.25. Neither feeds a score today. |
| `src/deploydesk/answer.py:377,691–703,1440–1445` Emitted records drop the score from `baseline_completed`, `answer_trace` and `answer_completed`. | `tests/test_answer.py:186–192,2064–2075` | All three assertions on log fields passed. |
| `src/deploydesk/cli.py:259` Printed trace still ends with decision and deficiency. | `src/deploydesk/cli.py:252–260` `tests/test_cli.py:163–166,207–211` | The line ends at `deficiency=none` for the fresh README run and `deficiency=missing_evidence` in the decline test. |
| `src/deploydesk/obs.py:27–28` With the toggle on, the log adds text, final chunks, look-up evidence and citations. | `src/deploydesk/obs.py:44–60,96–101` `tests/test_obs.py:83–100` | The opted-in fixture includes all four kinds. The field list drops confidence. |
| `src/deploydesk/obs.py:28–29` A failed join logs just the error type for the join, and the reply still succeeds. | `src/deploydesk/obs.py:53–60` `tests/test_app.py:1742–1780` | The test checks HTTP 200 after the failed join and tests the error field. |
| `b610b39:src/deploydesk/schema.py:113–116` Removed `Answer` docstring on the score's range, origin, weighting and use. | `b610b39:src/deploydesk/schema.py:125` `b610b39:src/deploydesk/answer.py:214–217,645–656` `src/deploydesk/schema.py:108–125` | The range and 75/25 description apply to the historical field. The current model omits the field and the docstring entry. |
| `89ee3bd:src/deploydesk/schema.py:119–120` Earlier saved answers held confidence and the answer model may still include it. | `prompt_loop/tests/fixtures/saved_answer_2026_09_20.jsonl:1` `tests/test_answer.py:177–184` | Old on-disk fixture plus a stand-in reply with `0.8`. The working tree dates the removal on December 11. |
| `89ee3bd:src/deploydesk/schema.py:120–121` Pydantic ignores the undeclared field for both forms. | `tests/test_answer.py:186–192` `prompt_loop/tests/test_saved_answers.py:24–36` | Both load with no confidence in the dump. |
| `b610b39:src/deploydesk/schema.py:564` Removed `CaseResult` docstring naming the returned score. | `b610b39:src/deploydesk/offline/eval.py:1421` `src/deploydesk/schema.py:590–618` | The old row copied the answer's score. The current result omits the field and docstring entry. |
| `89ee3bd:src/deploydesk/schema.py:590–591` Earlier eval results held `answer_confidence` and still load. | `evals/results/sample-case-result.jsonl:1` `tests/test_schema.py:23–35` | The sample loads with the same id and text. The working tree dates the removal on December 11. |
| `tests/test_answer.py:175` Both reply shapes are accepted and the answer and its logs omit confidence. | `tests/test_answer.py:171–192` | Two variants, each with a single model call and `sufficient`. |
| `tests/test_answer.py:1668` Expected form error for empty text. | `src/deploydesk/schema.py:122` `src/deploydesk/answer.py:1542–1560` `tests/test_answer.py:1665–1680` | The repair prompt gives `text: String should have at least 1 character`. |
| `tests/test_answer.py:1669` Expected form error for missing chunk id. | `src/deploydesk/schema.py:101–102` `src/deploydesk/answer.py:1542–1560` `tests/test_answer.py:1665–1680` | The same prompt gives `citations.0.chunk_id: Field required`. |
| `tests/test_answer.py:1733–1734` Expected form error for the handoff flag. | `src/deploydesk/schema.py:124` `src/deploydesk/answer.py:1542–1560` `tests/test_answer.py:1717–1738` | It names `needs_escalation` and reports that it cannot interpret the input as a boolean. |
| `tests/test_answer.py:2058` `caplog` captures the offline fallback log. | `tests/test_answer.py:2064–2075` `src/deploydesk/answer.py:377–383` | One `baseline_completed` record is unpacked and checked. |
| `b610b39:tests/test_answer.py:2128` Removed docstring on zero confidence with no query terms or chunks. | `b610b39:src/deploydesk/answer.py:645–648` `src/deploydesk/answer.py:630–642` | The old method returned 0 for each case. The score and its dedicated test are removed. |
| `tests/test_cli.py:210` Expected printed decline trace. | `src/deploydesk/cli.py:252–260` `tests/test_cli.py:173–211` | Ends with `decision=abstained deficiency=missing_evidence`, without the old `confidence=0.00`. |
| `tests/test_schema.py:24` The sample results load and drop the retired field on serialization. | `tests/test_schema.py:26–35` `evals/results/sample-case-result.jsonl:1` | The raw line has the field. The parsed result dump omits it. |

## Rendered prompt text from `89ee3bd`

The prompt snapshots store one rendered prompt per line. Each row below names one changed piece of prompt text at its line. The old and current snapshots have the same 347 case names. Exactly 178 prompts changed. The field list changed in 142 prompts. A serialized draft lost the old value in 108 prompts, including 72 that also had the changed field list. The prompt snapshot test reproduced the current bytes.

| Statement | Where it holds | Value on today’s data |
| --- | --- | --- |
| `tests/prompt_snapshots.jsonl:1` `answer.draft/marker_CONTEXT_END` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:386–396` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:2` `answer.draft/marker_CONTEXT_START` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:386–396` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:3` `answer.draft/marker_CRITIQUE_END` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:386–396` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:4` `answer.draft/marker_CRITIQUE_START` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:386–396` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:5` `answer.draft/marker_DOCUMENT_END` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:386–396` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:6` `answer.draft/marker_DOCUMENT_START` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:386–396` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:7` `answer.draft/marker_DRAFT_END` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:386–396` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:8` `answer.draft/marker_DRAFT_START` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:386–396` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:9` `answer.draft/marker_FAILURES_END` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:386–396` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:10` `answer.draft/marker_FAILURES_START` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:386–396` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:11` `answer.draft/marker_JUDGE_CASE_END` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:386–396` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:12` `answer.draft/marker_JUDGE_CASE_START` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:386–396` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:13` `answer.draft/marker_PREVIOUS_REPLY_END` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:386–396` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:14` `answer.draft/marker_PREVIOUS_REPLY_START` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:386–396` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:15` `answer.draft/marker_PROMPT_FILES_END` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:386–396` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:16` `answer.draft/marker_PROMPT_FILES_START` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:386–396` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:17` `answer.draft/marker_QUESTION_END` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:386–396` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:18` `answer.draft/marker_QUESTION_START` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:386–396` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:19` `answer.draft/marker_REJECTED_EDITS_END` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:386–396` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:20` `answer.draft/marker_REJECTED_EDITS_START` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:386–396` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:21` `answer.draft/marker_RETRIEVED_CHUNKS_END` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:386–396` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:22` `answer.draft/marker_RETRIEVED_CHUNKS_START` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:386–396` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:23` `answer.draft/marker_SELECTED_CHUNK_END` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:386–396` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:24` `answer.draft/marker_SELECTED_CHUNK_START` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:386–396` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:25` `answer.draft/marker_TOOL_CALLS_END` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:386–396` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:26` `answer.draft/marker_TOOL_CALLS_START` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:386–396` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:27` `answer.draft/marker_TOOL_EVIDENCE_END` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:386–396` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:28` `answer.draft/marker_TOOL_EVIDENCE_START` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:386–396` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:29` `answer.draft/marker_TOOL_RESULTS_END` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:386–396` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:30` `answer.draft/marker_TOOL_RESULTS_START` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:386–396` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:31` `answer.draft/no_chunks` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:386–396` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:32` `answer.draft/no_chunks_or_tools` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:386–396` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:33` `answer.draft/no_tools` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:386–396` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:34` `answer.draft/ordinary` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:386–396` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:35` `answer.draft/two_items` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:386–396` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:36` `answer.repair/marker_CONTEXT_END` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:460–466` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:37` `answer.repair/marker_CONTEXT_START` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:460–466` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:38` `answer.repair/marker_CRITIQUE_END` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:460–466` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:39` `answer.repair/marker_CRITIQUE_START` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:460–466` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:40` `answer.repair/marker_DOCUMENT_END` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:460–466` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:41` `answer.repair/marker_DOCUMENT_START` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:460–466` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:42` `answer.repair/marker_DRAFT_END` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:460–466` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:43` `answer.repair/marker_DRAFT_START` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:460–466` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:44` `answer.repair/marker_FAILURES_END` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:460–466` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:45` `answer.repair/marker_FAILURES_START` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:460–466` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:46` `answer.repair/marker_JUDGE_CASE_END` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:460–466` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:47` `answer.repair/marker_JUDGE_CASE_START` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:460–466` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:48` `answer.repair/marker_PREVIOUS_REPLY_END` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:460–466` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:49` `answer.repair/marker_PREVIOUS_REPLY_START` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:460–466` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:50` `answer.repair/marker_PROMPT_FILES_END` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:460–466` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:51` `answer.repair/marker_PROMPT_FILES_START` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:460–466` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:52` `answer.repair/marker_QUESTION_END` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:460–466` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:53` `answer.repair/marker_QUESTION_START` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:460–466` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:54` `answer.repair/marker_REJECTED_EDITS_END` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:460–466` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:55` `answer.repair/marker_REJECTED_EDITS_START` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:460–466` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:56` `answer.repair/marker_RETRIEVED_CHUNKS_END` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:460–466` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:57` `answer.repair/marker_RETRIEVED_CHUNKS_START` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:460–466` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:58` `answer.repair/marker_SELECTED_CHUNK_END` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:460–466` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:59` `answer.repair/marker_SELECTED_CHUNK_START` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:460–466` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:60` `answer.repair/marker_TOOL_CALLS_END` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:460–466` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:61` `answer.repair/marker_TOOL_CALLS_START` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:460–466` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:62` `answer.repair/marker_TOOL_EVIDENCE_END` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:460–466` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:63` `answer.repair/marker_TOOL_EVIDENCE_START` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:460–466` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:64` `answer.repair/marker_TOOL_RESULTS_END` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:460–466` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:65` `answer.repair/marker_TOOL_RESULTS_START` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:460–466` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:66` `answer.repair/no_chunks` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:460–466` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:67` `answer.repair/no_chunks_or_tools` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:460–466` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:68` `answer.repair/no_tools` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:460–466` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:69` `answer.repair/ordinary` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:460–466` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:70` `answer.repair/revision` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:460–466` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:70` `answer.repair/revision` serialized draft. | `src/deploydesk/schema.py:122–125` `src/deploydesk/answer.py:409–410,460–466` | The saved draft text in this prompt omits its former `1.0` confidence. |
| `tests/prompt_snapshots.jsonl:71` `answer.repair/revision_marker_CONTEXT_END` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:460–466` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:71` `answer.repair/revision_marker_CONTEXT_END` serialized draft. | `src/deploydesk/schema.py:122–125` `src/deploydesk/answer.py:409–410,460–466` | The saved draft text in this prompt omits its former `1.0` confidence. |
| `tests/prompt_snapshots.jsonl:72` `answer.repair/revision_marker_CONTEXT_START` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:460–466` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:72` `answer.repair/revision_marker_CONTEXT_START` serialized draft. | `src/deploydesk/schema.py:122–125` `src/deploydesk/answer.py:409–410,460–466` | The saved draft text in this prompt omits its former `1.0` confidence. |
| `tests/prompt_snapshots.jsonl:73` `answer.repair/revision_marker_CRITIQUE_END` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:460–466` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:73` `answer.repair/revision_marker_CRITIQUE_END` serialized draft. | `src/deploydesk/schema.py:122–125` `src/deploydesk/answer.py:409–410,460–466` | The saved draft text in this prompt omits its former `1.0` confidence. |
| `tests/prompt_snapshots.jsonl:74` `answer.repair/revision_marker_CRITIQUE_START` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:460–466` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:74` `answer.repair/revision_marker_CRITIQUE_START` serialized draft. | `src/deploydesk/schema.py:122–125` `src/deploydesk/answer.py:409–410,460–466` | The saved draft text in this prompt omits its former `1.0` confidence. |
| `tests/prompt_snapshots.jsonl:75` `answer.repair/revision_marker_DOCUMENT_END` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:460–466` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:75` `answer.repair/revision_marker_DOCUMENT_END` serialized draft. | `src/deploydesk/schema.py:122–125` `src/deploydesk/answer.py:409–410,460–466` | The saved draft text in this prompt omits its former `1.0` confidence. |
| `tests/prompt_snapshots.jsonl:76` `answer.repair/revision_marker_DOCUMENT_START` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:460–466` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:76` `answer.repair/revision_marker_DOCUMENT_START` serialized draft. | `src/deploydesk/schema.py:122–125` `src/deploydesk/answer.py:409–410,460–466` | The saved draft text in this prompt omits its former `1.0` confidence. |
| `tests/prompt_snapshots.jsonl:77` `answer.repair/revision_marker_DRAFT_END` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:460–466` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:77` `answer.repair/revision_marker_DRAFT_END` serialized draft. | `src/deploydesk/schema.py:122–125` `src/deploydesk/answer.py:409–410,460–466` | The saved draft text in this prompt omits its former `1.0` confidence. |
| `tests/prompt_snapshots.jsonl:78` `answer.repair/revision_marker_DRAFT_START` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:460–466` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:78` `answer.repair/revision_marker_DRAFT_START` serialized draft. | `src/deploydesk/schema.py:122–125` `src/deploydesk/answer.py:409–410,460–466` | The saved draft text in this prompt omits its former `1.0` confidence. |
| `tests/prompt_snapshots.jsonl:79` `answer.repair/revision_marker_FAILURES_END` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:460–466` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:79` `answer.repair/revision_marker_FAILURES_END` serialized draft. | `src/deploydesk/schema.py:122–125` `src/deploydesk/answer.py:409–410,460–466` | The saved draft text in this prompt omits its former `1.0` confidence. |
| `tests/prompt_snapshots.jsonl:80` `answer.repair/revision_marker_FAILURES_START` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:460–466` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:80` `answer.repair/revision_marker_FAILURES_START` serialized draft. | `src/deploydesk/schema.py:122–125` `src/deploydesk/answer.py:409–410,460–466` | The saved draft text in this prompt omits its former `1.0` confidence. |
| `tests/prompt_snapshots.jsonl:81` `answer.repair/revision_marker_JUDGE_CASE_END` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:460–466` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:81` `answer.repair/revision_marker_JUDGE_CASE_END` serialized draft. | `src/deploydesk/schema.py:122–125` `src/deploydesk/answer.py:409–410,460–466` | The saved draft text in this prompt omits its former `1.0` confidence. |
| `tests/prompt_snapshots.jsonl:82` `answer.repair/revision_marker_JUDGE_CASE_START` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:460–466` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:82` `answer.repair/revision_marker_JUDGE_CASE_START` serialized draft. | `src/deploydesk/schema.py:122–125` `src/deploydesk/answer.py:409–410,460–466` | The saved draft text in this prompt omits its former `1.0` confidence. |
| `tests/prompt_snapshots.jsonl:83` `answer.repair/revision_marker_PREVIOUS_REPLY_END` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:460–466` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:83` `answer.repair/revision_marker_PREVIOUS_REPLY_END` serialized draft. | `src/deploydesk/schema.py:122–125` `src/deploydesk/answer.py:409–410,460–466` | The saved draft text in this prompt omits its former `1.0` confidence. |
| `tests/prompt_snapshots.jsonl:84` `answer.repair/revision_marker_PREVIOUS_REPLY_START` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:460–466` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:84` `answer.repair/revision_marker_PREVIOUS_REPLY_START` serialized draft. | `src/deploydesk/schema.py:122–125` `src/deploydesk/answer.py:409–410,460–466` | The saved draft text in this prompt omits its former `1.0` confidence. |
| `tests/prompt_snapshots.jsonl:85` `answer.repair/revision_marker_PROMPT_FILES_END` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:460–466` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:85` `answer.repair/revision_marker_PROMPT_FILES_END` serialized draft. | `src/deploydesk/schema.py:122–125` `src/deploydesk/answer.py:409–410,460–466` | The saved draft text in this prompt omits its former `1.0` confidence. |
| `tests/prompt_snapshots.jsonl:86` `answer.repair/revision_marker_PROMPT_FILES_START` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:460–466` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:86` `answer.repair/revision_marker_PROMPT_FILES_START` serialized draft. | `src/deploydesk/schema.py:122–125` `src/deploydesk/answer.py:409–410,460–466` | The saved draft text in this prompt omits its former `1.0` confidence. |
| `tests/prompt_snapshots.jsonl:87` `answer.repair/revision_marker_QUESTION_END` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:460–466` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:87` `answer.repair/revision_marker_QUESTION_END` serialized draft. | `src/deploydesk/schema.py:122–125` `src/deploydesk/answer.py:409–410,460–466` | The saved draft text in this prompt omits its former `1.0` confidence. |
| `tests/prompt_snapshots.jsonl:88` `answer.repair/revision_marker_QUESTION_START` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:460–466` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:88` `answer.repair/revision_marker_QUESTION_START` serialized draft. | `src/deploydesk/schema.py:122–125` `src/deploydesk/answer.py:409–410,460–466` | The saved draft text in this prompt omits its former `1.0` confidence. |
| `tests/prompt_snapshots.jsonl:89` `answer.repair/revision_marker_REJECTED_EDITS_END` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:460–466` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:89` `answer.repair/revision_marker_REJECTED_EDITS_END` serialized draft. | `src/deploydesk/schema.py:122–125` `src/deploydesk/answer.py:409–410,460–466` | The saved draft text in this prompt omits its former `1.0` confidence. |
| `tests/prompt_snapshots.jsonl:90` `answer.repair/revision_marker_REJECTED_EDITS_START` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:460–466` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:90` `answer.repair/revision_marker_REJECTED_EDITS_START` serialized draft. | `src/deploydesk/schema.py:122–125` `src/deploydesk/answer.py:409–410,460–466` | The saved draft text in this prompt omits its former `1.0` confidence. |
| `tests/prompt_snapshots.jsonl:91` `answer.repair/revision_marker_RETRIEVED_CHUNKS_END` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:460–466` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:91` `answer.repair/revision_marker_RETRIEVED_CHUNKS_END` serialized draft. | `src/deploydesk/schema.py:122–125` `src/deploydesk/answer.py:409–410,460–466` | The saved draft text in this prompt omits its former `1.0` confidence. |
| `tests/prompt_snapshots.jsonl:92` `answer.repair/revision_marker_RETRIEVED_CHUNKS_START` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:460–466` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:92` `answer.repair/revision_marker_RETRIEVED_CHUNKS_START` serialized draft. | `src/deploydesk/schema.py:122–125` `src/deploydesk/answer.py:409–410,460–466` | The saved draft text in this prompt omits its former `1.0` confidence. |
| `tests/prompt_snapshots.jsonl:93` `answer.repair/revision_marker_SELECTED_CHUNK_END` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:460–466` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:93` `answer.repair/revision_marker_SELECTED_CHUNK_END` serialized draft. | `src/deploydesk/schema.py:122–125` `src/deploydesk/answer.py:409–410,460–466` | The saved draft text in this prompt omits its former `1.0` confidence. |
| `tests/prompt_snapshots.jsonl:94` `answer.repair/revision_marker_SELECTED_CHUNK_START` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:460–466` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:94` `answer.repair/revision_marker_SELECTED_CHUNK_START` serialized draft. | `src/deploydesk/schema.py:122–125` `src/deploydesk/answer.py:409–410,460–466` | The saved draft text in this prompt omits its former `1.0` confidence. |
| `tests/prompt_snapshots.jsonl:95` `answer.repair/revision_marker_TOOL_CALLS_END` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:460–466` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:95` `answer.repair/revision_marker_TOOL_CALLS_END` serialized draft. | `src/deploydesk/schema.py:122–125` `src/deploydesk/answer.py:409–410,460–466` | The saved draft text in this prompt omits its former `1.0` confidence. |
| `tests/prompt_snapshots.jsonl:96` `answer.repair/revision_marker_TOOL_CALLS_START` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:460–466` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:96` `answer.repair/revision_marker_TOOL_CALLS_START` serialized draft. | `src/deploydesk/schema.py:122–125` `src/deploydesk/answer.py:409–410,460–466` | The saved draft text in this prompt omits its former `1.0` confidence. |
| `tests/prompt_snapshots.jsonl:97` `answer.repair/revision_marker_TOOL_EVIDENCE_END` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:460–466` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:97` `answer.repair/revision_marker_TOOL_EVIDENCE_END` serialized draft. | `src/deploydesk/schema.py:122–125` `src/deploydesk/answer.py:409–410,460–466` | The saved draft text in this prompt omits its former `1.0` confidence. |
| `tests/prompt_snapshots.jsonl:98` `answer.repair/revision_marker_TOOL_EVIDENCE_START` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:460–466` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:98` `answer.repair/revision_marker_TOOL_EVIDENCE_START` serialized draft. | `src/deploydesk/schema.py:122–125` `src/deploydesk/answer.py:409–410,460–466` | The saved draft text in this prompt omits its former `1.0` confidence. |
| `tests/prompt_snapshots.jsonl:99` `answer.repair/revision_marker_TOOL_RESULTS_END` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:460–466` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:99` `answer.repair/revision_marker_TOOL_RESULTS_END` serialized draft. | `src/deploydesk/schema.py:122–125` `src/deploydesk/answer.py:409–410,460–466` | The saved draft text in this prompt omits its former `1.0` confidence. |
| `tests/prompt_snapshots.jsonl:100` `answer.repair/revision_marker_TOOL_RESULTS_START` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:460–466` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:100` `answer.repair/revision_marker_TOOL_RESULTS_START` serialized draft. | `src/deploydesk/schema.py:122–125` `src/deploydesk/answer.py:409–410,460–466` | The saved draft text in this prompt omits its former `1.0` confidence. |
| `tests/prompt_snapshots.jsonl:101` `answer.repair/revision_no_chunks` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:460–466` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:101` `answer.repair/revision_no_chunks` serialized draft. | `src/deploydesk/schema.py:122–125` `src/deploydesk/answer.py:409–410,460–466` | The saved draft text in this prompt omits its former `1.0` confidence. |
| `tests/prompt_snapshots.jsonl:102` `answer.repair/revision_no_chunks_or_tools` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:460–466` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:102` `answer.repair/revision_no_chunks_or_tools` serialized draft. | `src/deploydesk/schema.py:122–125` `src/deploydesk/answer.py:409–410,460–466` | The saved draft text in this prompt omits its former `1.0` confidence. |
| `tests/prompt_snapshots.jsonl:103` `answer.repair/revision_no_tools` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:460–466` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:103` `answer.repair/revision_no_tools` serialized draft. | `src/deploydesk/schema.py:122–125` `src/deploydesk/answer.py:409–410,460–466` | The saved draft text in this prompt omits its former `1.0` confidence. |
| `tests/prompt_snapshots.jsonl:104` `answer.repair/revision_proposal` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:460–466` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:104` `answer.repair/revision_proposal` serialized draft. | `src/deploydesk/schema.py:122–125` `src/deploydesk/answer.py:409–410,460–466` | The saved draft text in this prompt omits its former `1.0` confidence. |
| `tests/prompt_snapshots.jsonl:105` `answer.repair/revision_two_items` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:460–466` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:105` `answer.repair/revision_two_items` serialized draft. | `src/deploydesk/schema.py:122–125` `src/deploydesk/answer.py:409–410,460–466` | The saved draft text in this prompt omits its former `1.0` confidence. |
| `tests/prompt_snapshots.jsonl:106` `answer.repair/two_items` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:460–466` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:107` `answer.revision/marker_CONTEXT_END` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:407–416` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:107` `answer.revision/marker_CONTEXT_END` serialized draft. | `src/deploydesk/schema.py:122–125` `src/deploydesk/answer.py:409–410` | The saved draft text in this prompt omits its former `1.0` confidence. |
| `tests/prompt_snapshots.jsonl:108` `answer.revision/marker_CONTEXT_START` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:407–416` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:108` `answer.revision/marker_CONTEXT_START` serialized draft. | `src/deploydesk/schema.py:122–125` `src/deploydesk/answer.py:409–410` | The saved draft text in this prompt omits its former `1.0` confidence. |
| `tests/prompt_snapshots.jsonl:109` `answer.revision/marker_CRITIQUE_END` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:407–416` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:109` `answer.revision/marker_CRITIQUE_END` serialized draft. | `src/deploydesk/schema.py:122–125` `src/deploydesk/answer.py:409–410` | The saved draft text in this prompt omits its former `1.0` confidence. |
| `tests/prompt_snapshots.jsonl:110` `answer.revision/marker_CRITIQUE_START` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:407–416` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:110` `answer.revision/marker_CRITIQUE_START` serialized draft. | `src/deploydesk/schema.py:122–125` `src/deploydesk/answer.py:409–410` | The saved draft text in this prompt omits its former `1.0` confidence. |
| `tests/prompt_snapshots.jsonl:111` `answer.revision/marker_DOCUMENT_END` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:407–416` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:111` `answer.revision/marker_DOCUMENT_END` serialized draft. | `src/deploydesk/schema.py:122–125` `src/deploydesk/answer.py:409–410` | The saved draft text in this prompt omits its former `1.0` confidence. |
| `tests/prompt_snapshots.jsonl:112` `answer.revision/marker_DOCUMENT_START` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:407–416` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:112` `answer.revision/marker_DOCUMENT_START` serialized draft. | `src/deploydesk/schema.py:122–125` `src/deploydesk/answer.py:409–410` | The saved draft text in this prompt omits its former `1.0` confidence. |
| `tests/prompt_snapshots.jsonl:113` `answer.revision/marker_DRAFT_END` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:407–416` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:113` `answer.revision/marker_DRAFT_END` serialized draft. | `src/deploydesk/schema.py:122–125` `src/deploydesk/answer.py:409–410` | The saved draft text in this prompt omits its former `1.0` confidence. |
| `tests/prompt_snapshots.jsonl:114` `answer.revision/marker_DRAFT_START` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:407–416` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:114` `answer.revision/marker_DRAFT_START` serialized draft. | `src/deploydesk/schema.py:122–125` `src/deploydesk/answer.py:409–410` | The saved draft text in this prompt omits its former `1.0` confidence. |
| `tests/prompt_snapshots.jsonl:115` `answer.revision/marker_FAILURES_END` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:407–416` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:115` `answer.revision/marker_FAILURES_END` serialized draft. | `src/deploydesk/schema.py:122–125` `src/deploydesk/answer.py:409–410` | The saved draft text in this prompt omits its former `1.0` confidence. |
| `tests/prompt_snapshots.jsonl:116` `answer.revision/marker_FAILURES_START` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:407–416` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:116` `answer.revision/marker_FAILURES_START` serialized draft. | `src/deploydesk/schema.py:122–125` `src/deploydesk/answer.py:409–410` | The saved draft text in this prompt omits its former `1.0` confidence. |
| `tests/prompt_snapshots.jsonl:117` `answer.revision/marker_JUDGE_CASE_END` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:407–416` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:117` `answer.revision/marker_JUDGE_CASE_END` serialized draft. | `src/deploydesk/schema.py:122–125` `src/deploydesk/answer.py:409–410` | The saved draft text in this prompt omits its former `1.0` confidence. |
| `tests/prompt_snapshots.jsonl:118` `answer.revision/marker_JUDGE_CASE_START` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:407–416` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:118` `answer.revision/marker_JUDGE_CASE_START` serialized draft. | `src/deploydesk/schema.py:122–125` `src/deploydesk/answer.py:409–410` | The saved draft text in this prompt omits its former `1.0` confidence. |
| `tests/prompt_snapshots.jsonl:119` `answer.revision/marker_PREVIOUS_REPLY_END` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:407–416` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:119` `answer.revision/marker_PREVIOUS_REPLY_END` serialized draft. | `src/deploydesk/schema.py:122–125` `src/deploydesk/answer.py:409–410` | The saved draft text in this prompt omits its former `1.0` confidence. |
| `tests/prompt_snapshots.jsonl:120` `answer.revision/marker_PREVIOUS_REPLY_START` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:407–416` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:120` `answer.revision/marker_PREVIOUS_REPLY_START` serialized draft. | `src/deploydesk/schema.py:122–125` `src/deploydesk/answer.py:409–410` | The saved draft text in this prompt omits its former `1.0` confidence. |
| `tests/prompt_snapshots.jsonl:121` `answer.revision/marker_PROMPT_FILES_END` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:407–416` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:121` `answer.revision/marker_PROMPT_FILES_END` serialized draft. | `src/deploydesk/schema.py:122–125` `src/deploydesk/answer.py:409–410` | The saved draft text in this prompt omits its former `1.0` confidence. |
| `tests/prompt_snapshots.jsonl:122` `answer.revision/marker_PROMPT_FILES_START` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:407–416` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:122` `answer.revision/marker_PROMPT_FILES_START` serialized draft. | `src/deploydesk/schema.py:122–125` `src/deploydesk/answer.py:409–410` | The saved draft text in this prompt omits its former `1.0` confidence. |
| `tests/prompt_snapshots.jsonl:123` `answer.revision/marker_QUESTION_END` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:407–416` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:123` `answer.revision/marker_QUESTION_END` serialized draft. | `src/deploydesk/schema.py:122–125` `src/deploydesk/answer.py:409–410` | The saved draft text in this prompt omits its former `1.0` confidence. |
| `tests/prompt_snapshots.jsonl:124` `answer.revision/marker_QUESTION_START` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:407–416` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:124` `answer.revision/marker_QUESTION_START` serialized draft. | `src/deploydesk/schema.py:122–125` `src/deploydesk/answer.py:409–410` | The saved draft text in this prompt omits its former `1.0` confidence. |
| `tests/prompt_snapshots.jsonl:125` `answer.revision/marker_REJECTED_EDITS_END` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:407–416` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:125` `answer.revision/marker_REJECTED_EDITS_END` serialized draft. | `src/deploydesk/schema.py:122–125` `src/deploydesk/answer.py:409–410` | The saved draft text in this prompt omits its former `1.0` confidence. |
| `tests/prompt_snapshots.jsonl:126` `answer.revision/marker_REJECTED_EDITS_START` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:407–416` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:126` `answer.revision/marker_REJECTED_EDITS_START` serialized draft. | `src/deploydesk/schema.py:122–125` `src/deploydesk/answer.py:409–410` | The saved draft text in this prompt omits its former `1.0` confidence. |
| `tests/prompt_snapshots.jsonl:127` `answer.revision/marker_RETRIEVED_CHUNKS_END` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:407–416` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:127` `answer.revision/marker_RETRIEVED_CHUNKS_END` serialized draft. | `src/deploydesk/schema.py:122–125` `src/deploydesk/answer.py:409–410` | The saved draft text in this prompt omits its former `1.0` confidence. |
| `tests/prompt_snapshots.jsonl:128` `answer.revision/marker_RETRIEVED_CHUNKS_START` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:407–416` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:128` `answer.revision/marker_RETRIEVED_CHUNKS_START` serialized draft. | `src/deploydesk/schema.py:122–125` `src/deploydesk/answer.py:409–410` | The saved draft text in this prompt omits its former `1.0` confidence. |
| `tests/prompt_snapshots.jsonl:129` `answer.revision/marker_SELECTED_CHUNK_END` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:407–416` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:129` `answer.revision/marker_SELECTED_CHUNK_END` serialized draft. | `src/deploydesk/schema.py:122–125` `src/deploydesk/answer.py:409–410` | The saved draft text in this prompt omits its former `1.0` confidence. |
| `tests/prompt_snapshots.jsonl:130` `answer.revision/marker_SELECTED_CHUNK_START` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:407–416` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:130` `answer.revision/marker_SELECTED_CHUNK_START` serialized draft. | `src/deploydesk/schema.py:122–125` `src/deploydesk/answer.py:409–410` | The saved draft text in this prompt omits its former `1.0` confidence. |
| `tests/prompt_snapshots.jsonl:131` `answer.revision/marker_TOOL_CALLS_END` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:407–416` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:131` `answer.revision/marker_TOOL_CALLS_END` serialized draft. | `src/deploydesk/schema.py:122–125` `src/deploydesk/answer.py:409–410` | The saved draft text in this prompt omits its former `1.0` confidence. |
| `tests/prompt_snapshots.jsonl:132` `answer.revision/marker_TOOL_CALLS_START` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:407–416` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:132` `answer.revision/marker_TOOL_CALLS_START` serialized draft. | `src/deploydesk/schema.py:122–125` `src/deploydesk/answer.py:409–410` | The saved draft text in this prompt omits its former `1.0` confidence. |
| `tests/prompt_snapshots.jsonl:133` `answer.revision/marker_TOOL_EVIDENCE_END` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:407–416` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:133` `answer.revision/marker_TOOL_EVIDENCE_END` serialized draft. | `src/deploydesk/schema.py:122–125` `src/deploydesk/answer.py:409–410` | The saved draft text in this prompt omits its former `1.0` confidence. |
| `tests/prompt_snapshots.jsonl:134` `answer.revision/marker_TOOL_EVIDENCE_START` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:407–416` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:134` `answer.revision/marker_TOOL_EVIDENCE_START` serialized draft. | `src/deploydesk/schema.py:122–125` `src/deploydesk/answer.py:409–410` | The saved draft text in this prompt omits its former `1.0` confidence. |
| `tests/prompt_snapshots.jsonl:135` `answer.revision/marker_TOOL_RESULTS_END` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:407–416` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:135` `answer.revision/marker_TOOL_RESULTS_END` serialized draft. | `src/deploydesk/schema.py:122–125` `src/deploydesk/answer.py:409–410` | The saved draft text in this prompt omits its former `1.0` confidence. |
| `tests/prompt_snapshots.jsonl:136` `answer.revision/marker_TOOL_RESULTS_START` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:407–416` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:136` `answer.revision/marker_TOOL_RESULTS_START` serialized draft. | `src/deploydesk/schema.py:122–125` `src/deploydesk/answer.py:409–410` | The saved draft text in this prompt omits its former `1.0` confidence. |
| `tests/prompt_snapshots.jsonl:137` `answer.revision/no_chunks` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:407–416` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:137` `answer.revision/no_chunks` serialized draft. | `src/deploydesk/schema.py:122–125` `src/deploydesk/answer.py:409–410` | The saved draft text in this prompt omits its former `1.0` confidence. |
| `tests/prompt_snapshots.jsonl:138` `answer.revision/no_chunks_or_tools` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:407–416` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:138` `answer.revision/no_chunks_or_tools` serialized draft. | `src/deploydesk/schema.py:122–125` `src/deploydesk/answer.py:409–410` | The saved draft text in this prompt omits its former `1.0` confidence. |
| `tests/prompt_snapshots.jsonl:139` `answer.revision/no_tools` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:407–416` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:139` `answer.revision/no_tools` serialized draft. | `src/deploydesk/schema.py:122–125` `src/deploydesk/answer.py:409–410` | The saved draft text in this prompt omits its former `1.0` confidence. |
| `tests/prompt_snapshots.jsonl:140` `answer.revision/ordinary` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:407–416` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:140` `answer.revision/ordinary` serialized draft. | `src/deploydesk/schema.py:122–125` `src/deploydesk/answer.py:409–410` | The saved draft text in this prompt omits its former `1.0` confidence. |
| `tests/prompt_snapshots.jsonl:141` `answer.revision/proposal` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:407–416` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:141` `answer.revision/proposal` serialized draft. | `src/deploydesk/schema.py:122–125` `src/deploydesk/answer.py:409–410` | The saved draft text in this prompt omits its former `1.0` confidence. |
| `tests/prompt_snapshots.jsonl:142` `answer.revision/two_items` field list. | `src/deploydesk/answer.py:214–217` `src/deploydesk/answer.py:407–416` | The requested fields are `text`, `citations` and `needs_escalation`. |
| `tests/prompt_snapshots.jsonl:142` `answer.revision/two_items` serialized draft. | `src/deploydesk/schema.py:122–125` `src/deploydesk/answer.py:409–410` | The saved draft text in this prompt omits its former `1.0` confidence. |
| `tests/prompt_snapshots.jsonl:281` `reviewer/marker_CONTEXT_END` serialized draft. | `src/deploydesk/schema.py:122–125` `src/deploydesk/reviewer.py:160–179` | The saved draft text in this prompt omits its former `1.0` confidence. |
| `tests/prompt_snapshots.jsonl:282` `reviewer/marker_CONTEXT_START` serialized draft. | `src/deploydesk/schema.py:122–125` `src/deploydesk/reviewer.py:160–179` | The saved draft text in this prompt omits its former `1.0` confidence. |
| `tests/prompt_snapshots.jsonl:283` `reviewer/marker_CRITIQUE_END` serialized draft. | `src/deploydesk/schema.py:122–125` `src/deploydesk/reviewer.py:160–179` | The saved draft text in this prompt omits its former `1.0` confidence. |
| `tests/prompt_snapshots.jsonl:284` `reviewer/marker_CRITIQUE_START` serialized draft. | `src/deploydesk/schema.py:122–125` `src/deploydesk/reviewer.py:160–179` | The saved draft text in this prompt omits its former `1.0` confidence. |
| `tests/prompt_snapshots.jsonl:285` `reviewer/marker_DOCUMENT_END` serialized draft. | `src/deploydesk/schema.py:122–125` `src/deploydesk/reviewer.py:160–179` | The saved draft text in this prompt omits its former `1.0` confidence. |
| `tests/prompt_snapshots.jsonl:286` `reviewer/marker_DOCUMENT_START` serialized draft. | `src/deploydesk/schema.py:122–125` `src/deploydesk/reviewer.py:160–179` | The saved draft text in this prompt omits its former `1.0` confidence. |
| `tests/prompt_snapshots.jsonl:287` `reviewer/marker_DRAFT_END` serialized draft. | `src/deploydesk/schema.py:122–125` `src/deploydesk/reviewer.py:160–179` | The saved draft text in this prompt omits its former `1.0` confidence. |
| `tests/prompt_snapshots.jsonl:288` `reviewer/marker_DRAFT_START` serialized draft. | `src/deploydesk/schema.py:122–125` `src/deploydesk/reviewer.py:160–179` | The saved draft text in this prompt omits its former `1.0` confidence. |
| `tests/prompt_snapshots.jsonl:289` `reviewer/marker_FAILURES_END` serialized draft. | `src/deploydesk/schema.py:122–125` `src/deploydesk/reviewer.py:160–179` | The saved draft text in this prompt omits its former `1.0` confidence. |
| `tests/prompt_snapshots.jsonl:290` `reviewer/marker_FAILURES_START` serialized draft. | `src/deploydesk/schema.py:122–125` `src/deploydesk/reviewer.py:160–179` | The saved draft text in this prompt omits its former `1.0` confidence. |
| `tests/prompt_snapshots.jsonl:291` `reviewer/marker_JUDGE_CASE_END` serialized draft. | `src/deploydesk/schema.py:122–125` `src/deploydesk/reviewer.py:160–179` | The saved draft text in this prompt omits its former `1.0` confidence. |
| `tests/prompt_snapshots.jsonl:292` `reviewer/marker_JUDGE_CASE_START` serialized draft. | `src/deploydesk/schema.py:122–125` `src/deploydesk/reviewer.py:160–179` | The saved draft text in this prompt omits its former `1.0` confidence. |
| `tests/prompt_snapshots.jsonl:293` `reviewer/marker_PREVIOUS_REPLY_END` serialized draft. | `src/deploydesk/schema.py:122–125` `src/deploydesk/reviewer.py:160–179` | The saved draft text in this prompt omits its former `1.0` confidence. |
| `tests/prompt_snapshots.jsonl:294` `reviewer/marker_PREVIOUS_REPLY_START` serialized draft. | `src/deploydesk/schema.py:122–125` `src/deploydesk/reviewer.py:160–179` | The saved draft text in this prompt omits its former `1.0` confidence. |
| `tests/prompt_snapshots.jsonl:295` `reviewer/marker_PROMPT_FILES_END` serialized draft. | `src/deploydesk/schema.py:122–125` `src/deploydesk/reviewer.py:160–179` | The saved draft text in this prompt omits its former `1.0` confidence. |
| `tests/prompt_snapshots.jsonl:296` `reviewer/marker_PROMPT_FILES_START` serialized draft. | `src/deploydesk/schema.py:122–125` `src/deploydesk/reviewer.py:160–179` | The saved draft text in this prompt omits its former `1.0` confidence. |
| `tests/prompt_snapshots.jsonl:297` `reviewer/marker_QUESTION_END` serialized draft. | `src/deploydesk/schema.py:122–125` `src/deploydesk/reviewer.py:160–179` | The saved draft text in this prompt omits its former `1.0` confidence. |
| `tests/prompt_snapshots.jsonl:298` `reviewer/marker_QUESTION_START` serialized draft. | `src/deploydesk/schema.py:122–125` `src/deploydesk/reviewer.py:160–179` | The saved draft text in this prompt omits its former `1.0` confidence. |
| `tests/prompt_snapshots.jsonl:299` `reviewer/marker_REJECTED_EDITS_END` serialized draft. | `src/deploydesk/schema.py:122–125` `src/deploydesk/reviewer.py:160–179` | The saved draft text in this prompt omits its former `1.0` confidence. |
| `tests/prompt_snapshots.jsonl:300` `reviewer/marker_REJECTED_EDITS_START` serialized draft. | `src/deploydesk/schema.py:122–125` `src/deploydesk/reviewer.py:160–179` | The saved draft text in this prompt omits its former `1.0` confidence. |
| `tests/prompt_snapshots.jsonl:301` `reviewer/marker_RETRIEVED_CHUNKS_END` serialized draft. | `src/deploydesk/schema.py:122–125` `src/deploydesk/reviewer.py:160–179` | The saved draft text in this prompt omits its former `1.0` confidence. |
| `tests/prompt_snapshots.jsonl:302` `reviewer/marker_RETRIEVED_CHUNKS_START` serialized draft. | `src/deploydesk/schema.py:122–125` `src/deploydesk/reviewer.py:160–179` | The saved draft text in this prompt omits its former `1.0` confidence. |
| `tests/prompt_snapshots.jsonl:303` `reviewer/marker_SELECTED_CHUNK_END` serialized draft. | `src/deploydesk/schema.py:122–125` `src/deploydesk/reviewer.py:160–179` | The saved draft text in this prompt omits its former `1.0` confidence. |
| `tests/prompt_snapshots.jsonl:304` `reviewer/marker_SELECTED_CHUNK_START` serialized draft. | `src/deploydesk/schema.py:122–125` `src/deploydesk/reviewer.py:160–179` | The saved draft text in this prompt omits its former `1.0` confidence. |
| `tests/prompt_snapshots.jsonl:305` `reviewer/marker_TOOL_CALLS_END` serialized draft. | `src/deploydesk/schema.py:122–125` `src/deploydesk/reviewer.py:160–179` | The saved draft text in this prompt omits its former `1.0` confidence. |
| `tests/prompt_snapshots.jsonl:306` `reviewer/marker_TOOL_CALLS_START` serialized draft. | `src/deploydesk/schema.py:122–125` `src/deploydesk/reviewer.py:160–179` | The saved draft text in this prompt omits its former `1.0` confidence. |
| `tests/prompt_snapshots.jsonl:307` `reviewer/marker_TOOL_EVIDENCE_END` serialized draft. | `src/deploydesk/schema.py:122–125` `src/deploydesk/reviewer.py:160–179` | The saved draft text in this prompt omits its former `1.0` confidence. |
| `tests/prompt_snapshots.jsonl:308` `reviewer/marker_TOOL_EVIDENCE_START` serialized draft. | `src/deploydesk/schema.py:122–125` `src/deploydesk/reviewer.py:160–179` | The saved draft text in this prompt omits its former `1.0` confidence. |
| `tests/prompt_snapshots.jsonl:309` `reviewer/marker_TOOL_RESULTS_END` serialized draft. | `src/deploydesk/schema.py:122–125` `src/deploydesk/reviewer.py:160–179` | The saved draft text in this prompt omits its former `1.0` confidence. |
| `tests/prompt_snapshots.jsonl:310` `reviewer/marker_TOOL_RESULTS_START` serialized draft. | `src/deploydesk/schema.py:122–125` `src/deploydesk/reviewer.py:160–179` | The saved draft text in this prompt omits its former `1.0` confidence. |
| `tests/prompt_snapshots.jsonl:311` `reviewer/no_chunks` serialized draft. | `src/deploydesk/schema.py:122–125` `src/deploydesk/reviewer.py:160–179` | The saved draft text in this prompt omits its former `1.0` confidence. |
| `tests/prompt_snapshots.jsonl:312` `reviewer/no_chunks_or_tools` serialized draft. | `src/deploydesk/schema.py:122–125` `src/deploydesk/reviewer.py:160–179` | The saved draft text in this prompt omits its former `1.0` confidence. |
| `tests/prompt_snapshots.jsonl:313` `reviewer/no_tools` serialized draft. | `src/deploydesk/schema.py:122–125` `src/deploydesk/reviewer.py:160–179` | The saved draft text in this prompt omits its former `1.0` confidence. |
| `tests/prompt_snapshots.jsonl:314` `reviewer/ordinary` serialized draft. | `src/deploydesk/schema.py:122–125` `src/deploydesk/reviewer.py:160–179` | The saved draft text in this prompt omits its former `1.0` confidence. |
| `tests/prompt_snapshots.jsonl:315` `reviewer/proposal` serialized draft. | `src/deploydesk/schema.py:122–125` `src/deploydesk/reviewer.py:160–179` | The saved draft text in this prompt omits its former `1.0` confidence. |
| `tests/prompt_snapshots.jsonl:316` `reviewer/two_items` serialized draft. | `src/deploydesk/schema.py:122–125` `src/deploydesk/reviewer.py:160–179` | The saved draft text in this prompt omits its former `1.0` confidence. |

## Proposed wording

- **A.** `LEARNINGS.md:4228–4229`. “With that requirement in place, the log reader would have counted a new request line with otherwise complete evidence as `without evidence`.”
- **B.** `ADR-0063:33–34`. “The Answer deep dive showed the confidence beside both of its recorded replies.”
- **C.** `ADR-0063:137–138`. Show the answer model returning its reply to Write a draft, which sends it to Check. Show Check passing the draft to Review. With answer review off, Review completes the answer for the HTTP handler.
- **D.** `ADR-0063:139,151–153`. Put `POST /query` before the log and response arrows. First show it writing the request log. Then show it returning the JSON answer to the support agent. Put the numbered log step before the HTTP response step as well.
- **E.** `ADR-0063:155–158`. “Two tests cover parts of this example. The `[old-reply]` variant of `test_answer_check_accepts_replies_with_or_without_confidence` checks a payment question with one search chunk. It accepts a reply that still sends confidence. `test_post_query_logs_prompt_evidence_and_request_identity` checks that the HTTP response and request log omit confidence for a renewal question.”
- **F.** `site/steps/draft/index.html:446`. “The prompt asks for three fields. Check the result catches a required field that is missing or unreadable. It ignores extra fields.” Keep the repair limit and decline sentences that follow.
- **G.** `site/js/end.js:12–14`. “The page's labels come from its HTML. Counts, dollar amounts and the words for an unknown cost come from `words.js`, as on the home page.”
- **H.** `site/steps/check/index.html:141`. “It holds the three required fields, and the check can read each one. The text must have at least one character.”

## Local checks

| Command or replay | Result |
| --- | --- |
| `ORT_DISABLE_TELEMETRY=1 caffeinate -d -i make check` | Exit 0. Statement coverage: 99.34% (9,233 statements, 61 unrun). Diagrams: 72 of 72, including all three in ADR-0063. Browser check time: 302.1 s. The first sandboxed attempt stopped at the uv cache with exit 2. The rerun with local cache and browser access passed. |
| `python3 -m dev.review_tools.figures --check` | Exit 0. Figures checked: 95. All three new rows point to exact matches for “40 days”. |
| ADR tests and rendered prompt snapshot test through `make test` | Exit 0. Cases passed: 11. |
| `EMBEDDINGS=hash .venv/bin/python -m src.ingest --chroma-dir <scratch>` | Exit 0. Chunks ingested: 79. |
| `EMBEDDINGS=hash .venv/bin/python -m src.cli "Can I get a refund after 40 days on a renewal?" --baseline --chroma-dir <scratch>` | Exit 0. README output matched on all 9 lines. The repository's `.chroma` folder was outside the replay. |
| `prompt_version()` and stand-in reply replay from the two archived revisions | Version: `f5650de87f82` in both. Missing, −0.01 and 1.01 took one repair each at `b610b39` and none at `89ee3bd`. The old empty-search decline returned `0.0`. |
| Stand-in HTTP replay at `89ee3bd` | HTTP 200. One search, one model call and one request log line for the exact renewal question. Both outputs omitted confidence. |
| Parked coding-agent loop conversion using the tracked sample | The current loader read the row. The conversion failed at its `answer_confidence` read. |
| Prompt loop group and retest probes | Both saved-answer shapes went to `not_judged` under the same grouping conditions. The retest selected 53 synthetic rows with the old field when their metadata matched. |
| Plain-language tests after writing the statement record | Exit 0. |

## Decisions

On 2026-12-11 Claude Code checked each row marked Doesn't hold against the code and the tests.
The fixes changed the files after Codex wrote the table, so some of its line numbers have moved.
Codex didn't recheck these changes.

**Fixed in Claude Code's new wording: 6 rows.**

- A, 1 row: LEARNINGS no longer says that the log reader would have skipped every new line. A
  repeated request id and a failed look-up join are counted before the field check. It now says
  that a new line would have counted as `without evidence`, even with everything else in it.
- B, 1 row: ADR-0063's context says that the pages for Write a draft and Answer showed the
  confidence beside a recorded answer. Codex's wording named only Answer. Write a draft showed it
  too, when that draft went out (`89ee3bd:site/js/draft.js:99–103`). The home page never did.
- D, 2 rows: the worked example's diagram gains `POST /query`. It writes the request log line,
  then returns the answer, as `app.py` does. Steps 5 and 6 follow the same order.
- E, 1 row: the `Test:` line says which steps each test checks. The `[old-reply]` test checks
  steps 3 and 4 and asks "When is payment due?" in place of the example's question. The HTTP test
  checks steps 5 and 6 with a reply that sends no confidence.
- G, 1 row: the comment at the top of `site/js/end.js` adds the words for a cost that can't be
  known to what comes from `words.js`. The comment missed them before F7 too.

**Hold as written: 2 rows.**

- C, 2 rows: the worked example draws the answer model's reply going to Check the result, and the
  checked answer going on from there. ADR-0058 and ADR-0062 draw the same exchange the same way,
  and F6 held row M on the same ground. Step 1 says that answer review is off, so Review makes no
  call. After fix D, the answer goes from the check to `POST /query`, not to the support agent.

**Hold until F8: 2 rows.**

- F, 1 row, the person's choice: Write a draft, line 446. The check does ignore an extra field, so
  "send something else" is loose. F8 makes the model call hold the reply to its fields, and its
  page round rewrites this sentence, since "Only the prompt asks" stops being true.
- H, 1 row: Check the result, line 141, "each of the right kind". The answer schema reads
  `"true"`, `1` and `"yes"` as a handoff, checked on 2026-12-11. The clause was on the page
  before F7, which changed only "four" to "three". F8's page round covers this page too.

Codex also noted, outside the table, that "A reply that still sends a confidence passes" takes a
second read. ADR-0063's edge case now says that such a reply doesn't fail for it.

After the fixes, the three diagrams in ADR-0063 rendered. The figure check passed 95 of 95, with
the rows for "40 days" at lines 124, 133 and 145. The doc tests passed.
