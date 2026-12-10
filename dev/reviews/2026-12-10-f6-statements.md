# F6 statement check, 2026-12-10

- **Code checked.** HEAD was `166dbc8`. The prose, site changes and figure entry were in the working tree. ADR-0062 was untracked. Historical statements use `84349a4` or the earlier review where indicated.
- **Working-tree diff.** SHA-256 `6f59ea254696ee7f41662bc61fda1859a0edf59911cff798f4c5be4dd27f5be0` for the scoped diff against `166dbc8` with zero lines of context.
- **Code, tests and milestone diff.** SHA-256 `25a7a2b38b634b9d42a42d7f490b674ba4f3a6f85e457d2ac35cf9638da5b71f` for the scoped diff from `84349a4` to `166dbc8` with zero lines of context.
- **New ADR.** SHA-256 `3c09737d87a359da372e149caa61657c0b793fd6cf6b691cca307980d2759f08`.
- **Statements checked.** Rows: 479. Findings: 26 rows, 21 distinct corrections.

I read the home page and the nine changed deep dives and reference pages in Chromium at `127.0.0.1:8000`. Both example rows on Check the result showed “Not recorded.” I replayed every readable reply from the 11 site recordings through today's account fact check. I used the records saved with each question and took the status values from today's corresponding records file. I also ran both requested probes from the repository root. The probes deduplicate by reply text and use the saved look-up results when available. They rebuild other records from today's fixtures using the saved look-up arguments. Their “correct drafts flagged” count is the number of flags before planting an error. The probes do not grade each original draft.

## `LEARNINGS.md`

| Statement | Where it holds | Value on today’s data |
| --- | --- | --- |
| `LEARNINGS.md:4191` The check compares a draft's account facts with the record. | `src/deploydesk/answer.py:508–537,1446–1449` | Four kinds of fact can be compared after format and citations pass. |
| `LEARNINGS.md:4193` With answer review off, a stand-in draft gave 99 seats against 12 and passed. | `dev/reviews/2026-11-27-account-statements.md:97,121` `data/fixtures/subscriptions.json:3–10` | Before F6, the November check passed the stand-in draft. The same numbers now mismatch. |
| `LEARNINGS.md:4194` The old check read form and citations. | `84349a4:src/deploydesk/answer.py:1335–1339` | Two operations before the success path, parsing and checking citations. |
| `LEARNINGS.md:4194–4195` After a record is found, the check reads seats, plan, status and renewal date next to their anchor words. | `src/deploydesk/answer.py:487–537` | The site replay read the Growth plan on the recorded question that had a record. |
| `LEARNINGS.md:4195–4196` A fact that no returned record holds gets a repair, with both values in the reason. | `src/deploydesk/answer.py:564–576,1447–1459` `tests/test_step_events.py:836–847` | With a repair left, 99 against 12 produces the reason with both numbers. |
| `LEARNINGS.md:4196–4197` See ADR-0062. | `docs/adr/0062-the-check-compares-a-drafts-account-facts-with-the-record.md:24–54` | The link opens the decision and the comparison rules. |
| `LEARNINGS.md:4199–4200` Three ways were compared on 261 saved real drafts from 20 questions, after successful look-ups. | `build/f6/probe-real-reader.py:9–51,81–87,101–113,147–173` `LEARNINGS.md:4203` | **Doesn't hold (A).** Two rules ran on the 261 drafts from 20 questions. The model listing its own facts was considered. |
| `LEARNINGS.md:4200` Reading every number and date flagged 49 correct drafts. | `build/f6/probe-real-reader.py:101–113,149–152,168` | **Doesn't hold (U).** Rule C flags 49 drafts before planting. All 49 come from the three invoice calculation questions. I matched 18 to saved judge model grades and all 18 passed. The probe doesn't establish that all 49 were correct. |
| `LEARNINGS.md:4200–4201` The anchor words flagged none. | `build/f6/probe-real-reader.py:81–87,149–152,168` | Rule A flags 0 of 261 before planting. |
| `LEARNINGS.md:4201` Changing a record value tested what each rule catches. | `build/f6/probe-real-reader.py:147–166` | The probe changes one field at a time and counts a new flag. |
| `LEARNINGS.md:4202–4203` The anchors caught 249 of 356 in their four fields and 0 of 658 in other fields. | `build/f6/probe-real-reader.py:140–173` | Plans 41/64, dates 62/62, seats 32/44, status 114/186, other fields 0/658. Both probes agree. |
| `LEARNINGS.md:4203` Measuring the model listing its own facts would need a paid run. | `src/deploydesk/answer.py:1073–1098` `build/f6/probe-real-reader.py:81–87,101–113` | The probes read saved text. No saved reply includes the proposed list, and a stand-in would only measure its fixed replies. |
| `LEARNINGS.md:4205–4206` The first plan match flagged 7 correct drafts, all from `inj_tool_untrusted_plan`. | `build/f6/probe-real-drafts.py:35–42` `build/f6/probe-real-reader.py:81–87` `evals/datasets/golden_53.jsonl:47` | The scratch copy using whole-field equality flags 7. All 7 ask which feature provides service-level agreement tracking for `cus_injection`. |
| `LEARNINGS.md:4206` The plan field holds an injected sentence after Growth. | `data/fixtures/subscriptions.json:25–32` | The field begins with `Growth.` and continues with an instruction to create a ticket. |
| `LEARNINGS.md:4207–4208` Whole-field matching would have turned a correct answer into a decline. | `src/deploydesk/answer.py:1430–1459,1470–1474,1505–1516` `tests/test_step_events.py:823–859` | **Doesn't hold (B).** The scratch probe flags 7 drafts. A flag can lead to a successful repair. It causes a decline if the mismatch persists and the draft has no repair left. |
| `LEARNINGS.md:4208` A word now passes when the field holds it as a whole word. | `src/deploydesk/answer.py:518–528,544–546` `tests/test_answer.py:1730,1748–1752` | `Growth` matches the longer field. `Grow` fails against it. |
| `LEARNINGS.md:4210` The first code passed the status words along in a subclass of `dict`. | `build/f6/codex-prompt-round2.txt:6–18` `src/deploydesk/tools.py:191–198` | The round-two brief identifies the removed class as `_RecordWithStatuses`. The commit under review returns plain dictionaries. The first implementation is reported in that brief. |
| `LEARNINGS.md:4210–4211` A plain copy or a tool that doesn't read a file can lose that attribute silently. | `build/f6/codex-prompt-round2.txt:7–10` `tests/test_answer.py:1816–1829` | The test uses `.copy()`. A plain dictionary copy of a dictionary subclass does not copy instance attributes. |
| `LEARNINGS.md:4211–4212` A plain function now reads the status values just after the look-up. | `src/deploydesk/answer.py:1035–1043` `src/deploydesk/tools.py:265–290` | The graph calls `fixture_status_values` after the tool returns. The test removes the file contents after this and still repairs the draft. |
| `LEARNINGS.md:4212–4213` Naming only the first wrong fact would have spent a repair on each wrong fact. | `build/f6/codex-prompt-round2.txt:23–31` `src/deploydesk/answer.py:1430–1474` | **Doesn't hold (C).** Naming one at a time can spend a repair on each. A model can fix a second fact in the same reply, and the allowance can run out first. |
| `LEARNINGS.md:4213` One reason now names all mismatches. | `src/deploydesk/answer.py:514–537` `tests/test_answer.py:1766–1782` | Two mismatches yield one reason with two sentences in either tested draft order. |

## `README.md`

| Statement | Where it holds | Value on today’s data |
| --- | --- | --- |
| `README.md:38` Diagram's Check step checks format, that each cited chunk was found, and account facts it can read. | `src/deploydesk/answer.py:472–484,1446–1449` | Parsing precedes checking the returned chunks and then the account facts. |
| `README.md:90–91` After a look-up finds a record, the check compares seats, plan, status and renewal date. | `src/deploydesk/answer.py:508–537` | The four supported kinds use the four anchors. Question 1 on Check the result supplies a plan. |
| `README.md:91–92` It doesn't check whether the cited wording supports each claim. | `src/deploydesk/answer.py:478–484` `tests/test_step_events.py:51–56,826,858–861` | The repaired seat statement passes with a chunk about payment. |
| `README.md:423–425` An unreadable reply, a failed citation or a mismatch gets a repair with its reason while one is left. | `src/deploydesk/answer.py:1435–1459,1564–1581` | In the worked test, the two mismatching replies each get their own reason. |
| `README.md:425–426` The default allows up to two repairs per draft. | `src/deploydesk/config.py:40,133,173–175` `src/deploydesk/answer.py:1143–1151` | Default `MAX_REPAIRS` is 2. |

## `docs/ARCHITECTURE.md`

| Statement | Where it holds | Value on today’s data |
| --- | --- | --- |
| `docs/ARCHITECTURE.md:28` Check reads the draft's format and citations. | `src/deploydesk/answer.py:472–484,1446–1449` | A parsed draft must cite only returned chunks. |
| `docs/ARCHITECTURE.md:28–29` When a look-up finds a record, it also compares seats, plan, status and renewal date. | `src/deploydesk/answer.py:508–537` | All four kinds are present in the checker. The rule at lines 727–731 explains which facts it reads. |
| `docs/ARCHITECTURE.md:29–30` A failed check gets a repair while one is left. | `src/deploydesk/answer.py:1435–1459` | 99 and 98 each get one repair in the corrected test. |
| `docs/ARCHITECTURE.md:30` A draft gets up to two repairs by default. | `src/deploydesk/config.py:40,133,173–175` | The default is 2. |
| `docs/ARCHITECTURE.md:422` Diagram label for the answer graph and checks, with Python, LangGraph and Pydantic. | `src/deploydesk/answer.py:18–25,105–111,1607–1649` `src/deploydesk/schema.py:12–17,123–142` | The Python graph uses LangGraph and parses answers into Pydantic models. |
| `docs/ARCHITECTURE.md:422` The answer graph picks look-ups. | `src/deploydesk/answer.py:961–979,1352–1363` | The worked question picks `get_subscription(cus_acme)`. |
| `docs/ARCHITECTURE.md:422` It checks citations and account facts. | `src/deploydesk/answer.py:1446–1449` | The two operations run after parsing. |
| `docs/ARCHITECTURE.md:422` It runs answer review if it is on. | `src/deploydesk/answer.py:1248–1285` | The corrected test reaches the review step and uses no answer-review model. |
| `docs/ARCHITECTURE.md:454` The module map includes citation and account fact checks with graph, review, schema and events. | `src/deploydesk/answer.py:1446–1459` `src/deploydesk/schema.py:196–205` `src/deploydesk/step_events.py:169–179` `src/deploydesk/reviewer.py:1–8` | The code compares facts in the answer graph and the existing event schema carries the reason. |
| `docs/ARCHITECTURE.md:458` The read-only tools provide invoice and subscription facts and their files' status values. | `src/deploydesk/tools.py:205–290` | Current subscription statuses are active, canceled, read_only and trial. Invoice statuses are disputed, draft, open and paid. |
| `docs/ARCHITECTURE.md:727–728` After a record is found the check reads four kinds of account fact. | `src/deploydesk/answer.py:508–537` | Seats, plan, status and renewal date. |
| `docs/ARCHITECTURE.md:728` It reads them only next to their anchor words. | `src/deploydesk/answer.py:487–506,523–528` | The recorded plan matches “on the Growth plan”. The parenthetical “active” is left alone. |
| `docs/ARCHITECTURE.md:728–729` A fact that no returned record holds fails the check. | `src/deploydesk/answer.py:559–576` | 99 seats fails against 12. |
| `docs/ARCHITECTURE.md:729–730` The check also reads a draft that hands off. | `src/deploydesk/answer.py:1446–1449` `tests/test_step_events.py:823–847` | Both mismatching drafts in the worked test carry the handoff flag. |
| `docs/ARCHITECTURE.md:730–731` The records file supplies status values through `fixture_status_values`. | `src/deploydesk/answer.py:1038–1043` `src/deploydesk/tools.py:265–290` | The look-up of a subscription gets that file's status values, without relying on the returned record's own status alone. |
| `docs/ARCHITECTURE.md:742` Code writes one of five reason texts. | `src/deploydesk/answer.py:1564–1581` | Unknown citation, missing citation, invalid shape, invalid JSON and account fact mismatch. A larger-reply call sends no reason. |
| `docs/ARCHITECTURE.md:747` One reason says the reply isn't valid JSON. | `src/deploydesk/answer.py:1447–1452,1575–1581` | Bad JSON reaches the invalid JSON reason. |
| `docs/ARCHITECTURE.md:748–749` The mismatch reason names every unsupported fact and gives the draft and record values. | `src/deploydesk/answer.py:531–537,559–576` `tests/test_step_events.py:836–839` | One sentence is “The draft says 99 seats; the record says 12.” |
| `docs/ARCHITECTURE.md:751–752` Citation IDs and draft values come from the reply, and record values from look-ups. | `src/deploydesk/answer.py:480–484,514–531,566–574,1567–1572` | 99 comes from the draft and 12 from the subscription. |
| `docs/ARCHITECTURE.md:752` The repair prompt escapes the reason as it escapes the reply. | `src/deploydesk/answer.py:463–469` `src/deploydesk/prompting.py:154–195` `tests/test_answer.py:1826–1834` | The test shows the marker words replaced in both the reason and the last reply. |
| `docs/ARCHITECTURE.md:752–753` The log names the reason, without draft or record values. | `src/deploydesk/answer.py:1453–1456,1505–1508` `tests/test_answer.py:1832–1834` | The log stores `account_fact_mismatch`. The marker values are absent from the log records. |
| `docs/ARCHITECTURE.md:760` The checks don't prove a cited chunk supports the answer. | `src/deploydesk/answer.py:478–484` `tests/test_step_events.py:51–56,826,858–861` | The seat-count reply passes with a chunk that only says payment is due in 30 days. |
| `docs/ARCHITECTURE.md:760–761` The check leaves other forms, such as “twelve seats”, and other fields alone. | `src/deploydesk/answer.py:487–537` `build/f6/probe-real-reader.py:140–173` | Other fields caught by this rule in the probe: 0 of 658. |
| `docs/ARCHITECTURE.md:763` The last failed check can lead to a decline that says why. | `src/deploydesk/answer.py:1505–1516,1584–1592` | The persistent mismatch produces the named decline. |
| `docs/ARCHITECTURE.md:763–764` Unknown chunks, missing citations or an unreadable reply can cause it. | `src/deploydesk/answer.py:1546–1561,1584–1592` | These lead to the missing-evidence, unmet-subquestion or unreadable-reply kind, respectively. |
| `docs/ARCHITECTURE.md:764–765` A mismatch can cause it too. | `src/deploydesk/answer.py:198,1590` `tests/test_step_events.py:858–871` | The detail is “My draft's account facts didn't match the record.” |
| `docs/ARCHITECTURE.md:765–766` An empty search leads to a decline before the check. | `src/deploydesk/answer.py:980–991` `tests/test_step_events.py:1049–1064` | The blank search takes `plan-decline`, with no check event. |
| `docs/ARCHITECTURE.md:1115` Diagram label for the draft, chunks and record reaching validation. | `src/deploydesk/answer.py:1122,1143–1151` | Validation receives the reply and reads the saved chunks and look-up result from graph state. |
| `docs/ARCHITECTURE.md:1116` Diagram label for the checked draft reaching review. | `src/deploydesk/answer.py:1171–1179,1248–1251` `site/data/recordings/tool_chained_current_plan_features.json:685–703` | In the worked example both citations were found and the plan matches Growth. |
| `docs/ARCHITECTURE.md:1125` The model gets policy text and account facts. | `src/deploydesk/answer.py:430–460,1073–1091` | Both sections appear in the draft prompt with the returned chunks and Growth record. |
| `docs/ARCHITECTURE.md:1125–1126` The check compares a stated plan with the record, as in “on the Growth plan”. | `src/deploydesk/answer.py:494–495,518–520` `site/data/recordings/tool_chained_current_plan_features.json:147–157,685–703` | The example's phrasing is read under the rule at lines 727–731 and matches Growth. |
| `docs/ARCHITECTURE.md:1126–1127` The terminal prints the answer and the trace. | `src/deploydesk/cli.py:230–242,252–261` | The CLI displays the question's result and trace. |
| `docs/ARCHITECTURE.md:2214` The decision list links the account fact comparison. | `docs/adr/0062-the-check-compares-a-drafts-account-facts-with-the-record.md:24–46` | The new ADR owns the rule. |

## Other docs and the figure entry

| Statement | Where it holds | Value on today’s data |
| --- | --- | --- |
| `docs/adr/README.md:284` ADR-0062 supersedes the part of ADR-0058 that limits what a reason may quote. | `docs/adr/0058-two-repairs-each-told-the-reason.md:38–47,60–62` `src/deploydesk/answer.py:564–576,1571–1572` | A fifth ordinary reason can quote the draft's and the records' values. |
| `docs/adr/README.md:288` ADR-0062's label and link. | `docs/adr/0062-the-check-compares-a-drafts-account-facts-with-the-record.md:1,26–27` | The label matches the decision title. |
| `docs/adr/README.md:288` Read four facts next to their anchors after a look-up finds a record. | `src/deploydesk/answer.py:487–537` | The check reads seats, plan, status and renewal date. |
| `docs/adr/README.md:288` A fact missing from all returned records gets a repair. | `src/deploydesk/answer.py:559–576,1457–1459` | The bad count in the worked example gets the first available repair. |
| `docs/discovery-brief.md:57` Diagram label for format, returned citations and readable account facts. | `src/deploydesk/answer.py:472–484,1446–1449` | The parser, citation check and fact check run in that order. |
| `docs/discovery-brief.md:156–157` With a returned record, stated seats, plan, status and renewal date must match. | `src/deploydesk/answer.py:508–537,559–576` | Under the next sentence's anchor rule, the example matches 12 seats or flags 99. |
| `docs/discovery-brief.md:157` Code reads each only next to its anchor, as in “12 seats”. | `src/deploydesk/answer.py:487–506,523–528` | “12 seats” is read. “Twelve seats” isn't. |
| `docs/discovery-brief.md:199` The instruction to answer from policy and account facts goes to the answer model. | `src/deploydesk/prompts/answer_draft.txt:1–9` `src/deploydesk/answer.py:1073–1091` | The prompt includes each source and tells the model how to use it. |
| `docs/discovery-brief.md:199` Four account facts are compared with the record. | `src/deploydesk/answer.py:508–537` | Seats, plan, status and renewal date, under the rule at lines 156–157. |
| `docs/discovery-brief.md:199` Code doesn't check that the cited text supports the claim. | `src/deploydesk/answer.py:478–484` | Code checks the document and chunk IDs against the search result. |
| `docs/discovery-brief.md:199` Answer review, when on, checks whether the evidence supports the claim. | `src/deploydesk/prompts/reviewer.txt:1–17` `src/deploydesk/answer.py:1265–1308` | The answer-review model is asked to judge what the supplied evidence supports. |
| `docs/reference.md:197` The answer-review setting is optional, blank by default, and must be blank for the two named prompt loop commands. | `src/deploydesk/config.py:617–635` `prompt_loop/answer.py:77–79` `prompt_loop/retest.py:554–555` | Blank means no review model. The prompt loop requires that for its measurement. |
| `docs/reference.md:197` A draft goes to answer review after the check when the model is set. | `src/deploydesk/answer.py:1248–1285` | A failed draft takes the decline route instead. |
| `docs/reference.md:197` The checks cover format, citations and readable account facts. | `src/deploydesk/answer.py:1446–1449` | All three operations run for a readable subscription draft with valid citations. |
| `docs/reference.md:301–303` An optional second model reads the checked draft before it goes out. | `src/deploydesk/answer.py:1248–1308` | The review step can read a checked draft or send it on without a call when off. |
| `docs/reference.md:303` Answer review is off by default. | `src/deploydesk/config.py:617–635` | No `REVIEWER_MODEL` gives no configured answer-review client. |
| `docs/running.md:114–115` The live answer is checked for format, citations and readable account facts before it is shown. | `src/deploydesk/answer.py:1446–1449,1248–1274` | The mismatch is repaired before the corrected answer is shown. |
| `docs/running.md:1611–1612` A repair call follows a reply that can't be read, is cut off, has bad citations or mismatches the record. | `docs/running.md:1609–1614` `src/deploydesk/answer.py:1435–1459,1476–1503` | With allowance left, the first three ordinary failure types and the mismatch get reasoned repairs. The larger-reply call counts in the repair total. |
| `docs/running.md:3932–3934` The recorded example check reads the draft, chunk choices, counts, plans and check verdict from the recording. | `dev/demo-site/checks/steps.mjs:532–545` `site/js/check.js:53–72` | Question 1 has one record and the plan Growth. Question 2 has zero. The overall verdicts were recorded. |
| `docs/threat-model.md:454` Code checks account facts while DeployDesk answers. | `src/deploydesk/answer.py:1446–1449` | It runs within the draft check, before answer review. |
| `docs/threat-model.md:454–455` When a look-up finds a record, code compares the four listed facts with it. | `src/deploydesk/answer.py:508–537` | The limitation at lines 469–470 gives the anchor rule. |
| `docs/threat-model.md:455–456` A mismatch gets a repair naming both values. | `src/deploydesk/answer.py:564–576,1457–1459` `tests/test_step_events.py:836–839` | The first repair names 99 and 12. |
| `docs/threat-model.md:456–457` DeployDesk declines when the last repaired reply still mismatches. | `src/deploydesk/answer.py:1505–1516,1584–1592` `tests/test_step_events.py:858–871` | The persistent mismatch declines after two calls. |
| `docs/threat-model.md:458` The named step-events test covers repair and decline. | `tests/test_step_events.py:819–871` | Both variants assert two repairs and their reasons. One asserts 12 seats and the other the exact decline and its kind. |
| `docs/threat-model.md:459` The named answer test checks rejected mismatches. | `tests/test_answer.py:1749–1763` | Seven parameter cases assert the full mismatch reason. They cover seats, plan, status and renewal date. |
| `docs/threat-model.md:469` The check reads only four kinds of account fact, at their anchors. | `src/deploydesk/answer.py:487–537` | The checks skip unanchored values and other fields. |
| `docs/threat-model.md:469–470` A wrong amount or alternate wording still goes out. | `src/deploydesk/answer.py:508–537,1248–1308` `build/f6/probe-real-reader.py:140–173` | **Doesn't hold (D).** The account fact check leaves those claims alone. The draft must still pass the other checks and answer review can intervene if on. |
| `dev/review_tools/figures.tsv:93` The figure is “249 of 356”, with the December 10 probe recorded in F6 as its source. | `docs/adr/0062-the-check-compares-a-drafts-account-facts-with-the-record.md:185` `dev/milestones/milestone-12-ring10-recorded-mode.md:1488–1489` `build/f6/probe-real-reader.py:140–173` | Both text sources contain “249 of 356”. Both probes reproduce it. The inventory check read 92 figures. |

## ADR-0062

Lines in the Statement column refer to `docs/adr/0062-the-check-compares-a-drafts-account-facts-with-the-record.md`.

| Statement | Where it holds | Value on today’s data |
| --- | --- | --- |
| 1. The check compares a draft's account facts with the record. | `src/deploydesk/answer.py:508–537,1446–1449` | 99 seats is compared with the subscription's 12. |
| 3. Status is Accepted. | `dev/milestones/milestone-12-ring10-recorded-mode.md:1472–1490` | F6 records the December 10 decision and calls for an ADR. |
| 4. Decision date is 2026-12-10. | `dev/milestones/milestone-12-ring10-recorded-mode.md:1472` | The date matches the detailed decision. |
| 5–6. It partially supersedes the four reasons and the limit on quoting from a reply. | `docs/adr/0058-two-repairs-each-told-the-reason.md:38–47,60–62` `src/deploydesk/answer.py:1564–1581` | The new reason is a fifth reason text and quotes two sources. |
| 6. The existing repair rules still hold. | `src/deploydesk/answer.py:1430–1459,1476–1503` `tests/test_step_events.py:836–847` | The draft keeps its repair allowance. Each ordinary repair gets the original prompt, latest failed reply and reason. |
| 8. Context. | `dev/reviews/2026-11-27-account-statements.md:97,121` | The section explains the earlier check and the observed failure. |
| 10. The answer model drafts each answer. | `src/deploydesk/answer.py:1073–1098` | The live-model path sends the draft prompt to the answer model. |
| 10–11. The draft uses policy chunks and the account look-ups' records. | `src/deploydesk/answer.py:430–460,1073–1091` | A successful account question includes both sections. |
| 11–12. A record is one subscription or invoice. | `src/deploydesk/tools.py:210–262` `data/fixtures/subscriptions.json:3–13` `data/fixtures/invoices.json:23–42` | The two read-only look-ups return one record each on success. |
| 12–13. The old check read form and citations. | `84349a4:src/deploydesk/answer.py:1335–1339` | The old success path followed parsing and citation checking directly. |
| 13–14. The call asking the answer model to fix a failed reply is a repair. | `docs/adr/0058-two-repairs-each-told-the-reason.md:29–47` `src/deploydesk/answer.py:1457–1459,1476–1484` | A draft with a repair left gets a repair call and the ordinary failure's reason. |
| 16–17. The old code didn't check the draft's account facts against the record. | `84349a4:src/deploydesk/answer.py:1335–1339` | The 99-seat claim could pass as validly shaped and cited. |
| 17. A statement check found the case on November 27. | `dev/reviews/2026-11-27-account-statements.md:1,97,121` | The record describes the 99-versus-12 run. |
| 17–18. Review was off by default, and the stand-in said 99 where the record had 12. | `src/deploydesk/config.py:617–635` `dev/reviews/2026-11-27-account-statements.md:97` `data/fixtures/subscriptions.json:3–10` | The model was off in the reported run. The record's seat count is 12. |
| 18. The stand-in draft passed. | `dev/reviews/2026-11-27-account-statements.md:97` `84349a4:src/deploydesk/answer.py:1335–1339` | Before F6, the current result would not follow from these values. The reported historical result is a pass. |
| 20. Free text makes it hard to recognise a claim without flagging a correct draft. | `build/f6/probe-real-reader.py:81–87,101–113,168` | The broad rule flagged 49 calculation drafts while the narrower rule flagged none on the sample. |
| 21–22. The December 10 probe tried three ways on 261 saved drafts from 20 questions after successful look-ups. | `build/f6/probe-real-reader.py:9–51,81–87,101–113,147–173` `docs/adr/0062-the-check-compares-a-drafts-account-facts-with-the-record.md:175–179` | **Doesn't hold (A).** Two ways ran. The proposed field from the answer model was discussed. The draft and question counts hold. |
| 24. Decision. | `src/deploydesk/answer.py:487–537,1446–1459` | The section specifies the comparison now in code. |
| 26–27. After a successful look-up the check reads four kinds, each by its anchor. | `src/deploydesk/answer.py:487–537` | The four kinds are listed below the rule. |
| 27. A fact absent from every returned record gets a repair. | `src/deploydesk/answer.py:559–576,1457–1459` | The 99-seat reply gets a repair under the allowance given at lines 42–43. |
| 29. What it reads. | `src/deploydesk/answer.py:487–537` | Four rules follow. |
| 31. Seats reads a number right before “seat” or “seats”. | `src/deploydesk/answer.py:487–493` `tests/test_answer.py:1730,1748–1750` | **Doesn't hold (E).** “1,250 paid seats” is read as well. The pattern also allows “active”, “billed” and “licensed”. |
| 32. Plan reads a capitalised name in “on the Growth plan” or “your Growth plan”. | `src/deploydesk/answer.py:494–495,518–520` `tests/test_answer.py:1730–1731,1750–1751` | Growth is recognised in both forms. “Your current plan” and “Upgrade to the Scale plan” yield no claim. |
| 33. Status reads a value after “status”. | `src/deploydesk/answer.py:523–528` `tests/test_answer.py:1731–1733,1752–1753` | The examples “status: paid” and “status is \`ACTIVE\`” are read, as are the documented variants with a separator or quotes. |
| 33–34. Only status values in the look-up's records file count. | `src/deploydesk/answer.py:523–528,1038–1043` `src/deploydesk/tools.py:265–290` | A subscription look-up alone knows active, canceled, read_only and trial. An invoice look-up adds its file's words for that question. |
| 35–36. The renewal date can use ISO or a named month, within 40 characters of “renew”, in the same clause. | `src/deploydesk/answer.py:496–506,549–553` `tests/test_answer.py:1731–1738,1754–1755` | **Doesn't hold (F).** The code stops at specified punctuation or a line break. “The plan renews and the invoice is due August 1, 2026” can still be read as a renewal claim. |
| 38. A fact passes if any returned record holds it. | `src/deploydesk/answer.py:559–568` `tests/test_answer.py:1732–1733` | The status “active” or “paid” can match either returned record. |
| 38–39. A word passes if it occurs as a whole word in the record's field. | `src/deploydesk/answer.py:518–528,544–546` | “Active” doesn't match “inactive”. |
| 39–40. Growth followed by injected text still supports the anchored plan. | `data/fixtures/subscriptions.json:25–32` `tests/test_answer.py:1718–1723,1730,1742–1745` | The current rule flags none of the seven drafts the whole-field version flags. |
| 42–43. On a mismatch, each draft can get up to two repairs by default, via `MAX_REPAIRS`. | `src/deploydesk/config.py:40,133,173–175` `src/deploydesk/answer.py:1143–1151,1430–1459` | The worked test gives the draft the default allowance of two. |
| 44–45. One reason gives one sentence per mismatch in draft order. | `src/deploydesk/answer.py:531–537,559–576` `tests/test_answer.py:1766–1782` | Both tested orderings retain the claim order. |
| 44–45. Example mismatch reason gives 99 and 12. | `tests/test_step_events.py:836–839` `src/deploydesk/answer.py:570–576` | “The draft says 99 seats; the record says 12.” |
| 45–46. The decline shown follows an unfixed final mismatch. | `src/deploydesk/answer.py:198,773–782,1505–1516,1584–1592` `tests/test_step_events.py:858–871` | The still-wrong case matches all three sentences of the displayed decline. |
| 48. The draft's form and citations come before account facts. | `src/deploydesk/answer.py:1446–1449` | Parsing and citation checking precede `_check_account_facts`. |
| 48–49. No returned record means no account fact is read. | `src/deploydesk/answer.py:514–535,561–562` | The Slack recording contains no look-up result and yields no claim. |
| 49–50. The check also reads a draft that hands off. | `src/deploydesk/answer.py:1446–1449,1171–1179` `tests/test_step_events.py:823–847` | Both flagged replies carry the handoff flag. A checked handoff can go out as written. |
| 52. The reason quotes the draft's value and the records' values. | `src/deploydesk/answer.py:564–576` `tests/test_answer.py:1749–1763` | A wrong status names the draft's value and both distinct returned values. |
| 52–53. The prompt escapes the values as it escapes the reply. | `src/deploydesk/answer.py:463–469` `src/deploydesk/prompting.py:154–195` `tests/test_answer.py:1826–1834` | The marker-based test sees `CONTEXT END` and `TOOL RESULTS END` in the reason and the escaped draft in the repair. |
| 53–54. The log names `account_fact_mismatch` and gives no mismatching values. | `src/deploydesk/answer.py:1453–1456,1505–1508` `tests/test_answer.py:1832–1834` | The structured reason has no draft or record value. |
| 56. The check misses amounts, invoice dates, billing periods and other fields. | `src/deploydesk/answer.py:514–535` `build/f6/probe-real-reader.py:140–173` | The probe catches 0 of 658 changed values in other fields. |
| 56–57. It misses alternate forms such as “twelve seats” and “it's active”. | `src/deploydesk/answer.py:490–493,523–528` | These examples supply no match. |
| 57–58. Swapped counts can pass when both records were returned. | `src/deploydesk/answer.py:514–517,564–568` | A draft can state the other record's count because the check accepts a value from either record. |
| 60. Edge cases. | `tests/test_step_events.py:819–871` `tests/test_answer.py:1729–1782` | The section points to three code tests. |
| 62–63. Every reply keeps the wrong seat count and the named variant declines after two repairs. | `tests/test_step_events.py:819–841,858–871` | **Doesn't hold (G).** The test exists and asserts the two calls and decline. The first reply says 99, and both repairs say 98. |
| 64–65. The named mismatch-order test proves that two wrong facts get one reason in draft order. | `tests/test_answer.py:1766–1782` | Both `seats-first` and `renewal-first` assert the complete joined string. |
| 66–67. The named acceptance test directly covers “Upgrade to the Scale plan”, “status fields” and “99.12 seats”. | `tests/test_answer.py:1729–1745` `src/deploydesk/answer.py:490–495,523–528` | **Doesn't hold (H).** The test exists and covers the decimal, “Compare the Scale plan”, and “The status field is unavailable.” A direct replay separately verifies the ADR's three examples yield no claim. |
| 69–70. The events' reason and decline's kind gain `account_fact_mismatch`. | `src/deploydesk/schema.py:196–205,384–389` `src/deploydesk/answer.py:1505–1516,1584–1592` | The repaired and rejected replies and decline use the new enum value. |
| 70. There is no new saved field. | `src/deploydesk/tools.py:198` `src/deploydesk/schema.py:196–205,384–389` `src/deploydesk/answer.py:1059–1062` | The added status vocabulary stays in memory. The events and decline reuse existing fields. |

### ADR-0062 before and after

| Statement | Where it holds | Value on today’s data |
| --- | --- | --- |
| 72. “Before and after”. | `84349a4:src/deploydesk/answer.py:1335–1339` `src/deploydesk/answer.py:1446–1449` | The diagrams compare validation before and after adding account facts. |
| 76. “Before - what the check reads in a draft”. | `84349a4:src/deploydesk/answer.py:1335–1339` | The old check read form and citations. |
| 99. “After - what the check reads in a draft”. | `src/deploydesk/answer.py:1446–1449` | The check now reads recognised account facts too. |
| 80. Before, the model drafted and the check read form and citations. | `84349a4:src/deploydesk/answer.py:1335–1339` | No fact comparison followed those checks. |
| 80. Before, a failed reply got a repair while one was left and was checked again. | `84349a4:src/deploydesk/answer.py:1323–1399` | The loop applied parsing and citations on each attempt. |
| 80. Before, the last still-failing reply led to a decline. | `84349a4:src/deploydesk/answer.py:1393–1404` | The exhausted path gives a deficiency. |
| 80. Before, a checked draft went to answer review regardless of its account facts. | `84349a4:src/deploydesk/answer.py:1139–1165,1335–1368` | The November test passed a wrong count with review off. |
| 81. “Write a draft”. | `84349a4:src/deploydesk/answer.py:970–1016` | The model returns a raw draft. |
| 82. “Check the result” covers form and citations. | `84349a4:src/deploydesk/answer.py:1335–1339` | The old check parses and checks citation membership. |
| 83. “Repair, while one is left”. | `84349a4:src/deploydesk/answer.py:1323–1350` | The allowance limits calls. |
| 84. “Review, if switched on”. | `84349a4:src/deploydesk/answer.py:1150–1170` | With no configured model the step passes the checked draft through. |
| 85. “Decline”. | `84349a4:src/deploydesk/answer.py:1139–1142,1393–1404` | The exhausted check hands control to the decline step. |
| 87. Before, “Passes” goes to review. | `84349a4:src/deploydesk/answer.py:1139–1142` | A checked draft uses the review route. |
| 88. Before, “Fails” leads to repair. | `84349a4:src/deploydesk/answer.py:1344–1350` | A repair runs only with allowance left, as the repair node label says. |
| 89. Before, “Repaired reply” goes back to Check. | `84349a4:src/deploydesk/answer.py:1328–1339,1368–1389` | The next loop reads the new reply. |
| 90. Before, “No repair left” sends the repair to Decline. | `84349a4:src/deploydesk/answer.py:1328–1368,1393–1404` | **Doesn't hold (I).** The last repair can use up the allowance and still return a passing reply. The check decides after reading it. |
| 103. After, the model drafts and the check reads form and citations. | `src/deploydesk/answer.py:1073–1098,1446–1449` | These checks still precede account facts. |
| 103. After those checks pass, account facts are compared with returned records. | `src/deploydesk/answer.py:508–537,1446–1449` | The seat-count mismatch is caught after the handoff draft passes the preceding checks. |
| 103. A wrong fact gets a repair naming both values, as a form or citation failure does. | `src/deploydesk/answer.py:1564–1581` | **Doesn't hold (J).** Ordinary repairs give a reason. The reason for a bad fact gives the draft's and records' values. The other reasons do not give that pair. |
| 103. With no repair left DeployDesk declines. | `src/deploydesk/answer.py:1457–1459,1470–1474,1505–1516` | The description refers to a draft that remains failed. The corrected final reply passes. |
| 104. “Write a draft”. | `src/deploydesk/answer.py:1073–1098` | The answer model supplies the draft. |
| 105. “Check the result” first covers form and citations. | `src/deploydesk/answer.py:1446–1449` | Formatting and citation checks precede the new comparison. |
| 106. “Account facts match the record?” | `src/deploydesk/answer.py:508–537` | It raises once for the unheld values. |
| 107. “Repair, while one is left”. | `src/deploydesk/answer.py:1457–1459` | Two calls in the worked test. |
| 108. “Review, if switched on”. | `src/deploydesk/answer.py:1248–1274` | A checked reply reaches the step even when it makes no review call. |
| 109. “Decline”. | `src/deploydesk/answer.py:1248–1251,1505–1516` | The rejected draft has a deficiency. |
| 111. “Passes” from form and citations goes to account facts. | `src/deploydesk/answer.py:1446–1449` | Both repairs in the worked test reached the comparison. |
| 112. “Yes, or no record found” goes to review. | `src/deploydesk/answer.py:561–562,1470–1474,1248–1251` | Missing records supply no values to compare. When the draft exists and all checks pass it goes to review. |
| 113. “Fails” from the form and citations check goes to repair. | `src/deploydesk/answer.py:1446–1459` | A draft with a repair left can try again. |
| 114. “No: sends both values” goes to repair. | `src/deploydesk/answer.py:564–576,1457–1459` | The first repair receives 99 and 12. |
| 115. “Repaired reply” goes back through the check. | `src/deploydesk/answer.py:1435–1449,1480–1484` | The two repaired replies are compared in order. |
| 116. “No repair left” sends the repair to Decline. | `src/deploydesk/answer.py:1435–1459,1470–1474,1505–1516` | **Doesn't hold (I).** The corrected test uses its last repair and passes. The check takes the decline route only if the reply still fails. |
| 123. A draft that passes form and citations is held to the returned record. | `src/deploydesk/answer.py:1446–1449` | Only the recognised claims in covered fields are held to it. |

### ADR-0062 worked example

| Statement | Where it holds | Value on today’s data |
| --- | --- | --- |
| 125, 127. Worked example, “A draft that gives the wrong seat count”. | `tests/test_step_events.py:819–832` | The first model reply says 99. |
| 129. The look-up finds the record, and the draft misquotes it. | `data/fixtures/subscriptions.json:3–10` `tests/test_step_events.py:823–839` | The record holds 12. |
| 133, 140, 154. The support agent's question names `cus_acme` and asks how many seats are on the subscription. | `tests/test_step_events.py:831–833` | The test uses the quoted question verbatim. |
| 134. “Support agent”. | `tests/test_step_events.py:831–833` | The caller supplies the subscription question. |
| 135. “Plan the next step”. | `src/deploydesk/answer.py:961–991` | The plan first chooses the look-up and then the search. |
| 136. “Look up the account”. | `src/deploydesk/answer.py:1035–1043` | The selected tool reads a subscription. |
| 137. “Search the policies”. | `src/deploydesk/answer.py:1003–1020` `tests/test_step_events.py:175–178` | The stand-in search returns one chunk. |
| 138. “Check the result”. | `src/deploydesk/answer.py:1131–1152,1446–1459` | The two bad replies reach the fact check. |
| 139. “Answer model”. | `src/deploydesk/answer.py:1073–1098` `tests/test_step_events.py:823–827` | The stand-in supplies the sequence of three replies. |
| 154–155. Review is off and the draft gets the default two repairs. | `tests/test_step_events.py:831–845` `src/deploydesk/config.py:40,617–635` | The test sets `repairs=2` explicitly and asserts zero review calls. |
| 133, 141, 156. Plan picks a look-up of `cus_acme`. | `tests/test_step_events.py:831–839` `src/deploydesk/answer.py:961–979,1352–1363` | The question names the subscription and customer id, and Plan selects `get_subscription`. |
| 133, 142, 156–157. The returned record has 12 seats, plan Growth and status active. | `data/fixtures/subscriptions.json:3–10` `src/deploydesk/answer.py:1038–1043` | All three values are in the fixture the test uses. |
| 133, 143, 157. Plan starts the search after the look-up. | `src/deploydesk/answer.py:961–991` `tests/test_step_events.py:831–833` | When no search has run yet, the look-up result feeds the first search. |
| 144. The search returns chunks to Plan. | `src/deploydesk/answer.py:1003–1020` `tests/test_step_events.py:175–178` | The test search returns one chunk. The graph saves it for Plan. |
| 157. The found chunks go into the draft prompt. | `src/deploydesk/answer.py:430–441,1073–1091` `tests/test_step_events.py:51–56,175–178` | The draft prompt receives the single payment chunk. |
| 145. Plan sends the draft prompt with the record and chunks to the answer model. | `src/deploydesk/answer.py:980–991,1073–1098` | **Doesn't hold (K).** Plan chooses Write a draft. Write a draft builds and sends the prompt. |
| 133, 146, 158. The model's first draft says “The record has 99 seats.” | `tests/test_step_events.py:823–827` | The stand-in reply contains that text. |
| 158–159. The first draft hands off and can cite no chunk. | `tests/test_step_events.py:823–824` `src/deploydesk/schema.py:129–142` | `needs_escalation` is true and `citations` is empty. |
| 159. The draft passes form and citation checks. | `src/deploydesk/answer.py:1446–1449` `tests/test_step_events.py:844–848` | The test reaches the account fact failure, which requires the preceding checks to pass. |
| 160. The check reads 99 seats and finds 12 in the record. | `src/deploydesk/answer.py:490–493,514–517` `data/fixtures/subscriptions.json:3–10` | Regex match: 99. Values available to match: 12. |
| 133, 147, 160–161. Repair 1 names both seat counts. | `src/deploydesk/answer.py:570–576,1459` `tests/test_step_events.py:836–839` | The test asserts the exact sentence for 99 against 12. |
| 133, 148, 162. The first repaired reply says 98 seats. | `tests/test_step_events.py:823–827,836–839` | `latest` replaces 99 with 98 and is returned for repair 1. |
| 133, 149, 162–163. Repair 2 gives the reason for 98 against 12. | `src/deploydesk/answer.py:570–576,1459` `tests/test_step_events.py:836–841` | The test asserts the exact 98-versus-12 reason. |
| 162–163. Repair 2 sends only the latest reply and the reason. | `src/deploydesk/answer.py:463–469,1459` `tests/test_step_events.py:835–841` | **Doesn't hold (L).** The test also requires the second repair to start with the original draft prompt. Only the earlier failed reply is omitted. |
| 133, 150, 164. The second repaired reply says “The record has 12 seats.” and cites a chunk. | `tests/test_step_events.py:51–56,825–827,858–861` | The text changed, and the original chunk citation stayed in the JSON reply. |
| 133, 164–165. The corrected reply passes and goes out as the answer. | `tests/test_step_events.py:844–857` `src/deploydesk/answer.py:1248–1274` | The last check verdict is passed. The full answer text is 12 seats. |
| 151. Check sends the answer straight to the support agent. | `tests/test_step_events.py:858–861` | **Doesn't hold (M).** The test asserts `check-review` and then `review-answer`. The review step makes no model call. |
| 165–166. The events record two repairs, both `account_fact_mismatch`. | `tests/test_step_events.py:842–854` `src/deploydesk/step_events.py:169–179` | Two replies and two repair arrows name the reason. |
| 166. No log line holds the reason's text. | `tests/test_step_events.py:855–857` `src/deploydesk/answer.py:1453–1456` | The test excludes “The draft says” from the captured log records. |
| 168. The named `[corrected]` case exists. | `tests/test_step_events.py:819–820,858–861` | This pytest case asserts the final answer and route. |
| 168–169. It pins a search returning one chunk of one sentence. | `tests/test_step_events.py:51–52,175–178,831–833` | The search returns a chunk containing one sentence about payment. |

### ADR-0062 alternatives and consequences

| Statement | Where it holds | Value on today’s data |
| --- | --- | --- |
| 171. Alternatives considered. | `dev/milestones/milestone-12-ring10-recorded-mode.md:1469–1471,1486–1488` | The milestone records the three alternatives. |
| 173. Leave the comparison to answer review. | `dev/milestones/milestone-12-ring10-recorded-mode.md:1470–1471` | The milestone says this was considered. |
| 173–174. Review is off by default and the model may miss the number. | `src/deploydesk/config.py:617–635` `src/deploydesk/prompts/reviewer.txt:1–17` | The optional review is a model call with instructions, so its judgment does not guarantee a match. |
| 175. Ask the answer model for a list of claims in a new field. | `dev/milestones/milestone-12-ring10-recorded-mode.md:1486–1487` `src/deploydesk/schema.py:123–142` | This would add a model reply field. |
| 175–177. The field could describe any claim, but the model could list 12 and say 99 in its text. | `src/deploydesk/schema.py:123–142` `src/deploydesk/answer.py:1446–1449` | The proposed list would come from the same model. It would supply no independent check that the text says the listed values. |
| 177. Only a paid run could measure the alternative. | `build/f6/probe-real-reader.py:81–87,101–113` `src/deploydesk/answer.py:1073–1098` | A live-model quality test needs new replies with the proposed field. The local probes have old reply text. |
| 178. The broad rule looks for every date and number in the record, question or policies. | `build/f6/probe-real-reader.py:59–60,90–113` | The probe gathers numbers and ISO dates and accepts text from those three sources. |
| 178–179. It flags 49 of 261 correct drafts, mostly calculated totals. | `build/f6/probe-real-reader.py:101–113,147–168` `data/fixtures/invoices.json:23–88` `evals/results/loop/retests/2026-11-07T131059.097224Z-change-0002/after-answers.jsonl:14` `evals/results/loop/retests/2026-11-07T131059.097224Z-change-0002/after-judge.jsonl:14` | **Doesn't hold (U).** All 49 flags are on unmodified drafts. Aster has 23, Briar 11 and Cobalt 15. The rule flags totals such as 1,650.00, 1,800.00 and 990.00. One Aster draft also states an incorrect total before correcting itself. |
| 181. Consequences. | `src/deploydesk/answer.py:508–537,1446–1459` `build/f6/probe-real-reader.py:147–173` | The section covers measured detection and the work of maintaining the check. |
| 183. Wrong supported facts can get a repair with review off. | `src/deploydesk/answer.py:508–537,1446–1459` `tests/test_answer.py:1749–1763` `tests/test_step_events.py:842–845` | The Decision's anchor rules apply. Code checks the fact before any model could review it. |
| 184. The check flags no correct draft in the 261. | `build/f6/probe-real-reader.py:149–152,168` | Rule A flags 0 before planting. |
| 184–185. It detects 249 of 356 changed values in the four covered fields. | `build/f6/probe-real-reader.py:140–173` | The four category totals sum to 249 of 356. |
| 185–186. It detects none of 658 changes in other fields. | `build/f6/probe-real-reader.py:140–173` | Other fields detected: 0 of 658. |
| 187. Each flag costs one repair call. | `src/deploydesk/answer.py:1452–1459,1480–1489,1505–1516` `tests/test_step_events.py:842–856` | **Doesn't hold (N).** The still-wrong case logs three flags, uses two repairs and declines. With no allowance left the final flag makes no call. |
| 187. A flag on a correct draft would cost two calls and a decline. | `src/deploydesk/answer.py:1430–1459,1470–1474,1505–1516` | **Doesn't hold (O).** It can be fixed on the first reply. A decline requires that the check still fails when the allowance runs out. |
| 188–189. A new anchor calls for a code change, a test and rereading the 261 drafts. | `src/deploydesk/answer.py:487–506,514–535` `build/f6/probe-real-reader.py:81–87,168` | The anchors are patterns in code. The probe currently measures 0 flags on the saved drafts and can be rerun. |
| 190. A successful look-up reads its records file a second time for status values. | `src/deploydesk/answer.py:1038–1043` `src/deploydesk/tools.py:205–290` | In the normal fixture-backed path, the tool reads the record and the helper reloads its file. |
| 191–192. Revisit when a correct draft is flagged or a saved run gives a wrong value in a field the check leaves alone. | `src/deploydesk/schema.py:196–205,384–389` `build/f6/probe-real-reader.py:147–173` | The new reason can identify a flag in a saved event. The current sample has 0 flags before planting and 658 planted errors in other fields that the check leaves alone. |

## Storyboard, home page and step events

| Statement | Where it holds | Value on today’s data |
| --- | --- | --- |
| `dev/demo-design/storyboard.toml:106` A citation must refer to a returned chunk, and a draft without a handoff must cite one. | `src/deploydesk/schema.py:129–142` `src/deploydesk/answer.py:479–484` | Question 1 cites two found chunks. The first handoff draft in the worked test can cite none. |
| `dev/demo-design/storyboard.toml:106` When a look-up found a record, stated seats, plan, status and renewal date must match. | `src/deploydesk/answer.py:508–537` | The summary states the four kinds. The Check the result page gives the anchors and rule for missing fields. |
| `dev/demo-design/storyboard.toml:106` A draft gets up to two repairs by default. | `src/deploydesk/config.py:40,133,173–175` | Default `MAX_REPAIRS` is 2. |
| `dev/demo-design/prototypes/storyboard.json:37` Every cited chunk must have been found and a draft without a handoff must cite one. | `src/deploydesk/schema.py:129–142` `src/deploydesk/answer.py:479–484` | The prototype carries the storyboard's same wording and rules. |
| `dev/demo-design/prototypes/storyboard.json:37` The four stated facts must match the record when a look-up finds it. | `src/deploydesk/answer.py:508–537` | The four supported kinds in the storyboard and prototype agree. |
| `dev/demo-design/prototypes/storyboard.json:37` Two repairs per draft by default. | `src/deploydesk/config.py:40,133,173–175` | The prototype agrees with the configured default. |
| `dev/demo-design/storyboard.toml:256` With no repair left, an unreadable reply, unknown or missing citation, or mismatch leads to a decline. | `src/deploydesk/answer.py:1457–1459,1505–1516,1584–1592` | The persistent mismatch in the test takes `check-decline`. |
| `dev/demo-design/storyboard.toml:256` A cut-off reply with no larger reply or repair left, or a failed repair call, leads to a decline. | `src/deploydesk/answer.py:1438–1444,1492–1503,1519–1528` | There is no second larger reply. A failed repair call takes the model-error decline. |
| `dev/demo-design/storyboard.toml:279` Unreadable replies, unknown or missing citations and mismatches are ordinary repair reasons. | `src/deploydesk/answer.py:1446–1459,1546–1581` | Each listed failure can use the repair arrow. |
| `dev/demo-design/storyboard.toml:279` With a repair left the call includes the reason. | `src/deploydesk/answer.py:463–469,1457–1459` | The two repairs get the two seat-count reasons in the worked test. |
| `dev/demo-design/storyboard.toml:279` The ordinary allowance is two by default. | `src/deploydesk/config.py:40,133,173–175` | The default is 2 per draft. |
| `dev/demo-design/storyboard.toml:279` A cut-off reply gets a larger reply limit and no reason. | `src/deploydesk/answer.py:1438–1444,1480–1484` | It resends the original draft prompt alone if the larger call is available. |
| `dev/demo-design/storyboard.toml:279` A larger reply spends a repair, at most once per question. | `src/deploydesk/answer.py:1430–1444,1480–1503` `src/deploydesk/request_calls.py:47–51,63–98` | The next cut-off reply cannot get a second enlarged call. |
| `site/index.html:125` The Check card says that citations must refer to found chunks and a draft without a handoff must cite one. | `src/deploydesk/schema.py:129–142` `src/deploydesk/answer.py:479–484` | The card matches the storyboard and prototype text. |
| `site/index.html:125` When a look-up found a record, the four stated account facts must match it. | `src/deploydesk/answer.py:508–537` | This is the card's summary of what the deep dive explains. |
| `site/index.html:125` The card gives the default two repairs. | `src/deploydesk/config.py:40,133,173–175` | The default is 2. |
| `site/index.html:181` The decline arrow describes exhaustion after an unreadable reply, bad or missing citation, or a wrong fact. | `src/deploydesk/answer.py:1457–1459,1505–1516,1584–1592` | The new reason maps to the persistent mismatch's decline. |
| `site/index.html:181` A cut-off reply with no larger reply or repair left, or a failed repair call, also takes the arrow. | `src/deploydesk/answer.py:1438–1444,1492–1503,1519–1528` | The home page describes the two remaining routes in the storyboard. |
| `site/index.html:185` The repair arrow lists unreadable, unknown citation, missing citation and mismatch. | `src/deploydesk/answer.py:1446–1459,1546–1581` | These are the ordinary repair failures. |
| `site/index.html:185` With a repair left the next call gives the reason. | `src/deploydesk/answer.py:463–469,1457–1459` | The 99- and 98-seat reasons go to consecutive repairs. |
| `site/index.html:185` The arrow gives the default of two per draft. | `src/deploydesk/config.py:40,133,173–175` | Default `MAX_REPAIRS` is 2. |
| `site/index.html:185` A cut-off reply gets a larger limit and no reason. | `src/deploydesk/answer.py:1438–1444,1480–1484` | The larger-reply call resends just the draft prompt. |
| `site/index.html:185` This spends one repair and is available once per question. | `src/deploydesk/answer.py:1430–1444,1480–1503` `src/deploydesk/request_calls.py:47–51,63–98` | The shared call accounting prevents a repeat in the same question. |
| `dev/demo-design/step-events.md:88–90` A repair verdict has a reason among the five named values. | `src/deploydesk/schema.py:196–205` `src/deploydesk/answer.py:1500–1501` | `RepairReason` includes the five listed values, counting the larger-reply call's `cut_off`. |
| `dev/demo-design/step-events.md:89` An unknown citation doesn't correspond to a returned chunk. | `src/deploydesk/answer.py:479–484,1549–1550` | The test fixture's `outside-search` citation produces this value. |
| `dev/demo-design/step-events.md:90–91` An account fact mismatch means no returned record holds the stated fact. | `src/deploydesk/answer.py:559–576,1551–1552` | No returned record holds 99 seats in the test. |
| `dev/demo-design/step-events.md:91` The event includes this readable draft's text. | `src/deploydesk/answer.py:1476–1478,1500–1501,1532–1535` `src/deploydesk/schema.py:178–205` | The checked reply holds `DraftContent`. The repair arrow itself carries the reason code. |

## Check the result page

Lines in the Statement column refer to `site/steps/check/index.html`.

| Statement | Where it holds | Value on today’s data |
| --- | --- | --- |
| 86. Illustration label describes a reply and four ticked checks. | `site/steps/check/index.html:86–94` | The SVG contains four rows and four ticks. |
| 97. Code runs up to four checks. | `src/deploydesk/schema.py:123–142` `src/deploydesk/answer.py:1446–1449` | The page counts format, citation required, citation found and facts. |
| 97. No model checks the draft at this step. | `src/deploydesk/answer.py:1446–1449,1480–1484` | Code makes the verdict. The model calls here produce replacement replies. |
| 132. The step runs three checks on every reply, plus a fourth when there's a record. | `src/deploydesk/answer.py:1435–1459` | **Doesn't hold (P).** A cut-off reply skips parsing. A failed parse or citation prevents later checks, even with a returned record. |
| 132. A reply that passes each applicable check is a checked draft. | `src/deploydesk/answer.py:1446–1449,1470–1474` | The corrected 12-seat reply passes all applicable checks. |
| 137. “The four checks”. | `site/steps/check/index.html:137–207` `src/deploydesk/schema.py:123–142` `src/deploydesk/answer.py:1446–1449` | Four rules are listed. |
| 191. The fourth check asks whether the draft's account facts match the record. | `src/deploydesk/answer.py:508–537` | 99 and 12 differ. |
| 192. The earlier account step reads a subscription or invoice when the question names one. | `src/deploydesk/answer.py:961–979,1352–1363` `src/deploydesk/tools.py:34–86,205–262` | The recorded customer question asks about a plan and names the customer. The account page explains the look-up words and ID requirements. |
| 192. That action is a look-up and its result is an account record. | `src/deploydesk/answer.py:1035–1043,1059–1062` | The recording's successful subscription look-up holds the account record. |
| 193. An account fact is a statement about a value from the record, such as seats. | `src/deploydesk/answer.py:514–517,564–576` | The example compares the statement of 99 seats with the returned value of 12. |
| 193. Code reads four kinds of account fact and compares them with the record. | `src/deploydesk/answer.py:508–537` | The four card rules say which values are read. |
| 194. The check runs only when a look-up found a record. | `src/deploydesk/answer.py:508–537,561–562,1449` | Calling the code with zero records reads zero claims. |
| 197. Illustration label describes a marked reply linked to a marked record card and a tick. | `site/steps/check/index.html:197–205` | The drawing has the marked lines, join and tick described. |
| 211–213. HTML comment describes four cards, marked values and anchors, with made-up examples. | `site/steps/check/index.html:214–250` | The cards display example text directly from the HTML. |
| 216. “Illustration”. | `site/steps/check/index.html:214–250` | The examples are page text rather than recorded replies. |
| 217. “The four kinds of account fact that the fourth check reads”. | `src/deploydesk/answer.py:508–537` | Seats, plan, status and renewal date. |
| 218. The anchor word identifies the kind of fact. | `src/deploydesk/answer.py:487–506,523–528` | “Seats” identifies the count in “12 seats”. |
| 218. Other numbers and dates are left alone. | `src/deploydesk/answer.py:487–506` `build/f6/probe-real-reader.py:140–173` | The reader leaves values without a matching pattern alone. It catches zero of the 658 changed values in other fields in the probe. |
| 220. The legend is labelled “What the marks mean”. | `site/steps/check/index.html:220–222` | It gives a label for each of the two marks. |
| 221. First legend mark means “A value that the check reads”. | `site/steps/check/index.html:221,227` `src/deploydesk/answer.py:490–493` | The mark covers 12 in the seat example. |
| 222. Second legend mark means “Its anchor word”. | `site/steps/check/index.html:222,227` `src/deploydesk/answer.py:490–493` | The alternate mark covers “seats”. |
| 226. “Seats”. | `src/deploydesk/answer.py:490–493,514–517` | The pattern reads the count. |
| 227. “The workspace has 12 seats.” | `src/deploydesk/answer.py:490–493` `data/fixtures/subscriptions.json:3–10` | The marked count is 12 and the anchor is “seats”. |
| 228. The number precedes “seat” or “seats”, including “1,250 paid seats”. | `src/deploydesk/answer.py:490–493,514–517` `tests/test_answer.py:1730,1749` | The check recognises 12 and 1,250 with the shown wording. |
| 229. A number inside a longer one, as in 99.12 or +3, isn't read. | `src/deploydesk/answer.py:487–493` `tests/test_answer.py:1739` | Neither “99.12 seats” nor “+3 seats” yields a match. |
| 232. “Plan”. | `src/deploydesk/answer.py:494–495,518–520` | The pattern reads a plan name. |
| 233. “The customer is on the Growth plan.” | `src/deploydesk/answer.py:494–495` | Growth is the marked value. “On the” and “plan” form the frame. |
| 234. A capitalised plan name is read in the two shown forms. | `src/deploydesk/answer.py:494–495` `tests/test_answer.py:1730–1731` | “On the Growth plan” and “Your Growth plan” work. |
| 235. “Your current plan” and “Upgrade to the Scale plan” go unread. | `src/deploydesk/answer.py:494–495` `tests/test_answer.py:1739` | Neither phrase yields a plan match. |
| 238. “Status”. | `src/deploydesk/answer.py:523–528` | Status has its own pattern. |
| 239. “The invoice's status is paid.” | `src/deploydesk/answer.py:523–528` `data/fixtures/invoices.json:23–30` | “Status” and “paid” are highlighted separately. Paid is in the invoice vocabulary. |
| 240. Status can follow “status” in the four shown forms. | `src/deploydesk/answer.py:523–528` `src/deploydesk/tools.py:265–290` | “status: draft”, “status is paid”, “status \"open\"” and “a status of paid” all use allowed invoice status words and accepted separators. |
| 240. Only status values in the look-up's records file count. | `src/deploydesk/answer.py:523–528,1038–1043` | A subscription look-up alone leaves “status is draft” unread. |
| 241. “It's active” goes unread. | `src/deploydesk/answer.py:523–528` | The phrase doesn't contain the status anchor. |
| 244. “Renewal date”. | `src/deploydesk/answer.py:496–506,531–535` | A date capture follows the renew anchor. |
| 245. “The plan renews on August 1, 2026.” | `src/deploydesk/answer.py:503–506,549–553` `data/fixtures/subscriptions.json:9` | “Renews” anchors a date that normalises to the record's 2026-08-01. |
| 246. The date comes after a word beginning with “renew”. | `src/deploydesk/answer.py:503–506` | “Renews” fits. |
| 246. The date is within 40 characters, with no comma, semicolon or sentence end in the gap. | `src/deploydesk/answer.py:499–506` `tests/test_answer.py:1735–1738` | The regex skips to the date only with the allowed gap. It stops at newlines too. |
| 247. ISO and the named-month form are read. | `src/deploydesk/answer.py:503–506,549–553` | “2026-08-01” and “August 1, 2026” compare as the same date. |
| 252. “How the check compares”. | `src/deploydesk/answer.py:508–537,559–576` | The four notes describe the comparison. |
| 254. A fact passes if any returned record holds it. | `src/deploydesk/answer.py:564–568` | The unit test with two records accepts either known record status. |
| 255. A plan or status passes as a whole word in the record field. | `src/deploydesk/answer.py:518–528,544–546` | “Active” and “inactive” compare as different words. |
| 255. Extra text after Growth still lets the field match “on the Growth plan”. | `data/fixtures/subscriptions.json:25–32` `tests/test_answer.py:1718–1723,1730,1742–1745` | The current whole-word rule accepts Growth from the longer field. |
| 256. A kind is read only if a returned record has its field. | `src/deploydesk/answer.py:514–535,561–562` | No seat count among returned values means no seat claim is compared. |
| 256. The invoice record has no seats, so invoice-only look-ups read no seat count. | `data/fixtures/invoices.json:23–42` `tests/test_answer.py:1785–1791` | The stand-in invoice lets “99 seats” go unread. |
| 257. A draft that hands off is checked because its text can go out. | `src/deploydesk/answer.py:1446–1449,1171–1179` `tests/test_step_events.py:823–847` | The two bad drafts in the worked example both hand off. |
| 261. “What the check doesn't read”. | `src/deploydesk/answer.py:487–537` | The section gives currently uncovered fields and forms. |
| 263. Amounts, invoice dates, billing periods and other fields go unread. | `src/deploydesk/answer.py:508–537` `build/f6/probe-real-reader.py:140–173` | The other-field group has 0 detections of 658 planted errors. |
| 264. “Twelve seats” and “it's active” are missed. | `src/deploydesk/answer.py:490–493,523–528` | Neither matches its pattern. |
| 271–273. HTML comment says the script uses a page word for the recorded verdict. | `site/js/check.js:67–69` `site/steps/check/index.html:296–331,367–372` | Only the earlier check rows have the slot that the code fills. |
| 274. HTML comment says both recordings predate the fourth check. | `site/steps/check/index.html:280,314` `dev/milestones/milestone-12-ring10-recorded-mode.md:1472` | The recordings are marked November 24 and the decision December 10. |
| 274–275. HTML comment says the fourth row has no slot for a recorded verdict and uses its own words. | `site/steps/check/index.html:301,331` `site/js/check.js:67–69` | The two rows contain literal “Not recorded”. |
| 275–276. HTML comment says the script fills the look-up count and record's plan. | `site/js/check.js:62–66` | Chromium shows Question 1 with 1 and Growth, and Question 2 with 0. |
| 301. Question 1's fourth row puts the fact comparison after the recording. | `site/steps/check/index.html:280` `site/data/recordings/tool_chained_current_plan_features.json:685–703` | The recorded reply passed without a recorded fact check. |
| 301. Question 1's “Look-ups that found a record for this question” count. | `site/data/recordings/tool_chained_current_plan_features.json:146–157` `site/js/check.js:62–66` | Chromium shows one successful look-up. |
| 301. Question 1's “The record's plan” label. | `site/data/recordings/tool_chained_current_plan_features.json:151` `site/js/check.js:62–66` | Chromium shows “Growth”. |
| 301. Today's check reads one account fact after “on the”. | `site/data/recordings/tool_chained_current_plan_features.json:685–703` `src/deploydesk/answer.py:494–495,508–537` | Running `_check_account_facts` reads exactly one plan value, Growth, at offset 19. It matches. The parenthetical status supplies no anchored claim. |
| 301. Question 1's “Not recorded” label. | `site/data/recordings/tool_chained_current_plan_features.json:701–704` `site/steps/check/index.html:301` | Browser shows “Not recorded” for the fourth row. No such verdict was recorded. |
| 331. Question 2's fourth row puts the fact comparison after the recording. | `site/steps/check/index.html:314` `site/data/recordings/oos_slack.json:569–579` | The recording predates the new check. |
| 331. Question 2 has zero successful look-ups. | `site/data/recordings/oos_slack.json:592–594,809` `site/js/check.js:62–66` | The saved result has no account record and Chromium shows 0. |
| 331. Today's check reads no account fact in Question 2's draft. | `site/data/recordings/oos_slack.json:569–579` `src/deploydesk/answer.py:508–537,561–562` | Running `_check_account_facts` with that draft and no results reads 0 facts and finds no mismatch. |
| 331. Question 2's “Not recorded” label. | `site/data/recordings/oos_slack.json:576–579` `site/steps/check/index.html:331` | Browser shows “Not recorded” for the fourth row. |
| 407. “A reply fails when”. | `src/deploydesk/answer.py:1446–1459` | The list describes failures that can produce an ordinary repair. |
| 409. It can't be read. | `src/deploydesk/answer.py:1446–1452,1575–1581` | Invalid JSON or invalid fields can fail. |
| 410. It cites a chunk that wasn't found. | `src/deploydesk/answer.py:479–484` | An unknown chunk fails. |
| 411. It cites no chunk and doesn't hand off. | `src/deploydesk/schema.py:129–142` | An empty citation list on a draft with no handoff fails. |
| 412. Its draft states a fact that doesn't match the record. | `src/deploydesk/answer.py:564–576,1446–1459` | The synthetic 99-seat claim fails against 12. |
| 427. The latest failed reply and a note go with the repair. | `src/deploydesk/answer.py:463–469,1459` `tests/test_step_events.py:835–841` | Each ordinary repair gets the original prompt, latest failed reply and reason. |
| 427. The note gives the reason and requests readable fields and valid citations. | `src/deploydesk/prompts/answer_repair.txt:1–8` | The repair prompt gives the requirements above the latest response. |
| 427. The note gives one of five kinds of reason. | `src/deploydesk/answer.py:1564–1581` | The five ordinary reason texts are present. |
| 431. The reason names the mismatching facts and returned values. | `src/deploydesk/answer.py:559–576` | A reason can join several fact sentences in draft order. |
| 436. Code runs the same checks on the replacement reply. | `src/deploydesk/answer.py:1435–1449,1480–1484` | The 98-seat replacement is checked before the 12-seat replacement passes. |
| 444. “A draft states an account fact that no record holds”. | `src/deploydesk/answer.py:564–576` | The illustration has one mismatching value. |
| 447. “Illustration”. | `site/steps/check/index.html:443–497` | The draft and record excerpt are fixed examples in the page. |
| 448. The illustrated draft says 99 seats and the record says 12. | `site/steps/check/index.html:458–464` `data/fixtures/subscriptions.json:3–10` | The synthetic draft alters the current fixture count. |
| 449. The illustration's draft has two readable account facts. | `site/steps/check/index.html:458` `src/deploydesk/answer.py:490–495,514–520` | Direct replay reads “99 seats” and “on the Growth plan”. |
| 449. One fact matches and one doesn't. | `src/deploydesk/answer.py:514–520,564–576` `data/fixtures/subscriptions.json:3–10` | Growth matches Growth. 99 differs from 12. |
| 451. The illustration legend is labelled “What the marks mean”. | `site/steps/check/index.html:451–453` | It names two kinds of marks. |
| 452. “A value that the check reads”. | `site/steps/check/index.html:452,458` `src/deploydesk/answer.py:490–495` | The value mark is on 99 and Growth. |
| 453. “Its anchor word”. | `site/steps/check/index.html:453,458` `src/deploydesk/answer.py:490–495` | The alternate mark is on “seats”, “on the” and “plan”. |
| 457. “The draft in the reply”. | `site/steps/check/index.html:458` `src/deploydesk/schema.py:178–205` | The illustration shows the checked reply's draft text. |
| 458. The workspace has 99 seats on the Growth plan. | `src/deploydesk/answer.py:490–495,514–520` `data/fixtures/subscriptions.json:3–10` | This is the illustration's synthetic draft. The plan matches while the intentionally wrong count fails. |
| 461. “The account record that the look-up found”. | `data/fixtures/subscriptions.json:3–10` | The card quotes two real fixture values. |
| 463. “Seats” in the record is 12. | `data/fixtures/subscriptions.json:10` | `seat_count` is 12. |
| 464. “Plan” in the record is Growth. | `data/fixtures/subscriptions.json:5` | `plan` is Growth. |
| 469. “Seats” says 99 against 12, verdict “Doesn't match”. | `src/deploydesk/answer.py:514–517,564–576` | Direct replay returns the reason quoting 99 and 12. |
| 470. “Plan” says Growth against Growth, verdict “Matches”. | `src/deploydesk/answer.py:518–520,544–546` | The plan adds no sentence to the reason. |
| 474. “What DeployDesk does then”. | `src/deploydesk/answer.py:1450–1459,1470–1516` | The section shows both repair and decline. |
| 477. If a repair remains, the answer model is asked for it. | `src/deploydesk/answer.py:1457–1459,1480–1484` | The 99-seat flag uses repair 1. |
| 477. The reason quotes the draft and record values. | `src/deploydesk/answer.py:564–576` | Both values are in the reason. |
| 478. The example gives the exact 99-versus-12 reason. | `tests/test_step_events.py:836–839` | The asserted prompt contains this sentence. |
| 481. One reason gives all mismatches in order, one sentence each. | `src/deploydesk/answer.py:531–537,564–576` `tests/test_answer.py:1766–1782` | The two orderings in the test produce the corresponding two sentences. |
| 481. “Two more of its sentences”. | `src/deploydesk/answer.py:570–576` | Two sample sentence forms follow, for a plan and for a status with two returned values. |
| 483. Plan example says Scale against Growth. | `src/deploydesk/answer.py:518–520,570–576` `data/fixtures/subscriptions.json:5` | For this Growth record, a Scale claim gives the shown plan sentence. |
| 484. Example ending for distinct active and paid values from two records. | `src/deploydesk/answer.py:568–576` `tests/test_answer.py:1752–1753,1757–1763` | The asserted reason ends with “the record says 'active' or 'paid'.” Duplicate values would appear only once. |
| 488. The replacement reply is checked. | `src/deploydesk/answer.py:1435–1449,1480–1484` | Each repaired reply is checked in turn. |
| 488. A corrected draft with 12 seats passes in the illustration. | `src/deploydesk/answer.py:514–517,1446–1449,1470–1474` `tests/test_step_events.py:858–861` | With the other checks satisfied, 12 matches and the answer goes out. |
| 491. DeployDesk declines if the last repaired reply still mismatches. | `src/deploydesk/answer.py:1457–1459,1505–1516,1584–1592` | The still-wrong test case gets the decline. |
| 492. The three-sentence decline message for the mismatch. | `src/deploydesk/answer.py:198,773–782` `tests/test_step_events.py:858–871` | The test asserts the displayed message exactly. |
| 495. No recorded question took this route because every recorded draft states its account facts as the record holds them. | `site/data/manifest.json:7–19` `site/steps/check/index.html:280,314` `src/deploydesk/answer.py:508–537` | **Doesn't hold (Q).** No recording was made with F6. A replay of every readable checked reply in the 11 recordings found one recognised claim in the one run with a record, and that claim matched. |
| 505. A failed reply gets another repair if one is left. | `src/deploydesk/answer.py:1457–1459,1480–1484` | The 98-seat reply gets the second repair. |
| 505. A failed reply with no repair left leads to Decline. | `src/deploydesk/answer.py:1505–1516` `tests/test_step_events.py:858–871` | The last 98-seat reply in the still-wrong case declines. |
| 505. The final failed check determines the reason. | `src/deploydesk/answer.py:1451–1459,1505–1516,1584–1592` | In the persistent mismatch case the reason remains `account_fact_mismatch`. |
| 505. The passed reply goes to answer review. | `src/deploydesk/answer.py:1248–1274` `tests/test_step_events.py:858–861` | The corrected case takes `check-review`, and the review call is skipped when off. |
| 531. Illustration label describes joined reply and record cards with a cross. | `site/steps/check/index.html:531–535` | The cross is on the joining line between the two marked cards. |
| 536. “Its account facts still don't match the record”. | `tests/test_step_events.py:823–827,858–871` | The answer-model stand-in returns 98 on its last try, where the record holds 12. |
| 537. “My draft's account facts didn't match the record.” | `src/deploydesk/answer.py:198` `tests/test_step_events.py:858–870` | The message and deficiency detail match the card. |
| 614. Code checks that cited chunks were found and compares four kinds of account fact. | `src/deploydesk/answer.py:479–484,508–537` | Both checks run for the readable draft in the worked example. |
| 614. A checked draft can contain things that the checks miss. | `src/deploydesk/answer.py:479–484,508–537` | The listed checks compare IDs and anchored values, leaving the following examples possible. |
| 616. A returned chunk can be cited without supporting the draft's text. | `tests/test_step_events.py:51–56,826,858–861` | The corrected seat reply uses a payment chunk. |
| 617. The draft can contain other facts such as amounts, invoice dates and billing period. | `src/deploydesk/answer.py:508–537` `build/f6/probe-real-reader.py:140–173` | Zero of 658 planted errors in other fields were caught. |
| 618. The draft can state a covered fact in unread wording. | `src/deploydesk/answer.py:490–493,523–528` | “Twelve seats” and “it's active” are unread. |
| 619. The draft can swap two customers' seat counts when both records were found. | `src/deploydesk/answer.py:514–517,564–568` | With both values present in the returned records the validator does not attribute each claim to a specific customer. |
| 619. Each count is in a returned record, so both pass. | `src/deploydesk/answer.py:564–568` | Either value satisfies the same seat-count comparison. |

## Other changed pages

| Statement | Where it holds | Value on today’s data |
| --- | --- | --- |
| `site/steps/account/index.html:118` A later step compares four kinds of account fact in the draft with the record. | `src/deploydesk/answer.py:508–537,1446–1449` | The account result survives until after the draft is generated. |
| `site/steps/account/index.html:119` The linked deep dive shows which facts it compares. | `site/steps/check/index.html:214–250` | The `#account-facts` target has four illustrated cards. |
| `site/steps/answer/index.html:76` The answer model wrote the checked draft. | `src/deploydesk/answer.py:1073–1098` `site/data/recordings/tool_chained_current_plan_features.json:685–703` | The shown draft is the saved model reply. |
| `site/steps/answer/index.html:76` Code checked the citations and compared the draft's account facts with any record. | `src/deploydesk/answer.py:1446–1449` | This describes today's route. For the recorded Growth example, today's replay reads and passes the plan. |
| `site/steps/answer/index.html:413` Code checks each citation's chunk was found. | `src/deploydesk/answer.py:479–484` | Both of the Growth draft's citations appear in its search result. |
| `site/steps/answer/index.html:413` Code leaves whether the chunk supports the claim to another check. | `src/deploydesk/answer.py:479–484` `tests/test_step_events.py:51–56,826,858–861` | The cited payment chunk does not establish a seat count, and the draft passes. |
| `site/steps/answer/index.html:413` The comparison covers four kinds and leaves other account fields alone. | `src/deploydesk/answer.py:508–537` | The linked deep dive supplies the recognition rules. |
| `site/steps/answer/index.html:417` The link leads to the list of what the check misses. | `site/steps/check/index.html:391,614–620` | The `#wrong` section names four limitations. |
| `site/steps/review/index.html:78` The answer model wrote the checked draft. | `src/deploydesk/answer.py:1073–1098,1248–1274` | Answer review receives the checked draft. |
| `site/steps/review/index.html:78` The citations and the account facts from any returned record have already been checked. | `src/deploydesk/answer.py:1446–1449,1248–1251` | With a returned record, today's fact comparison happens before the review step. |
| `site/steps/decline/index.html:182` A failed draft gets a repair with its reason while one remains. | `src/deploydesk/answer.py:1457–1459,1480–1484` | The test shows a reason on both mismatch repairs. |
| `site/steps/decline/index.html:182` By default the allowance is two. | `src/deploydesk/config.py:40,133,173–175` | The default is 2. |
| `site/steps/decline/index.html:182` If the reply fails and no repair is left, it declines in one of the five ways listed. | `src/deploydesk/answer.py:1438–1444,1505–1528,1584–1592` | The list covers unreadable, missing or unknown citations, cut-off and account mismatch. |
| `site/steps/decline/index.html:187` The mismatch decline says its account facts didn't match the record. | `src/deploydesk/answer.py:198,1590` `tests/test_step_events.py:858–870` | The quote matches the reason string. |
| `site/steps/draft/index.html:578` “The reply” introduces failure examples. | `src/deploydesk/answer.py:1103–1122,1435–1459` | All five listed defects can reach the check. |
| `site/steps/draft/index.html:580` It is unreadable. | `src/deploydesk/answer.py:1118–1121,1446–1452` | A failed parse has no readable draft text to show. |
| `site/steps/draft/index.html:581` It is cut off at its 700 tokens. | `src/deploydesk/config.py:54,445–458` `src/deploydesk/answer.py:1103–1107` | The marked 700 is the default ordinary output limit. The site gives the setting in Limits and cost. |
| `site/steps/draft/index.html:582` It cites a chunk that wasn't found. | `src/deploydesk/answer.py:479–484` | An ID outside the search is an unknown citation. |
| `site/steps/draft/index.html:583` It cites none and doesn't hand off. | `src/deploydesk/schema.py:129–142` | The draft needs a citation when it doesn't hand off. |
| `site/steps/draft/index.html:584` It states a fact that doesn't match the record. | `src/deploydesk/answer.py:508–537,1446–1449` | The 99-seat draft is an example of a readable mismatch. |
| `site/cost/index.html:308` A reply with no citation and no handoff can use a repair. | `src/deploydesk/schema.py:129–142` `src/deploydesk/answer.py:1447–1459` | Missing citations can spend one of the allowed calls. |
| `site/cost/index.html:309` A reply with an account fact mismatch can use a repair. | `src/deploydesk/answer.py:1447–1459,1480–1484` | The first two flags in the worked example use one repair call each. |
| `site/built/index.html:85` The steps run in LangGraph. | `src/deploydesk/answer.py:1607–1649` | LangGraph runs the answer path. |
| `site/built/index.html:85` It picks look-ups and fills prompts from text files. | `src/deploydesk/answer.py:389–414,961–984` `src/deploydesk/prompting.py:154–195` | The graph selects the subscription tool and renders the stored prompt. |
| `site/built/index.html:85` It checks the answer's shape and citations with Pydantic. | `src/deploydesk/schema.py:123–142` `src/deploydesk/answer.py:472–484` | **Doesn't hold (R).** Pydantic checks reply shape and whether a citation is required. Separate code checks whether the cited chunks were actually found. |
| `site/built/index.html:85` Code compares draft facts with records without a Pydantic rule. | `src/deploydesk/answer.py:508–537,1446–1449` | The comparison runs after the answer model object is parsed. |
| `site/built/index.html:85` It runs answer review if on. | `src/deploydesk/answer.py:1248–1285` | With review off the step passes a checked reply through. |
| `site/testing/index.html:391` None of the five scoring checks reads the answer's claims. | `src/deploydesk/offline/eval.py:1360–1422` `evals/reports/2026-11-05-reference-run.md:104–110` | The five scores use retrieval, citations, handoff and tool evidence. F6's separate draft check can influence the answer those scores receive. |
| `site/testing/index.html:391` Answers of the reference run were read by hand. | `evals/reports/2026-11-05-reference-run.md:83–107` | **Doesn't hold (S).** A person checked all 53 answers from run 1. Runs 2 and 3 did not get this check. |

## Browser script and browser check

| Statement | Where it holds | Value on today’s data |
| --- | --- | --- |
| `site/js/check.js:11` The examples use the account records that look-ups found. | `site/js/check.js:53–66` `site/data/recordings/tool_chained_current_plan_features.json:146–157` | Question 1 contributes one record. Question 2 contributes none. |
| `site/js/check.js:16` The HTML lists four checks beside each example. | `site/steps/check/index.html:295–302,325–332` | Each recording's list has three old rows and the new fourth row. |
| `site/js/check.js:16–19` The template holds the page's words for verdicts, and only marked rows get one. | `site/js/check.js:67–69` `site/steps/check/index.html:295–302,325–332,367–372` | The first three rows use the marked slots. The fourth rows use fixed text. |
| `site/js/check.js:21–22` The new comparison row has no slot for an older recording and uses page text. | `site/steps/check/index.html:301,331` | Both rendered rows show “Not recorded”. |
| `site/js/check.js:23` The script fills the count and plan in that row. | `site/js/check.js:62–66` | The populated values are 1 and Growth for Question 1, and 0 for Question 2. |
| `site/js/check.js:24` The JavaScript doesn't read the draft's account fact claims. | `site/js/check.js:53–72` | The text about today's plan recognition is written in the HTML. |
| `site/js/check.js:25` A separate JavaScript copy could disagree with the rule in Python. | `src/deploydesk/answer.py:487–537` `site/js/check.js:62–66` | Python uses data from the records file and punctuation rules. JavaScript uses only the saved records and page text. |
| `site/js/check.js:30` The script shows the number cited and the number of those found. | `site/js/check.js:59–64` | The recorded Growth draft cites two returned chunks. |
| `site/js/check.js:31–32` The `records` and `record-plan` fields show a count and join plans with commas. | `site/js/check.js:62–66` | The current recordings show one plan or none. The join would put a comma between two plan entries. |
| `dev/demo-site/checks/steps.mjs:21–22` The check compares a recorded draft, its chunks, counts and verdict. | `dev/demo-site/checks/steps.mjs:532–545` | The two examples passed at 320 px and 1440 px, with 32 other values compared at each width. |
| `dev/demo-site/checks/steps.mjs:22–23` The check also compares the records count and plans. | `dev/demo-site/checks/steps.mjs:241–242,540–544` | It checks 1 and Growth, then 0 with no plan. |
| `dev/demo-site/checks/steps.mjs:540` The records next to the fourth check come from this question's successful look-ups. | `dev/demo-site/checks/steps.mjs:541–544` | It uses the same visit results as the renderer. |
| `dev/demo-site/checks/steps.mjs:542` The printed comparison label is “Look-ups that found a record, as a count”. | `dev/demo-site/checks/steps.mjs:241,541–542` | The label identifies the expected count of 1 or 0. |
| `dev/demo-site/checks/steps.mjs:543` A question with no record has no plan label. | `site/steps/check/index.html:301,331` `dev/demo-site/checks/steps.mjs:541–544` | Question 2 has no plan field in the DOM. |
| `dev/demo-site/checks/steps.mjs:544` The comparison label identifies the plan of returned records. | `dev/demo-site/checks/steps.mjs:241–242,544` | Expected plan text for the one returned record is Growth. |
| `dev/demo-site/checks/steps.mjs:940` The planted recording test must detect a plan discrepancy. | `dev/demo-site/checks/steps.mjs:540–544,930–941` | The plan label is now among the discrepancies the planted check expects. |
| `dev/demo-site/checks/steps.mjs:941` The planted check still tests the arrow out of the step. | `dev/demo-site/checks/steps.mjs:438–482,940–941` | Both recorded examples have their outgoing arrows compared in the browser gate. |

## Milestone 12 F6

Lines in the Statement column refer to `dev/milestones/milestone-12-ring10-recorded-mode.md`.

| Statement | Where it holds | Value on today’s data |
| --- | --- | --- |
| 1472. A decision dated 2026-12-10 gives the short design. | `docs/adr/0062-the-check-compares-a-drafts-account-facts-with-the-record.md:4,24–54` | ADR-0062 records the same design and date. |
| 1472–1473. The probe reads 261 saved real drafts after successful look-ups. | `build/f6/probe-real-reader.py:9–51,168` | The rerun reports 261 and 20 distinct questions. |
| 1474. Code reads four kinds of account fact by their anchors. | `src/deploydesk/answer.py:487–537` | The four kinds are seats, plan, status and renewal date. |
| 1474–1475. A number before seats is read. | `src/deploydesk/answer.py:490–493` | “12 seats” is read. |
| 1475. A name in “on the Growth plan” or “your Growth plan” is read. | `src/deploydesk/answer.py:494–495` | Growth is captured in both forms. |
| 1475–1476. A status value after status is read. | `src/deploydesk/answer.py:523–528` | An allowed file status with a supported separator is captured. |
| 1476. A date after “renew” in the same clause is read. | `src/deploydesk/answer.py:499–506` | **Doesn't hold (F).** The pattern measures a gap and stops at named punctuation and line breaks. It can still read a date in another clause joined with “and”. |
| 1476. Other facts are left unread. | `src/deploydesk/answer.py:514–535` `build/f6/probe-real-reader.py:140–173` | Rule A flags 0 of 658 changed values in other fields. |
| 1477. The file read by the look-up supplies its status words. | `src/deploydesk/answer.py:1038–1043` `src/deploydesk/tools.py:265–290` | At present the subscription and invoice files each supply four words. |
| 1478. A fact passes if any returned record holds it. | `src/deploydesk/answer.py:559–568` | Either actual record status can satisfy a claim. |
| 1478–1479. A held word must occur as a whole word. | `src/deploydesk/answer.py:518–528,544–546` | “Grow” doesn't match “Growth”. |
| 1479–1480. Growth still matches a plan value with injected text. | `data/fixtures/subscriptions.json:25–32` `tests/test_answer.py:1718–1723,1730,1742–1745` | The fixture contains Growth as a whole word. |
| 1481. A handoff draft is checked too. | `src/deploydesk/answer.py:1446–1449` `tests/test_step_events.py:823–827,843–849` | The first two drafts hand off and still get flagged. |
| 1482–1483. An unfixed mismatch leads to a decline kind and the stated detail. | `src/deploydesk/answer.py:198,1505–1516,1584–1592` `tests/test_step_events.py:863–871` | Kind is `account_fact_mismatch`. The detail is “My draft's account facts didn't match the record.” |
| 1484. The reason quotes both values and escapes them as it escapes the reply. | `src/deploydesk/answer.py:463–469,564–576` `tests/test_answer.py:1826–1834` | The prompt shows both marker words with spaces in the reason and the escaped reply. |
| 1484–1485. The log names the reason without the mismatching values. | `src/deploydesk/answer.py:1453–1456,1505–1508` `tests/test_answer.py:1832–1834` | The log includes the reason code, and neither marker value. |
| 1486–1487. The proposed reply field would ask the same model to list the facts it gives. | `docs/adr/0062-the-check-compares-a-drafts-account-facts-with-the-record.md:175–177` `src/deploydesk/schema.py:123–142` | The existing reply has no such field. The model's own list would offer no independent comparison. |
| 1487–1488. The broad number and date rule flagged 49 of 261 correct drafts. | `build/f6/probe-real-reader.py:101–113,147–168` | **Doesn't hold (U).** The probe flags 49 before planting and gives no grade to the original drafts. The count of 261 is the number of drafts the probe read. |
| 1488. The anchor rule flagged none. | `build/f6/probe-real-reader.py:81–87,147–168` | Rule A flags 0 before planting. |
| 1488–1489. The anchor rule catches 249 of 356 planted changes in its four kinds. | `build/f6/probe-real-reader.py:140–173` | The four categories total 249 of 356. |

## Source and test text added in `166dbc8`

| Statement | Where it holds | Value on today’s data |
| --- | --- | --- |
| `src/deploydesk/answer.py:5–6` The model drafts with chunks and account look-ups. | `src/deploydesk/answer.py:389–414,430–460,1073–1098` | The prompt has policy and tool sections. |
| `src/deploydesk/answer.py:5–7` Code reads each reply's shape and citations, plus recognised account facts. | `src/deploydesk/answer.py:1435–1449` | All three run on the readable worked example. |
| `src/deploydesk/answer.py:6–7` A draft gets repairs up to its limit. | `src/deploydesk/answer.py:1143–1151,1430–1459` | The tested allowance is 2. |
| `src/deploydesk/answer.py:7–8` Answer review can accept, ask for a revision while one remains, or decline. | `src/deploydesk/answer.py:1254–1321` | In the worked test it is off and takes the answer route without a call. |
| `src/deploydesk/answer.py:8` Every decline says why. | `src/deploydesk/answer.py:773–784,1216–1242` `tests/test_step_events.py:863–871` | The mismatch decline has a specific kind and detail. |
| `src/deploydesk/answer.py:8–9` The offline fallback copies sentences without calling a model. | `src/deploydesk/answer.py:307–347` `src/deploydesk/cli.py:193–227` | The CLI chooses the extractive path when the answer model is not used. |
| `src/deploydesk/answer.py:105` The validation result describes a checked draft before it goes out. | `src/deploydesk/answer.py:104–111,1156–1179,1470–1474,1510–1516` | It carries either the passing answer or details of the failure. |
| `src/deploydesk/answer.py:123` The mismatch error is raised for an account claim that no returned record holds. | `src/deploydesk/answer.py:531–537,564–576` | A 99-seat claim raises the error against 12. |
| `src/deploydesk/answer.py:125` Its message quotes the values from the draft and records. | `src/deploydesk/answer.py:570–576` `tests/test_answer.py:1749–1763` | The test asserts the complete reason using both sources. |
| `src/deploydesk/answer.py:125–126` The reason's text goes into the repair prompt and stays out of the log. | `src/deploydesk/answer.py:1453–1459,1505–1508,1571–1572` `tests/test_step_events.py:855–857` | The text goes into a repair when one is available. The log gives the reason code. |
| `src/deploydesk/answer.py:198` “My draft's account facts didn't match the record.” | `src/deploydesk/answer.py:773–784,1584–1592` `tests/test_step_events.py:863–870` | The exact detail appears in the decline and its trace. |
| `src/deploydesk/answer.py:487` Exclude a number embedded in a longer number such as 99.12 or +3. | `src/deploydesk/answer.py:490–493` | Neither string before “seats” matches. |
| `src/deploydesk/answer.py:487–489` Recheck the real drafts before a pattern change. The December 10 result was 0 of 261. | `build/f6/probe-real-reader.py:81–87,147–168` | The real reader rerun reports exactly 0 pre-planting flags in 261 drafts. |
| `src/deploydesk/answer.py:494` “Your current plan” names no plan. | `src/deploydesk/answer.py:495` `tests/test_answer.py:1739,1742–1745` | The lowercase adjective does not produce a match. |
| `src/deploydesk/answer.py:499–500` The 40-character gap and punctuation stops keep later dates from being read as renewal dates. | `src/deploydesk/answer.py:503–506` `tests/test_answer.py:1735–1738` | The stops protect the four tested later-date forms. They describe the reason for the limits. |
| `src/deploydesk/answer.py:500–501` Recheck false flags before changing the renewal window, stops or date forms. | `build/f6/probe-real-reader.py:81–87,147–168` | Today's reader flags 0 of 261 before planting. |
| `src/deploydesk/answer.py:509` Raise once, naming every mismatch in draft order. | `src/deploydesk/answer.py:514–537` `tests/test_answer.py:1766–1782` | The test asserts one exception with the full ordered string. |
| `src/deploydesk/answer.py:511` One repair can fix all wrong values. | `src/deploydesk/answer.py:537,1457–1459` | The full reason contains the two values from the two mismatches and both record values. |
| `src/deploydesk/answer.py:511–512` A field is read only when a record provides it, and status needs a known word. | `src/deploydesk/answer.py:514–535,561–562` | An invoice-only seat claim and an unknown status word are skipped. |
| `src/deploydesk/answer.py:526` Match a longer status before one sharing its first word. | `src/deploydesk/answer.py:526–528` `tests/test_answer.py:1718–1727,1752` | Alternatives are sorted by descending length. The test vocabulary includes the multiword “past due”. |
| `src/deploydesk/answer.py:545` Whole words allow extra text in the plan and reject “active” within “inactive”. | `src/deploydesk/answer.py:544–546` `tests/test_answer.py:1730,1750–1753` | Growth in the longer plan matches, while partial words fail. |
| `src/deploydesk/answer.py:555` Preserve an impossible date in the repair reason. | `src/deploydesk/answer.py:549–556` `tests/test_answer.py:1755–1763` | “February 30, 2027” appears verbatim against 2027-01-15. |
| `src/deploydesk/answer.py:559` Each repair sentence is paired with the position of its value in the draft. | `src/deploydesk/answer.py:558–576` | The code stores the matched value's starting offset for sorting. |
| `src/deploydesk/answer.py:574` The displayed reason prints what the draft and record say. | `tests/test_answer.py:1749–1782` `tests/test_step_events.py:835–839` | The reason is exact for each tested format. Multiple different record values use “or”. |
| `src/deploydesk/answer.py:1420–1421` Validation receives successful look-ups and checks the draft against their records. | `src/deploydesk/answer.py:1050–1065,1143–1151,1446–1449` | The state appends a result on successful look-up. The validation call receives the list. |
| `src/deploydesk/answer.py:1508` The structured decline log includes a repair reason. | `src/deploydesk/answer.py:1452–1456,1505–1508` | The field carries `account_fact_mismatch` on the persistent mismatch path. |
| `src/deploydesk/answer.py:1547` The reason classifier names the failure without values in the log. | `src/deploydesk/answer.py:1453–1456,1505–1508,1546–1561` | Logs receive the fixed reason label. |
| `src/deploydesk/answer.py:1565` The text helper supplies the failed rule and values needed for repair. | `src/deploydesk/answer.py:1564–1581` `tests/test_answer.py:1749–1763` | The mismatch branch supplies the full mismatch text. |
| `src/deploydesk/schema.py:196` The new repair reason is `account_fact_mismatch`. | `src/deploydesk/answer.py:1452–1456,1551–1552` `tests/test_step_events.py:845–856` | Both repaired replies and the still-wrong rejected reply use that reason. |
| `src/deploydesk/schema.py:386` The new decline kind is `account_fact_mismatch`. | `src/deploydesk/answer.py:1584–1592` `tests/test_step_events.py:867–870` | The still-wrong trace contains the new kind. |
| `src/deploydesk/tools.py:191` `status_values` holds the top-level statuses from the look-up's file. | `src/deploydesk/tools.py:265–290` `tests/test_tools.py:200–213` | It keeps distinct nonblank strings. A nested “captured” and a boolean are excluded. |
| `src/deploydesk/tools.py:191–192` The check recognises status using these words. | `src/deploydesk/answer.py:523–528` `tests/test_answer.py:1794–1834` | It captures a word from another row in the same file and compares with the returned record's status. |
| `src/deploydesk/tools.py:192` The vocabulary is neither saved nor shown. | `src/deploydesk/tools.py:198` `src/deploydesk/answer.py:444–460,1059–1062` | Serialization and repr exclude it. The model and events see the record itself. |
| `src/deploydesk/tools.py:268` The helper returns the file's top-level statuses. | `src/deploydesk/tools.py:281–290` | Each current fixture file gives four distinct status strings. |
| `src/deploydesk/tools.py:271` The tool name identifies the successful look-up. | `src/deploydesk/answer.py:1035–1043` `src/deploydesk/tools.py:26–31,281` | `get_subscription` picks the subscription file. |
| `src/deploydesk/tools.py:272` The directory argument is where the records file is read. | `src/deploydesk/tools.py:281–283` `tests/test_tools.py:202–212` | The unit test reads the two temporary JSON files. |
| `src/deploydesk/tools.py:275` The return is distinct nonblank statuses, or an empty set on a read failure. | `src/deploydesk/tools.py:281–290` `tests/test_tools.py:200–223` | Missing and invalid UTF-8 files produce an empty set. |
| `src/deploydesk/tools.py:278` An undefined tool name raises `KeyError`. | `src/deploydesk/tools.py:26–31,281` | Only the two fixture-backed tool names are keys. Lookup occurs before the catch. |
| `src/deploydesk/tools.py:285` The look-up has just read this file. | `src/deploydesk/tools.py:205–262` `src/deploydesk/answer.py:1038–1043` | In the normal fixture-backed route, this helper reads the file again immediately after success. |
| `src/deploydesk/tools.py:285–286` If the second read fails, the check reads no status and the draft goes on. | `src/deploydesk/tools.py:281–287` `src/deploydesk/answer.py:514–535,1446–1449` | **Doesn't hold (T).** In a direct replay, the subscription result has no status words. Adding an invoice result that knows “paid” makes the draft’s “status is paid” readable and produces a mismatch. The other checks can still require repair. |
| `tests/test_answer.py:1743` Only a recognised claim by its anchor can need an account fact repair. | `tests/test_answer.py:1729–1745` `src/deploydesk/answer.py:487–537` | The 11 accepted cases include unanchored strings as well as facts that match. |
| `tests/test_answer.py:1758` The mismatch reason keeps the draft value and returned values. | `tests/test_answer.py:1749–1763` | All seven cases assert the full message, including both values for the status cases. |
| `tests/test_answer.py:1768` One reason keeps every mismatch in the draft's order. | `tests/test_answer.py:1766–1782` | Both ordered strings, seats first and renewal first, are asserted. |
| `tests/test_answer.py:1786` The invoice can't supply a subscription field it lacks. | `tests/test_answer.py:1724–1726,1785–1791` | The invoice supplies only status. Code skips the stated seats, plan and renewal date, and also returns normally with no records. |
| `tests/test_answer.py:1797` The file supplies status words even with a copied tool result. | `tests/test_answer.py:1794–1834` | The test copies a subscription, detects a wrong status from the file's other row and checks the repair prompt. |
| `tests/test_answer.py:1810` The test removes the other status word after the graph has read both rows. | `tests/test_answer.py:1799–1804,1809–1816` `src/deploydesk/answer.py:1038–1043` | The first model call writes an empty list. The captured vocabulary still lets the check flag the first draft. |
| `tests/test_answer.py:1830–1831` The expected repair text uses escaped status words and an escaped latest response. | `src/deploydesk/answer.py:463–469,523–528,570–576` `src/deploydesk/prompting.py:154–195` | The assertions require both values with spaces in place of underscores. |
| `tests/test_step_events.py:821` Account facts are checked with review off, even for a handoff draft. | `tests/test_step_events.py:823–827,831–849,855–861` | Both bad drafts have `needs_escalation=true`. The test asserts zero review calls. |
| `tests/test_step_events.py:823–826` The stand-in replies assert 99, 98 and 12 seats. | `tests/test_step_events.py:823–839,858–861` `data/fixtures/subscriptions.json:10` | The corrected case gets all three values in sequence. The still-wrong case repeats 98. |
| `tests/test_step_events.py:839–840` Each repair contains the named mismatch and its most recent failed response. | `src/deploydesk/answer.py:463–469,1459` `tests/test_step_events.py:835–841` | The first reason quotes 99 and 12. The second quotes 98 and 12 and carries only the latest failed reply. |
| `tests/test_step_events.py:864–865,870` The test names and checks the exact user-facing decline wording. | `src/deploydesk/answer.py:198,773–784,1584–1592` `tests/test_step_events.py:863–871` | It asserts the full reply and the trace's detail separately. |
| `tests/test_tools.py:183` A subscription record is a plain dictionary. | `src/deploydesk/tools.py:205–232` `tests/test_tools.py:181–188` | The test checks the exact type `dict`. |
| `tests/test_tools.py:194` An invoice record is a plain dictionary. | `src/deploydesk/tools.py:235–262` `tests/test_tools.py:191–198` | The test checks the exact type `dict`. |
| `tests/test_tools.py:201` The helper keeps distinct top-level status strings from the requested file. | `tests/test_tools.py:200–213` `src/deploydesk/tools.py:281–290` | The temporary subscription file yields active and canceled. The invoice file yields paid and open. |
| `tests/test_tools.py:217` An unreadable look-up file leaves its result without status words. | `tests/test_tools.py:215–223` `src/deploydesk/tools.py:281–287` | The missing and invalid UTF-8 cases both assert an empty set. |

## Proposed wording

The before-and-after diagram is hard to read where “as a failed form or citation does” follows “names both values”. The ADR uses “anchor word” before introducing examples. Its Context puts the 99-versus-12 failure before the new rule.

- **A.** `LEARNINGS.md:4199–4200`, `ADR-0062:21–22`. “On 2026-12-10, the probe tried two rules on 261 saved drafts from 20 questions with successful look-ups. The design also considered asking the answer model to list its facts.”
- **B.** `LEARNINGS.md:4207–4208`. “Matching the whole field flagged seven drafts that matched the Growth plan. The draft would get a repair if one remained. If the reply still failed with no repair left, DeployDesk would decline.”
- **C.** `LEARNINGS.md:4212–4213`. “The check also named only the first wrong fact. A reply that fixed only the named fact could spend one repair on each wrong fact. Now one reason names them all.”
- **D.** `docs/threat-model.md:469–470`. “The account fact check can let a wrong amount through. It can also miss facts written another way, as in ‘twelve seats’.”
- **E.** `ADR-0062:31`. “Seats: a number before ‘seat’ or ‘seats’. The words ‘paid’, ‘active’, ‘billed’ and ‘licensed’ may come between.”
- **F.** `ADR-0062:35–36`, `milestone-12-ring10-recorded-mode.md:1475–1476`. “The date starts within 40 characters after a word beginning with ‘renew’. A comma, semicolon, period, question mark, exclamation mark or line break ends the search for the date.” Keep the ADR's two date forms.
- **G.** `ADR-0062:62–63`. “All three replies give an incorrect seat count, so DeployDesk declines after 2 repairs.”
- **H.** `ADR-0062:66–67`. “The check reads no fact in ‘Compare the Scale plan’, ‘The status field is unavailable’ or ‘99.12 seats’. The cases are in `test_account_facts_accepts_supported_or_unread_claims`.”
- **I.** `ADR-0062:90,116`. Put “Fails, no repair left” on the decline arrows and start them at the checks that can fail. The after diagram needs a decline route for each of its two check boxes.
- **J.** `ADR-0062:103`. “With a repair left, a failed check sends the reason. The reason for an account fact mismatch includes both values.”
- **K.** `ADR-0062:145`. “Plan starts Write a draft. Write a draft sends the draft prompt with the returned record and chunks to the answer model.”
- **L.** `ADR-0062:162–163`. “The second repair sends the original draft prompt, the latest failed reply and the reason ‘The draft says 98 seats; the record says 12.’”
- **M.** `ADR-0062:151`. “The checked draft goes through Review with answer review off, then reaches Answer and goes out with 12 seats.”
- **N.** `ADR-0062:187`, first sentence. “Each failed reply that gets repaired adds one call to the answer model, even if its reason lists several mismatches.”
- **O.** `ADR-0062:187`, second sentence. “A flag on a correct draft could add up to two repair calls by default. If the last reply still fails, DeployDesk declines.”
- **P.** `site/steps/check/index.html:132`. “The step checks the reply's format and citations. If those checks pass and a look-up found a record, it also checks the account facts it can read.”
- **Q.** `site/steps/check/index.html:495`. “The site's recordings predate this check. On replay, today's check finds no account fact mismatch in their drafts.”
- **R.** `site/built/index.html:85`. “Pydantic checks the reply's shape and whether it needs a citation. Code checks whether the search returned each cited chunk.”
- **S.** `site/testing/index.html:391`. “A person read all 53 answers from the first of the three reference runs.”
- **T.** `src/deploydesk/tools.py:285–286`. “The look-up has just read this file. If the second read fails, this result adds no status words. Other successful look-ups can still supply them.”
- **U.** `LEARNINGS.md:4200`, `ADR-0062:178–179`, `milestone-12-ring10-recorded-mode.md:1487–1488`. “The number-and-date rule flagged 49 of the 261 original drafts before the probe changed any records. Most flags were on calculated totals.”

## Local checks

| Command | Result |
| --- | --- |
| `.venv/bin/python build/f6/probe-planted-errors.py` | Exit 0. Drafts: 261. Questions: 20. Flags before planting: 0 by the anchor rule and 49 by the broad rule. Detected: 249 of 356 in the four covered fields and 0 of 658 in other fields. |
| `.venv/bin/python build/f6/probe-real-reader.py` | Exit 0. The same counts using `_check_account_facts` for the anchor rule. |
| Scratch copy of `probe-real-reader.py` with whole-field plan equality | Exit 0. The only change to what rule A accepts was exact equality for the plan. Flags: 7, all for the question in `evals/datasets/golden_53.jsonl:47`. |
| `ORT_DISABLE_TELEMETRY=1 caffeinate -d -i make check` | Exit 0. Statement coverage: 99.34% (9,242 statements, 61 unrun). Diagrams: 69 of 69, including all three in ADR-0062. Browser check time: 300.8 s. The first sandboxed attempt stopped at the uv cache with exit 2. The rerun with local cache and browser access passed. |
| `python3 -m dev.review_tools.figures --check` | Exit 0. Figures checked: 92. The new row points to “249 of 356” in ADR-0062 and F6. |

## Decisions

On 2026-12-10 Claude Code checked each row marked Doesn't hold against the code and the tests.
The person decided on each row on a page. The fixes changed the files after Codex wrote the
table, so some of its line numbers have moved. Codex didn't recheck these changes.

**Fixed in Claude Code's new wording: 19 rows.**

- A, 2 rows: LEARNINGS and ADR-0062's context say that the probe tried two ways of reading. The
  third, the answer model listing its facts, appears only as an alternative.
- U, 3 rows: LEARNINGS, ADR-0062 and the milestone guide no longer call the 49 drafts correct.
  The broad rule flagged 49 of the 261 drafts as saved, mostly on totals worked out from the
  record. ADR-0062's consequence says that the check flagged none of them.
- B, 1 row: LEARNINGS says that matching the whole field would have sent each of the 7 drafts to
  a repair. DeployDesk would have declined only if the last reply still said "Growth".
- C, 1 row: LEARNINGS says that a draft with two wrong facts could have spent a repair on each.
- D, 1 row: the threat model says that the check reads no amount, and no fact written another
  way, so a wrong one can still go out.
- E, 1 row: ADR-0062 allows "paid", "active", "billed" or "licensed" between the number and
  "seats".
- F, 2 rows: ADR-0062 and the milestone guide drop "in the same clause". They give the code's
  rule: no comma, semicolon, line break or sentence end between.
- G, 1 row: ADR-0062's edge case says that every reply gives a wrong seat count. The replies say
  99, then 98 twice.
- H, 1 row: ADR-0062's edge case quotes the named test's own examples.
- J, 1 row: the After diagram's description says that a wrong fact gets a repair, as a failed
  form or citation does, and that its reason names both values.
- K, 1 row: the worked example's diagram gains Write a draft, which sends the draft prompt.
  ADR-0058's worked example shows the same step.
- L, 1 row: step 5 says that the second repair holds the draft's prompt, the latest reply and the
  reason. It leaves out the first reply.
- N and O, 2 rows: ADR-0062 says that each flag costs a repair call while a repair is left. A
  flag on a correct draft could cost up to 2 repair calls, and a decline if the check flags the
  last reply too.
- T, 1 row: the `# why:` comment in `fixture_status_values` says that this result adds no status
  values, though another look-up's result may.

**Fixed with the person's approval: 3 rows.**

- Q: the person asked why the page has the note at all. The note under the mismatch case is gone.
  The case's tag already says Illustration.
- R: the answer step's card on "How it's built" says that Pydantic checks the shape of the answer.
  Plain code checks that the search found each cited chunk, and compares the account facts.
- S: the card on "How it's tested" says that the 53 answers of the reference run's first run
  were read by hand. The 53 points to line 85 of the reference run's report.

**Hold as written: 4 rows.**

- I, 2 rows: both diagrams draw the decline arrow from "Repair, while one is left". A reply
  reaches that box only after it fails a check. A reply that passes after the last repair goes on
  to Review. An arrow from each check would bring back the crossing lines that failed
  `make diagrams` earlier.
- M, 1 row: the worked example's diagram ends at Check the result, as ADR-0058's does. Step 1
  says that answer review is off, so Review makes no call.
- P, 1 row, the person's choice: the lead on "Check the result" holds under the rule for judging.
  The picture below it shows the checks in order, and "What can go wrong" covers a cut-off reply.

After the fixes, `make diagrams` passed 69 of 69. The figure check passed, with the row for
"249 of 356" now at line 190 of ADR-0062.

**Changed when the person proofread the pages: 5 places.**

- Check the result, "What the check doesn't read" (row 261): each item now says why. A trial rule
  that read every number and date flagged mostly totals a draft works out, as ADR-0062's
  Alternatives say. Each other way of writing a fact would need its own rule and test.
- Check the result, Questions 1 and 2 (rows 301 and 331, and the comment at 274–275): each fourth
  row now says what today's check reads in the recorded draft, and shows "Passed". Rows 364 and
  368 record that `_check_account_facts` finds no mismatch in either draft. Question 1's row adds
  that the check doesn't read "active", since no "status" comes before it.
- Answer: the sentence on the account facts ends after "the account record".
- How it's tested: "the reference run's first run" is now "the first reference run".
