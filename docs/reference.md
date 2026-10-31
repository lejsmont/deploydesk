# DeployDesk reference

This reference holds the settings, command descriptions and score explanations.
See [the run and test options](running.md) and [the prompt loop guide](prompt-loop.md)
for the steps to follow.

---

# Settings reference

Copy `.env.example` to `.env`, and fill in the placeholders. DeployDesk reads everything below
from the environment. No secret ever belongs in the source code.

| Setting | Needed when | What it does |
| --- | --- | --- |
| `DEPLOYDESK_LLM_MODEL` | you want answers from a real model | Model id sent to `LLM_PROVIDER` |
| `LLM_API_KEY` | you want answers from a real model | API key sent to the answer model. An older Anthropic judge model setup also uses it, but only when `JUDGE_API_KEY` is empty. |
| `LLM_PROVIDER` | optional; defaults to `anthropic` | Provider name: `anthropic` or `openai` |
| `LLM_BASE_URL` | optional | Address of a provider that accepts OpenAI's request format |
| `LLM_MAX_OUTPUT_TOKENS` | optional; defaults to `700` | Output limit for an ordinary answer. With the default retry limit, `1400` or more makes requests return HTTP 503, so also raise `LLM_TRUNCATION_MAX_OUTPUT_TOKENS` above this value. |
| `LLM_TRUNCATION_MAX_OUTPUT_TOKENS` | optional; defaults to `1400` | Output limit for the one repair call after a cut-off answer. It must be larger than `LLM_MAX_OUTPUT_TOKENS`. |
| `LLM_OUTPUT_TOKEN_PARAMETER` | optional; required for the `openai` provider | The request field that carries the answer's output limit to the provider |
| `LLM_TIMEOUT_SECONDS` | optional | Seconds that every model client waits with no network activity; default `30` |
| `LLM_CONNECT_TIMEOUT_SECONDS` | optional | Seconds that every model client waits to connect; default `5` |
| `REQUEST_DEADLINE_SECONDS` | optional | Default `120`. DeployDesk stops before a model call when the time spent, plus `LLM_TIMEOUT_SECONDS * (LLM_MAX_RETRIES + 1)`, is over this value. If that allowance alone is over it, the service rejects its settings with HTTP 503. |
| `LLM_MAX_RETRIES` | optional | Retries that the client library makes for each call, in every model client; default `1`. `0` switches retries off. |
| `LLM_EXTRA_PARAMS` | optional | JSON object added to the answer model's request. It can't replace the model, the prompt or the output limit. |
| `ANTHROPIC_API_KEY` | optional | Older name for the answer model's key. Used only if `LLM_API_KEY` is empty and `LLM_PROVIDER=anthropic`. |
| `API_KEY` | you use the HTTP endpoints | The secret that callers must send in the `X-API-Key` header |
| `VECTOR_STORE` | optional | `chroma` (local files, the default) or `pgvector` (Postgres) |
| `DATABASE_URL` | you use Postgres, or handle ticket requests | Postgres connection string |
| `EMBEDDINGS` | optional | Search mode: `hash` (the hash search model, fast and the default) or `local` (the bge-small search model) |
| `EMBEDDING_MODEL_CACHE` | optional | Folder for the downloaded search model; defaults to `.fastembed` |
| `IMPROVEMENT_LOOP_DIR` | optional | For the parked self-improvement loop only. Scratch `loop` folder, outside this repository, for `improvement_loop.improve`. The default is `improvement_loop/data/loop`. |
| `RETRIEVE_K` | optional | How many chunks DeployDesk reads for each question; defaults to `8`. Changing it changes the evidence that the answer model sees, so it changes the results. |
| `LOG_ANSWER_TEXT` | optional | Default `false`. Only `true` adds text to HTTP request logs: the full `question_text` and `answer_text`, the `passages` with their text, and the answer's `citations` and `confidence`. It also adds `tool_evidence`: each look-up's argument values, and the matching account record, read again when the request ends. Capital letters and spaces around `true` don't matter. Other values keep all of this out. Keep it off for real customer data. |
| `RATE_LIMIT_REQUESTS` | optional | Requests allowed per key in each window; defaults to `30` |
| `RATE_LIMIT_WINDOW_SECONDS` | optional | Length of that window; defaults to `60` seconds |
| `CATEGORY_NEWEST_RUN` | optional; used by `make category-rates` | The saved run behind the newest-run column. The Makefile names the default, a run with answer review off. |
| `EVAL_DATASET` | optional; used by `make eval-live` | Defaults to `evals/datasets/ring1_cases.jsonl`, which has an answer key. Use `evals/datasets/comparison_53.jsonl`, which has one too, for the loop's before-and-after runs. Use `evals/datasets/fresh_adjudication.jsonl` with `EVAL_ADJUDICATE=1` to collect answers without scores. |
| `EVAL_ADJUDICATE` | optional; shell or Make setting only | `0` by default. Set it to `1` to pass `--adjudicate` through `make eval-live`. Make doesn't read it from `.env`. |
| `LIVE_EVAL_INPUT_USD_PER_MTOK` | running `make eval-live` | Current input price, in dollars per million tokens |
| `LIVE_EVAL_OUTPUT_USD_PER_MTOK` | running `make eval-live` | Current output price, in dollars per million tokens |
| `JUDGE_MODEL` | running `python3 -m src.judge` | Model id used with `JUDGE_PROVIDER`. The judge model's provider and model id together must differ from the answer model's. The same provider with another model is allowed. |
| `JUDGE_PROVIDER` | optional; defaults to `anthropic` | Provider name for the offline judge model |
| `JUDGE_API_KEY` | optional for the older Anthropic setup; required for another judge model provider | API key sent only to the judge model's provider |
| `JUDGE_BASE_URL` | optional | Address of a judge model provider that accepts OpenAI's request format |
| `JUDGE_MAX_OUTPUT_TOKENS` | optional; defaults to `2000` | Output limit for the judge model's verdict |
| `JUDGE_OUTPUT_TOKEN_PARAMETER` | optional; required for the `openai` provider | The request field that carries the judge model's output limit |
| `JUDGE_EXTRA_PARAMS` | optional | JSON object added to the judge model's request. It can't replace the model, the prompt or the output limit. |
| `JUDGE_INPUT_USD_PER_MTOK` | running `python3 -m src.judge` | Current input price, in dollars per million tokens |
| `JUDGE_OUTPUT_USD_PER_MTOK` | running `python3 -m src.judge` | Current output price, in dollars per million tokens |
| `PROPOSER_PROVIDER` | optional; defaults to `anthropic`, the only provider `make loop-propose` supports | Provider name for the proposer model, which suggests edits to DeployDesk's prompt files |
| `PROPOSER_MODEL` | running `make loop-propose` | Model id used with `PROPOSER_PROVIDER` |
| `PROPOSER_API_KEY` | optional | API key sent only to the proposer model's provider. When it is empty, the proposer model uses `LLM_API_KEY`, then `ANTHROPIC_API_KEY`. |
| `PROPOSER_INPUT_USD_PER_MTOK` | running `make loop-propose` | Current input price, in dollars per million tokens |
| `PROPOSER_OUTPUT_USD_PER_MTOK` | running `make loop-propose` | Current output price, in dollars per million tokens |
| `READER_TEST_MODEL` | optional; defaults to `claude-haiku-5-5` | The model that `make reader-test` sends a passage to |
| `READER_TEST_API_KEY` | optional | API key for `make reader-test`. When it is empty, the command uses `ANTHROPIC_API_KEY`. |
| `READER_TEST_INPUT_USD_PER_MTOK` | running `make reader-test` | Current input price, in dollars per million tokens |
| `READER_TEST_OUTPUT_USD_PER_MTOK` | running `make reader-test` | Current output price, in dollars per million tokens |
| `REVIEWER_MODEL` | optional; blank by default | Model id for answer review, after the code checks. When it is blank, checked drafts go out without a review call. |
| `REVIEWER_PROVIDER` | optional; defaults to `anthropic` | Provider name for review calls |
| `REVIEWER_API_KEY` | optional; required when `REVIEWER_MODEL` is set | Key sent only to the answer-review model. It never falls back to the answer model's key or the judge model's key. |
| `REVIEWER_BASE_URL` | optional | Address of a reviewer provider that accepts OpenAI's request format |
| `REVIEWER_MAX_OUTPUT_TOKENS` | optional; defaults to `2000` | Output limit for the answer-review model's JSON reply. It is separate from the answer's output limit. |
| `REVIEWER_OUTPUT_TOKEN_PARAMETER` | optional; required for the `openai` provider | The request field that carries the answer-review model's output limit |
| `REVIEWER_EXTRA_PARAMS` | optional | JSON object added to the answer-review model's request. It can't replace the model, the prompt or the output limit. |
| `REVIEWER_MAX_CRITIQUE_CHARS` | optional; defaults to `4000` | Keeps only the start of a longer critique. The returned review fields and the log record the cut, and the original length in characters. Must be a whole number above zero. |
| `PORT` | optional | Port that the container listens on; defaults to `8080` |

Every model client, including the offline judge model and the summary writer, applies the network wait
limits. DeployDesk checks the request deadline before every draft, repair and review call. It doesn't
cancel the client library's retries, or a tool that is running. So it doesn't guarantee that
every request returns within 120 seconds. A Cloud Run timeout can return an HTTP timeout
instead of an answer.

HTTP request logs and saved scoring traces include `model_calls`, with separate `draft`, `repair`
and `review` totals. `application_calls` counts the calls that DeployDesk makes to models.
`transport_attempts` counts the HTTP sends, including the client library's retries. Token totals
include only the usage that the provider reported, so read `unknown_usage_calls` next to them. An
older trace has `model_calls=null`, which doesn't mean zero cost. By default, an answer can take
at most three drafts and three repairs, unless an earlier time check stops it.

When the provider cuts off a reply, DeployDesk tries once more with a larger output limit. That
retry uses the repair call that the answer already has, and asks the same full question again.
Ordinary replies keep their usual limit. If the larger reply is also cut off, the question goes
to a billing specialist. DeployDesk tells the caller that the answer was too long to return in full. The
recorded reason is `answer_truncated`. A finished output that can't be used keeps
`parse_budget_exhausted`.

Each of the three totals carries `expanded_reply_calls`, which counts the larger retries,
including failed ones. Older totals carry `null`. A larger output limit can add tokens and time
without adding calls. A model adapter is the code that sends requests to one provider. Python callers that supply their
own adapter must also set the retry limit above that adapter's ordinary limit. Invalid settings raise `ValueError`, before any search
or model call starts.

## Optional answer review

A second model, the answer-review model, can read a checked answer, with the question, the retrieved policy
text and the account look-up results. It can accept the answer, ask for one revision, or ask for
more evidence. At most two review calls run for one question. A revision uses one of the existing
draft attempts, and another evidence search uses one of the existing look-ups. Handoffs that code
decides don't call the answer-review model.

If the answer-review model is unavailable, the checked answer still goes out. The trace records that review
was skipped, and why; it never records a failed call as an acceptance. If the second review
fails, DeployDesk returns the checked revision, marked as not reviewed. The request log carries
the same result, without copying the provider's error message. If the request deadline leaves
too little time for another model call, the trace sets `review_skipped` and
`review_failure_reason=request_deadline_exhausted`, and counts no review call.
[The `review` step in ARCHITECTURE](ARCHITECTURE.md#review-optional-answer-review) explains
the trace fields for failed and skipped reviews.

Answer review is off by default. With the one setup tried so far, the saved before-and-after
comparison found too little gain for the extra calls, time and token cost.
[The README](../README.md#what-the-numbers-taught-me) explains what that setup does and doesn't
show. Set `REVIEWER_MODEL` and the matching reviewer key to repeat that experiment with another
answer-review model or output limit, or to read individual critiques.

## The two search modes

`EMBEDDINGS` sets how DeployDesk turns documents into numbers for the search. These numbers are
called embeddings.

- **`hash`** (default): a simple, fast stand-in. It downloads nothing, gives the same result every
  time, and is what the automated tests use.
- **`local`**: the bge-small search model, `BAAI/bge-small-en-v1.5`. It is small, runs on your
  computer's processor, and matches meaning, not just shared words.

`hash` is the default, so everything in this guide works without extra setup. You need the steps
below only for better search, or for the real-model scoring run, which requires `local`.

**Nothing extra to install.** The library that runs the search model, `fastembed`, is already a
normal dependency. So `python3 -m pip install -e ".[dev]"` installs it.

**Step 1.** Set `EMBEDDINGS=local` in your `.env` file, or put it in front of each command, as
below.

**Step 2.** Load your documents again, which also downloads the model. Loading again is
required; the note below explains why:

```bash
# Load the documents with the bge-small search model, which downloads it on first use
EMBEDDINGS=local python3 -m src.ingest
```

The first run downloads `BAAI/bge-small-en-v1.5`, about 65 MB, into a `.fastembed` folder. To use
another folder, set `EMBEDDING_MODEL_CACHE`. The load also puts the checked-in model-written
summary before each chunk in the local index. Add `--no-chunk-summaries` when you need only the
original policy text.

**Step 3.** Check that the model arrived:

```bash
# Show the size of the downloaded model's folder
du -sh .fastembed
```

A size in the tens of megabytes means that you're set. After this, search runs offline. A command
that calls the answer model still needs the internet.

**Step 4.** Use it. If you didn't put `EMBEDDINGS=local` in `.env`, put it in front of each
command:

```bash
# Ask a question with the bge-small search model
EMBEDDINGS=local python3 -m src.cli "Can I get a refund after 40 days on a renewal?"
# Score DeployDesk with the bge-small search model and the stand-in answer model
EMBEDDINGS=local python3 -m src.eval --runner product_mock
```

Two things to know:

- Loading documents is the only step allowed to download the model. If the model is missing when
  you just ask questions, you get a clear error. You never get a surprise download in the middle
  of a request.
- Switching between `hash` and `local` means loading the documents again. The two modes make
  numbers of different shapes, and the stored index remembers which shape it holds. A mismatch
  stops with a clear error, instead of quietly returning bad results.

More on this choice: [ADR-0008](adr/0008-local-embedding-model.md).

## Using one-line chunk summaries

By default, Chroma and PostgreSQL loads with `EMBEDDINGS=local` put the checked line from
`data/chunk-summaries.jsonl` before each policy chunk. Loads in `hash` mode stay plain, unless a
person passes a summary file. The checked-in file says `claude-haiku-4-5-20251001` wrote these lines. Its first record is the source of truth for the exact model and the UTC date.
[ADR-0019](adr/0019-chunk-summary-retrieval.md) records the decision to adopt the summaries.
[ADR-0020](adr/0020-postgresql-summary-load-record.md) records how PostgreSQL saves the matching
load details. The measured evidence stays under `evals/reports/` and `evals/rag-optimization/`.

That measured evidence doesn't prove that summaries improve every set of documents. It covers one small,
made-up set of documents, one search model, and summaries that one model wrote on one day.
Different summary lines can rank chunks differently. Writing new lines calls a paid model.
Loading and scoring the checked-in lines makes no paid call to a language model.

**You need:** Python 3.12 or newer, `pip`, and the bge-small search model, to load and score the
checked-in lines. Loading or scoring them needs no model provider's API key, and no Docker or
database. Install the project and download the search model with steps 1 to 3 of test option 4
above. Writing new lines is separate: steps 1 to 3 below also need a model id and an API key from
a supported provider.

**Step 1.** Set `DEPLOYDESK_LLM_MODEL` and `LLM_API_KEY`, in `.env` or in your shell. The writer
uses the same settings as a live answer. It saves only the model name, never the key.

**Step 2.** Before you approve the paid calls, count them:

```bash
# Count the paid calls needed, without calling any model
python3 -m src.summarize_chunks --count
```

Normally, the command makes one call per current chunk. Each call gets the whole source document,
plus the chunk. A cut-off reply gets one retry at `LLM_TRUNCATION_MAX_OUTPUT_TOKENS`, which must
be larger than the adapter's ordinary output limit. The count command prints both the normal
count and the most with retries. It reads no keys and calls no model.

**Step 3. This command costs money, so a person must choose to run it.** Write the lines:

```bash
# Write a summary line for every chunk; this costs money
python3 -m src.summarize_chunks --confirm-paid-api
```

Without `--confirm-paid-api`, the command stops before it reads the key or creates a model
client. It writes `data/chunk-summaries.jsonl`. The first record names the model, the UTC date,
and a SHA-256 of all the document names and text given to the writer. Each later record holds one
document id, one chunk id, one summary line, and a SHA-256 of the chunk text that it describes.

After each successful call, the command saves a `.partial` file next to the output. If a later
call fails, run the same command again. It checks the model and the hash of all the documents,
before it skips the calls already done. Editing even a paragraph without a summary stops the
restart. The writer replaces the final JSONL file only when every chunk has a summary. If the larger
retry is also cut off or fails, the run stops, and keeps the finished chunks in the `.partial`
file. It never saves a partial reply as a finished summary.

**Step 4.** Load the adopted lines into either store:

```bash
# Load the documents with the adopted summary lines
EMBEDDINGS=local python3 -m src.ingest
# Score the index that is already loaded, and save a report
EMBEDDINGS=local python3 -m src.eval --use-loaded-index --report
```

For PostgreSQL, use the same two commands with its connection string:

```bash
# Load the documents into PostgreSQL with the adopted summary lines
EMBEDDINGS=local VECTOR_STORE=pgvector DATABASE_URL=<your-postgres-url> python3 -m src.ingest
# Score the PostgreSQL index that is already loaded, and save a report
EMBEDDINGS=local VECTOR_STORE=pgvector DATABASE_URL=<your-postgres-url> python3 -m src.eval --use-loaded-index --report
```

For a local PostgreSQL database, start the `db` Compose service, as in
[the PostgreSQL run steps](running.md#2b-with-postgres-the-same-setup-the-cloud-version-uses). Then use
`postgresql://deploydesk:deploydesk@localhost:5432/deploydesk` in place of `<your-postgres-url>`.

Loading checks that the file covers every current chunk once, and that every text hash still
matches. A valid line goes before its chunk, for both the meaning search and the word ranking.
The load record and the report name the file and its SHA-256. The scoring option scores the store
already on disk. It first checks that the store's saved search mode and model match the current
settings. A missing or different load record stops it before any search.

**Step 5.** When you need the old input for a comparison, load plain chunks:

```bash
# Load the documents without summary lines
EMBEDDINGS=local python3 -m src.ingest --no-chunk-summaries
```

To test another complete summary file instead, use:

```bash
# Load the documents with another summary file
EMBEDDINGS=local python3 -m src.ingest --chunk-summaries <path>
```

With `EMBEDDINGS=local`, both Chroma and PostgreSQL use the adopted summary file unless you pass
`--no-chunk-summaries`. In hash mode, leaving out the summary option keeps chunks plain. You can
pass `--chunk-summaries <path>` to either store, for a separate comparison. Each finished load
records the load's name, any summary file and its SHA-256, the search model, and the time. Chroma
keeps its record next to the index. PostgreSQL keeps one row in its database. `--use-loaded-index`
checks either record before it scores the store.

**Step 6.** For another comparison, load each input in turn. After each load, run
`python3 -m src.eval --use-loaded-index --report`. Open the two Markdown files under
`evals/reports/` named with the UTC time. Compare each question's mean rank of the
wanted chunk; lower is better.

If the earlier report's matching JSONL file is there, the later report also counts the questions
that got better, stayed level or got worse. It names the largest move each way. It also lists
wanted chunks in the last two answer places, or outside the answer window. Check that neither
runner's handoff precision, the share of its handoffs that the answer key calls for, changes. The matching JSONL files under `evals/results/` keep each question's
ranks, and the exact retrieved text that the answer model saw. The judge model and the label
worksheet use that saved text, including summary lines. Git ignores those result files.

---

# What the commands do

A quick reference for the main commands in this guide.

| Command | What it does |
| --- | --- |
| `python3 -m src.review_sheet --results <path> [--output <html>] [--judge <path>] [--decisions <path>]` | Makes a self-contained offline review sheet from saved answers. Your judgments export to a separate JSONL file, checked by hash, that no scorer reads. Calls no model. |
| `python3 -m src.summarize_chunks --count` | Counts the paid calls needed to write one line per current chunk. Calls no model. |
| `python3 -m src.summarize_chunks --confirm-paid-api` | A paid command, run only by a person, that writes the checked chunk-summary file. |
| `python3 -m src.ingest` | Deletes and refills the search store. Chroma and PostgreSQL with `EMBEDDINGS=local` use the adopted summary file by default; hash mode stays plain. Add `--no-chunk-summaries` for plain chunks, or `--chunk-summaries <path>` for another complete file. |
| `python3 -m src.governance` | Creates or updates the database tables for ticket requests and their history. Run it before you use approvals. Safe to run again. |
| `make mcp` | Starts the local MCP server, over standard input and output. The MCP client sends its messages on standard input. |
| `make lock` | Refreshes the Python dependency lock file after a dependency change. |
| `make lock-check` | Fails when `uv.lock` no longer matches `pyproject.toml`. |
| `make test-mcp` | Checks the MCP tool list, the tool calls, their failure reasons, and a real launch, without opening a network port. |
| `uvicorn src.app:app --reload` | Starts the HTTP server on port 8000 |
| `python3 -m src.cli "<question>"` | Asks one question, and prints the answer, the citations and the trace |
| `python3 -m src.cli --approve <id> --actor <name>` | Approves a saved ticket request, and runs its action once |
| `python3 -m src.cli --reject <id> --actor <name>` | Rejects a saved ticket request. Its action never runs. |
| `python3 -m src.eval --runner product_mock` | Scores DeployDesk on every question in `evals/datasets/ring1_cases.jsonl`, with a stand-in answer model |
| `python3 -m src.eval --report` | Scores DeployDesk and the offline fallback on every question. Saves a Markdown report named with the UTC time, and a JSONL record per question in `evals/results/` |
| `python3 -m src.eval --use-loaded-index --report` | Checks and scores the index already on disk, and reports its load file and hash, without replacing the index first. |
| `python3 -m improvement_loop.diagnose --results <path> --judge <path> --runner <name> --report` | Sorts saved scoring failures into classes, from the trace, the code checks and the saved judge model verdicts. Calls no model. Use `--runner` only for a result file with more than one runner. |
| `python3 -m improvement_loop.improve scan --results <path> --judge <path>` | Writes one YAML worksheet and diagnosis rows from saved scoring and judge model results. Calls no model. |
| `python3 -m improvement_loop.improve decide` | Reads one finished YAML worksheet, and records dated recommendation decisions. |
| `python3 -m improvement_loop.improve plan --case <case-id> --kind <kind> --proposed-change "<text>" --implementer-prompt "<text>" --expected-metric <name> --expected-effect increase\|decrease` | Saves a planner's plan, in words only, for an approved recommendation. Then records its planned event. |
| `python3 -m improvement_loop.improve approve-plan --case <case-id> --decision approved\|rejected [--comment "<text>"]` | Records a person's approval or rejection of the latest plan. A rejection needs a comment. |
| `python3 -m improvement_loop.improve brief --case <case-id>` | From a clean `master`, creates and switches to `fix/<case-id>`. Then writes the approved prompt and the saved failure for the implementer. |
| `python3 -m improvement_loop.improve ingest --case <case-id>` | Checks the returned branch diff, and saves its patch and check result as an implemented event. Doesn't commit or merge it. |
| `python3 -m improvement_loop.improve measure --case <case-id> --before <path> --after <path>` | Compares two saved full comparison runs. Records all six before-and-after rates and the changed cases, and prints the free regression result. |
| `python3 -m improvement_loop.improve replan --case <case-id> --kind <kind> --proposed-change "<text>" --implementer-prompt "<text>" --expected-metric <name> --expected-effect increase\|decrease` | Saves a new plan from the planner, after a person sends a measured case back. |
| `python3 -m improvement_loop.improve close --case <case-id> --reviewer-answer-requirement "<sentence>" [--after-judge <path>]` | Adds a code-check case to the regression file. Or finishes an answer-meaning case, after the paid judge model confirms the required sentence and both support verdicts. |
| `python3 -m improvement_loop.improve next` | Lists every open case, who must act, and the next command. |
| `python3 -m improvement_loop.improve regression` | Runs the closed regression cases with the free stand-in answerer, which uses the answer key. Fails when any case fails. |
| `python3 -m improvement_loop.improve view` | Rebuilds the per-case JSONL and Markdown views from `improvement_loop/data/loop/events.jsonl`. |
| `make loop-check` | Lists the prompt loop's settings, and fails when a required one is missing. Calls no model. |
| `make loop-split SEED=<number>` | Splits the new questions into the prompt loop's working and held-out sets, once. Refuses when they exist. Calls no model. |
| `make loop-answer` | Prints the cost of answering `loop_working` 3 times. With `CONFIRM=1`, answers it with the paid answer model. `SET` and `REPEAT` change the set and the count. |
| `make loop-read-logs SOURCE=docker` | Turns the request log lines of the Docker container `deploydesk` into saved answers. `SOURCE=cloudrun SINCE=<date>` reads Cloud Run instead, a path no test has run against real Cloud Logging yet. Calls no model. |
| `make loop-send SOURCE=docker` | Prints the cost of sending `loop_working` to the Docker container. With `CONFIRM=1`, sends each question and keeps a receipt. `SOURCE=cloudrun` sends to Cloud Run instead, a path no test has run against a real service yet. |
| `make loop-history` | Lists the changes to DeployDesk's prompt files, newest first, from `prompt_loop/data/history.jsonl`. Changes nothing. |
| `make loop-record-edit FILE=<file> REASON="<why>"` | Records a hand edit to one of DeployDesk's prompt files in the history, and rewrites the prompt snapshots. |
| `make loop-revert CHANGE=<id> REASON="<why>"` | Writes back the old text of an accepted change or a recorded hand edit, records it, and rewrites the prompt snapshots. |
| `make loop-deployed REVISION=<name>` | Records your commit at `HEAD`, the Cloud Run revision name you give, and the changes accepted since the last deploy row. Refuses while a prompt file or the history file has uncommitted changes. |
| `make loop-judge` | Prints the cost of grading the newest saved answers. With `CONFIRM=1`, the judge model grades each answer, and the command saves the verdicts. |
| `make loop-group` | Groups the failures in the newest verdicts file by kind and topic, and saves the groups beside it. Leaves out held-out questions, answers from older prompts or another answer model, and handoffs that code made. Calls no model. |
| `make loop-review` | Starts the review pages on `127.0.0.1`, with a new token in the address, and opens one in your browser. Opens page 1, or page 2 once `make loop-propose` has recorded an outcome. Groups the newest verdicts file first if needed. Saves each choice in the history file. Calls no model. |
| `make loop-propose` | Prints the cost of asking the proposer model for prompt edits. With `CONFIRM=1`, sends each group with a failure marked real and no usable reply yet, and records each checked prompt edit in the history file. |
| `make loop-retest` | Prints the cost of retesting the next approved prompt edit. With `CONFIRM=1`, answers its target questions and the 6 held-out questions without and with the prompt edit, for the judge model to grade. Answers the frozen 53 eval questions too, for code checks to score. Applies the rule, and records the result in the history file. Refuses while `git status` shows a change. |
| `make loop-result` | Starts page 3 on `127.0.0.1`, for the retest waiting for a decision. Saves accept, reject or keep in the history file; reject and keep put the old text back. Calls no model. |
| `make loop-next` | Prints where the prompt loop stands and the next command. Calls no model and changes nothing. |
| `make check` | Lock-file check, lint, type checks and diagrams. Runs the tests for DeployDesk and the prompt loop, including figures and links, with the `Makefile`'s coverage floor. Runs no code from the parked self-improvement loop. |
| `make secrets-scan` | Uses gitleaks to check every commit on the local branches and tags. GitHub Actions runs it on every push and pull request. |
| `make history-scan` | Lists committed `.env*` and `*.log` paths, stored files over 1 MB, and `evals/results/` paths. Then runs the secret scan. |
| `make review-scan` | Prints unused code, similar code, unrun code lines, sentences over 25 words, and likely passives. A person decides which suggestions need changes. |
| `make reader-test TEST=<folder>` | Prints the cost of sending `passage.md` and `questions.md` from `dev/reader-tests/<folder>/` to a small model. With `CONFIRM=1`, sends them and saves the reply as `reply.md`. Costs money only with `CONFIRM=1`. |
| `make record-prompts` | Rewrites `tests/prompt_snapshots.jsonl`, the saved prompt text, for review, after a prompt change that you intend. |
| `make diagrams` | Checks the Mermaid diagrams in tracked Markdown and `.mmd` files. |
| `make improvement-check` | Parked: CI no longer runs it, and no test keeps it passing. The self-improvement loop's own check: lint, type checks, one run of the loop's tests with at least 99% source coverage, and the closed regression cases |
| `make test-pgvector` | Integration tests against a real Postgres container |
| `make eval-live` | Scores question sets that have an answer key, with a real model. Or, with `EVAL_ADJUDICATE=1`, collects answers without scores for `fresh_adjudication.jsonl`. Saves the Markdown report and the per-question JSONL evidence. Costs money; only a person runs it. |

---

# Reading the scores

## What each scored run can tell you

The quality-score test options above run these three runners on
[`evals/datasets/ring1_cases.jsonl`](../evals/datasets/ring1_cases.jsonl). Test option 3a runs
`product_mock`, and 3b adds `baseline_extract`. Test option 4 runs `product_live`.

- **`product_mock`**: DeployDesk itself, with a stand-in answer model. It shows that the machinery
  works: search, citations, tool calls, handoffs, output format and traces. It is **not** a claim
  about how good a real model's answers are. This is the row that the automated check uses.
- **`product_live`**: DeployDesk with a real model. It is evidence from one paid run, and never
  the gate that every change must pass.
- **`baseline_extract`**: the offline fallback, which copies sentences out of the documents, with
  no loop around it. It is the comparison that shows what the loop adds.

The question set includes hard questions on purpose. Some ask about a policy that a newer one
replaced. Some meet near-miss documents, which look relevant but aren't. Others carry text, in the
question or in a document, that tries to take over DeployDesk's instructions.

## Measuring the deployed service yourself

Send the same `/query` request 20 or more times with `curl --write-out '%{time_total}'`. Throw
the first result away, because it also pays for the service starting up, and take the median.
For cost, read the batch's input and output token totals from the provider's usage page. Multiply
each total by its price, add the two costs, and divide by the number of requests.

Cloud Run's computing cost is small next to the model tokens. The Cloud SQL instance costs a fixed
amount per hour while it runs, so stop it when you don't use it. Track its cost separately,
instead of adding it to a cost per question.

`make test-pgvector` runs that search comparison with `EMBEDDINGS=local`, the same search mode and
summary file that the Cloud Run deployment now uses. It runs against a local database. So it
still doesn't check the built image, the readiness check that the service answers, or Cloud Run
itself.
