# Live mode's service deployed, and the pgvector service brought up to date — 2026-12-18

T11 of milestone 13. One image, built from commit `8996bc3`, now runs both Cloud Run services:
`deploydesk-live`, which only live mode's gateway may call, and `deploydesk`, which searches Cloud
SQL. A person ran every command in a terminal, and pasted the output. This record keeps what the
commands printed, with no secret: it holds identity names, revision names and digests, never a key
or a token. The commands are those of option 4 in `docs/running.md`, which was written from this
run.

## What was deployed

| Item | Value |
| --- | --- |
| Commit | `8996bc3684d1b535b045df15ccd6f6d19029a985`, pushed to `master` |
| CI on that commit | Run 50072011191, success on its second attempt. The first failed on a browser check that F3 then fixed. |
| Clean copy | A fresh clone at that commit in a temporary folder. `git status` showed no change. |
| Cloud Build | ID `eda41404-3635-4783-bd4a-1c95f9937869`, status `SUCCESS`, duration 1 minute 9 seconds |
| Image tag | `europe-central2-docker.pkg.dev/deploydesk/cloud-run-source-deploy/deploydesk:8996bc3684d1b535b045df15ccd6f6d19029a985` |
| Image | `europe-central2-docker.pkg.dev/deploydesk/cloud-run-source-deploy/deploydesk@sha256:83b908d9b30d68f6336eea3a8cf72658e6e0b1dcde2b1fadef9bf3206bfb15f7` |
| `gcloud` | 575.0.1. Each flag of the live deploy was checked in its `--help` first. |

The free image check, `make live-image-check`, ran before commit `8996bc3`, on the files that
became it, and passed all four requests. It didn't run again during the deploy. Option 4 now runs
it in the clean copy, as step 2.

## The live service, `deploydesk-live`

**Identities and the API key.** The two service identities, `deploydesk-live` and
`deploydesk-gateway`, already existed when the logged run began. So did the secret
`deploydesk-live-api-key`. An earlier run of the same commands, the evening before, had made them.
The second run's three create commands each printed `already exists`, and changed nothing. The
secret's own record confirms the first run:

```text
createTime: '2026-12-17T22:10:14.008777Z'
replication:
  userManaged:
    replicas:
    - location: europe-central2
NAME  STATE    CREATED              DESTROYED
1     enabled  2026-12-17T22:10:15  -
```

Each secret's access policy, after the grants, lists one identity:

| Secret | `roles/secretmanager.secretAccessor` |
| --- | --- |
| `deploydesk-llm-key` | `serviceAccount:deploydesk-live@deploydesk.iam.gserviceaccount.com` |
| `deploydesk-live-api-key` | `serviceAccount:deploydesk-live@deploydesk.iam.gserviceaccount.com` |

**The deploy.** The command is option 4's step 5, with the image above:

```text
Deploying container to Cloud Run service [deploydesk-live] in project [deploydesk] region [europe-central2]
✓ Deploying new service... Done.
  ✓ Creating Revision...
  ✓ Routing traffic...
Done.
Service [deploydesk-live] revision [deploydesk-live-00001-9rs] has been deployed and is serving 100 percent of traffic.
```

**Who may call it.** After option 4's step 6, the service's access policy reads:

```text
bindings:
- members:
  - serviceAccount:deploydesk-gateway@deploydesk.iam.gserviceaccount.com
  role: roles/run.invoker
```

**The service check.** `make live-service-check` ran in the clean copy, after `make install` there.
Every line passed:

```text
Ready revision: deploydesk-live-00001-9rs.
Traffic to latest ready revision: passed.
Plain settings match service-env.yaml: passed.
Reservation limits use defaults: passed.
Secret API_KEY: deploydesk-live-api-key, version latest.
Secret LLM_API_KEY: deploydesk-llm-key, version latest.
Secret REVIEWER_API_KEY: deploydesk-llm-key, version latest.
Environment names: passed.
Minimum instances: 0.
Maximum instances: 1.
Cloud SQL connection: none.
Service identity: deploydesk-live@deploydesk.iam.gserviceaccount.com.
Startup probe: GET /health on port 8080.
Service access policy: passed.
Calls with no identity token: status 403.
Calls with identity token and no API key: status 401.
```

- **Ready status.** The first line is Cloud Run's own "Ready" condition for that revision. The
  startup probe on `/health` means that Cloud Run counted it ready only after DeployDesk said so.
- **The two refusals.** Cloud Run refused the request with no identity token. The person's own
  identity passed Cloud Run's check, through the project's Owner role, and DeployDesk refused it
  for the missing API key. Both requests carried a blank question, so neither called a model.
- **Not checked yet.** No question has reached the service. The first one comes through the
  gateway in T12, and its log line must hold the commit's prompt version and data version.

**The deployed row.** `make loop-deployed REVISION=deploydesk-live-00001-9rs` added row 33 to the
copy's history file:

```json
{"change_ids":["change-0003"],"commit":"8996bc3684d1b535b045df15ccd6f6d19029a985","kind":"deployed","number":33,"previous_sha256":"cc2d8278cf444645c531d7e1c8ee41cd8260c1159e14b085eb7f0ecd357dd280","recorded_at":"2026-12-18T08:36:40.235553+00:00","revision":"deploydesk-live-00001-9rs"}
```

`change-0003` is the one prompt edit accepted since the last deploy row, for `deploydesk-00007-dr8`.

## The pgvector service, `deploydesk`

**The database.** Cloud SQL started at 08:38:29 UTC, and the start finished at 08:45:59, after
7.5 minutes. It then read `RUNNABLE` and `ALWAYS`.

**The load.** The load job ran as the `deploydesk` service's identity: the project's default compute
identity, `<project number>-compute@developer.gserviceaccount.com`. The job's description showed the
image above. The run:

```text
✓ Creating execution... Done.
  ✓ Provisioning resources... Provisioned imported containers.
  ✓ Starting execution... Started deployed execution in 3.96s.
  ✓ Running execution... 1 / 1 complete
Done.
Execution [deploydesk-load-4mnwq] has successfully completed.
```

Its two result lines, from Cloud Logging:

```text
Ingested 79 chunks into pgvector.
Governance schema is ready.
```

The first log read, seconds after the job ended, returned only the second line. The ingest prints
its line just before the job ends, and Cloud Logging hadn't received it yet. The second read, a
minute later, returned both. 79 is the number of chunk rows in `data/chunk-summaries.jsonl` at the
commit, after its one header row.

**The deploy.** Before it, the service ran revision `deploydesk-00007-dr8`, built from source, with
image digest `sha256:c3c0121da924a384ecb36fee359f4a5c998aaf6e72f9ffbe4dbaac04731f7649`. The command is
option 4's step 10:

```text
Deploying container to Cloud Run service [deploydesk] in project [deploydesk] region [europe-central2]
✓ Deploying... Done.
  ✓ Creating Revision...
  ✓ Routing traffic...
  ✓ Setting IAM Policy...
Done.
Service [deploydesk] revision [deploydesk-00008-hhr] has been deployed and is serving 100 percent of traffic.
```

```yaml
spec:
  template:
    spec:
      containers:
      - image: europe-central2-docker.pkg.dev/deploydesk/cloud-run-source-deploy/deploydesk@sha256:83b908d9b30d68f6336eea3a8cf72658e6e0b1dcde2b1fadef9bf3206bfb15f7
status:
  latestReadyRevisionName: deploydesk-00008-hhr
  traffic:
  - latestRevision: true
    percent: 100
    revisionName: deploydesk-00008-hhr
```

`Setting IAM Policy` is `--no-allow-unauthenticated`, which keeps the service private.

**The checks.** Option 4's step 11, against revision `deploydesk-00008-hhr`:

| Check | Result |
| --- | --- |
| `/health` | `{"status":"ok","ready":true,"vector_store":"pgvector","store_connected":true,"detail":null}` |
| The paid question, "What is the refund window for an annual subscription renewal?" | Answered, with no handoff. Request id `f36a57b3f1c14219a21514496242f4ed`. Cited `refunds-policy.md::chunk-0`, `refunds-policy.md::chunk-2`, `cancellation.md::chunk-0` and `cancellation.md::chunk-2`. |
| The same request without the API key | `HTTP/2 401`, `{"detail":"Invalid API key"}` |
| The question's log line | Found by its request id, on revision `deploydesk-00008-hhr`. See below. |
| 30 blank questions | `1 200` to `30 200` |
| The 31st, in the same minute | `HTTP/2 429`, `retry-after: 57`, `{"detail":"Rate limit exceeded"}` |

The answer says that renewals aren't refundable once charged, and that only new self-service
customers get a 14-day window. It also says that the current policy replaced the archived 2024
policy.

The log line's fields that tie the answer to the commit:

| Field | Value |
| --- | --- |
| `event` | `request_completed` |
| `final_decision` | `answered` |
| `answer_model` / `answer_provider` | `claude-sonnet-5-5` / `anthropic` |
| `model_calls` | draft: 1 call, 3,575 input tokens, 393 output tokens. Repair and review: none. |
| `retrieved_chunk_ids` | 8 chunks |
| `data_version` | `5b017edb5c56` |
| `prompt_version` | `9819793ff90f` |
| `latency_ms` | 8943.89 |

In the clean copy, `data_version()` and `prompt_version()` returned `5b017edb5c56` and
`9819793ff90f`. Both match the log line. So the database holds the commit's chunks, and the service
runs the commit's prompt files.

**The deployed row.** `make loop-deployed REVISION=deploydesk-00008-hhr` added row 34:

```json
{"change_ids":[],"commit":"8996bc3684d1b535b045df15ccd6f6d19029a985","kind":"deployed","number":34,"previous_sha256":"22cca1c963f0c3b53d7fa2d98e90dfc59be2b79291aed99f9337588faf800a8e","recorded_at":"2026-12-18T09:06:55.038016+00:00","revision":"deploydesk-00008-hhr"}
```

Its `change_ids` is empty, because row 33, for the same commit, already lists `change-0003`.

## Clean-up

- `Deleted job [deploydesk-load].`
- Cloud SQL's stop ran from 09:07:14 to 09:07:45 UTC. It then read `STOPPED` and `NEVER`. The
  database ran for about 22 minutes. Its storage still bills.
- Both rows moved from the copy to the repository with `git diff | git apply`, after a check that
  the repository was still at `8996bc3`. The repository's history file then matched the copy's,
  byte for byte. `make loop-history` read both rows back, after the row for `deploydesk-00007-dr8`.

## What went wrong on the way

- **The first build started from the wrong folder.** It ran in the working repository, before the
  clean copy existed, so `$COMMIT` was empty. The upload of the working tree reached the project's
  own build bucket. Then Cloud Build refused the image name, which ended in a bare `:`. Nothing was
  built. Option 4's step 3 now checks the folder and the commit before it builds.
- **The identity and key commands ran twice.** The second run's `already exists` errors changed
  nothing. Option 4's step 4 now says what those errors mean, and how to check that the key holds
  a version.
- **A log line arrived late,** as the load section describes. Option 4's step 9 says to read again
  after a minute.
