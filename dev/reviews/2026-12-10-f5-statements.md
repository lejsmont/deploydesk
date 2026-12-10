# F5 statement check, 2026-12-10

- **Code checked.** HEAD was `a211d20`. The F5 code, tests and milestone decisions were in the working tree. This check compares them with `a211d20` and reads the LEARNINGS entry from the same working tree.
- **LEARNINGS diff.** SHA-256 `8d7ed11fdf03eeb5587c4cbeee4440605b1289865d6fda60805aeddda15a6dc8`.
- **F5 code, tests and decisions diff.** SHA-256 `b69d092fd03ec2845f1858765051c7f0c4fad535151aaca9`.
- **Statements checked.** Rows: 72. Changed statements and labels: 60. Unchanged statements checked for context: 12. Findings: 9.

The tables read historical statements against `a211d20` and statements about the fix against the working tree. The look-up comparison ran the selected calls against the same account files on both versions.

## `LEARNINGS.md`

| Statement | Where it holds | Value on today’s data |
| --- | --- | --- |
| `LEARNINGS.md:4169` An account file that can't be read says so. | `src/deploydesk/tools.py:504–510,166–169` `tests/test_answer.py:879–902` | The Latin-1 subscription gives `unavailable`. The reply says the records were unavailable for `cus_acme`. |
| `LEARNINGS.md:4171–4172` Bytes that weren't UTF-8 made the look-up say no record had the id, even when the file held it. | `a211d20:src/deploydesk/tools.py:158–162,497–501` `tests/test_answer.py:882–885` | The old look-up classified the Latin-1 file containing `cus_acme` as `not_found`. |
| `LEARNINGS.md:4172–4173` `UnicodeDecodeError` is a kind of `ValueError`. | `src/deploydesk/tools.py:504–510` `tests/test_tools.py:130–145` | Python's base classes for the decoding error include `UnicodeError` and `ValueError`. |
| `LEARNINGS.md:4173–4174` The old file reader missed the error and the classifier reported every `ValueError` as a missing record. | `a211d20:src/deploydesk/tools.py:138–162,497–501` | **Doesn't hold (A).** The reader missed `UnicodeDecodeError`. The classifier already returned `unavailable` for `ToolNotAllowedError`, a subclass of `ValueError`. |
| `LEARNINGS.md:4176` A missing record has its own error, `ToolRecordNotFoundError`. | `src/deploydesk/tools.py:126–128,585–586` | A look-up of `cus_unknown` raises the named error. |
| `LEARNINGS.md:4176–4177` The error applies when no record has the id or the file holds no records. | `src/deploydesk/tools.py:542–546,580–586` `tests/test_tools.py:289–312` | Both an absent id in a list of records and an empty JSON list raise the named error. |
| `LEARNINGS.md:4177–4178` Only the named error reports `not_found`. Every other error reports `unavailable`. | `src/deploydesk/tools.py:158–169` `tests/test_tools.py:126–145` | **Doesn't hold (B).** Only the named error maps to `not_found`. Timeouts, duplicate ids and stale records have three separate outcomes. |
| `LEARNINGS.md:4178–4179` An empty file used to read as missing because `max()` of an empty list raises `ValueError`. | `a211d20:src/deploydesk/tools.py:497–503,533–535,600` `tests/test_tools.py:302–312` | **Doesn't hold (C).** Before F5, `[]` reached `max()` and gave `not_found`. A file with zero bytes failed JSON reading and gave `unavailable`. |
| `LEARNINGS.md:4179–4180` The reader now counts the decoding error as a file it can't read. | `src/deploydesk/tools.py:504–510` `tests/test_tools.py:267–286` | Each Latin-1 file raises `ToolUnavailableError` with the decoding error as its cause. |
| `LEARNINGS.md:4182` Reading one fact from a broad error type breaks when a new cause raises that type. | `a211d20:src/deploydesk/tools.py:158–162,497–501` | The Latin-1 bytes were enough to make the old classifier infer an absent id. The record was in the file. |
| `LEARNINGS.md:4183` `ToolNotAllowedError` was the first such cause and got an exception to the rule. | `760d28d:src/deploydesk/tools.py:104–128` `a211d20:src/deploydesk/tools.py:158–162` | The first shared classifier already treated a rejected tool name as a separate case. It was the only named exception to the old `ValueError` rule. |
| `LEARNINGS.md:4183–4184` The second cause replaced the rule. | `a211d20:src/deploydesk/tools.py:158–162` `src/deploydesk/tools.py:164–169` | The decoding fault led to the rule that checks for `ToolRecordNotFoundError`. |
| `LEARNINGS.md:4186–4187` All 188 questions kept the same look-up outcomes. | `a211d20:src/deploydesk/tools.py:142–162` `src/deploydesk/tools.py:147–169` `site/data/manifest.json:7–19` | Question-set entries: 177. Recordings: 11. Look-ups: 52. Both versions gave 51 `ok` and 1 `not_found`. Outcome differences: 0. |
| `LEARNINGS.md:4187` The tests write their own Latin-1 file. | `tests/test_tools.py:267–286,607–625` `tests/test_answer.py:879–885` | The look-up, evidence and graph tests each write their file under `tmp_path`. |
| `LEARNINGS.md:4187–4188` A file added to `data/fixtures/` would change the data version that every recording holds. | `src/deploydesk/data_version.py:23–36` `src/deploydesk/offline/demo_data.py:269–285` `site/data/recordings/adv_issue_refund.json:5` `site/data/manifest.json:2,7–19` | **Doesn't hold (D).** All 11 saved headers hold `5b017edb5c56`. One extra fixture in a temporary copy gives `4fa39355304f`. Export rejects the mismatch and the saved headers keep their original value. |

## `src/deploydesk/tools.py`

| Statement | Where it holds | Value on today’s data |
| --- | --- | --- |
| `src/deploydesk/tools.py:126` Callers that catch `ValueError` for a missing record can keep doing so. | `src/deploydesk/tools.py:127` `tests/test_tools.py:289–299` | A missing `cus_acme` raises an instance of both `ToolRecordNotFoundError` and `ValueError`. |
| `src/deploydesk/tools.py:128` The error means a fixture has no record for the id or holds no records. | `src/deploydesk/tools.py:542–546,580–586` `tests/test_tools.py:289–312` | Absent id and `[]` each raise the named error. |
| `src/deploydesk/tools.py:148` The classifier returns the outcome and handoff reason for a failed read-only tool call. | `src/deploydesk/tools.py:147–169` `src/deploydesk/answer.py:937–950` | The unavailable subscription returns `("unavailable", "tool_unavailable")`. The graph saves both values. |
| `src/deploydesk/tools.py:154` The outcome and handoff reason are shared with the MCP tool response. | `src/deploydesk/mcp_server.py:145–151` `src/deploydesk/answer.py:937–950` `tests/test_mcp_server.py:204–227` | **Doesn't hold (E).** The graph uses both values. The Model Context Protocol (MCP) tool error sends only the reason, such as `tool_not_found`. |
| `src/deploydesk/tools.py:155` Only `ToolRecordNotFoundError` reports a missing record. | `src/deploydesk/tools.py:158–169` `tests/test_tools.py:126–145` | The classifier maps just the named error to `not_found`. |
| `src/deploydesk/tools.py:164–165` A plain `ValueError` can come from reading a file, as bytes that aren't UTF-8 did. | `a211d20:src/deploydesk/tools.py:497–501` `src/deploydesk/tools.py:504–510` `tests/test_tools.py:132–134,267–286` | **Doesn't hold (F).** The old reader let `UnicodeDecodeError` escape. Its type is a subclass of `ValueError`. A plain `ValueError` is a distinct test input. |
| `src/deploydesk/tools.py:165` Only the named error may say that no record has the id. | `src/deploydesk/tools.py:158–169` | The decoding error and a plain `ValueError` both map to `unavailable`. |
| `src/deploydesk/tools.py:221` `get_subscription` raises the named error for an absent subscription or a file with no records. | `src/deploydesk/tools.py:224–229,542–546,580–586` `tests/test_tools.py:289–312` | A valid file missing `cus_acme` and a list of zero subscriptions each raise `ToolRecordNotFoundError`. |
| `src/deploydesk/tools.py:251` `get_invoice` raises the named error for an absent invoice or a file with no records. | `src/deploydesk/tools.py:254–259,542–546,580–586` | The invoice passes its file and id to the same reader and matching rules. |
| `src/deploydesk/tools.py:507–508` The reader names `UnicodeDecodeError` because its `OSError` handler cannot catch it. | `src/deploydesk/tools.py:504–510` `tests/test_tools.py:267–286` | The Python class derives from `ValueError`. Both Latin-1 test files now raise `ToolUnavailableError`. |
| `src/deploydesk/tools.py:539` The reader raises the named error for an empty list or a missing match. | `src/deploydesk/tools.py:542–546,580–586` `tests/test_tools.py:289–312` | Those two cases raise the named exception. |
| `src/deploydesk/tools.py:544` Error text says the fixture holds no records. | `src/deploydesk/tools.py:224–229,254–259,542–544` `tests/test_tools.py:302–312` | Given `[]`, the subscription message is `subscription fixture holds no records`. |
| `src/deploydesk/tools.py:577` `_find_record` raises the named error when no record matches the id. | `src/deploydesk/tools.py:580–586` `tests/test_tools.py:289–299` | The file holds `cus_other`. Looking for `cus_acme` raises `ToolRecordNotFoundError` with the id in its message. |

## Tests

| Statement | Where it holds | Value on today’s data |
| --- | --- | --- |
| `tests/test_tools.py:132` `ToolRecordNotFoundError` maps to `not_found` and `tool_not_found`. | `src/deploydesk/tools.py:166–167` `tests/test_tools.py:145` | Both values match the expected pair. |
| `tests/test_tools.py:133` A plain `ValueError` maps to `unavailable` and `tool_unavailable`. | `src/deploydesk/tools.py:158–169` `tests/test_tools.py:145` | The plain error reaches the final return. |
| `tests/test_tools.py:134` A decoding error for an invalid UTF-8 byte has the same unavailable pair. | `src/deploydesk/tools.py:158–169` `tests/test_tools.py:145` | The synthetic error names byte `e9` and reaches the final return. |
| `tests/test_tools.py:143` The test checks each mapped failure and the outcome for other errors. | `src/deploydesk/tools.py:158–169` `tests/test_tools.py:126–145` | Cases: 9. The test checks both returned values for each case. |
| `tests/test_tools.py:270–273` Look-up test label `subscription`. | `tests/test_tools.py:270,280–286` `src/deploydesk/tools.py:224–229` | This case reads `subscriptions.json` for `cus_acme`. |
| `tests/test_tools.py:271–273` Look-up test label `invoice`. | `tests/test_tools.py:271,280–286` `src/deploydesk/tools.py:254–259` | This case reads `invoices.json` for `inv_acme_2026_07`. |
| `tests/test_tools.py:275,278` The look-up is unavailable when its file holds the id in unreadable text. | `tests/test_tools.py:267–286` `src/deploydesk/tools.py:504–510` | Both cases write their id and the label “Café” as Latin-1. Both expect `ToolUnavailableError` and the unavailable pair. |
| `tests/test_tools.py:289` The subscription test names a missing id and the named error. | `tests/test_tools.py:292–299` | The valid list contains only `cus_other`. The test asks for `cus_acme`. |
| `tests/test_tools.py:290` The error names the missing record and stays catchable as `ValueError`. | `src/deploydesk/tools.py:126–128,585–586` `tests/test_tools.py:296–299` | The test checks the named type, the “subscription not found” text and `isinstance(..., ValueError)`. The message also includes `cus_acme`. |
| `tests/test_tools.py:302` The empty subscription fixture raises the named missing-record error. | `tests/test_tools.py:309–312` `src/deploydesk/tools.py:542–544` | The test requires `ToolRecordNotFoundError` for `[]`. |
| `tests/test_tools.py:303` An empty fixture list reports a missing record. | `tests/test_tools.py:309–312` `src/deploydesk/tools.py:166–167,542–544` | There are zero records in the test file. The named error maps to `not_found`. |
| `tests/test_tools.py:306` `tmp_path` holds the empty fixture file in this test. | `tests/test_tools.py:302–312` | Pytest supplies the directory. The test writes `[]` there. |
| `tests/test_tools.py:614` Evidence test label `missing-file`. | `tests/test_tools.py:607–625` `src/deploydesk/tools.py:735–738` | `None` skips the file write. The error names the missing path. |
| `tests/test_tools.py:614` Evidence test label `invalid-json`. | `tests/test_tools.py:607–625` `src/deploydesk/tools.py:735–738` | The file contains `not JSON`. Reading its text succeeds and JSON parsing fails. |
| `tests/test_tools.py:614` Evidence test label `non-utf8`. | `tests/test_tools.py:607–625` `src/deploydesk/tools.py:735–738` | The file contains the requested invoice id and the Latin-1 bytes for “Café”. UTF-8 decoding fails. |
| `tests/test_tools.py:617` The evidence error names the file path for all three cases. | `tests/test_tools.py:619–625` `src/deploydesk/tools.py:735–738` | Each case checks `cannot read tool fixture: <path>` and the presence of the original error. |
| `tests/test_answer.py:748` The missing subscription record uses the named error and maps to the missing-record pair. | `tests/test_answer.py:744–750,789–811` `src/deploydesk/tools.py:166–167` | The stand-in look-up for `cus_missing` produces `not_found` and `tool_not_found`. |
| `tests/test_answer.py:879` A non-UTF-8 fixture causes a decline and records `unavailable`. | `tests/test_answer.py:882–902` `src/deploydesk/answer.py:867–873,937–950` | The run records `abstained`, `tool_unavailable` and one `unavailable` look-up. Answer model calls: 0. |
| `tests/test_answer.py:880` The requested customer is in the file that the look-up can't read. | `tests/test_answer.py:882–895` `src/deploydesk/tools.py:504–510` | The Latin-1 file contains `cus_acme` and the plan “Croissance café”. |
| `tests/test_answer.py:889` “What plan is customer cus_acme on?” | `src/deploydesk/tools.py:454–469` `tests/test_answer.py:882–895,900–902` | The question selects one subscription call for the id in the Latin-1 file. |
| `tests/test_answer.py:902` “The records were unavailable when I looked up cus_acme.” | `src/deploydesk/answer.py:192–198,657–674` `tests/test_answer.py:897–902` | The reply contains the unavailable sentence with the requested id filled in. |
| `tests/test_mcp_server.py:209` The stand-in “missing” invoice failure maps to `tool_not_found`. | `src/deploydesk/tools.py:166–167` `src/deploydesk/mcp_server.py:145–151` `tests/test_mcp_server.py:219–227` | The test raises the named error and receives a tool error with the reason `tool_not_found`. |

## Milestone decisions

| Statement | Where it holds | Value on today’s data |
| --- | --- | --- |
| `dev/milestones/milestone-12-ring10-recorded-mode.md:1422` Found on 2026-12-10. The decoding error for bytes that aren't UTF-8 is a kind of `ValueError`. | `src/deploydesk/tools.py:504–510` `tests/test_tools.py:132–134,267–286` | The working guide dates the finding 2026-12-10. Python reports `UnicodeDecodeError` as a subclass of `ValueError`. |
| `dev/milestones/milestone-12-ring10-recorded-mode.md:1423` The old classifier reported every `ValueError` as a missing record. | `a211d20:src/deploydesk/tools.py:138–162` | **Doesn't hold (G).** The old classifier expressly excluded `ToolNotAllowedError` and returned `unavailable` for it. |
| `dev/milestones/milestone-12-ring10-recorded-mode.md:1424` Decided on 2026-12-10. | `dev/milestones/milestone-12-ring10-recorded-mode.md:1424–1430` | The working guide records that date above both decisions. |
| `dev/milestones/milestone-12-ring10-recorded-mode.md:1425` An absent record or a file with no records gets its own error. | `src/deploydesk/tools.py:126–128,542–546,580–586` `tests/test_tools.py:289–312` | An absent id and `[]` raise `ToolRecordNotFoundError`. |
| `dev/milestones/milestone-12-ring10-recorded-mode.md:1425–1426` Only the named error reports that no record has the id. | `src/deploydesk/tools.py:158–169` `src/deploydesk/answer.py:192–198` | The classifier uses `not_found` only for `ToolRecordNotFoundError`. |
| `dev/milestones/milestone-12-ring10-recorded-mode.md:1426–1427` Any other error reports that the records were unavailable. | `src/deploydesk/tools.py:158–169` `src/deploydesk/answer.py:192–198` | **Doesn't hold (H).** A timeout, duplicate id or stale record has its own classification and sentence. |
| `dev/milestones/milestone-12-ring10-recorded-mode.md:1428–1429` The eval, judge model and recordings fetch each look-up's record from the same files. | `src/deploydesk/offline/eval.py:525–530` `src/deploydesk/offline/demo_record.py:550–555` `src/deploydesk/offline/judge.py:273–277,289–304,622–638` `src/deploydesk/tools.py:699–729` | **Doesn't hold (I).** The shared reader fetches records for successful calls only. The judge model reads saved evidence when the saved answer already includes it. |
| `dev/milestones/milestone-12-ring10-recorded-mode.md:1429–1430` When a file's bytes aren't UTF-8, the evidence fetch names the file, as for a missing file. | `src/deploydesk/tools.py:707–714,735–738` `tests/test_tools.py:607–625` | The missing and Latin-1 invoice files both give `cannot read tool fixture: <path>`. |
| `dev/milestones/milestone-12-ring10-recorded-mode.md:1433` Checked on 2026-12-10. The page and reference need no change for F5. | `site/steps/account/index.html:339–385` `site/js/account-records.js:94–120,131` `docs/reference.md:311–312,773–781` `src/deploydesk/answer.py:192–198` | The deep dive already gives the same five reply sentences. The records page shows the duplicate and stale examples. The reference has no list of account look-up outcomes. |
| `dev/milestones/milestone-12-ring10-recorded-mode.md:1433–1435` The unreadable-file box already gives the unavailable reply. | `site/steps/account/index.html:376–377` `src/deploydesk/answer.py:197,657–664` `tests/test_answer.py:897–902` | The page says “The records were unavailable when I looked up the id.” The code fills the placeholder with `cus_acme` in the test. |
| `dev/milestones/milestone-12-ring10-recorded-mode.md:1435` The reference does not list the look-up outcomes. | `docs/reference.md:119,128,311–312,683,781` `src/deploydesk/reviewer.py:162–173` `src/deploydesk/schema.py:49` | The reference says answer review gets each failed call's outcome, as its prompt does. It gives none of the five outcome names or their reply sentences. |

## Requested checks on unchanged text

| Statement | Where it holds | Value on today’s data |
| --- | --- | --- |
| `site/steps/account/index.html:339–340` The five failure cards give the reply sentences with the requested id as a placeholder. | `src/deploydesk/schema.py:49` `src/deploydesk/answer.py:192–198,657–664` `tests/test_answer.py:1017–1026` | All five card sentences match the code after replacing “the id” with `{id}`. |
| `site/steps/account/index.html:348–349` No record has that id. “I found no record for the id.” | `src/deploydesk/tools.py:166–167,585–586` `src/deploydesk/answer.py:193` `site/data/recordings/page_unknown_customer_plan.json:240–264` | The recorded `cus_unknown` subscription call gives `not_found` and “I found no record for cus_unknown.” |
| `site/steps/account/index.html:357–358` More than one record has that id. | `src/deploydesk/tools.py:160–161,580–590` `src/deploydesk/answer.py:194` `data/fixtures/tool-failures/ambiguous/invoices.json:3,13` | Two records share `inv_ambiguous`. Its outcome is `ambiguous` and the sentence says more than one matches. |
| `site/steps/account/index.html:367–369` A record more than 90 days older than the newest in its file is out of date. | `src/deploydesk/tools.py:119,611,627–631` `src/deploydesk/answer.py:195` `data/fixtures/tool-failures/stale/subscriptions.json:18,29,40` | The 91-day example gives `stale` and the out-of-date sentence. The 90-day example gives `ok`. |
| `site/steps/account/index.html:376–377` An unreadable file or unusable record date produces the unavailable sentence. | `src/deploydesk/tools.py:504–510,542–547,647–654` `src/deploydesk/answer.py:197` `tests/test_tools.py:223–264` `tests/test_answer.py:897–902` | Invalid dates and unreadable bytes both take the unavailable route. |
| `site/steps/account/index.html:384–385` A timed-out look-up gives the “took too long” sentence. | `src/deploydesk/tools.py:158–159` `src/deploydesk/answer.py:196` `tests/test_answer.py:1017–1026` | `TimeoutError` gives `timeout` and the sentence says the look-up for the requested id took too long. |
| `site/account-records/index.html:41–46` The script fills the failure examples from the site's data. | `site/js/account-records.js:39–43,94–120,131` `site/data/fixtures.json:803–937` | The page's failure examples come from the duplicate and stale folders. They include records for comparison at and below the date limit. |
| `site/js/words.js:303–306` Tests point look-ups at the examples. Two records with the same id stop a look-up regardless of letter case. | `src/deploydesk/tools.py:33,224–229,254–259,580–590` `tests/test_tools.py:92–123` `site/data/fixtures.json:803–868` | The mixed-case invoice examples give `ambiguous` for either spelling. Regular look-ups use the file at the top of `data/fixtures/`. |
| `site/js/words.js:307–312` Sample age notes use the newest date in the same file and stop past the stated limit. | `site/js/account-records.js:63–69,101–119` `src/deploydesk/tools.py:119,611,627–631` `data/fixtures/tool-failures/stale/subscriptions.json:7,18,29,40` | The example ages are 121, 0, 91 and 90 days. The two examples over 90 give `stale`. |
| `docs/ARCHITECTURE.md:646–648` An unreadable record stops the look-up. | `src/deploydesk/tools.py:504–510,542–547,647–654` `src/deploydesk/answer.py:929–950` `tests/test_answer.py:897–902` | The Latin-1 file stops the call and produces an `unavailable` trace entry. The graph gets no record for that look-up. |
| `docs/running.md:1061` A failed MCP tool call returns a named reason, such as `tool_not_found` or `tool_data_stale`. | `src/deploydesk/mcp_server.py:74–87,145–151` `tests/test_mcp_server.py:173–182,204–227` | An absent account id and an empty policy search both return `tool_not_found`. A stale account record returns `tool_data_stale`. |

## Proposed wording

- **A · `LEARNINGS.md:4173–4174`.** “The file reader let `UnicodeDecodeError` escape. The classifier treated it as a missing record because it only exempted `ToolNotAllowedError` from its `ValueError` rule.”
- **B · `LEARNINGS.md:4177–4178`.** “Only `ToolRecordNotFoundError` maps to `not_found`. Timeouts, duplicate ids and stale records keep their own outcomes. The remaining errors map to `unavailable`.”
- **C · `LEARNINGS.md:4178–4179`.** “A file containing the JSON list `[]` used to report a missing record because `max()` raised `ValueError`.”
- **D · `LEARNINGS.md:4187–4188`.** “Adding a fixture would change today's computed data version. All 11 recordings would still hold the old version. The site export would stop at the first mismatch.”
- **E · `src/deploydesk/tools.py:154`.** “The graph's look-up outcome and handoff reason. The MCP tool error uses the reason.”
- **F · `src/deploydesk/tools.py:164–165`.** “`# why:` Python raises a kind of `ValueError` when UTF-8 decoding fails. Only the named error confirms the id is missing.”
- **G · `dev/milestones/milestone-12-ring10-recorded-mode.md:1423`.** “The classifier treated the decoding error as a missing record because its `ValueError` rule only exempted `ToolNotAllowedError`.”
- **H · `dev/milestones/milestone-12-ring10-recorded-mode.md:1426–1427`.** “Timeouts, duplicate ids and stale records keep their own outcomes. The remaining errors report that the records were unavailable.”
- **I · `dev/milestones/milestone-12-ring10-recorded-mode.md:1428–1429`.** “Eval saves records for successful look-ups, and new recordings save them too. Both use the same account files. The judge model uses evidence that the saved answer already carries. For older scored results, it fetches records for successful look-ups from the same files.”

## Local comparisons

The four question sets supplied 53 + 18 + 53 + 53 entries. They are `evals/datasets/comparison_53.jsonl:1–53`, `evals/datasets/fresh_adjudication.jsonl:1–18`, `evals/datasets/golden_53.jsonl:1–53` and `evals/datasets/ring1_cases.jsonl:1–53`. The category labels in `evals/datasets/question_categories_v1.jsonl:1–71` supply no question text.

I ran every call that `select_tool_calls` chose, once with the code from `a211d20` and once with the working code. The only `not_found` came from the recording `page_unknown_customer_plan`.

I copied the data hashed by `data_version` to a temporary directory. Adding `fixtures/f5-version-probe.json` containing `[]` and a newline gave the different version above. The version check that the export uses stopped on the first saved recording.

## Checks

- `ORT_DISABLE_TELEMETRY=1 caffeinate -d -i make check` exited 0. Statement coverage was 99.34% across 9,181 statements, with 61 unrun. Coverage for `tools.py` was 100%. Diagrams passed: 66 of 66. The browser check passed in 295.9 seconds.

## Decisions

On 2026-12-10 Claude Code checked each row marked Doesn't hold against the code. Every row was in
wording the person hadn't reviewed. These changes came after Codex's table, so Codex didn't
recheck them.

**Fixed: 9 rows.**

- A and G: LEARNINGS and the milestone guide say that `tool_failure_details` reported every
  `ValueError` but `ToolNotAllowedError` as a missing record.
- B and H: both say that a timeout, a duplicated id and an out-of-date record keep their own
  outcomes. Only the other errors report `unavailable`.
- C: LEARNINGS says that a file holding `[]` read as missing. The milestone guide and four
  docstrings in `tools.py` now say "an empty list" too, in place of "no records". A file with no
  bytes isn't JSON, so it reports `unavailable`.
- D: LEARNINGS says that an added file would change today's data version, so no recording would
  match it and `make demo-data` would stop.
- E: the docstring of `tool_failure_details` says that the MCP server's tool error sends only the
  reason.
- F: the `# why:` comment says that reading the file can raise a `ValueError` too, and names
  `UnicodeDecodeError`, in place of "a plain `ValueError`".
- I: the milestone guide says that the eval and the recordings fetch the record of each look-up
  that succeeded. The judge model fetches it only for a saved answer that doesn't hold it.

Codex's proposed wording used "classifier" for `tool_failure_details`. The fixes name the function
instead.
