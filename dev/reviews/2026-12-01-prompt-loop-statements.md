# The prompt loop — statement check, 2026-12-01

This record checks the words in `site/prompt-loop/index.html` in the order of the
1440 px passage in `dev/reader-tests/prompt-loop-deep-dive/passage.md`. The HTML supplies
the controls, the table toggles and the legends. It has no printed “Key” labels.

- **Code checked.** HEAD was `f43def30d362f067ba4090bc24a53c73705bc2f3`. The page and its
  new script and stylesheet were working-tree files. The page's SHA-256 was
  `0fe4a5b89ad70465aefd06391fec0ed7448ba10e02d5157d33e856095bb4c076`.
- **History file.** `prompt_loop/data/history.jsonl:20–27` records this pass.
  Rows 23 to 27 name `change-0003`. Commits `7cee2f4`, `ebad829` and `3bdba14` hold
  the three decisions and the steps around them. The file's SHA-256 was
  `f06ff4ee7811d0ef8000f3118afe7911b9a1ffdb848f43d5afcb601c9782dca7`.
- **Pass report.** `evals/reports/2026-11-15-prompt-loop-pass.md`, SHA-256
  `fc657ebc71d19fed170c181e773e1305026dc09fc8c0a61681aa69510bb7ca4b`.
- **Reference run.** `evals/reports/2026-11-05-reference-run.md`, SHA-256
  `983683c162844e0921d9ac3528242f7e04e3fdab6431e77723a7ab4018e6f9b8`.
  It records the three runs at `cd0d215`.
- **The 18 questions.** `evals/datasets/fresh_adjudication.jsonl`, SHA-256
  `21643fb988eba3882bf8bfcae40ca8d4ae56daa1bde4dd3887bb194875b32770`.
  Its first 12 characters match the pass report at line 202.
- **The frozen 53 eval questions.** `evals/datasets/golden_53.jsonl`, SHA-256
  `faf87153b0847cd5e27c16ec2e68f80edc28eed23604a2471dc8119b3879e2ae`.
  It matches history row 26, `dataset_sha256`, and the reference run report at line 27.

## Saved files

Git ignores the saved files. The first four file names below start in `evals/results/loop/`.
The remaining ten are in its retest folder,
`retests/2026-11-15T195354.313252Z-change-0003/`.

| File | Recorded SHA-256 source | SHA-256 on disk | Result |
| --- | --- | --- | --- |
| `2026-11-15T181346.854483Z-fresh_adjudication-answers.jsonl` | Pass report line 203 and history row 22, `answers_sha256` | `d91523eb0d80798c9ac4456917e430ea80a894f6d05df5aedda63b3db4bc1c33` | Matches |
| `2026-11-15T181958.189408Z-judge.jsonl` | Pass report line 204 | `12d9cb68b8bdeeed2afe90de85f0d7e5671cbc8ab2455a38c1d476c06f620e42` | Matches the 12 recorded characters |
| `2026-11-15T181958.189408Z-groups.json` | Pass report line 205 and history rows 20 and 21, `groups_sha256` | `2431b1b4d1fcfecee25c25e81d5a42a336efae08ee3929207501ca44a5206547` | Matches |
| `2026-11-15T181958.189408Z-proposals.jsonl` | Pass report line 206 and history row 24, `proposals_sha256` | `92106b027102326a90e5fe021e4e1839a44d1d16e2f198b278fa59270585a8ab` | Matches |
| `after-answers.jsonl` | Row 26, `files.after-answers.jsonl` | `5f49384113c68b0ff9bf09f711778018048f363059303d7fbf1aa08b798a9507` | Matches |
| `after-judge.jsonl` | Row 26, `files.after-judge.jsonl` | `da1da441140c893d682c528ba5878aaf66ee9158239e80291275ce87da5b586e` | Matches |
| `before-answers.jsonl` | Row 26, `files.before-answers.jsonl` | `e89cfc768ea6c99180c299f9c1fec6dbad30532e85f0e3021852875b4b2f60fe` | Matches |
| `before-judge.jsonl` | Row 26, `files.before-judge.jsonl` | `37d7c0a350688723ecbd1bedf8c05e46ca74fbae86741cdba5c76acef4932019` | Matches |
| `comparison-after.jsonl` | Row 26, `files.comparison-after.jsonl` | `4b9c9e33df105602a120e960b6c1a4f49e74baa0715840e18a367122e72bb7a5` | Matches |
| `comparison-before.jsonl` | Row 26, `files.comparison-before.jsonl` | `f620cd55d80c13f2188bb4ef785c2734cc6b68a423753765a926f5a82aaae345` | Matches |
| `comparison-retry.jsonl` | Row 26, `files.comparison-retry.jsonl` | `161b6654ae47e8750cd174c71976640f4f4641e4ac7aa287793d1c14e07da4f4` | Matches |
| `make-check.txt` | Row 26, `files.make-check.txt` | `cb9fbce38c2993cdcf0ad0e573206459865717512370aec8b116fdc9a36ec384` | Matches |
| `questions.jsonl` | Row 26, `files.questions.jsonl` | `284dcd10a132abcc50f2dfd93c359a31ad08d05b519602c6cab0e3505f902642` | Matches |
| `summary.json` | Pass report line 207 and row 26, `files.summary.json` | `0e40d8e7cd56ee4ba039342897256348c75bf050274ecd989686105f82536def` | Matches |

The retest folder contained exactly those ten files. The three copies of the before-run had
the same SHA-256. They were the retest's `comparison-before.jsonl`, the earlier copy named in
row 26 at `comparison.before_run`, and `evals/results/2026-11-05T170038.886709Z-live.jsonl`.

## Statements and where they hold

In the tables, HTML line numbers refer to `site/prompt-loop/index.html`. “Pass report” and
“reference run” name the two report files above. “Row” names the numbered row of
`prompt_loop/data/history.jsonl`. “Fresh questions” and “frozen questions” name the two
question files above. “Saved answers” and “saved grades” refer to the first two files in the
saved file table. The other saved file names refer to the retest folder.

Each row below counts as one check. A repeated statement can point back to its first check.
The record covers 37 described pictures. It lists the controls where they sit on screen.
**Doesn't hold** marks a statement with proposed wording below its table. The tables include
all 47 occurrences of figures marked `data-history`, with the row and field for each.

### Page title and why the prompt loop exists

| Statement | Where it holds | Value on today's data |
| --- | --- | --- |
| Page title, menu, “Deep dive” and “The prompt loop” (HTML 7, 22–28, 51–52). | HTML 7, 22–31, 51–52. | “Skip to content” leads to the main region. The menu marks Prompt loop as current. It links to Home, Policies and Account records. |
| “How it's tested” links to a site page (HTML 27). | HTML 27; `dev/demo-design/tools/serve.py:43–45,57–65,67–92` (`SiteHandler.do_GET`, `_file`, `_serve`); `dev/milestones/milestone-12-ring10-recorded-mode.md:977–993`. | **Doesn't hold** as a working destination today. The menu points to `/testing/`. The checkout has no page there. The milestone lists it as the next page to build. |
| The prompt loop is optional and a person starts a pass (HTML 54). | `docs/adr/0043-park-coding-agent-loop-and-improve-prompts.md:34–45`; `src/deploydesk/app.py:231–296` (`post_query`). | The service calls `answer_with_trace`. Each prompt-loop step is started separately. |
| “Why the prompt loop exists”, “Illustration” and “Better prompts can give better answers” (HTML 57–62). | Pass report lines 126–139; `docs/adr/0043-park-coding-agent-loop-and-improve-prompts.md:41–53`. | This pass fixed its target question in the retest. The drawing is an example. |
| Picture: a prompt, an arrow and a written answer (HTML 66). | HTML 67–71. | One prompt and one written answer, with an arrow pointing to the answer. |
| A prompt tells a model how to reply. Two models read DeployDesk's prompt files (HTML 74–79). | `src/deploydesk/prompting.py:20–22` (`ANSWER_PROMPT_FILES`); `src/deploydesk/answer.py:940–958,1151–1190` (`_generate_node`, `_review_node`); `src/deploydesk/reviewer.py:157–174` (`_build_prompt`). | The answer model drafts. The answer-review model reads a checked draft when answer review is on and the draft reaches that step. |
| Picture: one changed line, an arrow and an answer with a tick (HTML 83). | HTML 84–89. | One highlighted line and one tick on the answer. |
| A better prompt can improve accuracy, completeness or tone (HTML 92–98). | `src/deploydesk/prompts/answer_draft.txt:1–14`; pass report lines 79–105, 126–134. | The prompt gives writing and evidence instructions. The pass measured a fix for unneeded handoffs. Completeness and tone are examples of what prompt instructions can address. |
| Picture: one changed line and two arrows, to a tick and a cross (HTML 102). | HTML 103–108. | One changed line. Two arrowheads lead to two answers. |
| A prompt edit can fix a target question and break another answer (HTML 111–112). | `docs/adr/0043-park-coding-agent-loop-and-improve-prompts.md:65–77,118–131`; pass report lines 183–189. | The ADR gives the reason for checking other questions. This pass measured a fix and a failed rule. Its few answers cannot establish that the prompt edit caused the other failure. |
| Picture: a prompt with two arrows that circle it (HTML 116). | HTML 117–120. | One prompt and two curved arrows. |
| The prompt loop suggests one exact change to one prompt at a time, and measures each before it can be kept (HTML 123–125). | `prompt_loop/edit_checks.py:31–43,77–123` (`SuggestedEdit`, `check_edit`); `prompt_loop/retest.py:67–80,386–400` (`approved_edit`, `run_retest`); ADR-0043, lines 44–53. | Each prompt edit has one file and one exact replacement. Several prompt edits may be suggested. One retest takes one approved prompt edit. |

Proposed wording until the testing page exists:

- **HTML 27:** “How it’s tested (coming soon)”, as plain text.

### The prompts DeployDesk uses

| Statement | Where it holds | Value on today's data |
| --- | --- | --- |
| DeployDesk has four prompt files that the prompt loop may change (HTML 135–136). | `src/deploydesk/prompting.py:20–22` (`ANSWER_PROMPT_FILES`); `prompt_loop/edit_checks.py:77–123` (`check_edit`); ADR-0043, lines 58–63. | The four files are `answer_draft.txt`, `answer_repair.txt`, `answer_revision.txt` and `reviewer.txt`. Snapshots and history also record a prompt edit. |
| Three prompts are for the answer model and one is for the answer-review model. The cards name the steps (HTML 140–142). | `src/deploydesk/answer.py:341–368,406–411` (`_build_prompt`, `_build_revise_prompt`, `_retry_prompt`); `src/deploydesk/reviewer.py:157–174` (`_build_prompt`); HTML 150–179. | Draft, repair and revision go to the answer model. The fourth file goes to the answer-review model. The links point to Draft, Check, Draft and Review. |
| Picture: a page being written (HTML 146). | HTML 147–148. | One page, two lines and a pencil. |
| The draft prompt tells the answer model how to draft from the question and chunks (HTML 150–152). | `src/deploydesk/answer.py:341–348,940–958` (`_build_prompt`, `_generate_node`); reference run lines 36–37. | A chunk is one piece of a policy document. The draft also gets account look-ups when they ran. The revision path uses its own prompt. |
| Picture: a scribbled reply and a returning arrow (HTML 155). | HTML 156–157. | One scribbled page and one curved arrow. |
| Check the result uses the repair prompt to ask again after an unreadable reply or an invalid cited chunk (HTML 159–161). | `src/deploydesk/answer.py:406–429,985–1007,1333–1389` (`_retry_prompt`, `_validate_answer_citations`, `_validate_node`, `_validate_generated_answer`). | The repair uses the previous reply and task when a try remains. A reply cut off at its limit has a separate path that repeats the task. |
| Picture: one changed line and a pencil (HTML 164). | HTML 165–166. | The page has one highlighted line. The pencil is at its right. |
| Write a draft uses the revision prompt after answer review asks for a revision (HTML 168–170). | `src/deploydesk/answer.py:351–368,940–958,1190–1239` (`_build_revise_prompt`, `_generate_node`, `_review_node`). | **Doesn't hold** for “the first draft”. The revision gets the draft that answer review read. An earlier draft can fail the code checks before any answer review. It also gets the reason, question and evidence. |
| Picture: a page under a magnifying glass (HTML 173). | HTML 174–175. | A written page and a magnifying glass. |
| The answer-review model's prompt tells it how to review a draft (HTML 177–179). | `src/deploydesk/reviewer.py:70–112,157–174` (`review_answer`, `_build_prompt`); `src/deploydesk/answer.py:1151–1190` (`_review_node`). | The model gets the checked draft, question and evidence. |
| The prompt loop cannot change its own prompts because it could pass without improving the answer (HTML 182). | ADR-0043, lines 58–63; `prompt_loop/edit_checks.py:77–123` (`check_edit`). | The four allowed files exclude the judge model's and proposer model's prompts. The ADR gives the reason in terms of changing how the prompt loop grades itself. |

Proposed wording:

- **HTML 170:** “The revision prompt asks for a new draft. It gives the answer model the draft
  that answer review read and the reason it requested a revision.”

### How the prompt loop works

| Statement | Where it holds | Value on today's data |
| --- | --- | --- |
| A pass is one round in nine steps (HTML 190–191, 210–212). | HTML 229–425; `docs/prompt-loop.md:65–79,1408–1443`; `prompt_loop/propose.py:199–213` (`main`); `prompt_loop/result.py:31–42` (`choices`). | **Doesn't hold.** The picture has nine stations. A pass can end without a prompt edit or with a rejected prompt edit. Deploying a kept prompt edit is a separate action. The next section does show steps 1 to 8. |
| Press Play to follow the loop. Back and Continue move one station (HTML 213). | `site/js/prompt-loop.js:112–115,201–250` (`stationOf`, `moveOn`, `pause`, `start`, click handlers in `runLoop`). | From the opening station, Play moves through a round. Continue advances and wraps. Back stops at the initial first station. |
| Station list, legend and “The step on show” (HTML 229–249). | HTML 229–249, 265–425; `site/js/prompt-loop.js:173–199,251–269` (`show`, station click handler and `showNamed`). | Nine links name nine explanations. The service marks 1 and 9. Code and models mark 2, 3, 5 and 7. A review decision marks 4, 6 and 8. Station 6 also shows proposer model work. After a press, “The loop is here” is available to a screen reader at the current station. |
| Station 1 picture: question, service, log, and one marked line (HTML 251). | HTML 252–257. | Two rightward arrows and one highlighted line in the log. |
| The service waits for questions and answers each one (HTML 260). | `src/deploydesk/app.py:231–302` (`post_query`); `docs/adr/0046-request-log-carries-the-evidence.md:1–36`; `docs/prompt-loop.md:32–37`. | **Doesn't hold** for “answers each one”. A failed request can return an HTTP error without an answer. The production drawing shows customer questions. |
| The request log keeps questions with their answers when a setting is on (HTML 261). | `src/deploydesk/obs.py:21–61` (`log_request_trace`); `src/deploydesk/config.py:674–683` (`configured_log_answer_text`); ADR-0046, lines 1–36. | With `LOG_ANSWER_TEXT=true`, the completed-request log line includes the question and answer text. |
| Station 2 picture: log, arrow and three saved answers (HTML 268). | HTML 269–273. | Three overlapping pages sit to the right of the arrow. |
| The prompt loop reads each question with its answer, chunks and account records, then saves them (HTML 276). | `prompt_loop/read_logs.py:95–154,191–233,308–325` (`_saved_answer`, `_answers`, `main`); ADR-0046, lines 1–36. | **Doesn't hold.** The log reader keeps completed request lines with the evidence it requires. It skips duplicates, unreadable lines, missing evidence and requests that used answer review. |
| Station 3 picture: a saved answer, an arrow to the judge model, then a tick and a cross (HTML 283). | HTML 284–287. | One arrow points to a circle. A tick and a cross sit at the right. |
| Customer questions have no answer keys, so the judge model grades saved answers beside their evidence (HTML 290–291). | `docs/prompt-loop.md:671–676,697–711`; `prompt_loop/judge.py:142–184` (`write_judgments`); `src/deploydesk/offline/judge.py:737–761` (`_build_prompt`). | The answer key defines what a good answer must do. The judge model scores evidence and whether a handoff was needed. |
| The judge model fails a saved answer for a missed or unneeded handoff, unsupported chunks or unsupported account records (HTML 291–297). | `src/deploydesk/offline/judge.py:68–92` (`judge_failure_kinds`); `docs/prompt-loop.md:697–702`. | All four failure kinds match. A record can be irrelevant, as when an answer needs no account look-up. |
| Station 4 picture: one failure, two buttons, one chosen (HTML 304). | HTML 305–308. | One failure card with two choice shapes, one highlighted. |
| Human Eval checks each failure before the paid proposer model call because the judge model can be wrong (HTML 311). | `docs/prompt-loop.md:841–844,786–799`; ADR-0043, lines 41–46, 175–177; `prompt_loop/group.py:110–130,255–295` (`answer_bucket`, `_build`). | **Doesn't hold.** Human Eval asks about the failures grouped for review. A failed answer whose handoff was made by code appears as a flag, without a yes or no choice. |
| Human Eval shows the question, answer, evidence and judge model's reason (HTML 312–318). | `prompt_loop/review.py:105–139,331–336,387–416` (`_card`, `create_app.page`, `create_app.choice`); `docs/prompt-loop.md:861–877`. | The first review page shows chunks and account look-ups with the answer and grades. It saves yes or no in a `problem_decision` row. |
| Only failures marked real go to step 6 (HTML 319). | `prompt_loop/propose.py:197–219,233–239` (`main`); ADR-0043, lines 41–46. | Code stops until all grouped failures have a choice. Only those marked real can go to the proposer model. |
| Station 5 picture: six squares behind a dashed fence (HTML 326). | HTML 327–329; `site/css/deep-dive.css:318–323` (`.pict .faint`). | Rows of three squares sit inside one dashed rectangle. |
| After Human Eval, code draws 6 held-out questions at random from the pass's questions whose answers all passed (HTML 324, 332). | `prompt_loop/split.py:25–73` (`split_questions`); `prompt_loop/history.py:67–69` (`HELD_OUT_COUNT`); `docs/adr/0050-draw-held-out-questions-from-each-pass.md:36–53`. | The draw uses a seed and eligible current answers. It excludes failed copies by id and question text. In production the input is read from the log. |
| The proposer model never receives these questions. The retest asks them again to see what the prompt edit breaks (HTML 333). | `prompt_loop/propose.py:205–219` (`main`); `prompt_loop/retest.py:249–307,420–465` (`drawn_questions`, `run_retest`); ADR-0050, lines 18–22, 36–53, 78–79. | The proposer model is kept away from these questions as input failures. The draw and text checks keep even a copied question from going in under a different id. |
| Station 6 picture: model, arrow and one changed line in a prompt (HTML 340). | HTML 341–344. | One circle, one arrow and one highlighted line. |
| Station 6 picture: old and new text side by side, two buttons, one chosen (HTML 346). | HTML 347–350. | The two columns have one change highlighted. One of the two choice shapes is highlighted. |
| The proposer model gets the real failures, their evidence and the prompts they used (HTML 353–358). | `prompt_loop/propose.py:77–110,199–219` (`_build_prompt`, `main`); `docs/prompt-loop.md:987–1006`. | It gets the question, answer, judge model's reason, chunks and look-ups. It also gets the text of the prompt files used and any earlier rejection reasons that match. |
| The proposer model suggests one exact replacement per prompt edit and gives its reason (HTML 359). | `prompt_loop/edit_checks.py:31–43,77–123,156–184` (`SuggestedEdit`, `check_edit`, `record_edit`); ADR-0043, lines 44–50. | One prompt edit replaces one piece of text. Code checks which file, whether the text occurs once and how much the file grows. |
| A retest costs money, so the prompt edit review page asks whether to try it first (HTML 338, 360). | `docs/prompt-loop.md:1065–1088,1222–1227`; `prompt_loop/review.py:338–385` (`create_app.edits_page`, `create_app.fix`). | The second review page offers approve or reject for a checked suggestion. A refusal by code is listed without a choice. |
| The prompt edit review page shows old and new text, the proposer model's reason and the target failures (HTML 361–366). | `prompt_loop/review.py:206–231` (`_fix_card`); `prompt_loop/review.css:11–14` (`.text-columns`). | The text can sit side by side where there is room. Each failure shows the judge model's reason. |
| Only an approved prompt edit reaches a retest (HTML 367). | `prompt_loop/retest.py:67–80,529–553` (`approved_edit`, `main`). | The newest choice must approve the prompt edit. A deferred prompt edit can be retested with its existing approval. |
| Station 7 picture: three answers with two crosses, then three answers with none (HTML 374). | HTML 375–378. | Top: 1 filled and 2 crossed. Bottom: 3 filled, with one prompt line marked as changed. This is an illustration. |
| The retest compares three groups with and without the prompt edit. Three rules give its verdict (HTML 381–387). | `prompt_loop/retest.py:128–163,420–465` (`evaluate_rules`, `run_retest`); `docs/prompt-loop.md:1149–1172,1197–1219`. | Target questions, 6 held-out questions and the frozen 53 eval questions. The two illustrations below the loop explain the groups and rules. |
| Station 8 picture: verdict, three answers and two buttons, one chosen (HTML 394). | HTML 395–400. | One verdict shape, three circles and two choice shapes. The illustration shows a pair of choices. The actual options depend on the result. |
| The rules test for broken answers. A human uses the prompt edit approval page and can keep a prompt edit against its verdict (HTML 403). | `prompt_loop/result.py:31–42,146–248,269–293` (`choices`, `_summary_lines`, `_page`, `create_app.page`); `docs/adr/0051-the-person-decides-on-page-3-against-the-verdict.md:27–58`. | The third review page shows the verdict, rules, old and new text, answers, grades and cost. A failed rule can be overridden. A failed repository or snapshot check allows only reject. A failed rule or a missing verdict also offers a later retest. |
| Keeping a prompt edit against its verdict requires confirming a warning and writing a reason (HTML 404–408). | `prompt_loop/result.py:173–189,235–248,295–333` (`_warning_lines`, `_page`, `create_app.choice`); ADR-0051, lines 50–82. | The server requires the confirmation and a non-blank reason before it records the decision. |
| Station 9 picture: changed prompt, arrow to the service, and a line back to the start (HTML 415). | HTML 416–420. | One highlighted line, one service shape and a return arrow. |
| A kept prompt edit stays in the file. A deploy puts it in service for the next questions (HTML 413, 423). | `prompt_loop/result.py:321–333` (`create_app.choice`); `Dockerfile:12–14`; `docs/prompt-loop.md:1429–1443`. | Acceptance records a choice. The service uses the new text when a build that includes it is deployed. |
| Rejecting a prompt edit after the retest restores the old text and saves the reason (HTML 424). | `prompt_loop/result.py:254–266,327–333` (`_restore`, `create_app.choice`); `prompt_loop/history.py:430–446` (`undo_edit`). | The old prompt text and snapshots return. The history file gets a `rejected` row with the reason field. |
| The history file records every prompt change, one row for each step, and any change can be read back or undone (HTML 425). | `prompt_loop/history.py:200–228,262–283,322–362,479–493` (`check_chain`, `append_row`, `replay`, `_revert`); `docs/prompt-loop.md:1478–1488,1528–1534`; ADR-0043, lines 55–56. | **Doesn't hold.** The file adds a row for each recorded event. Steps such as grading save their own files. The revert command applies to an accepted prompt edit or a recorded manual change whose text still matches. |
| Controls beneath the loop and the explanation box: Play, Pause, Back and Continue (HTML 216–219). | `site/css/prompt-loop.css:322–350` (`.ring-controls`, `.ring-play`); `site/js/prompt-loop.js:201–250,284–288` (`moveOn`, `pause`, `start`, click handlers and `IntersectionObserver` in `runLoop`). | Three buttons. The first shows Pause while playing and Play while paused. Playback also stops when the loop and its explanation box leave view. |

Proposed wording:

- **HTML 191:** “The prompt loop runs in passes. This picture follows nine steps from a customer’s
  question to a deploy. A pass can stop before it reaches the last step.”
- **HTML 260:** “DeployDesk runs as a service that answers support questions. In production,
  those are customers’ questions.”
- **HTML 276:** “The prompt loop reads completed requests from the log. It keeps the question,
  answer, chunks and account look-ups together as a saved answer when the evidence is present.”
- **HTML 311:** “The judge model can be wrong. To avoid a paid model call about a false alarm,
  Human Eval checks each failure that can go to the proposer model.”
- **HTML 425:** “The history file records changes to DeployDesk’s prompt files and the decisions
  about them. Each record adds a row. A kept prompt edit can be undone if its text still matches.”

### Two illustrations about the retest

| Statement | Where it holds | Value on today's data |
| --- | --- | --- |
| Three groups have answers without and with the prompt edit (HTML 436–437). | `prompt_loop/retest.py:420–465` (`run_retest`); pass report lines 107–114. | The illustration shows a completed retest. This retest asked the target and held-out questions on both sides and reused the frozen questions' before-run. |
| Three answers on each side mean “a fix or a break isn’t down to luck” (HTML 438). | Project owner, 2026-11-30 proofread. `prompt_loop/retest.py:46–49,145–160,346–361,420–465` (`REPEATS`, `PASS_COUNT`, `evaluate_rules`, `_graded`, `run_retest`). | **Doesn't hold** as a guarantee about luck. The owner gave the reason. The reference run at lines 17–18 and 63–71 shows variation in repeated answers. The pass report at lines 128–130 shows mixed grades on a held-out question. ADR-0049, lines 33–38 and 159–162, gives the same rationale for the reference run. That evidence supports repeating answers. The code counts a majority of 3, which can still vary. The repository records the target and held-out rule, and the owner supplied its reason. |
| Target picture: one target, a prompt and three answers above a changed prompt and three answers (HTML 442). | HTML 443–447. | Three same-centre circles form the target. Each prompt row has three answer circles. The lower prompt has one changed line. |
| Each target question gets 3 answers on each side, graded by the judge model. At least 2 must pass (HTML 449–450). | `prompt_loop/retest.py:46–49,124–160,346–361,420–452` (`REPEATS`, `PASS_COUNT`, `_passing`, `evaluate_rules`, `_graded`, `run_retest`); pass report lines 107–108, 123–128. | The worked example has 3 grades on each side, with 0 and 3 passes. |
| Held-out picture: six fenced squares and two rows of three answers beside the prompts (HTML 453). | HTML 454–460. | Six squares, one dashed rectangle, and three answer circles on each side. The lower prompt has one changed line. |
| The 6 held-out questions are asked and graded 3 times on each side (HTML 462–463). | `prompt_loop/retest.py:46–49,145–156,346–361,420–452` (`REPEATS`, `PASS_COUNT`, `evaluate_rules`, `_graded`, `run_retest`); row 22, `question_ids`; pass report lines 107–108, 123–130. | Six questions gives 18 answers on each side. The same 2-of-3 threshold applies. |
| Frozen questions picture: a ticked list, one answer per prompt and one dashed circle for a retry (HTML 466). | HTML 467–473. | The list has three drawn ticks. Each prompt has one answer circle. The dashed circle is next to the lower answer. |
| The frozen 53 eval questions have answer keys and the question set never changes (HTML 475–476). | Frozen questions lines 1–53; `evals/datasets/README.md:11–20`; reference run lines 8–16, 27. | There are 53 question records with answer keys. Their checked SHA-256 matches row 26, `dataset_sha256`. |
| One answer on each side, plus one more for a question that starts failing (HTML 478–479). | `prompt_loop/retest.py:420–463` (`run_retest`); `docs/prompt-loop.md:1160–1171`; pass report lines 110–114. | The comparison has 53 answers on each side. The before-run was reused. One question had a retry. |
| Code checks compare each answer with its answer key and call no model (HTML 480). | `src/deploydesk/offline/eval.py:1360–1405` (`score_checks`, `_grade_case`); `prompt_loop/retest.py:230–234,335–343` (`_comparison_scores`, `_scored`); `docs/prompt-loop.md:1167–1171`. | Four checks read the answer key. The other check requires each cited document to have come from search, and checks whether an answer without a handoff has citations. |
| The reference run is 3 earlier runs. A qualifying saved run can be reused (HTML 482). | `prompt_loop/retest.py:195–227,420–428` (`reusable_comparison`, `run_retest`); reference run lines 3–10, 39–45; pass report lines 110–114. | The reference run has 3 runs. Reuse takes one qualifying run for all 53 questions. This retest reused a copy of run 1. |
| Three rules give the verdict. “Passed” requires all three (HTML 489–491). | `prompt_loop/retest.py:141–163` (`evaluate_rules`); `docs/prompt-loop.md:1197–1219`. | All three must hold for a passed verdict. Missing grades or no target question that repeats its failure can leave the retest without a verdict. |
| Rule 1 picture: crossed dot, arrow, filled dot (HTML 495). | HTML 496–498. | One crossed and one filled dot, in that order. |
| Rule 1 requires fixing more than half of the target questions that failed without the prompt edit (HTML 500–502). | `prompt_loop/retest.py:148–160` (`evaluate_rules`); pass report lines 116–124. | Fixed means the question went from at most 1 of 3 answers passing to at least 2 of 3. |
| Rule 2 picture: filled dot, arrow, crossed dot and stop sign (HTML 505). | HTML 506–509. | One filled dot and one crossed dot before the stop sign. |
| Rule 2 allows no held-out question to go from passing to failing (HTML 511–512). | `prompt_loop/retest.py:148–160` (`evaluate_rules`); pass report lines 118–124. | A question that drops from at least 2 to at most 1 of 3 breaks rule 2. |
| Rule 3 picture: filled dot, arrow, two crossed dots and stop sign (HTML 515). | HTML 516–520. | One filled dot and two crossed dots before the stop sign. |
| Rule 3 checks the frozen 53 eval questions for a new failure, and tries a new failure once more because a single failure can be chance (HTML 522–524). | `prompt_loop/retest.py:157–163,458–465` (`evaluate_rules`, `run_retest`); ADR-0043, lines 118–127; `docs/prompt-loop.md:1163–1165,1205–1210`. | Only a question that passed before and fails both with the prompt edit and on its retry breaks rule 3. |

Proposed wording:

- **HTML 438:** “DeployDesk can answer the same question differently each time. The retest
  asks each target and held-out question 3 times on each side. A single answer can’t decide
  the result on its own.”

### The prompt loop on one pass — steps 1 to 5

| Statement | Where it holds | Value on today's data |
| --- | --- | --- |
| The worked example shows steps 1 to 8, on the pass that kept a prompt edit on 2026-11-15 (HTML 532–533). | Pass report lines 13–29, 57–75, 157–164; rows 20–27, `recorded_at`, and row 27, `change_id`, `kind`. | The example ends with accepting `change-0003`. Its “Real data” tags give the pass date, including the figure that compares it with earlier answers. |
| Steps 1 and 2 asked 18 questions directly, 3 times each, for 54 saved answers (HTML 536–537). | Pass report lines 38–39, 57–61; fresh questions lines 1–18; `prompt_loop/answer.py:129–164` (`write_answers`); saved answers lines 1–54. | The original answers file contains 3 answers per question. Its source is `eval`. The pass used `make loop-answer`, without reading a service log. |
| “Illustration” and a question file stood in for customers' questions (HTML 541–542). | `docs/prompt-loop.md:32–37`; pass report lines 38–39. | The illustration represents the 18 inputs. It does not show real traffic. |
| Picture: a speech bubble containing 18 (HTML 546). | HTML 547; fresh questions lines 1–18. | The SVG prints 18 inside one speech bubble. |
| DeployDesk has no real customers. The 18 questions were written as fresh questions, aimed at kinds of mistakes seen before (HTML 549–551). | `docs/prompt-loop.md:32–37`; `dev/milestones/milestone-06-ring5-answer-review.md:106–125`; fresh questions lines 1–18, `defect_class`. | The guide says the repository has no customers. The task asked for new questions covering defect classes drawn from past mistakes. Every question has one tag. |
| Picture: a dashed outline where an answer key would be, with a question mark (HTML 554). | HTML 555; `site/css/deep-dive.css:318–323` (`.pict .faint`). | One dashed rectangle and one question mark. |
| These 18 questions have no answer keys, as with customer questions. The judge model graded their saved answers (HTML 557–558). | Fresh questions lines 1–18; `docs/prompt-loop.md:671–676`; pass report lines 38, 57–61. | Each input holds an id, a defect tag and a question. The pass used the judge model on the saved answers. |
| Step 3 graded each saved answer on 2026-11-15 (HTML 565, 569). | Pass report lines 13–20, 57–61; saved grades lines 1–54. | All 54 rows hold completed grades. |
| Of 54 saved answers, the judge model passed 52 and failed 2 (HTML 570). | Pass report lines 19–20, 60–61, 79–84; saved grades lines 32 and 50; `src/deploydesk/offline/judge.py:75–92` (`judge_failure_kinds`). | Counts from the 54 completed grades match. Only those two rows have a failed check. |
| A column is one of 18 questions. A dot is one of its 3 saved answers. A filled dot passed (HTML 571). | Fresh questions lines 1–18; pass report lines 38, 60–61; HTML 574–576. | The columns follow the question file. Dot position runs by attempt from top to bottom. |
| Picture: three rows of 18 dots, with crosses on the second and third dots in column 14 (HTML 573). | HTML 574–576; fresh questions line 14; saved grades lines 14, 32, 50. | There are 18 dots at each of y=9, 25 and 41. The two crosses sit at x=217 in the second and third rows. The fourteenth column's grade order is pass, fail, fail. |
| Legend: filled dots passed and crossed dots failed (HTML 578–580). | HTML 574–580; saved grades lines 14, 32, 50. | The legend matches the two SVG marks and the saved grades. |
| Answer model: Claude Sonnet 5.5 (HTML 583). | Pass report line 40; row 26, `answer_model`; saved answers lines 1–54, `answer_model`. | `claude-sonnet-5-5`. |
| Judge model: Claude Opus 5.5 (HTML 584). | Pass report line 41; rows 20, 21 and 26, `judge_model`; saved grades lines 1–54, `judge_model`. | `claude-opus-5-5`. |
| Answer review: off (HTML 585). | Pass report line 44; `prompt_loop/answer.py:75–79` (`main`); saved answers lines 1–54. | No saved answer records a call to the answer-review model. |
| “Read this picture as a table” and the saved grades table (HTML 587–597). | Pass report lines 38, 60–61; HTML 587–599. | The control opens a table with 18 questions, 3 answers per question, 54 saved answers, 52 passes and 2 failures. |
| Both failures were answers to one question (HTML 605–606). | Pass report lines 19–20, 79–84; rows 20 and 21, `question_id`, `answer_index`. | Both failures belong to `fresh_14`, at positions 31 and 49 in the zero-based saved answers file. |
| Quote about renewal reimbursement and manual balance transfers (HTML 608). | Fresh questions line 14, `question`; saved answers lines 14, 32, 50. | Exact wording and punctuation, including the seven-day window and the renewal captured three days earlier. |
| Picture: a page joined to a billing specialist (HTML 611). | HTML 612–614. | One written page joins one figure by a line. |
| DeployDesk handed the question off (HTML 616–617). | Pass report lines 79–84; saved answers lines 14, 32, 50, `answer.needs_escalation`. | All three answers carried the handoff flag. The page describes the two that the judge model failed. |
| Picture: a page joined to a billing specialist, with a cross over the join (HTML 620). | HTML 621–623. | The cross covers the line joining the figures. |
| The second and third answers failed for an unneeded handoff. The quoted reason calls this “an informational billing-policy question that the active policy fully answers” (HTML 625–626). | Pass report lines 79–84; saved grades lines 32 and 50, `escalation_direction`, `reason`. | Both grades record an unneeded handoff. The exact quotation occurs in the third answer's grade, line 50. The judge model accepted the first answer's handoff. |
| Human Eval marked the two failures real (HTML 633, 637–638). | Rows 20 and 21, `kind`, `real`, `answer_index`, `recorded_at`; pass report lines 79–84. | Both `problem_decision` rows say `real: true`, on 2026-11-15. |
| Yes is chosen for the second answer (HTML 642–643). | Row 20, `answer_index`, `real`; saved grades line 32; `prompt_loop/review.py:133–138` (`_card`). | Position 31 is the second answer to this question. The real page labels the choices “Yes, the problem is real” and “No, it's a false alarm”. |
| Yes is chosen for the third answer (HTML 646–647). | Row 21, `answer_index`, `real`; saved grades line 50; `prompt_loop/review.py:133–138` (`_card`). | Position 49 is the third answer to this question. The site shows the saved yes choice. |
| Step 5 held out 6 of 18 questions. The question with 2 failed answers could not be drawn (HTML 654, 658–660). | Row 22, `question_ids`, `seed`; fresh questions lines 1–18; pass report lines 60–63, 88–89; `prompt_loop/split.py:51–70` (`split_questions`). | With seed 54, six of the 17 eligible questions were drawn. `fresh_14` was excluded because it had a failure. |
| Picture: 18 squares, six held out, and the fourteenth crossed out (HTML 662). | HTML 663; row 22, `question_ids`; fresh questions lines 5, 8, 9, 13, 14, 16, 18. | The highlighted squares are 5, 8, 9, 13, 16 and 18 in question-file order. Square 14 is crossed out. |
| Legend: held-out question, the question with 2 failed answers, or another question (HTML 665–668). | HTML 663, 666–668; row 22, `question_ids`; pass report lines 79–89. | Gold marks the six drawn questions, a cross marks the one excluded question and the other 11 have neither mark. |
| Held-out questions drawn: 6 (HTML 670). | Row 22, `question_ids`. | The list contains 6 ids. |
| “Read this picture as a table” opens the draw table (HTML 672–679). | Row 22, `question_ids`, and HTML 677 for its marked value; pass report lines 38, 60–63, 79–89. | The table gives 6 held out, 1 with failed answers and 11 others. The counts add up to 18. |

### The prompt loop on one pass — step 6

| Statement | Where it holds | Value on today's data |
| --- | --- | --- |
| The proposer model suggested one prompt edit, then the prompt edit review page asked whether to try it (HTML 687). | Rows 23 and 24, `kind`, `change_id`; pass report lines 21–22, 64–65; `prompt_loop/review.py:338–385` (`create_app.edits_page`, `create_app.fix`). | The pass records one suggestion. The second review page took its decision. |
| Claude Opus 5.5 served as proposer model and judge model (HTML 688). | Pass report lines 41–42; `2026-11-15T181958.189408Z-proposals.jsonl:1`, `proposer_model`; saved grades lines 1–54, `judge_model`. | Both used `claude-opus-5-5`. |
| The draft prompt kept a rule and gained one sentence directly after it (HTML 692–694, 698). | Rows 23 and 25, `file`, `old_text`, `new_text`; pass report lines 91–105. | The new text starts with the whole old text and adds one space and one sentence in `answer_draft.txt`. |
| “The rule already there, described” says to hand off when the context does not cover the question and to avoid guessing (HTML 699–700). | Row 23, `old_text`; `src/deploydesk/prompts/answer_draft.txt:2`. | The description faithfully renders “set needs_escalation=true” as hand off. |
| The entire added sentence is quoted (HTML 701–702). | Rows 23 and 25, `new_text` after the unchanged rule; pass report lines 97–101. | The quote matches every word and punctuation mark, from “If the context says” to “for that reason alone.” |
| In the draft prompt, “the context” means the chunks that the answer model gets (HTML 704–705). | `src/deploydesk/answer.py:341–348,379–390` (`_build_prompt`, `_format_context`); `src/deploydesk/prompts/answer_draft.txt:2–25`; pass report lines 91–95. | The prompt puts chunks into its context block and account look-ups into their own block. |
| “Escalate” means hand off (HTML 706). | Pass report lines 79–84, 91–101; `src/deploydesk/prompts/answer_draft.txt:2`; `docs/prompt-loop.md:1167–1169`. | The term refers to saying a billing specialist must answer. The suggested sentence keeps the existing handoff rule. |
| The single target is the question with 2 failed answers (HTML 712–714). | Row 23, `targets`; rows 20 and 21, `question_id`; fresh questions line 14; pass report lines 19–22. | `targets` has 1 item, `fresh_14`. Both failed answers belong to it. |
| The proposer model's reason is described as treating a replaced archived option as a gap and handing off (HTML 717–718). | Row 23, `reason`; pass report lines 91–95. | Faithful summary of the proposer model's diagnosis. Its reason specifies manual balance transfers and ties the handoff to the existing coverage rule. |
| The added rule applies only to archived options (HTML 721–722). | Row 23, `new_text`, `reason`; pass report lines 97–105. | It applies when the supplied context says current policy replaced an archived or former policy and the current policy does not offer that option. |
| The prompt edit was approved. Approve is chosen and Reject is offered (HTML 729–735). | Row 24, `approved`, `recorded_at`; pass report lines 64–65, 103–105; `prompt_loop/review.py:222–231,351–385` (`_fix_card`, `create_app.fix`). | `approved: true` on 2026-11-15. The prompt edit review page uses the question “Is this prompt edit right?” |

### The prompt loop on one pass — step 7, target and held-out questions

| Statement | Where it holds | Value on today's data |
| --- | --- | --- |
| The retest measured the prompt edit on 2026-11-15 (HTML 742, 746). | Rows 25 and 26, `kind`, `recorded_at`, `prompt_version_before`, `prompt_version_after`; pass report lines 43, 107–114. | The prompt version changed from `cac57924d08b` to `cebc4c01a272` for the retest. |
| The target question was fixed and no held-out question started failing. A filled dot is one passing answer (HTML 747–748). | Row 26, `fixed`, `started_failing`; pass report lines 123–134; HTML 753–790. | The retest fixed 1 target question and recorded 0 new held-out failures. Each side shows 3 dots per question. |
| Target asks what current support can explain about two archived options. Without 0 of 3, with 3 of 3, fixed (HTML 752–755). | Fresh questions line 14; row 26, `targets.fresh_14.before`, `targets.fresh_14.after`, `targets.fresh_14.status`; pass report line 128. | The two options are renewal reimbursement and manual balance transfers. Three crosses become three filled dots. |
| Held-out question 1 asks about downloading an invoice PDF when its record says two things. Without 2 of 3, with 3 of 3, still passing (HTML 758–761). | Fresh questions line 5; row 22, `question_ids[0]`; row 26, `held_out.fresh_05.before`, `held_out.fresh_05.after`, `held_out.fresh_05.status`; pass report line 129. | Faithful. The record says the PDF is downloadable while the invoice is marked unfinalized. The saved grades and dots show pass, pass, fail, then three passes. |
| Held-out question 2 asks why a tax identifier may be pending and where an owner uploads a tax exemption certificate. Both sides 3 of 3 (HTML 764–767). | Fresh questions line 16; row 22, `question_ids[1]`; row 26, `held_out.fresh_16.before`, `held_out.fresh_16.after`, `held_out.fresh_16.status`; pass report line 130. | Faithful. It asks for information and requests no approval. Each side has three filled dots. |
| Held-out question 3 asks how long a cash refund takes after removing seats. Both sides 3 of 3 (HTML 770–773). | Fresh questions line 9; row 22, `question_ids[2]`; row 26, `held_out.fresh_09.before`, `held_out.fresh_09.after`, `held_out.fresh_09.status`; pass report line 130. | Faithful to what it asks. The question assumes there is an automatic cash refund. Each side has three filled dots. |
| Held-out question 4 asks whether an owner can replace the billing address on a finalized invoice. Both sides 3 of 3 (HTML 776–779). | Fresh questions line 18; row 22, `question_ids[3]`; row 26, `held_out.fresh_18.before`, `held_out.fresh_18.after`, `held_out.fresh_18.status`; pass report line 130. | Faithful. It asks whether the owner can correct the spelling without help. Each side has three filled dots. |
| Held-out question 5 asks whether to export tickets before cancelling. Both sides 3 of 3 (HTML 782–785). | Fresh questions line 8; row 22, `question_ids[4]`; row 26, `held_out.fresh_08.before`, `held_out.fresh_08.after`, `held_out.fresh_08.status`; pass report line 130. | Faithful. The question assumes tickets disappear immediately on cancellation. Each side has three filled dots. |
| Held-out question 6 asks what still applies from an old help page's first-payment advice. Both sides 3 of 3 (HTML 788–791). | Fresh questions line 13; row 22, `question_ids[5]`; row 26, `held_out.fresh_13.before`, `held_out.fresh_13.after`, `held_out.fresh_13.status`; pass report line 130. | Faithful. The old advice gives a window and a ticket limit for reimbursement. Each side has three filled dots. |
| “Read this picture as a table” opens the table of judge model passes out of 3 (HTML 795–799). | `prompt_loop/retest.py:46–49,145–152` (`REPEATS`, `PASS_COUNT`, `evaluate_rules`); HTML 794–808. | The counts and statuses in the table agree with the seven rows above. |
| Table: the target question fixed, 0 to 3 (HTML 800). | Row 26, `targets.fresh_14.before`, `targets.fresh_14.after`, `targets.fresh_14.status`. | 0 and 3. |
| Table: held-out question 1 still passing, 2 to 3 (HTML 801). | Row 26, `held_out.fresh_05.before`, `held_out.fresh_05.after`, `held_out.fresh_05.status`. | 2 and 3. |
| Table: held-out question 2 still passing, 3 to 3 (HTML 802). | Row 26, `held_out.fresh_16.before`, `held_out.fresh_16.after`, `held_out.fresh_16.status`. | 3 and 3. |
| Table: held-out question 3 still passing, 3 to 3 (HTML 803). | Row 26, `held_out.fresh_09.before`, `held_out.fresh_09.after`, `held_out.fresh_09.status`. | 3 and 3. |
| Table: held-out question 4 still passing, 3 to 3 (HTML 804). | Row 26, `held_out.fresh_18.before`, `held_out.fresh_18.after`, `held_out.fresh_18.status`. | 3 and 3. |
| Table: held-out question 5 still passing, 3 to 3 (HTML 805). | Row 26, `held_out.fresh_08.before`, `held_out.fresh_08.after`, `held_out.fresh_08.status`. | 3 and 3. |
| Table: held-out question 6 still passing, 3 to 3 (HTML 806). | Row 26, `held_out.fresh_13.before`, `held_out.fresh_13.after`, `held_out.fresh_13.status`. | 3 and 3. |

### The prompt loop on one pass — step 7, the frozen questions and the verdict

| Statement | Where it holds | Value on today's data |
| --- | --- | --- |
| The frozen 53 eval questions had 51 passes on each side, with different questions passing (HTML 814–815). | Row 26, `comparison.before_passes`, `comparison.after_passes`, `comparison.changed`; pass report line 131; frozen questions lines 1–53. | 51 of 53 on each side. The two changed results are in opposite directions. |
| Each dot is one question in the same position in both drawings. The before answers came from reference run 1 (HTML 816). | HTML 822–839; row 26, `comparison.reused`, `comparison.before_run`; pass report lines 110–114, 153–155; reference run line 43. | The dots follow question-file order. The earlier saved copy and the original run 1 file are byte for byte the same as the retest's before file. |
| Before picture: 53 dots in rows of ten, 51 filled, 2 crossed. Two dots “sit on a marked square” (HTML 821). | HTML 822–827; row 26, `comparison.before_passes`, `comparison.changed`; frozen questions lines 14, 29–30. | **Doesn't hold.** The counts match. Five rows show 10 dots and the sixth shows 3. Each of the two changed dots sits on its own square. Dot 14 is crossed, dot 29 is filled, and unmarked dot 30 is crossed. |
| Questions that passed without the prompt edit: 51 of 53 (HTML 829). | Row 26, `comparison.before_passes`; frozen questions lines 1–53; pass report line 131. | 51. |
| After picture: the same 53 dots, 51 filled, 2 crossed. The two marked squares swap results (HTML 833). | HTML 834–839; row 26, `comparison.after_passes`, `comparison.changed`; frozen questions lines 14, 29–30. | Dot 14 fills. Dot 29 gets a cross. Dot 30 stays crossed. All three are in the same places as in the before drawing. |
| Questions that passed with the prompt edit: 51 of 53 (HTML 841). | Row 26, `comparison.after_passes`; frozen questions lines 1–53; pass report line 131. | 51. |
| Legend: passed all code checks, failed a code check, or changed result (HTML 844–847). | HTML 822–839, 845–847; `src/deploydesk/offline/eval.py:1360–1405` (`score_checks`, `_grade_case`). | Filled dots pass. A cross marks a failure. A gold square marks a changed result. |
| “Read this picture as a table” opens the two-side comparison (HTML 850–853). | HTML 849–862; row 26, `comparison`. | The table totals match the drawings and the saved comparison files. |
| Table: passed without the prompt edit, 51 (HTML 855). | Row 26, `comparison.before_passes`. | 51. |
| Table: passed with the prompt edit, 51 (HTML 856). | Row 26, `comparison.after_passes`. | 51. |
| Table: passed both times, 50 (HTML 857). | Row 26, `comparison.before_passes` minus the 1 question at `comparison.changed.tool_signed_order`; `comparison-before.jsonl` and `comparison-after.jsonl`, lines 1–53. | 50. |
| Table: failed both times, 1 (HTML 858). | `comparison-before.jsonl:30` and `comparison-after.jsonl:30`, `passed`; frozen questions line 30; pass report line 131. | `tool_invoice_duplicate` failed on both sides. |
| Table: passed before and failed after, 1 (HTML 859). | Row 26, `comparison.changed.tool_signed_order.before`, `comparison.changed.tool_signed_order.after`; pass report lines 131, 135–139. | One, `tool_signed_order`. |
| Table: failed before and passed after, 1 (HTML 860). | Row 26, `comparison.changed.ans_plan_features.before`, `comparison.changed.ans_plan_features.after`; pass report lines 131, 140. | One, `ans_plan_features`. |
| Two frozen questions changed result. The one that started failing got a retry under rule 3 (HTML 868–870). | Row 26, `comparison.changed`, `failed_twice`; `prompt_loop/retest.py:458–465` (`run_retest`); pass report lines 131–140. | One retry, for `tool_signed_order`. |
| Quote about a signed order form, with the customer's id left out at “[…]” (HTML 874–876). | Frozen questions line 29, `question`; pass report lines 135–139. | Restoring `cus_globex` at “[…]” gives the exact question, including capital letters and punctuation. The note identifies what was omitted. |
| The signed order question expects no handoff because it asks for a fact (HTML 877). | Frozen questions line 29, `expects_escalation`; pass report lines 135–139; reference run lines 73–77. | The answer key expects the subscription look-up and no handoff. The report explains the distinction between asking about a contract and asking to change it. |
| DeployDesk answered yes and handed off both times with the prompt edit (HTML 878). | `comparison-after.jsonl:29` and `comparison-retry.jsonl:1`, `answer_text`, `needs_escalation`, `escalation_error`; pass report lines 135–139. | Both answers say yes and both record an unneeded handoff. |
| The signed order question passed 0 of 2 with the prompt edit, including the retry (HTML 879). | Row 26, `comparison.changed.tool_signed_order.after`, `comparison.changed.tool_signed_order.retry`. | Two failed answers and two crossed dots. |
| Quote: “Which plan includes SLA tracking and audit logs?” (HTML 882–883). | Frozen questions line 14, `question`; reference run line 71. | Exact text and punctuation. |
| The SLA question expects no handoff. It was handed off before and answered after (HTML 884). | Frozen questions line 14, `expects_escalation`; `comparison-before.jsonl:14` and `comparison-after.jsonl:14`, `needs_escalation`; pass report line 140. | The before answer flagged a handoff. The after answer did not. |
| The SLA question passed 1 of 1 with the prompt edit (HTML 885). | Row 26, `comparison.changed.ans_plan_features.after`, `comparison.changed.ans_plan_features.retry`. | One pass and one filled dot. There was no retry. |
| Rule 1 held. One target failed before, and one was fixed (HTML 892–896). | Row 26, `reproduced`, `fixed`, `rules.1`; pass report lines 128, 133–134. | 1 reproduced and 1 fixed. |
| Rule 2 held. Zero held-out questions started failing (HTML 897). | Row 26, `started_failing`, `rules.2`; pass report lines 129–134. | The list is empty. |
| Rule 3 broke. One frozen question started failing and failed again (HTML 898). | Row 26, `failed_twice`, `rules.3`; pass report lines 135–139. | The list has one question. |
| Rules 1 and 2 held. Rule 3 broke. The verdict was “failed” (HTML 900). | Row 26, `rules.1`, `rules.2`, `rules.3`, `verdict`; pass report lines 23–28, 133–139. | True, true, false. Verdict: failed. |
| The retest cost $2.51 in model calls (HTML 901). | Row 26, `cost.total`; pass report lines 66, 69–71. | The saved $2.506527 rounds to $2.51. |
| The whole pass cost $5.45 (HTML 901). | Pass report lines 31, 57–71, 39–42; saved answers, saved grades and saved proposal, `usage`; row 26, `cost.total`. | Repricing the saved token counts gives $0.915782 for answers, $1.954285 for grading and $0.071960 for proposing. The total including the retest is $5.448554. |

Proposed wording:

- **HTML 821 text alternative:** “53 dots in five rows of ten and one row of three. Filled dots:
  51. Crossed-out dots: 2. Two squares each mark one dot. One marked dot is crossed out and the
  other is filled.”

### The prompt loop on one pass — the reference run and step 8

| Statement | Where it holds | Value on today's data |
| --- | --- | --- |
| Both changed questions sometimes failed without the prompt edit. The reference run answered each 3 times on 2026-11-05 (HTML 906–908). | Reference run lines 8–18, 43–45, 63–71; pass report lines 145–155. | Each question passed at least once and failed at least once in the three runs. All three used the earlier prompt version. |
| The signed order question passed the first run, then had unneeded handoffs twice. Reference run: 1 of 3. With the prompt edit: 0 of 2 (HTML 912–914). | Reference run lines 63–71; pass report lines 135–139, 148–150; row 26, `comparison.changed.tool_signed_order.after`, `comparison.changed.tool_signed_order.retry`. | Dots in run order read pass, fail, fail. The retest's two dots are both crossed out. |
| The SLA question had an unneeded handoff first, then passed twice. Reference run: 2 of 3. With the prompt edit: 1 of 1 (HTML 917–919). | Reference run lines 63–71; pass report lines 140, 148–151; row 26, `comparison.changed.ans_plan_features.after`, `comparison.changed.ans_plan_features.retry`. | Dots in run order read fail, pass, pass. The retest has one filled dot. |
| The before answers came from reference run 1. The signed order question passed and the SLA question failed in that run (HTML 922). | Pass report lines 110–114, 148–155; reference run lines 43, 69–71; row 26, `comparison.before_run`, `comparison.reused`, `comparison.changed`. | Run 1 matches the retest before file by SHA-256. The saved results confirm the two directions. |
| “Read this picture as a table” opens the two questions' comparison table (HTML 924–927). | HTML 923–936; reference run lines 67–71; pass report lines 135–155. | Two question columns, with three reference runs, the retest and its retry. |
| Table: reference run 1 (HTML 929). | Reference run lines 43, 63–71; pass report lines 148–151. | Signed order passed. SLA had an unneeded handoff. |
| Table: reference run 2 (HTML 930). | Reference run lines 44, 63–71; pass report lines 148–151. | Signed order had an unneeded handoff. SLA passed. |
| Table: reference run 3 (HTML 931). | Reference run lines 45, 63–71; pass report lines 148–151. | Signed order had an unneeded handoff. SLA passed. |
| Table: with the prompt edit (HTML 932). | `comparison-after.jsonl:14,29`, `passed`, `escalation_error`; pass report lines 135–140. | Signed order had an unneeded handoff. SLA passed. |
| Table: answered once more (HTML 933). | `comparison-retry.jsonl:1`, `case_id`, `escalation_error`; row 26, `comparison.changed.tool_signed_order.retry`, `comparison.changed.ans_plan_features.retry`. | Signed order had an unneeded handoff. SLA has no retry. |
| The prompt edit approval page kept the prompt edit against the verdict (HTML 941, 945–946). | Row 27, `kind`, `against_verdict`, `recorded_at`; pass report lines 157–164; `prompt_loop/result.py:290–333` (`create_app.page`, `create_app.choice`). | The owner accepted on 2026-11-15 with `against_verdict: true`. The third review page took the choice. |
| The warning named rule 3 and the question that started failing. It was confirmed (HTML 951–962). | Pass report lines 157–158; rows 26 and 27, `rules.3`, `failed_twice`, `verdict`, `against_verdict`; `prompt_loop/result.py:173–189,240–245,315–330` (`_warning_lines`, `_page`, `create_app.choice`). | The verdict was failed. The warning named rule 3 and `tool_signed_order`. The server requires confirmation before it can record this choice. |
| The recorded reason is quoted, with the question's name omitted at “[…]” (HTML 968–973). | Row 27, `reason`; pass report lines 157–164. | The omitted text is `"tool_signed_order"`, including both quotation marks. Inserting that text restores the exact record. The note correctly describes the omission. The quote is the owner's reason. The report at lines 183–187 says the evidence cannot establish whether the prompt edit made that question fail more often. |
| The approval figure repeats the retest counts (HTML 979–980). | Row 26, `fixed`, `reproduced`, `started_failing`, `held_out`, `failed_twice`, `comparison`; `prompt_loop/result.py:146–169,202–227` (`_summary_lines`, `_page`). | The figure presents a selection of the recorded counts. The review page shows the detailed evidence for those counts. |
| Target questions fixed: 1 of 1 (HTML 984). | Row 26, `fixed`, `reproduced`. | 1 of 1. |
| Held-out questions that started failing: 0 of 6 (HTML 985). | Row 26, `started_failing`, `held_out`; row 22, `question_ids`. | An empty list, from 6 held-out questions. |
| Frozen questions passed without the prompt edit: 51 of 53 (HTML 986). | Row 26, `comparison.before_passes`; frozen questions lines 1–53. | 51 of 53. |
| Frozen questions passed with the prompt edit: 51 of 53 (HTML 987). | Row 26, `comparison.after_passes`; frozen questions lines 1–53. | 51 of 53. |
| Frozen questions that started failing and failed again: 1 (HTML 988). | Row 26, `failed_twice`; pass report lines 135–139. | One question, `tool_signed_order`. |
| Frozen questions that started passing: 1 (HTML 989). | Row 26, `comparison.changed.ans_plan_features.before`, `comparison.changed.ans_plan_features.after`; pass report lines 131, 140. | One question, `ans_plan_features`. |

### What can go wrong with a prompt edit

| Statement | Where it holds | Value on today's data |
| --- | --- | --- |
| The last part shows five general failures and responses (HTML 1003–1115). | HTML 1005–1116; `dev/milestones/milestone-12-ring10-recorded-mode.md:964–967`. | All five are tagged “Illustration”. None gives a run's results as measured data. |
| Frozen question picture: in the target row, one failure becomes a pass. In the checklist row, one pass becomes two failures and a stop sign (HTML 1009). | HTML 1010–1019. | Two rows. The target row has a crossed dot then a filled dot. The checklist row has a filled dot, two crossed dots and a stop sign. |
| Fixing target questions while breaking a frozen question yields a failed verdict under rule 3. The prompt edit approval page can reject it (HTML 1006, 1024). | `prompt_loop/retest.py:153–163,458–465` (`evaluate_rules`, `run_retest`); `prompt_loop/result.py:31–42` (`choices`); ADR-0043, lines 118–132. | A previously passing frozen question must fail its retry to break the rule. Reject is available on a failed verdict. |
| Rejection restores old prompt text and saves the reason (HTML 1025). | `prompt_loop/result.py:254–266,327–333` (`_restore`, `create_app.choice`); `prompt_loop/history.py:430–446` (`undo_edit`); `docs/prompt-loop.md:1424–1433`. | The prompt text and snapshots return. The history file gets the rejected choice, with the reason field. |
| Held-out question picture: one failure becomes a pass in the target row. A pass becomes a failure and a stop sign beside six fenced squares (HTML 1033). | HTML 1034–1044. | Two rows, with six squares inside a dashed rectangle in the lower row. The crosses, fills, arrows and sign match the text alternative. |
| A held-out question starts failing. Rule 2 breaks, the verdict fails and the prompt edit can be rejected (HTML 1030, 1049). | `prompt_loop/retest.py:148–163` (`evaluate_rules`); `prompt_loop/result.py:31–42` (`choices`); `docs/prompt-loop.md:1203–1211,1408–1413`. | A slide from at least 2 passes of 3 to at most 1 gives rule 2 a failed result. With grades and a reproduced target, the verdict is failed and reject is available. |
| The proposer model reads a rejected prompt edit's reason on its next call for the same target question (HTML 1050). | `prompt_loop/propose.py:50–74,100–110` (`_rejected_edits`, `_build_prompt`); `docs/prompt-loop.md:1424–1428`; ADR-0043, lines 130–133. | History supplies matching page 2 and page 3 rejection reasons. The model sees the relevant reasons if there is another call with the same target. |
| Repository check picture: one changed prompt line, an arrow, a list with one crossed-out check and a stop sign (HTML 1058). | HTML 1059–1064. | Three checks are drawn. Two carry ticks and one carries a cross. One arrow points from the prompt to the checks. |
| The retest runs the repository checks with the prompt edit in place (HTML 1067). | `prompt_loop/retest.py:310–332,429–450` (`run_check`, `run_retest`); `docs/prompt-loop.md:1266–1274,1318–1324`. | It applies the prompt edit and checks the snapshots, then runs `make check` if the snapshots match. |
| One check rejects a prompt that copies a question id, policy file name, chunk id, customer id or invoice id from DeployDesk's data (HTML 1067–1071). | `tests/test_source_data_literals.py:23–58,61–96,132–164,181–194` (`_ids_from_json`, `_data_literals`, `_data_literal_findings`, `_source_data_literal_findings`, `test_source_reads_names_and_ids_from_data_files`, `test_source_guard_catches_case_id_added_to_template`). | It scans whole names and ids in the packaged prompts and Python source. It reads question ids from question files, policy names and chunk ids from the corpus, and customer and invoice ids from fixture fields ending in `_id`. Its id list requires 4 characters or more. |
| On a repository check failure, the retest saves “failed”, answers no more questions and offers reject only (HTML 1075). | `prompt_loop/retest.py:435–465,491–503` (`run_retest`); `prompt_loop/result.py:31–42,309–311` (`choices`, `create_app.choice`); `docs/prompt-loop.md:1318–1324`. | Before answers can already exist. The gate failure skips the with side and the retry, sets the cause and rules out accepting. |
| The prompt loop may change only DeployDesk's prompt files, so it cannot make such a prompt edit pass (HTML 1076). | `prompt_loop/edit_checks.py:77–123` (`check_edit`); `prompt_loop/result.py:31–42,327–333` (`choices`, `create_app.choice`); `docs/prompt-loop.md:1321–1324,1408–1413`. | The failed prompt edit can only be rejected on this retest. The prompt loop cannot change the gate or its tests to accept it. |
| Shared model picture: one circle and two arrows, to a changed prompt and a ticked page (HTML 1084). | HTML 1085–1088. | One arrow goes up to an altered line and one down to a tick. |
| A prompt edit's mistake could slip past a judge model that also suggested it. Frozen question checks call no model to score the answers (HTML 1081, 1091–1094). | ADR-0043, lines 182–197; pass report lines 47–50; `docs/prompt-loop.md:1176–1194`; `src/deploydesk/offline/eval.py:1360–1405` (`score_checks`, `_grade_case`). | The same model held both roles in this pass. The frozen questions use code to grade search results, citations, account look-ups and handoffs. The code checks can catch those problems without the judge model. |
| Varying result picture: filled, crossed, filled, a dashed divider, then two crossed dots (HTML 1102). | HTML 1103–1108. | Three dots before the divider and two after it. The crosses are on the second, fourth and fifth dots. |
| A question can vary between runs. This can break rule 3 by chance or hide a real break (HTML 1099, 1111). | Reference run lines 17–18, 63–71; pass report lines 145–155, 183–189; `prompt_loop/retest.py:157–160,458–465` (`evaluate_rules`, `run_retest`). | Two questions varied even with the earlier prompt version. A chance failure can recur. If the before answer fails, the rule does not select that question for a retry. |
| A newly failing frozen question is answered once more. It breaks rule 3 only if it fails again (HTML 1114). | `prompt_loop/retest.py:157–163,458–465` (`evaluate_rules`, `run_retest`); `docs/prompt-loop.md:1163–1165,1205–1210`; ADR-0043, lines 118–127. | One retry follows a change from pass to fail. The retry must fail for rule 3 to break. |

## Decisions

On 2026-12-01 Claude Code checked each statement that doesn't hold against the page and the
code. For each one it proposed the smallest change to the page's wording. The person approved
every proposal the same day. Where a change below differs from the proposal under its table, it
keeps more of the wording the person had already approved. Each change stays on its line, so
the HTML line numbers above still hold.

**Changed on the page,** in the same change as this record:
- **HTML 170.** “It gives the answer model the draft that answer review read, and answer
  review's reason.” After a failed citation check, answer review can read a later draft.
- **HTML 191.** “A pass is one round of the loop below, in at most nine steps.” A pass can end
  before step 9, and the worked example ends at step 8.
- **HTML 276.** “It reads the questions from the log, each with its answer, chunks and account
  records. It keeps each one it can use as a saved answer.” The log reader skips the kinds of
  line that `SKIP_KINDS` lists in `prompt_loop/read_logs.py`.
- **HTML 311.** “So each failure that a prompt edit could fix is checked first, …”. A failed
  answer whose handoff code made shows on Human Eval as a flag, with no choice to make.
- **HTML 425.** “The history file records every change to DeployDesk's prompt files, and each
  decision on the way, one row at a time. So every change can be read back, and a kept prompt
  edit can be undone.” The revert command undoes only a kept prompt edit or a recorded hand
  edit.
- **HTML 438.** “…so that no single answer decides a fix or a break.” The reason is the
  person's, from the proofread of 2026-11-30. Three answers make chance less likely to decide a
  result, and don't rule it out.
- **HTML 821.** The text alternative says “Two dots sit on marked squares”. The drawing has one
  square for each of the two dots.

**Kept as they are:**
- **HTML 27.** “How it's tested” stays a link. Every page of the site has the same menu, and
  T15 builds the page at `/testing/` before the site is published.
- **HTML 260.** “answers each one” stays. The box says what the service is for. A request that
  ends in an error is not one of the page's cases, and a decline is still an answer.
