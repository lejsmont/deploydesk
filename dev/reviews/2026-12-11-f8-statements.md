# F8 statement check, 2026-12-11

- **Code checked.** HEAD was `a110cdf`. Historical checks read `da2274f`. The pages, documentation and figure list were in the working tree. ADR-0064 was untracked.
- **Working-tree diff.** SHA-256 `48cf3399bd6a55c8576ae057759fd24000dcbaf96fcae08381a9e4da585c0a02` for the scoped diff against `a110cdf`, with zero lines of context and before this record.
- **Committed diff.** SHA-256 `4583deb4807134b137cad52505470e1563cc5c510bcc898cb07389d09fdb7c27` for the scoped diff from `da2274f` to `a110cdf`, with zero lines of context.
- **New ADR.** SHA-256 `09ab6b754e01d598c3f2aaa418e2dc98a89ef2b877d9b011ee3510a65d1186b3`.
- **Statements checked.** Rows: 293. Findings: 19 rows, 13 distinct corrections.

I read Write a draft and Check the result in Chromium at `127.0.0.1:8000`. Both pages drew their two worked examples and matched the recordings. I played both shared recordings to completion at 4× with the home page's Play button. The current-plan draft had two citations and no handoff. The Slack draft had no citations and handed off. These recordings predate F8. The request illustrations are static.

`ADR-0064` refers to `docs/adr/0064-the-answer-models-call-holds-the-reply-to-its-fields.md`. A revision before a path identifies a historical copy. The provider links describe API behavior. The request and reply probes used stand-ins or an in-process transport throughout.

## `LEARNINGS.md`

| Statement | Where it holds | Value on today’s data |
| --- | --- | --- |
| `LEARNINGS.md:4236` Date and title of the decision. | `ADR-0064:1,4,46–47` | The dated entry names the three-field request. |
| `LEARNINGS.md:4238–4239` The draft, revisions, repairs and larger retry carry the three-field schema to the client. | `src/deploydesk/answer.py:220–237,1078–1097,1477–1485` `tests/test_answer.py:156–157,207–245,1773–1785` | One draft, one revision, ordinary repairs and the 1,600-token test retry all pass the same schema object. The next two sentences give the provider rules. |
| `LEARNINGS.md:4239–4240` Anthropic always gets the schema. | `src/deploydesk/llm.py:244–260` `tests/test_llm.py:926–953` | Each answer-model call supplies it. The adapter sent it with and without extra effort. |
| `LEARNINGS.md:4240–4241` OpenAI-format endpoints get the built-in schema only on opt-in, since the code does not test support. | `src/deploydesk/config.py:454–469` `src/deploydesk/llm.py:447–460` | The adapter uses the flag and the caller's schema. It sends no capability probe. |
| `LEARNINGS.md:4241–4242` The check still owns nonempty text and the citation rule for replies that do not hand off. | `src/deploydesk/answer.py:220–237,1444–1448` `src/deploydesk/schema.py:122–140` | The schema has a plain string, plain array and boolean. On both revisions, empty text and a non-handoff with no citations each took one repair. |
| `LEARNINGS.md:4242–4243` Link to the decision. | `ADR-0064:44–63` | The target covers the request schema and the checks that stay. |
| `LEARNINGS.md:4245` The SDK's `extra_body` takes precedence. | `.venv/lib/python3.12/site-packages/anthropic/_base_client.py:529–536,2547–2555` | SDK 0.125.0 sent only the extra `output_config` on collision. See the transport probe below. |
| `LEARNINGS.md:4245–4247` Extra effort could silently drop the schema. | `src/deploydesk/llm.py:244–260` SDK probe below | Named `format` plus extra `effort` serialized as `{"effort":"low"}` with no `format` and no SDK error. |
| `LEARNINGS.md:4247–4248` The adapter merges the two and rejects a caller-supplied `format`. | `src/deploydesk/llm.py:247–259,585–592` `tests/test_llm.py:926–970` | The adapter sent both keys. A caller-supplied `format` raised before SDK construction. |
| `LEARNINGS.md:4248` A field shared by adapter and extra settings needs collision handling. | `src/deploydesk/llm.py:29–35,244–259,355–364,595–620` | Anthropic merges `output_config`. OpenAI reserves `response_format` on opt-in. The common check rejects collisions on reserved keys. |
| `LEARNINGS.md:4250` The chunk-summary writer reads the answer model's settings. | `src/deploydesk/offline/chunk_summaries.py:142–159` `src/deploydesk/config.py:429–469` | With work pending, it reads the answer model id, credentials, provider, address, limits and extra settings. |
| `LEARNINGS.md:4250–4252` OpenAI reservation would reject the writer's `json_object` if the writer used the opt-in. | `src/deploydesk/llm.py:355–364,595–620` `tests/test_llm.py:1019–1037` | The same extra `response_format` is accepted with opt-in off and rejected with it on. |
| `LEARNINGS.md:4252–4253` The writer's role ignores the opt-in. | `src/deploydesk/config.py:454–469` `tests/offline/test_chunk_summaries.py:1057–1085` | Both `true` and `yes` left the writer's two requests in `json_object` mode. |
| `LEARNINGS.md:4255` The prompt version stayed `f5650de87f82` on 2026-12-11. | `src/deploydesk/prompting.py:16–53` `ADR-0064:4,61` | `prompt_version()` returned the same value at both revisions. The four prompt files are byte-identical across them. |
| `LEARNINGS.md:4255–4256` No saved answer the prompt loop reads has that version. | `prompt_loop/judge.py:27,47–50,70–77,101–107` `prompt_loop/retest.py:206–226` `evals/results/2026-12-11T101556.243305Z.jsonl:1–106` | No matching `SavedAnswer` or reusable live run. The retest opens 15 top-level results with that version. All are stand-in answer model or offline fallback scores. |
| `LEARNINGS.md:4256` The milestone's carried item takes up the version gap. | `dev/milestones/milestone-12-ring10-recorded-mode.md:1979–1983` | It says to cover the reply fields and schema before the next prompt-loop pass. |
| `LEARNINGS.md:4258–4259` The env example and code need to land together, as checked by the env example test. | `tests/test_container.py:182–195` `conftest.py:56–68` `a110cdf:.env.example:20–23` `a110cdf:src/deploydesk/config.py:454–456` | The test checks the resulting tree. The commit adds the setting to both files with no test exemption. |
| `LEARNINGS.md:4259–4261` The first draft used a test exemption and review moved the env line to the code commit. | `da2274f:tests/test_container.py:182–195` `a110cdf:.env.example:20–23` `a110cdf:tests/test_container.py:182–195` | The commit verifies the env line landed with the code. The earlier exemption and review instruction are reported in this entry and could not be independently verified from either Git tree. |

## Documentation and milestone guide

| Statement | Where it holds | Value on today’s data |
| --- | --- | --- |
| `docs/ARCHITECTURE.md:697–698` The call carries `ANSWER_REPLY_SCHEMA`, always for Anthropic and on opt-in for OpenAI-format requests. | `src/deploydesk/answer.py:220–237,1097` `src/deploydesk/llm.py:244–260,447–460` | The built-in schema requires `text`, `citations` and `needs_escalation`. Both adapters send it under the stated rules. |
| `docs/ARCHITECTURE.md:698–699` The provider holds the reply to those fields. | `src/deploydesk/llm.py:250–259,447–451` `ADR-0064:111,128–129` | For a completed constrained reply. The decision also gives the refusal and cut-off exceptions. [Anthropic invalid outputs](https://platform.claude.com/docs/en/build-with-claude/structured-outputs#invalid-outputs) [OpenAI refusals](https://developers.openai.com/api/docs/guides/structured-outputs?api-mode=chat#refusals-with-structured-outputs) |
| `docs/ARCHITECTURE.md:699–700` Ordinary repairs and the larger retry also carry it, with a link to the decision. | `src/deploydesk/answer.py:1477–1485` `ADR-0064:54,73–74` | Both arguments are wired. One test took a repair and another increased the limit to 1,600. |
| `docs/ARCHITECTURE.md:725–726` The reply must use the format the prompt asks for. | `src/deploydesk/prompts/answer_draft.txt:6` `src/deploydesk/llm.py:37–56` `src/deploydesk/answer.py:489–493,1434–1458` | **Doesn't hold (L).** The prompt asks for JSON only. The parser accepts prose around an intact object and can read some non-boolean handoff values. |
| `docs/ARCHITECTURE.md:726` The schema holds the reply to the requested format when the call carries one. | `src/deploydesk/answer.py:220–237` `src/deploydesk/llm.py:244–259,447–459` | On a completed constrained reply the provider enforces the types, required keys and absence of extra keys. [Anthropic structured outputs](https://platform.claude.com/docs/en/build-with-claude/structured-outputs) |
| `docs/ARCHITECTURE.md:727–728` Each citation names a chunk from the search. | `src/deploydesk/answer.py:496–501,1446–1448` | The code compares each document and chunk id pair against the returned pairs. |
| `docs/ARCHITECTURE.md:728–729` A non-handoff needs one or more citations. | `src/deploydesk/schema.py:127–140` | A non-handoff with `[]` needed one repair. The Slack recording handed off with `[]`. |
| `docs/ARCHITECTURE.md:729–730` The schema leaves citation membership, citation presence and nonempty text to the check. | `src/deploydesk/answer.py:220–237,1434–1448` | Today's schema has neither the returned ids nor length or conditional citation constraints. Code checks ordinary replies and handles cut-offs in their own branch. |
| `docs/ARCHITECTURE.md:759–760` The larger retry resends the draft prompt with no failed reply or reason and a larger limit. | `src/deploydesk/answer.py:1437–1443,1477–1485` `tests/test_answer.py:207–223` | Both calls receive identical prompt text and schema. The second gets `max_output_tokens=1600` in the test. The cut-off reason is recorded locally. |
| `docs/ARCHITECTURE.md:760` The larger limit can be used once per question. | `src/deploydesk/answer.py:1437–1443,1502–1505` `src/deploydesk/request_calls.py:103–109` | The request's shared flag stops a second larger call. |
| `docs/ARCHITECTURE.md:2115` `LLMClient.generate` takes an optional `reply_schema` and each adapter follows its provider rule. | `src/deploydesk/llm.py:100–109,244–259,447–459` | Anthropic includes a supplied schema. OpenAI also needs the flag. The default argument is `None`. |
| `docs/ARCHITECTURE.md:2223` Link to the Sonnet 5.5 decision in the reordered list. | `docs/adr/0044-answer-with-sonnet-5-5.md:1,21–35` | The target records the choice of answer model. |
| `docs/ARCHITECTURE.md:2224` Link to the prompt-file decision in the reordered list. | `docs/adr/0038-packaged-prompts-and-default-escaping.md:1,25–52` | The target describes packaged prompt files and escaping. |
| `docs/ARCHITECTURE.md:2225` Link to the reply schema decision. | `ADR-0064:1,46–59` | The target describes the schema sent with the call. |
| `docs/reference.md:79` `LLM_JSON_SCHEMA` is optional, for OpenAI-format requests, and blank means false. | `src/deploydesk/config.py:454–469` `src/deploydesk/llm.py:545–567` `tests/test_config.py:555–577` | Unset, blank and `false` produced `False`. ` TRUE ` produced `True`. Anthropic's adapter does not use this flag for sending. It is still parsed for the answer role. |
| `docs/reference.md:79` True sends the three-field schema as a `json_schema` `response_format`. | `src/deploydesk/answer.py:220–237,1097,1480–1485` `src/deploydesk/llm.py:447–459` | The opted-in request sets `name=reply`, `strict=True` and all three required fields. |
| `docs/reference.md:79` Set true only when the endpoint supports it. | `src/deploydesk/llm.py:447–460` | The adapter sends one request with the configured format and does not probe or retry without it. |
| `docs/reference.md:79` If false or blank, only the prompt asks for the fields. | `src/deploydesk/llm.py:355–364,441–459` `tests/test_llm.py:1019–1044` | **Doesn't hold (A).** The adapter adds no built-in schema. It still passes an explicit `LLM_EXTRA_PARAMS.response_format`, including a caller-supplied schema where supported. |
| `docs/reference.md:79` Invalid values stop with an error. | `src/deploydesk/config.py:454–456` `tests/test_config.py:580–586` | `yes` raises `LLM_JSON_SCHEMA must be true or false`. Surrounding whitespace and case are normalized. |
| `docs/reference.md:79` Anthropic always sends the built-in schema and the summary writer ignores the flag. | `src/deploydesk/llm.py:244–259,544–554` `src/deploydesk/config.py:454–469` `tests/offline/test_chunk_summaries.py:1057–1085` | The adapter test sent the schema with and without effort. Both values in the summary test left its format alone. |
| `docs/reference.md:82` `LLM_EXTRA_PARAMS` is a JSON object added to each answer-model request. | `src/deploydesk/config.py:460–469` `src/deploydesk/llm.py:244–259,441–459,595–620` | Extra request fields stay in the body. Anthropic moves the extra `output_config` into the merged named argument. |
| `docs/reference.md:82` Extra settings cannot replace the model, prompt, output limit or the schema enabled by the adapter. | `src/deploydesk/llm.py:29–35,162–163,355–364,585–620` | Anthropic rejects extra `output_config.format`. Opted-in OpenAI rejects extra `response_format`. Both reserve their model, messages and output cap. |
| `docs/reference.md:82` Anthropic sends effort and schema in the same `output_config`. | `src/deploydesk/llm.py:244–259` `tests/test_llm.py:926–953` | `effort=low` and `format.type=json_schema` serialize together. |
| `docs/running.md:145–146` CLI setup gives the OpenAI address and cap setting and opts in only with endpoint support. | `src/deploydesk/cli.py:182–222` `src/deploydesk/config.py:429–469` `src/deploydesk/llm.py:557–582` | OpenAI's cap field is required. The base URL selects the endpoint. The blank schema setting keeps the built-in field out. |
| `docs/running.md:237–238` HTTP setup gives the same settings. | `src/deploydesk/app.py:130–144,235–275` `src/deploydesk/config.py:429–469` | The HTTP path builds the same settings and client. |
| `docs/running.md:353–354` Ticket-request walkthrough uses the same answer-model setup. | `src/deploydesk/app.py:231–282` `src/deploydesk/answer.py:908–957` | `/query` uses the common client configuration. The gate can save a ticket request without an answer-model call. |
| `docs/running.md:1675–1676` Live evaluation uses `true` only for a documented `json_schema` Chat Completions format. | `src/deploydesk/config.py:454–469` `src/deploydesk/llm.py:447–459` | This is Chat Completions' `response_format`, with nested schema settings. [OpenAI Chat Completions](https://developers.openai.com/api/reference/resources/chat/subresources/completions/methods/create#body-response-format) |
| `docs/running.md:1676` Check the endpoint documentation for schema support. | `src/deploydesk/llm.py:447–459` | OpenAI documents `json_schema`, and DeepSeek documents its own supported types. DeployDesk relies on the operator to check. [OpenAI Chat Completions](https://developers.openai.com/api/reference/resources/chat/subresources/completions/methods/create#body-response-format) [DeepSeek Chat Completions](https://api-docs.deepseek.com/api/create-chat-completion/) |
| `docs/running.md:1676–1677` Leave the Anthropic setting blank because answer-model calls always carry the schema. | `src/deploydesk/config.py:454–469` `src/deploydesk/llm.py:244–260` | A blank flag has no effect on Anthropic's schema sending. |
| `docs/adr/README.md:91` JSON schema glossary label and ADR reference. | `ADR-0064:29–32,51–53` `src/deploydesk/answer.py:220–237` | The definition points to the correct decision. |
| `docs/adr/README.md:91` The schema describes fields and types in the request. | `src/deploydesk/answer.py:220–237` `src/deploydesk/llm.py:250–259,447–459` | The request carries an object with string, array and boolean fields. |
| `docs/adr/README.md:91` The provider holds the reply to that schema. | `ADR-0064:111,128–129` | The linked decision gives the rules for completed, constrained replies. [Anthropic structured outputs](https://platform.claude.com/docs/en/build-with-claude/structured-outputs) |
| `docs/adr/README.md:251` ADR-0064 supersedes ADR-0022 for Anthropic `output_config` on schema-carrying calls. | `docs/adr/0022-runtime-model-provider-registry.md:29–34` `src/deploydesk/llm.py:244–259` | The schema-bearing call passes the merged field as a named argument. A call without a schema keeps extra settings in `extra_body`. |
| `docs/adr/README.md:292` ADR-0064 link and title. | `ADR-0064:1` | The label and target agree. |
| `docs/adr/README.md:292` Three fields in each applicable call, with the Anthropic and opted-in OpenAI-format rules. | `src/deploydesk/answer.py:1097,1477–1485` `src/deploydesk/llm.py:244–259,447–459` | Both adapter tests confirm their respective sending rule. |
| `docs/adr/README.md:292` The check and repairs stay. | `src/deploydesk/answer.py:1434–1485` `tests/test_answer.py:1751–1788` | The stand-in invalid replies still need one repair each. The repair now also carries the schema. |
| `dev/demo-design/inventory.md:135` The draft's saved evidence omits whether the request carried the schema. | `src/deploydesk/schema.py:435–475,501–531` `src/deploydesk/request_calls.py:110–132` | The draft counts and saved answer remain. Neither has a schema flag. |
| `dev/milestones/milestone-12-ring10-recorded-mode.md:1979` The prompt version covers only four prompt files. | `src/deploydesk/prompting.py:16–53` | The function hashes names, lengths and bytes of the four files. |
| `dev/milestones/milestone-12-ring10-recorded-mode.md:1979–1980` F7 and F8 changed the request in `answer.py` and kept `f5650de87f82`. | `89ee3bd:src/deploydesk/answer.py:214–217` `a110cdf:src/deploydesk/answer.py:220–237,1097` | F7 removed confidence from the instruction. F8 added the request schema. The prompt-file hash at `da2274f` and `a110cdf` is `f5650de87f82`. |
| `dev/milestones/milestone-12-ring10-recorded-mode.md:1980–1981` The version cannot distinguish answers across those changes. | `src/deploydesk/prompting.py:43–53` `prompt_loop/group.py:264–278` `prompt_loop/retest.py:213–223` | The version comparison sees the same hash. Reuse has other gates too. |
| `dev/milestones/milestone-12-ring10-recorded-mode.md:1981–1982` No answer the prompt loop reads has the version as of 2026-12-11. | `prompt_loop/retest.py:206–226` `evals/results/2026-12-11T101556.243305Z.jsonl:1–106` `prompt_loop/data/history.jsonl:1` | No matching `SavedAnswer` or history row. The retest opens 15 top-level scored result files with the version and reuses none. |
| `dev/milestones/milestone-12-ring10-recorded-mode.md:1982–1983` The carry item calls for the version to cover the fields and schema before the next pass. | `ADR-0064:186–188,199–200` `docs/adr/0063-a-reply-has-no-confidence-score.md:43–48` | The instruction is future work. Today's hash covers neither addition. |

## ADR-0064

### Metadata, context and decision

| Statement | Where it holds | Value on today’s data |
| --- | --- | --- |
| `ADR-0064:1` Title. | `src/deploydesk/answer.py:220–237,1097` `src/deploydesk/llm.py:244–260` | The title describes the schema added to the answer-model request. |
| `ADR-0064:3` Status label. | `dev/milestones/milestone-12-ring10-recorded-mode.md:1554–1560` `a110cdf:src/deploydesk/answer.py:1097` | The record says Accepted. The milestone records the choice and the code implements it. |
| `ADR-0064:4` Date label. | `LEARNINGS.md:4236` | Both records say 2026-12-11. |
| `ADR-0064:5–7` Partial supersession of ADR-0022 and the named Anthropic argument. | `docs/adr/0022-runtime-model-provider-registry.md:29–34` `src/deploydesk/llm.py:244–260` | The schema call sends the merged `output_config` by name. Other extra fields still go through `extra_body`. |
| `ADR-0064:9` Context heading. | `ADR-0064:11–42` | It introduces the steps, fields and provider behavior. |
| `ADR-0064:11` A support agent asks DeployDesk a question. | `src/deploydesk/app.py:231–238,263–275` | `/query` accepts a question and hands it to the answer path. The graph test supplies the renewal question. |
| `ADR-0064:11` The question goes through named steps. | `src/deploydesk/answer.py:1640–1683` | The graph defines separate plan, search, draft and check nodes. |
| `ADR-0064:13` Planning starts a search or account look-up. | `src/deploydesk/answer.py:960–990,1660–1668` | The renewal question takes the search route. Planning can also choose a draft or decline after evidence work. |
| `ADR-0064:14` Search returns chunks, which are pieces of policy documents. | `src/deploydesk/answer.py:1002–1023` `src/deploydesk/retrieve.py:43–72` | The graph test uses a real temporary index and the refund policy citation passes. |
| `ADR-0064:15` Write a draft fills the prompt and passes it to the model client. | `src/deploydesk/answer.py:403–417,1090–1097` `src/deploydesk/request_calls.py:110–116` | The test captures the assembled prompt in the client's one argument. |
| `ADR-0064:15–17` The client sends the request to the provider and the answer model drafts the reply. | `src/deploydesk/llm.py:253–294,441–481` | The adapters send the prompt as a user message and read back text. The tests supply the reply locally. |
| `ADR-0064:18` Check the result is a code check, shortened to “the check”. | `src/deploydesk/answer.py:1130–1178,1444–1448` | The check parses the reply and compares evidence in Python. |
| `ADR-0064:18–20` Failed checks can ask the answer model for up to two repairs by default. | `src/deploydesk/config.py:40,133,173–176` `src/deploydesk/answer.py:1429–1458,1477–1485` `docs/adr/0058-two-repairs-each-told-the-reason.md:1` | The default gives up to three replies including the first. The repair names the reason in the request. |
| `ADR-0064:20–21` DeployDesk declines with a reason when repairs run out. | `src/deploydesk/answer.py:1456–1458,1507–1520,1215–1250` | Repeated invalid output ends with a reason and a decline. |
| `ADR-0064:21–22` A cut-off reply gets one larger reply in place of a repair. | `src/deploydesk/answer.py:1437–1443,1477–1485,1502–1505` `tests/test_answer.py:207–223` | **Doesn't hold (B).** The nearby repair limit applies. A later draft can still have a repair left and get no larger call because an earlier draft already used it. |
| `ADR-0064:24–26` The reply asks for text, citations and a handoff flag, with ADR-0063 linked. | `src/deploydesk/answer.py:214–237` `src/deploydesk/schema.py:109–125` `docs/adr/0063-a-reply-has-no-confidence-score.md:37–48` | `needs_escalation` tells code whether the draft hands off. The schema and prompt agree on the other two fields. |
| `ADR-0064:26–27` Before F8 the built-in request for these fields was in the prompt only. | `da2274f:src/deploydesk/answer.py:214–217,383–417,1077` `da2274f:src/deploydesk/llm.py:226–233,403–413` | The default path supplied no schema. The old adapters could still pass caller-supplied request extras. |
| `ADR-0064:27` A missing field or no JSON object could spend a repair. | `da2274f:src/deploydesk/answer.py:469–473,1424–1461` `da2274f:src/deploydesk/llm.py:37–56` | Missing each field and plain non-JSON text each took one repair. Prose around an extractable JSON object passed on the first call. |
| `ADR-0064:29–30` A request can send JSON field names and types with a prompt for the API to enforce. | `src/deploydesk/answer.py:220–237` `src/deploydesk/llm.py:250–259,447–459` | The built-in schema is a JSON object and is distinct from the user message. [Anthropic JSON outputs](https://platform.claude.com/docs/en/build-with-claude/structured-outputs#how-it-works) |
| `ADR-0064:30` Anthropic accepts `output_config.format`. | `src/deploydesk/llm.py:250–259` `tests/test_llm.py:926–953` | The field is `output_config.format` with `type=json_schema` and a `schema` member. The local SDK accepted and serialized it. [Anthropic request format](https://platform.claude.com/docs/en/build-with-claude/structured-outputs#send-it-in-output_configformat) |
| `ADR-0064:30–31` OpenAI takes the schema in `response_format`. | `src/deploydesk/llm.py:447–459` `tests/test_llm.py:991–1017` | Chat Completions uses `response_format.type=json_schema` and `response_format.json_schema.schema`. [OpenAI Chat Completions](https://developers.openai.com/api/reference/resources/chat/subresources/completions/methods/create#body-response-format) |
| `ADR-0064:31–32` Endpoint support varies and DeployDesk does not detect it. | `src/deploydesk/config.py:454–469` `src/deploydesk/llm.py:447–459` | The flag is manual. For example, DeepSeek documents `text` and `json_object` for Chat Completions. [DeepSeek Chat Completions](https://api-docs.deepseek.com/api/create-chat-completion/) |
| `ADR-0064:34` Three complications. | `ADR-0064:36–42` | The three list items cover provider constraints, extra settings and the summary writer. |
| `ADR-0064:36–37` The schema leaves text emptiness to code because Anthropic does not support `minLength`. | `src/deploydesk/answer.py:218–237` `src/deploydesk/schema.py:122` | `minLength` is unsupported. Today's schema uses an unconstrained string and code enforces length one. Anthropic also documents a subset of patterns. [Anthropic JSON Schema limitations](https://platform.claude.com/docs/en/build-with-claude/structured-outputs#json-schema-limitations) |
| `ADR-0064:37` The schema leaves the conditional citation requirement to code. | `src/deploydesk/answer.py:220–237` `src/deploydesk/schema.py:127–140` | No citation minimum or conditional rule appears in the shared schema. OpenAI also documents unsupported conditional keywords. [OpenAI supported schemas](https://developers.openai.com/api/docs/guides/structured-outputs?api-mode=chat#supported-schemas) |
| `ADR-0064:38–39` Extra request fields can supply `output_config.effort`. | `src/deploydesk/config.py:460–469` `tests/test_llm.py:925–953` | Both an absent value and `{"effort":"low"}` passed in the test. |
| `ADR-0064:39–40` `extra_body` would replace the named argument, silently dropping the schema. | `.venv/lib/python3.12/site-packages/anthropic/_base_client.py:529–536,2547–2555` SDK probe below | The SDK transmitted only effort when both inputs used the same field name. |
| `ADR-0064:41–42` The chunk-summary writer writes one line per chunk, uses answer-model settings and can set its own format. | `src/deploydesk/offline/chunk_summaries.py:142–159,169–186` `tests/offline/test_chunk_summaries.py:1057–1085` | Two chunks produced two rows. The OpenAI client sent two caller-supplied `json_object` formats. |
| `ADR-0064:44` Decision heading. | `ADR-0064:46–47` | The two-provider sending rule starts here. |
| `ADR-0064:49` Changes label. | `ADR-0064:51–59` | Its list covers the schema fields, call types and adapter settings. |
| `ADR-0064:46–47` Each answer-model call supplies the built-in schema under the two provider rules. | `src/deploydesk/answer.py:1097,1480–1485` `src/deploydesk/llm.py:244–260,447–459` | Anthropic includes it. OpenAI includes it when the flag is true. |
| `ADR-0064:51–52` The schema requires the three fields and both citation keys and closes both objects to extra keys. | `src/deploydesk/answer.py:220–237` | Both objects have `additionalProperties=False`. A citation has string `doc_id` and `chunk_id`. |
| `ADR-0064:52–53` A test holds the schema's list to the prompt's list. | `tests/test_answer.py:174–203` | The regex assertion checks the keys in `ANSWER_JSON_SHAPE`. The other assertions check requiredness, types and allowed keys. |
| `ADR-0064:54` All four answer call types carry it to the adapter. | `src/deploydesk/answer.py:1081–1097,1477–1485` `tests/test_answer.py:156–157,207–245,1773–1785` | Draft, revision, repair and larger retry each supplied it in stand-in tests. |
| `ADR-0064:55–56` Anthropic merges output settings and rejects an extra `format` during setup. | `src/deploydesk/llm.py:155–163,244–259,585–592` `tests/test_llm.py:925–970` | Effort and schema were both present. A conflicting caller format raised before SDK construction. |
| `ADR-0064:57–58` Opted-in OpenAI sends a strict schema and refuses an extra `response_format`. | `src/deploydesk/llm.py:355–364,447–459` `tests/test_llm.py:991–1044` | The request had `strict=True`. The conflict was rejected before the SDK was built. |
| `ADR-0064:58` Blank or false leaves only the prompt asking for the shape. | `src/deploydesk/llm.py:355–364,441–459` `tests/test_llm.py:1019–1044` | **Doesn't hold (A).** Blank or false disables automatic schema sending. The caller can still set the same request field through extra settings. |
| `ADR-0064:58–59` Other values stop with an error. | `src/deploydesk/config.py:454–456` `tests/test_config.py:555–586` | `yes` raises. The accepted values are evaluated after trimming whitespace and lowering case. |
| `ADR-0064:61` The prompt wording and version stay the same. | `da2274f:src/deploydesk/answer.py:214–217` `a110cdf:src/deploydesk/answer.py:214–217` `src/deploydesk/prompting.py:16–53` | The instruction and the four prompt files are unchanged. Both archived calls to `prompt_version()` gave `f5650de87f82`. |
| `ADR-0064:61–62` Both providers still get the check and repairs. | `src/deploydesk/answer.py:1130–1158,1434–1485` | The code uses one common implementation after either adapter returns a reply. |
| `ADR-0064:62–63` The judge model, answer-review model and summary writer send no schema. | `src/deploydesk/offline/judge.py:778,812` `src/deploydesk/reviewer.py:112` `src/deploydesk/offline/chunk_summaries.py:179–180` `tests/test_llm.py:974–987` | **Doesn't hold (C).** These callers never supply the answer schema. A non-answer role can still send a schema supplied through its extra settings. |
| `ADR-0064:63` The summary writer ignores the flag. | `src/deploydesk/config.py:454–469` `tests/offline/test_chunk_summaries.py:1057–1085` | The writer's role ignores `true` and invalid `yes` alike. |
| `ADR-0064:65` Edge cases heading. | `ADR-0064:67–76` | Five cases and five test references. |
| `ADR-0064:67–68` The named Anthropic test checks effort and schema in one request. | `tests/test_llm.py:925–953` | Exists. It compares all of `output_config`, verifies it was removed from `extra_body`, and checks a later schema-free call. |
| `ADR-0064:69–70` The named OpenAI test checks opt-in. | `tests/test_llm.py:990–1017` `tests/test_config.py:555–577` | Exists. It tests enabled and disabled adapters with and without a caller schema. A separate config test checks env-to-adapter forwarding. |
| `ADR-0064:71–72` The named config test checks `yes` and the error. | `tests/test_config.py:580–586` | Exists. It asserts `ValueError` whose message names the setting and valid values. |
| `ADR-0064:73–74` The named cut-off test checks the larger call and schema. | `tests/test_answer.py:207–223` | Exists. It verifies the first call's schema, the same prompt and schema on the larger call, its configured cap, and the final text. |
| `ADR-0064:75–76` The named summary test checks its format on opt-in. | `tests/offline/test_chunk_summaries.py:1057–1085` | Exists. With `true` or `yes`, it asserts both written summaries and both SDK requests' `extra_body.response_format`. |
| `ADR-0064:78` No saved field says whether the call carried a schema. | `src/deploydesk/schema.py:435–475,501–531,600–619` `src/deploydesk/obs.py:44–92` `src/deploydesk/request_calls.py:110–132` | The setting controls request assembly. Saved traces, model call totals, answers and scored rows have no schema flag. |

### Before and after diagrams

| Statement | Where it holds | Value on today’s data |
| --- | --- | --- |
| `ADR-0064:80` Before-and-after heading. | `da2274f:src/deploydesk/answer.py:1077` `a110cdf:src/deploydesk/answer.py:1097` | The two paths differ in the arguments sent with the prompt. |
| `ADR-0064:84` Before diagram title. | `da2274f:src/deploydesk/answer.py:214–217,1077` | The old built-in request used the prompt to ask for its fields. |
| `ADR-0064:88` Before, Draft sends the prompt, which alone asks for the three fields in the default path. | `da2274f:src/deploydesk/answer.py:214–217,1077` | No built-in schema in the request. |
| `ADR-0064:88` Before, the answer model may leave out a field or send text that is not JSON. | `da2274f:src/deploydesk/answer.py:469–473,1424–1438` | Both failures were possible. The replay produced each with a stand-in. |
| `ADR-0064:88` Before, code checks the reply. | `da2274f:src/deploydesk/answer.py:1424–1429` | The parser, citation comparison and account-fact check were in the same branch. |
| `ADR-0064:88` Before, a failed check gets a repair while one is left and checks the repair again. | `da2274f:src/deploydesk/answer.py:1409–1461` | The replay's second reply passed. The diagram shows a reply that can take a normal repair. |
| `ADR-0064:88,93,96` Before, every reply that passes becomes the answer, and “Passes” points straight to “Answer”. | `da2274f:src/deploydesk/answer.py:1150–1158,1233–1255,1286–1311` | **Doesn't hold (D).** A checked draft can reach answer review, which can request a revision or a decline. |
| `ADR-0064:89` Before Draft node label. | `da2274f:src/deploydesk/answer.py:214–217,1058–1077` | The prompt text has three top-level fields. |
| `ADR-0064:90` Before answer-model node label. | `da2274f:src/deploydesk/answer.py:1077` | The client returns the model reply. |
| `ADR-0064:91` Before check node label. | `da2274f:src/deploydesk/answer.py:1424–1438` | Code validates the reply. |
| `ADR-0064:92` Before repair node label. | `da2274f:src/deploydesk/answer.py:1436–1461` | The check spends an available repair on bad output. |
| `ADR-0064:94` Before prompt arrow. | `da2274f:src/deploydesk/answer.py:1077` `da2274f:src/deploydesk/llm.py:228–233` | The model gets the assembled prompt. |
| `ADR-0064:95` Before arrow for a possibly incomplete or unreadable reply. | `da2274f:src/deploydesk/answer.py:1101–1107,1424–1438` | The stand-in returned both kinds and the check started a repair. The diagram collapses the adapter and Draft's return path. |
| `ADR-0064:97` Before failed check arrow to Repair. | `da2274f:src/deploydesk/answer.py:1429–1438,1457–1461` | An ordinary failure with room for a retry builds the repair prompt. |
| `ADR-0064:98` Before repaired reply arrow back to Check. | `da2274f:src/deploydesk/answer.py:1414–1441,1459–1461` | The next loop iteration checks the new reply. |
| `ADR-0064:107` After diagram title. | `src/deploydesk/answer.py:1097` | The added schema changes the request depicted before. |
| `ADR-0064:111` After, Draft sends the prompt and schema, both listing the three fields. | `src/deploydesk/answer.py:214–237,413,1097` | The prompt text and schema have matching keys. The provider rule appears immediately below the diagrams. |
| `ADR-0064:111` The constrained reply is JSON with three fields except for refusals or cut-offs. | `src/deploydesk/answer.py:220–237` | This is the provider's guarantee for the depicted schema. The local stand-in verifies only the request and a supplied conforming reply. [Anthropic invalid outputs](https://platform.claude.com/docs/en/build-with-claude/structured-outputs#invalid-outputs) |
| `ADR-0064:111` The check still tests the reply. | `src/deploydesk/answer.py:1124–1158,1434–1448` | It validates returned text and handles cut-offs in their own branch. |
| `ADR-0064:111` Failed checks can repair and check again. | `src/deploydesk/answer.py:1429–1485` | The ordinary repair loop remains and sends the schema each time. |
| `ADR-0064:111,116,119` After, every reply that passes becomes the answer, and “Passes” points straight to “Answer”. | `src/deploydesk/answer.py:1170–1178,1253–1278,1306–1332` | **Doesn't hold (D).** With answer review on, a passing draft can still be revised or declined. |
| `ADR-0064:112` After Draft node label. | `src/deploydesk/answer.py:214–237,1097` | Both the prompt and the schema name three fields. |
| `ADR-0064:113` After answer-model node label. | `src/deploydesk/answer.py:1097` | The call still goes to the answer model, with the schema. |
| `ADR-0064:114` After check node label. | `src/deploydesk/answer.py:1444–1458` | The same code checks the returned reply. |
| `ADR-0064:115` After repair node label. | `src/deploydesk/answer.py:1456–1458,1477–1485` | An ordinary repair uses a remaining try and keeps the schema. |
| `ADR-0064:117` After prompt-and-schema arrow. | `src/deploydesk/answer.py:1097` `src/deploydesk/llm.py:250–259,447–459` | The depicted call carries both values. |
| `ADR-0064:118` After constrained reply arrow and the two exceptions. | `src/deploydesk/answer.py:220–237,1102–1127` | The listed fields are required for a completed constrained reply. [Anthropic invalid outputs](https://platform.claude.com/docs/en/build-with-claude/structured-outputs#invalid-outputs) |
| `ADR-0064:120` After failed check arrow to Repair. | `src/deploydesk/answer.py:1449–1458,1477–1485` | An ordinary failed reply can consume a repair. |
| `ADR-0064:121` After repaired reply arrow back to Check. | `src/deploydesk/answer.py:1434–1448,1477–1485` | The repair response becomes the next input to the check. |
| `ADR-0064:128` The request carries the schema so the reply has three fields. | `src/deploydesk/answer.py:220–237` `ADR-0064:111,118` | The nearby diagram gives the refusal and cut-off exceptions. |
| `ADR-0064:128–129` The second diagram applies to OpenAI-format providers on opt-in. | `src/deploydesk/config.py:454–469` `src/deploydesk/llm.py:447–459` | The described built-in behavior applies to an endpoint that accepts the schema and is configured to receive it. |

### Worked example

| Statement | Where it holds | Value on today’s data |
| --- | --- | --- |
| `ADR-0064:131` Worked example heading. | `tests/test_answer.py:141–171` | The renewal question follows the product graph. |
| `ADR-0064:133` Heading describes a draft constrained to its fields. | `src/deploydesk/answer.py:220–237,1097` `src/deploydesk/llm.py:250–259` | The normal draft path carries the required three fields to the API. |
| `ADR-0064:135` The example follows an ordinary first draft with the default provider. | `src/deploydesk/config.py:51,429–469` `src/deploydesk/answer.py:1081–1097` | Anthropic is the default. The example starts before any review or repair. |
| `ADR-0064:139` Accessible description gives the synthetic 40-day renewal question. | `tests/test_answer.py:150–159` | The question matches exactly. |
| `ADR-0064:139` Accessible description says planning starts a search and chunks come back. | `src/deploydesk/answer.py:979–990,1002–1023,1660–1668` `tests/test_answer.py:141–171` | The graph uses the temporary policy index. The checked citation is evidence that the refund chunk was returned. |
| `ADR-0064:139` Accessible description says Draft hands the prompt and schema to the client and the client sends both to Anthropic. | `tests/test_answer.py:156–168` `tests/test_llm.py:926–953` `src/deploydesk/llm.py:250–259` | The graph test sees one prompt and schema. The separate adapter test observes schema placement for a different prompt. |
| `ADR-0064:139` Accessible description says the model returns only the three fields as JSON. | `tests/test_answer.py:145–148,2310–2323` `src/deploydesk/answer.py:220–237` | The test supplies the JSON itself. Provider documentation gives the guarantee for completed constrained responses. [Anthropic JSON outputs](https://platform.claude.com/docs/en/build-with-claude/structured-outputs#how-it-works) |
| `ADR-0064:139` Accessible description says the reply passes and the support agent gets the answer. | `tests/test_answer.py:150–171` `src/deploydesk/answer.py:1270–1273` `src/deploydesk/app.py:276–296` | One answer-model call, an answer with a refund policy citation, and no repair. The graph test returns the answer to its Python caller. |
| `ADR-0064:140` Support agent actor. | `src/deploydesk/app.py:231–238` `dev/demo-design/inventory.md:130–135` | The human-facing role submits a question to DeployDesk. |
| `ADR-0064:141` Plan participant. | `src/deploydesk/answer.py:960–990` | The action selected after the first plan is search. |
| `ADR-0064:142` Search participant. | `src/deploydesk/answer.py:1002–1023` | It returns the retrieved chunks to the graph state. |
| `ADR-0064:143` Draft participant. | `src/deploydesk/answer.py:1078–1097` | Draft builds and sends the request. |
| `ADR-0064:144` Model client participant. | `src/deploydesk/llm.py:79–118,220–260` | The protocol separates the graph from the Anthropic adapter. |
| `ADR-0064:145` Answer model participant. | `src/deploydesk/llm.py:253–260` `src/deploydesk/config.py:388–398` | The configured answer model is the recipient of the API request. |
| `ADR-0064:146` Check participant. | `src/deploydesk/answer.py:1130–1178` | The check receives the draft through graph state. |
| `ADR-0064:147` Agent sends the 40-day renewal question to Plan. | `tests/test_answer.py:150–159` `src/deploydesk/answer.py:1640–1668` | The question reaches Plan. The drawing starts at the plan and omits the preceding request gate. |
| `ADR-0064:148` Plan calls Search because none has run yet. | `src/deploydesk/answer.py:979–983,1660–1668` | A first visit with no search chooses `retrieve`. |
| `ADR-0064:149` Search returns chunks to Plan. | `src/deploydesk/answer.py:1009–1023,1069–1075,1660–1668` | Search saves them, then Observe returns control to Plan. |
| `ADR-0064:150` Plan starts Draft after the search. | `src/deploydesk/answer.py:979–990,1660–1668` | One nonempty search enables drafting. |
| `ADR-0064:151` Draft sends the prompt and schema to the client. | `src/deploydesk/answer.py:1090–1097` `tests/test_answer.py:156–168` | The test sees one prompt and the exact `ANSWER_REPLY_SCHEMA` argument. |
| `ADR-0064:152` The client sends the prompt and schema in `output_config` to the answer model's API. | `src/deploydesk/llm.py:250–259` `tests/test_llm.py:938–953` | The adapter calls `messages.create` with both the user message and the named config. The test asserts the schema arguments, using “With schema” as the prompt. |
| `ADR-0064:153` The answer model sends the JSON reply directly to Check. | `src/deploydesk/llm.py:253–294` `src/deploydesk/answer.py:1097–1127,1130–1158` | **Doesn't hold (E).** The adapter returns the reply to Draft, which passes it to Check in graph state. The stand-in returns exactly three fields. |
| `ADR-0064:154` Check sends the cited answer directly to the support agent. | `src/deploydesk/answer.py:1170–1178,1253–1273,1670–1683` `src/deploydesk/app.py:276–296` | **Doesn't hold (E).** Check returns a checked draft. With answer review off, the review step completes the answer and the HTTP handler sends it. |
| `ADR-0064:157` Step 1, the exact 40-day question. | `tests/test_answer.py:150–159` | The test passes it to `answer_with_trace` and asserts it in the graph input. |
| `ADR-0064:157–158` Step 1, default Anthropic and answer review off. | `src/deploydesk/config.py:51,626–640,821–822` `tests/test_answer.py:141–157` | Those are the product defaults. The graph test provides a mock client, so it does not select the Anthropic adapter. |
| `ADR-0064:159–160` Step 2, the search returns the refund chunk. | `src/deploydesk/answer.py:979–990,1002–1023,496–501` `tests/test_answer.py:143–148,156–171` | The chunk id is in the fixture. The assertion checks the document id. The citation check plus the single successful call implies the full pair matched retrieval. |
| `ADR-0064:161–162` Step 3, Draft fills the three-field prompt and sends it with the schema to the model client. | `src/deploydesk/answer.py:214–217,403–417,1090–1097` `tests/test_answer.py:156–168,174–203` | The graph test checks the schema keyword and prompt markers. The schema consistency test checks the field names in the prompt instruction. |
| `ADR-0064:163–164` Step 4, the client sends the schema in `output_config.format`. | `src/deploydesk/llm.py:244–260` `tests/test_llm.py:938–953` | The adapter test checks the request in the SDK call, with and without extra effort. The in-process SDK probe also read the serialized field. |
| `ADR-0064:165–166` Step 5, the three JSON fields, refund chunk citation and handoff false. | `src/deploydesk/answer.py:220–237` `tests/test_answer.py:145–148,169–171,2310–2323` | The stand-in produces that exact payload. The schema constrains its shape. The citation choice and flag value are example data, parsed and checked by the graph. |
| `ADR-0064:167` Step 6, the check passes and no repair follows. | `tests/test_answer.py:150–171` `src/deploydesk/answer.py:1444–1472` | One model call, validated reply, no handoff. |
| `ADR-0064:167–168` Step 6, the support agent receives the answer with the cited document. | `tests/test_answer.py:169–171` `src/deploydesk/app.py:276–296` | The test asserts returned text and `refunds-policy.md`. HTTP returns that answer through its normal path. |
| `ADR-0064:170–171` The named graph test checks steps 1 to 3 and 6. | `tests/test_answer.py:108–171` | **Doesn't hold (F).** It uses a supplied client and does not check default provider selection or all the assembled prompt fields. It does check the renewal question, compiled graph, one prompt with the schema and the cited result. |
| `ADR-0064:171` The named graph test makes one call carrying the schema. | `tests/test_answer.py:156–157` | Exists. Both call count and kwargs are asserted exactly. |
| `ADR-0064:172–173` The named Anthropic test checks the request in step 4. | `tests/test_llm.py:925–953` | Exists. It checks adapter arguments for a synthetic prompt and asserts the exact provider field. |
| `ADR-0064:173` The free test cannot establish that the real API holds the reply to the schema. | `tests/test_answer.py:144–148` `tests/test_llm.py:931–938` | Both test replies were assigned locally. The SDK probe substitutes the HTTP response too. |

### Alternatives, consequences and figures

| Statement | Where it holds | Value on today’s data |
| --- | --- | --- |
| `ADR-0064:175` Alternatives heading. | `ADR-0064:177–188` | The section lists five alternatives. |
| `ADR-0064:177–178` Prompt and check alone can spend a repair on a missing field or decline after the limit. | `da2274f:src/deploydesk/answer.py:1424–1461,1487–1500` | Missing each required field used one repair in the replay. Exhausting repairs declines. |
| `ADR-0064:179–181` A strict tool call was considered. Sonnet 5.5 refuses forced tool choice and may omit the tool with auto choice. | `docs/adr/0044-answer-with-sonnet-5-5.md:1,21–35` `src/deploydesk/llm.py:253–259` | The provider documents HTTP 400 for forced `tool` or `any` and says the model can answer without a tool under `auto`. [Claude Sonnet 5.5 migration guide](https://platform.claude.com/docs/en/models/sonnet-5-5/migration-guide#forced-tool-use-is-not-supported) |
| `ADR-0064:182` Another option is to build the schema from the response model `Answer`. | `src/deploydesk/schema.py:105–140` `src/deploydesk/answer.py:220–237` | The implemented path instead describes the three model fields in code. |
| `ADR-0064:182–183` `Answer` has `proposal_id`, which only code can keep in the answer. | `src/deploydesk/schema.py:122–125` `src/deploydesk/answer.py:489–493,908–957` | The default id is `None`. The parser discards a model-supplied id. The ticket gate can assign a real one. |
| `ADR-0064:183` `Answer` has minimum text length and Anthropic rejects `minLength`. | `src/deploydesk/schema.py:122` `src/deploydesk/answer.py:223` | Pydantic requires one character. The request uses an unconstrained string. [Anthropic JSON Schema limitations](https://platform.claude.com/docs/en/build-with-claude/structured-outputs#json-schema-limitations) |
| `ADR-0064:184–185` Sending a schema to every OpenAI-format endpoint would fail on an endpoint that does not accept it. | `src/deploydesk/llm.py:447–460` | The sentence's condition is an endpoint that refuses this format. OpenAI documents an error on unsupported strict schemas. [OpenAI supported schemas](https://developers.openai.com/api/docs/guides/structured-outputs?api-mode=chat#supported-schemas) |
| `ADR-0064:185` Trying and falling back would hide wrong configuration behind a paid call. | `src/deploydesk/llm.py:447–481` | **Doesn't hold (G).** A provider may reject the first request before generating a reply. Neither a charge on rejection nor hiding the error follows from trying a fallback. |
| `ADR-0064:186–187` If the prompt version hashed the changed schema, versions across the change could differ. | `src/deploydesk/prompting.py:43–53` `da2274f:src/deploydesk/answer.py:214–217` `a110cdf:src/deploydesk/answer.py:220–237` | The current hash omits it. Including the distinction between no schema and this schema would give the version a new input. |
| `ADR-0064:187–188` No saved answer the prompt loop reads has this version, so none needs the change for reuse today. | `prompt_loop/retest.py:206–226` `evals/results/2026-12-11T101556.243305Z.jsonl:1–106` | No matching loop `SavedAnswer` or reusable live run. The 15 matching files hold scored local results from stand-ins or the offline fallback. |
| `ADR-0064:188` The next milestone takes up the version change. | `dev/milestones/milestone-12-ring10-recorded-mode.md:1979–1983` | **Doesn't hold (H).** The tracked instruction is before the next prompt-loop pass. It does not assign a milestone number. |
| `ADR-0064:190` Consequences heading. | `ADR-0064:192–207` | The section records provider behavior, measurement, compatibility and when to revisit. |
| `ADR-0064:192` A constrained Anthropic reply holds the three fields. | `src/deploydesk/answer.py:220–237` `ADR-0064:192–194` | The next sentence supplies the refusal and cut-off exceptions. [Anthropic invalid outputs](https://platform.claude.com/docs/en/build-with-claude/structured-outputs#invalid-outputs) |
| `ADR-0064:192–194` A completed schema-constrained reply does not need a repair for a missing field or broken JSON. | `src/deploydesk/answer.py:220–237,1434–1458` | The request requires all three fields. A cut-off has its own branch and can spend the same allowance on a larger reply. [Anthropic structured outputs](https://platform.claude.com/docs/en/build-with-claude/structured-outputs) |
| `ADR-0064:193–194` No paid F8 run measured repair frequency or score movement. | `dev/milestones/milestone-12-ring10-recorded-mode.md:1569–1571,1604–1614` `evals/results/2026-12-11T101556.243305Z.jsonl:1–106` | F8 has no paid step. Today's matching local files use `product_mock` or `baseline_extract`. |
| `ADR-0064:194` F11 will measure both those historical format failures and the score change. | `dev/milestones/milestone-12-ring10-recorded-mode.md:1604–1614` `src/deploydesk/offline/eval.py:1404–1452` | **Doesn't hold (I).** F11 specifies new scores and a comparison with the old reference. It does not schedule a before-F8 repair-frequency measurement or isolate F8 from the other fixes. |
| `ADR-0064:195` The check runs on replies for text, citations and account facts. | `src/deploydesk/answer.py:1434–1458` | **Doesn't hold (J).** Cut-offs use a separate branch. The text must parse before citation or account checks can run. Comparing account facts needs records from successful look-ups. |
| `ADR-0064:196–197` The first use of a new Anthropic schema adds time and the compiled grammar stays available for 24 hours. | `src/deploydesk/llm.py:250–259` | Provider documentation specifies compilation latency and 24 hours from last use. No local timing was taken. [Anthropic grammar compilation and caching](https://platform.claude.com/docs/en/build-with-claude/structured-outputs#grammar-compilation-and-caching) |
| `ADR-0064:197–198` No F8 run measured that time against `LLM_TIMEOUT_SECONDS`. | `src/deploydesk/config.py:94–105` `dev/milestones/milestone-12-ring10-recorded-mode.md:1569–1571` | The test exercises retries and request assembly with a stand-in. It cannot measure provider compilation. |
| `ADR-0064:199` Prompt version stays `f5650de87f82`, as in ADR-0063. | `src/deploydesk/prompting.py:16–53` `docs/adr/0063-a-reply-has-no-confidence-score.md:43–48` | Both revisions returned the same version. |
| `ADR-0064:199–200` The prompt loop cannot distinguish these two behaviors by the prompt version. | `prompt_loop/group.py:264–278` `prompt_loop/retest.py:213–223` `src/deploydesk/prompting.py:43–53` | The compared version is the same. No flag records the schema switch. |
| `ADR-0064:201` No saved OpenAI-format field records whether the run sent the schema. | `src/deploydesk/schema.py:435–475,501–531,600–619` `src/deploydesk/obs.py:44–92` | No schema or opt-in field is present. |
| `ADR-0064:201–202` Comparing OpenAI-format runs for built-in schema use needs the runner's settings. | `src/deploydesk/config.py:454–469` `src/deploydesk/llm.py:441–459` | Saved rows alone cannot settle it. To compare caller-supplied formats too, check `LLM_EXTRA_PARAMS` as well as `LLM_JSON_SCHEMA`. |
| `ADR-0064:203` An outside model client must accept `reply_schema`. | `src/deploydesk/llm.py:100–109` `src/deploydesk/request_calls.py:110–116` | An outside client used for answer generation must accept it. A text-only client can still run answer review, which supplies neither option. |
| `ADR-0064:204` Anthropic answer calls have no opt-out setting. | `src/deploydesk/answer.py:1097,1480–1485` `src/deploydesk/llm.py:244–259,544–554` | Blank and `false` do not remove the Anthropic schema. |
| `ADR-0064:204–205` A service accepting Anthropic's format without supporting `output_config` fails every answer-model call. | `src/deploydesk/llm.py:244–259,544–554` | **Doesn't hold (K).** Every answer-model call sends the field. Failure depends on whether the service rejects that field. A service can also ignore it. |
| `ADR-0064:206–207` Revisit the choice if a provider in use lacks support or measured scores fall. | `ADR-0064:46–47` `dev/milestones/milestone-12-ring10-recorded-mode.md:1604–1614` | The ADR gives a decision rule. The future score comparison is in F11. |
| `dev/review_tools/figures.tsv:97` “40 days” in the sequence description is synthetic. | `ADR-0064:139` `tests/test_answer.py:150–159` | Exact match. The test uses that period in its question. |
| `dev/review_tools/figures.tsv:98` “40 days” on the question arrow is synthetic. | `ADR-0064:147` `tests/test_answer.py:150–159` | Exact match on the same question. |
| `dev/review_tools/figures.tsv:99` “40 days” in the numbered steps is synthetic. | `ADR-0064:157` `tests/test_answer.py:150–159` | Exact match on the first step. |
| `dev/review_tools/figures.tsv:100` “24 hours” is a provider cache figure and was not measured locally. | `ADR-0064:197` | Exact match. The clock runs from last use. [Anthropic grammar compilation and caching](https://platform.claude.com/docs/en/build-with-claude/structured-outputs#grammar-compilation-and-caching) |

## Demo pages and script

The removed draft paragraph and repairs link are covered where the new illustration replaces or moves them. No HTML comment changed on either page. The scoped diff has no changed file under `dev/demo-site/checks/`.

| Statement | Where it holds | Value on today’s data |
| --- | --- | --- |
| `site/steps/draft/index.html:477` “C · Illustration” label. | `site/steps/draft/index.html:438–439,475–479,513–518` | Chromium shows the new picture under part C, separately from the recorded draft. |
| `site/steps/draft/index.html:478` “How the request asks for the three fields” heading. | `src/deploydesk/answer.py:214–237,1097` | The section shows both ways the request asks for the fields. |
| `site/steps/draft/index.html:479` The prompt asks for three fields. | `src/deploydesk/answer.py:214–217,403–417` | The three reply cards above it name text, citations and handoff. |
| `site/steps/draft/index.html:479` The field list can also go with the request. | `src/deploydesk/llm.py:244–259,447–459` | Anthropic includes it. OpenAI-format providers use the opt-in below. |
| `site/steps/draft/index.html:479` The provider runs the model and holds the reply to the list. | `src/deploydesk/llm.py:253–259,452–459` `site/steps/draft/index.html:503–506` | For a completed constrained reply. The list governs shape and the following text explains that shape alone does not make the reply usable. [Anthropic structured outputs](https://platform.claude.com/docs/en/build-with-claude/structured-outputs) |
| `site/steps/draft/index.html:483` Illustration label describes a request joined to a list of three fields. | `site/steps/draft/index.html:484–487` | The SVG connects the request to a second box with three rows. |
| `site/steps/draft/index.html:489` Anthropic is the default provider. | `src/deploydesk/config.py:51,821–822` | The default value is `anthropic`. |
| `site/steps/draft/index.html:490` The field list goes on every current Anthropic answer-model request. | `src/deploydesk/answer.py:1097,1480–1485` `src/deploydesk/llm.py:244–259` | All answer-model call types supply it. The recorded drafts were made before that rule. |
| `site/steps/draft/index.html:493` Illustration label describes the dashed outline and question mark. | `site/steps/draft/index.html:494–496` `site/css/deep-dive.css:321–325` | The browser rendered the request, outline and visible question mark. |
| `site/steps/draft/index.html:496` Question mark indicates that the field list is optional in OpenAI's format. | `site/steps/draft/index.html:498–499` `src/deploydesk/llm.py:447–459` | The list depends on the opt-in. |
| `site/steps/draft/index.html:498` Heading describes a provider that accepts OpenAI-format requests. | `src/deploydesk/llm.py:314–329,441–459` | The adapter uses OpenAI Chat Completions request fields. |
| `site/steps/draft/index.html:499` A setting tells DeployDesk to send the built-in list to an OpenAI-format provider. | `src/deploydesk/config.py:454–469` `src/deploydesk/llm.py:447–459` | The documented setting is `LLM_JSON_SCHEMA=true`. It is set by the operator. |
| `site/steps/draft/index.html:499` Otherwise only the prompt asks for the fields. | `src/deploydesk/llm.py:355–364,441–459` `tests/test_llm.py:1020–1041` | **Doesn't hold (A).** The built-in list is absent. A caller-supplied format can still carry a schema. |
| `site/steps/draft/index.html:503` A reply can still be unusable. | `src/deploydesk/answer.py:1434–1458` `src/deploydesk/schema.py:122–140` | A shape-valid reply with empty text or no required citation still fails. |
| `site/steps/draft/index.html:505` Without the list a reply can omit a field or use another format. | `da2274f:src/deploydesk/answer.py:469–473,1424–1461` `src/deploydesk/llm.py:441–459` | The stand-in replay repaired each missing field and plain non-JSON text. |
| `site/steps/draft/index.html:506` This list leaves empty text and the conditional citation requirement to code. | `src/deploydesk/answer.py:220–237` `src/deploydesk/schema.py:122–140` | The supplied schema has a plain string, plain array and boolean. A non-handoff with no citations and a reply with empty text both took one repair. |
| `site/steps/draft/index.html:508` The check catches the cases just listed. | `src/deploydesk/llm.py:37–56` `src/deploydesk/answer.py:489–501,1444–1458` `src/deploydesk/schema.py:122–140` | **Doesn't hold (L).** Code checks required fields, text and citations. It can extract an intact object from surrounding prose or a code fence, so some replies in another format pass. |
| `site/steps/draft/index.html:508` A draft with a repair left can ask the model to fix the reply. | `src/deploydesk/answer.py:1449–1458,1477–1489` | After a normal check failure and with time left, the repair includes the previous response and the reason. |
| `site/steps/draft/index.html:508` The default allows two repairs for the draft. | `src/deploydesk/config.py:40,133,173–176` `site/steps/draft/index.html:508` | Chromium shows `2`. Two repairs are the default allowance. |
| `site/steps/draft/index.html:508` An unreadable reply with no repair left leads to a decline. | `src/deploydesk/answer.py:1456–1458,1507–1520,1215–1250` | Code records the last failed check and ends with a decline. |
| `site/steps/draft/index.html:509` “Limits and cost” links to the repairs setting. | `site/cost/index.html:87–129` | `/cost/#limits` is the limits section. The gate checked its settings and incoming links. |
| `site/steps/check/index.html:141` The reply must provide three required fields that the check can read. | `src/deploydesk/schema.py:93–102,122–140` `src/deploydesk/answer.py:489–493` | Each omitted field took a repair. String `"false"` was read as boolean false, so “can read” fits the parser. |
| `site/steps/check/index.html:141` The text needs at least one character. | `src/deploydesk/schema.py:122` | `min_length=1`. Empty text took one repair. |
| `site/js/reply.js:92` `showDraft` draws the draft into the page slot from its `draft` template. | `site/js/reply.js:102–110` `site/steps/draft/index.html:558–582` `site/steps/check/index.html:351–376` | It copies the template, fills its citation count, then replaces the slot's children. Both pages drew their two examples. |
| `site/js/reply.js:92–93` The recording's draft contains `text`, `citations` and `needs_handoff`. | `site/data/recordings/tool_chained_current_plan_features.json:621–634` `site/data/recordings/oos_slack.json:523–527` | The first recorded draft has two citations and false. The second has none and true. The text is present in both. |
| `site/js/reply.js:93,102–103` The removed comment no longer promises a `values` parameter. | `site/js/reply.js:102–105` `site/js/draft.js:98` `site/js/check.js:59` | The function takes three arguments. It fills the citation count itself. |

## Statements from `a110cdf`

| Statement | Where it holds | Value on today’s data |
| --- | --- | --- |
| `.env.example:20` Leave the flag blank for Anthropic, which always gets the built-in answer schema. | `src/deploydesk/config.py:454–469` `src/deploydesk/llm.py:244–259` | The copied file starts blank. Anthropic chooses by caller schema, independent of the flag. |
| `.env.example:21–22` Enable it for OpenAI only if the endpoint takes `response_format` of type `json_schema`. | `src/deploydesk/llm.py:447–459` `tests/test_llm.py:991–1017` | The request uses that exact type and strict format when enabled. |
| `.env.example:22` Blank or false leaves only the prompt asking for the fields. | `src/deploydesk/llm.py:355–364,441–459` `tests/test_llm.py:1020–1041` | **Doesn't hold (A).** The built-in schema is off. OpenAI still forwards a caller-supplied format. |
| `.env.example:23` Setting name and blank default. | `src/deploydesk/config.py:454–469` | `LLM_JSON_SCHEMA=` is accepted as `False`. |
| `src/deploydesk/answer.py:213` The draft and revision prompts must ask for the same fields as `ANSWER_REPLY_SCHEMA`. | `src/deploydesk/answer.py:214–237,403–435` `tests/test_answer.py:174–203` | Both use the same instruction. The schema consistency test checks all the fields and nested keys. |
| `src/deploydesk/answer.py:218` The schema should stay in step with `ANSWER_JSON_SHAPE`. | `src/deploydesk/answer.py:214–237` `tests/test_answer.py:174–203` | Prompt and schema agree on all five field names, counting the two citation keys. |
| `src/deploydesk/answer.py:218–219` Anthropic does not enforce `minLength`. | `src/deploydesk/answer.py:223` `tests/test_answer.py:193–203` | The emitted schema omits it. [Anthropic JSON Schema limitations](https://platform.claude.com/docs/en/build-with-claude/structured-outputs#json-schema-limitations) |
| `src/deploydesk/answer.py:219` The reply check still checks empty text. | `src/deploydesk/answer.py:489–493` `src/deploydesk/schema.py:122` | Empty text triggered a repair in both revisions. |
| `src/deploydesk/config.py:196–197` Extra JSON excludes fields that would replace adapter-owned fields. | `src/deploydesk/llm.py:155–163,355–364,595–620` | Conflicting keys are rejected. The adapter can merge Anthropic effort as a non-conflicting extra. |
| `src/deploydesk/config.py:198–199` The client role includes chunk summaries and names the other four jobs. | `src/deploydesk/config.py:213,429–469,550–656` `src/deploydesk/offline/chunk_summaries.py:147` | The role lists answerer, judge, reviewer, proposer and summary. The writer uses `summary`. |
| `src/deploydesk/config.py:200` `send_reply_schema` says whether the endpoint accepts a schema. | `src/deploydesk/config.py:454–469` `src/deploydesk/llm.py:447–459` | **Doesn't hold (M).** It records the operator's opt-in. It does not report a discovered endpoint capability. |
| `src/deploydesk/config.py:437` The summary role shares answer-model credentials and ignores the flag. | `src/deploydesk/config.py:452–469` `tests/offline/test_chunk_summaries.py:1057–1085` | Both roles use the same key resolver. Only the answerer reads the flag. |
| `src/deploydesk/config.py:439–441` Unset optional provider values get their defaults. | `src/deploydesk/config.py:452–469` `tests/test_config.py:530–552` | Unset provider defaults to Anthropic. URL and cap-field name stay `None`, extras stay empty, and schema opt-in defaults false. |
| `src/deploydesk/config.py:443–445` Invalid model, key, reply limit, extra JSON or schema setting can raise `ValueError`. | `src/deploydesk/config.py:388–398,401–425,452–469` `tests/test_config.py:580–586` | The answer-role config rejects invalid values. The summary role ignores the schema setting, as described immediately above. |
| `src/deploydesk/config.py:456` `LLM_JSON_SCHEMA must be true or false`. | `src/deploydesk/config.py:454–456` `tests/test_config.py:555–586` | `yes` produces that message. An empty value is also accepted as the default. |
| `src/deploydesk/llm.py:29` SDK extra settings take precedence over named arguments. | `.venv/lib/python3.12/site-packages/anthropic/_base_client.py:529–536,2547–2555` | The in-process SDK request lost the named schema on collision. |
| `src/deploydesk/llm.py:29–30` Anthropic merges its config so caller effort and adapter format travel together. | `src/deploydesk/llm.py:247–259` `tests/test_llm.py:925–953` | Both keys survived in the mocked SDK request and the serialized body. |
| `src/deploydesk/llm.py:32` OpenAI-format endpoints name their reply cap. | `src/deploydesk/llm.py:335–364,441–445,571–582` | The adapter uses its configured key. The schema test passes `max_tokens=700` through the extra body. |
| `src/deploydesk/llm.py:32–33` The adapter reserves `response_format` on opt-in and otherwise can pass an extra value for it. | `src/deploydesk/llm.py:355–364,441–459` `tests/test_llm.py:1020–1041` | Extra `json_object` passes with the flag off and raises with it on. |
| `src/deploydesk/llm.py:109` Protocol argument describes a schema to request from a compatible provider, or `None`. | `src/deploydesk/llm.py:100–109,244–259,447–459` | Both adapters accept the optional mapping. OpenAI also checks its opt-in. |
| `src/deploydesk/llm.py:132` `reserve_reply_format` protects the answer model's format. | `src/deploydesk/llm.py:155–163,545–554,585–592` | Answer role rejects a caller-supplied `format`. Other roles can pass it on a call without the answer schema. |
| `src/deploydesk/llm.py:136–137` Anthropic setup raises `ValueError` for a collision or invalid reserved config. | `src/deploydesk/llm.py:155–163,585–620` `tests/test_llm.py:955–970` | Wrong config type and reserved format both raised before SDK construction. |
| `src/deploydesk/llm.py:229` Anthropic sends a supplied schema. | `src/deploydesk/llm.py:244–259` `tests/test_llm.py:925–953` | The adapter sends one named format for the supplied mapping. A later call with `None` sends none of its own. |
| `src/deploydesk/llm.py:239` Generation can raise `ValueError` if an extra config cannot merge with the schema. | `src/deploydesk/llm.py:247–248,585–592` | A config passed via a non-reserved role is checked again when a schema is supplied. The same two invalid inputs raise. |
| `src/deploydesk/llm.py:247` Keeping `output_config` in `extra_body` would replace the whole named config. | `.venv/lib/python3.12/site-packages/anthropic/_base_client.py:529–536,2547–2555` | The transport probe captured loss of the nested `format`, even though the extra object set a different subfield. |
| `src/deploydesk/llm.py:325` `send_reply_schema` makes the OpenAI adapter send a supplied schema. | `src/deploydesk/llm.py:447–459` `tests/test_llm.py:991–1017` | Only the enabled call that received a mapping included a named `response_format`. |
| `src/deploydesk/llm.py:329` OpenAI setup raises when the reply cap or extra parameters would replace adapter fields. | `src/deploydesk/llm.py:348–364,595–620` `tests/test_llm.py:1020–1049` | Both new conflicts raise before the SDK is built. |
| `src/deploydesk/llm.py:358` `OpenAI output token parameter must not replace response_format`. | `tests/test_llm.py:1044–1049` | The test uses `response_format` as the configured cap key with schema sending on and checks the message. |
| `src/deploydesk/llm.py:430` The OpenAI call sends a supplied schema when the endpoint has opted in. | `src/deploydesk/llm.py:447–459` `tests/test_llm.py:991–1017` | Without opt-in, the plain and schema-supplied calls omit the built-in request field. |
| `src/deploydesk/llm.py:545` The registry builds an Anthropic adapter and reserves the format for the answer role. | `src/deploydesk/llm.py:545–554` `tests/test_llm.py:974–987` | The four other roles kept their caller-configured formats when the call supplied no answer schema. |
| `src/deploydesk/llm.py:558` The registry passes through the endpoint's OpenAI schema setting. | `src/deploydesk/llm.py:557–567` `tests/test_config.py:555–577` | The builder received false, false, false and true for the four env cases. |
| `src/deploydesk/llm.py:586` The helper reads extra Anthropic output settings that can share a request with the schema. | `src/deploydesk/llm.py:244–259,585–592` | An allowed dict is returned for merging. A non-object or a caller format raises. |
| `src/deploydesk/llm.py:589` `Anthropic extra parameter output_config must be a JSON object`. | `src/deploydesk/llm.py:585–592` `tests/test_llm.py:955–970` | The string `low` produces the named field and the expected object type. |
| `src/deploydesk/llm.py:591` `Anthropic extra parameters must not replace adapter fields: output_config.format`. | `src/deploydesk/llm.py:585–592` `tests/test_llm.py:955–970` | An extra config with `format` produces that error before SDK setup. |
| `src/deploydesk/llm.py:612` Extra JSON raises `ValueError` when it replaces an adapter field. | `src/deploydesk/llm.py:595–620` `tests/test_llm.py:1020–1041` | The common validator reports the conflicting field name. |
| `src/deploydesk/offline/eval.py:672` The stand-in takes the keyword but returns the same fields. | `src/deploydesk/offline/eval.py:663–695` | The return path never reads `reply_schema`. It still builds JSON from the labels. |
| `src/deploydesk/request_calls.py:28` The dict type names adapter arguments that were supplied. | `src/deploydesk/request_calls.py:27–31,110–116` | Both keys are optional. A call forwards only the non-`None` options. |
| `src/deploydesk/request_calls.py:82` `reply_schema` is optional for the request call. | `src/deploydesk/request_calls.py:71–82,110–116` | Omitting it means there is no corresponding client keyword. |
| `src/deploydesk/request_calls.py:110` A text-only answer-review client still works when neither option is needed. | `src/deploydesk/request_calls.py:110–116` `src/deploydesk/reviewer.py:112` `tests/test_request_calls.py:35–47` | The review call sends only the prompt. The draft forwards the schema argument. |
| `tests/offline/test_chunk_summaries.py:1061` Ignore the answer-only setting and keep the writer's extra response format. | `tests/offline/test_chunk_summaries.py:1057–1085` | Both `true` and `yes` write two summaries. Each request keeps `json_object` in the extra body. |
| `tests/offline/test_judge.py:212` The mock records the prompt and returns the queued reply after checking for answer-only fields. | `tests/offline/test_judge.py:211–220` | It asserts that `reply_schema` is absent, records the prompt and returns the next reply. |
| `tests/test_answer.py:112` Run the graph through one successful draft call with the schema. | `tests/test_answer.py:141–171` | Exactly one `generate` call, one graph invocation and no repair. |
| `tests/test_answer.py:175` Keep provider and prompt fields aligned with the parsed answer fields. | `tests/test_answer.py:174–203` | The comparison excludes `proposal_id`, checks required keys and types, and verifies a JSON round trip. |
| `tests/test_answer.py:211` Send the same schema and prompt again with the larger limit. | `tests/test_answer.py:212–223` | The larger call matches the first prompt and schema and asserts `1600`. |
| `tests/test_answer.py:227` Draft and revision both carry the schema, and answer review keeps its own fields. | `tests/test_answer.py:229–245` | Both answer-model kwargs match. Two answer-review kwargs are empty and their stand-in replies keep the review format. |
| `tests/test_answer.py:1754` Repairs carry the schema, original evidence, latest reply and exact reason. | `tests/test_answer.py:1767–1788` | The four cases assert the complete repair prompt and both calls' schema kwargs. |
| `tests/test_config.py:219` Clear test credentials and the schema setting with or without a kept database URL. | `tests/test_config.py:214–251` | Both variants remove both test keys and `LLM_JSON_SCHEMA`. The marked case retains `DATABASE_URL`. |
| `tests/test_config.py:561` Only an explicit true enables the OpenAI option for the answer model. | `tests/test_config.py:555–577` | `None`, `""` and `"false"` give false. `" TRUE "` gives true and is passed to the builder. |
| `tests/test_config.py:581` Reject an invalid spelling and name accepted values without echoing input. | `tests/test_config.py:580–586` `src/deploydesk/config.py:454–456` | The code uses a fixed string. The test verifies its text after setting `yes`. |
| `tests/test_config.py:592` Judge and answer-review configs ignore the answer-model setting. | `tests/test_config.py:589–603` | With the flag true, both settings objects still report false. |
| `tests/test_llm.py:929` Merge format with effort and leave later schema-free calls alone. | `tests/test_llm.py:925–953` | It asserts both configs and the exact later extra body. |
| `tests/test_llm.py:960` Reject extra format or a value that is not an object. | `tests/test_llm.py:955–970` | The two variants match the two error messages and make no SDK constructor call. |
| `tests/test_llm.py:953–955` Test patterns name the replaced format and invalid config object. | `src/deploydesk/llm.py:589–591` `tests/test_llm.py:955–970` | The regex cases match both actual messages. |
| `tests/test_llm.py:973` Other roles can pass their configured format when the call supplies no answer schema. | `tests/test_llm.py:974–987` | Each of judge, reviewer, proposer and summary passes its exact extra object. |
| `tests/test_llm.py:994` Ask for a strict schema only on opt-in and when supplied. | `tests/test_llm.py:990–1017` | The four combinations leave exactly one with the strict named format. |
| `tests/test_llm.py:1023` Reserve `response_format` only when opting in. | `tests/test_llm.py:1020–1041` | No SDK builds on the conflicting opt-in. The off case sends `json_object` as configured. |
| `tests/test_llm.py:1033` Test expects `adapter fields: response_format`. | `tests/test_llm.py:1032–1036` `src/deploydesk/llm.py:614–620` | The common helper names the one overlapping field. |
| `tests/test_llm.py:1045` Keep the reply cap from replacing the schema through extra request fields. | `tests/test_llm.py:1044–1049` `src/deploydesk/llm.py:355–358,441–445` | The collision is refused during construction, before the cap goes into the extra body. |
| `tests/test_llm.py:1047` Test expects the reserved reply-cap error. | `tests/test_llm.py:1044–1049` `src/deploydesk/llm.py:357–358` | The test names `response_format` in the exception pattern. |
| `tests/test_config.py:585` Test expects the invalid-setting error. | `tests/test_config.py:580–586` `src/deploydesk/config.py:454–456` | The match covers the setting name and the two boolean spellings. |
| `tests/test_request_calls.py:36` Forward the schema for the draft and omit it for the review. | `tests/test_request_calls.py:35–47` | `assert_called_once_with` checks the draft keyword and its absence on review. |

## Proposed wording

- **A. Should-fix.** `docs/reference.md:79`, `ADR-0064:58`, `site/steps/draft/index.html:499` and `.env.example:22`. “When the setting is blank or false, DeployDesk sends the prompt without its built-in schema. Any response format you provide in the extra settings still goes with the request.” On the page, use “When the setting is off, DeployDesk leaves this list out. The prompt still asks for the three fields.”
- **B. Should-fix.** `ADR-0064:21–22`. “If a reply is cut off, the check can spend a repair on a larger reply. That call needs time and can happen once per question.”
- **C. Should-fix.** `ADR-0064:62–63`. “The judge model, the answer-review model and the chunk-summary writer never send the answer model's schema. They can still use their own configured reply format.”
- **D. Should-fix.** `ADR-0064:88,93,96,111,116,119`. “With answer review off, a reply that passes becomes the answer.” In both pictures, label the passing arrow “Passes, with answer review off”.
- **E. Should-fix.** `ADR-0064:153–154`. “The answer model returns the three JSON fields through the model client and Write a draft. Write a draft passes the reply to Check the result. Check the result passes the draft to Review. With answer review off, the HTTP handler returns the completed answer and its citation.” Use those participants on the sequence arrows.
- **F. Should-fix.** `ADR-0064:170–171`. “The graph test uses a stand-in answer model for the renewal question. It checks one call carrying the schema and the cited final answer.”
- **G. Should-fix.** `ADR-0064:185`. “Trying the schema and falling back would send an extra request. The setting lets the operator choose the request format before the first call.”
- **H. Nit.** `ADR-0064:188`. “The milestone guide carries this change to before the prompt loop's next pass.”
- **I. Should-fix.** `ADR-0064:193–194`. “F8 has no paid run. F11 compares the scores after this milestone's fixes with the earlier reference run.”
- **J. Should-fix.** `ADR-0064:195`. “The check reads each complete reply and checks its citations. After a successful look-up it also compares the draft's account facts with the returned records. A cut-off reply takes the larger-reply path if there is time and a repair left.”
- **K. Should-fix.** `ADR-0064:204–205`. “Every answer-model request to an Anthropic-format service at `LLM_BASE_URL` carries `output_config`. If the service rejects that field, its calls fail.”
- **L. Should-fix.** `docs/ARCHITECTURE.md:725–726` and `site/steps/draft/index.html:508`. In the architecture doc, use “The check reads a JSON object from the reply and checks its required fields. When the call carries the schema, the provider constrains the format of a completed reply.” On the page, use “The next step, Check the result, reads the JSON object and checks its required fields, text and citations. It can read an intact JSON object surrounded by other text.” Keep the repair and decline sentences.
- **M. Nit.** `src/deploydesk/config.py:200`. “Whether to send a reply schema with OpenAI-format answer-model requests.”

## Local checks

| Command or replay | Result |
| --- | --- |
| `ORT_DISABLE_TELEMETRY=1 caffeinate -d -i make check` | Exit 0. Statement coverage 99.34% across 9,268 statements, with 61 unrun. Diagrams passed 75 of 75, including all three in ADR-0064. Browser check time 312.9 s. The first sandboxed attempt stopped at the uv cache with exit 2. The rerun with local cache and browser access passed. |
| `python3 -m dev.review_tools.figures --check` | Exit 0. Figures checked: 99. All four new rows matched their cited ADR lines. |
| `ORT_DISABLE_TELEMETRY=1 caffeinate -d -i make test` after writing the record | Exit 0 with loopback access. The sandboxed attempt stopped on tests that bind a loopback socket. |
| Chromium, two deep dives and two home-page playthroughs | Examples drawn: 4. Example comparison errors: 0. Playthroughs finished: 2. The existing server answered on port 8000. A sandboxed connection check failed before the host check confirmed the server, and the attempted sandboxed start could not bind a socket. |
| Historical and current stand-in reply replay | At `da2274f`, each of three omitted fields and plain non-JSON text produced one repair. Prose around an intact object and an extra field each passed on the first call. At `a110cdf`, the same outcomes held. Both calls carried the schema when a repair was needed. |
| `prompt_version()` and saved files | Versions at `da2274f` and `a110cdf`: `f5650de87f82` in both. Eval result JSONL files scanned: 101. Prompt-loop data JSONL files scanned: 1. Matches: 1,590 rows in 15 top-level results, all from `product_mock` or `baseline_extract`. Files opened by `reusable_comparison()`: 65. It opened all 15 matching files and selected none. No `*-answers.jsonl` or history row carried the version. AGENTS.md defines a saved answer as a `SavedAnswer` for the judge model. The matching top-level scored rows are a different record type. |
| Anthropic SDK 0.125.0, `httpx.MockTransport` | Three serialized bodies captured in process. Named `output_config` alone held `format`. Named `output_config` plus an extra one held only `effort`. Through the F8 adapter the body held both. |
| OpenAI SDK 1.109.1, `httpx.MockTransport` | With opt-in off, a caller-supplied `response_format` of type `json_schema` reached the serialized request intact. |

The Anthropic probe installed a request handler on `httpx.MockTransport`, injected that HTTP client into `anthropic.Anthropic`, and recorded `json.loads(request.content)`. The handler returned a local text reply with token counts. The first two calls used `messages.create` directly. The third injected the same SDK client into `AnthropicLLMClient`.

```text
# Show the serialized output_config keys captured from the three local requests
messages.create(output_config={"format": ...})
  {"format": {"type": "json_schema", "schema": ...}}
messages.create(output_config={"format": ...}, extra_body={"output_config": {"effort": "low"}})
  {"effort": "low"}
AnthropicLLMClient(extra_params={"output_config": {"effort": "low"}}).generate(..., reply_schema=...)
  {"effort": "low", "format": {"type": "json_schema", "schema": ...}}
```

## Decisions

On 2026-12-11 Claude Code checked each row marked Doesn't hold against the code and the tests.
The fixes changed the files after Codex wrote the table, so some of its line numbers have moved.
Codex didn't recheck these changes.

**Fixed in Claude Code's new wording: 17 rows.**

- A, 4 rows: blank or `false` stops only DeployDesk's own schema. A `response_format` in
  `LLM_EXTRA_PARAMS` still goes out (`llm.py:355–364`). `docs/reference.md`, ADR-0064 and the
  `.env.example` comment now say that DeployDesk sends no schema of its own. Write a draft says
  "Otherwise DeployDesk leaves the list out, and the prompt still asks for the fields."
- B, 1 row: ADR-0064's context says that a cut-off reply gets a larger reply at most once for
  each question (`answer.py:1438–1443`).
- C, 1 row: the judge model, the answer-review model and the chunk-summary writer "never send the
  reply's schema". Their own extra settings may still carry a format.
- D, 2 rows: in both flowcharts the passing arrow reads "Passes, with answer review off", and
  each description says so too. With answer review on, a draft that passes goes to answer review,
  which may ask for a revision.
- F, 1 row: the `Test:` line says which steps the graph test checks: the question in step 1, and
  steps 3 and 6. It uses a stand-in answer model, so it doesn't check the provider. Its check
  passes only if the search returned `refunds-policy.md::chunk-0`, as in step 2.
- G, 1 row: a provider needn't bill a request that it rejects. The alternative now says that a
  fallback would send a second request each time an endpoint turned the schema down.
- H, 1 row: "the next milestone takes it up" became "The milestone guide carries it to before the
  prompt loop's next pass", as the guide's item says.
- I, 1 row: F11's reference run gives the scores after all of this milestone's fixes, not this
  change's share of them. For the same reason, the last consequence now says "when a run shows",
  not "when F11 shows".
- J, 1 row: the check "reads every whole reply: its fields, its citations and, after a look-up
  that found a record, its account facts". A cut-off reply gets the larger reply instead.
- K, 1 row: a service at `LLM_BASE_URL` fails only if it rejects `output_config`. The consequence
  says "rejects", not "without".
- L, 2 rows: the check reads a JSON object from the reply, even with other text around it
  (`llm.py:37–56`). ARCHITECTURE now says "The reply must hold a JSON object with the fields that
  the prompt asks for". On Write a draft, the first bullet's "or come in another format" became
  "or come as plain text with no fields", which the check does catch. The moved sentence "The next
  step, Check the result, catches that." stays word for word.
- M, 1 row: the `send_reply_schema` docstring in `config.py` says whether to send the schema, as
  `LLM_JSON_SCHEMA` says, not whether the endpoint accepts one.

**Hold as written: 2 rows.**

- E, 2 rows: the worked example draws the answer model's reply going to Check the result, and the
  checked answer going to the support agent. ADR-0058 and ADR-0062 draw the same exchange the same
  way, and F6 row M and F7 row C held it on the same ground. Step 1 says that answer review is
  off. ADR-0063 drew `POST /query` because its decision was about that reply. This decision is
  about the model call, and its diagram draws no HTTP handler at either end.

Before this check, Claude Code's review of the page round found a third bullet under "A reply may
still not be usable as it is" on Write a draft. It said that a refused or cut-off reply may not
match the list. The sentence after it says that the check asks for a repair. A cut-off reply gets
a larger reply instead, and a refusal with no text never reaches the check. The bullet was
deleted, the person's choice, so the table doesn't list it.

After the fixes, the three diagrams in ADR-0064 rendered. The figure check passed 99 of 99, with
the row for "24 hours" moved to line 202. The doc tests and `tests/test_config.py` passed.
