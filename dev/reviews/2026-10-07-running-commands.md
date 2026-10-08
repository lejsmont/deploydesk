# Every command in the running guide, run once — 2026-10-07

`docs/running.md` holds every way to run and test DeployDesk. Before it replaced the old README
sections, its free commands were run in a clean clone of commit `7cd4667`, on macOS with Docker
24.0.6, Node 22.23.3 and Python 3.12.7. Commands that spend money or change cloud resources ran
only up to that point, or not at all; the last table lists them. This record lists what ran, what
failed, what changed in the guide, and what was not run.

## How the check ran

- Two scripts ran the commands in order and saved each exit status and the last lines of output.
  The scripts and their logs stay in the session scratch folder; this record keeps the results.
- No command reached a paid model. No API key was set in the shell, and `.env` held the
  placeholders from `.env.example`.
- Where the guide uses a placeholder, the check used a real value: the clone's own Python
  instead of `/path/to/venv/bin/python`, and saved run files from the main checkout instead of
  `YYYY-MM-DD` names.
- The clone used its own Docker Compose project name, so its database never touched the main
  checkout's.

## Results

| Part of the guide | Commands run | Result |
| --- | --- | --- |
| Option 1a, and the README's three commands | Python environment, install, load, ask with `--baseline` | All passed |
| Option 2a | Load, start the server, `/health` | Passed when followed in order (see finding 1) |
| Option 2b | Database, tables, load into Postgres, server, `/health`, change request, approve and reject over HTTP and in the terminal, history, approve again | All passed |
| Option 3 | Image build, container run, `/health` on port 8080, the Postgres variant | All passed |
| Option 4 | Read-only steps: service address, identity token, `/health` | `/health` returned 503 (see finding 2) |
| Option 5 | Install with the MCP extra, database, tables, `make test-mcp`, `make mcp`, Claude Code add, list and remove | All passed; Claude Code showed "Connected" |
| Test option 1 | `npm ci`, `make check` and each piece, `make record-prompts` with no diff, `make PYTHON=... check`, `make review-scan`, figure list, both secret scans, `make improvement-check` | All passed |
| Test option 2 | `make test-pgvector`, with the default and another report folder, `make stop-pgvector` | All passed |
| Test option 3 | Question count, stand-in scoring, report, `--results-json`, `--dataset` | All passed |
| Test option 4 | Real search model download and size check; `make eval-live` without prices; sample labels; compare labels with the judge | All passed; without prices, `make eval-live` stopped before any model call |
| The self-improvement loop | `diagnose`, `scan`, `decide`, `next`, `view`, `plan`, `approve-plan`, `brief`, `ingest`, `git diff master`, `measure`, `replan`, `close`, `regression`, both prompt links | All ran; `close` refused, as the guide says it must, because the test case didn't move from failed to passed (see finding 3) |
| Test option 6 | Review sheet from the sample and from a saved paid run, the decisions folder | All passed |
| Search modes and summaries | Load and score in both modes, `--count`, the paid command without its flag, load with and without summaries, Chroma and Postgres scores of the loaded index | All passed; without `--confirm-paid-api`, the summary writer stopped before reading a key |

## Findings, and what changed in the guide

1. **A health check can fail with no visible reason.** The server answers `/health` with `503`
   when the index was loaded in the other search mode. `curl --fail` hides the reason. The check
   hit this by loading with the real search model and then starting option 2a, which uses the
   stand-in. Followed from the top, option 2a works. The guide now says, after each health
   check, how to read the reason and how to fix it.
2. **The deployed service is not ready.** Its `/health` returned `503`, with the reason "health
   probe configured embedding mode 'local', but the loaded pgvector store was written with
   'hash'". The deploy command sets the real search model, and step 2 of option 4 loads with it,
   so the guide is right; the cloud database was last loaded with the stand-in. Running step 2's
   loading command again fixes it. That writes to the cloud database, so a person runs it.
3. **`plan` and `replan` need exact values.** The guide showed `--kind <kind>` and
   `--expected-metric <name>` without the allowed values, and a natural guess like
   `escalation_accuracy` fails. The guide now lists the allowed values for both.
4. **`git diff master` misses new files.** The implementer leaves its changes uncommitted, so a
   new file is untracked, and `git diff` doesn't show it. The guide now adds
   `git status --short`, and asks the reviewer to read new files too.
5. **The Cloud SQL instance runs all the time.** The guide said it "is stopped when idle", but
   its activation policy is `ALWAYS`, so it bills every hour. The guide now says to stop it when
   it isn't in use.

## What was not run, and why

| Commands | Why not | What was checked instead |
| --- | --- | --- |
| Asking a question with a real model: option 1b step 4, `/query` in options 2, 3 and 4, test option 5's ordinary and out-of-scope questions and its `--k 0` check, the real-model search example | Each makes a paid model call, which a person runs | The same paths without the model: the offline fallback, the stand-in model, and the change request, which makes no model call |
| `make eval-live`, the new-questions run, the judge, the summary writer with `--confirm-paid-api`, the loop's comparison run and its pending regression run | Paid model calls | Each stops before spending when its prices or its confirmation flag are missing |
| Option 4 steps 1 and 2: deploy, tunnel, and loading the cloud database | They change cloud resources, which a person does | The read-only parts of step 3 |
| Reading the API key from Secret Manager in option 4 step 3 | It reads a live secret | Not run |
| A successful `close` | It needs a case that a real fix moved from failed to passed | The refusal path, which matches the guide |
| Option 5 step 3b, Codex | Codex is not installed on this machine | Codex checks its own setup in the next review |

## Follow-up — 2026-10-08

- The person loaded the cloud database again with the real search model, through the tunnel:
  `EMBEDDINGS=local VECTOR_STORE=pgvector DATABASE_URL=... python3 -m src.ingest`. They report
  that the deployed service's `/health` then returned `"ready": true`. That fixes finding 2.
- The person then stopped the Cloud SQL instance, setting its activation policy to `NEVER`, so it
  no longer bills every hour (finding 5). While the instance is stopped, the deployed service's
  `/health` returns `503`, because it can't reach the database. That is expected.
