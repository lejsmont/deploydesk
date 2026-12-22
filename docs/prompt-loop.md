# Using the prompt loop

This guide holds the steps for improving DeployDesk's prompt files with the prompt loop.
DeployDesk is the system in this repository that answers billing questions for support agents.
See [the run and test options](running.md), [the settings, commands and scores](reference.md),
and [the parked self-improvement loop guide](improvement-loop.md).

## Improve the prompts

The answer model is the language model that drafts each answer. Its replies follow DeployDesk's prompt
files: written instructions in `src/deploydesk/prompts/`. The prompt loop improves DeployDesk's
answers by editing those prompt files, and nothing else. There are four prompt files:

- `answer_draft.txt`, `answer_repair.txt` and `answer_revision.txt` - tell the answer model how to
  write an answer.
- `reviewer.txt` - tells the answer-review model how to check a draft. Answer review is an optional
  step, and the loop measures answers with it off.

A prompt edit replaces one exact piece of text in one of those files. Two more language models do
the rest of the model work:

- the **judge model** grades saved answers, and finds the failures;
- the **proposer model** suggests prompt edits for the failures.

You decide at three points, on review pages that open in your browser:

- whether each failure is real;
- whether each prompt edit is right;
- whether to keep each prompt edit after its retest.

[ADR-0043](adr/0043-park-coding-agent-loop-and-improve-prompts.md) explains the loop's design.

**Where the questions come from.** In production, the questions would be customers' questions,
read with their answers from the service's request log. This repository has no customers. So the
loop sends the 18 questions in `evals/datasets/fresh_adjudication.jsonl` to the service, as a
support agent would. A support agent is the person who asks DeployDesk a customer's question.
From the log on, the loop works as it would in production. A question you type into the service
yourself joins the pass too.

Here is one pass, as an example:

1. DeployDesk answers the 18 questions. The judge model finds that it handed off a question it
   could have answered. A **handoff** is DeployDesk saying that a billing specialist must answer
   instead of the answer model.
2. On page 1, you mark that failure real.
3. The loop draws 6 held-out questions from the questions the judge model passed. The proposer
   model never sees them.
4. The proposer model suggests one prompt edit: a sentence added to `answer_draft.txt`. On page 2,
   you approve it.
5. The retest answers three groups of questions, without and with that sentence:
   - the target question, to check that the prompt edit fixes its failure;
   - the 6 held-out questions, which the proposer model never sees. The judge model grades their
     answers, so it can catch a statement that the chunks don't support.
   - the frozen 53 eval questions in `golden_53.jsonl`, a question set that never changes.
     Code checks, with no model, score each answer. Most of them compare it with the
     question's answer key: what a good answer must do. So they can catch a changed handoff,
     citation or account look-up that the judge model misses.

   So the two groups catch different mistakes.
   [Retest an approved prompt edit](#retest-an-approved-prompt-edit) says more.
6. On page 3, you accept or reject the prompt edit. Either way, the history file,
   `prompt_loop/data/history.jsonl`, records it.

**The steps, in order.** At any point, `make loop-next` prints where the loop stands and the next
command.

| Step | Command | Who acts | Costs money |
| --- | --- | --- | --- |
| [Check your settings](#check-your-settings) | `make loop-check` | you | no |
| [Collect answers](#collect-answers) | `make loop-answer`, or `make loop-send` then `make loop-read-logs` | the answer model | yes, except reading logs |
| [Grade the answers](#grade-the-answers) | `make loop-judge` | the judge model | yes |
| [Mark which failures are real](#mark-which-failures-are-real), on page 1 | `make loop-review` | you | no |
| [Draw the held-out questions](#draw-the-held-out-questions) | `make loop-split SEED=<number>` | you | no |
| [Ask for prompt edits](#ask-for-prompt-edits) | `make loop-propose` | the proposer model | yes |
| [Decide on each prompt edit](#decide-on-each-prompt-edit), on page 2 | `make loop-review` | you | no |
| [Retest an approved prompt edit](#retest-an-approved-prompt-edit) | `make loop-retest` | the answer model and the judge model | yes |
| [Keep or reject the prompt edit](#keep-or-reject-the-prompt-edit), on page 3 | `make loop-result` | you | no |

`make loop-review` groups the failures before page 1 opens, if no earlier run grouped them. To see
the groups first, run [`make loop-group`](#group-the-failures).
[The history of prompt changes](#the-history-of-prompt-changes) covers four more commands. They
list the changes, record a change you made by hand, undo a change, and record a deploy.

**Reading what a command prints.** This guide quotes the lines each command prints. Two more kinds
of line can appear around them:

- When a command fails, `make` adds its own line after the command's output, such as
  `make: *** [Makefile:50: loop-check] Error 1`, and exits with status 2. In this guide, "the last
  line" means the command's own last line, just before `make`'s line.
- Some refusals and stops first print a short event name, such as `loop_split_refused`. The line
  this guide quotes comes after it.

**What a pass costs.** Four steps call a model and cost money. Each prints its estimate first, and
calls a model only when you add `CONFIRM=1`. Every other step calls no model.
The paid calls in one pass are:

- **Collect answers:** 54 answers with `make loop-answer`, 3 for each of the 18 questions. Sending
  the questions to the service gives 18 answers, one for each. One answer can take more than one
  answer model call.
- **Grade the answers:** one judge model verdict for each answer. A reply that isn't a usable
  verdict gets one repair call.
- **Ask for prompt edits:** one proposer model call for each group with a failure you marked real. A
  reply it can't read adds one repair call.
- **Retest an approved prompt edit:** for a prompt edit with 2 target questions, it makes 48 answers
  and 48 verdicts. It also answers each of the frozen 53 eval questions twice, without and with the
  prompt edit: 106 answers. It skips the first 53 answers when it can reuse a saved run. Each of
  those questions that starts failing adds one more answer.

The estimates use the prices in your settings. The answer model and judge model estimates also use
average token counts from earlier paid runs. The reports in `evals/reports/` that `LEARNINGS.md`
links record what those runs cost.

**Commit as you go.** Pages 1, 2 and 3, `make loop-split` and `make loop-propose` save rows in the
history file. When you stop a page's server with Ctrl+C, its terminal prints the git commands that
commit what it saved. The two commands print them when they finish. Run them before the next
step. The retest refuses to start until you commit them.

### Check your settings

Each paid step reads its model, its key and its prices from your settings. `make loop-check` lists
the settings those steps need, and says whether each one is ready. It calls no model, sends nothing
over the network, and costs nothing.

**Before you start:**

- Install the project and its development tools, as in steps 1 to 3 of
  [test option 1](running.md#test-option-1--the-standard-check). The loop's commands need the
  project installed. The retest runs `make check`, which also needs the diagram checker and
  Chrome. Its step 3 shows that `make check` passes before you change anything.
- Don't skip the diagram checker and Chrome. The retest pays for its answers without the prompt
  edit before it runs `make check`. If `make check` then fails, the verdict is "failed", and page 3
  can only reject the prompt edit.
- The settings live in `.env`, in the repository's top folder. If you have no `.env` yet, create
  it as in step 1 of [option 3](running.md#option-3--run-it-in-docker). Then add the settings
  below.

```bash
# List the prompt loop's settings, and say which ones are missing
make loop-check
```

- **What it prints:** one line for each setting, then a last line. Each line gives the setting's
  name, its state, what it is for, and the commands that need it. For example:
  `JUDGE_MODEL: missing — judge model name; needed by loop-judge, loop-retest.`
- **The 15 required settings,** five for each model:
  - the answer model: `LLM_PROVIDER`, `DEPLOYDESK_LLM_MODEL`, `LLM_API_KEY`, and its two prices,
    `LIVE_EVAL_INPUT_USD_PER_MTOK` and `LIVE_EVAL_OUTPUT_USD_PER_MTOK`;
  - the judge model: `JUDGE_PROVIDER`, `JUDGE_MODEL`, `JUDGE_API_KEY`, `JUDGE_INPUT_USD_PER_MTOK`
    and `JUDGE_OUTPUT_USD_PER_MTOK`;
  - the proposer model: `PROPOSER_PROVIDER`, `PROPOSER_MODEL`, `PROPOSER_API_KEY`,
    `PROPOSER_INPUT_USD_PER_MTOK` and `PROPOSER_OUTPUT_USD_PER_MTOK`.
- **Defaults:** a blank provider means `anthropic`, and its line says `anthropic (default)`. A
  blank judge model or proposer model key falls back to `LLM_API_KEY`, then to
  `ANTHROPIC_API_KEY`, when that model's provider is `anthropic`.
- **Three more lines,** `docker`, `gcloud` and `API_KEY`, never make the command fail. Only sending
  questions to the service and reading its logs need them.
  [Option 3's settings file](running.md#option-3--run-it-in-docker) holds a placeholder `API_KEY`,
  which shows as `still the example value from .env.example`. Replace it with a string you make
  up.
- **Where the values come from:** `.env` and your shell. When both set the same setting, the shell
  wins, even with a blank value. The command never prints a key.
- **What it doesn't check:**
  - that `REVIEWER_MODEL` is blank. `make loop-answer` and `make loop-retest` refuse to start
    while answer review is on;
  - that the judge model differs from the answer model. `make loop-judge` refuses to start if
    they match.
- **Success:** the last line says `All required settings are set.`
- **If it fails:** the last line says how many required settings are missing. Each missing
  setting's line shows one of these states:
  - `missing`;
  - `missing or not a positive number`, for a price;
  - `still the example value from .env.example`.

  Fill each one in `.env`, then run `make loop-check` again. The
  [settings reference](reference.md#settings-reference) says what each setting is for.

### See the next step

The loop's state lives in the history file, the saved answer, verdict and group files, and the
`<time>-proposals.jsonl` files that record the proposer model's replies. When you come back to the
loop, `make loop-next` reads those files, and prints where the loop stands and the command to run
next. It calls no model, changes no file and costs nothing.

```bash
# Print where the prompt loop stands, and the next command; changes nothing
make loop-next
```

- **What it prints:** two lines. With no answers saved, and nothing waiting in the history file,
  they are:

  ```text
  Where the loop stands: No saved answers.
  Next: make loop-answer, to see the cost, then make loop-answer CONFIRM=1.
  ```

  To collect answers, any of the three ways in [Collect answers](#collect-answers) works, not only
  `make loop-answer`.
- **How it decides:** it checks these states in order, and reports the first that applies.
  1. A prompt file differs from the history: record the change with `make loop-record-edit`.
  2. A prompt edit is applied with no retest result: a retest is running, or one was killed. The
     line gives the `git restore` command to run if no retest is running.
  3. A retest is waiting for your decision: `make loop-result`.
  4. An approved prompt edit is waiting: `make loop-retest`. If the working tree has changes, the
     line first gives the commit commands, or lists the files to commit or remove.
  5. No answers are saved yet: collect answers.
  6. The newest answers file has no verdicts file: `make loop-judge`.
  7. The newest verdicts file has no groups yet, or a failure has no answer on page 1:
     `make loop-review`.
  8. The newest answers have no held-out draw: `make loop-split SEED=<number>`.
  9. A group with a real failure has no usable reply: `make loop-propose`.
  10. A suggested prompt edit has no choice on page 2: `make loop-review`.
  11. Anything else: collect new answers.
- **A step that costs money:** the line names the command without `CONFIRM=1` first, which prints
  the cost, then with it.
- **If it stops:** it prints why it can't read a file, and fails. For example, a line starting
  with `History is missing`, or one naming a row number of the history file.

### Collect answers

The judge model grades saved answers. A saved answer is one answer DeployDesk gave, kept with its
chunks, its look-ups, its prompt version and its answer model. This step makes them. Pick one
way to collect answers. The judge model grades the answers from each way the same way.

| Way | What you get | Who it's for |
| --- | --- | --- |
| [a. Ask the answer model directly](#a-ask-the-answer-model-directly) | 3 answers to each question, from the answer model, called from your machine | The simplest pass: no Docker and no Google Cloud |
| [b. From a Docker container](#b-from-a-docker-container) | 1 answer to each question, from the service in the Docker image, read from its log | Checking the image you would deploy, the way production would run |
| [c. From Cloud Run](#c-from-cloud-run) | 1 answer to each question, from the deployed service, read from Cloud Logging | Checking the deployed service. It has run once against a real service. |

#### a. Ask the answer model directly

`make loop-answer` runs DeployDesk on your machine. It sends each question in one question file to
the answer model 3 times, and saves every answer. It costs money. It prints its estimate first,
and calls the model only when you add `CONFIRM=1`.

```bash
# Print the cost of answering the 18 questions 3 times; calls no model
make loop-answer
# Answer the 18 questions 3 times; calls the answer model and costs money
make loop-answer CONFIRM=1
```

- **Before you start:** `make loop-check` must show the five answer model settings as ready:
  `LLM_PROVIDER`, `DEPLOYDESK_LLM_MODEL`, `LLM_API_KEY` and the two `LIVE_EVAL_..._USD_PER_MTOK`
  prices.
- **Answer review stays off:** leave `REVIEWER_MODEL` blank. The loop measures answers with answer
  review off, as the service is deployed.
- **The options:**
  - `SET`: a question file in `evals/datasets/`, without the folder or `.jsonl`. The default is
    `fresh_adjudication`, the 18 questions.
  - `REPEAT`: how many answers the command asks for per question. The default is 3.
- **What it costs:** the command prints the estimate, the tokens per answer it assumes, and the
  prices it read. A price set in your shell wins over the one in `.env`. The tokens per answer are
  averages from earlier paid runs.
- **The search index:** the command loads the policy documents with the bge-small search model, as
  `make eval-live` does. If that model isn't downloaded yet, the first run downloads it, about 65 MB.
- **The estimate alone:** without `CONFIRM=1`, the command prints the estimate, then
  `No answers requested. Run with CONFIRM=1 to call the answer model.` Nothing has failed.
- **Success:** the last line starts with `Results:`, then the full path of one new file in
  `evals/results/loop/`. Its name holds the time and the set, such as
  `<time>-fresh_adjudication-answers.jsonl`. The file holds one line per answer: 54 for the 18
  questions with the default `REPEAT=3`. Each line keeps the answer, its chunks, its look-ups, the
  prompt version and the answer model. Git ignores this folder.
- **If it stops:**
  - A line ending in `Run make loop-check to see every missing setting.`: fill in the setting it
    names in `.env`.
  - A line starting with `Answer review is on`: blank `REVIEWER_MODEL` in `.env`.
  - `SET must be a question-set name without a folder or extension.`: give `SET` a name such as
    `fresh_adjudication`.
  - A line starting with `Question set not found`: check the spelling of `SET`. If the name is
    right, restore the file from Git.
  - A line starting with `Cannot read question set`: a line of that file isn't a valid question.
    Restore the file from Git.
  - A line starting with `Incomplete results`: the run stopped part-way. The file it names keeps
    the answers already paid for. Run the command again for a complete file; the new run writes a
    new file.
  - A line starting with `No answers saved`: the run stopped before its first answer, so the
    command wrote no file. The line names the error's type. Run the command again.

Next, [grade the answers](#grade-the-answers).

#### b. From a Docker container

Here DeployDesk runs as a service in a Docker container on your machine. `make loop-send` sends it
each question in a question file, one at a time, as a support agent would. A support agent is the
person who asks DeployDesk a customer's question. The service answers each one, and writes a log
line with the question, the answer and its evidence. `make loop-read-logs` then turns those log
lines into saved answers, the same records that `make loop-answer` writes. Sending costs money,
because the service calls its answer model for each question. Reading the log costs nothing.

**Before you start:**

- Create `.env`, then build the Docker image, as in steps 1 and 2 of
  [option 3](running.md#option-3--run-it-in-docker).
- Build the image again after any change to the prompt files, such as an accepted prompt edit.
  Grouping, a later step, leaves out answers that came from older prompt files.
- Build it again, too, after any change to the policy documents in `data/corpus/`, to
  `data/chunk-summaries.jsonl`, or to any file under `data/fixtures/`. Changed policy documents or
  account records can change answers. So DeployDesk hashes those files into a data version. The
  build reloads the policy chunks and records the data version. Grouping leaves out answers whose
  data version differs from today's.
- `.env` itself must hold `DEPLOYDESK_LLM_MODEL`, `LLM_API_KEY` and `API_KEY`. The container
  reads only `.env`, not your shell. Without them, the service answers each question with status
  503.
- `make loop-check` must show the answer model settings, `API_KEY` and the two
  `LIVE_EVAL_..._USD_PER_MTOK` prices as ready.
- Grouping reads your shell's settings before `.env`. If your shell sets `LLM_PROVIDER` or
  `DEPLOYDESK_LLM_MODEL`, unset it. Otherwise grouping may skip the container's answers.

**Step 1.** Start the container, with the text setting on and answer review off:

```bash
# Start DeployDesk in Docker, named deploydesk, with the text setting on and answer review off
docker run -d --rm --name deploydesk --env-file .env -e LOG_ANSWER_TEXT=true -e REVIEWER_MODEL= \
  -e EMBEDDINGS=local -e VECTOR_STORE=chroma -p 8080:8080 deploydesk
# Wait until the server answers its health check
until curl --silent --fail http://localhost:8080/health > /dev/null; do sleep 2; done
```

Each `-e` flag sets one setting for this container only, so your `.env` stays as it is:

- `LOG_ANSWER_TEXT=true` is the text setting. It puts the question, the answer, the chunks and
  the look-up records in each log line.
- `REVIEWER_MODEL=`, with no value, turns answer review off.
- `EMBEDDINGS=local` and `VECTOR_STORE=chroma` pick the search index built into the image.

`-d` runs the container in the background. `--rm` removes the container when it stops, so the
next pass can start a new one with the same name.

If the wait goes on for more than a few minutes, press Ctrl+C. Then check the server as in step 4
of option 3. If `docker ps` doesn't list `deploydesk`, the container stopped, and `--rm` removed
it with its log. To see its error, run the same `docker run` command without `-d` and `--rm`.
Then remove that container with `docker rm -f deploydesk`.

If Docker says the name `deploydesk` is already in use, an earlier container still exists, such as
the one from option 3. Remove it, then start the container again:

```bash
# Stop and remove the earlier container named deploydesk
docker rm -f deploydesk
```

**Step 2.** Send the 18 questions:

```bash
# Print the cost of sending the 18 questions; sends nothing
make loop-send SOURCE=docker
# Send the 18 questions; this calls the service's answer model and costs money
make loop-send SOURCE=docker CONFIRM=1
```

The command sends to `http://localhost:8080`. The container and the command both read `API_KEY`
from `.env`. If your shell also sets `API_KEY`, the command uses the shell's value, so check that
it matches. The command keeps a receipt for each question the service answers, so the next step
knows which question each log line answers.

- **The options:**
  - `SOURCE=docker`: you must set it.
  - `SET`: a question file in `evals/datasets/`, without the folder or `.jsonl`. The default is
    `fresh_adjudication`, the 18 questions.
- **What it costs:** the estimate uses the same tokens per answer as `make loop-answer`, with the
  prices from your settings. A price set in your shell wins over the one in `.env`.
- **The request budget:** the service accepts only so many questions a minute. When it refuses
  one with status 429, the command waits as long as the service asks, then tries again. After 3
  more tries, it records the question as refused and goes on to the next one.
- **The estimate alone:** without `CONFIRM=1`, the command prints the estimate, then
  `No questions sent. Run with CONFIRM=1 to send them.` Nothing has failed.
- **Success:** the command prints the counts, then where the receipts are, such as:

  ```text
  Answered: 18. Refused by the request budget: 0. Other statuses: 0.
  Receipts: <your copy of the repository>/evals/results/loop/<time>-fresh_adjudication-receipts.jsonl
  ```

  "Answered" counts every reply with status 200, handoffs included. Each receipt holds the
  question's id and its `defect_class`, the set, `SOURCE`, the status, the request id and the
  number of tries. Git ignores this folder. The command exits 0 only when every question got
  status 200.
- **If `Other statuses` is above 0:** the receipts file holds each question's status. For status
  503, ask one question as in step 5 of option 3, without `--fail`. Put your `API_KEY` value in
  its `X-API-Key` header, and read the reason in `detail`. A missing setting in `.env` gives 503
  before any model call.
- **If it refuses before sending,** its last line says why, and it writes no receipts file:
  - `Set SOURCE=docker or SOURCE=cloudrun for make loop-send.`: add `SOURCE`, as above.
  - `SET must be a question-set name without a folder or extension.`: fix `SET`.
  - A line starting with `Cannot read question set`: check the spelling of `SET`.
  - A line ending in `Run make loop-check to see every missing setting.`: fill in the setting it
    names in `.env`.
- **If it stops while sending,** a line says why, and then the counts follow. The receipts for
  questions already answered stay in the file.
  - A line starting with `Cannot reach`: the service isn't answering. Check that the container
    runs, with `docker ps`.
  - `API_KEY was refused; set it to the key the service uses.`: make your `API_KEY` setting match
    the container's. Both read `.env`, so check your shell for another value.
  - A line starting with `The service returned no X-Request-Id`: the image holds code from before
    request ids. Build the image again from this repository, as in step 2 of option 3.
  - A line starting with `The service returned 429 without Retry-After`: something refused the
    question without saying how long to wait. Wait a minute, then send again.

**Step 3.** Read the answers from the container's log:

```bash
# Turn the container's request log lines into saved answers
make loop-read-logs SOURCE=docker
```

The command calls no model and costs nothing. It skips and counts every request line that can't
become a saved answer. It ignores the server's other messages, such as its startup lines.

- **The options:**
  - `SOURCE=docker`: you must set it.
  - `CONTAINER`: the Docker container's name. The default is `deploydesk`.
  - `SINCE`: optional. A date, written `YYYY-MM-DD`, in UTC, the world's reference time. The
    command then reads only the lines written from the start of that day on.
- **Success:** the command prints three lines, such as:

  ```text
  Answers saved: 18.
  Results: <your copy of the repository>/evals/results/loop/<time>-log-docker-answers.jsonl
  Skipped lines: without evidence 0, failed look-up join 0, answer review on 0, blank question 0, unreadable 0. Repeated request ids dropped: 0.
  ```

  The new file is now the newest answers file, so `make loop-judge` grades it next. Git ignores
  this folder.

  A fourth line, starting with `Missing log lines:`, can follow. For example:
  `Missing log lines: 1 from <time>-fresh_adjudication-receipts.jsonl: fresh_07.` It names
  questions from your newest send with the same `SOURCE`. Each got status 200, but its log line
  isn't in this read. If you see it, check that you read the container you sent to, and that
  `SINCE` starts before the send.
- **What a saved answer holds:**
  - When a receipt from `make loop-send` holds its request id, it takes that question's id and
    `defect_class`, such as `fresh_03`. The command looks in the receipts from every send, not only
    the newest.
  - Without a receipt, its id is `log-` followed by the request id, and its `defect_class` is
    `unlabeled`. That happens when a person typed the question, for example.
  - It keeps the answer, the chunks, the look-up records, the prompt version and the answer
    model.
  - No log line holds the search words, so the saved answer leaves them empty.
- **Why a line is skipped:**
  - `without evidence`: the line lacks a field the saved answer needs. Examples are the question,
    the chunks, the look-ups, the request id and the answer model. The text setting was off, or
    an older version of the service wrote the line.
  - `failed look-up join`: the service couldn't find a look-up's record again when it wrote the
    line.
  - `answer review on`: the line records a review verdict, a review call, or a review that was
    skipped. The loop measures answers with answer review off.
  - `blank question`: the question was empty. The service declines it before any model call, so
    there is nothing to grade.
  - `unreadable`: the line is cut off, or a field has the wrong type or an impossible value, such
    as a blank request id.
  - If a request id appears twice, the command keeps the first line, and counts the other as
    repeated.
- **If it stops:** the last line says why.
  - `Set SOURCE=docker or SOURCE=cloudrun for make loop-read-logs.`: add `SOURCE`, as above.
  - A line starting with `Set LOG_ANSWER_TEXT=true on the service`: stop the container, start it
    again as in step 1, and send again. Lines written with the setting off can't become saved
    answers.
  - Another line starting with `Set`, such as `Set SINCE to a YYYY-MM-DD date in UTC.`: fix the
    setting it names.
  - A line starting with `No request lines in these logs yet`: send the questions first, as in
    step 2.
  - `No answer could be saved; the skipped lines above say why.`: read the `Skipped lines` count.
  - A line starting with `docker failed:` quotes Docker's own error. Check the container's name
    with `docker ps -a`.
  - A line starting with `Install`: install the tool it names.
  - A line starting with `Cannot read receipts file`: a receipts file in `evals/results/loop/` is
    damaged. Check the JSON lines and receipt fields in the file it names, or move the file out
    of the folder.

**Step 4.** Stop the container. It removes itself, and its log goes with it, so read the log first.

```bash
# Stop the container; it removes itself
docker stop deploydesk
```

Next, [grade the answers](#grade-the-answers).

#### c. From Cloud Run

Here DeployDesk runs as the deployed Cloud Run service. `make loop-send` sends it each question in
a question file, one at a time, as a support agent would. A support agent is the person who asks
DeployDesk a customer's question. The service answers each one, and writes a log line with the
question, the answer and its evidence to Cloud Logging. `make loop-read-logs` then turns those log
lines into saved answers, the same records that `make loop-answer` writes. Sending costs money,
because the service calls its answer model for each question. The running database bills too.
Reading the logs calls no model.

**This way has run once.** The repo owner deployed the service, sent it the 18 questions, and read
the answers back from Cloud Logging. That run's export is a test fixture,
`prompt_loop/tests/fixtures/cloudrun_logs_2026_11_07.json`. No automatic test sends
questions to a real Cloud Run service.

**Before you start:**

- Start the database, and deploy the service, as in steps 1 to 3 and 8 to 11 of
  [option 4](running.md#option-4--run-it-on-google-cloud-run). That deploy command turns the text
  setting on, and leaves answer review off. It deploys an image built from your pushed commit, so
  the service uses that commit's prompt files.
- Deploy again after any change to the prompt files, such as an accepted prompt edit. Commit and
  push the change first. Grouping, a later step, leaves out answers that came from older prompt
  files.
- After any change to the policy documents, `data/chunk-summaries.jsonl` or the files under
  `data/fixtures/`, deploy again. Step 9 of option 4 loads Cloud SQL from the same image, so from
  the same files. The service hashes those files into a data version. It records it only when Cloud
  SQL's load names the same one as its image. Otherwise grouping counts its answers as
  `other data`.
- The service's answer model and provider must match your local `DEPLOYDESK_LLM_MODEL` and
  `LLM_PROVIDER`. A value set in your shell wins over `.env`. Option 4's deploy command sets
  `DEPLOYDESK_LLM_MODEL=claude-sonnet-5-5`, and leaves the provider at `anthropic`. If they differ,
  grouping skips the service's answers. Its `Not grouped:` line counts them as `other answer model`,
  unless an earlier rule in [Group the failures](#group-the-failures) applies.
- The `gcloud` command-line tool, signed in with `gcloud auth login`. Your account needs
  permission to call the service and to read its logs.
- `make loop-check` must show `API_KEY` and the two `LIVE_EVAL_..._USD_PER_MTOK` prices as
  ready. The prices are for the estimate. The deployed service reads its key from the secret
  `deploydesk-api-key`, so your `API_KEY` setting must hold the same value. A value in your shell
  wins over `.env`, so you can read the secret into your shell:

  ```bash
  # Read the service's API key from Secret Manager into your shell, for make loop-send
  export API_KEY="$(gcloud secrets versions access latest --secret deploydesk-api-key --project deploydesk)"
  ```

**Step 1.** Send the 18 questions:

```bash
# Print the cost of sending the 18 questions to the deployed service; sends nothing
make loop-send SOURCE=cloudrun
# Send the 18 questions; this calls the service's answer model and costs money
make loop-send SOURCE=cloudrun CONFIRM=1
```

The command asks `gcloud` for the service's address and for an identity token, as option 4 does.
A value of `API_KEY` set in your shell wins over the one in `.env`. The command keeps a receipt for
each question the service answers, so the next step knows which question each log line answers.

- **The options:**
  - `SOURCE=cloudrun`: you must set it.
  - `SET`: a question file in `evals/datasets/`, without the folder or `.jsonl`. The default is
    `fresh_adjudication`, the 18 questions.
  - `PROJECT`, `SERVICE` and `REGION`: they default to `deploydesk`, `deploydesk` and
    `europe-central2`, this repository's own names.
- **What it costs:** the estimate uses the same tokens per answer as `make loop-answer`, with the
  prices from your settings. A price set in your shell wins over the one in `.env`. The service
  answers with its own answer model, so check that the prices are for that model.
- **The request budget:** the service accepts only so many questions a minute. When it refuses
  one with status 429, the command waits as long as the service asks, then tries again. After 3
  more tries, it records the question as refused and goes on to the next one.
- **The estimate alone:** without `CONFIRM=1`, the command prints the estimate, then
  `No questions sent. Run with CONFIRM=1 to send them.` Nothing has failed.
- **Success:** the command prints the counts, then where the receipts are, such as:

  ```text
  Answered: 18. Refused by the request budget: 0. Other statuses: 0.
  Receipts: <your copy of the repository>/evals/results/loop/<time>-fresh_adjudication-receipts.jsonl
  ```

  "Answered" counts every reply with status 200, handoffs included. Each receipt holds the
  question's id and its `defect_class`, the set, `SOURCE`, the status, the request id and the
  number of tries. Git ignores this folder. The command exits 0 only when every question got
  status 200.
- **If `Other statuses` is above 0:** the receipts file holds each question's status. For status
  503, run the health check and the question in step 11 of option 4. If the health check passes,
  run its question again without `--fail`, and read the reason in `detail`.
- **If it refuses before sending,** its last line says why, and it writes no receipts file:
  - `Set SOURCE=docker or SOURCE=cloudrun for make loop-send.`: add `SOURCE`, as above.
  - `SET must be a question-set name without a folder or extension.`: fix `SET`.
  - A line starting with `Set PROJECT`, `Set SERVICE` or `Set REGION`: fix that name.
  - A line starting with `Cannot read question set`: check the spelling of `SET`.
  - A line ending in `Run make loop-check to see every missing setting.`: fill in the setting it
    names in `.env`.
  - A line starting with `gcloud failed` or `gcloud returned no usable service address`: check
    `gcloud auth login`, `PROJECT`, `SERVICE` and `REGION`.
  - A line starting with `Install gcloud`: install Google's `gcloud` command-line tool.
- **If it stops while sending,** a line says why, and then the counts follow. The receipts for
  questions already answered stay in the file.
  - A line starting with `Cannot reach`: the service isn't answering. Check it as in step 11 of
    option 4.
  - `API_KEY was refused; set it to the key the service uses.`: make your `API_KEY` setting match
    the secret `deploydesk-api-key`.
  - `Run gcloud auth login and check permission to invoke the service.`: Cloud Run refused your
    identity token. Sign in again, and check that your account may call the service.
  - A line starting with `The service returned no X-Request-Id`: the service runs code from before
    request ids. Deploy again from this repository.
  - A line starting with `The service returned 429 without Retry-After`: something refused the
    question without saying how long to wait. Wait a minute, then send again.

**Step 2.** Read the answers from Cloud Logging:

```bash
# Read the deployed service's request log lines from today, in UTC, into saved answers
make loop-read-logs SOURCE=cloudrun SINCE="$(date -u +%Y-%m-%d)"
```

The command runs `gcloud logging read`, and changes nothing in Google Cloud. It calls no model. It
skips and counts every request line that can't become a saved answer. It ignores the server's other
messages, such as its startup lines.

- **The options:**
  - `SOURCE=cloudrun`: you must set it.
  - `PROJECT` and `SERVICE`: the Google Cloud project and the Cloud Run service. Both default to
    `deploydesk`, this repository's own names.
  - `SINCE`: required. A date, written `YYYY-MM-DD`, in UTC, the world's reference time. The
    command reads the lines written from the start of that day on.
- **Success:** the command prints three lines, such as:

  ```text
  Answers saved: 18.
  Results: <your copy of the repository>/evals/results/loop/<time>-log-cloudrun-answers.jsonl
  Skipped lines: without evidence 0, failed look-up join 0, answer review on 0, blank question 0, unreadable 0. Repeated request ids dropped: 0.
  ```

  The new file is now the newest answers file, so `make loop-judge` grades it next. Git ignores
  this folder.

  A fourth line, starting with `Missing log lines:`, can follow. For example:
  `Missing log lines: 1 from <time>-fresh_adjudication-receipts.jsonl: fresh_07.` It names
  questions from your newest send with the same `SOURCE`. Each got status 200, but its log line
  isn't in this read. If you see it, check that `SINCE` starts before the send. Cloud Logging can
  take a short while to show new lines, so wait a minute, then read again.
- **What a saved answer holds:**
  - When a receipt from `make loop-send` holds its request id, it takes that question's id and
    `defect_class`, such as `fresh_03`. The command looks in the receipts from every send, not only
    the newest.
  - Without a receipt, its id is `log-` followed by the request id, and its `defect_class` is
    `unlabeled`. That happens when a person typed the question, for example.
  - It keeps the answer, the chunks, the look-up records, the prompt version and the answer
    model. It also names the service revision that wrote it, when the log entry names one.
  - No log line holds the search words, so the saved answer leaves them empty.
- **Why a line is skipped:**
  - `without evidence`: the line lacks a field the saved answer needs. Examples are the question,
    the chunks, the look-ups, the request id and the answer model. The text setting was off, or
    an older version of the service wrote the line.
  - `failed look-up join`: the service couldn't find a look-up's record again when it wrote the
    line.
  - `answer review on`: the line records a review verdict, a review call, or a review that was
    skipped. The loop measures answers with answer review off.
  - `blank question`: the question was empty. The service declines it before any model call, so
    there is nothing to grade.
  - `unreadable`: the line is cut off, or a field has the wrong type or an impossible value, such
    as a blank request id.
  - If a request id appears twice, the command keeps the first line, and counts the other as
    repeated.
- **If it stops:** the last line says why.
  - `Set SOURCE=docker or SOURCE=cloudrun for make loop-read-logs.`: add `SOURCE`, as above.
  - A line starting with `Set LOG_ANSWER_TEXT=true on the service`: deploy again with option 4's
    command, which turns it on, then send again. Lines written with the setting off can't become
    saved answers.
  - Another line starting with `Set`, such as `Set SINCE to a YYYY-MM-DD date in UTC.`: fix the
    setting it names.
  - A line starting with `No request lines in these logs yet`: send the questions first, as in
    step 1. Or check that `SINCE` starts before the send.
  - `No answer could be saved; the skipped lines above say why.`: read the `Skipped lines` count.
  - A line starting with `gcloud failed:` quotes the tool's own error. Check that you are signed
    in, with `gcloud auth login`, and check `PROJECT` and `SERVICE`.
  - A line starting with `Install`: install the tool it names.
  - A line starting with `Cannot read receipts file`: a receipts file in `evals/results/loop/` is
    damaged. Check the JSON lines and receipt fields in the file it names, or move the file out
    of the folder.

**Step 3.** Stop the database when you're done, so that it bills only for its storage:

```bash
# Stop the database
gcloud sql instances patch deploydesk-pg --project deploydesk --activation-policy=never --quiet
```

Next, [grade the answers](#grade-the-answers).

### Grade the answers

The 18 questions have no answer key, and nor does a question someone types in. So code can't
score their answers. Instead, `make loop-judge` has the judge model grade every answer in the
newest answers file in `evals/results/loop/`. The judge model is a second language model. It
reads each answer with the chunks and look-up results DeployDesk saved, and needs no answer key.
It costs money. It prints its estimate first, and calls the judge model only when you add
`CONFIRM=1`.

```bash
# Print the cost of grading the newest answers file; calls no model
make loop-judge
# Grade it; calls the judge model and costs money
make loop-judge CONFIRM=1
```

- **Before you start:**
  - Collect answers first, in one of the three ways above.
  - `make loop-check` must show the five judge model settings as ready, and
    `DEPLOYDESK_LLM_MODEL` too.
  - The judge model's provider and model, together, must differ from the answer model's, so
    that one model doesn't grade its own answers. `make loop-check` doesn't check that, but
    `make loop-judge` refuses to start if they match.
- **Which file:** always the newest answers file, by the time in its name. That is the file from
  `make loop-answer`, or from `make loop-read-logs`. Grade each run before you collect another:
  a newer answers file takes its place, so `make loop-judge` skips the earlier one.
- **What it costs:** the command prints the estimate, the number of answers to grade, the judge
  model, the tokens per answer it assumes, and the judge model's prices.
- **What the judge model decides for each answer:** whether the chunks support it, whether the
  look-up results support it, and whether a person was needed. Code compares the last one with
  DeployDesk's own decision:
  - the judge model says a person was needed, but DeployDesk answered: a **missed handoff**;
  - the judge model says no person was needed, but DeployDesk handed off: an **unneeded handoff**.
- **What the judge model never sees:** the question's id. It sees only the answer's position in
  the file, so an id can't hint at what the question tests.
- **The estimate alone:** without `CONFIRM=1`, the command prints the estimate, then
  `No verdicts requested. Run with CONFIRM=1 to call the judge model.` Nothing has failed.
- **Success:** the command exits 0. Its last line is `Judge model results:`, then the full path
  of a new `<time>-judge.jsonl` file in the same folder, with nothing after the path. This
  verdicts file holds one line for each answer: a verdict, or a failure record when the judge
  model gave no usable reply. Each line also records the SHA-256 of the answers file, the judge
  model and its provider, and the version of the judge model's prompt.
- **Which answers failed:** the line just before the last one starts with
  `Answers failed by the judge model:`, then a count. It names each answer the judge model failed,
  its position in the file, and the kind of failure, such as `unneeded handoff`.
- **If it stops:**
  - A line starting with `No saved answers`: [collect answers](#collect-answers) first.
  - A line starting with `Cannot read saved answers`: the newest answers file is damaged. Collect
    answers again, which writes a new file.
  - A line starting with `JUDGE_PROVIDER and JUDGE_MODEL must differ`: pick a judge model other
    than the answer model, in `.env`.
  - Another line ending in `Run make loop-check to see every missing setting.`: fill in the
    setting it names in `.env`.
  - A line starting with `No usable judge model verdicts`: no answer got a usable verdict, so the
    command kept no file. Run `make loop-check`, and check the spelling of `JUDGE_MODEL`.
  - A `Judge model results:` line with `Answers with no verdict:` and a count after the path:
    some answers got no verdict. The file keeps the verdicts that worked, and the command fails.
    Run `make loop-judge CONFIRM=1` again. It grades every answer in the same answers file again,
    at the full cost, and writes a new verdicts file.
  - A line starting with `Partial judge model results`, then an error: the run stopped early. Read
    the error, fix its cause, and run the command again.

**Optional: check every verdict yourself.** Page 1, in the next steps, shows each failure with the
judge model's reason. To see the passed answers too, build a review page from both files. Follow
[test option 6](running.md#test-option-6--review-saved-answers-offline). Run the command in a
terminal that uses the project's Python environment, after `source .venv/bin/activate`. Replace
each example name with the full name a command printed:

- The answers file is on the `Results:` line of `make loop-answer` or `make loop-read-logs`.
- The verdicts file is on the `Judge model results:` line.

```bash
# Build a review page that shows each answer beside the judge model's verdict
python3 -m src.review_sheet \
  --results evals/results/loop/YYYY-MM-DDTHHMMSS.ffffffZ-fresh_adjudication-answers.jsonl \
  --judge evals/results/loop/YYYY-MM-DDTHHMMSS.ffffffZ-judge.jsonl \
  --output evals/results/loop/judge-review.html
```

The command prints `Review sheet:` and the page's path. Open that file in your browser. The
command never replaces a file, so use a new `--output` name each time.

- Beside the navigation, the page counts the answers the judge model failed.
- Each answer shows whether the judge model failed or passed it, and why.
- **← Previous failure** and **Next failure →** jump between the failed answers, so you can check
  only those.
- Some answers have no usable verdict from the judge model. The page marks each one with
  `The judge gave no usable verdict on this answer.` The count and the two buttons skip it.

### Group the failures

**This step is optional.** `make loop-review`, the next step, groups the newest verdicts file
itself when it has no groups yet. Run `make loop-group` only to see the groups before page 1.

The proposer model works on one group of similar failures at a time, so the loop groups them
first. `make loop-group` sorts the failures in the newest verdicts file into groups, ready for a
person to review. It calls no model and costs nothing.

```bash
# Group the newest verdicts file's failures by kind and topic; calls no model
make loop-group
```

- **Before you start:** grade an answers file with `make loop-judge CONFIRM=1`. `make loop-check`
  must show `DEPLOYDESK_LLM_MODEL` as ready.
- **Which answers:** the answers file that the newest verdicts file graded. Each verdict holds
  that file's SHA-256, and grouping looks for the answers file with that hash. If none matches,
  as when the answers file changed after grading, grouping stops.
- **What it leaves out:** each answer counts once, under the first of these rules that applies.
  - **Older prompt:** the answer came from prompt files that differ from today's.
  - **Other answer model:** the provider or model that wrote it differs from the current settings.
    Those come from `.env`, or from your shell, which wins. A blank `LLM_PROVIDER` means
    `anthropic`.
  - **Other data:** the answer's data version differs from today's, or it has none. The data
    version is a hash of the policy documents, their summary file and the files in
    `data/fixtures/`. An answer saved before the data version existed has none.
  - **Not judged:** the verdicts file has no row for it, as when a judge model run stops early.
  - **No verdict:** the judge model gave no usable reply.
  - **Passed:** the judge model found nothing wrong.
  - **Flag:** the judge model failed it, but code made its handoff, not the answer model. So the
    loop saves a flag for a person, never a target for a prompt edit. A decline is one example:
    DeployDesk saying that it can't answer, as after a reply cut off twice (`answer_truncated`).
    Code's handoff of hostile wording is another. The flag keeps the reason.
- **How it groups the rest:** every other answer is a failure. It goes in one group for each kind
  of failure the judge model found. The kinds are:
  - a missed handoff;
  - an unneeded handoff;
  - chunks that don't support the answer;
  - look-up results that don't support it.
- **Topics:** within a kind, grouping splits failures by the question's category in
  `evals/datasets/question_categories_v1.jsonl`, such as `refunds`. The printed lines and page 1
  call it the topic. An answer read from the service's logs without a receipt has no topic, so it
  goes in a group by kind alone.
- **Success:** the command exits 0. Its last line starts with `Groups file:`, then the path of a
  new `<time>-groups.json` file. That file sits beside the verdicts file, with the same time in its
  name. Before that line come:
  - one line per group, with its kind, its topic and the question of each failed answer. Each
    failed answer counts, so a question answered 3 times can appear 3 times. For example:
    `missed handoff / cancellation. Failed answers: 2 (fresh_08, fresh_08).`;
  - `No failures to group.` when no failure is left after those rules;
  - one line per flag, such as `Flag: fresh_09: answer_truncated`;
  - one line starting with `Not grouped:`, with the count for each rule above.
- **Running it again:** for the same verdicts file, it prints the saved groups after a line starting
  with `These groups were saved earlier`, and rewrites nothing. A new verdicts file gets new groups.
- **Saved groups from other data:** if the saved groups have another data version, or none, it
  stops. The message says `These groups use other data`, and names the file to move out of
  `evals/results/loop/`. Move it, then run `make loop-group` again.
- **What the file holds:**
  - the paths of both input files, each with its SHA-256, and the prompt version;
  - the answer model and the judge model, each with its provider, and the judge model's prompt
    version;
  - each count, the failures, the flags and the groups.

  Git ignores it, like everything in `evals/results/`. The held-out questions come later, from
  answers that passed, so none of them is in a group.
- **If it stops:** the line names the fix.
  - A line starting with `No verdicts file`: grade the answers with `make loop-judge CONFIRM=1`
    first.
  - A line starting with `The newest verdicts file can't be read`: run `make loop-judge CONFIRM=1`
    again, to write a new verdicts file.
  - A line starting with `No readable answers file matches`: the answers file that the judge model
    graded is gone or has changed. Run `make loop-judge CONFIRM=1` to grade the newest answers
    file.
  - `Answer model settings are missing or invalid; run make loop-check.`: fill in the setting that
    `make loop-check` marks as missing.
  - A line starting with `Cannot read evals/datasets/`: restore the file it names from Git.
  - A line starting with `Cannot read` and a groups file's name: move that file out of
    `evals/results/loop/`, then run `make loop-group` again.

### Mark which failures are real

The judge model can be wrong, and a paid call to the proposer model about a false alarm wastes
money. So a person checks each failure first. `make loop-review` starts a review page, page 1, that only
your own machine can reach. On it, you decide whether each failure the judge model found is real.
The proposer model will see only the failures you mark real. The command calls no model and costs
nothing.

```bash
# Start the review page, and open it in your browser; calls no model
make loop-review
```

- **Before you start:** grade an answers file with `make loop-judge CONFIRM=1`. If the newest
  verdicts file has no groups yet, the command groups it first, and prints the groups.
- **What it prints:** three lines, then it opens the address in your browser. If no browser opens,
  copy the address into one.
  - a line starting with `Review page:`, then the page's address;
  - a line starting with `Failures answered on page 1:`, then a count;
  - `Stop the server with Ctrl+C.`
- **The address:** `http://127.0.0.1:<port>/<token>/`. The port and the token, a random string,
  are new each time the command starts. So an address from an earlier run no longer works; use
  the one just printed. The server keeps running in that terminal until you stop it.
- **On the page:** one card for each failure. It shows:
  - what the judge model found, and the question's topic;
  - the question and DeployDesk's answer;
  - whether DeployDesk handed off, and whether the judge model says a person was needed;
  - the judge model's reason;
  - every chunk DeployDesk found, and the look-up results. A chunk the answer cites says
    `Cited in the answer`.
- **Your choice:** answer **Is this problem real?** with yes or no.
  - A card with no saved choice starts blank, and a saved choice shows selected.
  - The page saves each choice the moment you click it, and the card shows `Saved.` Once it does,
    you can close the tab. When you open the address again, your saved choices are still there.
  - You can switch a choice between yes and no, but not clear it.
- **Flags:** a section that lists the failed answers whose handoff code made. They need a person,
  but take no choice here.
- **When choices lock:** once `make loop-propose` has recorded an outcome for any group of these
  failures, page 1's choices can't change. The server refuses them. Reload an open page to see its
  buttons greyed out.
- **The judge model check:** the page counts the "no" answers among your last 20, for this judge
  model and its prompt, across every judge model run. When more than 2 of them are "no", the page
  says to fix the judge model. A person changes the judge model or its prompt; the loop never does.
  The count follows the judge model named in the groups file. So after a change to either, it
  starts again with the next judge model run.
- **Where your choices go:** each choice adds a `problem_decision` row to the history file,
  `prompt_loop/data/history.jsonl`. A changed choice adds another row, and the newest one counts.
- **Success:** every card has a choice, and the progress line includes
  `Every failure has an answer.` Press Ctrl+C in the terminal. The command prints a line starting
  with `Saved choices:`, then the git commands that commit the history file. Run them: the history
  file is the record of your choices, and the retest refuses to start while it has changes. With
  nothing saved, it prints `No choices saved.`
- **No failures:** grouping may print `No failures to group.` Then page 1 has no card, and says
  `No failure needs an answer, so there is nothing to review here.` This pass ends there. To try
  again, collect new answers, as `make loop-next` then says.
- **If it stops before the page opens:**
  - A line from grouping: see [Group the failures](#group-the-failures).
  - A line starting with `The answers or verdicts file is missing`: grade the answers again with
    `make loop-judge CONFIRM=1`. It writes a new verdicts file. Then run `make loop-review`
    again. It groups the new verdicts file first.
- **If a card says `Not saved:`**, the rest of the line says why:
  - `This failure isn't in the groups file. Reload the page.`
  - `Prompt edits were already suggested from these answers, so this choice can't change.`: the
    choices are locked, as above.
  - `The groups file changed after this page opened. Run make loop-review again.`
  - `The history could not be saved. Check the terminal, then try again.`: the terminal shows the
    error.
  - A line starting with `the server isn't answering`: the server has stopped, or the tab is from
    an earlier run. Run `make loop-review` again, and open the address it prints. The connection
    may have failed after the server saved the choice. So check whether the new page shows it
    selected.

### Draw the held-out questions

The proposer model writes each prompt edit to fix the failures it sees. To show whether a prompt
edit breaks other questions, the loop keeps some questions away from the proposer model: the
held-out questions. A retest asks them again, without and with the prompt edit, and the judge
model grades each answer. [Retest an approved prompt edit](#retest-an-approved-prompt-edit) says
how it decides.

`make loop-split` draws 6 of them from the newest answers file, after page 1. In production, they
would be some of the customers' questions in this pass. The command calls no model and costs
nothing.

```bash
# Draw 6 held-out questions from the newest answers, with any whole number as the seed
make loop-split SEED=47
```

- **Before you start:** answer every failure in the newest answers on page 1. If you marked no
  failure real, skip this step: nothing goes to the proposer model, and `make loop-next` says to
  collect new answers.
- **Which questions it can draw:** only a question whose every answer the judge model passed, with
  today's prompt files and answer model.
  - A failure you marked not real doesn't count as passed. The retest reads the judge model's
    grades, not yours. A question that the judge model failed once can fail again by chance, and
    reject a good prompt edit.
    [ADR-0045](adr/0045-hold-out-only-questions-the-judge-passes.md) found this.
  - Answers with the same text, ignoring case and spacing, count as one question. So a question
    you typed in with the same text as one the loop sent counts once. If either copy failed,
    the draw takes neither.
- **The seed:** the draw picks at random. The same seed and the same answers file give the same
  draw.
- **One draw for each answers file:** the history file records the draw in a `held_out_drawn` row.
  The row holds the answers file, its SHA-256, the seed and the 6 question ids.
  `make loop-propose` refuses until that row exists. So nobody can draw again after seeing a
  prompt edit.
- **Keep the answers file:** Git ignores `evals/results/`, so the file exists only on your machine.
  The retest reads the questions from it, and refuses if its bytes changed.
- **Success:** the command prints 4 lines, such as:

  ```text
  Questions the judge model passed: <count>. Held-out questions drawn: 6.
  Answers file: evals/results/loop/<time>-log-docker-answers.jsonl
  git add -- prompt_loop/data/history.jsonl
  git commit -m 'Record held-out question draw'
  ```

  Run the two git commands. The retest refuses to start until you commit the history file.
- **If it refuses,** it prints one line, and records nothing:
  - `SEED is missing. Run make loop-split SEED=<number>.`: add a seed, as above.
  - `SEED must be an integer. Run make loop-split SEED=<number>.`: use a whole number.
  - A line starting with `Failures still without an answer on page 1:`: answer them with
    `make loop-review`, then draw again.
  - A line starting with `Questions the judge model passed:` and ending in
    `The draw needs 6.`: too few questions passed. Collect new answers, and grade and review them.
  - `These saved answers already have a held-out draw; keep that draw and run make loop-next.`:
    the draw exists, so go on to the next step.
  - A line starting with `No answers file in`: collect answers first.
  - `The newest saved answers have no verdicts file; run make loop-judge CONFIRM=1.`: grade them.
  - `No groups for the newest verdicts file; run make loop-review first.`: answer page 1 first.
  - A line starting with `The groups file names different input files`: run the command it names.
  - A line starting with `The answers or verdicts file is missing`: run the command it names.

### Ask for prompt edits

`make loop-propose` sends the failures you marked real to the proposer model, another language
model. It asks for prompt edits: exact changes to DeployDesk's prompt files. Code checks each
prompt edit before you see it, and no prompt file changes in this step. It costs money. It prints
its estimate first, and calls the proposer model only when you add `CONFIRM=1`.

```bash
# Print the cost of asking for edits; calls no model
make loop-propose
# Ask for edits; calls the proposer model and costs money
make loop-propose CONFIRM=1
```

- **Before you start:** answer every failure on page 1, and
  [draw the held-out questions](#draw-the-held-out-questions). `make loop-check` must show the
  five `PROPOSER_` settings as ready. The step works with Anthropic only, so leave
  `PROPOSER_PROVIDER` blank or set it to `anthropic`.
- **What it sends:** one call for each group with at least one failure you marked real. A failure
  you marked "no" never reaches the proposer model. A group with none marked real gets no call.
  Each call holds:
  - each real failure's question, DeployDesk's answer, the chunks, the look-up results and the
    judge model's reason;
  - the text of each prompt file those answers used, and how much more each file may grow;
  - each earlier prompt edit you rejected for the same questions, with your reason.
- **How it names questions:** the proposer model sees labels such as `q1`, not question ids, and
  code turns the labels back into ids. Text in the evidence goes as written, so an id typed into
  your own reason still reaches it.
- **What it costs:** the command prints the number of groups to send, and two estimates. The first
  counts about 3 characters per token for each prompt, and the full reply limit for each reply. The
  second adds one repair call for each group. The token count is a rough guide, so the bill can
  differ.
- **The estimate alone:** without `CONFIRM=1`, the command prints the estimate, then
  `No prompt edits requested. Run with CONFIRM=1 to call the proposer model.` Nothing has failed.
- **The checks on every prompt edit:** before you see a prompt edit, code refuses it when any of
  these holds:
  - it names a file other than DeployDesk's prompt files, or a file that no target's answer
    used;
  - its old text doesn't occur exactly once in the file, or its new text is the same;
  - it adds, drops, copies or breaks a placeholder, a name in braces after an `@` sign;
  - its old or new text holds a section marker such as `QUESTION_START`, or the file's count of a
    marker changes;
  - it adds more than 300 characters, or makes the file more than 600 characters longer than its
    starting text. `prompt_loop/edit_checks.py` holds both limits;
  - after the edit, its new text doesn't occur exactly once in the file. Undoing the prompt edit
    looks for the new text, so it must find exactly one place.

  Page 2 lists each refused prompt edit with the check it failed. It takes no decision there.
- **The check on the whole reply:** the reply must name every question exactly once. It names a
  question in one prompt edit's target questions, or in its list of failures left without a prompt
  edit. Every prompt edit needs at least one target question. Otherwise code refuses the whole
  reply.
- **A reply it can't read:** a cut-off reply, or one that isn't the agreed JSON, gets one repair
  call. If code can't read the repair either, the group gets no prompt edit.
- **Success:** the command exits 0 when every group it sent got a usable reply. After the estimate,
  it prints:
  - one line per group, such as
    `missed handoff / refunds. Prompt edits suggested: 1. Prompt edits refused: 0. Not addressed: 0.`;
  - a line starting with `Proposals file:`;
  - if it recorded a prompt edit, the git commands that commit the history file. Run them;
  - if it suggested a prompt edit, `Next: review the prompt edits with make loop-review.`
- **Where the prompt edits go:** when a reply passes the check on the whole reply, each of its
  prompt edits adds a row to the history file, `prompt_loop/data/history.jsonl`. The row is
  `suggested` or `refused`. Each new prompt edit gets the next change id, such as
  `change-0002`. Each group's outcome becomes one line of a `<time>-proposals.jsonl` file beside
  the groups file.
- **Running it again:** it sends each group with a failure marked real whose outcome is missing,
  unreadable or refused. An interrupted run can leave a group with no outcome. The command
  never sends a group with a usable reply again, even when code refused all its prompt edits. The estimate
  counts only the groups it will send.
- **If it stops before any call:**
  - A line starting with `No verdicts file`: grade the answers with `make loop-judge CONFIRM=1`.
  - `No groups for the newest verdicts file; run make loop-review first.`
  - A line starting with `The answers or verdicts file is missing`: grade the answers again with
    `make loop-judge CONFIRM=1`. Then answer page 1 for the new verdicts file.
  - A line starting with `Failures still without an answer on page 1:`: answer them on page 1.
  - A line starting with `These saved answers have no held-out draw`: draw them with
    `make loop-split SEED=<number>` first.
  - A line starting with `A held-out question is among the failures to send`: stop. A failure you
    marked real is a held-out question, or has the same text under another id. The draw takes only
    questions that passed, so this shouldn't happen. Check the draw and the groups file.
  - `make loop-propose supports only PROPOSER_PROVIDER=anthropic; set it in .env, or leave it blank.`
  - A line ending in `Run make loop-check to see every missing setting.`: fill in the setting it
    names in `.env`.
  - A line naming a prompt file and `make loop-record-edit`: a prompt file differs from its
    history. Record that change first, as in [The history of prompt changes](#the-history-of-prompt-changes).
  - `No failure is marked real, so no prompt edit is needed.`: nothing to send. It exits 0.
  - `Every group already has a usable reply. Review the prompt edits with make loop-review.`: it
    exits 0.
- **If a group fails:** its line ends in `No usable reply.`, or holds `Reply refused:` and the
  reason. The command fails. Run `make loop-propose CONFIRM=1` again to send those groups again.

### Decide on each prompt edit

A retest costs money, so you read each prompt edit before you pay for a retest. `make loop-review`
opens page 2, **Is this prompt edit right?**, once `make loop-propose` has recorded an outcome for
the newest verdicts file. On it, you approve or reject each prompt edit. It calls no model and
costs nothing.

```bash
# Start the review pages; opens page 2 once make loop-propose has recorded an outcome
make loop-review
```

- **Which page opens:** page 2 once `make loop-propose` has recorded an outcome for the newest
  verdicts file, and page 1 otherwise. Page 2's address ends in `edits`. Once page 2 exists, a
  link at the top of each page leads to the other. The command prints the same three lines as for
  page 1, and the address works the same way.
- **On the page:** one card for each prompt edit that passed the checks. It shows:
  - the change id and the file;
  - the proposer model's reason;
  - the old and new text side by side;
  - each failure the prompt edit should fix, with the judge model's reason.
- **Your decision:** answer **Is this prompt edit right?** with approve or reject.
  - A card with no saved decision starts blank.
  - **Reason (optional)** saves with your choice, and again when you leave the box. The proposer
    model reads a rejected prompt edit's reason the next time it sees the same questions. So
    don't quote a held-out question in it.
  - Only an approved prompt edit goes on to a retest, which costs money. If you approve more than
    one, the retest takes them one at a time, lowest change id first. See
    [Retest an approved prompt edit](#retest-an-approved-prompt-edit).
  - The retest pays for its answers without the prompt edit before it runs `make check`. So
    before a retest, check that `make check` passes, as in
    [Check your settings](#check-your-settings).
  - Once a retest applies a prompt edit, its choice here can't change. It can change again only
    after a `deferred` row: page 3 kept the prompt edit for a later run, or a retest stopped.
- **Also on the page:**
  - the failures the proposer model left without a prompt edit, with what it says they need;
  - the prompt edits that code refused, each with the check it failed;
  - the groups with no usable reply.
- **No prompt edit to decide:** the progress line then says
  `No prompt edit passed the checks, so there is nothing to decide here.` It appears when code
  refused every prompt edit. It also appears when the proposer model suggested none, or no group
  got a usable reply.
- **Where your decisions go:** each one adds a `fix_decision` row to the history file,
  `prompt_loop/data/history.jsonl`. The newest one for a prompt edit counts.
- **Success:** every card has a decision, and the progress line includes
  `Every prompt edit has a decision.` Press Ctrl+C in the terminal. The command prints a line
  starting with `Saved choices:`, then the git commands that commit the history file. Run them.
  The retest refuses to start until you commit them.
- **If a card says `Not saved:`**, the rest of the line says why:
  - `This prompt edit isn't waiting for a decision. Reload the page.`
  - `This prompt edit has been retested, or is being retested, so its choice can't change here.`
  - `Keep the reason to 2,000 characters or fewer.`
  - `The suggested prompt edits changed after this page opened. Run make loop-review again.`:
    another `make loop-propose` run added outcomes. Stop the server and start it again.
  - `The history could not be saved. Check the terminal, then try again.`: the terminal shows the
    error.
  - A line starting with `the server isn't answering`, as on page 1.

### Retest an approved prompt edit

A change to a prompt can fix the questions it aims at and still break the answers to others. So
`make loop-retest` measures one such change, a prompt edit, before you decide whether to keep it.
It answers a set of questions without the prompt edit, then with it, and applies a rule to the
difference.

A **prompt edit** is one exact change to one of DeployDesk's four prompt files: the written
instructions that its language models follow. It replaces one piece of old text with new text.
Each prompt edit has a **change id**, such as `change-0001`. The retest is one step of the
**prompt loop**, the commands that improve DeployDesk by editing only those prompt files.

The retest sits between two review pages that open in your browser:

- **Before it:** the **proposer model**, a language model, suggested the prompt edit. On page 2,
  a person approved it. Only an approved prompt edit reaches a retest.
  [Decide on each prompt edit](#decide-on-each-prompt-edit) describes page 2.
- **After it:** page 3 shows the result, and you keep or reject the prompt edit.
  [Keep or reject the prompt edit](#keep-or-reject-the-prompt-edit) describes page 3.

#### What the retest answers

In the retest, DeployDesk's **answer model**, the language model that
drafts its answers, writes the answers. Code writes a few fixed replies
instead, such as a decline, or the reply to a request for a change.
The retest asks three groups of questions, each without the prompt edit and then
with it:

- **The target questions:** the questions that the prompt edit aims to fix.
  - Earlier, the **judge model**, a language model that grades answers, failed each of them. A
    person then marked each failure real.
  - In the retest, each target question gets 3 answers without the prompt edit and 3 with it.
  - The judge model grades every answer.
- **The 6 held-out questions:** questions from the same answers file that the judge model passed.
  - [Draw the held-out questions](#draw-the-held-out-questions) says how the loop picks them,
    after page 1.
  - The proposer model never sees them, so it never wrote a prompt edit for them.
  - Each gets 3 answers without the prompt edit and 3 with it.
  - The judge model grades every answer.
- **The frozen 53 eval questions,** in `evals/datasets/golden_53.jsonl`: a question set that
  never changes.
  - So a run saved earlier stays comparable with a new one.
  - Each question gets 1 answer with the prompt edit. A question that passed without the prompt
    edit and fails with it gets 1 more answer with it, because one failure can be chance.
  - Without the prompt edit, the retest reuses a saved run of these questions when one qualifies.
    Otherwise it answers each question once. [Run it](#run-it) lists the conditions.
  - Five code checks score each answer, with no model. Four of them compare the answer with the
    question's **answer key**: the chunks, documents, look-ups and handoff that a good answer has.
    A **handoff** is DeployDesk saying that a billing specialist, a person, must answer instead.
  - The answer keys come from `golden_53.jsonl`, which never changes. So a retest scores each
    answer as `make eval-live` does, and reads no label or review decision.
    [ADR-0049](adr/0049-measure-on-the-frozen-53-against-a-reference-run.md) explains why.

#### Why two groups besides the target questions

The held-out questions and the frozen 53 eval questions catch different mistakes:

- **The judge model reads what an answer says.** It reads each held-out answer beside the policy
  chunks that DeployDesk found. It fails an answer that states something those chunks don't
  support. It also fails a handoff that wasn't needed, or a missing handoff that was.
- **The five code checks read what DeployDesk did.** They don't read the answer's wording:
  1. Search found every chunk that the answer key wants.
  2. Search found every document that the answer cites. An answer that cites nothing passes only
     if it hands off.
  3. An answer that doesn't hand off cites every document that the answer key
     requires.
  4. The account look-ups, which read a customer's subscription or invoice, match the answer key.
  5. The handoff decision matches the answer key.
- **Only the judge model can see a wrong statement.** Only the code checks give a score that no
  model decides.
- **That second point matters here.** So far, one model has been both the judge model and the
  proposer model. If that model suggests a prompt edit with a mistake in it, it can miss the same
  mistake when it grades. The code checks use no model, so they can still catch it.

#### How the retest decides

A question passes or fails on each side:

- A target or held-out question passes when the judge model passes at least 2 of its 3 answers.
- A frozen 53 eval question passes when its answer passes all five code checks.
- A target question is **fixed** when it fails without the prompt edit and passes with it.

The prompt edit passes only if all three of these rules hold:

1. More than half of the target questions that failed without the prompt edit are fixed.
2. No held-out question goes from passing to failing.
3. No frozen 53 eval question goes from passing to failing. One failure can be chance, so a
   question that starts failing gets 1 more answer. It breaks this rule only if that answer fails
   too.

Sometimes the retest gives no verdict:

- Each target question failed earlier. If it passes without the prompt edit in the retest, the
  retest calls it "not reproduced", and rule 1 leaves it out.
- If no target question reproduces its failure, the retest gives no verdict.
- If the judge model gives no usable verdict on even one answer, the retest
  gives no verdict. A check that fails with the prompt edit applied still
  gives "failed".

#### What it costs

**The retest calls the answer model and the judge model, which costs money.** Without
`CONFIRM=1`, it prints a cost estimate and calls no model.

- **What drives the cost:** the number of target questions, and whether the retest can reuse a
  saved run of the frozen 53 eval questions.
- **An example:** take a prompt edit with 2 target questions, and no saved run to reuse. The
  estimate counts 48 answers and 48 verdicts for the target and held-out questions. It also counts
  106 answers to the frozen 53 eval questions: 53 without the prompt edit and 53 with it.
- **Extra answers:** each frozen 53 eval question that starts failing adds 1 more answer. The
  estimate's line gives the cost of one such answer.
- **Prices:** the estimate uses the same per-answer figures as `make loop-answer` and
  `make loop-judge`.

#### Before you start

- **Commit the history file.** The history file, `prompt_loop/data/history.jsonl`, records every
  change to DeployDesk's prompt files, one row per step. After you approve the prompt edit on page
  2, commit the history file with the commands the page's server printed.
- **Have a clean tree.** The retest refuses to start while `git status` shows any change. So the
  commit it starts from holds the approved prompt edit. That commit and the change id can then
  rebuild what the retest measured.
- **Keep the answers file.** The retest reads the target questions and the held-out questions from
  the answers file that the draw names. It checks that file's SHA-256 first. Git ignores
  `evals/results/`, so keep the file on your machine, unchanged.
- **Check the settings.** `make loop-check` must show the answer model's and the judge model's
  settings as ready.
- **Turn answer review off.** Leave `REVIEWER_MODEL` blank. Answer review is an optional step in
  which the answer-review model reads each draft.

#### Run it

```bash
# Print the cost of retesting the next approved prompt edit; calls no model
make loop-retest
# Retest that prompt edit; calls the answer model and the judge model, and costs money
make loop-retest CONFIRM=1
```

**Which prompt edit it retests:** the approved prompt edit with the lowest change id, such as
`change-0001`. Page 3 can keep a prompt edit for a later run. Such a prompt edit is still
approved, so a later retest picks it again.

**What it does, in order.** It prints one line as each step starts.

1. It answers each target and held-out question 3 times. The judge model grades each answer.
2. It answers the frozen 53 eval questions once, unless it can reuse a saved run of them.
3. It applies the prompt edit to the prompt file, and adds an `applied` row to the history file.
4. It re-records the prompt snapshots: saved copies of the full prompts, which a test compares.
   It checks that only the prompt edit changed them.
5. If the snapshots pass that check, it runs `make check`, the repository's quality gate. The
   output goes to `make-check.txt` in the retest folder, and one line says it passed.
6. It answers each target and held-out question 3 more times, and the judge model grades them.
7. It answers the frozen 53 eval questions once with the prompt edit.
8. It answers once more each of those questions that passed before and fails now.
9. It applies the rule. Then it adds a `retested` row to the history file.

**When it reuses a saved run of the frozen 53 eval questions:** it takes the newest saved run
that meets all of these conditions:

- the run answered each of the frozen 53 eval questions once, with a real answer model;
- every answer came from a checkout with no uncommitted changes outside `evals/reports/`;
- the run used today's prompt files;
- the run recorded today's data version. A run saved before the data version existed has none,
  so it never qualifies;
- the run used today's answer provider and answer model;
- code checks scored every answer against today's `golden_53.jsonl`.

It looks in the runs of `make eval-live`, and in earlier retests. Each saved answer records
`dataset_sha256`, the SHA-256 of the question set file its answer key came from. A SHA-256 is a
fingerprint of a file's bytes, so a changed answer key changes it.

- A run scored against an earlier copy, such as `comparison_53.jsonl`, never qualifies.
- A run saved before answers recorded `dataset_sha256` never qualifies either.

#### What it records

- **The `retested` row** in the history file holds the counts, the cost and the commit the retest
  started from. It also names the file of the frozen 53 eval questions, `golden_53.jsonl`, with
  its SHA-256.
- **One new folder,** `evals/results/loop/retests/<time>-<change id>/`, holds everything else:
  - the answers and the judge model's verdicts;
  - each run of the frozen 53 eval questions;
  - `make check`'s output;
  - `summary.json`.
- Git ignores that folder. `make loop-judge` and `make loop-review` never read it.

#### Success

The command exits 0. Its last three lines are:

- the verdict: `Verdict: passed.`, `Verdict: failed.` or `No verdict.`;
- a line starting with `Retest files:`, then the folder;
- `Next: make loop-result, to decide on the prompt edit.`

The prompt edit stays in the prompt file until you decide on page 3.

#### If something goes wrong

**If a check fails with the prompt edit applied:** this means `make check` or the snapshot check
failed.

- The retest answers nothing more. It saves the verdict "failed", and page 3 offers only reject.
- The loop may change only prompt files, so it can't make that prompt edit pass.
- For `make check`, the terminal shows the last 20 lines of its output. Page 3 shows them again.

**If it stops before any model call,** its line says why:

- `No approved prompt edit is waiting. Run make loop-next to see the next step.`
- `Commit the history file first, so the base commit holds this prompt edit:`, then the git
  commands to run.
- A line starting with `The working tree has changes`: commit or remove the files it lists.
- A line ending in `is waiting for your decision on page 3. Run make loop-result.`
- A line holding `is applied with no retest result`: see "If the process was killed", below.
- A line starting with `Answer review is on`: blank `REVIEWER_MODEL` in `.env`.
- A line naming a setting: fill it in `.env`. `make loop-check` lists every missing one.
- A line holding `check against today's files`: the prompt edit no longer
  passes one of its checks against the prompt files as they are now. The
  line names the check and the reason. For example, a prompt edit accepted
  since then may have changed the same text. Reject it on page 2 with
  `make loop-review`.
- A line naming the prompt edit's answers file, groups file or `<time>-proposals.jsonl` file: that
  file is missing, or its bytes changed. The line says what to restore, or to draw the held-out questions
  for that pass.
- A line ending in `check the original pass before make loop-retest.`: the draw's answers file
  doesn't fit this prompt edit. For example, it lacks a target question, or one question is both a
  target and held out. Reject the prompt edit on page 2 with `make loop-review`.

**If it stops during the run,** after an error or Ctrl+C, it prints a line starting with
`The retest stopped:`, with the reason.

- If it had applied the prompt edit, it first restores the prompt file and the snapshots. It adds
  a `deferred` row to the history file. The line then says to commit the history file. The next
  `make loop-retest CONFIRM=1` picks the prompt edit again.
- If it stopped before applying the prompt edit, the line says `No file that Git tracks changed.`
- Either way, the answers already paid for stay in the folder.

**If the process was killed** after applying the prompt edit, it can't undo the prompt edit.

- `make loop-retest` and `make loop-next` then print a line holding
  `is applied with no retest result`, and a `git restore` command.
- If no retest is running, run that command. It returns the prompt file, the snapshots and the
  history file to the commit the retest started from.

### Keep or reject the prompt edit

The retest's rules give a verdict, but you decide what happens to the prompt edit, even against
the verdict. `make loop-result` opens page 3 for the retest waiting for your decision. First it checks
each file in the retest's folder against the SHA-256 that the retest saved, so the page shows
only evidence that hasn't changed since. It shows
what the prompt edit changed, and you accept it, reject it, or keep it for a later run. Accept keeps the prompt
edit in the prompt file. "Keep it for a later run" puts the old text back until a later retest.
The command calls no model and costs nothing.

```bash
# Start page 3 for the retest waiting for a decision, and open it; calls no model
make loop-result
```

- **What it prints:** a line starting with `Review page:`, then `Stop the server with Ctrl+C.` It
  opens that address in your browser. The address works like page 1's, with a new token each time.
- **On the page:**
  - **a summary at the top:** the verdict, and whether each of the three rules held. It lists the
    target questions fixed and those not reproduced, and the held-out questions that started
    failing. It lists the frozen 53 eval questions that started failing, each marked with how its
    retry went, and those that started passing. Then come the cut-off replies and the total cost;
  - the prompt edit's old and new text;
  - each rule, with its count, such as how many target questions the prompt edit fixed;
  - under the headings **Target questions**, **Held-out questions** and
    **The frozen 53 eval questions**, a line that says what those questions are for. It also says
    whether the judge model grades their answers or code checks score them;
  - for each target and held-out question: its passes out of 3, without and with the prompt edit.
    A word such as `fixed` or `started failing` follows. Then each answer, with the judge model's
    reason;
  - for the frozen 53 eval questions: their passes without and with the prompt edit, and the run
    the retest used without it. Then each question whose result changed, with both answers and the
    code checks that failed. That list doesn't say whether a handoff was missed or unneeded. So
    after a failed handoff check, the next line says which, from the saved row's
    `escalation_error`. It starts `Unneeded handoff:` or `Missed handoff:`. If the row records
    neither, no such line appears;
  - the cut-off replies, without and with the prompt edit. The answer model may write up to 700
    tokens per reply, unless `LLM_MAX_OUTPUT_TOKENS` changes it. When a reply runs into that limit,
    DeployDesk asks once more, with a larger limit: 1,400 tokens unless
    `LLM_TRUNCATION_MAX_OUTPUT_TOKENS` changes it. If that reply runs into its limit too, code
    hands the question off. None of the retest's three rules reads these counts. More cut-off
    replies with the prompt edit mean that it makes replies longer. Each retry costs one more
    model call, and time;
  - after a failed `make check`, the last 20 lines of its output;
  - the cost of each part, and the total.
- **The choices:** the verdict, under the page's heading, decides which ones the page offers.
  - After `Verdict: passed.`: accept or reject.
  - After `Verdict: failed.` because `make check` or the snapshot check failed: reject only. The
    prompt edit breaks the repository's own checks, and the loop may change only prompt files.
  - After `Verdict: failed.` from the rules, or after `No verdict.`: accept, reject, or keep it for
    a later run. Accept is then a decision against the verdict, as below.

  Pick one, add a reason, and press **Save decision**. A decision is final.
- **Accepting against the verdict:** when you pick accept, the page shows a warning. It names each
  rule that failed and the questions behind it, and suggests reject. To accept anyway, tick
  `I confirm the warning and want to accept against the verdict.`, and write a reason. The
  `accepted` row then holds `against_verdict: true`, with your reason.
  - Do this only after reading the answers the prompt edit broke. A prompt edit can fix more
    questions than it breaks, but one broken handoff can matter more than several fixed ones.
  - [ADR-0051](adr/0051-the-person-decides-on-page-3-against-the-verdict.md) explains why, with a
    prompt edit that fixed two questions but broke a handoff.
- **The reason:** at most 2,000 characters. It is optional, except when you accept against the
  verdict. The proposer model reads a reject reason the next time it writes a prompt edit for
  these target questions. So don't quote a held-out question
  in it. If the proposer model saw one, the retest would stop showing whether the prompt edit
  works on questions it never saw.
- **What each choice does:**
  - **Accept:** adds an `accepted` row to the history file. The prompt edit stays in the prompt
    file. Commit the prompt file, the snapshots and the history file.
  - **Reject:** writes the old text back into the prompt file, and adds a `rejected` row with your
    reason. Then it re-records the snapshots. Commit the history file.
  - **Keep it for a later run:** restores the files the same way, and adds a `deferred` row. The
    prompt edit stays approved. Commit the history file, and the next `make loop-retest` picks it
    again. You can still reject it on page 2, until you grade a new answers file.
- **Success:** after an accept, the page shows `Saved.` After a reject or a keep, it shows
  `Saved. The prompt file and the snapshots are back as they were.` The git commands follow. Press
  Ctrl+C. The terminal prints `Saved choices: 1.` and the same commands. Run them.
- **After you accept:** answers saved before the prompt edit came from older prompt files, so
  grouping skips them. Start the next round by collecting new answers. For a Docker container,
  build the image again first; for Cloud Run, deploy again. To undo the change later, use
  `make loop-revert`. After a deploy, record it with `make loop-deployed`.
  [The history of prompt changes](#the-history-of-prompt-changes) covers both.
- **If it stops:** the line says why.
  - `No retest is waiting for a decision. Run make loop-next to see the next step.`
  - A line naming a row number of the history file: see
    [The history of prompt changes](#the-history-of-prompt-changes).
  - `Retest file changed:`, `Retest file is missing or unreadable:` or
    `Retest file has no saved hash: summary.json`, then `Page 3 shows only evidence it has
    checked, so it can't open.`: a file in the retest's folder changed or went missing after the
    retest. Git doesn't keep that folder, so nothing can bring the file back. Reject the prompt
    edit without the page:

    ```bash
    # Reject the waiting prompt edit when page 3 can't check its files; calls no model
    make loop-result REJECT=1
    ```

    It puts the prompt file and the snapshots back, and saves a `rejected` row. The row's reason
    says that no one saw the evidence, because the proposer model reads reject reasons. Then it
    prints `Saved choices: 1.` and the commands that commit the history file. Run them.
  - `The retest's files match their saved hashes, so page 3 can show them.`: `REJECT=1` works
    only when the check fails. Run `make loop-result` and decide on page 3.
  - `Use REJECT=1, or leave REJECT out.`: `REJECT` takes no other value.
- **If the page doesn't save**, a line below the button says why:
  - `This retest isn't waiting for a decision. Reload the page.`
  - `The retest's files changed after this page opened. Run make loop-result again.`
  - `Choose one of the choices this page offers.`
  - `Keep the reason to 2,000 characters or fewer.`
  - `Confirm the warning to accept against the verdict.`: tick the box under the warning.
  - `Write a reason to accept against the verdict.`: write why you accept it anyway.
  - A line starting with `The prompt file couldn't be restored`, after a reject or a keep: every
    file is back as it was. The terminal shows the error.
  - A line starting with `The accept couldn't be saved`: the same, after an accept.
  - A line starting with `The prompt file no longer matches the history`: someone changed the
    prompt file after the retest. Undo that change, so the file holds the prompt edit as retested,
    then accept again.
  - `The server could not be reached. Check the terminal, then try again.`, or the browser's own
    network error: the server has stopped. Run `make loop-result` again, and open the address it
    prints.

### The history of prompt changes

A person must be able to see, and undo, every change the loop made to a prompt. So the history
file, `prompt_loop/data/history.jsonl`, records every change to DeployDesk's prompt files:
`answer_draft.txt`, `answer_repair.txt`, `answer_revision.txt` and `reviewer.txt`. Git keeps the
file, so it travels with the prompt files.

**What the rows hold.** Each row is one JSON line, and rows are only ever added.

- The first four rows hold each file's full text from the day the history started.
- Each later row records one step of a change, one choice on a review page, or a deploy.
- Five kinds of row also hold old and new text. Three are for a prompt edit: `suggested`,
  `refused` and `applied`. The other two are a hand edit, `outside_edit`, and a revert,
  `reverted`. A hand edit's row holds the whole file, before and after.

A retest adds an `applied` row when it applies the prompt edit, then a `retested` row with its
counts. The `retested` row also names the file of the frozen 53 eval questions,
`golden_53.jsonl`, with its SHA-256. Your decision on page 3 adds an `accepted`,
`rejected` or `deferred` row, and `make loop-result REJECT=1` adds a `rejected` row. A retest that stops after applying the prompt edit adds a `deferred`
row too.

When the history replays, a `rejected` or `deferred` row undoes the prompt edit that its `applied`
row made. A `reverted` row undoes an accepted change or a hand edit.

**The checks.** `make check` runs two checks on the history file:

- **Replay:** it rebuilds each of the four files from the rows, and compares them with the files
  in `src/deploydesk/prompts/`, byte for byte. A file changed without a row fails it.
- **Row fingerprints:** each row holds the SHA-256 of the history file's bytes before it. That
  fingerprint changes when any of those bytes change. So a changed or deleted row fails the check
  at the next row. The last row has no next row, so a change to it, or deleting it, goes
  unnoticed there. Replay catches it only when that row set or changed a prompt file's text.

**The commands.**

```bash
# List the changes, newest first; changes nothing
make loop-history
# Record a change you made by hand to one of DeployDesk's prompt files, with its reason
make loop-record-edit FILE=answer_draft.txt REASON="Say that renewals are not refundable"
# Undo an accepted change, or a recorded hand edit, with its reason
make loop-revert CHANGE=change-0001 REASON="The change broke a held-out answer"
# After a deploy, record your commit and the Cloud Run revision name you deployed
make loop-deployed REVISION=deploydesk-00042-xyz
```

None of these calls a model or costs anything, and none commits. A command that adds a row prints
the git commands that commit it.

- **Listing the changes:** `make loop-history` prints one line per change, newest first. The line
  gives the change id, the file, each kind of row so far, the time of the first row, and every
  reason. For example, `change-0001 answer_draft.txt suggested,fix_decision,applied,retested,rejected`,
  then the time and the reasons. Then it prints one line per deploy, starting with `deployed`.
  Before any change, it prints `No changes yet.`
- **Success:** `make loop-history` exits 0 after its list. The other three commands exit 0, and
  print a `git add` line and a `git commit` line. Run them.
- **Hand edits:** if you edit one of the four files yourself, `make check` fails. Its message names
  the file and the command to run. `make loop-record-edit` adds an `outside_edit` row, with the
  file's full text before and after, and your reason. It also rewrites the prompt snapshots, as
  `make record-prompts` does. The prompt snapshots, in `tests/prompt_snapshots.jsonl`, are saved
  copies of every full prompt, which a test compares. Commit the prompt file, the history file and
  the snapshots together.
- **Reverting:** `make loop-revert` works on an accepted change or a recorded hand edit. It refuses
  a change that is still being retested. It checks that the file still holds the change's new
  text exactly once. Then it writes the old text back, adds a `reverted` row, and rewrites the
  prompt snapshots. Commit the same three files.
- **Deploys:** run `make loop-deployed` after a deploy, with the revision name Cloud Run gave it.
  To see that name, run
  `gcloud run services describe deploydesk --project deploydesk --region europe-central2 --format='value(status.latestReadyRevisionName)'`.
  - The command refuses while a prompt file has uncommitted changes.
  - It also refuses while the history file has uncommitted changes, with one exception: deploy
    rows for `HEAD`, after the committed rows. So when two services are deployed from one commit,
    each gets its row before you commit the history file.
  - It records your local commit at `HEAD`, and can't check that Cloud Run runs that commit. So
    run it from the commit you deployed.
  - The row names that commit, the revision, and the changes accepted since the last such row.
- **Dates:** each row's `recorded_at` is the time code wrote the row. For a hand edit, that is
  when you recorded it, not when you made it.
- **If it stops:** the line says why.
  - A line such as `answer_draft.txt differs; run make loop-record-edit …`, from `make check`:
    record your hand edit with the command the line gives.
  - A line starting with `Set FILE`, `Set REASON`, `Set CHANGE` or `Set REVISION`: add or fix
    that setting.
  - `FILE is unchanged; edit the prompt before running make loop-record-edit.`: the file already
    matches its history, so there is nothing to record.
  - `Revert only an accepted change or a hand edit; finish its retest first.`: the command reverts
    only an accepted change or a recorded hand edit. It can't revert a change still under retest,
    or one already rejected, deferred or reverted.
  - `Commit prompt files and the history file, then run make loop-deployed again.`: commit first.
  - A line starting with `History is missing`: restore `prompt_loop/data/history.jsonl` from Git.
    The command that line names starts a new history from today's prompt files, without the
    earlier rows. So run it only if no history was ever committed.
  - A line naming a row number of the history file: the file fails a check at that row. Read
    what the line says is wrong. If you didn't mean to change the file, restore it from Git.
