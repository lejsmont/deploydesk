# Milestone 07 — Close the self-improvement loop on one real failure

> **Parked on 2026-10-18.** [Milestone 09](milestone-09-ring7-prompt-loop.md) replaces this plan, and [ADR-0043](../../docs/adr/0043-park-coding-agent-loop-and-improve-prompts.md) explains why.

**Written 2026-09-06, during Ring 4. Runs last, after Rings 6 to 9.** Ring 4 built the whole
self-improvement loop and gated every piece with tests, then stopped one step short of running it
end to end. The answer flow had more rings ahead of it, and ADR-0028 had just made the loop a
separate top-level package with its own gate, so parking it costs the agent nothing. This file
holds everything that was left, with the decisions that were already locked, so the work restarts
from a record rather than from memory.

## For the planning chat that updates `PLAN.md`

Add this as a milestone after **M6 · Ring 5**. It is not a new ring: it is the unfinished second
half of Ring 4, deferred on purpose and dated. Three things need to reach `PLAN.md`:

1. Ring 4 shipped the loop as working, gated machinery — diagnose, propose, approve, implement,
   measure, close, re-test — but **no case has gone all the way round yet**. Any claim written
   about the loop before this milestone closes has to say that.
2. This milestone is what turns the loop from machinery into evidence: one failure from the
   deployed service's own traffic, fixed by two agents with a person approving twice, measured
   before and after, and left behind as a permanent regression test.
3. It needs a deployed service in front of it and a paid model run inside it, so it cannot be
   done in an afternoon and cannot be done for free.

---

**Ring / deliverable:** the self-improvement loop, run for real. Ring 4 left `improvement_loop/`
complete and green: `make improvement-check` runs its lint, type check, 126 tests, and the
closed-case regression file. What it has never done is take one genuine failure through
Diagnose → Propose → human approval → an agent's plan → human approval → a second agent's code →
a measured before-and-after → a closed case that a test now protects. That single run is the
deliverable, plus the write-up of what both agents got right and wrong.

**Exit criteria:**
- The loop runs end-to-end on **at least one real diagnosed failure**: Diagnose classifies it from
  recorded signals, Propose emits a change of one allowed kind, a human approves, and
  **before/after metrics on the frozen case set are published**. *(Moved here from Ring 4 on
  2026-09-06.)*
- A failure found in the **deployed service's own traffic** goes all the way round with nobody
  writing the fix by hand: one agent proposes the change from the judge's verdict, a person
  approves it, a **second agent writes the code**, the person approves that too, and the case ends
  as a permanent regression test plus a named Cloud Run revision. **One file shows every stage with
  its date**, and the person who wrote the expected answer for the new regression test is the
  reviewer, never the agent that wrote the fix. *(Moved here from Ring 4 on 2026-09-06.)*
- Every published before/after figure can be read from `improvement_loop/data/loop/cases.jsonl`
  without opening an eval results file, because `evals/results/` is not committed.
- The loop is still a separate top-level package when this milestone closes: `make check` runs no
  loop code, `make improvement-check` is green in CI, and
  `tests/test_agentic_flow_has_no_loop_imports.py` still fails the build if any `deploydesk` module
  imports the loop.

**Decisions carried from Ring 4 (override at kickoff — you arbitrate):**

1. **The comparison set is `evals/datasets/comparison_53.jsonl`, not `ring1_cases.jsonl`.** Ring 4's
   T5h copied the 53 cases into a file that later rings do not grow, because
   `metrics_from_results` demands a saved run hold exactly the ids in the file it reads, and a
   single case added anywhere else would make every earlier run useless as a before-run. All
   before/after numbers in this milestone come from the copy. If T5h did not land, the first task
   here is to work out whether any saved run is still usable, and to say so plainly before quoting
   a figure.
2. **The loop bends to the agent, never the reverse.** A ring of answer-flow work has happened
   since the loop was parked. Where an agent change broke the loop, the loop is fixed. No
   `deploydesk` module gains an import of `improvement_loop`, and no agent behavior changes to suit
   the loop.
3. **Neither agent may be told the answer.** The planner sees the judge's verdict, the recorded
   evidence, and your comment. The implementer sees the brief. If you find yourself writing the fix
   into the comment field, the run has proved nothing and should start again.
4. **What the fixed answer must contain is asked at close, and it comes from the person.** Never
   from the agent that wrote the fix — a test whose expectation came from the thing being tested
   passes for free. `improve close` refuses to run without it and records it word for word.
5. **One case is enough, and a rejected plan still counts.** If the planner suggests something
   wrong and you reject it, that is the approval gate working, and the record should show it.
   Publish it either way.
6. **The failure has to come from real traffic, not from the eval set.** A failure picked from the
   53 would prove the machinery and skip the part that matters, which is that the loop finds
   problems nobody predicted. Cloud Logging keeps request lines for 30 days by default, so Ring 4's
   traffic is long gone: this milestone asks the deployed service fresh questions.
7. **Both approval points stay with a person.** The recommendation is approved before anyone plans,
   and the plan is approved before anyone writes code. That pair is the claim this milestone makes,
   not the automation around it.

> Read `AGENTS.md`, `LEARNINGS.md`, ADR-0028, and this file before planning. Do **L0 first** — the
> loop has been sitting still while the agent moved underneath it, and finding out what that broke
> is cheaper than discovering it halfway through a paid run.

---

## Tasks

- [ ] **L0 — Wake the loop up and find out what moved underneath it**
  - Tool: implementer (GPT) + VS Code · reviewer: Claude Code.
  - Why: `improvement_loop/` imports `deploydesk.config`, `deploydesk.eval`, `deploydesk.judge`,
    `deploydesk.llm`, `deploydesk.prompting`, and `deploydesk.schema`. Ring 5 changed the agent
    without running the loop's gate on every commit — `ci.yml` listed it, but CI first ran on
    GitHub on 2026-09-24. The first job is a report of what broke and a mechanical fix, not new work.
  - Design decisions (locked):
    - **The smallest follow-through, never a redesign.** A renamed argument gets a renamed argument.
      If a change looks like it wants the loop rebuilt, stop and write it down for the person
      instead of building it.
    - **The saved record is read, not replaced.** `improvement_loop/data/loop/events.jsonl` keeps
      every dated row from Ring 4, and rows are only added to it. The stranded case
      `ans_refund_first_charge` sits at `plan_approved` on the unmerged branch
      `fix/ans_refund_first_charge` and stays there unless a person decides otherwise.
  - Steps:
    ```bash
    make improvement-check
    python3 -m improvement_loop.improve next
    git log --oneline m5-ring4..HEAD -- src/deploydesk
    ```
  - Done when (each asserted):
    - [ ] `make improvement-check` green, and `make check` still runs no loop command
    - [ ] `improve next` prints every open case, who it waits on, and its exact next command
    - [ ] every change made to the loop in this task is a follow-through to an agent change, named
          against the commit that caused it in the commit message
    - [ ] a `LEARNINGS.md` entry names what the agent changed underneath the parked loop and what it
          cost to catch up — the price of parking, recorded once so the next decision to park is
          made with a number
    - [ ] anything that cannot be fixed mechanically is written up for the person rather than built
    - [ ] committed

- [ ] **L1 — Turn exported traffic into cases** *(was Ring 4 T5g-b)*
  - Tool: implementer (GPT) + VS Code · reviewer: Claude Code.
  - Why: Everything the loop has ever read was an eval case somebody wrote in advance. The failures
    worth fixing are the ones nobody thought to write a case for. Ring 4's T5g-a already put the
    question and the answer in the deployed service's log behind the `LOG_ANSWER_TEXT` setting;
    nothing yet reads them back.
  - Design decisions (locked, carried from Ring 4 T5g):
    - **The case id is the date plus the query hash the service already logs.** No customer text
      inside an id, and the same question asked twice becomes one case rather than two.
    - **Live requests carry no labels, so most checks cannot run on them, and that is the point.**
      Traffic finds failures; the frozen 53 measures whether the fix worked. `metrics_from_results`
      already refuses any file that is not the full comparison set, so a traffic dump can never turn
      into a before/after number.
    - **The judge needs a mode that works without labels.** Its escalation verdict today compares
      its own answer to the human label, so with no label it has nothing to compare. Without one it
      still records its own verdict, and Diagnose compares that verdict to what the agent actually
      did — which is the comparison the loop wanted in the first place, and it also settles an
      oddity in the current code, where a judge disagreeing with a label is reported as the agent
      making an escalation error.
    - **Exporting the log is a read.** `gcloud logging read` creates nothing and changes nothing, so
      it does not fall under the rule that a person runs anything billable.
  - Steps:
    ```bash
    gcloud logging read \
      'resource.type="cloud_run_revision"
       AND resource.labels.service_name="deploydesk"
       AND jsonPayload.event="request_completed"
       AND timestamp>="<date>T00:00:00Z"' \
      --project deploydesk --format json > /tmp/dd-log.json

    python3 -m improvement_loop.improve scan --logs /tmp/dd-log.json
    ```
  - Done when (each asserted):
    - [ ] a real exported Cloud Logging payload becomes valid `ObservedCase` rows, including one
          escalated request and one answered request
    - [ ] the judge with no labels records its own escalation verdict and leaves the label
          comparison empty
    - [ ] Diagnose classifies a case with no label by comparing the judge's verdict to what the
          agent decided
    - [ ] a traffic dump is refused as a source of before/after numbers, and the refusal names the
          comparison set
    - [ ] the no-label judge change lives in `improvement_loop/`, or, if it has to touch
          `deploydesk.judge`, the agent's own tests still pass unchanged and the reviewer is told
          why the agent's judge had to move
    - [ ] `docs/ARCHITECTURE.md` updated in-change
    - [ ] committed

- [ ] **L2 — Close one case from the saved eval set** *(was Ring 4 T5f's open half)*
  - Tool: implementer (GPT) + VS Code · reviewer: Claude Code · human for the paid re-run.
  - Why: A fix that moved a number is not finished. It has to be measured on the comparison set next
    to the run before it, with the changed cases named, and it has to become a test so the same
    failure cannot return quietly. Ring 4 built and tested `measure`, `replan`, `close`, and `next`;
    what it never did was run them on a case that actually got fixed.
  - Design decisions (locked, carried from Ring 4 T5f):
    - **Two eval sets doing two different jobs.** The comparison set is the only source of
      before/after numbers. `improvement_loop/data/regression_cases.jsonl` gains one case each time
      the loop closes, and runs inside `make improvement-check`. Adding cases to the comparison set
      would change the denominator so no two runs could be compared — and the cases being added are
      ones just fixed, which climb the rate on their own.
    - **The person's gate is the whole comparison, not the planner's prediction.** `improve measure`
      prints all six rates from the run before and the run after, the regression result, and which
      cases changed direction. The planner's predicted metric is shown beside what actually
      happened and marked met or not.
    - **A worse result goes back to the planner.** `improve replan` records a second `planned` event
      for the same case. Nothing pushes a person to keep a change that did not work.
    - **The `measured` event stores the numbers, not a path to them.** `evals/results/*.jsonl` is not
      committed, so somebody with a fresh clone cannot open the run a published figure came from.
  - Steps:
    ```bash
    EVAL_DATASET=evals/datasets/comparison_53.jsonl make eval-live   # human-run: the after numbers
    python3 -m improvement_loop.improve measure --case <case-id> \
      --before evals/results/<before>.jsonl --after evals/results/<after>.jsonl
    python3 -m improvement_loop.improve close --case <case-id>       # or: improve replan --case <case-id>
    python3 -m improvement_loop.improve next
    ```
  - Done when (each asserted):
    - [ ] **one real diagnosed failure goes end-to-end** — a saved failure, a person's approval of
          the recommendation, a plan an agent wrote, a person's approval of that plan, code a second
          agent wrote, and a re-measure on the comparison set — with **before/after metrics
          published** in the README and `LEARNINGS.md`
    - [ ] the new regression case fails on the commit before the fix and passes on the commit after
          — both asserted
    - [ ] every published before/after figure is traceable to a row in
          `improvement_loop/data/loop/cases.jsonl`
    - [ ] the before-run and the after-run score the same file, and the record says which file that
          was
    - [ ] `make improvement-check` runs the closed case and fails if the fixed behavior regresses
    - [ ] committed

- [ ] **L3 — Run the whole loop once against the live service** *(was Ring 4 T6b — the headline evidence)*
  - Tool: you, driving both agents · reviewer: Claude Code on the resulting diff.
  - Why: L1 and L2 prove each piece on saved data. Nothing so far proves the pieces work together on
    a failure nobody wrote a case for. This is the only task that produces the claim the whole loop
    is for.
  - Design decisions (locked, carried from Ring 4 T6b):
    - **The failure has to come from real traffic, not from the eval set.** Ask the deployed service
      enough real support questions to produce one the judge objects to.
    - **Neither agent may be told the answer.** The planner sees the judge's verdict, the recorded
      evidence, and your comment. The implementer sees the brief.
    - **One case is enough, and a rejected plan still counts.** Publish it either way.
    - **The deployed service has to be the current one.** Ring 4's T6 deployed the image of its day.
      If Ring 5 shipped anything, redeploy before asking questions, or the failure found belongs to
      an image nobody runs any more.
  - Steps:
    ```bash
    # ask the deployed service real questions, then:
    gcloud logging read '...' --project deploydesk --format json > /tmp/dd-log.json
    python3 -m improvement_loop.improve scan --logs /tmp/dd-log.json
    python3 -m improvement_loop.improve decide                 # you approve the recommendation
    # /dd-plan … then improve approve-plan … then /dd-implement … then you review
    python3 -m improvement_loop.improve ingest --case <case>
    EVAL_DATASET=evals/datasets/comparison_53.jsonl make eval-live
    python3 -m improvement_loop.improve close --case <case> --revision <new revision id>
    ```
  - Done when (each asserted):
    - [ ] one failure from live traffic goes all the way round: judged, classified, the
          recommendation approved by you, planned by an agent, that plan approved by you, coded by a
          second agent, measured on the comparison set, added as a regression test, and live on a
          new Cloud Run revision
    - [ ] `improvement_loop/data/loop/cases.md` shows that case with every stage and its date,
          starting at one revision id and ending at a different one
    - [ ] the before/after names which cases changed and in which direction, and the README and
          `LEARNINGS.md` carry the same numbers
    - [ ] the regression test added by the run fails on the commit before the fix
    - [ ] the write-up says plainly what each agent got right and wrong, including any proposal you
          rejected
    - [ ] committed

- [ ] **L4 — Publish, then close** *(was Ring 4 T7's loop half)*
  - Tool: VS Code (+ implementer for the write-up).
  - Docs split (per `dev/skills/write-readme.md` + `update-architecture.md`): README owns how to run
    and test it; ARCHITECTURE owns how it fits together; ADRs own why. Plain-language word list
    applies. Do not put graph shape, node names, or module maps in the README.
  - Steps:
    - README: publish the **before/after table** from L2 and L3 beside the judge's disagreement
      rate; replace whatever Ring 4 wrote about the loop being built but never run; say in plain
      language who proposes a fix, who writes it, and where a person approves.
    - `LEARNINGS.md`: what the two agents got right and wrong, the cost of the paid runs, and what
      parking the loop for a ring actually cost when L0 caught up.
    - `docs/ARCHITECTURE.md`: the self-improvement section reflects the flow as it was actually run,
      not as it was designed.
    ```bash
    git tag -a m7-loop-closed -m "Self-improvement loop closed on one real failure, before/after published"
    ```
  - Done when (each asserted):
    - [ ] `make check` and `make improvement-check` both green; CI runs both; no judge or live model
          call in either
    - [ ] every published loop number carries the date and the model that produced it
    - [ ] a fresh engineer can follow the README from a saved run to a closed case without asking a
          question
    - [ ] `docs/ARCHITECTURE.md` matches what was run
    - [ ] tagged
  - Handoff: implementation stops after staging. A human reviewer creates the commit, then the
    annotated tag.

---

## Learnings (append as you go → copy durable ones to `LEARNINGS.md`)
- Carried from Ring 4: **billable commands are human-run.** `make eval-live`, the paid judge, and
  every `gcloud` command stay with the person.
- Carried from Ring 4: **the loop must not be able to edit its own evaluation criteria.** Propose
  writes to `improvement_loop/data/proposals/` only; `src/` and `evals/datasets/` are off-limits.
- Carried from Ring 4: **a done-when written as a number invites the cheapest thing that moves the
  number.** Every criterion here names the mechanism, not the figure.
- Watch: **the parked loop is the first thing to rot.** L0 exists because the agent moved for a
  whole ring while nobody read the loop's gate. If L0 turns out to be large, that is the finding —
  record what it cost before deciding to park anything again.
- Carried from Ring 6: **the running guide's loop steps have two gaps.** No step makes the "before"
  run on `comparison_53.jsonl`, and the result file names switch between timestamped and
  date-only forms. The first full run follows those steps and fixes them in the guide
  (`dev/reviews/2026-10-11-docs.md`, finding G8).
- Carried from Ring 6: **the diagnosis review gets a browser page.** On 2026-10-13 the person
  decided that every human review in the offline flow gets one. Today the person types `approved`
  or `rejected` into `improvement_loop/data/loop/review-YYYY-MM-DD.yaml`. Reuse the page that T14
  builds for the judge check.
- Carried from Ring 6: **anyone can run the judge and the loop from the guide.** On 2026-10-13 the
  person set this as the objective: running the judge once proves nothing without it. Milestone
  08's T14, the check of the `claude-opus-5` judge against a person's labels, moved here as the run
  that proves the path. The path has five properties:
  1. Settings once: `.env` holds the keys, models and prices, and one free command says what is
     missing.
  2. One short command per step, with no paths to copy: each step finds the newest output of the
     step before, and prints the next command.
  3. A browser page for every human review: the judge labels, and the diagnosis review above.
  4. A guide entry per step: the command, what it costs, what success looks like, and what to do
     if it fails.
  5. Proof: the person follows only the guide from start to finish, with no help from Claude Code
     or Codex.
  Also fix a defect found on 2026-10-13: a second judge run on the same day replaces that day's
  judge JSONL file, and `validate report` reads the day's first judge report.
- 2026-__-__: …

## Close checklist
- [ ] All tasks checked
- [ ] Exit criteria met: one failure from live traffic all the way round, before/after published,
      every figure readable from `improvement_loop/data/loop/cases.jsonl`, and the loop still a
      separate package with its own green gate
- [ ] `make check` and `make improvement-check` green locally and in CI
- [ ] Durable lessons in `LEARNINGS.md`, including what parking the loop for a ring cost
- [ ] Retention decision honored: `evals/results/` gitignored, exactly one committed sample,
      human-authored labels committed
- [ ] Process retro (compound loop, step 5): classify this milestone's reviewer misses,
      false-positives, and implementer misses; apply the cheapest durable prevention for each
      recurring one (automate → fix the source → reviewer-check → log); prune any dead check
- [ ] Tagged
- [ ] `PLAN.md` updated: the loop is no longer "built but never run"
