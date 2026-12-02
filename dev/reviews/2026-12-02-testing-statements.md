# How DeployDesk is tested — statement check, 2026-12-02

This record follows the six parts of `dev/reader-tests/testing-page/passage.md`, the words read
at 1440 px. The HTML supplies the menu, table controls, link destinations and data load message.
It also supplies each drawing's text alternative and each legend. The page has no recording.

- **Code checked.** HEAD was `f6b281a5a158a84f95b9c55641bea1eba879b6a7`. The page and its script
  were working-tree files.
- **Page.** `site/testing/index.html`, SHA-256
  `d4d45678e27e347b700032f72ea6ac7101949cbca282638ebf0990dafa5665e8`.
- **Reading order.** The local passage, SHA-256
  `5c89398b6c183016b9fc908d9b4432d1f2cbc4c3004749c5e45cc577ab9f431e`.
- **Reference report.** `evals/reports/2026-11-05-reference-run.md`, commit `969137a`.
  The runs themselves used `cd0d215`.
- **Rank report.** `evals/reports/2026-11-19-corpus-growth-ranks.md`, commit `0e27e95`.
- **Answer review report.** `evals/reports/2026-09-20-t12-reviewer-comparison.md`, commit `2b1a18d`.
  The runs record `a0062e5` as their source commit.
- **Question file and guide.** `evals/datasets/golden_53.jsonl`, commit `cd0d215`, and
  `evals/datasets/README.md`, commit `d527d8e`.
- **Discovery brief.** `docs/discovery-brief.md`, commit `14c1ad4`.
- **Site manifest.** `site/data/manifest.json`, commit `bf6f328`. The script reads today's
  policy document count from it.
- **ADR-0049.** `docs/adr/0049-measure-on-the-frozen-53-against-a-reference-run.md`, commit
  `cd0d215`.

Each row counts as one check. **Doesn't hold** marks a statement with proposed wording below
its table. The tables account for all 73 `data-report` marks. Repeated marks are grouped at
their first occurrence. `HTML` means `site/testing/index.html`. The short source names above
name their files. `Eval` means `src/deploydesk/offline/eval.py`.

## 1. Why DeployDesk's answers are tested

| Statement | Where it holds | Value on today's data |
| --- | --- | --- |
| Page name, menu and “Why DeployDesk's answers are tested” (HTML 7, 22–31, 51, 55). | HTML 7, 22–31, 51, 55. | The skip link reaches the main region. The menu marks “How it's tested” current and links to Home, Policies, Account records and Prompt loop. |
| Illustration. First whether DeployDesk works, then what each change does (HTML 59–60). | Owner's 2026-12-02 proofread, as supplied for T15. Reference report:3–16,39–59. ADR-0049:10–26,113–116,140–151. | The owner's order is to first show that DeployDesk's answers are good, then compare each change with those scores. The report shows the measured performance and gives later runs a comparison. The ADR starts with the comparison problem and puts the first measurement before the changed run. Neither contradicts the owner's order. |
| DeployDesk answers billing questions with a language model (HTML 61). | Reference report:3–4,17–18,28. `src/deploydesk/answer.py:940–958` (`_generate_node`). | Claude Sonnet 5.5 drafted in the reference run. Code can also give a handoff without a model call. |
| Testing first shows how many answers do what their answer key requires (HTML 61, “Whether it answers well” at HTML 71). | Owner's 2026-12-02 proofread. Reference report:12–16,41–59,106–108. ADR-0049:13–17,25–26. | The five checks passed on 51 of 53 questions in each run. This measures the answer key's requirements. The report treats claim support as a separate question. |
| “When those scores are good, they are kept” (HTML 62). | Owner's 2026-12-02 proofread. ADR-0049:33–38,94–101,140–146. Reference report:3–10,39–55. | **Doesn't hold** as a rule for keeping scores. The owner gives the purpose of first establishing good answers. The ADR keeps the first three qualifying runs and sets no pass-rate threshold. The report kept all three at 51 of 53. Neither source contradicts the purpose. |
| “After each change” the same questions are scored the same way and compared with scores kept earlier (HTML 62). | ADR-0049:19–30,40–44,58–60,140–151. Eval:1059–1082,1824–1848 (`_write_report_at_path`, `_latest_previous_report`). | **Doesn't hold** as a claim about every change or about which earlier results the report always uses. A person runs the check. The report uses the newest eligible earlier run. Today's code also requires the same known data version, so a change in policies or account records cannot look like an answer quality change. |
| The scores show whether a change helped or made a question fail, and how (HTML 62). | ADR-0049:35–36,145–151. Reference report:63–71,112–113. | **Doesn't hold** as a claim about cause. A comparison can show which checks moved. The signed order and plan features questions moved across runs on the same code. |
| Picture. Ten dots in two rows, nine filled and one crossed out (HTML 66). | HTML 66–68. | Two rows of 5. The cross sits on the fourth dot in the second row. The count is an illustration. |
| Picture. Two lists of questions with an equals sign (HTML 75). The same questions (HTML 85). | HTML 75–82. ADR-0049:19–21,25–30,58–60. | Two four-row lists flank an equals sign. The frozen file fixes the questions and answer keys for comparison. |
| Picture. A written answer, an arrow and a list of ticked checks (HTML 89). Scored the same way (HTML 98). | HTML 89–95. ADR-0049:16–17,46–48. | An arrow leads to a page with four drawn ticks. The illustration gives no count of the actual checks. |
| Picture. A crossed-out dot before a change and none after it (HTML 102). Before a change, and after it (HTML 108). | HTML 102–105. ADR-0049:113–116,140–151. | The left row has 3 dots and 1 cross. The right row has 3 filled dots. The block between them marks the change. The drawing reports no measured result. |

Proposed wording for HTML 62:

- “The reference run keeps those first scores for comparison.”
- “To check a change, score the same questions the same way and compare the results with an earlier run.”
- “The comparison shows which questions passed or failed and which checks gave a different result.”

## 2. The frozen 53 eval questions, their answer keys and the five code checks

| Statement | Where it holds | Value on today's data |
| --- | --- | --- |
| “Counted on 2026-11-05” and the reference report's name (HTML 120). | Reference report:1,8–10,48,57. | The report gives the date and counts for the question file it scored. The report name at HTML 120 marks line 1. |
| 53 questions that never change, each with an answer key (HTML 116, 121, 123). | Reference report:9–16. Question file:1–53. Question guide:13–25. ADR-0049:28–31,58–60. `tests/offline/test_golden_questions.py:61–64` (`test_golden_questions_sha256_is_fixed`). | The frozen file has 53 rows. Its SHA-256 starts `faf87153b084` and matches the reference report. Git first records this path at `cd0d215` on 2026-11-05. The Sept. 20 runs used its predecessor. HTML 121 and 123, the count at 139, the “39 of the 53” line at 153 and the table caption and count at 161 and 164 all mark reference report:9. See Part 5 for how the two claims read together. |
| A question set is a list of questions to score. Its answer keys say what a good answer must do (HTML 122). | Question guide:3–9. ADR-0049:13–17. Eval:695–719,1381–1405 (`load_cases`, `_grade_case`). | Each frozen question has its own fields for documents, chunks, look-ups and handoff. |
| A run saved earlier stays comparable because the question set never changes (HTML 123). | ADR-0049:19–21,40–44,51–60. Eval:1068–1082,1824–1848 (`_write_report_at_path`, `_latest_previous_report`). | **Doesn't hold** without specifying what scored the earlier run. The same questions can have different answer keys, as the September results show. The report now also requires matching data versions. The reference report's saved results have empty data versions. |
| Picture. 53 marks in rows of ten, including 21 squares (HTML 127). | HTML 127–134. Question file:1–53 (`expects_escalation`). Reference report:9,48. | Five rows of 10 and a last row of 3. There are 32 dots and 21 squares. Reading left to right and top to bottom, the square positions are 19–24, 31, 34–40, 42–45 and 48–50. These match every handoff answer key in file order. |
| Key. A square calls for a handoff. A dot calls for no handoff (HTML 136–137). | HTML 127–137. Question file:1–53 (`expects_escalation`). | Every square matches `true`. Every filled dot matches `false`. |
| Questions: 53. Answer keys that call for a handoff: 21 (HTML 139–140, again in HTML 164–165). | Reference report:9,48. Question file:1–53. | The two totals match the file and drawing. The count marks are reference report:9 at HTML 139 and 164, and reference report:48 at HTML 140 and 165. |
| Picture. A page joined to a billing specialist (HTML 143). | HTML 143–146. | One written page joins a figure by a short line. |
| An answer key names the documents a good answer cites (HTML 148–150). | Reference report:12–14. Question file:1–53 (`expected_docs`). | Some keys give an empty document list. |
| An answer key names the account look-ups it makes (HTML 151). | Reference report:12–14. Question file:1–53 (`expected_tool_names`). | The list can be empty or name one or more look-ups. |
| An answer key says whether DeployDesk hands off (HTML 152). | Reference report:12–14. Question file:1–53 (`expects_escalation`). | The file gives a yes-or-no value for each question. |
| For 39 of the 53, the answer key names the chunks search must find (HTML 153). | Reference report:57,9. Question file:1–53 (`expected_chunk_ids`). | 39 keys name chunks, with 45 named chunks across the questions. The two marks on HTML 153 use reference report:57 for 39 and reference report:9 for 53. |
| A handoff says a billing specialist must answer and why (HTML 155). | Reference report:13–14. `src/deploydesk/answer.py:511–536,590–605` (`_answer_run`, `_escalation_answer`). | Handoff is the decision on who must answer. Each answer key records whether it is needed. |
| A chunk is one piece of a policy document (HTML 155). | Reference report:36–37. | The rank report tracks the chunks separately from their documents. |
| The table gives the frozen question count and handoff count (HTML 159–165). | HTML 158–166. Reference report:9,48. | The toggle opens a table with 53 and 21. The caption and both counts have the marks listed above. |
| Real data. One question with its answer key (HTML 173–179). | Question file:28. | The marked quote “Did invoice […] include credits?” preserves every word and the question mark apart from the omitted id. |
| The words at the three dots are the invoice's id (HTML 180). | Question file:28. `src/deploydesk/tools.py:199–219` (`get_invoice`). | The omitted text is exactly `inv_acme_2026_07`. It is one identifier. The note correctly names it as the invoice's id. |
| One document to cite, Invoices (HTML 181–183). | Question file:28 (`expected_docs`). `data/corpus/invoices.md:1,6–8`. | `invoices.md` is the only document in the key. The link opens `/policies/#invoices.md`. |
| One chunk in that document (HTML 184). | Question file:28 (`expected_chunk_ids`). | The only required chunk is `invoices.md::chunk-0`. |
| One look-up, the invoice (HTML 185). | Question file:28 (`expected_tool_names`). `src/deploydesk/tools.py:199–219` (`get_invoice`). | The list contains only `get_invoice`. |
| No handoff (HTML 186). | Question file:28 (`expects_escalation`). | The value is `false`. |
| Picture. A list of five ticked checks (HTML 190). | HTML 190–193. Eval:93–99 (`CHECK_NAMES`). | The drawing has 5 ticks and 5 lines. It illustrates the checks. |
| Five code checks score each answer, and they call no model (HTML 174, 195–196). | Reference report:15–16. Eval:1298–1339,1360–1405 (`_run_case`, `score_checks`, `_grade_case`). | The live runner obtains the answer before grading. The five checks then use saved evidence, citations, look-ups and booleans. |
| Search found the chunks the answer key names (HTML 198). | Eval:1389–1395,1434–1444 (`_grade_case`, `_retrieval_hit`). | **Doesn't hold** as the full rule. The check requires all named chunks. Without named chunks it requires all named documents. It passes without a search requirement when the key names neither. |
| Every citation names a document the search found (HTML 199). | Eval:1396,1447–1452 (`_grade_case`, `_answer_is_grounded`). | The containment test is right. It also requires at least one citation for an answer that does not hand off. A handoff may cite nothing because the policy can lack the answer. |
| The answer cites the documents the answer key names (HTML 200). | Eval:1397,1455–1468 (`_grade_case`, `_citations_support_case`). | **Doesn't hold** as a requirement for handoffs. An answer without a handoff must cite every required document and may cite other documents the search found. A handoff may omit the required documents. Any citation must still come from search. |
| DeployDesk made the account look-ups the answer key names (HTML 201). | Eval:1384,1398 (`_grade_case`). | Sorted look-up name lists must match exactly. A missing, extra or repeated call can fail. The check compares names, including counts, and does not check the arguments. |
| The handoff decision matches the answer key (HTML 202). | Eval:1399 (`_grade_case`). | The check compares the two booleans. It does not read the explanation. |
| An answer passes only when all five pass (HTML 204). | Eval:1360–1370,1399–1405 (`score_checks`, `_grade_case`). | All five must pass. The extra calculation that marks an answer as hallucinated is true only when the handoff or citation check has already failed. |

Proposed wording:

- **HTML 123.** “The frozen file keeps the questions and answer keys the same from run to run.”
- **HTML 198.** “The search found every chunk the answer key names. If the key names no chunks, the search found every document it names.”
- **HTML 200.** “If DeployDesk answers without a handoff, it cites every document the answer key names.”

## 3. The reference run

| Statement | Where it holds | Value on today's data |
| --- | --- | --- |
| The reference run is 3 runs of the frozen 53 eval questions, kept for comparisons (HTML 211–212). | Reference report:3–10,27,43–45. ADR-0049:25–38. | Three sets of 53 answers, or 159 total. These are historical scores. There is no live score for today's policy documents in the checked runs. |
| Measured on 2026-11-05, with Claude Sonnet 5.5, in the named report (HTML 216, 236, 262). | Reference report:1,8,28. | The three headers each mark reference report:28 for the answer model and reference report:1 for the name. The model card at HTML 222 also marks line 28. |
| The answer model drafts and can reply differently each time. Three runs show which failures repeat (HTML 217–218). | Reference report:17–18,63–71,112–113. ADR-0049:33–38,161–162. | The runs show one question failing three times, one failing twice and one failing once. The sample gives no reliable failure rate. |
| What ran. 3 runs, all of the same code (HTML 221). | Reference report:8,34,43–45. Each linked run report:13–22. `dev/milestones/milestone-09-ring7-prompt-loop.md:741`. `LEARNINGS.md:3065–3070`. | All three report `cd0d215`. Run 1 says clean. Runs 2 and 3 say modified because earlier reports were uncommitted, as the milestone explains. The 3 on the card marks reference report:8. |
| What ran. Claude Sonnet 5.5 (HTML 222). | Reference report:28. Each linked run report:41–42 or its live-model usage table. | All three used Anthropic `claude-sonnet-5-5`. The card's report mark is grouped with the headers above. |
| What ran. Answer review off (HTML 223). | Reference report:33. | The report says none of the 159 answers called the answer-review model. |
| What ran. The answer model reads the top 8 chunks by default (HTML 224). | Reference report:32. `src/deploydesk/config.py:26–28,686–703` (`DEFAULT_RETRIEVE_K`, `configured_retrieve_k`). Eval:100–102 (`EVAL_RETRIEVE_K`). | The run used an eight-chunk window, and the current request default is 8. The mark at HTML 224 is reference report:32. The code comment ties the window to measured ranks and the answer path. |
| What ran. 12 policy documents (HTML 225). | Discovery brief:118. Reference report:30–34. Each linked run report:14–22. `cd0d215:data/corpus/`. `src/deploydesk/ingest.py:642–661` (`_load_corpus_documents`). | The run commit contains 12 policy Markdown files. Each run report records an index loaded with the same chunk summary file from that commit. The discovery brief is the direct statement for the `12` mark. The Git tree plus the run reports give stronger evidence together. The run reports do not print the document count. |
| What ran. Prompts as before 2026-11-15, when a prompt edit was kept (HTML 226). | Reference report:29,124–128. `prompt_loop/data/history.jsonl:26–27`. `src/deploydesk/prompting.py:20–52` (`ANSWER_PROMPT_FILES`, `prompt_version`). | Each saved reference result records `cac57924d08b`. History row 26 gives that version before `change-0003` and `cebc4c01a272` after it. Row 27 records acceptance on 2026-11-15. |
| Answer review is optional, and its second language model reads each draft before it goes out (HTML 229). | `src/deploydesk/answer.py:1039–1042,1140–1195` (`_validate_node`, `_route_after_validate`, `_review_node`). Reference report:33. | **Doesn't hold** for “each draft.” The optional step reads drafts that pass the draft checks and reach it. A draft can go out without a reading when answer review is off or its model call fails. Code can also finish a request before a draft. |
| A prompt edit is one exact change to one of DeployDesk's prompts. The link shows the kept prompt edit (HTML 230). | `prompt_loop/edit_checks.py:31–43,77–123` (`SuggestedEdit`, `check_edit`). `prompt_loop/data/history.jsonl:23–27`. `site/prompt-loop/index.html:531–537,941–946`. | One file and one text replacement. The link opens `/prompt-loop/#example`, which shows `change-0003` and the decision to keep it. |
| Each run passed 51 of 53 (HTML 237, 245, 278, 290, 302). | Reference report:43–45. Saved rows for all three runs. | The title at HTML 237 marks line 43. The table at HTML 245 marks lines 43, 44 and 45 in order. The three meters at HTML 278, 290 and 302 mark those same lines in order. The counts agree with the saved rows. |
| A needed handoff is one the answer key calls for. An unneeded handoff is one it does not call for (HTML 238). | Reference report:48–50,63–65. Eval:1399,1413–1418 (`_grade_case`). | A handoff that the key calls for counts as needed. A handoff where the key expects `false` counts as unneeded. |
| The results table gives Run 1, Run 2 and Run 3 (HTML 242–243). | Reference report:43–45. HTML 242–248, 269, 281, 293, 320. | HTML 243 marks lines 43, 44 and 45 for the three column names. Those report lines also mark the card headings at HTML 269, 281 and 293, and all three headings at HTML 320, in run order. |
| No needed handoff missed (HTML 246). | Reference report:43–45. | All three entries are `none`, marked to those lines in order. |
| Two unneeded handoffs in each run (HTML 247, 253). | Reference report:43–45,48. | Each entry in HTML 247 marks its run's line. The extra 2 in HTML 253 marks line 48. |
| Median time for each question (HTML 248). | Reference report:43–45. Each linked run report:27. | The run medians were 2.6 s, 2.6 s and 2.7 s to one decimal place. The three marks are reference report:43, 44 and 45 in order. No live median is measured on today's policy documents. |
| The keys call for 21 handoffs. Each run made all 21 and 2 more (HTML 253). | Reference report:48–50. Question file:1–53. | Both 21 marks and the 2 mark use reference report:48. Each run made 23 handoffs, including every needed one. |
| The other four code checks passed on every question in every run (HTML 254). | Reference report:51–55,63–65. Eval:93–99,1389–1405 (`CHECK_NAMES`, `_grade_case`). | The saved rows confirm four checks passed on all 159 answers. Only the handoff check failed on 6 answers. |
| Cost for each question was $0.0086 (HTML 256). | Reference report:47. | **Doesn't hold** as a per-question charge. Dividing $1.3681 by 159 gives about $0.0086 per question on average. HTML 256 marks line 47. No live eval measured today's average model cost. |
| Cost of the 3 runs was $1.3681 (HTML 257). | Reference report:43–47. | The three rounded model costs add to $1.3681. Both the run count and total at HTML 257 mark reference report:47. |
| Every failure was an unneeded handoff (HTML 263). | Reference report:63–71. | All 6 failed answers have an unneeded handoff and pass the other four code checks. |
| The answer model chose every one of those handoffs. No rule made it (HTML 264). | Reference report:63–65. Saved run 1:14,30. Saved runs 2 and 3:29–30. `cd0d215:src/deploydesk/answer.py:982–996` (`_validate_node`). | All six traces give `escalation_reason: model_chosen` and `needs_escalation: true`. That code sets `model_chosen` when the validated draft asks for a handoff and code has supplied no reason. |
| Each dot is one question in the same position in all three drawings (HTML 265). | HTML 270–300. Question file:1–53. Reference report:69–71. | The positions follow file order from left to right, then top to bottom. Each drawing uses five rows of 10 plus a row of 3. The marked squares are positions 14, 29 and 30 in all three. |
| Run 1 picture. 53 dots in rows of ten, 51 filled and 2 crossed out. Three squares mark two crossed dots and a filled one (HTML 269–278). | HTML 270–276. Reference report:43,69–71. Question file:14,29–30. | Crosses at 14 and 30. The square at 29 has a filled dot. The counts and positions match the SVG and the saved results. The heading and meter marks are grouped with the tables above. |
| Run 2 picture. The same 53 dots, 51 filled and 2 crossed out. One crossed dot now fills and the marked filled dot is now crossed (HTML 281–290). | HTML 282–288. Reference report:44,69–71. Question file:14,29–30. | Position 14 changes from crossed to filled. Position 29 changes from filled to crossed. Position 30 stays crossed. The heading and meter marks are grouped above. |
| Run 3 picture. The same 53 dots as run 2, 51 filled and 2 crossed out (HTML 293–302). | HTML 294–300. Reference report:45,69–71. Question file:14,29–30. | Positions 29 and 30 are crossed out. Position 14 is filled. The heading and meter marks are grouped above. |
| Key. A filled dot passed every code check (HTML 306). | HTML 270–306. Reference report:43–45,51–55. | 51 filled dots per run, including any filled dot over a square. |
| Key. A crossed-out dot failed with an unneeded handoff (HTML 307). | HTML 270–307. Reference report:63–71. | Each run has 2 crossed dots. Each cross sits over the correct failed question. |
| Key. A gold square failed in at least one run (HTML 308). | HTML 270–308. Reference report:69–71. | There are three squares in each drawing. The union of the crossed positions is 14, 29 and 30. |
| Three questions failed at least once (HTML 310, 319). | Reference report:69–71. HTML 312–314, 322–324. | The three questions are `tool_invoice_duplicate`, `tool_signed_order` and `ans_plan_features`. Positions in file order are 14, 29, 30 as listed in the next rows. |
| One failed in 3 of 3 runs (HTML 312, 322). | Reference report:69. Question file:30. Saved runs 1–3:30. | `tool_invoice_duplicate`, position 30, row 3 column 10. Unneeded handoff in runs 1, 2 and 3. Both entries mark reference report:69. |
| One failed in 2 of 3 runs (HTML 313, 323). | Reference report:70. Question file:29. Saved runs 1–3:29. | `tool_signed_order`, position 29, row 3 column 9. Pass, then unneeded handoff twice. Both entries mark reference report:70. |
| One failed in 1 of 3 runs (HTML 314, 324). | Reference report:71. Question file:14. Saved runs 1–3:14. | `ans_plan_features`, position 14, row 2 column 4. Unneeded handoff, then pass twice. Both entries mark reference report:71. |
| The drawing's table shows the failures run by run (HTML 317–324). | HTML 316–326. Reference report:43–45,69–71. | The toggle opens a table with the results for all three questions in run order. The header and row marks are grouped above. |
| On 2026-11-19 the named rank check measured search without an answer model (HTML 332). | Rank report:1,3–17,19–34. `evals/reports/2026-11-19T144256.493782Z.md:24–28`. | The rank check compared saved search ranks. It called no answer model. HTML 332 marks rank report:1 for the report name. The saved files that supplied the ranks also include scores for replies from the stand-in answer model and the offline fallback. |
| “On today's policy documents, only the search was measured” (HTML 333). | Rank report:19–34. The four eval reports and the recording records listed below. | **Doesn't hold** for “only.” The eval reports also give code-check scores and timings for both offline runners. The recordings used today's documents and measured model spending. |
| DeployDesk has more policy documents today than in the reference run (HTML 334). | Discovery brief:118–119. Site manifest:2–5. `cd0d215:data/corpus/`. | There were 12 in the reference run. There are 30 in the manifest and in today's policy folder. |
| No run has scored the answer model's answers on today's policy documents (HTML 334). | The four dated eval reports, run log and two recording reviews listed below. `src/deploydesk/offline/demo_record.py:387–390,413–436,525–555` (`_confirmed_run`, `_answer_in_image`). | Holds for the inspected runs. The eval reports used no real answer model. Some recordings called the answer model, but the recorder saves the answer and how DeployDesk reached it. It does not score the answer against an answer key. No inspected run gives a live score on the 30 policy documents. |
| Policy documents today (HTML 335). | Site manifest:3. `site/js/testing.js:18–22` (page start). `site/js/manifest.js:17–26` (`loadManifest`, `showPolicyDocuments`). | The script displays 30. The page has no `data-report` mark for this count. |
| Picture. Eight places, with a marked chunk moving from second to fourth and staying in the list (HTML 338). | HTML 338–341. Rank report:29,34,72. | Eight bars. The arrow starts at bar 2 and ends at bar 4. The chunk stayed within the first eight. |
| Search on today's documents was measured on 2026-11-19 (HTML 344). | Rank report:7–8,10–34. `evals/reports/2026-11-19T144256.493782Z.md:13–22`. | The after-run results have data version `5b017edb5c56`, matching today's manifest. The rank report compares them with the Nov. 15 results. |
| Every chunk named in an answer key stayed among the top 8 the answer model reads by default (HTML 346). | Rank report:16,33–34,38–84. `src/deploydesk/config.py:26–28,686–703` (`DEFAULT_RETRIEVE_K`, `configured_retrieve_k`). | All 45 required chunk entries stayed inside the first 8. The `8` mark uses rank report:34. The search rank measurement did not run the answer model. |
| For 4 questions, a required chunk ranked lower (HTML 347). | Rank report:27,49,72,75,80. | Four questions each have one drop. The `4` mark uses rank report:27. |
| The largest drop was from place 2 to place 4 (HTML 348). | Rank report:29,72. | The current-refund question's `refunds-policy.md::chunk-0` moved from 2 to 4. Both number marks use rank report:72. |

The saved reference files are `evals/results/2026-11-05T170038.886709Z-live.jsonl`,
`evals/results/2026-11-05T170639.749673Z-live.jsonl` and
`evals/results/2026-11-05T171255.736064Z-live.jsonl`, in run order. Their SHA-256 prefixes
match reference report:126–128, and their answer order matches the frozen file.

The checked eval runs since the policy documents grew to 30 are the following. Their reports
give the two result rows at lines 27–28. Each matching saved file under `evals/results/` has
53 rows from the stand-in answer model and 53 from the offline fallback. Every row has an
empty answer model field and data version `5b017edb5c56`.

- `evals/reports/2026-11-19T144256.493782Z.md`, run at `7f480ed`.
- `evals/reports/2026-11-22T150915.266743Z.md`, run at `f26c63d`.
- `evals/reports/2026-11-23T155302.897149Z.md`, run at `bdae161`.
- `evals/reports/2026-11-23T194804.259441Z.md`, run at `0c2c9af`.

The stand-in answer model reads the answer key and emits a reply from it. The offline fallback
copies sentences from chunks. Neither asks the answer model to draft. The two paths are in
Eval:650–691,1298–1348 (`LabelBackedLLMClient.generate`, `_run_case`, `_baseline_run`).

The recording log at `dev/demo-site/recording-runs.jsonl:1–21` lists 14 runs on Nov. 24,
6 on Nov. 28 and 1 on Nov. 29. The review on Nov. 28 (`dev/reviews/2026-11-28-recordings.md:9–35,38–53`)
identifies real drafts, one ticket request with no model call and the answer review attempts.
The Nov. 29 review (`dev/reviews/2026-11-29-oos-soc2-recorded-again.md:18–41,46–54`) identifies
one draft, one answer review call and the decline. The five recording commits named by the log
all pass an answer key into the image only for the stand-in answer model. These records have
costs, events and outcomes. They give no score from the five evaluation checks.

Proposed wording:

- **HTML 229.** “Answer review is optional. When a draft reaches it, a second language model can read the draft before it goes out. That model is the answer-review model.”
- **HTML 256.** “Average model cost per question: $0.0086.”
- **HTML 333.** “How search ranked the chunks on today's policy documents.” Keep the sentence about live scores and the measured date.

## 4. The frozen 53 eval questions also check each prompt edit

| Statement | Where it holds | Value on today's data |
| --- | --- | --- |
| The prompt loop tries to improve DeployDesk's prompts one prompt edit at a time (HTML 356–357). | `docs/adr/0043-park-coding-agent-loop-and-improve-prompts.md:41–63`. `prompt_loop/retest.py:67–80,386–400` (`approved_edit`, `run_retest`). | The retest takes one approved prompt edit. The latest kept prompt edit in the history file is `change-0003`. |
| Before a prompt edit is kept or rejected, a retest asks the frozen 53 eval questions with it (HTML 357). | `prompt_loop/retest.py:67–80,386–400,420–465,558–567` (`approved_edit`, `run_retest`, `main`). `prompt_loop/data/history.jsonl:23–27`. | **Doesn't hold** for a prompt edit rejected before a retest, or a retest that stops at the snapshot or `make check` step. A retest that reaches the after-run asks all 53 with the prompt edit. It asks them without the prompt edit first or reuses eligible saved results. |
| Code checks score the answers as in the reference run (HTML 358). | Reference report:15–16. ADR-0049:28–30,46–48. `prompt_loop/retest.py:195–234,335–343,410–411,445–465` (`reusable_comparison`, `_comparison_scores`, `_scored`, `run_retest`). Eval:1360–1405 (`score_checks`, `_grade_case`). | The after-run calls the live eval runner with the frozen file. It uses the same five checks, including the handoff answer key. Matching saved before results reuse their check values with `score_checks`. |
| The retest shows whether the prompt edit made a question fail (HTML 358). | `prompt_loop/retest.py:128–163,453–471` (`evaluate_rules`, `run_retest`). `prompt_loop/data/history.jsonl:26`. `evals/reports/2026-11-15-prompt-loop-pass.md:126–155,183–189`. | **Doesn't hold** as a claim about cause. A question that passed before and fails with the prompt edit is answered once more. This rule fails only if the question fails the retry too. The signed order question failed twice with `change-0003`. It also failed in two reference runs without it. |
| The link explains the prompt loop and retest (HTML 359). | HTML 359. `site/prompt-loop/index.html:51–52,531–537,712–718`. | It opens `/prompt-loop/`, where the worked example shows the retest. |

Proposed wording:

- **HTML 357.** “A retest of an approved prompt edit asks DeployDesk the frozen 53 eval questions with it, after the prompt files and code pass their checks.”
- **HTML 358.** “The retest compares the scores without and with the prompt edit. It asks each question that starts failing once more. This check fails if the question fails again.”

## 5. One tradeoff: answer review

| Statement | Where it holds | Value on today's data |
| --- | --- | --- |
| Answer review adds a second language model call, so answers cost more and take longer (HTML 366–367). | `src/deploydesk/answer.py:1140–1195,1197–1239` (`_route_after_validate`, `_review_node`). `src/deploydesk/reviewer.py:70–112` (`review_answer`). Answer review report:49–59,136–179,194–209. | **Doesn't hold** for every answer. A request can end before a call or need two readings. The September comparison supports the tradeoff for the 53 as a group. Median time rose from about 3.3 to 16.0 seconds. Model cost per question rose from about $0.0086 to $0.0629. No matching run measured this tradeoff on today's data. |
| Measured on 2026-09-20 on the frozen 53 eval questions. Since then 4 of their answer keys were corrected (HTML 367). | Answer review report:17–28. Question guide:13–25,44–64. `evals/reports/2026-09-20T104227.193109Z-live.md:14–16`, `evals/reports/2026-09-20T112127.657473Z-live.md:14–16`. Question file:29,31–32,36. | **Doesn't hold** as a description of which keys were scored. Both September runs scored `comparison_53.jsonl`. The 53 questions and their order match. Four handoff keys changed when preparing the frozen file, at positions 29, 31, 32 and 36. Decisions date to 2026-11-04 and Git first records `golden_53.jsonl` at `cd0d215` on 2026-11-05. A reader can reasonably take this sentence to mean the frozen file itself changed after Part 2 says it never changes. The two marks use question guide:22 for `53 eval questions` and question guide:23 for `4`. |
| The answer model was Claude Sonnet 5 and the answer-review model was Claude Opus 5 (HTML 368). | Answer review report:21–30. | The marks at HTML 368 use answer review report:29 and :30. The second model was off in the before-run. |
| “With those models and their prompts of that day” (HTML 368). | Answer review report:26–37. `a0062e5:src/deploydesk/answer.py:384–430,465–476` (`_build_prompt`, `_build_revise_prompt`, `_retry_prompt`). `a0062e5:src/deploydesk/reviewer.py:162–180` (`_build_prompt`). | The dated runs were made with the code and prompts of that day. Both reports record `a0062e5` and a modified working tree. That commit holds the prompt text in Python. The reports give no prompt version or patch, so the exact prompt bytes used cannot be verified from the commit alone. |
| Answer review did not make answers to these questions better (HTML 368). | Answer review report:5–15,54–63,72–85. | **Doesn't hold** as a conclusion about individual answers or what caused each change. The measured result supports a narrower claim. Of the 53, zero went from failing to passing and two went from passing to failing. The two runs sampled the answer model separately. |
| With answer review off, 50 of 53 passed. With it on, 48 of 53 passed (HTML 368). | Answer review report:56–57. | The marks at HTML 368 use answer review report:56 for 50 of 53 and :57 for 48 of 53. These scores use the September answer keys. There is no answer review comparison on today's policy documents. |
| Answer review stays off by default because of the comparison (HTML 368). | Answer review report:192–209. `dev/milestones/milestone-06-ring5-answer-review.md:437–444`. `src/deploydesk/config.py:534–554` (`configured_reviewer_llm_settings`). | Blank or unset `REVIEWER_MODEL` turns it off. The decision cites six missed measurement conditions, including cost, time and the score drop. The reports also failed the clean-checkout requirement. |
| The report name and the link to the measured result (HTML 369–370). | Answer review report:1. `site/steps/review/index.html:546` (`measured`). | The name at HTML 369 marks answer review report:1. The link opens `/steps/review/#measured`, which gives the numbers and the decision. |

Proposed wording:

- **HTML 367, cost and time.** “Answer review can call a second language model. In the 2026-09-20 comparison, it increased the average model cost and median time per question.”
- **HTML 367, question file.** “The September comparison used an earlier copy of the same 53 questions. Four handoff answer keys were corrected before the question set was frozen.”
- **HTML 368, result.** “With those models and their prompts that day, no question went from failing to passing when answer review was on. Two went from passing to failing.”

## 6. What none of these checks can show

| Statement | Where it holds | Value on today's data |
| --- | --- | --- |
| Illustration. Three things that no check on this page measured. Each is a limit that the reference report states about itself (HTML 374, 378–380). | Reference report:106–115. | The three cards cover claim support, failure frequency and the deployed service. The report lists each as a limit and names a fourth, questions outside the 53. The first card concerns what the code checks measure. The separate hand reading covered run 1. |
| Picture. A written page with one marked line and a question mark (HTML 384). | HTML 384–386. | One marked line and one question mark. The picture reports no measured count. |
| No code check reads an answer's claims to see whether each has support (HTML 388–389). | Reference report:106–108. Eval:1360–1405,1434–1468 (`score_checks`, `_grade_case`, `_retrieval_hit`, `_answer_is_grounded`, `_citations_support_case`). | The checks read the cited documents and search results, look-up names and handoff flag. They do not check claim support. There is no such live score on today's documents. |
| “Answers of the reference run were read by hand” (HTML 389). | Reference report:83–86,101–108. `evals/adjudications/review-decisions-f620cd55d80c.jsonl:1–53`. | **Doesn't hold** if read as covering the reference run's answers as a whole. A human read all 53 from run 1 beside their evidence and found one unsupported answer. The report expressly says no human checked runs 2 and 3. |
| Reference report names on the three cards (HTML 390, 400, 411). | Reference report:1. | All three labels mark the same report line. |
| Picture. Three dots, filled, crossed out, filled (HTML 393). | HTML 393–396. | Three dots in one row. The second has a cross. It illustrates variation and names no run or question. |
| Three runs show that a failure varies without establishing how often it happens (HTML 398–399). | Reference report:69–71,112–113. ADR-0049:33–36,161–162. | The signed order question failed twice and the plan features question once. Those observations show variation. The report gives no reliable rate for either. |
| Picture. A question, an arrow and DeployDesk's service behind a dashed line (HTML 403). | HTML 403–407. | The arrow leads from the question to the dashed line beside the service. The picture gives no timing figure. |
| The reference run called DeployDesk's code directly. It did not measure the cloud service or its network delay (HTML 409–410). | Reference report:8,114–115. Eval:1317–1327 (`_run_case`). | The eval called the Python answer function with the live model client. The latency in the report is for that call path. The reference run gives no cloud service timing. |
| The count is left out if the page data cannot load (HTML 417). | HTML 335, 417. `site/js/testing.js:18–22` (page start). `site/js/example.js:187–195` (`fillDeepDive`). `site/css/deep-dive.css:162–164` (hides lines that need data). | The manifest read supplies 30 today. On failure the page shows the hidden message and CSS hides the line whose count needs the manifest. |

Proposed wording for HTML 389:

- “All 53 answers from the first run were read by hand beside their evidence.”

## Decisions

On 2026-12-02 Claude Code checked each statement that doesn't hold against the page and its
sources. For each one it proposed a change to the page's wording, or a reason to keep it. The
person approved every proposal the same day. Each change stays on its line, so the HTML line
numbers above still hold.

**Changed on the page,** in the same change as this record:
- **HTML 62.** “To judge a change, the same questions are scored the same way, …”. Not every
  change is scored.
- **HTML 123.** “So the questions and their answer keys stay the same from run to run.” Two runs
  are compared only when they also share a data version.
- **HTML 198.** “the search found the chunks that the answer key names, or its documents when it
  names no chunk;”. 14 of the 53 answer keys name no chunk.
- **HTML 200.** “unless DeployDesk hands off, the answer cites the documents that the answer key
  names;”.
- **HTML 229.** “…reads a draft before it goes out.” It is the wording of the terms table in
  `AGENTS.md`. Not every draft reaches answer review.
- **HTML 256.** “Average cost for each question: $0.0086.” The report gives the total for 159
  answers.
- **HTML 333.** “On today's policy documents, the search was measured”. Runs of the offline
  fallback were scored on them too. The milestone guide's locked line now says so.
- **HTML 357.** “Once a prompt edit is approved, a retest asks DeployDesk the frozen 53 eval
  questions with it. Then the prompt edit is kept or rejected.” A prompt edit can be rejected
  before any retest.
- **HTML 358.** “So the retest shows whether a question that passed without the prompt edit
  fails with it.” A retest compares results. It doesn't show what caused a change.
- **HTML 367.** “Answer review calls a second language model, so on average answers cost more and
  take longer.” Some questions end before any reading, and some take two.
- **HTML 367.** “It was measured on 2026-09-20, on the same 53 questions. Their answer keys were
  frozen later, after 4 were corrected.” The run of 2026-09-20 scored `comparison_53.jsonl`, and
  “since then” read as a change to the frozen file.

**Kept as they are:**
- **HTML 62.** “When those scores are good, they are kept.” It is the person's order of work, from
  the proofread of 2026-12-02. Neither ADR-0049 nor the report contradicts it, and the sentence
  names no pass rate.
- **HTML 62.** “They show whether the change helped, or made a question fail, and how.” It is the
  person's wording. Part 6 of the page says that a failure can come and go.
- **HTML 368.** “answer review didn't make the answers to these questions better”. It holds on the
  measured result: the report says “Corrected frozen failures: none” at line 74, and 2 questions
  started failing.
- **HTML 389.** “Answers of the reference run were read by hand.” It is the person's wording, kept
  at their choice. The 53 answers of the first run were read.

**The wording around the page.** In the same change, `docs/running.md` test option 26, the brief,
the milestone guide and the comments took the fixes that make them hold. A tag names the answer
model only when one was used, and the page names one script. The brief's picker is "Choose a
recorded scenario", and its "never shows" list also allows the kept prompt edit's retest. The
rows that compare answers went back to `site/css/prompt-loop.css`, the only page that uses them.
The other proposals were kept out: the summaries they reword are accurate, or they repeat a
decision made when T15 started.
