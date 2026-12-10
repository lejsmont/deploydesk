# F4 statement check, 2026-12-10

- **Code checked.** HEAD was `be5c37b`. The two diffs cover the working tree against `afff038` and the code and milestone decisions from `d163adc` to `afff038`. The two new browser plant files are included.
- **Site, docs and browser check diff.** SHA-256 `52a6daab768b2b30f27e8e8591409a908f9922891b8b5bcc43fbb678396ca39e`.
- **F4 code and decisions diff.** SHA-256 `590418c51d4da15d7ca90591f2dec320f24d4cc1a480f196233e31fb58e9c39e`.
- **Browser plant files.** HTML SHA-256 `c1ab0a2151928a35242cf9c8f0c1000d8eb6edad3712cafcff7ec686ccd2d2c5`. Script SHA-256 `021e9546fe7d087060270337bfb1079089c003c73a796e1d67a74347c3bd2154`.
- **Statements checked.** Rows: 131. Changed statements: 130. Unchanged statement checked for context: 1. Findings: 11.

A statement can rely on a rule stated nearby. The rule on the Plan page names the two kinds of id. Its plural wording works for all 11 listed words.

## `.gitignore`

| Statement | Where it holds | Value on today’s data |
| --- | --- | --- |
| `.gitignore:14` A stand-in run is free to repeat, so its report is a working file. | `src/deploydesk/offline/eval.py:90,1309–1316` `.gitignore:15` | With answer review off, both F4 stand-in runs cost $0. Git ignores ordinary new reports for these runs. |
| `.gitignore:14` A task that keeps one as evidence adds it with git add -f. | `.gitignore:15` `evals/reports/2026-11-22T150915.266743Z.md:1` | A new report with the ordinary timestamp needs a forced add. Eight reports with matching names are already tracked. |
| `.gitignore:15` `evals/reports/*T??????.??????Z.md` | `src/deploydesk/offline/eval.py:1139–1147` | Git matched a plain timestamp and left the `-live` and `-2` names outside this rule. |

## `LEARNINGS.md`

| Statement | Where it holds | Value on today’s data |
| --- | --- | --- |
| `LEARNINGS.md:4151` A look-up word counts only as a whole word. | `src/deploydesk/tools.py:68–86` | The pattern checks both ends of each form. The body of this entry gives the plural rule. |
| `LEARNINGS.md:4153–4154` “Does cus_acme get a discount on airplanes?” got a subscription look-up, because the planner looked for “plan” anywhere in the question. | `d163adc:src/deploydesk/tools.py:410–435` `tests/test_tools.py:402–413` | Old selection: one subscription look-up for `cus_acme`. Current selection: none. |
| `LEARNINGS.md:4154–4155` Now each look-up word counts only as a whole word, in any case, or as its plural. | `src/deploydesk/tools.py:68–86,452–462` | Words: 11. Singular, capital and plural forms tested: 33. Python matched all 33. |
| `LEARNINGS.md:4155–4156` The plural adds “es” only to a word that ends in “s”, so “statuses” counts as “status” and “planes” doesn't count as “plan”. | `src/deploydesk/tools.py:78–81` `tests/test_tools.py:402–413,434–442` | `statuses` selects `get_invoice` with the invoice id. `planes` selects no look-up with the customer id. |
| `LEARNINGS.md:4156` The rule covers the invoice words too. | `src/deploydesk/tools.py:65,85–86,452–462` | Both lists use the same function. The invoice words are `credit`, `invoice`, `payment` and `status`. |
| `LEARNINGS.md:4158` Before the change, the rule ran over all 188 questions in the question sets and recordings. | `d163adc:src/deploydesk/tools.py:410–438` `evals/datasets/comparison_53.jsonl:1` `evals/datasets/fresh_adjudication.jsonl:1` `evals/datasets/golden_53.jsonl:1` `evals/datasets/ring1_cases.jsonl:1` `site/data/manifest.json:7–19` | The before side of the replay ran the old code on 177 question rows and 11 recorded questions. The 71 category rows have no question text. |
| `LEARNINGS.md:4158–4159` None got different look-ups, so the stand-in eval and the recordings stayed as they were. | `src/deploydesk/tools.py:432–464` `dev/milestones/milestone-12-ring10-recorded-mode.md:1387–1389` `site/data/manifest.json:7–19` | Look-up differences: 0. Both first-round stand-in runs passed all 53 questions. The recording files have no diff against `d163adc`. |
| `LEARNINGS.md:4161–4162` The Plan page's script marked the words in a recorded question by their letters alone, so it would still have marked “plan” in “airplanes”. | `afff038:site/js/plan.js:46–55` `site/js/example.js:55–61` `dev/demo-site/checks/plants/look-up-words.js:15–20` | The old script used `spansOf`. The browser plant still uses it and marks `plan` inside `airplanes`. |
| `LEARNINGS.md:4162` It now follows the code's rule. | `site/js/plan.js:50–60,73–78` `src/deploydesk/tools.py:78–81` | **Doesn't hold (A).** Match results differed on 10 of 71 texts. Both recorded questions displayed as expected. |
| `LEARNINGS.md:4162–4164` A browser check plants a question with “plans”, “PLAN” and “airplanes”, and fails if the page marks them as before. | `dev/demo-site/checks/steps.mjs:838–856,907–919,1017–1028` | Expected marks: `plans` and `PLAN` whole. The old script's marks on `plans` and `airplanes` both produce problems. |

## `docs/ARCHITECTURE.md`

| Statement | Where it holds | Value on today’s data |
| --- | --- | --- |
| `docs/ARCHITECTURE.md:591–592` If the question names a customer or invoice id, and a word such as “plan” or “invoice”, read that record. | `src/deploydesk/tools.py:41–42,452–462` `src/deploydesk/answer.py:855–866` | The word needs to be from the list for that kind of id. Lines 599 and 602–604 give the limit and the two lists' roles. |
| `docs/ARCHITECTURE.md:592` A word counts only as a whole word, or as its plural: “airplanes” isn't “plan”. | `src/deploydesk/tools.py:78–81,452–462` `tests/test_tools.py:402–413` | `airplanes` and `planes` select no look-up with `cus_acme`. |
| `docs/ARCHITECTURE.md:592` It tries each record once, even when the look-up fails. | `src/deploydesk/answer.py:855–873,1244–1255` `site/data/recordings/page_unknown_customer_plan.json:240–247` | A call with the same name and arguments is skipped after it appears in the trace, regardless of outcome. The unknown-customer recording has one failed look-up. |
| `docs/ARCHITECTURE.md:605` These words match inside longer words too, so “explanation” counts because it contains “plan”. **Unchanged context for line 592.** | `d163adc:src/deploydesk/tools.py:422–435` `src/deploydesk/tools.py:78–81,458–462` | **Doesn't hold (B).** “Can cus_acme get an explanation?” selected one subscription look-up before F4. It now selects none. |

## `docs/running.md`

| Statement | Where it holds | Value on today’s data |
| --- | --- | --- |
| `docs/running.md:1552` Git ignores these reports, so they stay on your disk only. | `.gitignore:15` `src/deploydesk/offline/eval.py:1139–1147` | **Doesn't hold (C).** The usual timestamp is ignored. The writer can add `-2` to avoid overwriting a file, and Git does not ignore that filename. |
| `docs/running.md:1552–1553` To keep one in a commit, add it with `git add -f`. | `.gitignore:15` `evals/reports/2026-11-22T150915.266743Z.md:1` | The force option permits adding a report with the ordinary ignored name. |
| `docs/running.md:3782` One more proves the check of the look-up words. | `dev/demo-site/checks/steps.mjs:1020–1028` | One success line for the deliberately wrong page. It names both wrong marks. |
| `docs/running.md:3782–3784` Its planted page marks “plan” wherever those letters stand, so the check must refuse two of its marks: the one in “plans” and the one in “airplanes”. | `dev/demo-site/checks/plants/look-up-words.js:15–20` `dev/demo-site/checks/steps.mjs:1024–1028` | Planted marks on the three tested words: `plan`, `PLAN`, `plan`. Problems: 2. |
| `docs/running.md:3817` `Look-up words in a planted question` | `dev/demo-site/checks/steps.mjs:1060–1062,1074–1076` | This is the visit label in the per-page line. |
| `docs/running.md:3817` On “Plan the next step”, the check loads the page again. | `dev/demo-site/checks/steps.mjs:876–893` `site/steps/plan/index.html:156,244` | The Plan page has the customer word list and an eligible recording. The checker reloads it. |
| `docs/running.md:3818` One recorded question that looked up a customer now holds “plans”, “PLAN” and “airplanes”. | `dev/demo-site/checks/steps.mjs:840–856,885–893` `site/data/recordings/tool_chained_current_plan_features.json:963–967` | The reloaded example uses the planted question for `cus_acme`. It changes only the browser's copy of that recording. |
| `docs/running.md:3818–3819` The page must mark “plans” and “PLAN” whole, and nothing in “airplanes”. | `dev/demo-site/checks/steps.mjs:907–919` | Expected marks: one whole span on each positive word and none on `airplanes`. |
| `docs/running.md:3819–3820` The code counts a look-up word only as a whole word, in any case, or as its plural. | `src/deploydesk/tools.py:68–86` | Python counts whole `plans` and `PLAN`. It finds no look-up word in `airplanes`. |
| `docs/running.md:3820–3821` That line ends `Words whose marks were read: 3`. | `dev/demo-site/checks/steps.mjs:840,919,1062,1074–1076` | The Plan line ends `Words whose marks were read: 3.` The format adds a period. |
| `docs/running.md:3821–3822` The other two pages list no look-up words, so their lines end with 0. | `dev/demo-site/checks/steps.mjs:878–882,1074–1076` `site/steps/read/index.html:1` `site/steps/account/index.html:1` | Read the question and Look up the account each report 0. |
| `docs/running.md:3822–3823` If no page lists the look-up words, a last line says `FAILED`, so this check can't stop running unseen. | `dev/demo-site/checks/steps.mjs:1058–1062,1074–1085` | **Doesn't hold (D).** The last line for missing lists prints only if the other deep-dive visits passed. Today one page supplies all 3 words. |
| `docs/running.md:3948` `Look-up words in a planted question` | `dev/demo-site/checks/steps.mjs:1060–1062,1074–1076` | The three option 23 pages use the same visit label. |
| `docs/running.md:3948–3949` None of these pages lists look-up words, so the check leaves them as they are. | `dev/demo-site/checks/steps.mjs:876–893` `site/steps/draft/index.html:1` `site/steps/check/index.html:1` `site/steps/review/index.html:1` | Write a draft, Check the result and Review, if switched on use their original recordings during this visit. |
| `docs/running.md:3949` Each line ends `Words whose marks were read: 0`. | `dev/demo-site/checks/steps.mjs:882,1062,1074–1076` | All three option 23 lines end `Words whose marks were read: 0.` |
| `docs/running.md:4082` `Look-up words in a planted question` | `dev/demo-site/checks/steps.mjs:1060–1062,1074–1076` | The three option 24 pages use the same visit label. |
| `docs/running.md:4082–4083` None of these pages lists look-up words, so the check leaves them as they are. | `dev/demo-site/checks/steps.mjs:876–893` `site/steps/answer/index.html:1` `site/steps/decline/index.html:1` `site/steps/handoff/index.html:1` | Answer, or a handoff that the draft wrote, Decline and Hand off use their original recordings during this visit. |
| `docs/running.md:4083` Each line ends `Words whose marks were read: 0`. | `dev/demo-site/checks/steps.mjs:882,1062,1074–1076` | All three option 24 lines end `Words whose marks were read: 0.` |

## `site/js/plan.js`

| Statement | Where it holds | Value on today’s data |
| --- | --- | --- |
| `site/js/plan.js:46` A letter, a digit or “_”: what may not stand right before or after a whole word. | `site/js/plan.js:50,59` | **Doesn't hold (E).** The expression also blocks numbers that are not digits. A probe found that `Ⅳ` matches the expression. |
| `site/js/plan.js:47–48` The code's pattern ends a word with `\b`, and Python counts the letters and digits of every alphabet there. | `src/deploydesk/tools.py:81` `site/js/plan.js:50,59` | **Doesn't hold (F).** Python uses `\b` at both ends. Python's Unicode 15.0 tables do not count `Ᲊ` or `𐵀` as word characters, while Chromium's tables do. |
| `site/js/plan.js:48–49` JavaScript's own `\b` counts only English letters, so it would call “éplan” a whole word. | `site/js/plan.js:46–60` | **Doesn't hold (G).** JavaScript's default word characters include digits and `_`. With flags `iu` they also include `ſ` and `K`. Its `\bplan\b` does match inside `éplan`. |
| `site/js/plan.js:53` Returns where a look-up word counts in a question, as spans for `writeMarked`. | `site/js/plan.js:56–60,77,145–147` `site/js/example.js:70–82` | Each JavaScript match becomes a span with the original start, length and word mark. See the parity finding for what counts. |
| `site/js/plan.js:53–54` A plural is one span: “plans”, not “plan” and then “s”. | `site/js/plan.js:58–60` `dev/demo-site/checks/steps.mjs:909–915` | `plans` has one span of length 5. All 11 ordinary plurals took one span each. |
| `site/js/plan.js:68` An id is marked wherever its letters stand. | `site/js/plan.js:73–75,145–147` `site/js/example.js:55–61,70–82` | **Doesn't hold (H).** The rendered Acme mark is right. In a separate probe, `İ cus_acme` yielded `us_acme` because lowercasing adds a character before the id. |
| `site/js/plan.js:68–69` A word of a list is marked only where the code counts it, by the rule of `_look_up_word_pattern`. | `site/js/plan.js:50–60,73–78` `src/deploydesk/tools.py:78–81` | **Doesn't hold (I).** JavaScript and Python differ on six spellings with dotted or dotless i. They also differ on four texts with a newer letter or digit beside `plan`. |
| `site/js/plan.js:70` As a whole word, in capital or small letters. | `site/js/plan.js:56–60` | All 11 listed words and all 11 capital forms matched when whole. |
| `site/js/plan.js:70` So “plan” isn't marked in “airplanes”. | `site/js/plan.js:56–60` `dev/demo-site/checks/steps.mjs:840,909–915` | The JavaScript probe gave no span in `airplanes`. |
| `site/js/plan.js:71` Or as its plural: the word with “s”, or with “es” for a word that ends in “s”. | `site/js/plan.js:58–60` `src/deploydesk/tools.py:78–81` | Both gave all 11 ordinary plural spans. They matched `statuses` and skipped `statuss` and `planes`. |

## `site/steps/plan/index.html`

| Statement | Where it holds | Value on today’s data |
| --- | --- | --- |
| `site/steps/plan/index.html:135–137` The script reads the two lists to mark those words in a recorded question, as whole words or plurals, as the code counts them. | `site/js/plan.js:56–60,73–78,145–147` `src/deploydesk/tools.py:78–81` | **Doesn't hold (J).** The script reads both lists. The matching rules agree on the displayed questions and differ on 10 probe texts. |
| `site/steps/plan/index.html:137–138` So a word is changed here and nowhere else. | `site/steps/plan/index.html:152,156` `src/deploydesk/tools.py:56–65` `tests/test_demo_steps.py:216–224` | **Doesn't hold (K).** This is the page script's source for both lists. The Python sets also need the change for DeployDesk to use it and the matching-list test to pass. |
| `site/steps/plan/index.html:159` Each word counts in capital or small letters, and so does its plural: “plans” counts as “plan”. | `src/deploydesk/tools.py:56–86` `tests/test_tools.py:416–442` | All 11 names on the rendered page match the code's sets. Each listed singular, uppercase singular and plural matched in Python and JavaScript. |
| `site/steps/plan/index.html:159` A word counts only as a whole word: “airplanes” doesn't count as “plan”. | `src/deploydesk/tools.py:78–81` `site/js/plan.js:56–60` `tests/test_tools.py:402–413` | Both matchers skip `airplanes` and `planes`. |

## `dev/demo-site/checks/steps.mjs`

| Statement | Where it holds | Value on today’s data |
| --- | --- | --- |
| `dev/demo-site/checks/steps.mjs:44–45` A page that lists the look-up words for a customer id marks those words in a recorded question. | `site/steps/plan/index.html:156,244` `site/js/plan.js:73–78,145–147` | On the Plan page, the first recording marks `customer` and `plan`. |
| `dev/demo-site/checks/steps.mjs:45–46` Such a page is given a question that holds “plans”, “PLAN” and “airplanes”, and must mark the first two whole and nothing in the third. | `dev/demo-site/checks/steps.mjs:840–856,885–893,907–919` | Plan is the only qualifying deep dive. The check reads marks for all three words. |
| `dev/demo-site/checks/steps.mjs:831–832` The kind of id whose look-up words the planted question tests, as a recording names it, and the look-up word that the question holds. | `dev/demo-site/checks/steps.mjs:833–843` `site/data/recordings/tool_chained_current_plan_features.json:963–967` | Kind: `customer_id`. Word: `plan`, in the plural and in capitals. |
| `dev/demo-site/checks/steps.mjs:835` The words of the planted question that hold the look-up word's letters. | `dev/demo-site/checks/steps.mjs:840–843` | The three values are `plans`, `PLAN` and `airplanes`. |
| `dev/demo-site/checks/steps.mjs:835–836` Each says whether the code counts it as the look-up word. | `dev/demo-site/checks/steps.mjs:840` `src/deploydesk/tools.py:78–81` | In order, the expected values are true, true and false. Python gave the same three results. |
| `dev/demo-site/checks/steps.mjs:836–837` The page must mark it whole if so, and mark nothing in it if not. | `dev/demo-site/checks/steps.mjs:909–915` | Each of the two marks must have the expected start and text. Any mark overlapping `airplanes` fails. |
| `dev/demo-site/checks/steps.mjs:838–839` `_look_up_word_pattern` counts a look-up word in any case, as a whole word or as its plural. | `src/deploydesk/tools.py:68–86` | Python matches the singular, uppercase singular and plural of each named word. |
| `dev/demo-site/checks/steps.mjs:839` “airplanes” only holds the letters. | `src/deploydesk/tools.py:78–81` `tests/test_tools.py:402–413` | Python finds no match. |
| `dev/demo-site/checks/steps.mjs:842` Return the planted question for a look-up of the customer `id`. | `dev/demo-site/checks/steps.mjs:843,887–888` | The Plan visit substitutes `cus_acme`. |
| `dev/demo-site/checks/steps.mjs:843` Which plans can `id` move to? | `dev/demo-site/checks/steps.mjs:843,855,887–888` | The replacement asks which plans `cus_acme` can move to. |
| `dev/demo-site/checks/steps.mjs:843` Its PLAN doesn't cover airplanes. | `dev/demo-site/checks/steps.mjs:840–843,907–915` | The second sentence supplies `PLAN` and `airplanes` for the mark check. It makes no claim about the customer's actual coverage. |
| `dev/demo-site/checks/steps.mjs:846` Runs in the page before its scripts. | `dev/demo-site/checks/steps.mjs:849–857,891–893` | The callback is registered with `evaluateOnNewDocument` before reload. |
| `dev/demo-site/checks/steps.mjs:846–847` The page then gets the recording of the question `id` with `question` as the question's words. | `dev/demo-site/checks/steps.mjs:849–856` | The callback replaces the text for the one recording URL. The Plan visit uses `tool_chained_current_plan_features`. |
| `dev/demo-site/checks/steps.mjs:861–862` Check that a deep dive marks a look-up word in a recorded question only where the code counts it. | `dev/demo-site/checks/steps.mjs:840,907–919` `src/deploydesk/tools.py:78–81` | The planted question tests three specified words. The check also rejects unexpected marks elsewhere in that question. |
| `dev/demo-site/checks/steps.mjs:862` A page that lists no look-up words for a customer id is left alone. | `dev/demo-site/checks/steps.mjs:878–882` | Eight visited deep dives return 0 without replacing a question. |
| `dev/demo-site/checks/steps.mjs:862–863` Any other page is loaded again. | `dev/demo-site/checks/steps.mjs:883–893` | Today's only page with that list passes the prerequisites below and reloads. A missing `plan` or customer example instead yields a problem. |
| `dev/demo-site/checks/steps.mjs:863–864` One of its recordings that looked up a customer then holds the planted question, which names that customer. | `dev/demo-site/checks/steps.mjs:843,850–856,885–890` `site/data/recordings/tool_chained_current_plan_features.json:963–967` | The reloaded Plan example reuses the `cus_acme` look-up evidence. |
| `dev/demo-site/checks/steps.mjs:866–867` Returns `{problems, words}`: how many of the planted question's words it read the marks of, and the problems. | `dev/demo-site/checks/steps.mjs:882–890,905–919` | Plan success: `{problems: [], words: 3}`. The plant has two problems and count 3. |
| `dev/demo-site/checks/steps.mjs:868–869` The page's list doesn't hold the look-up word, or no worked example looked up a customer, so no question can be planted. | `dev/demo-site/checks/steps.mjs:882–890` | Plan has `plan` and a customer look-up. Neither diagnostic fired. |
| `dev/demo-site/checks/steps.mjs:870` The page couldn't draw its examples, with the page's state. | `dev/demo-site/checks/steps.mjs:893–905` | The reload reaches `ready`. Any other recorded state is included in the problem. |
| `dev/demo-site/checks/steps.mjs:871` The page doesn't show the planted question. | `dev/demo-site/checks/steps.mjs:895,903–906` | The checker compares the exact rendered text and replacement. They match today. |
| `dev/demo-site/checks/steps.mjs:872` A plural or a word in capital letters isn't marked whole. | `dev/demo-site/checks/steps.mjs:909–915,1024–1028` | The plant's `plans` triggers this; its `PLAN` passes. |
| `dev/demo-site/checks/steps.mjs:873` A word that only holds the look-up word's letters has a mark in it. | `dev/demo-site/checks/steps.mjs:909–915,1024–1028` | The plant's `airplanes` triggers this. |
| `dev/demo-site/checks/steps.mjs:874` Another word of the question is marked as a look-up word. | `dev/demo-site/checks/steps.mjs:911,917–919` | No unexpected marks occurred outside the three checked words. |
| `dev/demo-site/checks/steps.mjs:883` `Look-up words in the planted question` | `dev/demo-site/checks/steps.mjs:884–890,905–918` | This prefix appears on both problems in the plant's printed line. The visit title uses “a”. |
| `dev/demo-site/checks/steps.mjs:884` The page's list for a customer id doesn't hold “plan”. | `dev/demo-site/checks/steps.mjs:878–884` | An existing list without `plan` would report this. Today's Plan list contains `plan`. |
| `dev/demo-site/checks/steps.mjs:890` No worked example on the page looked up a customer, so no question can be planted. | `dev/demo-site/checks/steps.mjs:885–891` `site/data/recordings/tool_chained_current_plan_features.json:963–967` | The checker found the Acme example. No such error today. |
| `dev/demo-site/checks/steps.mjs:896` Each mark of a look-up word, with the place of its first letter in the question. | `dev/demo-site/checks/steps.mjs:897–903` | It reads direct `mark` children with `data-mark="word"` and counts their start offsets in the question. |
| `dev/demo-site/checks/steps.mjs:905` The page couldn't draw its examples. | `dev/demo-site/checks/steps.mjs:893–905` | It would report an example reload state other than `ready`. Plan reached `ready`. |
| `dev/demo-site/checks/steps.mjs:905` Its state is “…” | `dev/demo-site/checks/steps.mjs:903–905` | The value comes from `data-page-state`. No error line for today's state. |
| `dev/demo-site/checks/steps.mjs:906` The page shows “…”, not “…”. | `dev/demo-site/checks/steps.mjs:895,903–906` | The message names the actual and expected text if they differ. No text difference today. |
| `dev/demo-site/checks/steps.mjs:914` “…” isn't marked whole. | `dev/demo-site/checks/steps.mjs:909–914,1024–1028` | The plant names `plans` as the word that failed. |
| `dev/demo-site/checks/steps.mjs:914` Marked in it: … | `dev/demo-site/checks/steps.mjs:910–914,1024–1028` | The plant reports “plan” for `plans`. |
| `dev/demo-site/checks/steps.mjs:915` “…” must hold no mark. | `dev/demo-site/checks/steps.mjs:910–915,1024–1028` | The plant names `airplanes` as the word with a mark it should not have. |
| `dev/demo-site/checks/steps.mjs:915` Marked in it: … | `dev/demo-site/checks/steps.mjs:910–915,1024–1028` | The plant reports “plan” for `airplanes`. |
| `dev/demo-site/checks/steps.mjs:918` Other words are marked as look-up words: … | `dev/demo-site/checks/steps.mjs:911,917–919` | This names any extra marks outside the three tested words. No such marks today. |
| `dev/demo-site/checks/steps.mjs:1017–1018` The plant marks a look-up word wherever its letters stand, as “Plan the next step” did before a look-up word had to be a whole word. | `dev/demo-site/checks/plants/look-up-words.js:15–20` `afff038:site/js/plan.js:46–55` | Both use the old substring function. The plant demonstrates its behavior on the three words. |
| `dev/demo-site/checks/steps.mjs:1018–1019` The check must refuse both of its wrong marks, and accept “PLAN”, which it marks whole. | `dev/demo-site/checks/steps.mjs:909–915,1024–1028` | The proof requires the two specified problems and no other one. |
| `dev/demo-site/checks/steps.mjs:1021` No recording looked up a customer, so the look-up words check can't be shown to fail on its plant. | `dev/demo-site/checks/steps.mjs:1020–1023` `site/data/recordings/tool_chained_current_plan_features.json:963–967` | At least one recording has a customer look-up. This exception is not taken. |
| `dev/demo-site/checks/steps.mjs:1024–1025` Expected plant problems: “plans” isn't marked whole. Marked in it: “plan”. | `dev/demo-site/checks/steps.mjs:909–914,1024–1028` | First expected problem matched what the plant reported. |
| `dev/demo-site/checks/steps.mjs:1024–1025` Expected plant problems: “airplanes” must hold no mark. Marked in it: “plan”. | `dev/demo-site/checks/steps.mjs:909–915,1024–1028` | Second expected problem matched what the plant reported. |
| `dev/demo-site/checks/steps.mjs:1026` The look-up words check passed or failed for the wrong reason on its plant: … | `dev/demo-site/checks/steps.mjs:1024–1028` | The exception would print the actual problems or “no failures.” It was not needed today. |
| `dev/demo-site/checks/steps.mjs:1028` `Plant look-up-words.html failed as expected: …` | `dev/demo-site/checks/steps.mjs:1022–1028` | This printed once, followed by the two expected problems. |
| `dev/demo-site/checks/steps.mjs:1033–1036` A visit compares the worked examples, follows the links, reads the back link, gives drafts that cite an unknown chunk, or gives the planted question. | `dev/demo-site/checks/steps.mjs:1065–1077` | Each page gets two worked-example visits, the link and citation visits, and one look-up-word visit. |
| `dev/demo-site/checks/steps.mjs:1036–1037` Each line holds the check's problems and the policy check's for that visit: each console error, failed request and blocked file. | `dev/demo-site/checks/steps.mjs:1056–1062` `dev/demo-site/checks/browser.mjs:317` | The wrapper adds policy problems to the visit result. No policy problems appeared in the nine success lines. |
| `dev/demo-site/checks/steps.mjs:1039–1040` It also fails when no page's look-up word marks were read, so that check can't stop running unseen. | `dev/demo-site/checks/steps.mjs:1074–1085` | When no marks are read, the guard fails a run that had passed so far. A run with an earlier failure already returns failure. Today the count is 3. |
| `dev/demo-site/checks/steps.mjs:1074` `Look-up words in a planted question` | `dev/demo-site/checks/steps.mjs:1060–1062,1074` | One visit line per deep dive, using this label. |
| `dev/demo-site/checks/steps.mjs:1076` `passed.` | `dev/demo-site/checks/steps.mjs:1056–1062,1074–1076` | All nine visits for look-up words reported success. |
| `dev/demo-site/checks/steps.mjs:1076` `Words whose marks were read: …` | `dev/demo-site/checks/steps.mjs:882,919,1074–1076` | Plan reports 3 tested words, including the word that must have no mark. All other pages report 0. |
| `dev/demo-site/checks/steps.mjs:1079` A page that lists no look-up words is left alone. | `dev/demo-site/checks/steps.mjs:878–882` | Eight pages receive no replacement recording. |
| `dev/demo-site/checks/steps.mjs:1079–1080` If “Plan the next step” lost its lists' marks, every page would be left alone, and every line above would say “passed”. | `dev/demo-site/checks/steps.mjs:878–882,1062,1074–1083` | Plan is the only checked page with the list. Removing its marks alone would leave the individual look-up-word visits with zero problems and count 0. |
| `dev/demo-site/checks/steps.mjs:1083` `Look-up words in a planted question: FAILED.` | `dev/demo-site/checks/steps.mjs:1081–1085` | The final guard prints this when all earlier visits pass and the total count is 0. It did not print today. |
| `dev/demo-site/checks/steps.mjs:1083` No deep dive lists the look-up words for a customer id, so no page's marks were read. | `dev/demo-site/checks/steps.mjs:878–890,905–919,1081–1085` | With no earlier failure, count 0 means no page qualified for a reload. Today one did. |

## Browser plant files

| Statement | Where it holds | Value on today’s data |
| --- | --- | --- |
| `dev/demo-site/checks/plants/look-up-words.html:4` Look-up words plant | `dev/demo-site/checks/steps.mjs:1022–1028` | The proof visits this intentionally wrong page. |
| `dev/demo-site/checks/plants/look-up-words.html:8` A look-up word marked wherever its letters stand | `dev/demo-site/checks/plants/look-up-words.js:15–20` | The plant marks the `plan` substring in each of the three tested words. |
| `dev/demo-site/checks/plants/look-up-words.html:9–10` One word of the list that “Plan the next step” holds for a customer id, marked as that page marks it. | `dev/demo-site/checks/plants/look-up-words.html:11` `site/steps/plan/index.html:156` | Both use `data-word-list="customer_id"` with a `data-word` on `plan`. |
| `dev/demo-site/checks/plants/look-up-words.html:11` `plan` | `src/deploydesk/tools.py:56–64` `site/steps/plan/index.html:156` | This is one of the seven customer look-up words. |
| `dev/demo-site/checks/plants/look-up-words.html:12–13` The script names the recording here from the page's address and writes its question with the marks. | `dev/demo-site/checks/plants/look-up-words.js:9–21` | The proof supplies a recording id in the URL. The script puts it on the example and writes a marked question. |
| `dev/demo-site/checks/plants/look-up-words.js:2–3` Mark a recorded question's look-up words wherever their letters stand, as the page “Plan the next step” once did. | `dev/demo-site/checks/plants/look-up-words.js:15–20` `afff038:site/js/plan.js:46–55` | Both use `spansOf` on each word. The plant has one listed word. |
| `dev/demo-site/checks/plants/look-up-words.js:3–4` So “plan” is marked inside “airplanes”, and in “plans” only “plan” is marked, not the “s”. | `dev/demo-site/checks/plants/look-up-words.js:15–20` `dev/demo-site/checks/steps.mjs:1024–1028` | Both partial marks show up in the plant's printed line. |
| `dev/demo-site/checks/plants/look-up-words.js:4–5` The page's address names the recording, as `/__plants__/look-up-words.html?recording=<question id>`. | `dev/demo-site/checks/plants/look-up-words.js:9–13` `dev/demo-site/checks/steps.mjs:1020–1023` | The proof gives the URL the id of a recording with a customer look-up. |
| `dev/demo-site/checks/plants/look-up-words.js:23` The browser check waits for a state. | `dev/demo-site/checks/steps.mjs:163–166,891–904` | The initial visit and the reload wait for `data-page-state`. |
| `dev/demo-site/checks/plants/look-up-words.js:23–24` Without one, a recording that can't be read would end the check with a timeout that names nothing. | `dev/demo-site/checks/plants/look-up-words.js:12–26` `dev/demo-site/checks/steps.mjs:163–166,893–905` | Today the recording is readable. On a read error, assigning `failed` lets the checker name the page or its state instead of waiting for a missing state. |

## Python and the milestone guide

| Statement | Where it holds | Value on today’s data |
| --- | --- | --- |
| `src/deploydesk/tools.py:69` Compile one pattern that matches any of the words, or its plural, as a whole word. | `src/deploydesk/tools.py:78–86` | The two compiled patterns cover 7 customer words and 4 invoice words, each with its plural. |
| `src/deploydesk/tools.py:72` `words`: Look-up words in lower case. | `src/deploydesk/tools.py:56–65,85–86` | Both callers pass lower-case sets. |
| `src/deploydesk/tools.py:75` A pattern that ignores case. | `src/deploydesk/tools.py:81` | The flag is `re.IGNORECASE`. All 11 ordinary capital forms matched. |
| `src/deploydesk/tools.py:78` “es” only after a final “s”, so “statuses” counts as “status” but “planes” isn't “plan”. | `src/deploydesk/tools.py:79–81` `tests/test_tools.py:402–413,434–442` | The helper makes `statuses` and `plans`. It makes neither `statuss` nor `planes`. |
| `src/deploydesk/tools.py:84` The word lists stay fixed, so every question can reuse these patterns. | `src/deploydesk/tools.py:56–65,85–86,452–462` | Both sets are read when the module loads. Selection only searches the resulting patterns. |
| `src/deploydesk/tools.py:433` Select read-only look-ups for the customer and invoice ids a question names. | `src/deploydesk/tools.py:34,41–42,448–462` | The selector creates only `get_invoice` and `get_subscription` calls. |
| `src/deploydesk/tools.py:435–436` An invoice id needs a word from `INVOICE_TERMS` in the question, and a customer id a word from `ACCOUNT_TERMS`. | `src/deploydesk/tools.py:448–462` | Each id kind has a separate word check. |
| `src/deploydesk/tools.py:436–437` A word counts in any case, but only as a whole word. | `src/deploydesk/tools.py:81` `tests/test_tools.py:402–431` | `PLAN` selects one subscription look-up. `airplanes` and `planes` select none. |
| `src/deploydesk/tools.py:437` Its plural counts too: the word with `s`, or with `es` if it ends in `s`. | `src/deploydesk/tools.py:78–81` `tests/test_tools.py:416–442` | `plans` selects the Acme subscription. `statuses` selects the Acme July invoice. |
| `src/deploydesk/tools.py:440` `question`: Text of the support question. | `src/deploydesk/tools.py:432,448–458` `src/deploydesk/answer.py:855–858,1244–1253` | The planner passes the same question text to the selector and both patterns. |
| `src/deploydesk/tools.py:443–444` One look-up for each different id whose kind has a word in the question, invoice look-ups first. | `src/deploydesk/tools.py:448–464,656–665` `tests/test_tools.py:388–399` | Repeated ids with mixed case collapse to one call each. The invoice comes before the subscription. |
| `tests/test_tools.py:411` A look-up word inside a longer word starts no look-up. | `tests/test_tools.py:402–413` `src/deploydesk/tools.py:78–81` | The assertions require empty selections for the three substring questions. |
| `tests/test_tools.py:425` Each form of plan selects one subscription look-up for the named customer. | `tests/test_tools.py:416–431` | For `plan`, `plans` and `PLAN`, expected and actual are one `get_subscription` for `cus_acme`. |
| `tests/test_tools.py:436` Status and statuses each select one look-up for the named invoice. | `tests/test_tools.py:434–442` | Each form selects one `get_invoice` for `inv_acme_2026_07`. |
| `dev/milestones/milestone-12-ring10-recorded-mode.md:1384` Decided on 2026-12-09. | `afff038:dev/milestones/milestone-12-ring10-recorded-mode.md:1384–1388` | The code commit records that date above the three decisions. |
| `dev/milestones/milestone-12-ring10-recorded-mode.md:1385` The rule covers the invoice words too, which match the same way. | `src/deploydesk/tools.py:65,85–86,452–462` | The invoice list uses the shared pattern function, as does the customer list. |
| `dev/milestones/milestone-12-ring10-recorded-mode.md:1386` A plural is the word with “s”, or with “es” for a word that ends in “s”. | `src/deploydesk/tools.py:78–81` | Of the 11 listed words, only `status` uses `es`. |
| `dev/milestones/milestone-12-ring10-recorded-mode.md:1386–1387` So “statuses” counts as “status”, but “planes” doesn't count as “plan”. | `tests/test_tools.py:402–413,434–442` `src/deploydesk/tools.py:78–81` | `statuses` selects the named invoice. `planes` does not select the named subscription. |
| `dev/milestones/milestone-12-ring10-recorded-mode.md:1388` On every question set and recording, no question's look-ups change: 188 compared. | `d163adc:src/deploydesk/tools.py:410–438` `src/deploydesk/tools.py:432–464` `site/data/manifest.json:7–19` | Questions from four files: 53 + 18 + 53 + 53. Recordings: 11. Ordered look-up lists that changed: 0. |

## Proposed wording

- **A · `LEARNINGS.md:4162`.** “For the listed spellings and plurals, the script now marks whole words. Python and the browser handle some Unicode letters differently.”
- **B · `docs/ARCHITECTURE.md:605`.** “Each look-up word must stand on its own or appear as its plural. For example, ‘explanation’ contains ‘plan’ but does not count.”
- **C · `docs/running.md:1552`.** “Git ignores new reports with the timestamp-only filename. If that filename is taken, the evaluator adds a numbered suffix that Git can see.”
- **D · `docs/running.md:3822–3823`.** “If no checked page lists the customer look-up words and the other deep-dive checks passed, a final `FAILED` line reports the missing lists.”
- **E · `site/js/plan.js:46`.** “A Unicode letter or number, or ‘_’, stops the browser from treating the adjacent letters as a whole word.”
- **F · `site/js/plan.js:47–48`.** “Python's `\b` uses the letters and numbers in its Unicode tables, along with ‘_’.”
- **G · `site/js/plan.js:48–49`.** “JavaScript's built-in `\b` would match ‘plan’ inside ‘éplan’. The expression below checks for Unicode letters and numbers at both ends.”
- **H · `site/js/plan.js:68`.** “The script finds id spans in lower-case text and applies those offsets to the original question. A letter whose lower-case form is longer can shift a mark.”
- **I · `site/js/plan.js:68–69`.** “The script checks the words in each list and their plurals. JavaScript and Python differ on some Unicode matches.”
- **J · `site/steps/plan/index.html:135–137`.** “The script reads the two lists and marks whole words or plurals in the recorded question using JavaScript's Unicode rules.”
- **K · `site/steps/plan/index.html:137–138`.** “Change the words here when DeployDesk's lists change. A test compares the page's lists with the code's.”

## Browser and match comparison

I served the site with `make demo-serve PORT=8765` and read Rule 1 and both worked questions at `/steps/plan/` in Chromium 158. Rule 1 showed four invoice words, seven customer words and the note about `plans` and `airplanes`. The Acme question marked `customer`, `cus_acme` and `plan`. The first-charge question had no marks and its first pass chose the policy search. The text and look-up evidence come from `site/data/recordings/tool_chained_current_plan_features.json:24–26,963–967` and `site/data/recordings/t0_current_refund_over_archived.json:24–26,856`.

I ran the source of `wordSpans` from `site/js/plan.js:50–61` in Chromium with the 11 words read from the rendered page. I ran `_look_up_word_pattern` from `src/deploydesk/tools.py:68–81` in the project's Python, whose Unicode tables are version 15.0. I compared the matched text and its start in the question, using the browser's UTF-16 offsets on both sides.

Texts compared: 71. Matched results: 61. Differences: 10. The set covers each listed word in lower case, capitals and the plural, as well as punctuation, embedded words, underscores, digits and letters outside English on both sides. Examples that agree include `éplan`, `plané`, `漢plan`, `plan漢`, `_plan`, `plan_`, `ſtatuſ` and `worKspace`.

| Text | Plan page marks | Python matches |
| --- | --- | --- |
| `credıt` (U+0131) | None | `credıt` |
| `credİt` (U+0130) | None | `credİt` |
| `ınvoice` (U+0131) | None | `ınvoice` |
| `İnvoice` (U+0130) | None | `İnvoice` |
| `subscrıption` (U+0131) | None | `subscrıption` |
| `subscrİption` (U+0130) | None | `subscrİption` |
| `planᲉ` (U+1C89) | None | `plan` |
| `Ᲊplan` (U+1C89) | None | `plan` |
| `plan𐵀` (U+10D40) | None | `plan` |
| `𐵀plan` (U+10D40) | None | `plan` |

Python matches dotted and dotless i against the listed words here. Chromium treats the newer Cyrillic letter U+1C89 and Garay digit U+10D40 as word characters. Python's Unicode 15.0 tables leave them unassigned.

## Printed lines

The `make demo-site-check` target inside `make check` printed the following lines. The labels and counts match test options 22, 23 and 24. The command adds a period after each count. The option 22 proof also printed both documented wrong marks and no third one.

```text
Plant look-up-words.html failed as expected: Look-up words in the planted question: "plans" isn't marked whole. Marked in it: "plan" | Look-up words in the planted question: "airplanes" must hold no mark. Marked in it: "plan"
Look up the account — Look-up words in a planted question: passed. Words whose marks were read: 0.
Answer, or a handoff that the draft wrote — Look-up words in a planted question: passed. Words whose marks were read: 0.
Check the result — Look-up words in a planted question: passed. Words whose marks were read: 0.
Decline — Look-up words in a planted question: passed. Words whose marks were read: 0.
Write a draft — Look-up words in a planted question: passed. Words whose marks were read: 0.
Hand off — Look-up words in a planted question: passed. Words whose marks were read: 0.
Plan the next step — Look-up words in a planted question: passed. Words whose marks were read: 3.
Read the question — Look-up words in a planted question: passed. Words whose marks were read: 0.
Review, if switched on — Look-up words in a planted question: passed. Words whose marks were read: 0.
```

The missing-list diagnostic did not print on today's pages. Finding D describes the extra check the code makes before it prints that diagnostic.

## Checks

- `ORT_DISABLE_TELEMETRY=1 caffeinate -d -i make check` exited 0. Statement coverage was 99.34% across 9,178 statements, with 61 unrun. Diagrams passed: 66 of 66. The browser check passed in 315.7 seconds.
- The look-up sequence comparison against `d163adc` found no differences across 188 entries and 72 distinct question texts.

## Decisions

On 2026-12-10 Claude Code checked each row marked Doesn't hold against the code. The person
decided the two rows in the Plan page's HTML comment. These changes came after Codex's table, so
Codex didn't recheck them.

**Fixed in wording the person hadn't reviewed: 6 rows.**

- A: LEARNINGS now says why the script tests letters itself. It also says that the script and the
  code still differ on a few letters, such as the Turkish "İ" and "ı".
- B: an older sentence in ARCHITECTURE said that look-up words match inside longer words. It now
  says that a word counts only as a whole word or as its plural. The sentence Claude Code had
  added to rule 1 is gone, so ARCHITECTURE gives the rule once.
- D: running.md says that the last `FAILED` line prints when no page lists the look-up words and
  nothing else failed.
- E, F and G: the comment on `WORD_CHARACTER` in `site/js/plan.js` names a letter or number of
  any alphabet. It says that JavaScript's own `\b` counts English letters, digits and "_". And it
  names the letters on which the script and the code still differ.

**Fixed with the person's approval: 1 row.**

- K: the Plan page's HTML comment has a new last sentence. It reads: "So the site keeps these
  words here and nowhere else, and a test holds them to the code's lists." The Read page's HTML
  comment had the old sentence from before F4. It now ends the same way.

**Left as they are: 4 rows.**

- C: the eval adds "-2" to a report's name only when a second run starts in the same
  microsecond. The same bullet in running.md names the file pattern that Git ignores.
- H: a capital "İ" before an id moves its mark by one letter, because `spansOf` lowers the
  text's case before it searches. Every page has used `spansOf` since before F4, and no recorded
  question holds such a letter.
- I: the comment on `lookUpSpans` relies on the comment on `WORD_CHARACTER`, a few lines above,
  which names where the script and the code differ.
- J: the person kept "as whole words or plurals, as the code counts them" in the Plan page's
  HTML comment. It differs from the code only on the letters that `site/js/plan.js` names.
