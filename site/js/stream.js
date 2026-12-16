/**
 * Runs one question in live mode. It sends the question to the gateway, at /live/run on
 * the page's own origin, and reads the reply line by line as it arrives.
 *
 * A run that starts answers with one JSON object on each line: DeployDesk's step events,
 * then DeployDesk's last line, `run_finished` or `run_failed`, then the gateway's own last
 * line, `gateway_finished`, with the run's cost and the allowance left.
 *
 * Nothing here touches the page, and nothing here keeps the code or the question: the
 * caller passes both in, and they go into the request's body and nowhere else.
 */

/**
 * Reads a reply's body as text, and calls `onLine` with each whole line as it arrives.
 * Throws what `onLine` throws, and what the browser throws when the connection drops.
 */
async function eachLine(response, onLine) {
  const reader = response.body.getReader(), decoder = new TextDecoder();
  let pending = "";
  try {
    for (;;) {
      const {done, value} = await reader.read();
      pending += done ? decoder.decode() : decoder.decode(value, {stream: true});
      const lines = pending.split("\n");
      // why: the last piece has no line end yet. At the end, an unfinished line isn't a line.
      pending = lines.pop();
      for (const line of lines) {
        if (line.trim()) onLine(line);
      }
      if (done) return;
    }
  } finally {
    // why: after a line the page can't read, the rest of the reply is of no use.
    reader.cancel().catch(() => {});
  }
}

/**
 * Sends one question, and reads the run.
 *
 * - `code`: the access code. `question`: the text that DeployDesk answers. `answerReview`:
 *   whether answer review is on for this run.
 * - `onStart()`: called once, when the gateway says that the run has started.
 * - `onEvent(event)`: called with each step event as it arrives. When it throws, the run's
 *   reply counts as one that the page can't read.
 *
 * Returns one of:
 * - {refused, ...}: the run didn't start. `refused` is the reason from the gateway's
 *   refusal, "too_many_requests" for HTTP 429 without a reason, "no_answer" when no reply
 *   came, or "unknown" for a reply that the page can't read;
 * - {ended, finished, failed, gateway}: the run started. `finished` is the `run_finished`
 *   line, `failed` the `run_failed` line and `gateway` the `gateway_finished` line, each
 *   null when it didn't come. `ended` is:
 *   - "finished": the answer came, then the gateway's line;
 *   - "failed": DeployDesk said that the run failed;
 *   - "broken": the gateway's line came with no answer before it;
 *   - "dropped": the reply ended, or the connection dropped, before the gateway's line;
 *   - "unreadable": a line wasn't one that the page can read.
 */
export async function runQuestion({code, question, answerReview}, {onStart, onEvent}) {
  let response;
  try {
    response = await fetch("/live/run", {
      method: "POST",
      cache: "no-store",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({code, question, answer_review: answerReview}),
    });
  } catch {
    return {refused: "no_answer"};
  }
  if (!response.ok) {
    const reply = await response.json().catch(() => null);
    return {refused: typeof reply?.reason === "string" ? reply.reason : response.status === 429 ? "too_many_requests" : "unknown"};
  }
  // why: a reply with no body to read isn't a run. A page in front of the gateway could
  // answer 200 with a page of its own.
  if (!response.body || !response.headers.get("Content-Type")?.includes("ndjson")) return {refused: "unknown"};
  onStart();
  const run = {ended: "dropped", finished: null, failed: null, gateway: null};
  let readable = true;
  try {
    await eachLine(response, line => {
      // why: `readable` stays false if the line can't be parsed, or the caller can't use it.
      readable = false;
      const event = JSON.parse(line);
      if (event.event === "run_finished") run.finished = event;
      else if (event.event === "run_failed") run.failed = event;
      else if (event.event === "gateway_finished") run.gateway = event;
      else onEvent(event);
      readable = true;
    });
  } catch {
    // The connection dropped, or a line couldn't be read. `readable` says which.
  }
  if (!readable) run.ended = "unreadable";
  else if (run.gateway) run.ended = run.finished ? "finished" : run.failed ? "failed" : "broken";
  return run;
}
