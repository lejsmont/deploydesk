# F1 statement check, 2026-12-06

- **Code checked.** HEAD was `015f0fa3e3ecba8002ed1cfcb617260d867b5ca8`. The table reads the working tree against that commit.
- **Scoped diff.** SHA-256 `64c7624fef1589917eb45150dd3fed400cebdc8274af3740a9645c15da544e36`.
- **New ADR.** SHA-256 `0bcfbfb679728d84b228f60b8b07212a2eb5123e97b4e3a65cc69f8c750e9f12`.
- **Statements checked.** 496 rows. **Doesn't hold** marks 54 rows, with proposed wording below.

I served the site with `make demo-serve` and read the home, cost, check, decline, draft, handoff, plan, review, search and prompt loop pages in Chromium. Each returned HTTP 200. I compared the visible and accessible text with the changed HTML, and measured the cost exits at three widths and two text sizes.

I rendered the architecture graph in light and dark. In the rendered graph, `gate` is the leftmost node and `answer returned` the rightmost. The solid arrow from `observe` to `plan` runs across the top before curving down into `plan`.

The batch dark screenshot omitted the node text. Rendering this graph on its own showed the labels in dark mode at the same positions as the light render.

The public limits are checked as defaults. The Python entry point accepts a different `max_parse_attempts`. For the ADR example, the fee and chunk come from the corpus. The stand-in answer model test pins the routing, call counts and final verdict using a shorter question and its own citation ids.

## README

| Statement | Where it holds | Value on today's data |
| --- | --- | --- |
| `README.md:90` A failed check leads to a repair and a reason. | `src/deploydesk/answer.py:1335–1359,1375–1391` | **Doesn't hold** (01). A cut-off reply has no reason in its larger retry. The time check can stop a call. |
| `README.md:90–91` A draft gets up to two repairs. | `src/deploydesk/answer.py:170–171,1329–1358` | Default: three replies including the first. |
| `README.md:91–92` Decline if evidence is still missing after the last repair. | `src/deploydesk/answer.py:1414–1426,1494–1507` | Unknown citations record missing_evidence. Empty citations without a handoff record unmet_subquestion. Both decline. |
| `README.md:108` The overview leaves out the repairs after a failed check. | `README.md:98–108` | No repair arrow is drawn. The detailed explanation describes the calls. |
| `README.md:108` The overview leaves out the decline. | `README.md:98–108` | No decline box is drawn. |
| `README.md:414` Every citation must refer to a returned chunk. | `src/deploydesk/answer.py:434–439` | The check compares document and chunk pairs. |
| `README.md:414` A draft without a handoff must cite at least one source. | `src/deploydesk/schema.py:119–138` | An empty citation list passes that rule only with a handoff. |
| `README.md:414–416` A failed, unreadable or cut-off reply gets a repair with its reason. | `src/deploydesk/answer.py:1335–1359,1375–1391` | **Doesn't hold** (01). The larger retry has no reason, and a call can be refused. |
| `README.md:416` A draft gets up to two repairs. | `src/deploydesk/answer.py:170–171,1329–1358` | Default: two. |
| `README.md:416–417` Repairs do not spend the look-up limit. | `src/deploydesk/answer.py:823–838,936–942,1334–1335` | Repairs stay inside the check. The count is shared by searches and account look-ups. |
| `README.md:426` DeployDesk declines when evidence is still missing after the last repair. | `src/deploydesk/answer.py:1414–1426,1494–1507` | Both citation failures decline. |
| `README.md:426–427` Answer review also declines on insufficient evidence or a further revision request when none is left. | `src/deploydesk/answer.py:1199–1235` | Both routes end in a decline. |
| `README.md:431–432` A failed look-up hands off without answer review or invented account facts. | `src/deploydesk/answer.py:886–934,1042–1045` | A failed lookup follows the code-owned handoff path. |
| `README.md:432–433` A reply still unusable after the last repair, or a failed model call, leads to a handoff. | `src/deploydesk/answer.py:974–985,1394–1426` | **Doesn't hold** (02). A final reply with failed citations also counts as unusable in ordinary language. That reply declines. A deadline refusal also declines. |
| `README.md:437` The detailed picture leaves out the revision arrow and the repairs. | `README.md:353–388` | Both are omitted. |
| `README.md:380` Removal of the evidence-missing return arrow. | `src/deploydesk/answer.py:1603–1607` | No check-to-plan route. |

## Architecture

| Statement | Where it holds | Value on today's data |
| --- | --- | --- |
| `docs/ARCHITECTURE.md:25` Code checks draft format and citations. | `src/deploydesk/answer.py:427–439,1345–1349` | JSON, answer fields and returned citation pairs are checked. |
| `docs/ARCHITECTURE.md:25–26` A failed check gets a repair, up to two for a draft. | `src/deploydesk/answer.py:170–171,1335–1359,1387–1391` | **Doesn't hold** (01). The two-repair default holds. A deadline refusal or the cut-off allowance can prevent a call. |
| `docs/ARCHITECTURE.md:26–27` A repair carries the evidence, failed reply and reason. | `src/deploydesk/answer.py:418–424,1338–1358` | **Doesn't hold** (03). An ordinary repair carries all three. The larger retry carries just the original prompt. |
| `docs/ARCHITECTURE.md:27–28` Missing evidence after the last repair means a decline. | `src/deploydesk/answer.py:1414–1426,1494–1507` | Both citation failures decline. Their recorded deficiency kinds differ. |
| `docs/ARCHITECTURE.md:28–29` A reply that still cannot be read ends in a handoff. | `src/deploydesk/answer.py:1414–1426` | The unreadable branch sets no deficiency. |
| `docs/ARCHITECTURE.md:160` An empty search declines at once. | `src/deploydesk/answer.py:850–884` | It goes straight to the decline. |
| `docs/ARCHITECTURE.md:160` Each question searches at most once. | `src/deploydesk/answer.py:831–838,856–876` | The first search sets the searched flag. |
| `docs/ARCHITECTURE.md:160` Evidence still missing after the last repair leads to a decline. | `src/deploydesk/answer.py:1414–1426,1494–1507` | Both citation failures decline. |
| `docs/ARCHITECTURE.md:160` When a question needs a person, DeployDesk hands off and says why. | `src/deploydesk/answer.py:600–626,1414–1420,1432–1439` | The checked paths return a handoff flag and text. The row separately names model misses. |
| `docs/ARCHITECTURE.md:160` The answer model hands off when evidence is lacking or policy asks for a person. | `src/deploydesk/prompts/answer_draft.txt:1–15`, `src/deploydesk/prompts/answer_revision.txt:1–24` | These are instructions to the model. The row allows for misses. |
| `docs/ARCHITECTURE.md:160` The tax policy sends requests for legal or tax advice to a person. | `data/corpus/taxes-and-billing-profile.md:1–26` | The policy directs support to a billing specialist for that advice. |
| `docs/ARCHITECTURE.md:160` Failed account look-ups hand off. | `src/deploydesk/answer.py:886–934,1042–1045` | The failed read takes the code-owned handoff. |
| `docs/ARCHITECTURE.md:160` The answer model can miss a handoff. | `README.md:299–317` | The scorecard separates handoff misses from false positives. The live reference runs show zero misses. |
| `docs/ARCHITECTURE.md:160` The measurements count handoff misses. | `README.md:299–317` | The scorecard reports misses and recall. |
| `docs/ARCHITECTURE.md:161` A question gets at most one search and three search or account actions in all. | `src/deploydesk/answer.py:166–169,823–838` | Default action limit: three. A search can happen once. |
| `docs/ARCHITECTURE.md:161` DeployDesk writes one draft, plus at most one revision if answer review is on. | `src/deploydesk/answer.py:761–817,945–964,1199–1224` | **Doesn't hold** (04). Gate and empty-search paths may write zero drafts. |
| `docs/ARCHITECTURE.md:161` Each draft gets up to two repairs. | `src/deploydesk/answer.py:170–171,1329–1358` | Default: two repairs. |
| `docs/ARCHITECTURE.md:161` Answer review reads at most two drafts. | `src/deploydesk/answer.py:1199–1235` | Only the first reading can request a revision. |
| `docs/ARCHITECTURE.md:161` The request time budget defaults to 120 seconds. | `src/deploydesk/config.py:35–36,94–100` | Default: 120 seconds. |
| `docs/ARCHITECTURE.md:161` Before a draft or repair, DeployDesk declines if the call might not finish within the time budget. | `src/deploydesk/request_calls.py:84–89,131–135`, `src/deploydesk/answer.py:963–967,1018–1019` | **Doesn't hold** (05). The gate checks time left against the configured waits. A started call can run over. |
| `docs/ARCHITECTURE.md:161` A recognized change request costs no model call. | `src/deploydesk/answer.py:761–817` | The gate handles the request before model work. |
| `docs/ARCHITECTURE.md:161` The HTTP API allows its key 30 requests per minute by default. | `src/deploydesk/config.py:30–34`, `src/deploydesk/auth.py:69–101,118–140` | Default: 30 requests in a 60-second window per key. |
| `docs/ARCHITECTURE.md:483` Gate is left and answer returned right. | `docs/ARCHITECTURE.md:489–535`, `src/deploydesk/answer.py:1575,1612` | Chromium render: far-left entry and far-right exit. |
| `docs/ARCHITECTURE.md:484` Observe returns completed look-ups and searches to plan along the top. | `docs/ARCHITECTURE.md:496–516`, `src/deploydesk/answer.py:880–884,930–942,1591–1602` | Chromium render: the solid arc goes across the upper left and enters plan from above. |
| `docs/ARCHITECTURE.md:485` Validate, review and abstain check the draft and finish the request. | `src/deploydesk/answer.py:990–1046,1130–1145,1148–1235` | Validation runs in code, answer review may follow, and the decline step returns the decline. |
| `docs/ARCHITECTURE.md:486` The diagram shows every route and a test compares them. | `docs/ARCHITECTURE.md:507–525`, `tests/test_architecture_doc.py:304–330` | The test compares diagram edges with LangGraph's graph. |
| `docs/ARCHITECTURE.md:613` All named records have been read and a search has run before the first draft. | `src/deploydesk/answer.py:823–838,1247–1258` | The planner waits until no look-up remains and the searched flag is true. |
| `docs/ARCHITECTURE.md:613–614` The answer model writes the first draft. | `src/deploydesk/answer.py:945–963` | The first generation uses the draft prompt. |
| `docs/ARCHITECTURE.md:677–678` A revision prompt includes the earlier draft and answer review's critique as data. | `src/deploydesk/answer.py:363–380,948–955` | Both go through ordinary text rendering. |
| `docs/ARCHITECTURE.md:678–679` At most one first draft and one revision. | `src/deploydesk/answer.py:1199–1224,1603–1610` | One revisit of generation through answer review. |
| `docs/ARCHITECTURE.md:708` A failed check gives the answer model a repair call. | `src/deploydesk/answer.py:1335–1359,1375–1391` | **Doesn't hold** (01). The time check or a spent allowance can stop the call. |
| `docs/ARCHITECTURE.md:708–709` Each draft gets up to two repairs. | `src/deploydesk/answer.py:170–171,1329–1358` | Default: two. |
| `docs/ARCHITECTURE.md:710` Max parse attempts counts the first reply and defaults to three. | `src/deploydesk/answer.py:170–171,204–214,1329–1335` | Three slots, including the first. |
| `docs/ARCHITECTURE.md:710–711` Each repair sends the draft prompt with question, chunks and look-ups. | `src/deploydesk/answer.py:353–380,418–424,1338–1358` | Both an ordinary repair and a larger retry include the original task. |
| `docs/ARCHITECTURE.md:712` Each repair sends only the latest failed reply. | `src/deploydesk/answer.py:1338–1358`, `tests/test_answer.py:1497–1538` | **Doesn't hold** (03). Ordinary repairs send the latest reply. The larger retry sends no partial reply. |
| `docs/ARCHITECTURE.md:713` Each repair sends the reason for the latest reply. | `src/deploydesk/answer.py:1338–1358` | **Doesn't hold** (03). The larger retry sends no reason. |
| `docs/ARCHITECTURE.md:714` Code writes the reason. | `src/deploydesk/answer.py:1476–1490` | The formatter supplies the notice. |
| `docs/ARCHITECTURE.md:714` The reason comes in four forms. | `src/deploydesk/answer.py:1476–1490` | Four ordinary repair messages. |
| `docs/ARCHITECTURE.md:715` One form lists cited chunks outside the search. | `src/deploydesk/answer.py:434–439,1478–1481` | It lists the rejected document and chunk pairs. |
| `docs/ARCHITECTURE.md:716` One form says there is no citation and no handoff. | `src/deploydesk/answer.py:161–163,1460–1483` | The missing-citation rule uses a fixed instruction. |
| `docs/ARCHITECTURE.md:717` One form names the fields that do not fit. | `src/deploydesk/answer.py:1484–1488` | Uses the validation error locations and messages. |
| `docs/ARCHITECTURE.md:718` One form says the reply is not valid JSON. | `src/deploydesk/answer.py:165,427–431,1484–1490` | The JSON parsing failure uses the fixed sentence. |
| `docs/ARCHITECTURE.md:719` The cited ids come from the reply and are escaped like it. | `src/deploydesk/answer.py:418–439,1478–1481`, `src/deploydesk/prompting.py:192–216` | The renderer escapes both text fields. |
| `docs/ARCHITECTURE.md:720` A cut-off reply gets no reason in the retry prompt. | `src/deploydesk/answer.py:1338–1344` | The original prompt is reused. |
| `docs/ARCHITECTURE.md:720` The retry resends that prompt with a larger limit. | `src/deploydesk/answer.py:1338–1344,1380–1386` | Default output allowance grows from 700 to 1,400 tokens if the call starts. |
| `docs/ARCHITECTURE.md:721` Only one call per question can use the larger limit. | `src/deploydesk/request_calls.py:84–98`, `src/deploydesk/answer.py:1338–1344` | The shared flag is set when the call starts. |
| `docs/ARCHITECTURE.md:721–722` If already used or out of repairs, hand off because the reply was too long. | `src/deploydesk/answer.py:1338–1340,1429–1443` | The handoff reason is answer_truncated. |
| `docs/ARCHITECTURE.md:740` Evidence still missing after the last repair leads to a decline. | `src/deploydesk/answer.py:1414–1426,1494–1507` | Both final citation failures lead there. |
| `docs/ARCHITECTURE.md:745–746` Still unreadable, a cut-off reply that cannot be retried, or a failed repair call leads to a handoff. | `src/deploydesk/answer.py:1338–1340,1387–1426` | **Doesn't hold** (06). A deadline can stop the retry, in which case code declines. The other paths hold. |
| `docs/ARCHITECTURE.md:774` The first “revise” leads to generation if max_steps is above one. | `src/deploydesk/answer.py:1199–1224` | By default it is three. The first draft accounts for one call. |
| `docs/ARCHITECTURE.md:775` The critique goes to the answer model as data. | `src/deploydesk/answer.py:371–380`, `src/deploydesk/prompting.py:192–194` | Ordinary text rendering escapes it. |
| `docs/ARCHITECTURE.md:779` The first “revise” declines if the Python caller set max_steps to one. | `src/deploydesk/answer.py:1199–1235` | The first draft spends the only allowed draft call for this test. |
| `docs/ARCHITECTURE.md:830` Parse budget exhausted covers an unreadable final reply. | `src/deploydesk/answer.py:1414–1426` | The unreadable final reply hands off. |
| `docs/ARCHITECTURE.md:830–831` A decline for a citation failure records the same reason beside its deficiency. | `src/deploydesk/answer.py:1020–1029,1130–1136,1414–1426` | The reason is parse_budget_exhausted, with either missing_evidence or unmet_subquestion. |
| `docs/ARCHITECTURE.md:849–850` The trace holds searches, look-ups, their causes, validation results and review verdicts with reasons. | `src/deploydesk/answer.py:936–942,1020–1039,1205–1210`, `src/deploydesk/schema.py:430–479` | Observation records planner_fetch. Validation and review have their own trace entries. |
| `docs/ARCHITECTURE.md:850–852` The trace holds the checked draft, citations, skipped review and cause, final choice and its details. | `src/deploydesk/answer.py:1049–1067,1185–1196`, `src/deploydesk/schema.py:430–479` | The saved answer trace carries those fields, when applicable. |
| `docs/ARCHITECTURE.md:2154` The empty-search ADR says to decline at once. | `docs/adr/0056-an-empty-search-declines-at-once.md:1–35` | It does. |
| `docs/ARCHITECTURE.md:2155` The single-search ADR limits questions to one search. | `docs/adr/0057-each-question-searches-once.md:34–51` | That part still applies. |
| `docs/ARCHITECTURE.md:2156` The new ADR link says each repair is told the reason. | `docs/adr/0058-two-repairs-each-told-the-reason.md:53–54`, `src/deploydesk/answer.py:1338–1344` | **Doesn't hold** (03). The ADR describes the larger retry exception. |
| `docs/ARCHITECTURE.md:515` Removal of the validate-to-plan arrow. | `src/deploydesk/answer.py:1603–1607`, `tests/test_architecture_doc.py:304–330` | The graph and the tracked diagram both lack that edge. |

## Reference, running guide, brief and threat model

| Statement | Where it holds | Value on today's data |
| --- | --- | --- |
| `docs/reference.md:239` The default maximum is two draft calls and four repairs. | `tests/test_request_calls.py:68–111` | The six-call regression reaches all six. |
| `docs/reference.md:240` The first draft call writes the draft. | `src/deploydesk/answer.py:945–963` | Uses answer_draft.txt. |
| `docs/reference.md:241` Only answer review can request the second draft, a revision. | `src/deploydesk/answer.py:1199–1224,1608–1612` | The first “revise” is the sole route. |
| `docs/reference.md:242` Each draft gets up to two repair calls. | `src/deploydesk/answer.py:170–171,1329–1358` | Default: two. |
| `docs/reference.md:243` Answer review adds at most two review calls. | `src/deploydesk/answer.py:1199–1235`, `tests/test_answer_review.py:686–705` | Two readings in the limit test. |
| `docs/reference.md:243` The deadline can stop a question sooner. | `src/deploydesk/request_calls.py:84–89`, `tests/test_step_events.py:548–566` | The stopped second repair leaves one counted repair. |
| `docs/reference.md:249–250` A provider cut-off gets a larger reply request. | `src/deploydesk/answer.py:1338–1344,1380–1391` | **Doesn't hold** (07). It can start only with a repair left, the larger retry unused and time for a call. |
| `docs/reference.md:252` The larger retry uses one repair. | `src/deploydesk/answer.py:1380–1386`, `src/deploydesk/request_calls.py:90–98` | The started call counts as a repair. |
| `docs/reference.md:252–253` The larger retry repeats the full original prompt without a reason. | `src/deploydesk/answer.py:1338–1344` | No partial reply or reason goes with it. |
| `docs/reference.md:255` DeployDesk hands off when the cut-off reply cannot be retried. | `src/deploydesk/answer.py:1338–1344,1387–1391,1429–1443` | **Doesn't hold** (06). The exhausted allowance hands off. A time refusal declines. |
| `docs/reference.md:255–256` Exhausting the larger retry or the repair slots makes a cut-off reply ineligible. | `src/deploydesk/answer.py:1338–1344` | Either condition prevents another larger call. |
| `docs/reference.md:256–257` A handoff asks a billing specialist to answer. | `src/deploydesk/answer.py:1433–1439` | The returned text says exactly that. |
| `docs/reference.md:257–258` The caller is told the answer was too long. | `src/deploydesk/answer.py:1433–1439` | The handoff says it was too long to return in full. |
| `docs/reference.md:258` The reason is answer_truncated. | `src/deploydesk/answer.py:1432–1442` | That is the recorded reason for the handoff. |
| `docs/reference.md:284` The “revise” verdict causes the answer model to rewrite with the critique. | `src/deploydesk/answer.py:948–955,1199–1235` | **Doesn't hold** (08). Only the first review can request a revision, and deadline or max_steps=1 can prevent the call. |
| `docs/reference.md:284–285` A revision is the second draft call. | `src/deploydesk/answer.py:945–964,1199–1224` | Correct when allowed to start. |
| `docs/reference.md:297` Either “insufficient evidence” verdict declines. | `src/deploydesk/answer.py:1225–1235,1241–1244` | Both readings can decline this way. |
| `docs/reference.md:298` A Python caller setting max_steps=1 allows no revision. | `src/deploydesk/answer.py:1199–1204,1284–1288` | One draft call already uses that allowance. |
| `docs/reference.md:298–299` A first “revise” then declines. | `src/deploydesk/answer.py:1218–1235` | The review is rejected as an unmet subquestion. |
| `docs/running.md:147–148` Answer review can ask for one revision. | `src/deploydesk/answer.py:1199–1224` | Only a first reading can request one. |
| `docs/running.md:1601` A question makes at most six calls to the answer model. | `tests/test_request_calls.py:68–111` | Two drafts and four repairs, with transport attempts tracked separately. |
| `docs/running.md:1601–1602` It makes one draft and revises only at answer review's request. | `src/deploydesk/answer.py:850–884,1199–1224` | **Doesn't hold** (04). The empty search in this group needs no draft. Only answer review asks for a revision. |
| `docs/running.md:1602` Each draft can have up to two repair calls. | `src/deploydesk/answer.py:170–171,1329–1358` | Default: two. |
| `docs/running.md:1602–1603` Unreadable, cut-off or citation-failing replies can bring a repair. | `src/deploydesk/answer.py:1338–1358` | Those are the three classes in the guide. |
| `docs/running.md:4339–4340` A loop is one or more repeatable steps. | `site/cost/index.html:221–243` | Look-ups/searches, repairs and revision are shown. |
| `docs/running.md:4340–4341` Each loop is an arrow with words beside it. | `site/cost/index.html:221–243`, `site/css/cost.css:399–578` | The browser shows three diagram arrows with accompanying text. |
| `docs/running.md:4341–4342` Each loop has a way out leading to a step that ends the question when the loop cannot repeat. | `site/cost/index.html:226–241` | The picture has four exits. The sentence describes this drawing. |
| `docs/running.md:4342` The repair loop has two ways out. | `site/cost/index.html:234–235` | Decline or Hand off. |
| `docs/running.md:4342–4343` The box has rows for look-ups/searches and repairs per draft. | `site/cost/index.html:248–267`, `site/data/limits.json:14–20` | Live values: three and two. |
| `docs/running.md:4343–4344` The repair asks again after a failed check and gives a reason. | `src/deploydesk/answer.py:1338–1358` | **Doesn't hold** (03). Larger retry uses just the original prompt. |
| `docs/running.md:4344–4345` The answer model is the language model that drafts answers. | `src/deploydesk/answer.py:945–964` | It handles first drafts and revisions. |
| `docs/running.md:4468` The test moves the repair loop's words and its last exit. | `dev/demo-site/checks/cost.mjs:1268–1274` | Moves both by three em. |
| `docs/running.md:4468–4469` It empties a second loop's arrow. | `dev/demo-site/checks/cost.mjs:1275` | Removes the look-up arrow's children. |
| `docs/running.md:4469–4470` It removes the third loop's words and moves its way out away. | `dev/demo-site/checks/cost.mjs:1276–1283` | The revision loop is the third. |
| `docs/discovery-brief.md:153–154` If either of the named citation checks fails, the answer model is asked to fix it with a reason. | `src/deploydesk/answer.py:1347–1359,1387–1391,1478–1483` | **Doesn't hold** (01). An ordinary eligible repair has the reason. The deadline can prevent a call. |
| `docs/discovery-brief.md:154` At most two tries per draft. | `src/deploydesk/answer.py:170–171,1329–1358` | Default: at most two repairs. |
| `docs/discovery-brief.md:155` DeployDesk declines if the draft still fails. | `docs/discovery-brief.md:150–155`, `src/deploydesk/answer.py:1414–1426,1494–1507` | The preceding sentence identifies the two citation checks. Those failures decline. |
| `docs/discovery-brief.md:163–164` If the second reading does not accept, DeployDesk declines without revising again. | `src/deploydesk/answer.py:1174–1197,1199–1235` | Valid non-acceptance verdicts decline. The next sentence covers an unavailable or unusable reading. |
| `docs/discovery-brief.md:164–165` If answer review cannot be reached or its reply is unreadable, the checked draft goes out anyway. | `src/deploydesk/answer.py:1174–1197` | Returns the checked draft and records that answer review was skipped. |
| `docs/threat-model.md:445–446` Each citation must name a chunk that search returned. | `src/deploydesk/answer.py:434–439` | The document and chunk pair must be present. |
| `docs/threat-model.md:446` A failing draft gets up to two repairs, each told what failed. | `src/deploydesk/answer.py:170–171,1338–1358` | **Doesn't hold** (03). The limit holds. The larger retry has no reason. |
| `docs/threat-model.md:446–447` Evidence still missing at the end leads to a decline. | `src/deploydesk/answer.py:1414–1426,1494–1507` | Unknown or missing citations trigger the decline. |
| `docs/threat-model.md:450` The named test covers the ending after the last repair. | `tests/test_step_events.py:475–498` | Covers handoff and missing-evidence decline. |
| `docs/threat-model.md:480–481` At most three fetch actions, two drafts with up to two repairs each, and two answer-review calls. | `src/deploydesk/answer.py:166–171,823–838,1199–1235`, `tests/test_answer_review.py:686–705` | Defaults and supported request limits hold. |
| `docs/threat-model.md:481–482` Answer review alone asks for the second draft, a revision. | `src/deploydesk/answer.py:1199–1224,1603–1610` | No path from the check to generation. |
| `docs/threat-model.md:484` The named test covers two fully repaired drafts before a second-review decline. | `tests/test_answer_review.py:686–705` | Asserts two drafts, four repairs and two readings. |

## Decision index

| Statement | Where it holds | Value on today's data |
| --- | --- | --- |
| `docs/adr/README.md:72` The check tests format and citations. | `src/deploydesk/answer.py:427–439` | The check enforces JSON form and evidence membership. |
| `docs/adr/README.md:72` It formerly sent the draft back to search, then back only to write a new draft. | `docs/adr/0011-runtime-validator.md:14–20`, `docs/adr/0057-each-question-searches-once.md:23–42`, `src/deploydesk/answer.py:1603–1607` | ADR-0057 stopped the second search. ADR-0058 removes the new draft. |
| `docs/adr/README.md:73` A repair is another model request for a reply that passes. | `src/deploydesk/answer.py:1347–1359,1380–1386` | The retry is a repair call. |
| `docs/adr/README.md:73` From ADR-0058 each repair gives a reason and each draft gets at most two. | `src/deploydesk/answer.py:170–171,1338–1358` | **Doesn't hold** (03). Up to two by default. A larger retry carries no reason. |
| `docs/adr/README.md:238` ADR-0011 let code send a draft back to search within the same limits. | `docs/adr/0011-runtime-validator.md:14–20` | Historical route. |
| `docs/adr/README.md:238` ADR-0056 skips the check on empty search. | `docs/adr/0056-an-empty-search-declines-at-once.md:1–35`, `src/deploydesk/answer.py:880–884` | Empty search still goes straight to the decline. |
| `docs/adr/README.md:238` ADR-0057 replaced second search with a new draft from existing chunks. | `docs/adr/0057-each-question-searches-once.md:34–50` | Historical route. |
| `docs/adr/README.md:238` ADR-0058 repairs the draft in place. | `src/deploydesk/answer.py:1335–1359,1603–1607` | No second draft after the check. |
| `docs/adr/README.md:283` ADR-0057 limits search to once. | `docs/adr/0057-each-question-searches-once.md:34–50`, `src/deploydesk/answer.py:831–838` | Still true. |
| `docs/adr/README.md:283` ADR-0057 returned to draft after the check and declined on an insufficient-evidence review. | `docs/adr/0057-each-question-searches-once.md:34–50` | Historical routing decision correctly summarized. |
| `docs/adr/README.md:283` ADR-0058 replaces the new draft after a citation failure with a reasoned second repair. | `src/deploydesk/answer.py:1347–1359,1603–1607` | A second ordinary repair can start with the latest reason. No return to planning. |
| `docs/adr/README.md:284` ADR-0058 title promises a reason for each repair. | `docs/adr/0058-two-repairs-each-told-the-reason.md:53–54`, `src/deploydesk/answer.py:1338–1344` | **Doesn't hold** (03). The larger retry has no reason. |
| `docs/adr/README.md:284` ADR-0058 gives up to two, each with a reason, and removes the failed check's new draft. | `src/deploydesk/answer.py:170–171,1338–1358,1603–1607` | **Doesn't hold** (03). The larger retry has no reason. The cap and route changes hold. |

## ADR-0058

| Statement | Where it holds | Value on today's data |
| --- | --- | --- |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:1` Title promises the check's reason for each of up to two repairs. | `src/deploydesk/answer.py:170–171,1338–1358` | **Doesn't hold** (03). The larger retry has no reason. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:3` Status is Accepted. | `dev/milestones/milestone-12-ring10-recorded-mode.md:1175–1206` | The milestone records the person's decision. The file is in the working tree. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:4` Date is 2026-12-06. | `dev/milestones/milestone-12-ring10-recorded-mode.md:1192–1194`, `prompt_loop/data/history.jsonl:28` | The same date appears in F1 and the prompt history. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:5–6` Partially supersedes ADR-0057's new draft. | `docs/adr/0057-each-question-searches-once.md:34–50`, `src/deploydesk/answer.py:1603–1607` | Old new-draft route removed. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:6` The ADR-0057 answer review rule still holds. | `docs/adr/0057-each-question-searches-once.md:49–56`, `src/deploydesk/answer.py:1225–1235` | Insufficient evidence still declines at once. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:10–11` DeployDesk answers from short chunks returned by search. | `src/deploydesk/answer.py:850–876,353–360` | Returned chunks go into the draft prompt. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:11–12` The answer model drafts from the chunks. | `src/deploydesk/answer.py:945–963` | The draft call receives the evidence. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:12` The check tests form and citations. | `src/deploydesk/answer.py:427–439` | Both checks run in code. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:12–13` A reply that fails gets a call called a repair. | `src/deploydesk/answer.py:1335–1359,1380–1391` | **Doesn't hold** (01). A repair may be prevented by the allowance or time check. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:15` Before F1 each draft got one repair. | `docs/adr/0057-each-question-searches-once.md:9–19` | One by default before F1. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:15–17` A still-failed citation sent the question back to planning. | `docs/adr/0057-each-question-searches-once.md:9–19,34–50` | The old route could return while a draft was left. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:18` ADR-0011 sent a question back for another search. | `docs/adr/0011-runtime-validator.md:14–20`, `docs/adr/0057-each-question-searches-once.md:13–19` | Historically correct. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:19` ADR-0057 removed that search because it returned the same chunks. | `docs/adr/0057-each-question-searches-once.md:23–32` | Nine repeated searches returned the same chunks in the same order. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:19–20` It kept up to three drafts from the same chunks. | `docs/adr/0057-each-question-searches-once.md:34–50` | The old planner could redraft until it used three. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:22` The new draft sent the first draft's prompt unchanged. | `docs/adr/0057-each-question-searches-once.md:37–50`, `dev/milestones/milestone-12-ring10-recorded-mode.md:1175–1179` | The old new draft reused the question and evidence. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:22–23` It got no new evidence or failure reason. | `docs/adr/0057-each-question-searches-once.md:37–50`, `dev/milestones/milestone-12-ring10-recorded-mode.md:1175–1179` | Historical route. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:23–24` The old repair's fixed note did not describe the empty-citation case. | `docs/adr/0057-each-question-searches-once.md:9–19`, `dev/milestones/milestone-12-ring10-recorded-mode.md:1180–1187` | The committed answer_repair.txt at 015f0fa uses the same note for every ordinary repair. It names parse and outside-context errors. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:24` ADR-0057 counted six saved runs out of 2,829 traces taking the route. | `docs/adr/0057-each-question-searches-once.md:27–32` | Six after validation, three other repeats after answer review. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:24–25` The new draft passed three times and handed off once. | `docs/adr/0057-each-question-searches-once.md:27–32` | The other two declined. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:25` No comparison with a second repair. | `docs/adr/0057-each-question-searches-once.md:27–32,187–204`, `dev/milestones/milestone-12-ring10-recorded-mode.md:1200–1202` | The comparison was absent from ADR-0057. The F1 plan calls for tests with a stand-in answer model. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:29–30` Up to two repairs per draft, each with the reason. | `src/deploydesk/answer.py:170–171,1338–1358` | **Doesn't hold** (03). The larger retry has no reason. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:30` The check never starts a new draft. | `src/deploydesk/answer.py:1603–1607` | The check routes only to decline, answer review or the end. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:32–34` Repairs send the draft prompt with question, each chunk and each look-up result. | `src/deploydesk/answer.py:353–380,418–424,1338–1358` | Both the ordinary repair and the larger retry send the draft's original prompt. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:35` Repairs send the latest failed reply alone. | `src/deploydesk/answer.py:1338–1358`, `tests/test_answer.py:1497–1538` | **Doesn't hold** (03). The larger retry carries no failed reply. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:36` Repairs send the latest reason. | `src/deploydesk/answer.py:1338–1358` | **Doesn't hold** (03). The larger retry carries no reason. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:38` Code writes four forms of reason. | `src/deploydesk/answer.py:1476–1490` | Four ordinary repair messages. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:40` One reason lists chunks that were cited but absent from search. | `src/deploydesk/answer.py:434–439,1478–1481` | Lists the rejected pairs. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:41` One reason is no citation and no handoff. | `src/deploydesk/answer.py:161–163,1460–1483` | Uses a fixed message. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:42` One reason names fields that do not fit. | `src/deploydesk/answer.py:1484–1488` | Uses validation locations and messages. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:43` One reason says the reply is invalid JSON. | `src/deploydesk/answer.py:165,427–431,1484–1490` | Uses a fixed message. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:47` The final unreadable reply leads to a code handoff. | `tests/test_step_events.py:475–498` | Broken JSON hands off after two repairs. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:48` The final reply with failed citations leads to a decline. | `tests/test_step_events.py:475–498` | Unknown citation declines after two repairs. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:52` Each question searches at most once. | `src/deploydesk/answer.py:831–838,856–876` | The searched flag prevents a second search. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:53` A cut-off reply gets no reason. | `src/deploydesk/answer.py:1338–1344` | The larger retry prompt omits it. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:53–54` The cut-off repair asks again with a larger limit once per question. | `src/deploydesk/answer.py:1338–1344`, `src/deploydesk/request_calls.py:84–98` | The shared flag tracks a started larger retry. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:55` Answer review can ask for one revision. | `src/deploydesk/answer.py:1199–1224` | Only a first verdict can start one. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:55` The revision gets its own repairs. | `src/deploydesk/answer.py:945–987,1008–1017,1329–1335` | The check starts with fresh slots for the revised draft. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:56` The time budget and six-answer-model-call maximum stay. | `src/deploydesk/config.py:35–36`, `src/deploydesk/request_calls.py:84–89`, `tests/test_request_calls.py:68–111` | Default 120 seconds and two drafts plus four repairs. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:60–61` Chunk ids from a reply and the reply itself are escaped in the prompt. | `src/deploydesk/answer.py:418–439,1478–1481`, `src/deploydesk/prompting.py:192–216` | Both inserted fields pass through the same escape. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:62` The reason copies no reply text beyond cited ids. | `src/deploydesk/answer.py:1478–1488` | The citation form includes the document id and chunk id. Shape validation uses the location and message after excluding the original input and context. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:66–67` The final failed repair test covers unreadable and unknown-chunk replies. | `tests/test_step_events.py:475–498` | Both test cases check the last route and the call counts. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:68–69` The deadline test stops the second repair and declines. | `tests/test_step_events.py:548–566` | It sees one draft, one repair and no_time_left. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:70–71` A revision fails its two repairs and declines in the named test. | `tests/test_answer_review.py:200–224` | The citation-failing revision consumes both repairs. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:75` The trace counts up to two repairs per draft. | `src/deploydesk/answer.py:1008–1017,1329–1358`, `src/deploydesk/request_calls.py:84–107`, `tests/test_request_calls.py:68–111` | Counts are stored by role for the whole question. Two drafts can total four repairs. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:76` The check-plan event arrow goes. | `src/deploydesk/step_events.py:77–88`, `src/deploydesk/answer.py:1603–1607` | Removed from the route map. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:76–77` The old loop_again_rule field goes and a rejected reply uses repair_reason. | `src/deploydesk/schema.py:192–218,257–265`, `src/deploydesk/answer.py:1082–1097,1422–1425` | Rejected replies carry the citation reason. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:77–78` Old recordings with the field still load. | `tests/offline/test_demo_data.py:92–104` | Compatibility test loads all three old field positions and ignores them. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:79–80` The prompt history records change-0004 for answer_repair.txt by hand. | `prompt_loop/data/history.jsonl:28` | The entry names the file and hand edit. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:86` Before diagram title. | `docs/adr/0058-two-repairs-each-told-the-reason.md:89–105`, `docs/adr/0057-each-question-searches-once.md:9–19` | This diagram describes the earlier check. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:90` The answer model writes a draft, which the check reads. | `docs/adr/0057-each-question-searches-once.md:9–19` | Historical draft-to-check route. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:90` A failed reply got one repair. | `docs/adr/0057-each-question-searches-once.md:9–19` | Old default was one. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:90` A failed repaired citation with a draft left went back to planning, then to a new draft from the same chunks. | `docs/adr/0057-each-question-searches-once.md:34–50` | Old route. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:90` A citation failure with no draft left declined. | `docs/adr/0057-each-question-searches-once.md:34–50` | Old exit. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:90` A still unreadable reply handed off. | `docs/adr/0011-runtime-validator.md:14–20`, `docs/adr/0057-each-question-searches-once.md:9–19` | Old handoff for that branch. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:91` “Plan the next step”, before. | `docs/adr/0057-each-question-searches-once.md:34–50`, `dev/demo-design/storyboard.toml:46–69` | The label identifies planning. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:92` “Write a draft”, before. | `docs/adr/0057-each-question-searches-once.md:34–50`, `dev/demo-design/storyboard.toml:91–98` | The label identifies drafting. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:93` “Check the result”, before. | `docs/adr/0057-each-question-searches-once.md:9–19`, `dev/demo-design/storyboard.toml:100–106` | The label identifies validation in code. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:94` “Repair”, before. | `docs/adr/0057-each-question-searches-once.md:9–19` | The old check used one ordinary repair slot by default. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:95` “Review, if switched on”, before. | `docs/adr/0057-each-question-searches-once.md:49–56` | A successful check proceeds to optional answer review. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:96` “Decline”, before. | `docs/adr/0057-each-question-searches-once.md:34–50` | The label identifies the missing-evidence ending. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:97` “Hand off”, before. | `docs/adr/0011-runtime-validator.md:14–20`, `docs/adr/0057-each-question-searches-once.md:9–19` | The label identifies the unreadable reply's ending. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:98` “Search done” leads from planning to drafting. | `docs/adr/0057-each-question-searches-once.md:34–50` | The old planner reused the chunks for a new draft. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:100` “Fails, no repair yet” leads to repair. | `docs/adr/0057-each-question-searches-once.md:9–19` | Old default: one ordinary repair per draft. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:102` “Evidence missing, a draft left” returns to planning. | `docs/adr/0057-each-question-searches-once.md:34–50` | Old route. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:103` “Evidence missing, no draft left” goes to decline. | `docs/adr/0057-each-question-searches-once.md:34–50` | Old exit at the draft limit. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:104` “Still can't be read” goes to handoff. | `docs/adr/0011-runtime-validator.md:14–20` | That exit handles unparseable final replies. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:105` The before check can go to answer review. | `docs/adr/0057-each-question-searches-once.md:49–56` | A successful check continues to that step. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:114` After diagram title. | `docs/adr/0058-two-repairs-each-told-the-reason.md:117–132`, `src/deploydesk/answer.py:1603–1607` | This diagram describes the current check. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:118` The answer model writes a draft and code checks it. | `src/deploydesk/answer.py:945–964,1345–1349` | Current draft-to-check route. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:118` A failure gets up to two reasoned repairs. | `src/deploydesk/answer.py:1338–1358,1387–1391` | **Doesn't hold** (01). A larger retry gets no reason, and the deadline can stop an otherwise due call. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:118` Final missing evidence declines. | `src/deploydesk/answer.py:1414–1426,1494–1507` | Citation failure is a decline. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:118` Still unreadable goes to handoff. | `src/deploydesk/answer.py:1414–1426` | Final unreadable reply hands off. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:118` Nothing goes back to planning. | `src/deploydesk/answer.py:1603–1610` | Correct within this check diagram. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:119` “Plan the next step”, after. | `src/deploydesk/answer.py:820–842` | The label identifies planning. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:120` “Write a draft”, after. | `src/deploydesk/answer.py:945–963` | The label identifies drafting. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:121` “Check the result”, after. | `src/deploydesk/answer.py:990–1046` | The label identifies validation in code. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:122` “Repair”, after. | `src/deploydesk/answer.py:1380–1386` | The arrow leads to a repair call. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:123` “Review, if switched on”, after. | `src/deploydesk/answer.py:1159–1173` | The step returns a checked draft immediately when review is off. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:124` “Decline”, after. | `src/deploydesk/answer.py:1130–1143` | The label identifies the decline. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:125` “Hand off”, after. | `src/deploydesk/answer.py:1414–1443` | The label identifies the handoff. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:126` “Search done” leads to drafting. | `src/deploydesk/answer.py:823–838` | The first draft follows a successful search and required look-ups. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:128` “Fails, a repair left” leads to repair. | `src/deploydesk/answer.py:1338–1358,1387–1391` | **Doesn't hold** (01). A repair slot alone cannot authorize a larger retry or bypass the time check. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:129` “With the reason” appears on the arrow from repair back to check. | `src/deploydesk/answer.py:1358,1380–1405` | **Doesn't hold** (09). The reason goes to the model on the outgoing call. The reply returns to the check. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:130` “Evidence still missing after the last repair” leads to decline. | `src/deploydesk/answer.py:1414–1426,1494–1507` | Both citation failures. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:131` “Still can't be read after the last repair” leads to handoff. | `tests/test_step_events.py:475–498` | Broken JSON follows this arrow. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:132` A checked draft can reach answer review. | `src/deploydesk/answer.py:1139–1145,1159–1168` | It passes through the review step, even with review switched off. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:139–140` A failed reply stays within the check for a reasoned second repair. | `src/deploydesk/answer.py:1338–1358,1387–1391,1603–1607` | **Doesn't hold** (01). The check keeps the repair in place when one is allowed. Some failures hand off or decline before a second call. |

## ADR-0058 worked example

| Statement | Where it holds | Value on today's data |
| --- | --- | --- |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:144,146` The failure being illustrated is a citation to a chunk the search did not return. | `tests/test_step_events.py:41–48,457–472`, `data/corpus/late-payment-fees.md:14–17`, `site/data/policies.json:366–375` | The illustrated fee is in chunk-1. The test similarly returns a chunk with the needed evidence while its first two replies cite another id. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:150` Description says the question is about a late fee on a bank-transfer invoice. | `data/corpus/late-payment-fees.md:14–17`, `tests/test_step_events.py:41–43` | The illustration uses a real chunk from the policy. The test uses a shorter fixture question. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:150` Description says planning starts the search. | `src/deploydesk/answer.py:823–838`, `tests/test_step_events.py:41–43,54–57` | The question has no account id and the first search has not run. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:150` Description says the first draft cites a chunk outside the returned results. | `tests/test_step_events.py:41–48,460–462`, `site/data/policies.json:366–375` | The test cites outside-search and the illustration depicts chunk-9. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:150` Description says the first repair goes with the reason and the reply repeats the invalid citation. | `src/deploydesk/answer.py:1351–1358`, `tests/test_step_events.py:460–472` | The stand-in repeats the reply. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:150` Description says the second repair receives the same reason. | `src/deploydesk/answer.py:1478–1481`, `tests/test_step_events.py:460–472` | The repeated document and chunk pair formats the same way. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:150` Description says the final reply cites a returned chunk, passes and goes out. | `tests/test_step_events.py:42–48,464–472` | The test sees the ordinary path to the answer. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:157,170` Step 1 asks about a late fee on a bank-transfer invoice. | `data/corpus/late-payment-fees.md:14–17`, `tests/test_step_events.py:41–43,457–462` | The policy answers the illustrated question. The test asks “When do I need to pay?” |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:151` “Support agent”. | `site/index.html:40–56` | The person asking the question. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:152` “Plan the next step”. | `src/deploydesk/answer.py:820–842` | The planner decides to search first. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:153` “Search the policies”. | `src/deploydesk/answer.py:850–884` | The search returns the policy chunks. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:154` “Write a draft”. | `src/deploydesk/answer.py:945–963` | The draft step builds and sends the model prompt. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:155` “Check the result”. | `src/deploydesk/answer.py:990–1046` | The check reads each reply. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:156` “Answer model”. | `src/deploydesk/answer.py:957–964,1380–1386` | It writes the draft and the subsequent repairs. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:171` Answer review is off by default. | `src/deploydesk/config.py:532–551`, `src/deploydesk/answer.py:1159–1168`, `tests/test_step_events.py:457–472` | The example needs no reviewer client. The test passes through review to return the answer. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:158,172` Step 2 starts search because the question names no customer or invoice id. | `src/deploydesk/answer.py:823–838,1247–1258`, `tests/test_step_events.py:41–43,54–57` | Neither question has an id. The test supplies a fixed one-chunk retriever. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:159,172–173` The illustrated search returns late-payment-fees.md::chunk-1. | `site/data/policies.json:366–375`, `tests/test_step_events.py:42–43,54–57` | The policy chunk exists. The test instead supplies payment.md::chunk-0. Ranking for the illustrated query is not pinned by that test. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:173–174` The late fee applies 30 days after the due date. | `data/corpus/late-payment-fees.md:14–17`, `site/data/policies.json:373–375` | **Doesn't hold** (10). The policy requires a bank-transfer invoice still unpaid at that point. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:160–161` After search, the first draft prompt goes to the answer model. | `src/deploydesk/answer.py:831–838,945–963`, `tests/test_step_events.py:457–462` | The search is supplied by the test and the first call yields the first failing reply. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:162,175–176` Step 3 specifies Claude Sonnet 5.5 and cites chunk-1 plus an unknown chunk-9. | `README.md:311–313`, `site/data/policies.json:366–375`, `tests/test_step_events.py:41–49,457–462` | Sonnet is the illustrated model and was used for the live reference runs. The test uses a stand-in that cites only outside-search. The current policy export contains chunks 0 and 1, so chunk-9 cannot be returned. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:163,177` Step 4 sends the first repair with the prompt, reply and reason. | `src/deploydesk/answer.py:418–424,1351–1358`, `tests/test_step_events.py:460–472` | The first of the two repair calls follows the bad reply. The test does not assert the repair text. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:177–178` The reason names the illustrated unknown chunk and its document. | `src/deploydesk/answer.py:160,1478–1481`, `site/data/policies.json:366–375`, `tests/test_step_events.py:42–48` | The displayed reason is exactly what the formatter would write for that pair. The test's equivalent pair is outside-search (payment.md). |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:164,179` Step 5 still cites the unknown chunk. | `tests/test_step_events.py:48,460–462`, `site/data/policies.json:366–375` | The stand-in repeats outside-search. The example uses its parallel chunk-9. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:165,179–180` The second repair gives the same reason and only the latest reply. | `src/deploydesk/answer.py:1351–1358,1478–1481`, `tests/test_step_events.py:460–472`, `tests/test_answer.py:1497–1538` | The tested replies have the same failed pair. A separate test checks that the second prompt drops the first failed reply. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:166,181` Step 6 cites only the returned chunk and passes. | `tests/test_step_events.py:42–48,460–465`, `data/corpus/late-payment-fees.md:14–17` | The test's final reply cites its one fixture chunk. The policy's matching example chunk is chunk-1. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:167,181` The checked answer goes out with its citation. | `tests/test_step_events.py:44–47,460–472`, `src/deploydesk/answer.py:1159–1168` | The test sees the fixture's text and the route to the answer. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:182` The trace has one draft call, two repair calls and sufficient. | `tests/test_step_events.py:464–472` | Exact match. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:184` The named test is test_second_repair_can_pass. | `tests/test_step_events.py:457–472` | It is. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:184–185` The fixture uses a shorter question and its search returns one chunk. | `tests/test_step_events.py:41–43,54–57` | Six words and one chunk. It also uses different citation ids and only one citation per reply. |

## ADR-0058 alternatives and consequences

| Statement | Where it holds | Value on today's data |
| --- | --- | --- |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:189–190` A new draft with a reason would discard the failed reply and cost up to two calls. | `docs/adr/0057-each-question-searches-once.md:34–50`, `docs/adr/0058-two-repairs-each-told-the-reason.md:32–36` | This is an alternative. Its two-call price assumes the former draft-plus-one-repair rule. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:191–192` Keeping the old new draft would cost up to two calls and give no failure details. | `docs/adr/0057-each-question-searches-once.md:34–50`, `dev/milestones/milestone-12-ring10-recorded-mode.md:1175–1179` | The old new draft and possible repair account for two calls. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:193–194` Declining after one repair was rejected because three historic new drafts passed and one handed off. | `docs/adr/0057-each-question-searches-once.md:187–195` | It names six runs with those counts. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:195–196` Searching again with other words might find different evidence, and no gain is measured. | `docs/adr/0057-each-question-searches-once.md:187–195`, `dev/milestones/milestone-12-ring10-recorded-mode.md:1200–1202` | The repository records this as an unmeasured alternative. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:200` The second try costs one call and names what to fix. | `src/deploydesk/answer.py:1338–1358,1380–1391`, `tests/test_step_events.py:548–566` | **Doesn't hold** (03). A started ordinary second repair uses one call and has a reason. The larger variant has no reason, and a stopped call costs zero. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:201` No check-to-plan route remains, and the diagrams lose it. | `src/deploydesk/answer.py:1603–1607`, `src/deploydesk/step_events.py:77–88`, `site/index.html:148–170` | Removed from the graph and the home diagram. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:202` Nobody has measured the gain. | `dev/milestones/milestone-12-ring10-recorded-mode.md:1200–1202,1362–1373`, `docs/adr/0057-each-question-searches-once.md:27–32` | The prior runs measure the old route. The new tests exercise the revised routing without measuring a live gain. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:202` The route is rare and none of the frozen questions takes it. | `docs/adr/0057-each-question-searches-once.md:27–32` | **Doesn't hold** (15). The evidence covers the three November reference runs. Model replies could differ in a later run. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:203` The later reference run checks whether the scores fell. | `dev/milestones/milestone-12-ring10-recorded-mode.md:1362–1373` | A planned post-fix check, with no paid run in this review. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:204` The repair prompt changed outside the prompt loop. | `prompt_loop/data/history.jsonl:28`, `src/deploydesk/prompts/answer_repair.txt:1–6` | The history names a hand edit. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:205` Revisit if saved runs show the second repair losing where a new draft would have passed. | `docs/adr/0058-two-repairs-each-told-the-reason.md:187–194`, `dev/milestones/milestone-12-ring10-recorded-mode.md:1175–1202` | Future decision condition. The comparison has not been measured. |
| `docs/adr/0058-two-repairs-each-told-the-reason.md:206` Revisit if different search wording becomes possible. | `src/deploydesk/answer.py:831–838,1261–1279`, `docs/adr/0057-each-question-searches-once.md:187–190` | Future decision condition. Current code performs a single search. |

## Home and storyboard

| Statement | Where it holds | Value on today's data |
| --- | --- | --- |
| `site/index.html:124` Code checks that each cited chunk was found. | `src/deploydesk/answer.py:434–439` | The document and chunk pair must be present. |
| `site/index.html:124` A draft without a handoff must cite a chunk. | `src/deploydesk/schema.py:119–138` | Empty citations require a handoff. |
| `site/index.html:124` The check can ask for up to two repairs. | `src/deploydesk/answer.py:170–171,1329–1358` | Default: two. |
| `site/index.html:148` The arrows are over the steps and the first fourteen are drawn. | `site/index.html:148–171`, `site/js/loop.js:185–255`, `dev/demo-site/checks/home.mjs:220–236` | Fourteen on the home diagram before play. |
| `site/index.html:148–150` The nine left-out paths show when taken. | `site/index.html:165–180`, `site/js/loop.js:215–255` | Nine alternate paths follow the initial fourteen. The live region and caption describe the arrows hidden from screen readers. |
| `site/index.html:150–151` Screen readers skip this layer and use the live region and caption. | `site/index.html:151–152,179–195` | The SVG is aria-hidden and the surrounding text describes playback. |
| `site/index.html:165` The check-to-plan route is gone. | `src/deploydesk/answer.py:1603–1607`, `src/deploydesk/step_events.py:77–88` | There is no matching route in the graph or events. |
| `site/index.html:168` Only the first answer review asks for a revision. | `src/deploydesk/answer.py:1199–1224` | A second revise verdict declines. |
| `site/index.html:170` The check can repair unreadable or cut-off replies, unknown citations, or empty citations without a handoff. | `src/deploydesk/answer.py:1338–1358,1460–1473` | Four recorded reason categories are listed. |
| `site/index.html:170` A repair carries the check's reason and can happen twice for each draft. | `src/deploydesk/answer.py:170–171,1338–1358` | **Doesn't hold** (03). An ordinary repair carries the reason. A cut-off retry carries the original prompt alone. |
| `site/index.html:170` A cut-off reply is asked for again with a larger reply limit. | `src/deploydesk/answer.py:1338–1344,1380–1391` | **Doesn't hold** (07). It can start at most once if a repair and time remain. |
| `dev/demo-design/storyboard.toml:106` Code checks that each citation was found and requires a citation without a handoff. | `src/deploydesk/answer.py:434–439`, `src/deploydesk/schema.py:119–138` | Both rules match. |
| `dev/demo-design/storyboard.toml:106` It can ask for up to two repairs. | `src/deploydesk/answer.py:170–171,1329–1358` | Default: two. |
| `dev/demo-design/storyboard.toml:248` The decline arrow is taken when evidence is still missing after the last repair. | `src/deploydesk/answer.py:1414–1426,1494–1507`, `src/deploydesk/step_events.py:82–84` | Citation exhaustion leads to decline. |
| `dev/demo-design/storyboard.toml:256` A failed look-up, still unusable reply, or model failure uses the handoff arrow. | `src/deploydesk/answer.py:886–934,1394–1426`, `src/deploydesk/step_events.py:77–89` | **Doesn't hold** (02). Unreadable replies and model failures hand off. Citation failures decline. |
| `dev/demo-design/storyboard.toml:266` README label says the detailed diagram leaves out the revision arrow and repairs. | `README.md:435–439` | Matches the link key and text. |
| `dev/demo-design/storyboard.toml:270` Only the first reading can request a revision. | `src/deploydesk/answer.py:1199–1224` | One possible revision. |
| `dev/demo-design/storyboard.toml:275` The repair loop has the same README label. | `README.md:435–439` | Both omissions share that label. |
| `dev/demo-design/storyboard.toml:279` The loop covers unreadable and cut-off replies, unknown citations and empty citations without a handoff. | `src/deploydesk/answer.py:1338–1358,1460–1473` | The cases match. |
| `dev/demo-design/storyboard.toml:279` The check asks again with its reason up to twice. | `src/deploydesk/answer.py:170–171,1338–1358` | **Doesn't hold** (03). The larger retry has only the original prompt. |
| `dev/demo-design/storyboard.toml:279` The cut-off reply is asked for with a larger limit. | `src/deploydesk/answer.py:1338–1344,1380–1391` | **Doesn't hold** (07). It needs an unused larger retry, a repair slot and sufficient time. |
| `dev/demo-design/storyboard.toml:280` The loop carries the failed reply and reason to the answer model. | `src/deploydesk/answer.py:1338–1358`, `src/deploydesk/step_events.py:206–221` | **Doesn't hold** (03). Ordinary repairs carry the reply and reason in the prompt. The larger retry sends only the original prompt. The event carries a reason code. |
| `dev/demo-design/storyboard.toml:244` The check-to-plan entry, its label and its reason are removed. | `src/deploydesk/step_events.py:77–88`, `site/index.html:148–173` | The current route list has no such arrow. |

## Cost page and data

| Statement | Where it holds | Value on today's data |
| --- | --- | --- |
| `site/cost/index.html:192–193` The picture shows five steps from top to bottom and three loops. | `site/cost/index.html:221–245`, `site/css/cost.css:302–316` | Chromium shows five stations and three loop blocks. |
| `site/cost/index.html:193–194` Step names match the home loop. | `site/cost/index.html:221–245`, `site/index.html:83–146`, `dev/demo-site/checks/cost.mjs:1252–1258` | The browser test checks visible and screen-reader labels against the home names. |
| `site/cost/index.html:195–197` A loop has a marked arrow and marked words. | `site/cost/index.html:221–243` | Each has data-loop-arrow and data-loop-words. |
| `site/cost/index.html:197–198` The words start with the repeat condition. | `site/cost/index.html:225,233,240` | All three start with “If”. |
| `site/cost/index.html:198–200` Each loop has a marked way out for each ending shown. | `site/cost/index.html:226–241` | Four marked exits across three loops. |
| `site/cost/index.html:200` A way out starts with its condition. | `site/cost/index.html:226–241` | All four begin with “If”. |
| `site/cost/index.html:200–202` One wrapper holds a way out's arrow and destination sign. | `site/cost/index.html:226–241`, `site/css/cost.css:328–334` | The four wraps use way-to and the arrows use data-exit-arrow. |
| `site/cost/index.html:202–203` The arrow and sign wrap together. | `site/css/cost.css:320–334`, `dev/demo-site/checks/cost.mjs:1285–1293` | Their wrapper keeps the two on one row. |
| `site/cost/index.html:204–205` CSS draws arrows and places loop words and exits. | `site/css/cost.css:399–578` | The grid, path pieces, gaps and margins do this. |
| `site/cost/index.html:207–208` The look-up loop leaves Plan and returns, with an exit beside it. | `site/cost/index.html:221–226`, `site/css/cost.css:406–449` | The short loop has one exit. |
| `site/cost/index.html:209` The repair arrow leaves Check and returns. | `site/cost/index.html:231–235`, `site/css/cost.css:451–514` | The small turn returns into Check. |
| `site/cost/index.html:209–210` The repair stem goes down past both exits. | `site/cost/index.html:231–235`, `site/css/cost.css:488–497` | The stem spans the explanation and exits. |
| `site/cost/index.html:211–212` Revision rises from answer review on the right to the draft station. | `site/cost/index.html:237–242`, `site/css/cost.css:516–578` | One return loop uses the right lane. |
| `site/cost/index.html:212` Its way out stands below the arrow. | `site/cost/index.html:240–241`, `site/css/cost.css:531–557` | The exit has its own row under the branch. |
| `site/cost/index.html:213` A screen reader skips the arrows. | `site/cost/index.html:223–241` | The path spans carry aria-hidden. |
| `site/cost/index.html:213–214` The revision includes hidden text saying where it leads. | `site/cost/index.html:240` | “This loop leads back to ‘Write a draft’.” |
| `site/cost/index.html:225` The repeat is a look-up or search when work remains. | `src/deploydesk/answer.py:823–838` | A pending read or first search takes the planner's action route. |
| `site/cost/index.html:225` The combined cap is shown. | `site/data/limits.json:14–16`, `site/js/cost.js:100–121` | Chromium shows “At most 3 in all.” |
| `site/cost/index.html:226` “If the question would need one more” leads to “Hand off”. | `src/deploydesk/answer.py:823–833,1291–1301`, `site/index.html:153–161` | The planner hands off before a fourth combined action. |
| `site/cost/index.html:233` “If a reply fails the check: a repair.” | `src/deploydesk/answer.py:1335–1359,1387–1391` | **Doesn't hold** (01). A failure can lead to repair when time and allowances permit. |
| `site/cost/index.html:233` A repair gives the model the evidence, failed reply and reason. | `src/deploydesk/answer.py:1338–1358` | **Doesn't hold** (03). The larger retry gets the evidence in the original prompt. |
| `site/cost/index.html:233` At most two repairs per draft. | `site/data/limits.json:17–20`, `site/js/cost.js:83–92` | Chromium shows 2 from three total reply attempts. |
| `site/cost/index.html:234` “If evidence is still missing after the last repair” leads to “Decline”. | `src/deploydesk/answer.py:1414–1426,1494–1507` | Either unresolved citation failure. |
| `site/cost/index.html:235` “If the reply still can't be read” leads to “Hand off”. | `src/deploydesk/answer.py:1414–1426`, `tests/test_step_events.py:475–498` | The final unreadable-reply path hands off. |
| `site/cost/index.html:240` A request for changes triggers a revision with answer review's reason. | `src/deploydesk/answer.py:1199–1224,945–955` | **Doesn't hold** (08). First review only, subject to the draft allowance and deadline. |
| `site/cost/index.html:240` The revision leads back to “Write a draft”. | `src/deploydesk/step_events.py:84–90`, `site/cost/index.html:228,240` | It returns to the draft step. |
| `site/cost/index.html:241` “If answer review asks again” leads to “Decline”. | `src/deploydesk/answer.py:1199–1235` | A second revise verdict declines. |
| `site/cost/index.html:251` “Look-ups and searches” label. | `site/data/limits.json:14–16`, `src/deploydesk/answer.py:823–838` | Correct name for the combined count of three. |
| `site/cost/index.html:258` The limits for look-ups and searches change together. | `src/deploydesk/answer.py:823–838` | Both consult max_steps. Search also has its independent once-per-question rule. |
| `site/cost/index.html:258` Without the shared limit, questions could repeat a step until the loop stopped with an error. | `src/deploydesk/answer.py:823–838,886–934,1247–1258` | **Doesn't hold** (11). Search can run only once, and the planner checks off successful supported look-ups. No current endlessly repeating question is shown. |
| `site/cost/index.html:269` A cut-off reply's next repair asks for a larger one. | `src/deploydesk/answer.py:1338–1344,1387–1391` | **Doesn't hold** (07). The retry needs an unused allowance, a remaining repair and enough time. |
| `site/cost/index.html:269` The larger reply can happen at most once per question. | `src/deploydesk/request_calls.py:84–98` | The shared flag prevents a second start. |
| `site/cost/index.html:273` The link opens the repairs and their endings in “Check the result”. | `site/steps/check/index.html:308–392` | Fragment wrong lands on the section. |
| `site/data/limits.json:19` The exported max_parse_attempts value is three. | `src/deploydesk/answer.py:170–171`, `src/deploydesk/offline/demo_data.py:104–114` | The setting counts the initial reply as an attempt. |

## Check, decline, draft, handoff, plan, review, search and prompt loop pages

| Statement | Where it holds | Value on today's data |
| --- | --- | --- |
| `site/steps/check/index.html:109` A failed reply gets up to two more tries. | `src/deploydesk/answer.py:170–171,1329–1358` | Two is the default maximum. |
| `site/steps/check/index.html:110` The step asks again and checks each new reply. | `src/deploydesk/answer.py:1335–1358,1380–1407` | True for returned replies in a started repair. A failed call can hand off. |
| `site/steps/check/index.html:114` First picture description, a line splits in two. | `site/steps/check/index.html:114–116` | The path branches above and below its middle. |
| `site/steps/check/index.html:114` Each branch points to a sign. | `site/steps/check/index.html:115–118` | Each branch has an arrowhead and an aligned sign. |
| `site/steps/check/index.html:114` The signs use the colours for checking and ending. | `site/steps/check/index.html:117–118` | The top uses gold and the lower uses stop-sign. |
| `site/steps/check/index.html:122` The step can go on to answer review or an end. | `src/deploydesk/answer.py:1139–1145,1603–1607` | Routes are review, decline or return. |
| `site/steps/check/index.html:122` The answer model has no say in that route. | `src/deploydesk/answer.py:1020–1045,1139–1145` | **Doesn't hold** (12). Code makes the routing choice, but the reply's citations and handoff flag affect it. |
| `site/steps/check/index.html:312` Second picture description, a crossed reply. | `site/steps/check/index.html:312–317` | The first page carries a cross. |
| `site/steps/check/index.html:312` An arrow leads to the request, reply and note held together. | `site/steps/check/index.html:312–320` | Three shapes are grouped at the midpoint. |
| `site/steps/check/index.html:312` The next arrow leads to a page being written. | `site/steps/check/index.html:317–322` | The right side shows the new page. |
| `site/steps/check/index.html:327` The check asks the answer model again. | `src/deploydesk/answer.py:1351–1358,1380–1391` | The section describes a repair that starts. |
| `site/steps/check/index.html:327` The repeated call is a repair. | `src/deploydesk/answer.py:1380–1386` | Recorded as repair. |
| `site/steps/check/index.html:329` A repair resends the draft request. | `src/deploydesk/answer.py:418–424,1338–1358` | Both repair forms preserve the task. |
| `site/steps/check/index.html:331` It includes the question. | `src/deploydesk/answer.py:353–359,371–379` | Both draft prompts include it. |
| `site/steps/check/index.html:332` It includes every chunk. | `src/deploydesk/answer.py:353–359,391–402` | All chunks in that draft prompt are included. |
| `site/steps/check/index.html:333` It includes every look-up result. | `src/deploydesk/answer.py:353–359,405–415` | All results in that draft prompt are included. |
| `site/steps/check/index.html:337` The latest failed reply and a note go with the request. | `src/deploydesk/answer.py:418–424,1351–1358` | This section describes the ordinary repair. The later section distinguishes the larger retry. |
| `site/steps/check/index.html:337` The note gives a reason and asks for readable fields citing only supplied chunks. | `src/deploydesk/prompts/answer_repair.txt:3–4`, `src/deploydesk/answer.py:1476–1490` | The prompt explicitly asks for this form and sources. |
| `site/steps/check/index.html:337` There are four reasons. | `src/deploydesk/answer.py:1476–1490` | Four ordinary repair explanations. |
| `site/steps/check/index.html:339` One explanation names unknown cited chunks. | `src/deploydesk/answer.py:1478–1481` | Lists rejected document and chunk pairs. |
| `site/steps/check/index.html:340` One explanation asks for a citation or handoff. | `src/deploydesk/answer.py:161–163,1482–1483` | Correct when both were missing. |
| `site/steps/check/index.html:341` One explanation lists fields out of shape. | `src/deploydesk/answer.py:1484–1488` | Uses validation locations and messages. |
| `site/steps/check/index.html:342` One explanation reports invalid JSON. | `src/deploydesk/answer.py:165,427–431,1490` | A fixed message for malformed input. |
| `site/steps/check/index.html:342` JSON is the format for the four fields described. | `src/deploydesk/schema.py:119–123`, `src/deploydesk/prompts/answer_draft.txt:1–15` | Text, citations, confidence and needs_escalation. |
| `site/steps/check/index.html:347` Repairs are capped at two for each draft. | `src/deploydesk/answer.py:170–171,1329–1358` | Default: two. |
| `site/steps/check/index.html:347` A repair does not spend the combined three-action count. | `src/deploydesk/answer.py:166–169,823–838,1334–1335` | Model calls within the check do not increment the count. |
| `site/steps/check/index.html:356` Heading covers routes after the last repair. | `site/steps/check/index.html:357–385` | The section shows answer review, decline and handoff. |
| `site/steps/check/index.html:357` While a repair is left, a failed reply gets the next one. | `src/deploydesk/answer.py:1338–1358,1387–1391` | **Doesn't hold** (01). A spent larger-reply allowance or insufficient time can prevent the next call. |
| `site/steps/check/index.html:357` The final problem decides where the question goes. | `src/deploydesk/answer.py:1414–1426,1494–1507` | Citation trouble declines and unreadable content hands off. |
| `site/steps/check/index.html:357` A passing reply goes to answer review like any checked draft. | `src/deploydesk/answer.py:1031–1045,1139–1145,1159–1168` | It passes through that step, and an off setting returns it immediately. |
| `site/steps/check/index.html:287,374,386` The option to redraft from the same chunks is removed from the routes and limits. | `src/deploydesk/answer.py:1603–1607`, `site/index.html:148–173` | The check no longer sends the question back to planning. |
| `site/steps/check/index.html:374` “Evidence is still missing” leads to “Decline”. | `src/deploydesk/answer.py:1414–1426,1494–1507` | Both remaining citation faults lead to a decline. |
| `site/steps/check/index.html:392` Heading states at most two repairs per draft. | `src/deploydesk/answer.py:170–171,1329–1358` | Default: two. |
| `site/steps/check/index.html:417` A cut-off reply gets no note. | `src/deploydesk/answer.py:1338–1344` | The original prompt is sent unchanged. |
| `site/steps/check/index.html:417` The whole task is requested again with 1,400 tokens. | `src/deploydesk/answer.py:1338–1344`, `src/deploydesk/config.py:40–43` | The larger limit is 1,400 by default when the retry can start. |
| `site/steps/check/index.html:418` Each question gets that larger reply once. | `src/deploydesk/request_calls.py:84–98`, `src/deploydesk/answer.py:1338–1344` | **Doesn't hold** (13). Once is a maximum. An eligible larger call can still be stopped, fail, or get cut off. |
| `site/steps/check/index.html:418` The larger call uses a repair. | `src/deploydesk/answer.py:1380–1386` | Counts as repair when started. |
| `site/steps/decline/index.html:142` A failed citation check asks the answer model to repair with a reason. | `src/deploydesk/answer.py:1347–1359,1387–1391` | **Doesn't hold** (01). The repair is reasoned when its call can start. |
| `site/steps/decline/index.html:142` The answer model drafts each answer. | `src/deploydesk/answer.py:945–963` | The model role is defined here. |
| `site/steps/decline/index.html:143` After two repairs the draft still has an unknown citation or no citation and no handoff. | `src/deploydesk/answer.py:1414–1426,1494–1507` | The page describes the default ending for these failures. |
| `site/steps/decline/index.html:144` The limit prevents endless repairs. | `src/deploydesk/answer.py:1329–1358` | The loop is a fixed range. |
| `site/steps/decline/index.html:146` The check deep dive shows repairs. | `site/steps/check/index.html:308–392` | Its wrong fragment opens the repair section. |
| `site/steps/draft/index.html:223` The displayed prompt is for the first draft. | `src/deploydesk/answer.py:353–359,945–957` | Later generation uses the revision prompt. |
| `site/steps/draft/index.html:435` Only the prompt asks for the four fields. | `src/deploydesk/answer.py:427–431`, `src/deploydesk/schema.py:119–138` | **Doesn't hold** (14). The schema also requires all four fields. The provider can still return a bad reply. |
| `site/steps/draft/index.html:435` A reply can omit a field or supply something else. | `src/deploydesk/answer.py:1347–1358,1484–1488`, `tests/test_answer.py:1600–1640` | The regression exercises malformed replies and invalid fields. |
| `site/steps/draft/index.html:435` The check catches these failures and can ask at most twice. | `src/deploydesk/answer.py:170–171,1347–1358` | Default: two. |
| `site/steps/draft/index.html:435` The last unreadable reply causes a handoff. | `src/deploydesk/answer.py:1414–1426` | Final parse failure hands off. |
| `site/steps/draft/index.html:567` “Check the result” deals with the reply. | `src/deploydesk/answer.py:1602–1607` | Generation always enters validation. |
| `site/steps/draft/index.html:567` It can ask for up to two repairs. | `src/deploydesk/answer.py:170–171,1329–1358` | Default: two. |
| `site/steps/handoff/index.html:182` The answer model drafts replies to questions. | `src/deploydesk/answer.py:945–963` | It writes the first draft and can revise it. |
| `site/steps/handoff/index.html:182` A failed reply can get at most two repairs. | `src/deploydesk/answer.py:170–171,1329–1358` | Default: two. |
| `site/steps/handoff/index.html:182` An unreadable final reply, a cut-off reply, or a failed model call can mean a handoff. | `src/deploydesk/answer.py:974–985,1338–1344,1394–1443` | The section describes handoff cases. A cut-off reply hands off if the larger retry cannot be used or is itself cut off. |
| `site/steps/plan/index.html:341` A later step checks the draft for missing evidence. | `src/deploydesk/answer.py:1347–1349,1494–1507` | The validator classifies these citation faults. |
| `site/steps/plan/index.html:341` The faults are an empty citation list without a handoff, or an unknown cited chunk. | `src/deploydesk/answer.py:434–439`, `src/deploydesk/schema.py:125–138` | Both listed rules hold. |
| `site/steps/plan/index.html:341` The model is asked to fix such a draft with a reason, at most twice. | `src/deploydesk/answer.py:170–171,1351–1358,1387–1391` | Default is two. The upper limit allows no calls if time is short. |
| `site/steps/plan/index.html:341` Remaining missing evidence declines. | `src/deploydesk/answer.py:618–632,1414–1426,1494–1507` | The decline says it cannot answer and sets the handoff flag. |
| `site/steps/plan/index.html:341` The question does not return to planning from there. | `src/deploydesk/answer.py:1603–1607` | No check-to-plan edge. |
| `site/steps/review/index.html:317` Revision follows the first reading only. | `src/deploydesk/answer.py:1199–1224` | Only a first valid revise verdict can lead there. |
| `site/steps/review/index.html:540` A second reading that does not accept leads to decline. | `src/deploydesk/answer.py:1174–1197,1225–1235` | A valid non-acceptance verdict does. The page separately describes failed readings. |
| `site/steps/review/index.html:540` A first “not enough evidence” verdict also declines. | `src/deploydesk/answer.py:1225–1235` | The review verdict records a missing-evidence decline and requests no revision. |
| `site/steps/search/index.html:746` The cited-chunk check can ask for a reasoned repair up to twice. | `src/deploydesk/answer.py:170–171,1347–1358,1387–1391` | The paragraph is about citations, and its “at most” allows zero calls. |
| `site/steps/search/index.html:747` A citation failure that persists causes a decline and asks a billing specialist to take over. | `src/deploydesk/answer.py:618–632,1414–1426,1494–1507` | The route and handoff flag match. |
| `site/steps/search/index.html:747` The reason differs with the failed citation check. | `src/deploydesk/answer.py:1494–1507,618–632,1420` | Unknown citations yield the missing-policy-evidence reply. Empty citations without a handoff yield the incomplete-support-check reply. |
| `site/prompt-loop/index.html:152` “Where”, at Write a draft, for the first draft. | `src/deploydesk/answer.py:945–957`, `site/prompt-loop/index.html:150–154` | The first draft alone uses that prompt. |
| `site/prompt-loop/index.html:162` “What for”, ask to fix a failed reply with the reason. | `src/deploydesk/prompts/answer_repair.txt:1–6`, `src/deploydesk/answer.py:1351–1358` | This entry describes the ordinary repair prompt. |
| `site/prompt-loop/index.html:162` Each draft gets up to two repairs. | `src/deploydesk/answer.py:170–171,1329–1358` | Default: two. |

## Site code and browser checks

| Statement | Where it holds | Value on today's data |
| --- | --- | --- |
| `site/css/cost.css:280–281` Five steps in one line and three loops. | `site/cost/index.html:221–245`, `site/css/cost.css:312–315` | Five stations and three loop blocks in Chromium. |
| `site/css/cost.css:281` The right lane takes the one arrow that rises to an earlier step. | `site/css/cost.css:516–578` | The revision rises from answer review to draft. |
| `site/css/cost.css:282–284` The grid rows hold signs or loop words, with the right column for the lane. | `site/css/cost.css:302–315,369–388,523–539` | Named station and loop rows divide the first column. |
| `site/css/cost.css:287` The lane variable sets that column's width. | `site/css/cost.css:305,312,354` | lane is four edge widths normally and two and a half in the narrow form. |
| `site/css/cost.css:294–295` The line, lane and arrowheads use the look's pixel edge width, so enlarging text alone takes no more room. | `site/css/cost.css:303–306,349–364`, `site/cost/index.html:221–245` | These lengths are multiples of edge-width. The responsive rule can make them smaller when text is enlarged. |
| `site/css/cost.css:336–337` The narrow layout shrinks the lane, line inset and sign padding so names do not split inside words. | `site/css/cost.css:334–364`, `dev/demo-site/checks/cost.mjs:1285–1308` | overflow-wrap is normal within exits. At 320 px with double text the compact rules apply. |
| `site/css/cost.css:337–338` An exit uses just its head, one touch before its sign. | `site/css/cost.css:360–365` | The narrow exit arrow is a 13.5 px triangle plus the gap in the 320 px measurement. |
| `site/css/cost.css:339–341` At 320 px with double text, the narrowest repair exit is 196 px wide and the Decline sign is 169 px. | `site/css/cost.css:350–364,473–479`, `site/cost/index.html:234–235` | Chromium measured 195.7 px and 169.2 px for that exit. Both repair exits use the same row width. |
| `site/css/cost.css:341–342` The wide arrow with its gap takes 75 px at double text. | `site/css/cost.css:328–334,399–405` | Chromium measured 74.9 px for the arrow plus gap in the wide form at double text. |
| `site/css/cost.css:341–342` The wide arrow would make the sign word break. | `site/css/cost.css:324–334,350–364` | **Doesn't hold** (16). It would make that row too narrow. The sign explicitly permits breaks only at spaces, so the one-word sign would overflow or need a different layout. |
| `site/css/cost.css:342–343` The compact head and its gap take 20 px, with remeasurement when an exit changes. | `site/css/cost.css:360–365,473–479` | Chromium measured 20.3 px with half-pixel rounding. |
| `site/css/cost.css:389` A sign leaves one head's room where the arrow from the lane ends. | `site/css/cost.css:389–397,559–572` | The line's heading and the sign width share that geometry. |
| `site/css/cost.css:452` The repair's arrow has two parts. | `site/cost/index.html:232`, `site/css/cost.css:487–514` | Turn and stem. |
| `site/css/cost.css:453–454` The turn leaves and re-enters the check sign, with its words on the right. | `site/css/cost.css:464–471,481–487,499–514` | Confirmed in the cost diagram. |
| `site/css/cost.css:455–456` The stem continues down past two ways out, one below the other on its right. | `site/cost/index.html:232–235`, `site/css/cost.css:473–497` | The two exits share the same grid width. |
| `site/css/cost.css:457–458` The turn means retry and the stem the path when no repair is left. | `site/cost/index.html:233–235`, `site/css/cost.css:451–514` | The figure depicts the retry and final failure branches. |
| `site/css/cost.css:473–474` An exit starts one touch after the stem and gets the rest of the loop width. | `site/css/cost.css:476–479` | Grid spans both columns and margins account for the stem and gap. |
| `site/css/cost.css:474–475` At 320 px with double text the space beside the turn is too narrow for Decline plus its arrow. | `site/css/cost.css:464–485` | The full-width exit measured 195.7 px, and the wrapped sign and arrow need 189.5 px. The turn consumes more than the remaining 6.2 px. |
| `site/css/cost.css:488–489` The stem is positioned against the loop's edges. | `site/css/cost.css:491–497` | It is absolute with zero block insets. |
| `site/css/cost.css:489–490` It covers the words and however many exits there are. | `site/css/cost.css:463–479,491–497` | In today's layout it spans two exits and their words. |
| `site/css/cost.css:490` Margin under the loop makes the stem end with the last way out. | `site/css/cost.css:466,491–497` | The margin is outside the stem's containing block. |
| `site/css/cost.css:516–517` The only loop that rises is revision and its grid covers the draft through the exit. | `site/css/cost.css:523–526` | It spans draft to the line before answer and both columns. |
| `site/css/cost.css:518–519` Its arrow bends from the words up the right lane. | `site/css/cost.css:531–557` | The branch and lift draw those pieces. |
| `site/css/cost.css:522` Its way out has its own row below the branch. | `site/css/cost.css:537–549` | The exit sits in revision-exit. |
| `site/css/cost.css:541–542` The right line uses edge-width and sits in the middle of the lane. | `site/css/cost.css:547–557` | The lift is centered inside the lane. |
| `site/css/cost.css:542` Branch and arm reach the far side of the line to fill the corner. | `site/css/cost.css:545–567` | End margins account for half the lane and half the edge. |
| `site/css/cost.css:560–561` The arm starts one head to the right of the sign, sized by the first column or the sign cap. | `site/css/cost.css:389–397,559–567` | The horizontal start is computed from those sizes, allowing for the thin border. |
| `site/css/home.css:96` The removed side route once used this padding. | `site/css/home.css:91–101`, `site/js/loop.js:125–137` | The committed loop has a right-side return lane for check-plan. The working tree removes it. |
| `site/css/home.css:96–97` Removing the padding would change step widths, so measure before removing it. | `site/css/home.css:98–101,111–115` | Both container width and the grid column width depend on available space. |
| `site/js/cost.js:63–65` Draft and revision calls run in draft, repairs in check, and reviews in review. | `src/deploydesk/answer.py:945–963,1380–1386`, `src/deploydesk/step_events.py:64–89`, `src/deploydesk/reviewer.py:87–109` | The recording counts those three purposes. |
| `site/js/cost.js:87–88` The initial reply is included in limits.json, making repairs one fewer. | `site/data/limits.json:17–20`, `src/deploydesk/answer.py:230`, `site/js/cost.js:83–92` | Three minus one gives two. |
| `site/js/cost.js:88` The answer_with_trace docstring explains it. | `src/deploydesk/answer.py:230` | It explicitly includes the first call. |
| `site/js/loop.js:72–73` The route helper takes boxes and a step's font size. | `site/js/loop.js:78–91,225–240` | The caller passes the measured rectangles and the first step's size. |
| `site/js/loop.js:73` Every offset uses a share of the font size. | `site/js/loop.js:89–105,128–133` | The point offsets use shares of the font size or the measured gap between rows. |
| `site/js/loop.js:92–94` Two lanes separate the read-to-handoff line from the lower read-to-plan line. | `site/js/loop.js:88–107` | They use different row shares. The latter bends on narrow layouts. |
| `site/js/loop.js:127–128` The repair is a small self-loop under Check, left of the answer-review arrow. | `site/js/loop.js:118–130` | Its x offsets are negative. The answer-review arrow leaves the center. |
| `site/js/panels.js:207` A time-stopped repair can still have a recorded reason. | `src/deploydesk/answer.py:1387–1391`, `tests/test_step_events.py:534–545` | Both the reason and the no_time_left verdict are recorded with zero repair calls in that test. |
| `site/js/panels.js:209` “It asked the answer model for a repair” appears for repair alone. | `site/js/panels.js:206–215`, `src/deploydesk/answer.py:1404–1405`, `dev/demo-site/checks/home.mjs:178–189` | The browser sees this label only on the started call. |
| `site/js/panels.js:210` The no_time_left verdict selects the repair stopped by time label. | `src/deploydesk/answer.py:1387–1391`, `src/deploydesk/request_calls.py:84–98`, `dev/demo-site/checks/home.mjs:178–189` | The browser sees this label on the stopped call only. |
| `site/js/words.js:183` “A repair was due, but no time was left to start it. Reason:” | `src/deploydesk/answer.py:1387–1391`, `tests/test_step_events.py:548–566`, `dev/demo-site/checks/home.mjs:178–189` | It introduces the recorded failure reason. The deadline prevented a second call. |
| `site/js/panels.js:212` A reason on another verdict gets the neutral “Reason” label. | `site/js/panels.js:206–215`, `site/js/words.js:126`, `tests/test_step_events.py:850–864` | A failed repair call can attach a reason to a handoff without using repairAsked. |
| `site/js/words.js:184` The rejected verdict means no repair follows. | `src/deploydesk/answer.py:1082–1097,1414–1426` | It is the final citation rejection. |
| `site/js/words.js:185` “The check failed the reply after its last repair.” | `src/deploydesk/answer.py:1082–1097`, `tests/test_step_events.py:664–678,827–840` | **Doesn't hold** (17). The rejected verdict can also follow the original draft with zero repair calls. |
| `dev/demo-site/checks/home.mjs:160` The check reads labels for two replies. | `dev/demo-site/checks/home.mjs:164–189` | It reads the current check panel after Continue. |
| `dev/demo-site/checks/home.mjs:162` Saved runs do not cover a repair stopped by the deadline. | `site/data/manifest.json:1`, `dev/demo-site/checks/home.mjs:164–175` | Eleven recording files. None has a checked reply with the no_time_left verdict. |
| `dev/demo-site/checks/home.mjs:162–163` The planted pair supplies one started repair and one the deadline stopped. | `dev/demo-site/checks/home.mjs:171–175`, `tests/test_step_events.py:548–566` | The planted verdicts match the regression pattern in Python. |
| `dev/demo-site/checks/home.mjs:185` The first expected label says the repair was asked for. | `site/js/words.js:182`, `site/js/panels.js:206–215` | The working-tree panel shows it for unreadable. |
| `dev/demo-site/checks/home.mjs:186` The second expected label says time stopped the repair. | `site/js/words.js:183`, `site/js/panels.js:206–215` | The working-tree panel shows it for unknown_citation. |
| `dev/demo-site/checks/home.mjs:189` Failure output names the reason text actually seen, or says none. | `dev/demo-site/checks/home.mjs:181–189` | The original panel produces two “It asked” labels, so the check fails. |
| `dev/demo-site/checks/home.mjs:196–198` The arrows check expects fourteen drawn before play and no left-out path showing. | `dev/demo-site/checks/home.mjs:220–236`, `site/index.html:148–171` | Fourteen visible arrows before play. |
| `dev/demo-site/checks/home.mjs:235` Diagnostic reports observed arrows versus fourteen. | `dev/demo-site/checks/home.mjs:220–236` | It uses the number of arrows that have a drawn path. |
| `dev/demo-site/checks/home.mjs:1004` Diagnostic for no offered recording reaching the check. | `dev/demo-site/checks/home.mjs:1002–1005` | Current home offerings contain recordings that reach the check. |
| `dev/demo-site/checks/home.mjs:1005` “Repair reason labels” check name. | `dev/demo-site/checks/home.mjs:160–190,1002–1005` | The browser gate logs this check by name. |
| `dev/demo-site/checks/cost.mjs:32–33` Every exit must be measured and its arrow stay with its sign. | `dev/demo-site/checks/cost.mjs:625–671,1464–1472` | Browser gate measured 42 items at three widths and two text sizes. |
| `dev/demo-site/checks/cost.mjs:121–122` At 390 px, exactly two ungrouped arrows split from their signs, in the look-ups exit and the repair's last exit. | `dev/demo-site/checks/cost.mjs:126,1285–1293`, `site/cost/index.html:226–241` | **Doesn't hold** (18). Both separate in Chromium at default text size. Removing the revision arrow's wrapper separates that arrow from its sign too. |
| `dev/demo-site/checks/cost.mjs:123` A separately wrapped arrow can end a row by itself and leave the sign below. | `site/css/cost.css:320–334`, `dev/demo-site/checks/cost.mjs:1285–1293` | The test moves the look-up arrow and sees that split. |
| `dev/demo-site/checks/cost.mjs:123–124` At 320 px only the revision exit separates, and at 1,440 px none does. | `dev/demo-site/checks/cost.mjs:126`, `site/cost/index.html:226–241` | True when text is at its default size and arrows are tested outside their wrappers. |
| `dev/demo-site/checks/cost.mjs:125` Measure again if the exit wording changes. | `dev/demo-site/checks/cost.mjs:626–671` | The check measures actual rendered words, arrows and signs. |
| `dev/demo-site/checks/cost.mjs:590–591` Each marked exit's words or sign must touch its loop arrow. | `dev/demo-site/checks/cost.mjs:625–671` | It measures the smaller distance from the words or the sign, within one line gap. |
| `dev/demo-site/checks/cost.mjs:1155` Planted picture count message. | `dev/demo-site/checks/cost.mjs:1142–1156`, `site/data/limits.json:17–20` | The plant shows 3 while the limit implies 2. |
| `dev/demo-site/checks/cost.mjs:1156` Planted box count message. | `dev/demo-site/checks/cost.mjs:1142–1156`, `site/data/limits.json:17–20` | The same incorrect 3 appears in the box. |
| `dev/demo-site/checks/cost.mjs:1187` Another plant shows 7 in the repetition picture. | `dev/demo-site/checks/cost.mjs:1179–1191`, `site/data/limits.json:17–20` | The check expects 2. |
| `dev/demo-site/checks/cost.mjs:1253` “Draft” is the planted hidden step name. | `site/cost/index.html:240`, `dev/demo-site/checks/cost.mjs:1252–1258` | The plant overwrites “Write a draft”. |
| `dev/demo-site/checks/cost.mjs:1258` The diagnostic compares the planted hidden name with the home label. | `site/cost/index.html:240`, `site/index.html:111–112`, `dev/demo-site/checks/cost.mjs:1252–1258` | The correct hidden name is “Write a draft”. |
| `dev/demo-site/checks/cost.mjs:1261` The repetition picture has three loops. | `site/cost/index.html:221–243` | Look-ups/searches, repair and revision. |
| `dev/demo-site/checks/cost.mjs:1261–1262` The plant moves a loop's words and its last exit, and empties a second arrow. | `dev/demo-site/checks/cost.mjs:1269–1275` | Moves repair words and its last exit, and empties look-ups. |
| `dev/demo-site/checks/cost.mjs:1263` The third loop loses its words and its exit moves away. | `dev/demo-site/checks/cost.mjs:1276–1283` | The revision loop receives both changes. |
| `dev/demo-site/checks/cost.mjs:1269` The plant title names all those faults. | `dev/demo-site/checks/cost.mjs:1269–1283` | All four types are deliberately made in the plant. |
| `dev/demo-site/checks/cost.mjs:1272–1273` Moving the last way out proves the check does more than measure the first. | `dev/demo-site/checks/cost.mjs:628–647,1274,1280` | The repair loop has two exits and the plant moves its second. |
| `dev/demo-site/checks/cost.mjs:1279` The planted repair words are too far from the loop arrow. | `dev/demo-site/checks/cost.mjs:1271,1279` | The gate checks the expected diagnostic. |
| `dev/demo-site/checks/cost.mjs:1280` The displaced repair exit is too far from the loop arrow. | `dev/demo-site/checks/cost.mjs:1274,1280` | The gate checks the expected diagnostic. |
| `dev/demo-site/checks/cost.mjs:1281` The look-up loop lacks a visible marked arrow in the plant. | `dev/demo-site/checks/cost.mjs:1275,1281` | The gate checks the expected diagnostic. |
| `dev/demo-site/checks/steps.mjs:699` The plant substitutes check-decline for check-review and review-decline, without check-plan. | `dev/demo-site/checks/steps.mjs:693–705`, `site/index.html:160–170` | The substituted route ids exist. The removed one has no entry. |

## Answer code and repair prompt

| Statement | Where it holds | Value on today's data |
| --- | --- | --- |
| `src/deploydesk/answer.py:3–4` The compiled graph submits retrieved chunks and checks each reply's shape and citations. | `src/deploydesk/answer.py:353–359,945–964,1345–1349,1532–1617` | This is the language-model path. |
| `src/deploydesk/answer.py:4` Each draft can get up to two repairs. | `src/deploydesk/answer.py:170–171,1329–1358` | Two by default. Python callers can supply a different max_parse_attempts. |
| `src/deploydesk/answer.py:4–5` Citation failures that persist decline. | `src/deploydesk/answer.py:1414–1426,1494–1507` | Unknown citations and empty citations without a handoff both decline. |
| `src/deploydesk/answer.py:5` A still-unreadable reply hands off. | `src/deploydesk/answer.py:1414–1426`, `tests/test_step_events.py:475–498` | Broken JSON after the last repair hands off. |
| `src/deploydesk/answer.py:103` Unknown ids retain their reply order and the original error text. | `src/deploydesk/answer.py:104–106,159,434–439` | The dictionary keeps first occurrences in order. The exception retains the previous message. |
| `src/deploydesk/answer.py:160` The notice says the cited chunks are outside the context. | `src/deploydesk/answer.py:434–439,1478–1481` | Appends the offending pairs in reply order. |
| `src/deploydesk/answer.py:162` The notice says no handoff and no citation. | `src/deploydesk/schema.py:125–138`, `src/deploydesk/answer.py:1460–1483` | Exactly this model-validation error gets that reason. |
| `src/deploydesk/answer.py:162` It asks for supporting citations or a handoff. | `src/deploydesk/answer.py:161–163` | Those are the alternatives in the repair instruction. |
| `src/deploydesk/answer.py:164` The invalid-shape notice describes the required form. | `src/deploydesk/answer.py:1484–1488` | Uses validation issue locations and messages. |
| `src/deploydesk/answer.py:165` The invalid-JSON notice says the reply is not valid JSON. | `src/deploydesk/answer.py:427–431,1491` | Used when no JSON object can be parsed. |
| `src/deploydesk/answer.py:166–169` Two look-ups and one search fit, and the count protects graph depth. | `src/deploydesk/answer.py:823–838,936–942,1575–1613` | Three completed actions fit before drafting. Changes should be checked against graph depth. |
| `src/deploydesk/answer.py:167–168` Answer review can ask for a revision only while draft calls are below that value. | `src/deploydesk/answer.py:1199–1224` | Default: three. Only the first reading can request a revision. |
| `src/deploydesk/answer.py:168` Recheck depth and revision behavior before changing max_steps. | `src/deploydesk/answer.py:823–838,1199–1224` | Lowering to one prevents revision and reduces planned actions. |
| `src/deploydesk/answer.py:170` Remeasure second-repair recovery and cost before changing the limit. | `src/deploydesk/answer.py:1329–1358,1380–1407`, `tests/test_request_calls.py:68–111` | A larger value can start more paid calls. The milestone defers live measurement. |
| `src/deploydesk/answer.py:231` Max steps caps searches and look-ups together. | `src/deploydesk/answer.py:823–838,936–942` | Uses one combined count. |
| `src/deploydesk/answer.py:231` One also rules out revision. | `src/deploydesk/answer.py:1199–1204` | It permits no draft call after the first. |
| `src/deploydesk/answer.py:419` The repair helper carries the draft prompt, failed reply and reason. | `src/deploydesk/answer.py:421–424`, `src/deploydesk/prompts/answer_repair.txt:1–6` | That is the ordinary-repair helper. |
| `src/deploydesk/answer.py:821` The planner gathers look-ups and search results under the limit, then plans the first draft. | `src/deploydesk/answer.py:823–838` | It picks pending work or generation. |
| `src/deploydesk/answer.py:991` The check can repair, pass, hand off or decline. | `src/deploydesk/answer.py:990–1046,1139–1145` | Uses precisely those outcomes. |
| `src/deploydesk/answer.py:1314` The check repairs using the draft prompt and latest failure. | `src/deploydesk/answer.py:1338–1358` | **Doesn't hold** (03). This describes ordinary repairs. The larger retry uses only the draft prompt. |
| `src/deploydesk/answer.py:1318` The draft prompt holds question, chunks and look-up results. | `src/deploydesk/answer.py:353–379` | Both first-draft and revision prompts do. |
| `src/deploydesk/answer.py:1321` Max parse attempts means maximum replies checked including the first. | `src/deploydesk/answer.py:1329–1358` | Three by default. A stopped call may leave fewer actual replies. |
| `src/deploydesk/answer.py:1326` The routine returns a checked answer, a handoff, or a citation problem that declines. | `src/deploydesk/answer.py:1360–1373,1394–1426` | These are the returned outcomes. A time refusal raises instead. |
| `src/deploydesk/answer.py:1461` The repair-reason helper separates citation errors and groups other parse errors. | `src/deploydesk/answer.py:1463–1473` | unknown_citation, missing_citations or unreadable. |
| `src/deploydesk/answer.py:1466–1467` Pydantic reports this model validation error at the empty location prefixed “Value error,”. | `src/deploydesk/answer.py:1470–1473`, `src/deploydesk/schema.py:125–138`, `tests/test_answer.py:1600–1640` | The missing-citation regression exercises this match. |
| `src/deploydesk/answer.py:1467–1468` Matching structured errors keeps reply text from choosing the reason. | `src/deploydesk/answer.py:1460–1473`, `tests/test_answer.py:1600–1640` | A literal reason claim in reply data cannot imitate the validation issue. |
| `src/deploydesk/answer.py:1468–1469` A Pydantic rewording would fail the named test. | `src/deploydesk/answer.py:1470–1473`, `tests/test_answer.py:1600–1640` | That test asserts the missing-citation prompt reason. |
| `src/deploydesk/answer.py:1477` The reason helper uses only citation ids or validation error locations and messages. | `src/deploydesk/answer.py:1478–1491` | Those are the variable inputs. The other two notices are fixed. |
| `src/deploydesk/answer.py:1485` Error input and context can repeat untrusted model text. | `src/deploydesk/answer.py:427–431,1484–1489` | Both fields are excluded from the error details used to form the prompt. |
| `src/deploydesk/prompting.py:140` The repair prompt declares prompt, raw_response and reason. | `src/deploydesk/answer.py:418–424`, `src/deploydesk/prompts/answer_repair.txt:1–6` | All three are rendered by the ordinary-repair helper. |
| `src/deploydesk/prompts/answer_repair.txt:3` The previous reply failed a check, then shows the reason. | `src/deploydesk/answer.py:1347–1358,1476–1491` | The helper runs after a failed validation. |
| `src/deploydesk/prompts/answer_repair.txt:4` Return valid JSON in the earlier shape and cite only the shown chunk ids. | `src/deploydesk/answer.py:427–439`, `src/deploydesk/schema.py:119–138` | These instructions match the format and citation checks. |
| `src/deploydesk/prompts/answer_repair.txt:5–6` “Previous response” introduces the failed reply. | `src/deploydesk/answer.py:418–424,1351–1358`, `src/deploydesk/prompting.py:192–194` | The latest failed reply is inserted as escaped text. |
| `src/deploydesk/schema.py:192–218,257–265` The old field and its type are removed. | `tests/offline/test_demo_data.py:92–104` | Compatibility test accepts old recordings that still carry the field. |
| `src/deploydesk/step_events.py:77–88,157–160,203–205` The event mapping and copies of the old field are removed. | `src/deploydesk/answer.py:1603–1607`, `tests/offline/test_demo_data.py:92–104` | The obsolete route is gone, and the old field does not propagate. |

## Tests pinned to the page wording

| Statement | Where it holds | Value on today's data |
| --- | --- | --- |
| `tests/test_readme.py:279` Up to two repairs, the shared limit, and declining are checked in the README. | `tests/test_readme.py:281–287`, `README.md:413–427` | The test now checks the new wording. |
| `tests/test_demo_steps.py:313–318` Marked default limits cover chunks, reply tokens, time, look-ups/searches, repairs and answer review. | `tests/test_demo_steps.py:55–61,280–293,318–333` | The check and decline pages require the repairs mark. No draft count remains. |

## Proposed wording

- **01.** “If a reply fails, the check can ask for a repair while a call is still allowed. An ordinary repair gives the reason. A cut-off reply can get a larger retry.” For citation-only copy, use “When a draft fails a citation check, the check can ask the answer model to repair it and explain why.” For the diagram's arrow, use “Fails, repair call allowed”. Sources checked at `README.md:90`, `README.md:414–416`, `docs/ARCHITECTURE.md:25–26`, `docs/ARCHITECTURE.md:708`, `docs/discovery-brief.md:153–154`, `docs/adr/0058-two-repairs-each-told-the-reason.md:12–13`, `docs/adr/0058-two-repairs-each-told-the-reason.md:118`, `docs/adr/0058-two-repairs-each-told-the-reason.md:128`, `docs/adr/0058-two-repairs-each-told-the-reason.md:139–140`, `site/cost/index.html:233`, `site/steps/check/index.html:357`, `site/steps/decline/index.html:142`.
- **02.** “Code hands off after a failed account look-up, an unreadable final reply or a failed answer-model call. A final citation failure leads to a decline.” Keep the look-up clause only where the original text mentions it. Sources checked at `README.md:432–433`, `dev/demo-design/storyboard.toml:256`.
- **03.** “Each draft can get up to two repairs. An ordinary repair resends the draft prompt with the latest failed reply and the check's reason. A larger retry after a cut-off reply resends the draft prompt alone.” For the ADR title and its links, use “A failed reply gets up to two repairs. Ordinary repairs give the check's reason.” Sources checked at `docs/ARCHITECTURE.md:26–27`, `docs/ARCHITECTURE.md:712`, `docs/ARCHITECTURE.md:713`, `docs/ARCHITECTURE.md:2156`, `docs/running.md:4343–4344`, `docs/threat-model.md:446`, `docs/adr/README.md:73`, `docs/adr/README.md:284`, `docs/adr/0058-two-repairs-each-told-the-reason.md:1`, `docs/adr/0058-two-repairs-each-told-the-reason.md:29–30`, `docs/adr/0058-two-repairs-each-told-the-reason.md:35`, `docs/adr/0058-two-repairs-each-told-the-reason.md:36`, `docs/adr/0058-two-repairs-each-told-the-reason.md:200`, `site/index.html:170`, `dev/demo-design/storyboard.toml:279`, `dev/demo-design/storyboard.toml:280`, `site/cost/index.html:233`, `src/deploydesk/answer.py:1314`.
- **04.** “DeployDesk can make a first draft call, plus one revision call if answer review requests it.” Sources checked at `docs/ARCHITECTURE.md:161`, `docs/running.md:1601–1602`.
- **05.** “Before a draft or repair call, DeployDesk declines if the time left cannot cover that call's configured waits.” Sources checked at `docs/ARCHITECTURE.md:161`.
- **06.** “If a cut-off reply has no larger retry left, DeployDesk hands off. If the time check stops a larger retry, DeployDesk declines.” Sources checked at `docs/ARCHITECTURE.md:745–746`, `docs/reference.md:255`.
- **07.** “After a cut-off reply, the check can use a remaining repair to ask for a larger reply, once per question, if time permits.” Sources checked at `docs/reference.md:249–250`, `site/index.html:170`, `dev/demo-design/storyboard.toml:279`, `site/cost/index.html:269`.
- **08.** “A first ‘revise’ verdict can lead to a revision with the critique, if the request allows another draft call and has time for it.” Sources checked at `docs/reference.md:284`, `site/cost/index.html:240`.
- **09.** “Put ‘With the reason’ on the arrow from the check to the ordinary repair. Label the arrow back ‘Repaired reply’.” Sources checked at `docs/adr/0058-two-repairs-each-told-the-reason.md:129`.
- **10.** “That chunk says the late fee applies if the bank-transfer invoice is still unpaid 30 days after its due date.” Sources checked at `docs/adr/0058-two-repairs-each-told-the-reason.md:173–174`.
- **11.** “Look-ups and searches share this limit. If the question needs another look-up or search after reaching the limit, DeployDesk hands off.” Sources checked at `site/cost/index.html:258`.
- **12.** “Code chooses the next step from the check's result.” Sources checked at `site/steps/check/index.html:122`.
- **13.** “A question can ask for a larger reply at most once. That call uses one of the draft's repairs.” Sources checked at `site/steps/check/index.html:418`.
- **14.** “The prompt asks for four fields, and code checks them. The answer model can still omit a field or supply an invalid value.” Sources checked at `site/steps/draft/index.html:435`.
- **15.** “The route was rare in the saved traces. None of the three November reference runs used it.” Sources checked at `docs/adr/0058-two-repairs-each-told-the-reason.md:202`.
- **16.** “The wide arrow and sign need more room than that row provides. The compact arrow leaves enough room for ‘Decline’ to stay on one line.” Sources checked at `site/css/cost.css:341–342`.
- **17.** “The check rejected the reply. Reason:” Sources checked at `site/js/words.js:185`.
- **18.** “At the default text size, separating the wrapper at 390 px splits the arrow from the sign on the look-up exit, the repair handoff and the revision exit.” Sources checked at `dev/demo-site/checks/cost.mjs:121–122`.

## Gate results

- `ORT_DISABLE_TELEMETRY=1 caffeinate -d -i make check` exited 0. Coverage measured 99.36%, with 59 of 9,151 statements missed. Tracked diagrams passed 54/54. The browser check passed, including Repair reason labels. Serving the original panel code to the same test produced two “It asked” labels and failed.
- The separate `make test` run after writing the statement record exited 0 with localhost access.
- The direct check of ADR-0058 exited 0 and passed 3/3 diagrams. The architecture render passed 21/21 diagrams for that file.
- `python3 -m dev.review_tools.figures --check` exited 0 and checked 87 figures.

## Decisions

On 2026-12-06 Claude Code checked each row marked Doesn't hold against the code, and the person
decided on each. The fixes changed the files after the table was written, so some of its line
numbers have moved.

**One fault behind most rows.** After a cut-off reply, the check asks again for the whole task,
with a larger reply limit. That call sends no failed reply and no reason, but the pages and docs
called it a repair. They now say that it takes the place of one of the draft's repairs. That
fixes groups 03, 06, 07 and 13, and the cut-off part of 01, in these places:

- the README's bullet on the check;
- the arrow `check-repair`, with its `carries`, in `dev/demo-design/storyboard.toml` and
  `site/index.html`;
- ARCHITECTURE's paragraph on cut-off replies, and its list "Where it goes";
- the cut-off section of `docs/reference.md`, which now also says that DeployDesk declines when
  no time is left for the retry;
- the word `repair` in `docs/adr/README.md`, and ADR-0058's "What stays the same";
- the row "Repairs for each draft" on the cost page, and the cut-off note on the check page;
- the docstring of `_validate_generated_answer`.

Two edits follow from it:

- the check page again says "A reply that was cut off isn't repaired", as it did before F1;
- `docs/running.md` says "A repair call follows", because its list counts the trace's calls.

**Fixed as proposed.**

- 02: "still unusable" is now "still can't be read", in the README and the arrow `check-handoff`.
- 04: ARCHITECTURE and `docs/running.md` say "at most one draft".
- 09: in ADR-0058's diagram, the arrow into the repair carries the reason. The arrow back carries
  the repaired reply.
- 10: the late fee applies to an invoice paid by bank transfer that is still unpaid 30 days after
  its due date.
- 15: none of the frozen 53 eval questions took the route in the reference run of 2026-11-05.
- 16 and 18: the comments in `site/css/cost.css` and `dev/demo-site/checks/cost.mjs`.
- 17: the panel's label for a rejected reply reads "It failed the check, and no repair was left.
  Reason:".

**Kept, because they hold.**

- 01, the time part: the time check can stop any model call. The README, ARCHITECTURE's cost row
  and the decline page each say so once.
- 03, the other rows: they hold once the cut-off call isn't called a repair. ADR-0058's title and
  file name stay.
- 05: the time left must cover one call's timeout times its tries
  (`src/deploydesk/request_calls.py:87-89`). That is what "might not finish within it" says.
- 08: the limits in `docs/reference.md`, right below, say that only the first review can ask for
  a revision. On the cost page, the way out "If answer review asks again" covers a second request.
- 11: planning looks up every invoice id that a question names (`src/deploydesk/tools.py:395-402`).
  Without the limit, a question with many ids would reach LangGraph's recursion limit.
- 12: code picks the route, and the reply is only what it reads.
- 14: the sentence is true today, and F8 rewrites it.
- 01, the check page's "While a repair is left": the cut-off note on the same page states the
  exception.
