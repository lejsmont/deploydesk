# The repository before it opens — 2026-12-22

The repository on GitHub is private until T14. After that, anyone can read every file and every
commit. So Claude Code and Codex reviewed it first, each on its own. This record is for T13 in
`dev/milestones/milestone-13-ring11-live-mode.md`. It follows
`dev/skills/pre-publication-review.md`.

**What it covers.** Everything new since the tag `m8-ring6` that
[the review of the site's pages](2026-12-12-site.md) didn't cover. That tag is 339 commits and
613 files back. The review covers:

- live mode and its gateway;
- the code that answers a question;
- the prompt loop and the evaluation tools;
- the tests;
- the site's build, upload and check tools;
- the documents, the history and the CI workflow.

Both models read the site's pages again against one rule only: "Nothing on the site claims more
than was measured".

**What it may read but not rewrite.** These stay as they are:

- the committed ADRs, whose corrections go in `docs/adr/README.md`;
- the dated records in `dev/reviews/` and `evals/reports/`;
- the older entries of `LEARNINGS.md`;
- the history itself, by decision 20 of the milestone.

Line numbers below are those of `e264d3d`, before the fixes.

## What was checked

**By script.**

| Check | Result |
| --- | --- |
| `make check`, in a clean clone of `e264d3d` | Passed in 12 min 45 s. Statement coverage: 99.15%, against a floor of 98.50% |
| `make check`, in a clean worktree of `e264d3d` with every fix below | Passed. Statement coverage: 99.19%. Diagrams: 95, each passing. Site pages checked in the browser: 17 |
| `make review-scan`, on `e264d3d` | See the list after this table |
| `make secrets-scan` and `make history-scan` | No secret found. Their output is below |
| Every relative link | `make check` runs `test_every_relative_markdown_link_resolves` in `tests/test_threat_model.py`, and `test_every_markdown_heading_link_resolves` in `tests/test_readme.py`. Both passed |

What `make review-scan` found on `e264d3d`:

- **Sentences over 25 words: 66. Likely passives: 289.** The milestone's closing record, in T16,
  sorts both lists.
- **Unused code: 4.** All four are false. FastAPI calls the gateway's two exception handlers, and
  code writes or reads the two fields. `dev/review_tools/vulture_allowlist.py` now names each,
  with its reason.
- **Similar blocks of eight lines or more: 0.**
- **Lines the tests didn't run: 78 of 9,814 statements.** The scan left out the gateway, which is
  now fixed (no. 186). The reviews below raise each unrun line that refuses, limits,
  flags or classifies.

**By two models, each on its own.** Neither saw the other's list. Each asked one narrow question
at a time, module by module and then document by document:

1. Is it correct, and does it handle errors?
2. Is any code unused or repeated?
3. Do the names and the flow read clearly?
4. Can each test fail?
5. Is a comment or docstring out of date?

| Area | Claude Code | Codex |
| --- | --- | --- |
| Live mode and its gateway | a | 1 |
| The code that answers one question | b | 2 |
| The prompt loop and the evaluation tools | c | 3 |
| The tests | d | 4 |
| The site's build, upload and check tools | e | 5 |
| The documents for running DeployDesk | f1 | 6 |
| The documents on how DeployDesk works | f2 | 6 |
| The history and personal details | g | 6 |
| The CI workflow | g | 8 |
| The site's pages, against the claim rule | h | 7 |

Separate agents then checked each finding of both models against the code, the data or the saved
reports. Claude Code checked the history and the pages itself. No blocker held:

- Codex raised 9 blockers. Two became should-fix: page 3 of the prompt loop, and sending questions
  to Docker. The local paths became nits. The service account addresses aren't a leak (see "The
  history" below).
- Claude Code raised 1 blocker, an unrun refusal in the gateway's Firestore store. It became a
  should-fix.

The raw lists and the checks stay out of Git.

**By the commands, from a clean clone.** Claude Code cloned the repository from GitHub at
`e264d3d`. It ran every step of the README and `docs/running.md` that needs no paid call and no
cloud resource, in order:

- the README's three commands;
- options 1a, 2a, 2b, 3 and 5, and option 1b up to the check for a model key;
- test options 1, 2, 3, 9, 12, 13, 15, 16, 18 and 19 to 27, and test option 17 with the stand-in
  answer model;
- the free steps of test options 5, 6, 7, 10 and 11, and of "Add summary lines";
- "Run live mode on your computer", asking only the gateway on the same computer.

Test option 5 ran with a made-up key and a closed local port, so no request left the computer. It
read the paid and cloud steps against the code instead:

- option 4, Google Cloud Run;
- test options 4 and 8, which call a model, and test option 14, which checks the live site;
- the steps that ask a question in options 1b, 2a, 2b and 3;
- "Manage live mode" and "Deploy the gateway on Cloud Run".

Each step that ran printed what the document says, apart from the findings marked "clean run"
below. The first `make check` in the clone failed, through the reviewer's own fault: another step
wrote a file under `evals/results/` while it ran. The second passed, as the table above says.

**By the reader test.** A small model, `claude-haiku-5-5`, read one passage at a time with
`make reader-test`. It saw only the passage and its questions, never the answer key. The passages:

- the seven reader documents: the README, `running.md`, ARCHITECTURE, the threat model,
  `prompt-loop.md`, `reference.md` and the discovery brief;
- each ADR from ADR-0043 to ADR-0069, whole.

A reply has room for 4,096 tokens, and a longer document can overflow it. So for the five
longest documents, the passage is the part new since `m8-ring6`, at most about 700 lines.
`running.md` and ARCHITECTURE got two passages each. Claude Code wrote 3 to 5 questions for each
passage, with an answer key, and agents graded each reply against its key. The owner ran the 36
calls on 2026-12-22.

| Passages | Tests | Answers right | Tests failed |
| --- | --- | --- | --- |
| The seven reader documents | 9 | 44 of 45 | 2: `prompt-loop.md` and the discovery brief |
| ADR-0043 to ADR-0055 | 13 | 64 of 64 | 0 |
| ADR-0056 to ADR-0069 | 14 | 69 of 70 | 1: ADR-0060 |

A test fails when the text causes a wrong answer, or a false statement in the reply's summary.
The three failures, and what the replies read twice, are nos. 344 to 356 below. Their line numbers
are those of the documents after the fixes. ADR-0058's one answer that was only partly right came
from its question, which assumed a comparison that the ADR says nobody made.

The owner then ran the two fixed document passages again. Both passed: 5 of 5 answers right, and
no false statement in either summary.

The milestone first made the owner one of the readers, as `dev/skills/pre-publication-review.md`
asked. On 2026-12-22 the owner removed it from T13, from that skill, and from
`dev/skills/write-for-readers.md`. So no person answered the questions.

## The scans' output

`make secrets-scan` scans every commit on every branch and tag. Its output on `e264d3d`:

```text
INF 546 commits scanned.
INF scanned ~19211228 bytes (19.21 MB) in 2.77s
INF no leaks found
exit 0
```

`make history-scan` runs the same scan, and first lists three kinds of committed path:

```text
Committed .env* and *.log paths (all refs):
.env.example
Committed blobs larger than 1 MB (all refs):
Committed evals/results/ paths (all refs):
evals/results/sample-case-result.jsonl
INF 546 commits scanned.
INF scanned ~19211228 bytes (19.21 MB) in 1.93s
INF no leaks found
exit 0
```

This record leaves out each line's time of day. Both lists hold one file, and both files belong
there:

- `.env.example` holds the settings' names and placeholders, and no key.
- `evals/results/sample-case-result.jsonl` is a made-up sample row, with no address, path or key.

## The history

Claude Code read every commit on every branch and tag: 547 in all. `make secrets-scan` counts
546, because one commit, `aa58e5a`, only renames files. So it has no lines to scan.

- **Email addresses.** Commits before 2026-12-13 carry the owner's personal address: 512 of them.
  The owner agreed to publish it. From 2026-12-13, 34 commits use GitHub's no-reply address. One
  more, `5ea489e` of 2026-12-13, carries the personal address. It stays, because decision 20
  doesn't rewrite the history.
- **Files.** No `*.log` file and no saved answers file (`*-answers.jsonl`) was ever committed.
  `prompt_loop/tests/fixtures/saved_answer_2026_09_20.jsonl` holds one saved answer, on the
  made-up data, as a test fixture. It holds no address, path or key.
- **Never committed:** a `run.app` address, a billing account id, `.claude/settings*.json`, or the
  project number in a service account address or a resource path.
- **Local paths.** Four files held a path into the owner's home folder. Its folder name is the
  first name that every early commit already shows:
  - two reports in `evals/reports/`, committed in `c0805f7` and fixed the same day in `8ac3e7c`.
    The history keeps both commits;
  - `dev/milestones/t12-reviewer-measurement-runbook.md:75`. That line is now gone;
  - `dev/reviews/2026-10-03-mermaid-c4.md:200`. It stays, because a record isn't rewritten.
- **Service account addresses.** `docs/running.md` names them in its Cloud Run steps. They hold
  the project id `deploydesk`, and a project id isn't a secret: reaching the project needs a role
  that the owner grants.
- **Branches.** GitHub holds `master` and 18 feature branches, all merged into `master`. GitHub
  also holds the tags `m6-ring5`, and `m8-ring6` to `m12-ring10`.

## The CI workflow, for an open repository

`.github/workflows/ci.yml` runs its two jobs on `push` and on `pull_request`:

- **What a fork's pull request may run:** `make install`, the npm installs, `make check` and the
  browser checks, on GitHub's runners. It runs the pull request's own code. So a passing result on
  a changed check proves nothing until someone reads the change.
- **What it can reach:** nothing secret. The workflow never uses `pull_request_target`, so a
  fork's pull request gets a token that can only read, and no secrets. The repository has no
  Actions secrets, variables or environments. The workflow asks only for `contents: read`.
- **What it downloads:** the `secrets` job downloads gitleaks over HTTPS, and checks its SHA-256
  before it runs it.

The owner decided two GitHub settings for T14, right after opening (D13):

- require approval for every external contributor's workflow runs. GitHub can't show this setting
  while the repository is private;
- allow only GitHub's own actions to run.

## Every page against the claim rule

Both models read the 17 pages under `site/`, with their scripts and data. They asked whether a
sentence claims more than was measured, or more than follows from the code. Neither raised a claim
that [the site review](2026-12-12-site.md) or [the owner's reading](2026-12-21-t1-site-reading.md)
had already decided.

| Page | Rows in Claude Code's list | What changed |
| --- | --- | --- |
| Home page | 25 | Three sentences: the cost of a run whose tokens couldn't all be measured (D11), the monthly limit (D12), and a dropped connection |
| Read the question | 16 | None |
| Plan the next step | 11 | None |
| Look up the account | 12 | None |
| Search the policies | 20 | None |
| Write a draft | 15 | None |
| Check the result | 15 | None |
| Review, if switched on | 25 | None |
| Answer, or a handoff that the draft wrote | 7 | None |
| Decline | 11 | None |
| Hand off | 10 | None |
| How DeployDesk is tested | 16 | None |
| The prompt loop | 29 | None |
| Limits and cost | 10 | None |
| How DeployDesk is built | 14 | None |
| Policies | 4 | None |
| Account records | 5 | None |

Claude Code's list has 245 rows: 64 measured, 161 following from the code, 2 both, and 11 already
decided. The other 7 are findings: 6 broader than measured, and 1 not backed. Codex raised 4,
and grouped the claims that rest on one source. The findings are nos. 321 to 331 below.

## Findings

- **Raw findings: 433.** Claude Code's: 317. Codex's: 116.
- **Rows: 343.** A row holds every raw finding about the same problem. The reader test added
  nos. 344 to 356.
- **After checking:** blockers 0, should-fix 59, nits 228, and 56 that don't hold or were already
  decided.
- **Every should-fix is fixed.** D1 to D13 are the decisions that only the owner could make, on
  2026-12-22. Each row gives what the owner chose.

`Found by`: `C <file>:<line>` is a line in one of Claude Code's findings files, and `X<file>:<line>` a
line in one of Codex's. A row lists every raw finding about the same problem.

Severity is the severity after checking. `none` marks a finding that doesn't hold or was already
decided.

`Declined: nit.` means the finding holds but is minor. The review fixes a nit only in a file it
already edits, and only the nits the owner chose.

### Live mode

| No. | Found by | File and line | What was wrong | Severity | Decision |
| --- | --- | --- | --- | --- | --- |
| 1 | C a:8 | `src/deploydesk_gateway/app.py:93-94`, `limits.py:186-194` | A run counts against the code before its reservation, so a refused run still uses up one of the code's runs. | nit | Declined: nit. |
| 2 | C a:9 | `src/deploydesk_gateway/relay.py:121, 142-149` | When the identity token can't be fetched, nothing reaches the live service, yet the whole reservation stays spent. | nit | Declined: nit. |
| 3 | C a:10 | `src/deploydesk_gateway/relay.py:125-128` | The gateway's log line doesn't record which status the live service returned. | nit | Declined: nit. |
| 4 | C a:11 | `src/deploydesk_gateway/relay.py:43` | Deleting the `content-length` header has no `# why:`. | nit | Declined: nit. |
| 5 | C a:12 | `src/deploydesk_gateway/commands.py:252-258` | A malformed Firestore record is reported as a login problem. | nit | Declined: nit. |
| 6 | C a:13 | `src/deploydesk_gateway/settings.py:115-151, 191-212` | The settings module also formats money, escapes terminal text and reads addresses: more than one job. | nit | Declined: nit. |
| 7 | C a:14, X1:12 | `src/deploydesk_gateway/app.py:212` | The unused-code tool lists `invalid_input`, which FastAPI calls as an exception handler. | nit | Fixed: in the unused-code allowlist, with its reason. |
| 8 | C a:15, X1:13 | `src/deploydesk_gateway/app.py:218` | The unused-code tool lists `invalid_route`, which FastAPI calls for every 404 and 405. | nit | Fixed: in the unused-code allowlist, with its reason. |
| 9 | C a:19 | `Dockerfile:23` | `chown -R` lets the server's own user rewrite the policy documents and account records that it cites. | nit | Declined: nit. |
| 10 | C a:20 | `.dockerignore:6-7, 10` | Its patterns match only at the build folder's root, so nested `.DS_Store` and `__pycache__` files enter a local image. | nit | Declined: nit. |
| 11 | C a:24 | `src/deploydesk/app.py:157, 160` | The approval docstring calls the billing specialist `Operator`. | nit | Declined: nit. |
| 12 | C a:25, X1:14 | `src/deploydesk/query_stream.py:56` | The unused-code tool lists `tool_evidence_error`, a field that Pydantic writes. | nit | Fixed: in the unused-code allowlist, with its reason. |
| 13 | C a:26, X1:15 | `src/deploydesk/app.py:804` | No test runs the readiness check's refusal of a store other than PostgreSQL. | none | Already decided: `dev/reviews/2026-10-14-code.md` kept it as a backup check. |
| 14 | C a:27, X1:20 | `src/deploydesk/step_events.py:25` | No test runs an import that only the type checker reads. | none | Already decided: `dev/reviews/2026-12-12-code.md`. |
| 15 | C a:31, X1:16, C d:49 | `src/deploydesk/offline/live_service_check.py:192-193` | No test covers the refusal of a `SERVICE` that gcloud could read as a flag. | should-fix | Fixed: a test passes flag-shaped names and checks that gcloud never runs. |
| 16 | C a:32, X1:17 | `src/deploydesk/offline/stand_in_service.py:60-61` | No test runs the stand-in's handoff for a question outside the frozen 53 eval questions. | none | Doesn't hold: `test_own_question_gets_the_stand_in_handoff` runs it, in a subprocess. |
| 17 | C a:33, X1:18 | `src/deploydesk/offline/stand_in_service.py:128-132` | No test runs the lines that print the ready line. | none | Doesn't hold: the `stand_in` fixture asserts the ready line, in a subprocess. |
| 18 | C a:34, X1:19 | `src/deploydesk/offline/stand_in_service.py:153-164` | No test checks the clean-up after SIGTERM. | none | Doesn't hold: the `stand_in` fixture checks exit code 0 and that no temporary folder remains. |
| 19 | C a:38 | `src/deploydesk_gateway/firestore.py:67-73`, `limits.py:132-136`, `commands.py:188-196` | Each refresh reads every address block ever saved, so guesses from many addresses grow Firestore reads outside the monthly ceiling. | should-fix | Fixed: a refresh reads only blocks in force, with a test. |
| 20 | C a:39 | `docs/threat-model.md:550-553` | States as tested that a visitor can't forge an address, but the check on the domain was never made. | should-fix | D3. Fixed: the claim moved to the threat model's "What stays open". |
| 21 | C a:40 | `src/deploydesk_gateway/ask.py:85-97`, `relay.py:151-161` | The same line splitter is written twice in one package. | nit | Declined: nit. |
| 22 | C a:44 | `site/js/stream.js:63-68` | A run's request has no time limit, so a stalled connection leaves Send disabled until a reload. | nit | Declined: nit. |
| 23 | C a:49 | `dev/live-mode/gateway-env.yaml:1-20`, `.env.example:153-199` | The suggested gateway settings exist twice, with no test that they agree. | nit | Declined: nit. |
| 24 | X1:3, C a:55, X4:6 | `src/deploydesk/request_calls.py:120-139`, `src/deploydesk_gateway/cost.py:73`, `tests/gateway/test_cost.py:36` | A retried model call is settled at its last attempt's tokens, so the gateway gives back money the first attempt may have cost. | should-fix | D2. Fixed: a call that took more than one attempt reports unknown tokens, so the run keeps its whole reservation. |
| 25 | X1:4 | `src/deploydesk_gateway/relay.py:179` | An unmeasured run's receipt can show an allowance from before another run's reservation. | nit | Declined: nit. |
| 26 | X1:5, X6:12 | `src/deploydesk_gateway/relay.py:98`, `docs/reference.md:288` | The reference says the gateway's timeout lasts to its last line, but that line goes out after the limit. | nit | Fixed: the reference says the limit covers the call and the settling, and the last line goes out after it. |
| 27 | X1:6, X4:5 | `src/deploydesk_gateway/limits.py:177`, `tests/gateway/test_limits.py:305` | A failed block write clears the failed-attempt count, so guessing resumes after the next refresh; the test misses this. | nit | Fixed: the count clears only after the block is saved, and the test moves past a refresh. |
| 28 | X1:7 | `site/js/live.js:267` | A receipt can overwrite the allowance of a code entered while the run was going. | nit | Declined: nit. |
| 29 | X1:8 | `site/js/stream.js:87` | An ending out of order could read as a finished answer. | none | Doesn't hold: no code writes a second ending, or one out of order. |
| 30 | X1:9 | `site/js/stream.js:18` | An invalid UTF-8 byte in a stream could be replaced without notice. | none | Doesn't hold: both services write their JSON as ASCII only. |
| 31 | X1:10, X4:7 | `src/deploydesk_gateway/cost.py:102`, `tests/gateway/test_cost.py:78` | A stream with only `run_finished` is priced at zero, with no check against the trace's model calls. | none | Already decided: ADR-0069 prices a run from the tokens in DeployDesk's own lines. |
| 32 | X1:11 | `src/deploydesk/request_calls.py:60` | A comment says `abstention` where the term is decline. | nit | Declined: nit. |
| 33 | X6:13, C f1:31 | `src/deploydesk_gateway/settings.py:97-98`, `docs/reference.md:298` | The reference says the address-hash key differs from the Worker's secret, but nothing checked it. | should-fix | Fixed: the gateway won't start when the two are equal, with a test. |

### The request path

| No. | Found by | File and line | What was wrong | Severity | Decision |
| --- | --- | --- | --- | --- | --- |
| 34 | C b:8, C clean-run:508 | `src/deploydesk/answer.py:188-191`, `src/deploydesk/mcp_server.py:102` | The saved-ticket reply and the MCP tool's description use barred words (`pending proposal`, `operator`); two public recordings show the reply. | should-fix | D4. Fixed: both say ticket request and billing specialist; the two recordings keep the reply of their day. |
| 35 | C b:9 | `src/deploydesk/answer.py:173-178`, `tools.py:118-119`, `ingest.py:55-56` | Five numeric constants have a `# why:` that names nothing to re-measure. | should-fix | D9. Fixed: each names what to re-measure, and a test checks every numeric constant's `# why:`. |
| 36 | C b:10, C b:78 | `src/deploydesk/answer.py:318-319`, `proposals.py:205-209` | Two Raises sections leave out `ProposalPersistenceError`, and `answer_with_trace` leaves out the `RuntimeError` for a missing client. | should-fix | Fixed: the Raises sections name them. |
| 37 | C b:11 | `src/deploydesk/answer.py:222` | `PROMPT_BOUNDARY_MARKERS` is an alias that only tests read. | nit | Declined: nit. |
| 38 | C b:12 | `src/deploydesk/answer.py:895` | A docstring names the site's step "Read", which `answer.py` never defines. | nit | Declined: nit. |
| 39 | C b:13 | `src/deploydesk/answer.py:1149` | A docstring capitalises "Decline" as if it named something. | nit | Declined: nit. |
| 40 | C b:14 | `src/deploydesk/answer.py:278-279, 345-346`, `config.py:29-30` | Comments say "the frozen 53-case set", not the term. | nit | Fixed in `answer.py`, which this review already edited. Declined in `config.py`: nit. |
| 41 | C b:15 | `src/deploydesk/answer.py:351-403` | The offline fallback's docstrings and replies use its barred name and the barred word for a handoff. | nit | Declined: nit. |
| 42 | C b:16 | `src/deploydesk/answer.py:1137, 1486` | The same tuple of exceptions is written twice and could drift. | nit | Declined: nit. |
| 43 | C b:17 | `src/deploydesk/answer.py:41` | It imports three private functions from `obs.py` to build a near copy of its log fields. | nit | Declined: nit. |
| 44 | X2:7, C b:20 | `src/deploydesk/answer.py:888` | No test runs the refusal of a graph that ends without an answer run. | none | Already decided: `dev/reviews/2026-10-14-code.md`. |
| 45 | X2:8, C b:21 | `src/deploydesk/answer.py:1016` | No test runs the refusal of a plan that chose no action. | none | Already decided: `dev/reviews/2026-10-14-code.md` and `2026-11-08-code.md`. |
| 46 | X2:9, C b:22 | `src/deploydesk/answer.py:1025` | No test runs the refusal of a search with no query. | none | Already decided: `dev/reviews/2026-10-14-code.md` and `2026-11-08-code.md`. |
| 47 | X2:10, C b:23 | `src/deploydesk/answer.py:1049` | No test runs the refusal of a look-up with no planned call. | none | Already decided: `dev/reviews/2026-10-14-code.md` and `2026-11-08-code.md`. |
| 48 | X2:11, C b:24 | `src/deploydesk/answer.py:1104` | No test runs the refusal of a revision without its draft or critique. | none | Already decided: `dev/reviews/2026-10-14-code.md` and `2026-11-08-code.md`. |
| 49 | X2:12, C b:25 | `src/deploydesk/answer.py:1112` | A public call reaches the refusal to draft with no client, which no test covers; `dev/reviews/2026-10-14-code.md` kept it as unreachable. | should-fix | Fixed: a test calls `answer_with_trace` with `client=None`; this record corrects the earlier reason. |
| 50 | X2:13, C b:26 | `src/deploydesk/answer.py:1156` | No test runs the refusal of a check with no prompt or reply. | none | Already decided: `dev/reviews/2026-12-12-code.md`. |
| 51 | X2:14, C b:27 | `src/deploydesk/answer.py:1158` | No test runs the refusal of a check with no client. | none | Already decided: `dev/reviews/2026-12-12-code.md`. |
| 52 | X2:15, C b:28 | `src/deploydesk/answer.py:1242` | No test runs the refusal of a decline with no reason. | none | Already decided: `dev/reviews/2026-12-12-code.md`. |
| 53 | X2:16, C b:29 | `src/deploydesk/answer.py:1282` | No test runs the refusal of answer review with no checked draft. | none | Already decided: `dev/reviews/2026-10-14-code.md` and `2026-11-08-code.md`. |
| 54 | X2:17, C b:30 | `src/deploydesk/answer.py:1384` | No test runs the refusal of answer review that chose no route. | none | Already decided: `dev/reviews/2026-10-14-code.md` and `2026-11-08-code.md`. |
| 55 | X2:18, C b:31 | `src/deploydesk/answer.py:1672` | No test runs a graph node that has no storyboard step. | none | Already decided: `dev/reviews/2026-12-12-code.md`. |
| 56 | C b:35 | `src/deploydesk/obs.py:148` | A `# why:` describes later searches, which no longer happen since ADR-0057. | nit | Declined: nit. |
| 57 | C b:36 | `src/deploydesk/obs.py:86-90` | Two Args entries are in the reverse of the signature's order. | nit | Declined: nit. |
| 58 | X2:27, C b:39 | `src/deploydesk/obs.py:36-38` | No test runs the fallback for a log message that can't be formatted. | none | Doesn't hold: `tests/test_service_logging.py` runs it, in a subprocess. |
| 59 | X2:28, C b:40 | `src/deploydesk/obs.py:42-50` | No test runs the JSON line with fields, or its fallback. | none | Doesn't hold: the same subprocess test asserts both. |
| 60 | C b:44 | `src/deploydesk/tools.py:749` | The evidence join matches ids with case, while the look-up ignores case, so a mixed-case id stops a paid eval run. | should-fix | Fixed: one matcher that ignores case serves both, with a test. |
| 61 | C b:45 | `src/deploydesk/tools.py:26-29, 227-231, 257-261` | Each look-up's file name and id field are written twice. | nit | Declined: nit. |
| 62 | C b:46, X2:6 | `src/deploydesk/tools.py:1, 36-37` | The docstring and a comment say `operator` and `proposal` for the billing specialist and the ticket request. | nit | Declined: nit. |
| 63 | C b:47 | `src/deploydesk/tools.py:4-5` | A 30-word sentence hides who approves. | nit | Declined: nit. |
| 64 | C b:51 | `src/deploydesk/reviewer.py:202` | The answer-review prompt gets `proposal_id`, which the revision prompt drops. | nit | Declined: nit. |
| 65 | C b:52 | `src/deploydesk/reviewer.py:3, 93-99` | Docstrings use barred names for the answer model and the answer-review model. | nit | Declined: nit. |
| 66 | C b:56 | `src/deploydesk/prompts/answer_repair.txt:3-6` | The repair prompt puts the failed reply in no marked section, unlike the other prompts. | nit | Declined: nit. |
| 67 | C b:57 | `src/deploydesk/prompting.py:3` | The docstring leaves the proposer model out of the renderer's users. | nit | Declined: nit. |
| 68 | C b:61 | `src/deploydesk/llm.py:147-149, 341-343` | Each adapter repeats the 700-token default instead of using the config constant. | nit | Declined: nit. |
| 69 | C b:62 | `src/deploydesk/llm.py:3-4` | The docstring leaves out the proposer model and uses old names. | nit | Declined: nit. |
| 70 | C b:63 | `src/deploydesk/llm.py:576-581` | The proposer role with an OpenAI provider raises `KeyError`, not the error that names the setting. | nit | Declined: nit. |
| 71 | X2:23, C b:66 | `src/deploydesk/llm.py:98` | No test runs a protocol's empty body. | none | Already decided: `dev/reviews/2026-10-14-code.md` and `2026-11-08-code.md`. |
| 72 | X2:24, C b:67 | `src/deploydesk/llm.py:118` | No test runs a protocol's empty body. | none | Already decided: `dev/reviews/2026-10-14-code.md` and `2026-11-08-code.md`. |
| 73 | X2:25, C b:68 | `src/deploydesk/llm.py:167-168` | No test runs the error for a missing `anthropic` package. | none | Already decided: `dev/reviews/2026-10-14-code.md` and `2026-11-08-code.md`. |
| 74 | X2:26, C b:69 | `src/deploydesk/llm.py:368-369` | No test runs the error for a missing `openai` package. | none | Already decided: `dev/reviews/2026-10-14-code.md` and `2026-11-08-code.md`. |
| 75 | C b:73 | `src/deploydesk/config.py:188-220` | `LLMSettings` would print its API key in a repr or a traceback. | nit | Declined: nit. |
| 76 | C b:74 | `src/deploydesk/config.py:115` | An invalid `REQUEST_DEADLINE_SECONDS` gives an error that doesn't name the setting. | nit | Declined: nit. |
| 77 | C b:79 | `src/deploydesk/proposals.py:139-160, 211-218` | Two stores build a ticket request the same way, in two copies. | nit | Declined: nit. |
| 78 | X2:29, C b:82 | `src/deploydesk/proposals.py:502-508` | No test runs the PostgreSQL driver's import and connection. | none | Already decided: `dev/reviews/2026-11-08-code.md`; `make test-pgvector` runs them. |
| 79 | X2:30, C b:83 | `src/deploydesk/proposals.py:516-517` | No test runs the branch for a missing PostgreSQL driver. | none | Already decided: `dev/reviews/2026-10-14-code.md` and `2026-11-08-code.md`. |
| 80 | C b:87 | `src/deploydesk/schema.py:472-473` | Says "second review", but since ADR-0060 the failed review can be the third. | nit | Declined: nit. |
| 81 | C b:88 | `src/deploydesk/schema.py:325` | `TraceToolCall`'s docstring is jargon a reader can't act on. | nit | Declined: nit. |
| 82 | C b:92 | `src/deploydesk/retrieve.py:98, 151` | Two `k=4` defaults have no `# why:` and differ from the configured 8. | should-fix | Fixed: `k` is required, and the MCP server passes 4 with its `# why:`. |
| 83 | X2:5 | `src/deploydesk/answer.py:280, 347` | Two signatures default to a literal 8 beside `DEFAULT_RETRIEVE_K`. | nit | Fixed: both default to `DEFAULT_RETRIEVE_K`. |
| 84 | C b:93 | `src/deploydesk/retrieve.py:54`, `schema.py:347` | Docstrings say "supersession", a word the reader must look up. | nit | Declined: nit. |
| 85 | X2:44, C b:96 | `src/deploydesk/retrieve.py:409` | No test runs the empty result for no scores. | none | Already decided: `dev/reviews/2026-10-14-code.md` and `2026-11-08-code.md`. |
| 86 | C b:100 | `src/deploydesk/retrieval/pgvector_store.py:168` | `if chunks:` can never be false. | nit | Declined: nit. |
| 87 | C b:101 | `src/deploydesk/retrieval/chroma_store.py:49` | A `# why:` names a distant caller, not what the late import avoids. | nit | Declined: nit. |
| 88 | X2:31, C b:104 | `src/deploydesk/retrieval/chroma_store.py:98` | No test runs the empty result when Chroma returns no list. | none | Already decided: `dev/reviews/2026-10-14-code.md` and `2026-11-08-code.md`. |
| 89 | X2:32, X2:33, X2:34, C b:105 | `src/deploydesk/retrieval/pgvector_store.py:33, 38, 43` | No test runs a protocol's empty bodies. | none | Already decided: `dev/reviews/2026-10-14-code.md` and `2026-11-08-code.md`. |
| 90 | X2:35, C b:106 | `src/deploydesk/retrieval/pgvector_store.py:92` | No test runs the empty-table case, which needs PostgreSQL. | none | Already decided: `dev/reviews/2026-10-14-code.md` and `2026-11-08-code.md`; `make test-pgvector` runs it. |
| 91 | X2:36, C b:107 | `src/deploydesk/retrieval/pgvector_store.py:214` | No test runs the case of a missing load-record table, which needs PostgreSQL. | none | Already decided: `dev/reviews/2026-11-08-code.md`. |
| 92 | X2:37, C b:108 | `src/deploydesk/retrieval/pgvector_store.py:226` | No test runs the case of a load-record table with no row, which needs PostgreSQL. | none | Already decided: `dev/reviews/2026-11-08-code.md`. |
| 93 | X2:38, C b:109 | `src/deploydesk/retrieval/pgvector_store.py:338` | No test runs the case of no vector size for an empty table. | none | Already decided: `dev/reviews/2026-11-08-code.md`. |
| 94 | X2:39, X2:40, X2:41, X2:42, C b:110 | `src/deploydesk/retrieval/pgvector_store.py:345-346, 366-367, 389-390, 423-424` | No test runs the errors for a missing psycopg or pgvector package. | none | Already decided: `dev/reviews/2026-10-14-code.md` and `2026-11-08-code.md`. |
| 95 | X2:43, C b:111 | `src/deploydesk/retrieval/store.py:131` | No test runs a protocol's empty body. | none | Already decided: `dev/reviews/2026-10-14-code.md` and `2026-11-08-code.md`. |
| 96 | X2:19, X2:20, C b:112 | `src/deploydesk/embeddings.py:60, 65` | No test runs a protocol's empty bodies. | none | Already decided: `dev/reviews/2026-10-14-code.md` and `2026-11-08-code.md`. |
| 97 | X2:21, C b:113 | `src/deploydesk/embeddings.py:251-252` | No test runs the error for a missing `fastembed` package. | none | Already decided: `dev/reviews/2026-10-14-code.md` and `2026-11-08-code.md`. |
| 98 | X2:22, C b:114 | `src/deploydesk/ingest.py:46` | No test runs an import that only the type checker reads. | none | Already decided: `dev/reviews/2026-12-12-code.md`. |
| 99 | X2:3, C b:118 | `src/deploydesk/ingest.py:458-462` | A plain load records the same data version as a load with the chunk summaries, so a hand-run eval can become a retest's before-run. | should-fix | D1. Fixed: a load other than the adopted one records the data version `""`. |
| 100 | X2:4 | `src/deploydesk/ingest.py:222` | A policy edited during an ingest gets the new hash on an index of the old chunks. | nit | Declined: nit. |
| 101 | C b:119 | `src/deploydesk/ingest.py:458` | The `# why:` reads as if the hash leaves out summary files, but it includes one. | nit | Fixed: D1 rewrote the comment. |
| 102 | C b:120 | `src/deploydesk/ingest.py:222-226, 257-260` | Two values are written out twice, once for each store. | nit | Declined: nit. |
| 103 | C b:121 | `src/deploydesk/data_version.py:27-28` | The hash includes files that Git ignores, such as `.DS_Store`. | nit | Declined: nit. |
| 104 | C b:129 | `src/deploydesk/cli.py:53-55` | The docstring's exit codes don't match what the code returns. | should-fix | Fixed: the docstring states the codes that the code returns. |
| 105 | C b:130 | `src/deploydesk/cli.py:153` | The `--baseline` help uses a barred word and the offline fallback's barred name. | nit | Declined: nit. |
| 106 | C b:131 | `src/deploydesk/cli.py:160, 166, 253, 261` | Printed lines say `pending proposal` and `Proposal: <id>`, not ticket request. | nit | Fixed in part: the help texts say ticket request. The printed `Proposal: <id>` label stays: nit. |
| 107 | C b:137 | `src/deploydesk/prompts/proposer.txt:1, 3` | The proposer model's prompt says `passages`, not chunks. | nit | Declined: nit. |

### The prompt loop and evals

| No. | Found by | File and line | What was wrong | Severity | Decision |
| --- | --- | --- | --- | --- | --- |
| 108 | X3:3, X3:4, X4:4, C d:33, X6:14 | `prompt_loop/result.py:281-307`, `prompt_loop/tests/test_result.py:34`, `docs/prompt-loop.md:1452` | Page 3 trusted `summary.json` and the evidence files as found, not the `retested` row's hashes; a failed check rewritten as passed was offered accept. | should-fix | Fixed: page 3 checks every file against its saved hash and shows the checked bytes; tests change a file. |
| 109 | C c:14 | `prompt_loop/edit_checks.py:105-110` | A prompt edit whose new text is empty, or already in the file, passes the eight checks but can't be undone. | should-fix | Fixed: a ninth check requires the new text exactly once after the prompt edit, with tests. |
| 110 | C c:15 | `prompt_loop/review.py:118, 124, 126`, `result.py:208` | Page text says `Passages`, not chunks. | nit | Declined: nit. |
| 111 | C c:16 | `prompt_loop/answer.py:106`, `send.py:135`, `check.py:90` | Printed lines put a count before its label. | nit | Declined: nit. |
| 112 | C c:17 | `prompt_loop/check.py:33-34` | `make loop-check` leaves `loop-split` out of the commands that need two settings. | nit | Declined: nit. |
| 113 | C c:18 | `prompt_loop/check.py:43`, `settings.py:32-34` | `make loop-check` accepts a proposer provider that `make loop-propose` refuses. | nit | Declined: nit. |
| 114 | C c:19 | `prompt_loop/edit_checks.py:121, 125`, `review.py:88-91, 376`, `result.py:314` | Messages hard-code limits that constants beside them already hold. | nit | Declined: nit. |
| 115 | C c:20 | `prompt_loop/history.py:67-69`, `split.py:19` | `HELD_OUT_COUNT` lives in a module that never reads it, so a test's monkeypatch changes nothing. | nit | Declined: nit. |
| 116 | C c:21 | `prompt_loop/review.py:59-60` | A docstring speaks in the future tense of a step that already reads the file. | nit | Declined: nit. |
| 117 | C c:22, X3:9 | `prompt_loop/propose.py:297-298` | The prompt loop's `proposals` file is appended with no flush or repair, so a half-written line breaks page 2. | nit | Declined: nit. |
| 118 | C c:23 | `prompt_loop/retest.py:538`, `result.py:356`, `next_step.py:28-29` | Three commands rebuild the same two paths. | nit | Declined: nit. |
| 119 | X3:16, C c:27 | `src/deploydesk/offline/chunk_summaries.py:150` | No test runs the line that reads the model name for a restart check. | none | Already decided: `dev/reviews/2026-11-21-code.md`. |
| 120 | X3:17, C c:28 | `src/deploydesk/offline/eval.py:792` | No test runs the refusal of a live run with no configuration. | none | Already decided: `dev/reviews/2026-10-14-code.md` and `2026-11-08-code.md` kept it as a backup check. |
| 121 | X3:18, C c:29 | `src/deploydesk/offline/eval.py:1343` | No test runs the refusal of an unknown runner, which an earlier check already refuses. | none | Already decided: `dev/reviews/2026-10-14-code.md` and `2026-11-08-code.md` kept it as a backup check. |
| 122 | X3:19, C c:30 | `src/deploydesk/offline/eval.py:1893` | No test runs the case of a report name that the pattern doesn't match. | none | Already decided: `dev/reviews/2026-10-14-code.md` and `2026-11-08-code.md` kept it as a backup check. |
| 123 | X3:20, C c:31 | `src/deploydesk/offline/eval.py:1921` | No test runs the refusal of live usage lines with no provider, model or prices. | none | Already decided: `dev/reviews/2026-10-14-code.md` and `2026-11-08-code.md` kept it as a backup check. |
| 124 | C c:35 | `src/deploydesk/offline/judge.py:598-619` | For a prompt-loop answer, a failed row from the judge model blames the current corpus, which wasn't read. | nit | Declined: nit. |
| 125 | C c:36 | `src/deploydesk/offline/categories.py:490-496` | Column headings hard-code 53 and 18, so each new question needs a change to the code. | nit | Declined: nit. |
| 126 | C c:37 | `src/deploydesk/offline/categories.py:398-399` | An unreadable run file gets the wrong message. | nit | Declined: nit. |
| 127 | C c:38 | `src/deploydesk/offline/eval_rank_report.py:73-74, 100-112`, `corpus_rank_check.py:297` | Report text says cases, not questions. | nit | Declined: nit. |
| 128 | C c:39 | `src/deploydesk/offline/eval_rank_report.py:175, 183` | With an answer window of 1, a line reads "ranks 1 or 1". | nit | Declined: nit. |
| 129 | C c:40 | `src/deploydesk/offline/chunk_summaries.py:321-325` | A run-time check tests that a module constant is positive. | nit | Declined: nit. |
| 130 | C c:41 | `src/deploydesk/offline/review_sheet.html:178, 238-240` | Four new strings say `The judge`, not the judge model. | nit | Declined: nit. |
| 131 | C c:45 | `src/deploydesk/offline/eval.py:1811-1830` | `_regression_note` keeps branches that `main` can't reach. | nit | Declined: nit. |
| 132 | C c:46 | `src/deploydesk/offline/eval.py:557, 560` | Report text says cases and gold labels, not questions and answer keys. | nit | Declined: nit. |
| 133 | X3:5, X4:8 | `prompt_loop/retest.py:430`, `prompt_loop/tests/test_review.py:773` | A prompt edit can be applied after its page-2 approval is withdrawn during the retest's paid runs. | nit | Declined: nit. |
| 134 | X3:6 | `prompt_loop/retest.py:421` | Two retests at once both pay for the before side, and then one stops. | nit | Declined: nit. |
| 135 | X3:7 | `prompt_loop/review.py:397` | Page 1 can change a choice while the proposer model's call runs. | nit | Declined: nit. |
| 136 | X3:8, X4:9 | `prompt_loop/history.py:381`, `prompt_loop/tests/test_history.py:514` | The prompt-file allowlist checks names, but a write follows a symbolic link. | none | Doesn't hold: whoever can plant the link can already change the code the person runs. |
| 137 | X3:10 | `prompt_loop/send.py:43` | Sends to Docker pass `X-API-Key` through any proxy set in the environment. | should-fix | Fixed: the Docker destination ignores environment proxies, with a test. |
| 138 | X3:11 | `prompt_loop/read_logs.py:306` | On a failed Docker log read, it prints the first merged line, which may be a log line. | nit | Declined: nit. |
| 139 | X3:12 | `prompt_loop/group.py:166` | Saved groups aren't checked against today's prompt version and answer model. | nit | Declined: nit. |
| 140 | X3:13 | `src/deploydesk/offline/validation.py:427`, `docs/running.md:2397-2403` | The steps that check the judge model ask a person to type labels into a data file, which AGENTS.md rules out. | should-fix | D5. Fixed: `running.md` marks those optional steps as parked, naming the parked milestone. |
| 141 | X3:14 | `src/deploydesk/offline/corpus_rank_check.py:167` | Two old runs that both lack a question-set hash pass the comparison. | nit | Declined: nit. |
| 142 | X3:15 | `src/deploydesk/offline/index_parity.py:183` | The check passes when both searches return no chunks. | nit | Declined: nit. |

### Tests

| No. | Found by | File and line | What was wrong | Severity | Decision |
| --- | --- | --- | --- | --- | --- |
| 143 | C d:17 | `src/deploydesk_gateway/firestore.py:177` | No test checks the refusal of a negative month total. | should-fix | Fixed: the malformed-values test adds a negative month. |
| 144 | C d:18 | `src/deploydesk_gateway/app.py:134` | No test sends a body nested deeply enough to raise `RecursionError`. | should-fix | Fixed: a test sends `[` × 10,000; the proposed 5,000 couldn't fail. |
| 145 | C d:19 | `src/deploydesk_gateway/app.py:134` | No test covers a visitor who leaves while the body is read (`ClientDisconnect`). | should-fix | Fixed: a test sends part of a body, then a disconnect. |
| 146 | C d:20 | `src/deploydesk_gateway/app.py:204` | No test checks that an unknown path with no secret gets 403. | should-fix | Fixed: probes with no secret expect `forbidden`. |
| 147 | C d:21 | `src/deploydesk_gateway/limits.py:173-175` | No test reaches the clamp that ends a block at `datetime.max`. | should-fix | Fixed: a test uses the longest block that the settings accept. |
| 148 | C d:22 | `src/deploydesk_gateway/app.py:47` | No test sends two `Origin` headers. | nit | Declined: nit. |
| 149 | C d:23 | `src/deploydesk_gateway/settings.py:249` | No test reaches the leading-space half of the header check. | nit | Declined: nit. |
| 150 | C d:24 | `src/deploydesk_gateway/limits.py:166-167` | No test reaches the early return for a block that another request just started. | nit | Declined: nit. |
| 151 | C d:25 | `tests/gateway/test_clock.py:12` | The docstring says the test checks month names, but it doesn't. | nit | Declined: nit. |
| 152 | C d:26 | `tests/gateway/test_commands.py:472, 492` | A broken quoting guard would write `/tmp/x`, outside the test's folder. | nit | Declined: nit. |
| 153 | C d:27, C d:67 | `tests/gateway/test_ask.py:17`, `tests/test_live_serve.py:239, 246` | Expected lines copy the prices date from `.env.example`, so a new date breaks unrelated tests. | nit | Declined: nit. |
| 154 | C d:31 | `prompt_loop/review.py:404` | No test reaches the server-copy half of page 1's hash check. | should-fix | Fixed: a test posts a rewritten groups file's new hash and expects a refusal. |
| 155 | C d:32 | `prompt_loop/review.py:367-368` | No test posts a refused prompt edit's id to page 2. | should-fix | Fixed: a test posts it and expects a refusal that writes nothing. |
| 156 | C d:34 | `prompt_loop/send.py:65-66` | No part of the Cloud Run address check is tested on its own. | should-fix | Fixed: a test refuses each kind of wrong address. |
| 157 | C d:35 | `prompt_loop/tests/test_history.py:447-448` | Two parameter cases return before any assert. | nit | Declined: nit. |
| 158 | C d:36 | `prompt_loop/history.py:124` | No test gives a `retested` row an unknown verdict. | nit | Declined: nit. |
| 159 | C d:37 | `prompt_loop/judge.py:79` | No test gives a saved answer a blank `case_id`. | nit | Declined: nit. |
| 160 | C d:38 | `prompt_loop/tests/test_review.py:35` | A fixture's docstring is out of date. | nit | Declined: nit. |
| 161 | C d:39 | `prompt_loop/tests/test_retest.py:160, 174` | The same fixture file is loaded twice. | nit | Declined: nit. |
| 162 | C d:40 | `prompt_loop/tests/test_retest.py`, `test_answer.py`, `test_send.py`, `test_saved_answers.py` | Tests pin counts and costs from real files, so a new measurement breaks them with no hint. | nit | Declined: nit. |
| 163 | C d:41 | seven fixtures in `prompt_loop/tests/` | Seven fixtures each copy the prompt files and start a history file. | nit | Declined: nit. |
| 164 | C d:42 | eight tests in `prompt_loop/tests/` | Eight tests print to the terminal through `capsys.disabled()`. | nit | Declined: nit. |
| 165 | C d:43 | `prompt_loop/tests/test_retest.py:1`, `test_next_step.py:18` | Two docstrings use barred terms. | nit | Declined: nit. |
| 166 | C d:47 | `src/deploydesk/offline/demo_record.py:541` | No test checks that a stand-in recording drops `REVIEWER_MODEL`. | should-fix | Fixed: a test sets `REVIEWER_MODEL` and checks that answer review stays off. |
| 167 | C d:48 | `tests/offline/test_live_image_check.py:70` | The assert on the argument refusal can't fail. | should-fix | Fixed: its own test checks the printed line and that Docker never runs. |
| 168 | C d:50 | `src/deploydesk/offline/review_sheet.py:296-298` | No test sends a judge model's row with an answer index out of range. | none | Doesn't hold: `test_review_refuses_invalid_answer_index` in `prompt_loop/tests/test_judge.py` covers it. |
| 169 | C d:51 | `src/deploydesk/offline/live_service_check.py:49` | Only the secret-name half of the forbidden-name check is tested. | nit | Declined: nit. |
| 170 | C d:52 | `src/deploydesk/offline/demo_record.py:584-593` | No test makes a second recording fail partway. | nit | Declined: nit. |
| 171 | C d:53 | `tests/offline/test_demo_record.py:867-868` | The docstring says the folder can be absent, and the loop would then check nothing. | nit | Declined: nit. |
| 172 | C d:54 | `tests/offline/test_demo_record.py:1, 136` | Docstrings use a barred word for the stand-in answer model. | nit | Declined: nit. |
| 173 | C d:55 | `tests/offline/test_live_service_check.py:36, 48`, `test_live_image_check.py:43` | Paths are relative to the working folder, so pytest started elsewhere fails. | nit | Declined: nit. |
| 174 | C d:56 | `tests/offline/test_live_service_check.py:278, 281`, `test_corpus_rank_check.py:345, 353` | `make` runs with no `cwd=` and no timeout. | nit | Declined: nit. |
| 175 | C d:57 | `tests/offline/test_live_service_check.py:270-284`, `tests/gateway/test_commands.py:485-502`, `tests/test_live_serve.py:516-524` | The same Make-target test is copied three times. | nit | Declined: nit. |
| 176 | C d:58 | `tests/offline/test_categories.py:257-268` | One pattern covers three cases' messages. | nit | Declined: nit. |
| 177 | C d:63 | 17 test modules | 26 imports take helpers from other test modules, which `dev/skills/write-tests.md` rules out. | should-fix | D8. Fixed: the helpers moved to `conftest.py` or helper modules, and a test refuses a new such import. |
| 178 | C d:64 | `conftest.py`, `tests/conftest.py`, `tests/gateway/test_settings.py` | Three parsers of `.env.example` follow different rules. | nit | Declined: nit. |
| 179 | C d:65 | `src/deploydesk_gateway/settings.py:32` | No test checks that the settings' repr leaves out the secrets. | nit | Declined: nit. |
| 180 | C d:66 | `src/deploydesk_gateway/relay.py:79-82, 101-104` | Two disconnect paths have no test. | nit | Declined: nit. |
| 181 | C d:68 | `tests/test_service_logging.py:31-42` | The subprocess has no timeout and no `cwd=`. | nit | Declined: nit. |
| 182 | C d:69 | `tests/test_app.py:177-181` | A test's name promises more than it asserts, and a newer test covers the case. | nit | Declined: nit. |
| 183 | C d:70 | `tests/test_demo_hosting_check.py:536-537` | The docstring names one of the test's four checks. | nit | Declined: nit. |
| 184 | C d:71 | `tests/test_answer.py:2310`, `tests/test_app.py:1828` | `_answer_json` is copied in two files. | nit | Declined: nit. |
| 185 | C d:72 | eight older test docstrings | Older docstrings use barred terms. | nit | Declined: nit. |
| 186 | C c:50, X4:3 | `dev/review_tools/scan.py:119-121` | The review scan's list of unrun lines leaves out the gateway. | should-fix | Fixed: the scan includes the gateway, with a test, and four false unused-code claims are allowlisted. |

### The site's tools

| No. | Found by | File and line | What was wrong | Severity | Decision |
| --- | --- | --- | --- | --- | --- |
| 187 | C e:7, X5:9 | `src/deploydesk/offline/demo_data.py:133` | The unused-code tool lists `switch_shown_on`, which `site/js/home.js` reads. | nit | Fixed: in the unused-code allowlist, with its reason. |
| 188 | C e:11 | `src/deploydesk/offline/demo_record.py:405-406` | A data-version mismatch exits 2 with no run-log row. | nit | Declined: nit. |
| 189 | C e:17 | `dev/demo-design/tools/upload.py:156` | A Wrangler config without `name` ends in a traceback that shows local paths. | nit | Declined: nit. |
| 190 | C e:18 | `Makefile:300-306, 318-319` | Three targets put typed values straight into the shell recipe. | nit | Declined: nit. |
| 191 | C e:24 | `dev/demo-design/hosting-check/` | No tool uses the folder any more. | nit | Declined: nit. |
| 192 | C e:25 | `dev/demo-design/tools/measure-prototypes.mjs:594` | `make demo-prototype-measure` fetches three.js from an outside CDN. | none | Declined: no change needed; the file is pinned by its hash and the request carries no project data. |
| 193 | C e:31 | `site/js/run.js:19, 26-29` | Words a visitor types can show as account facts that DeployDesk added. | nit | Declined: nit. |
| 194 | C e:32 | `site/js/back-link.js:17-19` | The id pattern is narrower than the recording format allows. | nit | Declined: nit. |
| 195 | C e:38 | `dev/demo-site/checks/check.mjs:47` | Names "F13" with no pointer to its milestone. | nit | Declined: nit. |
| 196 | C e:39 | `dev/demo-site/checks/` (six files) | Widths, modes, a helper and the 150 kB limit are copied across the check files. | nit | Declined: nit. |
| 197 | C e:43 | `dev/demo-design/tools/hosting_check.py:255-258` | Without `OPEN=1`, the check loads all of `.env` into curl's environment. | nit | Declined: nit. |
| 198 | C e:44 | `dev/demo-design/tools/hosting_check.py:325-351` | The check compares headers, never bytes, so an old upload passes. | nit | Declined: nit. |
| 199 | C e:48 | `dev/demo-design/fonts/source-sans-3/LICENSE`, `source-serif-4/LICENSE` | Both licences name Google Inc., but the fonts are Adobe's. | should-fix | D7. Fixed: both files hold the upstream licence text. |
| 200 | X5:3 | `dev/demo-design/tools/upload.py:167` | Wrangler reads `site/` again after the checks, so a later change could reach the upload. | nit | Declined: nit. |
| 201 | X5:4 | `dev/demo-design/tools/upload.py:175` | A failed upload prints Wrangler's output unfiltered. | nit | Declined: nit. |
| 202 | X5:5 | `dev/demo-design/tools/upload.py:43` | A second route beside the Custom Domain passes the check. | nit | Declined: nit. |
| 203 | X5:6 | `src/deploydesk/offline/demo_data.py:387` | The export reads fixture files through symbolic links. | nit | Declined: nit. |
| 204 | X5:7 | `src/deploydesk/offline/demo_recording.py:97` | The key check finds only keys loaded on this machine. | nit | Declined: nit. |
| 205 | X5:8 | `site/js/back-link.js:45` | Without the Navigation API, the back link can go to an earlier heading. | nit | Declined: nit. |
| 206 | C clean-run:499 | `dev/demo-design/prototypes/drawing.js` | `route()` had no path for two new arrows, so all six prototypes failed to load. | should-fix | Fixed: `route()` draws both, three dead paths are gone, and a test matches its paths with the storyboard. |

### Documentation

| No. | Found by | File and line | What was wrong | Severity | Decision |
| --- | --- | --- | --- | --- | --- |
| 207 | C f1:8 | `docs/reference.md:195-213` | No rows for the answer-review model's two prices. | should-fix | Fixed: two rows added. |
| 208 | C f1:9 | `docs/reference.md:173-174` | The answer model's price rows leave out `make demo-record`. | nit | Declined: nit. |
| 209 | C f1:10 | `docs/reference.md:34-36` | The list of commands that read `.env` leaves out three. | nit | Declined: nit. |
| 210 | C f1:11 | `.env.example:27` | The shared-settings comment leaves out the proposer model and the reader test. | nit | Declined: nit. |
| 211 | C f1:12, X6:18 | `.env.example:124` | Speaks of "future mutating routes", but the budget already covers every route that needs the API key. | nit | Declined: nit. |
| 212 | C f1:13, X6:19 | `.env.example:129-130` | Names only `/query` for logged text, but `/query/stream` logs it too. | nit | Declined: nit. |
| 213 | C f1:14 | `.env.example:93` | Names a "paired run" the reader can't find, and a barred name. | nit | Declined: nit. |
| 214 | C f1:15 | `.env.example:83-91` | Comments use barred names for the answer-review model. | nit | Declined: nit. |
| 215 | C f1:16 | `.env.example:129` | Says `passages`, not chunks. | nit | Declined: nit. |
| 216 | C f1:17 | `.env.example:114` | Says `Proposal files` for improvement plans. | nit | Declined: nit. |
| 217 | C f1:20 | `docs/reference.md:376-378` | "that comparison" points at nothing. | nit | Declined: nit. |
| 218 | C f1:23 | `docs/reference.md:752-754` | No row for `make demo-record`, which can make paid calls. | should-fix | Fixed: a row added. |
| 219 | C f1:24 | `docs/reference.md:854` | The `make typecheck` row leaves out the demo site's tools. | nit | Declined: nit. |
| 220 | C f1:25 | `docs/reference.md:831` | Names a count of fresh questions that will go stale. | nit | Declined: nit. |
| 221 | C f1:28 | `docs/reference.md:45` | Live mode is used but never defined. | should-fix | Fixed: defined at its first use. |
| 222 | C f1:29 | `docs/reference.md:153` | "step events" isn't explained. | nit | Declined: nit. |
| 223 | C f1:30 | `docs/reference.md:230` | The folder that holds `passage.md` appears only later. | nit | Declined: nit. |
| 224 | C f1:32 | `.env.example:8, 14, 48, 50, 87, 105` | Comments lean on history that a newcomer doesn't have. | nit | Declined: nit. |
| 225 | C f1:45 | `docs/running.md:1690-1692` | Gives the wrong order for the page lines. | nit | Declined: nit. |
| 226 | C f1:46, C clean-run:501 | `docs/running.md:2071-2072, 2094` | Doesn't say which earlier report 3b compares with, or that `--results-json` in another folder compares with nothing. | should-fix | Fixed: both are stated. |
| 227 | C f1:47 | `docs/running.md:2057` | "well under a minute" has no source. | nit | Declined: nit. |
| 228 | C f1:50 | `docs/running.md:2900` | Option 9's "You need" leaves out Make and npm. | nit | Declined: nit. |
| 229 | C f1:51 | `docs/running.md:2609-2764` | "the 18 new questions" will go stale in a guide. | nit | Declined: nit. |
| 230 | C f1:54, C f1:55, C f1:56 | `docs/running.md:3030-3033, 3133-3135, 3273-3276` | Three sections speak of the demo site in the future tense, though it exists. | should-fix | Fixed: the three describe the site as it is. |
| 231 | C f1:57 | `docs/running.md:3165-3169, 3293` | Options 12 and 13 don't list Make. | nit | Declined: nit. |
| 232 | C f1:58 | `docs/running.md:3062` | Cites ADR-0057 where the reader needs what changed. | nit | Declined: nit. |
| 233 | C f1:59 | `docs/running.md:2126-2127` | Uses "the gate" before defining it. | nit | Declined: nit. |
| 234 | C f1:60 | `docs/running.md:1547` | Option 1's row leaves out the browser checks. | nit | Declined: nit. |
| 235 | C f1:70 | `docs/running.md:3649-3650, 3676` | The `www` example names a file that the check never requests. | nit | Declined: nit. |
| 236 | C f1:71 | `docs/running.md:3381-3384` | Counts two failed attempts even with live mode off, when they count none. | nit | Declined: nit. |
| 237 | C f1:72 | `docs/running.md:3590` | One gcloud command lacks `--project`, and "You need" lacks gcloud. | nit | Declined: nit. |
| 238 | C f1:73 | `docs/running.md:3726-3727` | Leaves out that the address must start with `deploydesk-gateway-`. | nit | Declined: nit. |
| 239 | C f1:76 | `docs/running.md:3803-3805` | "as described below" has no link, and the steps are 2,550 lines away. | nit | Declined: nit. |
| 240 | C f1:77 | `docs/running.md:3936-3937` | Doesn't say what turns answer review on for a recording. | nit | Declined: nit. |
| 241 | C f1:80, C clean-run:500 | `docs/running.md:4074` and eight copies | Options 19-27 name two sets of libraries, but `make demo-site-check` needs three, and Node 22.19. | should-fix | Fixed: all nine places name Node 22.19 and the three sets. |
| 242 | C f1:81 | `docs/running.md:4295` | Gives the wrong order for the printed lines. | nit | Declined: nit. |
| 243 | C f1:84 | `docs/running.md:4949` | An example names a question id. | nit | Declined: nit. |
| 244 | C f1:87 | `docs/running.md:5010-5011` | Gives "the repository is private" as a reason, which opening the repository at T14 makes false. | nit | Declined: nit; true until T14 opens the repository. Carried to T14. |
| 245 | C f1:90 | `docs/running.md:3613` | Sample output shows a measured value. | nit | Declined: nit. |
| 246 | C f1:101 | `docs/running.md:5420` | Says visitors use access codes on the site, which shows live mode only on local hosts. | none | Doesn't hold: T14 turns the switch on for the domain before the repository opens. |
| 247 | C f1:102 | `docs/running.md:5478-5479` | Says a `$` in a value runs nothing, but the shell reads it inside double quotes. | should-fix | Fixed: tells the reader to put a value that holds `$` in single quotes. |
| 248 | C f1:103 | `docs/running.md:5607` | "the gateway's secret" could mean either of two secrets. | nit | Declined: nit. |
| 249 | C f1:104 | `docs/running.md:5639-5643` | The `ALL=1` block skips its dry run. | nit | Declined: nit. |
| 250 | C f1:108 | `docs/running.md:6042-6043` | The budget alert's sentence can read as if it counts model calls. | nit | Declined: nit. |
| 251 | C f1:109 | `docs/running.md:5726-5737` | The gateway's "You need" leaves out Python, Git, Make, gcloud, curl and a Node version. | nit | Declined: nit. |
| 252 | C f1:110 | `docs/running.md:6015-6016` | "a third check … blocks yours" seemed to miscount the failed attempts. | none | Doesn't hold: counting only checks with live mode on, the third reaches the block. |
| 253 | C f1:111 | `docs/running.md:6075` | Step 10's cost isn't in bold. | nit | Declined: nit. |
| 254 | C f1:119 | `docs/running.md:6373-6374` | Leaves out the settings that a provider using OpenAI's request format needs. | should-fix | Fixed: names `LLM_PROVIDER=openai`, `LLM_BASE_URL` and `LLM_OUTPUT_TOKEN_PARAMETER`. |
| 255 | C f1:120 | `docs/running.md:6423-6424` | Doesn't say that making the recordings again costs money. | nit | Declined: nit. |
| 256 | C f1:124 | `docs/running.md:5532` | "reservation" is never defined. | nit | Declined: nit. |
| 257 | C f1:125 | `docs/running.md:5715-6109` | The gateway's steps don't tell the reader to replace the project's names. | nit | Declined: nit. |
| 258 | C f1:155, X6:10 | `docs/running.md:58-59` | Quotes a placeholder reply that no code gives any more. | should-fix | Fixed: quotes today's decline reply. |
| 259 | C f1:156 | `docs/running.md:977-1010` | Step 5 doesn't say that the live service logs each visitor's question and answer. | should-fix | Fixed: step 5 says so. |
| 260 | C f1:157 | `docs/running.md:1029-1033` | "none of them `FAILED`" misses a wrong status, which prints `(expected`. | nit | Declined: nit. |
| 261 | C f1:158 | `docs/running.md:1333-1338` | `tail -n 2` can show an unrelated row. | nit | Declined: nit. |
| 262 | C f1:159 | `docs/running.md:654-660` | Leaves out Make, pip and the search model's download. | nit | Declined: nit. |
| 263 | C f1:160 | `docs/running.md:765-769, 794-796` | Option 4 relies on a private runbook. | none | Already decided: `dev/reviews/2026-10-11-docs.md` (G9). |
| 264 | C clean-run:502 | `docs/running.md:419` | Option 2b's step 4 doesn't warn that port 5432 may be taken. | nit | Declined: nit. |
| 265 | C clean-run:503 | `docs/running.md:1959-1998`, `Makefile:227` | Two checkouts share the test database's project name. | nit | Declined: nit. |
| 266 | C clean-run:504 | `docs/running.md:2527` | Says the reply is the first line, but two log lines come first. | nit | Declined: nit. |
| 267 | C clean-run:505 | `docs/running.md:1609` | The diagram checker's install reports 8 known vulnerabilities, and the guide says nothing about them. | nit | Declined: nit. |
| 268 | C clean-run:506 | `docs/running.md:688, 2161` | No step mentions the `HF_TOKEN` warning on the first download. | nit | Declined: nit. |
| 269 | C clean-run:507 | `README.md:155` | `pip install` ignores the versions that `uv.lock` pins. | nit | Declined: nit. |
| 270 | C f1:143, X6:11 | `README.md:566` | Says the test guide has eight options; it has 27. | should-fix | Fixed: the README names no count. |
| 271 | C f1:144 | `README.md:490-491` | Says the answer model handed the injection question off, naming no run; in the 2026-12-12 runs it mostly didn't. | should-fix | D10. Fixed: past tense, naming the November run, with no count. |
| 272 | C f1:145 | `README.md:275-342` | Leaves out the author's own reading of the 53 answers. | should-fix | Fixed: the reading sits beside the scores. |
| 273 | C f1:146 | `README.md:281-292` | Doesn't say that a later reference run exists. | none | Already decided: `dev/milestones/milestone-12-ring10-recorded-mode.md:1689-1691` keeps the README on the November run. |
| 274 | C f1:147 | `README.md:294-295` | Says "instructions" for DeployDesk's prompt files. | nit | Declined: nit. |
| 275 | C f1:148 | `README.md:480` | `--max-instances 1` differs from the guide's `--max-instances=1`. | nit | Declined: nit. |
| 276 | C f1:149 | `README.md:198-199` | The decline example's wording differs from the terms table's. | nit | Declined: nit. |
| 277 | C f1:150 | `README.md:146` | The clone address names the author's GitHub account. | nit | Declined: nit; the clone needs it. |
| 278 | C f2:21, C f2:22 | `docs/threat-model.md:233, 822` | Says the live service "is to" log visitors' questions, but it already does. | should-fix | Fixed: present tense. |
| 279 | C f2:23 | `docs/threat-model.md:252` | Names one image built from `uv.lock`; there are two. | nit | Declined: nit. |
| 280 | C f2:24 | `docs/threat-model.md:586-588` | Names two test files, but one listed test is in a third. | nit | Declined: nit. |
| 281 | C f2:25 | `docs/threat-model.md:305-310` | LLM05 leaves out the answer that `make live-ask` prints. | nit | Declined: nit. |
| 282 | C f2:26 | `docs/threat-model.md:1016` | Says "test replacements for both models" instead of the term. | nit | Declined: nit. |
| 283 | C f2:27 | `docs/threat-model.md:110, 722` | "A reviewer", meaning a person, reads like the barred name for the answer-review model. | nit | Declined: nit. |
| 284 | X6:17 | `docs/threat-model.md:808` | "One line for each request" misses a cancelled request or an unexpected error. | nit | Declined: nit. |
| 285 | C f2:44 | `docs/prompt-loop.md:229, 491-492` | Says way c is untested, but a person ran it on 2026-11-07. | should-fix | Fixed: says it has run once against a real service, and names that run's export, a test fixture. |
| 286 | C f2:45 | `docs/prompt-loop.md:88` | Quotes a Makefile line number that has moved. | nit | Declined: nit. |
| 287 | C f2:46 | `docs/prompt-loop.md:798` | The printed group line it quotes says `passages`. | nit | Declined: nit. |
| 288 | C f2:47 | `docs/prompt-loop.md:982, 984` | Says `edits` for prompt edits. | nit | Declined: nit. |
| 289 | C f2:48 | `docs/prompt-loop.md:932-933` | Leaves out that the draw also needs today's data version. | nit | Declined: nit. |
| 290 | C f2:49 | `docs/prompt-loop.md:247-248` | Speaks of one deployed service; there are two. | nit | Declined: nit. |
| 291 | C f2:63 | `docs/adr/0050-draw-held-out-questions-from-each-pass.md:153, 169` | The worked example draws the retest asking DeployDesk's service, but it answers on the person's machine. | should-fix | Fixed: the ADR index notes the correction. |
| 292 | C f2:64 | `docs/adr/0053-grow-the-corpus-without-a-new-reference-run.md:210-211` | Promises a later decision on what `make category-rates` counts; none came, and `running.md` hides that it mixes data versions. | should-fix | Fixed: the index says no decision came, and `running.md` says it counts every data version. |
| 293 | C f2:65 | `docs/adr/0068-the-live-service-searches-its-own-index-and-keeps-no-ticket-requests.md:75, 97, 139` | Names "the gate", which the ADR never defines. | should-fix | Fixed: the index's `gate` row includes ADR-0068. |
| 294 | C f2:66 | `docs/adr/0069-a-gateway-checks-each-live-access-code-and-reserves-the-runs-cost.md:5-6` | ADR-0069 makes the Worker run a script, against ADR-0052 and ADR-0066, and the index didn't say so. | nit | Fixed: the "Replaced by" cells of ADR-0052 and ADR-0066 name ADR-0069. |
| 295 | C f2:67 | `docs/adr/README.md:19-22` | Says ARCHITECTURE leaves out the prompt loop and the judge model, but it covers both. | should-fix | Fixed: names only the parked coding-agent loop as left out. |
| 296 | C f2:68 | `docs/adr/0047-review-on-a-local-page-and-save-choices-in-the-history.md:36` | The link text names the link's old target. | nit | Declined: nit. |
| 297 | C f2:69 | `docs/adr/0069-a-gateway-checks-each-live-access-code-and-reserves-the-runs-cost.md:27-28, 43` | Calls the reservation the most a run can cost, but a run can cost more. | nit | Fixed: lines 195 and 319 of the ADR index no longer say so. |
| 298 | C f2:70 | `docs/adr/README.md:39, 46-54` | The stage table stops at Ring 7. | nit | Declined: nit. |
| 299 | C f2:98 | `docs/ARCHITECTURE.md:286-289` | Says the database holds three tables; it holds four. | should-fix | Fixed: names all four. |
| 300 | C f2:99 | `docs/ARCHITECTURE.md:2311-2312` | Says Cloud SQL loads through the local proxy, but a Cloud Run job loads it. | should-fix | Fixed: names the `deploydesk-load` job. |
| 301 | C f2:100 | `docs/ARCHITECTURE.md:165` | Says the summary lines were written in one run; four batches wrote them. | should-fix | Fixed: names the four batches. |
| 302 | C f2:101 | `docs/ARCHITECTURE.md:1233` | "5 of them lose the path" has no test or `figures.tsv` row behind it. | nit | Declined: nit. |
| 303 | C f2:102 | `docs/ARCHITECTURE.md:173-174, 209-216` | Level 1 leaves out the site's visitors, who reach DeployDesk in live mode. | should-fix | D6. Fixed: a "leaves out" line names them, linking the gateway section. |
| 304 | C f2:103 | `docs/ARCHITECTURE.md:1082-1083` | Says no code of DeployDesk's runs behind the site, but `/live/` reaches it. | should-fix | Fixed: names live mode, under `/live/`, as the exception. |
| 305 | C f2:104 | `docs/ARCHITECTURE.md:680-682` | The rule for a 503 or a 500 holds for `/query`, not `/query/stream`. | nit | Declined: nit. |
| 306 | C f2:105 | `docs/ARCHITECTURE.md:1040-1041` | Says `make demo-data` reads constants from `answer.py`, but it reads only `config.py`. | nit | Declined: nit. |
| 307 | C f2:106 | `docs/ARCHITECTURE.md:1278, 1291` | "three secrets" and "two keys" read as a contradiction. | nit | Declined: nit. |
| 308 | C f2:107 | `docs/ARCHITECTURE.md:1916-1917` | Leaves `uv.lock` out of what the image copies. | nit | Declined: nit. |
| 309 | C f2:108 | `docs/ARCHITECTURE.md:1852` | Speaks of one deployed service; there are two. | nit | Declined: nit. |
| 310 | C f2:109 | `docs/ARCHITECTURE.md:2463-2479` | The table of command files leaves out `judge.py` and `categories.py`. | nit | Declined: nit. |
| 311 | C f2:111 | `docs/ARCHITECTURE.md:1123-1124` | Leaves out the identity token that the gateway sends. | nit | Declined: nit. |
| 312 | X6:15 | `docs/ARCHITECTURE.md:2414` | Says readiness checks the load's search settings, but with Chroma it checks only rows and vector size. | should-fix | Fixed: says what each store checks. |
| 313 | C f2:128 | `docs/discovery-brief.md:217-218` | Gives the slow first request's reason in the present tense, but since F5 the model loads at startup. | should-fix | Fixed: the reason is in the past tense. |
| 314 | C f2:129 | `docs/discovery-brief.md:92-93` | Names two of the four steps that decline. | nit | Declined: nit. |
| 315 | C f2:130 | `docs/discovery-brief.md:187` | Leaves out that the history records the ticket's queue. | nit | Declined: nit. |
| 316 | C f2:131 | `docs/discovery-brief.md:118-119` | "prompt files" isn't explained for a reader who doesn't write code. | nit | Declined: nit. |
| 317 | X6:16 | `docs/discovery-brief.md:200` | The account-fact cell leaves out the wordings that code can't read. | nit | Declined: nit. |
| 318 | C f2:142 | `docs/improvement-loop.md:38` | "Optional step 10" in a guide that numbers no other step. | nit | Declined: nit. |
| 319 | C f2:143 | `docs/improvement-loop.md:182` | Calls all six rates code checks, but one says whether the other five passed. | nit | Declined: nit. |
| 320 | C clean-run:509 | `dev/review_tools/figures.tsv` | About 40 rows give old line numbers. | nit | Declined: nit. |

### The site's claims

| No. | Found by | File and line | What was wrong | Severity | Decision |
| --- | --- | --- | --- | --- | --- |
| 321 | C h1 | `site/js/words.js:305` | Says an unmeasured run "cost the most it could", but it is charged the amount set aside, and a run can cost more. | should-fix | D11. Fixed: says the run was charged the amount set aside for it. |
| 322 | C h2 | `site/built/index.html:240` | Says settling replaces the reservation with the real cost, but a run that stops early keeps the reservation. | none | Already decided: `dev/reviews/2026-12-16-t10-statements.md` (F, declined). |
| 323 | C h3 | `site/built/index.html:238` | Says the gateway refuses a run that would cost more than the allowance, but it refuses on an upper estimate. | none | Already decided: `dev/reviews/2026-12-16-t10-statements.md` checked the reservation's wording. |
| 324 | C h4 | `site/steps/review/index.html:753` | Says nothing measured answer review with today's models, but a 2026-12-19 record measured its cost. | nit | Declined: nit. |
| 325 | C h5 | `site/prompt-loop/index.html:1095` | Says the code checks guard against claims the evidence doesn't support, but they read no claims. | none | Already decided: `dev/reviews/2026-12-01-prompt-loop-statements.md`. |
| 326 | C h6 | `site/steps/read/index.html:364` | Says the reply gives the ticket request's id, but live mode's reply gives none. | nit | Declined: nit. |
| 327 | C h7 | `site/steps/handoff/index.html:116, 141, 143, 219` | Says the reply gives the ticket request's id, but live mode's reply gives none. | nit | Declined: nit. |
| 328 | X7:3 | `site/index.html:178` | Says live mode runs no more questions until next month, but a cheaper question may still fit. | should-fix | D12. Fixed: says live mode is too close to its spending limit to run this question. |
| 329 | X7:4 | `site/index.html:179` | Says a failed reservation cost nothing, but a lost reply from the store can leave it deducted. | nit | Kept: no model is called, so no money is spent. Rarely, a lost reply leaves the allowance one reservation lower. |
| 330 | X7:5 | `site/index.html:189` | Says the connection dropped "before the answer", but the answer may have arrived. | nit | Fixed: says the connection dropped before the run ended. |
| 331 | X7:6 | `site/prompt-loop/index.html:335` | Says the proposer model never saw the held-out questions, but a person's written reason could quote one. | nit | Declined: nit. |

### CI

| No. | Found by | File and line | What was wrong | Severity | Decision |
| --- | --- | --- | --- | --- | --- |
| 332 | X8:3, C g:20 | `.github/workflows/ci.yml:16, 17, 22, 30, 47` | Actions are pinned by tag, not by commit. | nit | D13. Declined: all are GitHub's own actions, and the job's token can only read. |
| 333 | X8:4 | `.github/workflows/ci.yml:39` | A pull request's dependency code runs under `sudo`. | none | Doesn't hold: a pull request can already change `ci.yml`, and the runner's user already has sudo. |
| 334 | X8:5 | `.github/workflows/ci.yml:16, 47` | Checkout keeps the job's read-only token for later steps. | nit | Declined: nit. |
| 335 | C g:18 | GitHub's Actions settings | Once public, a returning contributor's pull request runs `make install` and `make check` with no approval. | nit | D13. To do at T14: require approval for all external contributors. |
| 336 | C g:19 | GitHub's Actions settings | Every action is allowed, though the workflow uses only GitHub's own. | nit | D13. To do at T14: allow GitHub's own actions only. |
| 337 | C g:21 | GitHub's rules | No ruleset stops force pushes to master or the deletion of tags. | nit | D13. Declined: nit. |
| 338 | C g:22 | the remote's branches | 18 merged branches will be listed publicly. | nit | D13. Declined: nit; `master` holds all their commits. |

### History

| No. | Found by | File and line | What was wrong | Severity | Decision |
| --- | --- | --- | --- | --- | --- |
| 339 | X6:3, X6:4, X6:5, C d:59, C f2:147 | `docs/running.md:941`, `dev/reviews/2026-12-18-live-deploy.md:48`, `dev/reviews/2026-12-19-live-runs.md:40`, `Makefile:142-143` | Tracked files hold the service accounts' email addresses. | none | Doesn't hold: they name only the project id `deploydesk`, which isn't a secret, and not the project number. |
| 340 | X6:6, C g:12 | `dev/reviews/2026-10-03-mermaid-c4.md:200` | A local path shows the author's home folder. | nit | Declined: a dated record isn't rewritten, and the name is already public. |
| 341 | X6:7, C g:11 | `dev/milestones/t12-reviewer-measurement-runbook.md:75` | A `cd` into the author's home folder. | nit | Fixed: the line is gone, and the step runs from the repository root. |
| 342 | X6:8, X6:9 | `evals/reports/2026-08-18T192324.769640Z.md:19`, `2026-08-18T193421.172027Z.md:19`, at commits `c0805f7` and `8ac3e7c` | Old commits hold the author's home folder. | nit | Declined: decision 20 keeps the history as it is. |
| 343 | C g:10 | commit `5ea489e` | One commit since 2026-12-13 carries the author's personal address, not the no-reply one. | nit | Declined: decision 20 keeps the history; the same address is on 512 earlier commits. |

### The reader test

| No. | Found by | File and line | What was wrong | Severity | Decision |
| --- | --- | --- | --- | --- | --- |
| 344 | reader test | `docs/prompt-loop.md:59-60` | After the list that gives the reason, a link said another section explains why the retest needs both groups. So the reader called the reason not stated. | should-fix | Fixed: says that the two groups catch different mistakes, then links for more. |
| 345 | reader test | `docs/discovery-brief.md:226, 230` | Answer review's cost came from a separate comparison, but read as the reference run's: both cost $0.0086 a question without it. | should-fix | Fixed: names the separate comparison, and says "Before that comparison". |
| 346 | reader test | `docs/adr/0060-limits-on-one-question-are-settings.md:57-58` | "At their defaults" reads as the settings' defaults, so the reader took 15 model calls as the default. It is 8. | should-fix | Fixed in the ADR's row of `docs/adr/README.md`, since an ADR isn't rewritten. |
| 347 | reader test's grader | `docs/adr/0050-draw-held-out-questions-from-each-pass.md:65` | "Answers with the same text": the code compares the questions' text. | nit | Fixed in the ADR's row of `docs/adr/README.md`. |
| 348 | reader test's grader | `docs/adr/0047-review-on-a-local-page-and-save-choices-in-the-history.md:36` | The link labelled `docs/running.md` opens `docs/prompt-loop.md`. | nit | Fixed in the ADR's row of `docs/adr/README.md`. |
| 349 | reader test | `README.md:91-92, 106-107, 324, 415, 422-423, 446` | Sentences the reader read twice, and "recall", which the README never defines. | nit | Declined by the owner: nit. |
| 350 | reader test | `docs/running.md:5453-5455, 5510, 5512, 5567-5568, 5680-5681, 5686-5687, 6154-6156, 6160, 6264-6266` | Sentences read twice. Live mode's section uses "reservation" and the gateway before it explains them. | nit | Declined by the owner: nit. |
| 351 | reader test | `docs/ARCHITECTURE.md:21-22, 40-41, 160, 166, 168, 1125-1126, 1129-1130, 1172-1173, 1233-1236` | Sentences read twice. Firestore and the live service appear before the page explains them. | nit | Declined by the owner: nit. |
| 352 | reader test | `docs/threat-model.md:878, 884-885, 896, 944, 947-949` | Sentences read twice. | nit | Declined by the owner: nit. |
| 353 | reader test | `docs/prompt-loop.md:52-53, 56-57` | The passage never defines "chunks", and "they" could mean either group. | nit | Declined by the owner: nit. |
| 354 | reader test | `docs/reference.md:845, 849, 905, 906` | Sentences read twice. | nit | Declined by the owner: nit. |
| 355 | reader test | `docs/discovery-brief.md:118-119, 141-143, 157, 159-162, 177, 199` | Terms that a reader who doesn't write code can't work out, such as a repair and Base64. | nit | Declined by the owner: nit. |
| 356 | reader test | ADR-0043:53, 80, 112; ADR-0047:32; ADR-0053:76-78; ADR-0054:33-34 | Sentences hard to read: "keep" with two meanings, a flag's definition, a sentence with two readings, an unclear "It". | nit | Declined: an ADR isn't rewritten. |

## Found while checking the fixes

Claude Code found this while it checked Codex's fixes, and Codex fixed it.

| No. | Found by | File and line | What was wrong | Severity | Decision |
| --- | --- | --- | --- | --- | --- |
| S1 | Claude Code | `prompt_loop/result.py` | With fix no. 108, page 3 won't open when a retest's files changed. Then nothing could reject the waiting prompt edit and put the prompt file back. | should-fix | Fixed: `make loop-result REJECT=1` rejects it without the page, only after a failed check, and saves a fixed reason. |

## A correction to an earlier record

`dev/reviews/2026-10-14-code.md:101` kept `answer.py:1112` untested as a line no run can reach. A
run reaches it: a draft with no answer model client. A test now covers it (no. 49).

## What the fixes need on Cloud Run

Five fixes change code that live mode runs. They take effect only after the owner deploys again:

- **The gateway:** nos. 19, 27 and 33. The new gateway refuses to start if its address-hash key
  equals the Worker's secret. Then Cloud Run keeps the old revision.
- **The live service:** nos. 24 and 34 (D2 and D4), the retried call's unknown usage and the ticket
  request's reply.

The owner deployed both again on 2026-12-22, from `12bf60d`, before the home page showed live mode:

- the live service as revision `deploydesk-live-00003-p96`. Every line of `make live-service-check`
  passed;
- the gateway as revision `deploydesk-gateway-00009-shv`. It started, so its two secrets differ.
  Asked without the Worker's secret, it answered 403 with the reason `forbidden`. Its settings
  matched `dev/live-mode/gateway-env.yaml`.

## What this review didn't check

- The paid steps of `docs/running.md`, and its steps on Google Cloud. Claude Code read them against
  the code, but didn't run them.
- The live service and gateway as deployed. `dev/reviews/2026-12-18-live-deploy.md` and
  `2026-12-19-live-runs.md` record them.
- Whether a visitor can forge `CF-Connecting-IP` on the domain. `docs/threat-model.md` now lists it
  under "What stays open".
- The model provider's bills, and the legal terms beyond the licences' texts.
