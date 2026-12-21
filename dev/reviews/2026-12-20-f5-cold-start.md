# The live service's cold start — 2026-12-20

F5 of milestone 13. T12's run 1 came after a night with no request, and waited 31.1 seconds for
its first event. About 26 of those seconds went to starting the live service, `deploydesk-live`.
[T12's record](2026-12-19-live-runs.md), "The wait after idle time", gives the timeline from the
logs. The logs couldn't say why the wait was that long, so this record measures it.

## Before the fix

The live service's image was started on a Mac, with the deployed service's settings. No change had
been made to the code or the deploy steps.

### How it was measured

| Item | Value |
| --- | --- |
| Image | Built from the repository's `Dockerfile` at `5aeeae7`, for `linux/arm64` |
| Docker | Docker Desktop 4.25.2, Docker Engine 24.0.6; 10 CPUs and 7.66 GiB for Docker in all |
| Each container | 2 CPUs and 2 GiB, as the deployed service has; port 8080 on `127.0.0.1` only |
| Settings | `dev/live-mode/service-env.yaml`, and an API key made up for the measurement |
| The answer model | Both model addresses pointed at `http://127.0.0.1:1`, so every draft failed to connect |

Cloud Run runs the image on `linux/amd64`, so its times are longer. What carries over is how the
wait splits between the stages.

No request reached a model provider. Each of the six questions sent finished its search, then
stopped at the draft with `APIConnectionError`. Input and output tokens were 0 each time.

### Three cold starts

Each cold start used a fresh container. The times are seconds after `docker run`, and each row
gives the median of the three:

| Stage | Started | Finished | Took |
| --- | ---: | ---: | ---: |
| uvicorn says its startup is complete | | 2.110 | |
| The first `/health`, which answers ready | 2.116 | 3.464 | 1.347 |
| The second `/health` | 3.464 | 3.470 | 0.006 |
| The first question: its first line | 3.470 | 4.042 | 0.572 |
| The first question: its search step finished | 3.470 | 4.162 | 0.691 |
| A second question: its first line | 4.609 | 4.637 | 0.029 |
| A second question: its search step finished | 4.609 | 4.668 | 0.061 |

Both questions were `ans_renewal_refund`, the question of T12's run 1: "Can I get a refund after
my renewal charge was captured?"

The three cold starts, side by side:

| Stage | Cold start 1 | Cold start 2 | Cold start 3 |
| --- | ---: | ---: | ---: |
| uvicorn's startup complete | 2.678 | 2.110 | 2.048 |
| The first `/health` answers ready | 4.298 | 3.464 | 3.396 |
| The first question's first line | 4.943 | 4.042 | 3.942 |

Docker Desktop accepted connections on the port before uvicorn was running, at 0.2 to 0.7
seconds. So the port's first connection says nothing about the service.

### What the first `/health` does

Three more fresh containers timed each part of the first `/health` on its own. The medians:

| Part | Took |
| --- | ---: |
| Load the bge-small search model, `configured_embedder()` | 1.036 |
| Make the store, `ChromaVectorStore(DEFAULT_CHROMA_DIR)` | 0.000005 |
| The store's first query | 0.488 |

Making the store only keeps the index's path. The first query imports Chroma, opens the index and
searches it. The parts were timed apart from the HTTP request, so their sum differs from the first
`/health`'s 1.347 seconds.

### What only the first question does

The first question took longer than the second. The extra seconds, in each cold start:

| Extra time on the first question | Cold start 1 | Cold start 2 | Cold start 3 | Median |
| --- | ---: | ---: | ---: | ---: |
| To its first line | 0.610 | 0.544 | 0.511 | 0.544 |
| To its search step's end | 0.769 | 0.632 | 0.510 | 0.632 |

From the stream's own times, the search step took 0.118 seconds on the first question and 0.030
on the second, as medians. So most of the extra time comes before the first line.

### The deployed probe, replayed

The deployed startup probe asks `/health` every 15 seconds, and waits at most 10 seconds for a
reply. One more fresh container was probed the same way:

| Attempt | Sent at | Took | Result |
| --- | ---: | ---: | --- |
| 1 | 0.003 | 0.000459 | Connection refused |
| 2 | 15.004 | 1.752 | 200, ready, at 16.756 |

uvicorn was running at 2.211 seconds. The service then waited 12.793 seconds for the second
attempt, which loaded the bge-small search model. Run 1's probe also passed on its second attempt.

### Import times

`python -X importtime -c "import deploydesk.app"` took 1.997 seconds in all, in the image. The five
slowest imports, each counting the modules it imports:

| Module | Seconds |
| --- | ---: |
| `deploydesk.answer` | 1.246 |
| `langgraph.graph` | 1.185 |
| `langgraph.graph.message` | 1.182 |
| `langgraph.graph.state` | 0.853 |
| `fastapi` | 0.490 |

These overlap, because one module imports another. Nearly all of uvicorn's 2.1 seconds is this
import, and LangGraph is most of it.

### What this says about run 1

Run 1's timeline in the live service's log, in seconds after its container started, beside the
probe replayed on this Mac:

| Stage | Run 1 on Cloud Run | This Mac |
| --- | ---: | ---: |
| uvicorn running | 5.3 | 2.2 |
| The probe passes, on its second attempt | 20.4 | 16.8 |
| The stream starts | 25.7 | |

The probe's schedule fits both. On this Mac, the service waited 12.8 seconds for the second
attempt, with nothing to do. Cloud Run's log doesn't show when its attempts were sent. If its
second attempt also came at 15 seconds, then:

- run 1's service waited about 9.7 seconds for it, after uvicorn was running;
- that `/health` took about 5.4 seconds, against 1.75 on this Mac, loading the bge-small search
  model and opening the index.

From the probe's pass to the stream's start, run 1 took 5.3 seconds. On this Mac, the same stretch
took 0.579 seconds as a median, counting the second `/health`. The rest happened on Cloud Run's
side, or is the slower machine. This measurement can't split it.

## The fix

Approved on 2026-12-20. Three changes:

- **Startup does the first-time work.** Before uvicorn listens, the service runs the readiness check
  once: it loads the bge-small search model and queries the index. It also imports the answer
  model's library. A failure logs a warning, and the service starts anyway.
- **The probe asks every second.** It waits a second for each reply, and tries at most 240 times.
  So a new copy still has 240 seconds to start.
- **`make live-service-check` checks the three values** on the deployed service, beside the path
  and the port.

### What the first question did

Before the fix, three fresh containers timed each part of the first question's work, up to its
first line. The medians, in milliseconds:

| Part | First question | Second question |
| --- | ---: | ---: |
| Import the answer model's library, `anthropic` | 773.159 | 0.012 |
| Read and check the data version | 8.978 | 8.014 |
| Build the answer model's client | 7.613 | 6.200 |
| HTTP and the answer graph | 10.658 | 10.823 |
| The rest, together | 1.304 | 0.919 |
| To the first line | 801.818 | 26.156 |

Each row is a median of its own, so the rows don't add up exactly to the last one. The library's
import was nearly all of it, so startup now does it. The client is still built for
each question, because each client counts its own question's model calls and tokens.

### Cloud Run's limits on the probe

From [Cloud Run's guide to health checks](https://docs.cloud.google.com/run/docs/configuring/healthchecks),
as read on 2026-12-20:

- `periodSeconds`: "1 second to 600 seconds (1800 for GPU)";
- `timeoutSeconds`: it "cannot exceed the value specified for periodSeconds";
- the total time to start "cannot exceed 600 seconds (1800 for GPU)".

The [API reference for a container](https://docs.cloud.google.com/run/docs/reference/rest/v2/Container)
still gives 240 seconds as the most a startup probe may take. A second each, 240 times, is 240
seconds, so it fits both.

## After the fix, on this Mac

An image built from the changed code, with the same settings, question and limits as before.

### The probe, replayed every second

| Attempt | Sent at | Took | Result |
| --- | ---: | ---: | --- |
| 1 | 0.003 | 0.0004 | Connection refused |
| 2 to 4 | 1.003 to 3.005 | 0.0063 at most | Connection closed |
| 5 | 4.004 | 0.0382 | 200, ready, at 4.042 |

uvicorn was running at 3.989 seconds. The probe passed at 4.042 seconds, against 16.756 with the
deployed probe before the fix.

### Three cold starts

The medians, beside the medians before the fix, in seconds:

| Stage | Before | After |
| --- | ---: | ---: |
| The startup's first-time work took | none | 3.841 |
| The first `/health` took | 1.347 | 0.054 |
| The first question, to its first line | 0.572 | 0.034 |
| The first question, to its search step's end | 0.691 | 0.774 |

The first-time work still costs what it did before. Done separately, loading the bge-small search
model took 1.033 seconds, and the first query of the index took 0.526.

These three cold starts varied widely. uvicorn's startup was complete at 18.588, 7.395 and 5.315
seconds. The first container spent 10.856 seconds before the first-time work began. In the probe
replay, that stage took 2.078 seconds. The cause of the slow first container wasn't found. So
these medians say less than the probe replay does.

## After the fix, on Cloud Run

Commit `191fb7d` was deployed with Option 4's steps on 2026-12-20, as revision
`deploydesk-live-00002-45t`. `make live-service-check` printed `Startup probe: GET /health on port
8080, periodSeconds=1, timeoutSeconds=1, failureThreshold=240.` The deploy's own start passed the
probe "after 17 attempts", 0.8 seconds after uvicorn's startup was complete.

### A cold run through both services

After 93 minutes with no request to either service, `make live-ask` asked run 1's question,
`ans_renewal_refund`, with answer review off:

| | Run 1, before the fix | After the fix |
| --- | ---: | ---: |
| Seconds to the first event | 31.1 | 22.3 |
| Seconds to the stream's end | 35.5 | 26.4 |
| Cost | $0.011688 | $0.011678 |

The timeline from both services' logs, in UTC:

| Time | Seconds after the request reached the gateway | What happened |
| --- | ---: | --- |
| 21:34:16.7 | 0 | The request reaches the gateway, and Cloud Run starts an instance of it |
| 21:34:21.0 | 4.3 | The gateway is running, and its startup probe passes |
| 21:34:21.6 | 4.9 | The request reaches the live service, and Cloud Run starts an instance of it |
| 21:34:27.4 | 10.7 | The live service's uvicorn starts, and begins the first-time work |
| 21:34:37.3 | 20.5 | The first-time work is done, and uvicorn listens |
| 21:34:38.0 | 21.3 | The startup probe passes, on its 17th attempt |
| 21:34:38.2 | 21.5 | The stream starts |
| 21:34:42.3 | 25.6 | The live service logs the request as completed |

`make live-ask` counts from when it sent the question, a little before the gateway's log line.

### Beside run 1

Seconds after the live service's instance started:

| Stage | Run 1, before the fix | After the fix |
| --- | ---: | ---: |
| uvicorn starts | 5.3 | 5.9 |
| uvicorn listens | 5.3 | 15.7 |
| The startup probe passes | 20.4, on attempt 2 | 16.4, on attempt 17 |
| The stream starts | 25.7 | 16.6 |

- **The probe's wait is gone.** The probe passed 0.7 seconds after uvicorn listened. In run 1, the
  service waited for the probe's second attempt.
- **The gap after the probe is gone too.** The stream started 0.2 seconds after the probe passed,
  against 5.3 seconds in run 1. So most of those 5.3 seconds was the first question's one-time
  work, which startup now does.
- **The first-time work took 9.8 seconds,** against 2.5 to 3.8 on the Mac. In run 1, the same work
  was split between the first `/health` and the first question.

### What is left

Of the 22.3 seconds to the first event:

- the gateway took 4.3 seconds to start;
- the live service took 5.9 seconds to start uvicorn, which includes Python's imports;
- the first-time work took 9.8 seconds.

This fix changes none of these. On the Mac, LangGraph was most of the import time. The live
service starts only when the gateway calls it, so the two starts come one after the other.
