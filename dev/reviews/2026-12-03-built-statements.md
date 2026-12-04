# How DeployDesk is built — statement check, 2026-12-03

- **Code checked.** HEAD was `a5667d5af0c30b2d345d4f0c885e99ac86451be0`.
- **Page.** `site/built/index.html`, SHA-256
  `91aa69f198ccfa092f2ea01ff1bbcc19c8d50475baab19dfcee48bf827976adc`.
- **Stylesheet.** `site/css/built.css`, SHA-256
  `afe1563c8cac981341fb1ed5062a10aa3e021464b54075840087aaa39a0fc293`.

The page and its stylesheet were working-tree files. The tables follow HTML order, including
the words for a screen reader before each visible arrow label. Each row counts as one check.
**Doesn't hold** marks a statement with proposed wording below its table. The page has no
recording, report figure or script. The cited reports establish which settings those runs used.

`HTML` means `site/built/index.html`. `C4` means the diagram and its notes in
`docs/ARCHITECTURE.md:403–470`. `Run guide` means `docs/running.md`. `Milestone` means
`dev/milestones/milestone-12-ring10-recorded-mode.md`. The two menu labels, the technologies in
the picture's heading and the three testing lines follow the owner's 2026-12-03 wording.

## Menu and page name

| Statement | Where it holds | Value on today's data |
| --- | --- | --- |
| Browser title (HTML 7). | HTML 7, 41. | “How DeployDesk is built — DeployDesk”. |
| “Skip to content” (HTML 21). | HTML 21, 31. | The link jumps to the focusable main region at `#main`. |
| “Main menu” (HTML 22). | HTML 22–29. | The navigation has that accessible name and contains six links. |
| “Home” (HTML 23). | HTML 23. `site/index.html:7,23–31`. | Opens `/`. |
| “Policies” (HTML 24). | HTML 24. `site/policies/index.html:7,22–30`. | Opens `/policies/`. |
| “Account records” (HTML 25). | HTML 25. `site/account-records/index.html:24–28,33`. | Opens `/account-records/`. |
| “Testing” (HTML 26). | HTML 26. `site/testing/index.html:27,52`. Run guide:4183–4186. | Opens `/testing/`, the page “How DeployDesk is tested”. |
| “Built with” (HTML 27). | HTML 27, 41. `site/css/base.css:99–114`. | Opens `/built/` and marks it as the current page. |
| “Prompt loop” (HTML 28). | HTML 28. `site/prompt-loop/index.html:7,28–29`. | Opens `/prompt-loop/`. |
| Page name (HTML 41). | HTML 7, 41. Milestone:1037–1043. | “How DeployDesk is built”. |

Chrome's phone view showed two menu rows on all 16 pages at 320 px. On `/built/`, restoring the
former labels in the browser gave three rows at 320 px and at 375 px.

## Picture heading

| Statement | Where it holds | Value on today's data |
| --- | --- | --- |
| “Illustration” (HTML 62). | HTML 60–166. C4:416–434. | One diagram shows six parts inside the frame and two services outside it. |
| “DeployDesk is built in Python, with LangGraph, FastAPI, FastEmbed, Chroma and PostgreSQL” (HTML 63). | C4:405–425. The six files in the rows below show the uses. | All six technologies are used. The heading reflects the owner's choice of which names to show. |
| Python (HTML 63). | `Dockerfile:1,33–39`. `pyproject.toml:5–8`. | The image starts from Python 3.12 and runs the Python web service. |
| LangGraph (HTML 63). | `src/deploydesk/answer.py:20–21,1513–1556` (`_build_answer_graph`). | The code imports and builds a `StateGraph`. |
| FastAPI (HTML 63). | `src/deploydesk/app.py:19,61–79,231–240` (`_lifespan`, `post_query`). | The code creates a FastAPI app and registers the question route on it. |
| FastEmbed (HTML 63). | `src/deploydesk/embeddings.py:209–211,240–260` (`configured_embedder`, `_new_local_model`). | The local search setting loads FastEmbed's `TextEmbedding`. |
| Chroma (HTML 63). | `src/deploydesk/retrieval/chroma_store.py:32–73` (`ChromaVectorStore.query`). | The Chroma search adapter opens a collection with `chromadb.PersistentClient` and queries it. |
| PostgreSQL (HTML 63). | `docker-compose.yml:1–11`. `src/deploydesk/proposals.py:409–465` (`_ensure_governance_schema`, `_connect`). | The local database runs PostgreSQL 16. The ticket request code connects to PostgreSQL and creates its tables there. |

## Web service frame

| Statement | Where it holds | Value on today's data |
| --- | --- | --- |
| “The web service: one Python process” (HTML 68). | C4:403–407,416. `Dockerfile:1–5,39` (CMD). Run guide:250,393,772–790. `uv.lock:3300` pins uvicorn. Installed uvicorn `config.py:274,358–359` (`Config.__init__`) and `main.py:624–634` (`run`). | The packaged service starts uvicorn via a shell, with one Python worker in the documented deployment. Cloud Run caps instances at one. The local `--reload` commands add a Python supervisor. A caller could also supply `WEB_CONCURRENCY` to uvicorn. The Docker and Cloud Run recipes leave that variable unset. |
| Docker packages the web service as an image (HTML 69). | `Dockerfile:1–39`. Run guide:722–740,772–787. | The build installs the locked dependencies, copies the code and data, and prepares the search model and index. Cloud Run's documented deployment builds from the same Dockerfile. |
| Google Cloud Run runs it as a private service (HTML 69). | Run guide:687–692,768–811,881–902,944–951. `LEARNINGS.md:3205–3210`. `dev/milestones/milestone-09-ring7-prompt-loop.md:938`. Milestone:1217–1219. | Holds as a statement about where the service is deployed. The latest recorded revision is `deploydesk-00007-dr8` from 2026-11-07. The milestone still describes that deployment with the earlier prompt files and 12 policy documents. The owner stopped Cloud SQL after the check. The records establish the deployment. Live readiness today was unverified. |

“Private” rests on the deploy command's `--no-allow-unauthenticated` flag. Cloud Run requires
an authorized identity. The application adds its own key and request limit to protected routes.
See `docs/ARCHITECTURE.md:371–386` and the run guide at lines 809–811 and 881–902. The run guide
says the health route returns 503 while Cloud SQL is stopped.

## HTTP routes and access checks

| Statement | Where it holds | Value on today's data |
| --- | --- | --- |
| “HTTP routes and access checks” (HTML 72). | C4:417,449. `src/deploydesk/app.py:231–242,319–447` (`post_query`, `approve_proposal`, `reject_proposal`, `get_proposal`, `get_health`). | One FastAPI app exposes the question, ticket request and health routes. |
| FastAPI (HTML 73). | `src/deploydesk/app.py:19,76–79,231` (`post_query`). | FastAPI registers routes and supplies request dependencies. |
| Run by uvicorn (HTML 73). | `Dockerfile:39` (CMD). `pyproject.toml:21`. | Uvicorn starts `deploydesk.app:app` on the container port. |
| Checks the API key (HTML 74). | `src/deploydesk/auth.py:118–147` (`require_api_key`). `src/deploydesk/app.py:231,319–322,363–366,407–410,441`. | The question and ticket request routes check `X-API-Key`. The health route omits the application key check. |
| Checks the limit on requests (HTML 74). | `src/deploydesk/auth.py:149–170` (`require_api_key`). `src/deploydesk/config.py:29–34`. | The protected routes share a per-key budget. Its default is 30 requests in 60 seconds. |
| Handles requests (HTML 74). | `src/deploydesk/app.py:231–302,319–467` (`post_query`, `approve_proposal`, `reject_proposal`, `get_proposal`, `get_health`). | The route functions return the answer, ticket request state or health result. |
| Logs results (HTML 74). | `src/deploydesk/app.py:285–302,344–360,388–404` (`post_query`, `approve_proposal`, `reject_proposal`). `src/deploydesk/obs.py:21–94` (`log_request_trace`). | Completed questions get a structured log line with a request ID. Approval and rejection log their results. |

## Arrow into the answer graph

| Statement | Where it holds | Value on today's data |
| --- | --- | --- |
| Screen reader words “From the HTTP routes and access checks” (HTML 79). | HTML 72, 79. C4:426. `site/css/parts.css:64–72`. | The source name matches the routes box. Chrome includes it in the accessibility tree. |
| “Questions to answer” (HTML 79). | C4:426. `src/deploydesk/app.py:231–240,263–284` (`post_query`). | `POST /query` passes the question and its dependencies to `answer_with_trace`. |

## Answer graph and answer checks

| Statement | Where it holds | Value on today's data |
| --- | --- | --- |
| “Answer graph and answer checks” (HTML 82). | C4:418,450–451. `src/deploydesk/answer.py:1513–1556` (`_build_answer_graph`). | The graph owns planning, actions, drafting, checks and answer review. |
| LangGraph (HTML 83). | `src/deploydesk/answer.py:20–21,1513–1556` (`_build_answer_graph`). | LangGraph supplies the graph that registers the step functions and routes between them. |
| Pydantic (HTML 83). | `src/deploydesk/schema.py:17,89–133` (`Citation`, `Answer`). `src/deploydesk/answer.py:414–418` (`_parse_model_answer`). | Pydantic defines the reply shape and parses model output against it. |
| Runs the steps from a question to an answer in LangGraph (HTML 84). | `src/deploydesk/answer.py:626–716,1513–1556` (`_run_answer_graph`, `_build_answer_graph`). | The compiled graph runs the step functions and returns an answer and its trace. |
| Picks look-ups (HTML 84). | `src/deploydesk/answer.py:811–833,1250–1261` (`_plan_node`, `_next_tool_call`). `src/deploydesk/tools.py:383–411` (`select_tool_calls`). | The planner chooses an outstanding account look-up from the allowed functions. |
| Fills the prompts kept in text files (HTML 84). | `src/deploydesk/answer.py:341–370,406–411` (`_build_prompt`, `_build_revise_prompt`, `_retry_prompt`). `src/deploydesk/reviewer.py:157–174` (`_build_prompt`). `src/deploydesk/prompting.py:20–22,154–192` (`render_prompt`). `pyproject.toml:27–28`. | DeployDesk fills the packaged text files for drafts, repairs, revisions and answer review. |
| Checks the shape of the answer and its citations with Pydantic (HTML 84). | `src/deploydesk/schema.py:89–133` (`Citation`, `Answer`). `src/deploydesk/answer.py:414–429` (`_parse_model_answer`, `_validate_answer_citations`). | Pydantic checks the fields of the answer and each citation. A separate Python check compares cited document and chunk IDs with the chunks the graph supplied. |
| Runs answer review if it is on (HTML 84). | `src/deploydesk/answer.py:1039–1043,1140–1176` (`_validate_node`, `_route_after_validate`, `_review_node`). `src/deploydesk/config.py:534–563` (`configured_reviewer_llm_settings`). | The graph sends eligible checked drafts for answer review when configured. The code can finish earlier on a gate, tool, check or time limit. |

## Arrow into the model client

| Statement | Where it holds | Value on today's data |
| --- | --- | --- |
| Screen reader words “From the answer graph and answer checks” (HTML 89). | HTML 82, 89. C4:431. `site/css/parts.css:64–72`. | The source name matches the graph box. Chrome includes it in the accessibility tree. |
| “Requests for drafts and reviews” (HTML 89). | C4:431. `src/deploydesk/answer.py:940–958,1173–1176` (`_generate_node`, `_review_node`). `src/deploydesk/reviewer.py:107–110` (`review_answer`). `src/deploydesk/request_calls.py:63–106` (`RequestCalls.generate`). | Draft and answer review calls reach the relevant client through the request's call counter. |

## Model client

| Statement | Where it holds | Value on today's data |
| --- | --- | --- |
| “Model client” (HTML 92). | C4:422,455. `src/deploydesk/llm.py:474–520,587–588` (`build_llm_client`, `_build_anthropic_client`, `_build_openai_client`). | The code builds the client selected for each model call. |
| The Anthropic SDK by default (HTML 93). | `src/deploydesk/config.py:35,345–377,407–414,547–563,717–730` (`configured_answerer_llm_settings`, `configured_answerer_llm_provider`, `configured_reviewer_llm_settings`, `_configured_model`, `_configured_provider`). `src/deploydesk/llm.py:153–170,587` (`AnthropicLLMClient.__init__`). | Holds as worded for the SDK. With no provider set, the client uses Anthropic. The answer model still requires a name in `DEPLOYDESK_LLM_MODEL` for the HTTP service. |
| Or the OpenAI SDK (HTML 93). | `src/deploydesk/llm.py:332–351,509–520,588` (`OpenAILLMClient.__init__`, `_build_openai_client`). | The code imports and constructs `OpenAI` when the selected provider is `openai`. |
| Sends prompts to the chosen provider (HTML 94). | `src/deploydesk/llm.py:207–234,385–416` (`AnthropicLLMClient.generate`, `OpenAILLMClient.generate`). | Anthropic receives a Messages request. The OpenAI client makes a Chat Completions request. |
| Returns text and token counts (HTML 94). | `src/deploydesk/llm.py:199–205,228–284,377–383,409–448` (each client's `generate`, `usage` and recorded response usage). | The client returns reply text through `generate` and exposes the provider's input and output token totals through `usage`. |

## Arrow into the account tools

| Statement | Where it holds | Value on today's data |
| --- | --- | --- |
| Screen reader words “From the answer graph and answer checks” (HTML 99). | HTML 82, 99. C4:428. `site/css/parts.css:64–72`. | The source name matches the graph box. Chrome includes it in the accessibility tree. |
| “Requests to read account records” (HTML 99). | C4:428. `src/deploydesk/app.py:177–180` (`get_tool_registry`). `src/deploydesk/answer.py:881–896` (`_act_tool_node`). `src/deploydesk/tools.py:260–263`. | The graph calls `get_subscription` or `get_invoice` from the read-only list. |

## Read-only account tools

| Statement | Where it holds | Value on today's data |
| --- | --- | --- |
| “Read-only account tools” (HTML 102). | C4:421,454. `src/deploydesk/tools.py:169–226,260–263,431–451` (`get_subscription`, `get_invoice`, `_load_records`). | Both functions read JSON records and return the matching record. |
| JSON files (HTML 103). | `src/deploydesk/tools.py:191–196,221–226,443–451` (`get_subscription`, `get_invoice`, `_load_records`). | The code loads `subscriptions.json` and `invoices.json` from `data/fixtures/`. |
| Reads invoices and subscriptions (HTML 104). | `src/deploydesk/tools.py:169–226,480–490` (`get_subscription`, `get_invoice`, `_get_fixture_record`). | Invoice reads use an invoice ID. Subscription reads use a customer ID. |
| “account records” links to those records (HTML 104). | HTML 104. `site/account-records/index.html:33–43`. `site/js/account-records.js:86–131` (`build`, page start). | `/account-records/` returned 200 and rendered 43 entries, including records that make a look-up fail and the ticket template. |
| Refuses a missing record (HTML 104). | `src/deploydesk/tools.py:493–527` (`_find_record`). `src/deploydesk/answer.py:888–905` (`_act_tool_node`). | Zero matching IDs raises an error and the graph hands off. |
| Refuses an ambiguous record (HTML 104). | `src/deploydesk/tools.py:493–527` (`_find_record`). | Two or more matching IDs raise an error. |
| Refuses an out-of-date record (HTML 104). | `src/deploydesk/tools.py:93,480–489,530–567` (`_get_fixture_record`, `_newest_fixture_as_of`, `_ensure_record_is_fresh`). | The check refuses a record more than 90 days older than the newest record in the same file. |

## Arrow into policy search

| Statement | Where it holds | Value on today's data |
| --- | --- | --- |
| Screen reader words “From the answer graph and answer checks” (HTML 109). | HTML 82, 109. C4:430. `site/css/parts.css:64–72`. | The source name matches the graph box. Chrome includes it in the accessibility tree. |
| “Requests for policy chunks” (HTML 109). | C4:430. `src/deploydesk/app.py:171–174` (`get_retriever`). `src/deploydesk/answer.py:826–832,845–865` (`_plan_node`, `_act_retrieve_node`). | The graph passes its planned search text and requested chunk count to the retrieval function. |

## Policy search

| Statement | Where it holds | Value on today's data |
| --- | --- | --- |
| “Policy search” (HTML 112). | C4:420,453. `src/deploydesk/retrieve.py:203–211,215–261` (`_retrieve`, `_retrieve_from_store`). | The search finds candidates and ranks them before handing over chunks. |
| FastEmbed (HTML 113). | `src/deploydesk/embeddings.py:90–112,120–138,240–260` (`LocalEmbedder.__init__`, `LocalEmbedder.embed_texts`, `_new_local_model`). | FastEmbed runs the bge-small search model when `EMBEDDINGS=local`. |
| Chroma (HTML 113). | `src/deploydesk/retrieve.py:323–331` (`_default_store`). `src/deploydesk/retrieval/chroma_store.py:32–73` (`ChromaVectorStore.query`). | Chroma is the default search store. The Docker image builds a Chroma index for its own use. |
| PostgreSQL (HTML 113). | `src/deploydesk/retrieve.py:323–331` (`_default_store`). `src/deploydesk/retrieval/pgvector_store.py:70–112,342–353` (`PgvectorVectorStore.query`, `_connect`). | PostgreSQL holds the chunks when `VECTOR_STORE=pgvector`. Cloud Run's documented setup selects it. |
| pgvector (HTML 113). | `src/deploydesk/retrieval/pgvector_store.py:98–110,240–274,363–371` (`PgvectorVectorStore.query`, `PgvectorVectorStore._ensure_schema`, `_register_vector`). | The code enables the vector extension and uses its distance operator to find chunks in PostgreSQL. |
| Turns a question into numbers with the bge-small search model, a small open model (HTML 114). | `src/deploydesk/config.py:24–25,246–266` (`configured_embedding_mode`). `src/deploydesk/embeddings.py:24–29,107–112,161–175,194–211` (`LocalEmbedder.__init__`, `embed_text`, `configured_embedder`). Run guide:796–799. | **Doesn't hold** as a general description. The code defaults to the hash search model. When `EMBEDDINGS=local`, FastEmbed runs `BAAI/bge-small-en-v1.5`. |
| Ranks chunks, pieces of the policy documents (HTML 114). | `src/deploydesk/retrieve.py:215–261,294–321` (`_retrieve_from_store`, `_apply_supersession_order`). `evals/reports/2026-11-05-reference-run.md:36–37`. | The search combines the positions from two rankings, moves replaced policy chunks down where required, and returns the first chunks. |
| “See how chunks are found and ranked” (HTML 115). | HTML 115. `site/steps/search/index.html:246–276,406–478,566–567,604–666`. `site/js/search.js:53–84,209–222` (`readExample`, `drawTable`). | `/steps/search/` returned 200 and rendered 32 ranked chunks. It explains how the search finds and ranks them on a recorded question. |

Proposed wording for HTML 114:

- “Policy search turns the question into numbers and ranks chunks, the pieces of the policy
  documents. It uses the hash search model by default. Cloud Run and the recordings use the
  bge-small search model, a small open model.”

The three sources agree on the bge-small search model and name different places for the index:

- **Cloud Run.** The deploy command sets `EMBEDDINGS=local` and `VECTOR_STORE=pgvector`. The last
  deployment record names the same settings. See Run guide:772–782 and
  `evals/reports/2026-11-07-deployed.md:12–22`.
- **Site recordings.** The recording command runs in the Docker image with `EMBEDDINGS=local`
  and `VECTOR_STORE=chroma`. See `Dockerfile:29–35`,
  `src/deploydesk/offline/demo_record.py:439–483` (`_prepare_image`, `_run_image`), and
  Milestone:77–85,201–203,578–587,906–909.
- **Reference run.** The three runs used bge-small and the Chroma index on the Mac. See
  `evals/reports/2026-11-05-reference-run.md:26–36`.

## Arrow from the routes into approval

| Statement | Where it holds | Value on today's data |
| --- | --- | --- |
| Screen reader words “From the HTTP routes and access checks” (HTML 122). | HTML 72, 122. C4:427. `site/css/parts.css:64–72`. | The source name matches the routes box. Chrome includes it in the accessibility tree. |
| “Approvals and rejections, and requests to read history” (HTML 122). | C4:427. `src/deploydesk/app.py:319–345,363–389,407–430` (`approve_proposal`, `reject_proposal`, `get_proposal`). | `POST /proposals/{proposal_id}/approve` calls `approve`. `POST /proposals/{proposal_id}/reject` calls `reject`. `GET /proposals/{proposal_id}` calls `read` for state and history. |

## Arrow from the graph into approval

| Statement | Where it holds | Value on today's data |
| --- | --- | --- |
| Screen reader words “From the answer graph and answer checks” (HTML 124). | HTML 82, 124. C4:429. `site/css/parts.css:64–72`. | The source name matches the graph box. Chrome includes it in the accessibility tree. |
| “A ticket request to save” (HTML 124). | C4:429. `src/deploydesk/app.py:183–191` (`get_proposal_store`). `src/deploydesk/answer.py:776–791` (`_gate_node`). `src/deploydesk/proposals.py:143–199` (`PostgresProposalStore.create_pending`). | When the graph recognizes a request for a change, it asks the store to save a pending ticket request. |

## Approval and ticket action

| Statement | Where it holds | Value on today's data |
| --- | --- | --- |
| “Approval and ticket action” (HTML 127). | C4:419,452,457–458. `src/deploydesk/proposals.py:212–355` (`PostgresProposalStore.approve`, `reject`, `read`). | This code records decisions and returns the history. Approval also calls the ticket function. |
| psycopg (HTML 128). | `src/deploydesk/proposals.py:455–464` (`_connect`). | The code imports psycopg and uses `psycopg.connect` for ticket request storage. |
| A JSON template (HTML 128). | `src/deploydesk/tools.py:229–257,593–600` (`ticket_create`, `_load_ticket_template`). | The ticket function opens `data/fixtures/ticket-create.json` and loads its fixed fields. |
| Saves ticket requests, decisions and their history (HTML 129). | `src/deploydesk/proposals.py:172–199,235–263,297–315,343–355` (`PostgresProposalStore.create_pending`, `approve`, `reject`, `read`). `src/deploydesk/audit.py:52–111` (`append_proposal_created`, `append_proposal_event`). | Creation saves the request and its first history entry. Decision code updates the state and writes the next history entries. |
| Builds a ticket from the template only after approval (HTML 129). | `src/deploydesk/proposals.py:235–263` (`PostgresProposalStore.approve`). `src/deploydesk/tools.py:248–257,265–267,298–317` (`ticket_create`, `execute_write_tool`). | The store records approval before calling the ticket function in the same database transaction. The function assembles a sample ticket from the template and request. |

## Arrow into the model provider

| Statement | Where it holds | Value on today's data |
| --- | --- | --- |
| Screen reader words “From the model client” (HTML 139). | HTML 92, 139. C4:432. `site/css/parts.css:64–72`. | The source name matches the model client box. Chrome includes it in the accessibility tree. |
| “Prompts” (HTML 139). | C4:432. `src/deploydesk/llm.py:228–232,409–413` (`AnthropicLLMClient.generate`, `OpenAILLMClient.generate`). | The chosen SDK sends prompt text as a user message. |
| “over HTTPS” (HTML 139). | C4:432. `src/deploydesk/config.py:365–371,547–556,733–737` (`configured_answerer_llm_settings`, `configured_reviewer_llm_settings`, `_configured_optional_text`). `src/deploydesk/llm.py:153–170,332–351` (both client constructors). `tests/test_llm.py:459–525` (`test_openai_client_returns_text_and_counts_completion_tokens_once`). Installed Anthropic `_client.py:234–241` and OpenAI `_client.py:160–162` (both `__init__` methods). | **Doesn't hold** as a promise for every endpoint. Both SDKs default to HTTPS. DeployDesk passes a configured URL through to the SDK without requiring an HTTPS scheme. |

Proposed wording for HTML 139:

- “Prompts, over HTTPS by default”.

## Model provider

| Statement | Where it holds | Value on today's data |
| --- | --- | --- |
| “Outside the web service” (HTML 142). | C4:405–407,425,432. `src/deploydesk/llm.py:228–232,409–413` (`AnthropicLLMClient.generate`, `OpenAILLMClient.generate`). | The web service calls the provider's API through its SDK. |
| “Model provider” (HTML 143). | C4:425,432. `src/deploydesk/llm.py:474–520,587–588` (`build_llm_client`, both provider builders). | The provider handles the model request that the in-process client sends. |
| Anthropic by default (HTML 144). | `src/deploydesk/config.py:35,365–377,407–414,547–563,727–730` (`configured_answerer_llm_settings`, `configured_answerer_llm_provider`, `configured_reviewer_llm_settings`, `_configured_provider`). `src/deploydesk/llm.py:497–506,587` (`_build_anthropic_client`). | Anthropic is the default provider for either configured model. The answer model and the answer-review model each get their own settings. |
| Or an OpenAI-compatible API (HTML 144). | `src/deploydesk/llm.py:332–351,405–416,509–520` (`OpenAILLMClient.__init__`, `OpenAILLMClient.generate`, `_build_openai_client`). `src/deploydesk/config.py:371,556` (the two model settings functions). | The OpenAI SDK can send Chat Completions requests to the OpenAI endpoint or another URL that accepts that request format. |
| Drafts answers (HTML 145). | C4:425. `src/deploydesk/answer.py:940–958` (`_generate_node`). `src/deploydesk/request_calls.py:100–106` (`RequestCalls.generate`). | When a question reaches drafting, the answer model's provider returns the draft text. |
| Reviews them if answer review is on (HTML 145). | C4:425. `src/deploydesk/answer.py:1140–1176` (`_route_after_validate`, `_review_node`). `src/deploydesk/config.py:534–563` (`configured_reviewer_llm_settings`). `src/deploydesk/reviewer.py:107–133` (`review_answer`). | **Doesn't hold** if “Model provider” means the same provider for both calls, or the sentence promises review for every draft. Answer review uses its own configured provider and receives eligible drafts after checks. |

Proposed wording for HTML 145:

- “The answer model drafts answers. If answer review is on, the answer-review model reviews
  eligible drafts. Each model can use a different provider.”

## Arrow from policy search into the database

| Statement | Where it holds | Value on today's data |
| --- | --- | --- |
| Screen reader words “From policy search” (HTML 151). | HTML 112, 151. C4:434. `site/css/parts.css:64–72`. | The source name matches the policy search box. Chrome includes it in the accessibility tree. |
| “Chunks, read in SQL when PostgreSQL stores them” (HTML 151). | C4:434. `src/deploydesk/config.py:228–243` (`configured_vector_store`). `src/deploydesk/retrieve.py:203–209,227–230,323–331` (`_retrieve`, `_retrieve_from_store`, `_default_store`). `src/deploydesk/retrieval/pgvector_store.py:98–112` (`PgvectorVectorStore.query`). | `VECTOR_STORE` selects `chroma` or `pgvector` on the HTTP path. A direct Python caller may pass a store name. The pgvector adapter reads chunk rows with SQL `SELECT`. |
| SQL (HTML 151 and 152). | `src/deploydesk/retrieval/pgvector_store.py:98–112` (`PgvectorVectorStore.query`). `src/deploydesk/proposals.py:177–199,253–263,360–403` (`PostgresProposalStore.create_pending`, `approve`, `_fetch_proposal`, `_fetch_audit_events`). | Both database paths run SQL through their PostgreSQL connection. |

## Arrow from approval into the database

| Statement | Where it holds | Value on today's data |
| --- | --- | --- |
| Screen reader words “From approval and ticket action” (HTML 152). | HTML 127, 152. C4:433. `site/css/parts.css:64–72`. | The source name matches the approval box. Chrome includes it in the accessibility tree. |
| “Ticket requests, read and written in SQL” (HTML 152). | C4:433. `src/deploydesk/proposals.py:177–199,253–263,305–315,360–403` (`PostgresProposalStore.create_pending`, `approve`, `reject`, `_fetch_proposal`, `_fetch_audit_events`). | The code runs `INSERT` to save a ticket request, `UPDATE` for its state, and `SELECT` to read it and its history. |

## Application database

| Statement | Where it holds | Value on today's data |
| --- | --- | --- |
| “Outside the web service” (HTML 156). | C4:405–407,424. `docker-compose.yml:1–16`. Run guide:689–692,779–781. | The local PostgreSQL container runs separately from the web service. Cloud Run attaches Cloud SQL. |
| “Application database” (HTML 157). | C4:424. `src/deploydesk/app.py:183–202` (`get_proposal_store`, `get_governance_store`). | The HTTP routes use a PostgreSQL store for ticket requests and decisions. |
| PostgreSQL (HTML 158). | `docker-compose.yml:1–11`. `src/deploydesk/proposals.py:409–465` (`_ensure_governance_schema`, `_connect`). | The Compose service runs PostgreSQL. The code uses PostgreSQL tables for ticket requests and their history. |
| Optionally with pgvector (HTML 158). | `src/deploydesk/config.py:24,228–243` (`configured_vector_store`). `src/deploydesk/retrieval/pgvector_store.py:240–274` (`PgvectorVectorStore._ensure_schema`). | The PostgreSQL approval tables work independently of the search store choice. The pgvector search setup enables the vector extension. |
| Stores ticket requests, the decisions on them and their history (HTML 159). | `src/deploydesk/proposals.py:177–199,235–263,297–315,419–434` (`PostgresProposalStore.create_pending`, `approve`, `reject`, `_ensure_governance_schema`). `src/deploydesk/audit.py:28–49,82–111` (`ensure_audit_schema`, `append_proposal_event`). | The database holds the request and its current status, plus rows for the history of the request and decision. |
| Can store policy chunks (HTML 159). | `src/deploydesk/retrieval/pgvector_store.py:128–195,240–274` (`PgvectorVectorStore.replace_chunks`, `PgvectorVectorStore._ensure_schema`). | The pgvector adapter saves the chunk's text, vector and document fields in PostgreSQL. |
| For local runs, Docker Compose starts it (HTML 159). | `docker-compose.yml:1–16`. `Makefile:156,160–164`. Run guide:356–365,613–630. | Holds for the documented local PostgreSQL setup. The `docker compose up` command starts the `db` service. Local runs can also search Chroma without starting the database. |

## Testing note

| Statement | Where it holds | Value on today's data |
| --- | --- | --- |
| “Testing” (HTML 169). | HTML 168–175. Milestone:1050. | The note sits beneath the illustration. |
| pytest runs the tests (HTML 171). | `Makefile:2,126–127`. `pyproject.toml:44–57`. | `make test` runs pytest. Its configuration sets the test folders. |
| ruff lints the code (HTML 172). | `Makefile:187–188`. `pyproject.toml:59–69`. | `make lint` runs `ruff check .` with the stated rule groups. |
| mypy checks its types (HTML 173). | `Makefile:190–193`. `pyproject.toml:75–86`. | `make typecheck` runs mypy on the source, prompt loop and named tools. |

## Reasons

The page gives no reasons for the choices. It names what each part does and when it runs.

## Decisions

On 2026-12-03 Claude Code checked each finding against the page, its stylesheet and their
sources, and the person decided on each the same day. The page changed only in a comment, on
the same lines, so the HTML line numbers above still hold.

**Kept as they are,** at the person's choice: the three statements marked **Doesn't hold**.
- **HTML 114.** “Turns a question into numbers with the bge-small search model, …”. The code's
  default is the hash search model. Cloud Run, the recordings and the reference run used
  bge-small.
- **HTML 139.** “Prompts, over HTTPS”. Both SDKs use HTTPS unless a setting gives another address.
- **HTML 145.** “Drafts answers, and reviews them if answer review is on.” Only a draft that passes
  the checks reaches answer review.

**The picture's switch.** The should-fix at `built.css:21` said that two arrowheads disappear
when the picture is exactly 884 px wide. The break was larger. With the picture 884 px wide, in
a window 918 px wide, approval's sign was 77 px wide instead of 183.5 px. The arrow from the
answer graph into approval and the one from policy search to the database lost their lines and
heads. Half a pixel either side of the switch, signs were squeezed too, and with the text at
125% a window can give the picture such a width. Claude Code didn't add the proposed comment. A
container query on the `wiring` container now chooses the form, and
`dev/demo-site/checks/built.mjs` checks the picture at the switch and half a pixel either side
of it. Screenshots with the old and the new stylesheet matched at 320, 375, 768, 900, 916, 917,
919, 920, 960, 1024 and 1440 px, in both modes, but for pixels that differed by 1 in 255. See
LEARNINGS.md, 2026-12-03.

**The wording around the page.**
- Rewritten: the comments at `index.html:48`, `built.css:25`, `built.css:240` and
  `built.css:354`, and the milestone guide's line on the menu, which now names 320 px and 375 px.
- The brief: the person approved the proposed site map row on 2026-12-03, so the longer row in
  the finding wasn't used. The status line now gives the row's first date, 2026-12-02, and the
  date of its rewrite, 2026-12-03.
- Kept: `index.html:32`, which matches the comment on /testing/, accepted with T15. The milestone
  guide's line on the menu test, which already says that the test holds each page's menu to the
  home page's.

**Changed after Codex's two reviews of the fix, on 2026-12-04.** Neither found a blocker.
- The first review led to three changes:
  - the check counts the arrows' heads at the three widths, and a second plant,
    `plants/built-heads.css`, hides one head and fails it;
  - the check fails on a picture with no signs or no arrows, and on a sign with no width;
  - `docs/running.md` names the check and the line it prints.
- The second review led to three more:
  - a head counts only when it draws: its arrow's box is drawn, and the head has content and
    is visible;
  - the plant that hides a head must give only problems about heads;
  - the page, changed by a script in four ways, shows that each of the check's guards
    against measuring nothing works: no signs, no arrows, a sign with no width, and no
    container query.
- The nits of both reviews were made in this section, LEARNINGS.md, the milestone guide,
  `docs/running.md`, the check's comments, the plants' comments, `index.html:48` and
  `built.css:35`. Before they were written, 183.5 px and the narrow signs' widths were measured
  again.
- Not made:
  - "wide layout" and "narrow layout". The stylesheet, the check and the records say "form"
    throughout, so one comment with "layout" would give two terms for one thing.
  - Moving the reason to the top of the comment above the picture's rules. The comment
    introduces the two forms before it explains why the container query chooses them.
  - A count of heads for each arrow's box. The total count misses a lost head only when
    another head is added at the same time. A count for each box would write into the check
    which box draws which head in each form, so redrawing an arrow would break the check.
  - "Formula" for "sum" in the plant's comment. The records and the printed lines say "sum".

After these changes, the page's SHA-256 is
`f3d86c3350b8d6d5db14a4c7f26e81985c11f9b845e4d5ac5bbcd9c87797c601`, and the stylesheet's is
`9ecdab42c103aac56055d533bbfda95b8a3cd107fe443d6e1f95b1dd8069fd38`.
