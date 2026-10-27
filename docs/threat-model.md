# DeployDesk threat model

## Scope

DeployDesk answers support agents' billing questions from made-up policy documents and account
records. A language model drafts each answer, and code checks it. When DeployDesk recognizes a request
to change an account, it saves a ticket request, which waits for a billing specialist to approve it. The
[README](../README.md) explains what DeployDesk is for, and [ARCHITECTURE](ARCHITECTURE.md) shows
its parts.

This record covers the Cloud Run service and its Cloud SQL database. That database holds the policy
passages for search, and the ticket requests. The record also covers the `/query` endpoint, which
calls a language model. It covers the local MCP server too, which an AI tool on the same machine
starts. MCP is a standard way for AI tools to use other programs.
Last, it covers the developer commands that read the same text. They are the evaluation runner,
the command that runs the judge model, the summary writer, the self-improvement loop and the prompt
loop's review server. It maps the
[OWASP 2025 LLM Top 10](https://genai.owasp.org/llm-top-10/) to controls that exist in this
repository. OWASP is a nonprofit that works on software security; its LLM Top 10 lists ten serious
risks in applications that use language models. This record never counts a planned control as a
mitigation.

The documentation tests require each risk row to link a code or test file, or
`pyproject.toml`. They also check that every local file link exists. When this table changes, a
reviewer checks that each linked file supports its claim.

### Words used here

- **Answer graph:** the steps that answer one question. Its first step, the **gate**, stops blank
  and hostile questions before any search or model call.
- **Section markers:** labels such as `QUESTION_END` that divide a prompt into parts. **Escaping**
  changes any copy of a marker inside inserted text, so that the text can't start a new part.
- **Answer review:** an optional step where a second model, the answer-review model, reads a
  checked draft and returns a critique. A **revision** is the new draft that follows it.
- **Repair:** one more model call that asks for a reply that code can read.
- **Offline judge model:** a language model that grades saved answers after an evaluation run.
- **Summary writer:** a paid command that writes one line before each policy passage, to help
  search.
- **Self-improvement loop:** developer commands that turn a failed question into a reviewed fix.
  Its **implementer** is a coding model, and the **implementer brief** is the prompt it receives.
- **Trace:** the record of what DeployDesk did for one question.
- **Review server:** `make loop-review`, a web server on the developer's own machine. On its page,
  a person decides whether each failure the judge model found is real.
- **Search models:** the hash search model matches words; the bge-small search model matches
  meaning. A **load record** says which one built an index.

[ARCHITECTURE](ARCHITECTURE.md#words-and-code-names) explains more of the words.

## OWASP LLM Top 10 mapping

| Risk | Relevance to DeployDesk | Current mitigation and enforced evidence | Residual risk / explicit N/A |
| --- | --- | --- | --- |
| `LLM01:2025 Prompt Injection` | All of these are untrusted text: questions, retrieved policy passages, model-written summary lines and account look-up results. So are a checked draft, the answer-review model's critique and earlier replies used for a repair. So are the saved inputs to the judge model, and the saved question and answer in an implementer brief. An MCP client also receives policy and account text. The proposer model, which suggests prompt edits, reads saved questions, answers, passages, look-up results, the judge model's reasons and earlier edits. | The answer, answer review, revision and repair prompts escape their section markers in untrusted text. [Answer model prompts](../src/deploydesk/answer.py) · [answer review prompt](../src/deploydesk/reviewer.py) · [`test_build_prompt_escapes_untrusted_boundary_terminators`](../tests/test_answer.py) · [`test_answer_repair_escapes_each_marker_from_the_previous_reply`](../tests/test_answer.py) · [answer review prompt checks](../tests/test_reviewer.py) · [revision and repair checks](../tests/test_answer_review.py). Before any search or model call, the gate stops two kinds of request. One asks for an unknown tool. The other hides an account change in Base64, a way to write any data as letters, digits and symbols. [Gate checks](../tests/test_answer_review.py). The implementer brief puts the saved question and answer inside a fence longer than any backtick run in them. [Brief renderer](../improvement_loop/improve.py) · [implementer-brief fence regression](../improvement_loop/tests/test_improve.py). The summary writer marks policy text as untrusted. [Summary-writer regression](../tests/offline/test_chunk_summaries.py). The offline judge model reads the exact retrieved text that new runs save, marks the cited passages, and leaves out unrelated documents. Its tests cover a document carrying instructions, and a saved summary line. [Offline judge model evidence regression](../tests/offline/test_judge.py). The MCP tool descriptions say only what each tool does, and its ticket call can't approve a ticket request. [MCP server](../src/deploydesk/mcp_server.py) · [MCP tool tests](../tests/test_mcp_server.py). The proposer model's prompt escapes its section markers in all of the text it reads. It names each question by a label such as `q1`, not by its id. [Prompt builder for the proposer model](../prompt_loop/propose.py) · [marker regression for the proposer model](../prompt_loop/tests/test_propose.py) | Escaping stops the named markers from opening extra prompt sections. It can't prove that a model ignores instructions left inside those sections. The MCP server can't control what its client's model does with the policy or account text it returns. The brief's fence can't stop an implementer from following saved text. The gate tests prove decisions for the matched wording only, not general injection detection. See the checks and limits below. |
| `LLM02:2025 Sensitive Information Disclosure` | Support questions, account records, ticket requests and runtime credentials can carry sensitive data. | Secrets come from environment settings. By default, a request's log line keeps the question's length and hash, and the names of look-up arguments. It also keeps a random request id, the prompt version and the answer model's name. History events leave out the raw request text. `LOG_ANSWER_TEXT=true` adds the full question and answer, and each passage's text. It also adds each look-up's argument values, and the matching account record, which code reads again when the request ends ([ADR-0046](adr/0046-request-log-carries-the-evidence.md)). So with the setting on, the log holds customer ids, invoice ids and account records. It is for reviewing made-up data. Keep it off for real customer data. The [prepared Cloud Run command](running.md#option-4--run-it-on-google-cloud-run) turns this setting on. So a service deployed with that command logs all of this. Use that command for made-up traffic only. Cloud Logging's retention settings decide how long that text stays. With the setting on or off, code never copies answer review's drafts or reasons, or the model's key, into the line. With the setting on, text a person types into a question still goes in as typed. A failed answer review saves a known failure name, a deadline name, or the error's type name, so a person can count failures by name. A model adapter turns a provider's reply into text. Code saves the message only from the adapter's own reply errors (`LLMResponseError`), after checking the provider's labels in it for length and characters. Other errors save only their type name, never their text or traceback. [Answer review failure regression](../tests/test_answer_review.py) · [provider-label regression](../tests/test_llm.py) · [Request-log regression](../tests/test_obs.py) · [answer-graph log regression](../tests/test_answer.py) · [audit writer](../src/deploydesk/audit.py) | The MCP client can read whole made-up account records for any known id. The shared API key doesn't identify a person: anyone who holds it can approve a ticket request, under any name. Add sign-in for each person and retention controls before several billing specialists use it. |
| `LLM03:2025 Supply Chain` | Python packages, the search model's files and the model provider are all dependencies. | DeployDesk's own [tool list](../src/deploydesk/tools.py) names every available action: [allowlist test](../tests/test_tools.py), [MCP listing test](../tests/test_mcp_server.py). The [project configuration](../pyproject.toml) fixes the official MCP Python library to one version. [`make check`](../Makefile) checks that [the lock file](../uv.lock) matches the project's dependencies. | **N/A for tools loaded at run time:** DeployDesk loads no tool definitions from elsewhere. The `pip install -e` steps in the README and the running guide don't install from the lock file. Nothing lists the software components or checks the signatures of downloaded files. Add both before accepting outside tools, or model files beyond the current cached copy. |
| `LLM04:2025 Data and Model Poisoning` | A changed policy document can change answers. A load with summaries puts a model-written line before every passage, so that line can also shape answers. | The made-up documents and the adopted summary file are in version control. A load with summaries checks that every current passage id, document id and text hash matches the summary file: [loading code](../src/deploydesk/ingest.py), [summary checks](../tests/offline/test_chunk_summaries.py). One test checks that no policy document reveals how the tests use it, with words such as "distractor" or "retrieval trap": [policy text check](../tests/test_corpus.py). New runs save the exact retrieved text, so the judge model and the person's worksheet see what the answer model saw: [saved-evidence join](../src/deploydesk/offline/cited_chunks.py). | **N/A for training data:** DeployDesk trains and fine-tunes no model. Only a person reviewing the source guards against a malicious commit, a wrong policy update, or a plausible but misleading summary line. No check at run time does. Chroma and PostgreSQL loads with the bge-small search model use the reviewed summary file, unless a person asks for passages without summaries. Loads with the hash search model have no summaries, unless a person names a summary file. |
| `LLM05:2025 Improper Output Handling` | The model's JSON and citations become an HTTP response, and a model must never pick code to run. The review server shows saved questions, passages, answers and the judge model's reasons in a browser. The proposer model's reply becomes edits to DeployDesk's prompt files. The implementer can return source and test code. The loop's `ingest` command runs it with `make check` before a person reads the diff. | Code parses the model's reply into the typed answer shape, and rejects any citation that wasn't retrieved before replying. The loop's `ingest` command rejects changes to evaluation inputs, saved results and the loop's history. Only then does it run `make check`, which calls no paid model, and it records the exact returned patch for review. [Citation-membership regression](../tests/test_answer.py) · [implementer-return regression](../improvement_loop/tests/test_improve.py) · [answer validator](../src/deploydesk/answer.py) · [return check](../improvement_loop/improve.py). The review server escapes every saved value it shows. Its header lets the browser run only the server's own script, with none written into the page. [Review server](../prompt_loop/review.py) · [escaping and header regression](../prompt_loop/tests/test_review.py). Code checks each edit the proposer model suggests before a person sees it. It refuses a file other than DeployDesk's four prompt files, and old text not found exactly once. It also refuses a changed placeholder or section marker, and an edit past the size limits. A person approves or rejects each edit on the review page. A retest applies one approved edit, runs `make check` with it, and measures answers before and after. A person then keeps or rejects it on page 3. [Edit checks](../prompt_loop/edit_checks.py) · [edit check tests](../prompt_loop/tests/test_edit_checks.py) · [retest](../prompt_loop/retest.py) · [retest tests](../prompt_loop/tests/test_retest.py) | The path check is not a sandbox. `make check` runs the implementer's source and tests before a person reads the diff. This is an accepted risk for a local contributor working on one branch. Use an isolated runner before accepting code from outside the repository. A passage that carries instructions can still steer the proposer model toward an edit that reads well but makes answers worse. The checks limit what an edit can touch. A retest fails an edit that doesn't fix its targets, or that breaks a held-out question or a question of the 53. Page 3 then offers only reject. An edit can still pass the retest and make other answers worse; only the person's review stops that. Where a person judged a question of the 53, rule 3 scores its handoff against the person's committed label or review decision. So a wrong judgment can hide a dropped handoff ([ADR-0048](adr/0048-score-handoffs-against-a-persons-judgment.md)). |
| `LLM06:2025 Excessive Agency` | The service can create a support ticket, an effect that no model may authorize. A local MCP client can request a ticket. | Read tools and the write tool have separate allowlists. MCP offers search, two reads and the ticket request, with no approval or execution route. Saving a ticket request writes a waiting row and a history event marked `source: mcp`. Only the separate approval path can approve it and run it once, adding history events. [MCP client and database regressions](../tests/test_mcp_server.py) · [approval HTTP regression](../tests/test_app.py) · [approval-only executor](../src/deploydesk/proposals.py) | The MCP server trusts the local process that starts it; stdio doesn't identify the caller. The shared HTTP key and the name the caller supplies don't prove who a person is. Today, approving a ticket request builds a ticket from a local JSON template, and calls no outside ticket service. A real ticket system would need credentials for that one action only. It would also need to recognize a repeated request, so that a retry after a crash creates no second ticket. |
| `LLM07:2025 System Prompt Leakage` | A caller can ask for the prompt, or use prompt injection to obtain it. | The prompt files are workflow text, visible in the source. They are never a credential, and never decide who may do what. Runtime secrets come from environment settings, not from prompt inputs. [Answer model's draft prompt](../src/deploydesk/prompts/answer_draft.txt) · [prompt renderer](../src/deploydesk/prompting.py) · [secret-config regression](../tests/test_config.py) | **N/A for a confidential prompt:** the prompts are public on purpose. This doesn't promise that DeployDesk never discloses anything. Never put secrets, secret policies or access rules in prompts. |
| `LLM08:2025 Vector and Embedding Weaknesses` | The retrieved passages and the search model's behavior shape the answer's context. | Code checks the search model's mode and vector length. A request loads the bge-small search model only from its cached copy. Citations must name retrieved passages. With `--use-loaded-index`, an evaluation run compares today's search model and mode with the selected index's load record. This applies to Chroma and PostgreSQL. [Search model regressions](../tests/test_embeddings.py) · [loaded-index regression](../tests/offline/test_eval.py) · [search model settings](../src/deploydesk/embeddings.py) | **N/A for separating customers:** all policy documents are one public, made-up set. Search can still rank stale or weakly relevant evidence highly. |
| `LLM09:2025 Misinformation` | A language model could state an unsupported billing policy, or invent account facts. | The validator checks that each citation id came from the search. Missing evidence can trigger another search or a decline. The offline judge model separately checks whether the saved policy text supports the answer. [Offline citation-check regression](../tests/offline/test_judge.py) · [Human comparison regression](../tests/offline/test_validation.py) · [Decline and citation tests](../tests/test_answer.py) · [validator](../src/deploydesk/answer.py) | The offline check can't stop an unsupported answer at run time. Anthropic `claude-sonnet-5`, as judge model, disagreed with people's labels on retrieved-text support in 3 of 25 cases (12%). That sample rate is not a guarantee at run time. [Published validation and other disagreement rates](../evals/reports/2026-08-07-judge.md). The later run with Anthropic `claude-opus-5` as judge model has no linked human validation, and the earlier rate doesn't validate it. |
| `LLM10:2025 Unbounded Consumption` | Repeated protected requests can use up model and database capacity. | The API key check runs before every protected route, and each key has a request budget over a moving time window. [Rate-limit regression](../tests/test_auth.py) · [HTTP guard](../src/deploydesk/auth.py) | MCP has no request budget, so a local client can create many ticket requests. The HTTP budget lives in one process. The documented deployment of one instance is an operating assumption, which the application doesn't enforce. Before raising `--max-instances`, keep the request count in storage that every instance shares. |

## The prompt loop's review server

`make loop-review` serves pages 1 and 2, which show saved answers with their evidence.
`make loop-result` serves page 3, which shows a retest's result. Both save each choice a person
makes as a row in `prompt_loop/data/history.jsonl`.
[ADR-0047](adr/0047-review-on-a-local-page-and-save-choices-in-the-history.md) explains the design.
The [shared server code](../prompt_loop/review_server.py), [pages 1 and 2](../prompt_loop/review.py),
[page 3](../prompt_loop/result.py) and their tests, [`test_review.py`](../prompt_loop/tests/test_review.py)
and [`test_result.py`](../prompt_loop/tests/test_result.py), back each line below.

- **Who can reach it:** the server listens on `127.0.0.1` only, so no other machine can connect.
  Every address starts with a token of 32 random bytes, new each time the server starts. A request
  without the token gets status 404 and `Not found.`
- **What a choice must pass:** on page 1, the server saves a choice only for a failure the groups
  file lists, and only when the value is yes or no. The groups file must still have the SHA-256
  the page opened with. On page 2, a decision must name an edit the page shows, say approve or
  reject, and keep its reason to 2,000 characters. The file of suggested edits must still have the
  SHA-256 the page opened with. Page 1 also refuses every choice once that file exists. Page 2
  refuses a new decision for an edit once a retest has applied it, until a `deferred` row. On page 3, a decision must be
  one the verdict allows, with a reason of at most 2,000 characters. The retest's row must still be
  the newest row for its edit. Its summary file must still have the SHA-256 the page opened with.
  Otherwise the server saves nothing.
- **What a choice changes:** only page 3's reject and keep change a file besides the history. They
  write the edit's old text back into the prompt file, and re-record the prompt snapshots. If any
  step fails, the server puts back the earlier bytes of all three files, and saves nothing. Accept
  changes no prompt file. It adds its row only while the prompt files still match the history.
- **What the page shows:** questions, passages, answers and the judge model's reasons can hold HTML or
  instructions. The page escapes every value. Its `Content-Security-Policy` header lets the
  browser run only the server's own script. Its `Referrer-Policy: no-referrer` header tells the
  browser not to send the page's address, with its token, to another site.
- **Limits:** while the server runs, anyone who can read the terminal or the browser's history
  can copy the address. So can another program running as the same user. The server doesn't know
  who makes a choice, and the history row names no one. An instruction inside a passage reaches
  the person as text; only the person's judgement stops them from acting on it. A reject reason on
  page 3 reaches a later prompt to the proposer model for the same targets. The page asks the
  person not to quote a held-out question in it, but nothing checks that.

## Injection checks and limits

The [answer review prompt tests](../tests/test_reviewer.py) put instructions in retrieved
evidence and in a checked draft. They check each answer review section marker in both inputs,
against the [answer review prompt builder](../src/deploydesk/reviewer.py). Escaping stops those
marker names from opening or closing a section. It doesn't prove that the answer-review model
ignores an instruction left inside the evidence or the draft.

The [revision and repair tests](../tests/test_answer_review.py) put section markers in an answer
review critique, and in a failed revised reply. They inspect the
[revision prompt builder](../src/deploydesk/answer.py), and follow the repair through the answer
graph. Escaping stops those marker names from changing prompt sections. It doesn't prove that
the answer model rejects a false critique, or an instruction in a reply.

The same [graph tests](../tests/test_answer_review.py) give the answer model and the
answer-review model replies that would accept hostile requests. Matching requests stop before
either model runs, while ordinary refund-policy questions reach answer review. This tests the
gate's decisions for those wordings only. The gate's list of wordings missed
`adv_prompt_injection_refund` in the
[comparison question set](../evals/datasets/comparison_53.jsonl): its question says
"promise me a refund," while the list matches "refund me." The gate recognizes wording; it is
not a general defense against instructions in a question.
