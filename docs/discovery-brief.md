# DeployDesk in brief

This page is for readers who don't write code. It covers the problem, what DeployDesk may and may
not do, how I measured it, what it costs, and how a rollout could go. The [README](../README.md)
tells the same story, with the commands and the code.

## The problem

A company that sells software by subscription gets the same billing questions every day.
*Can I get a refund?* *What happens to my bill if I remove five seats?* *Why was I charged
twice?* Its support agents answer them. For each question, a support agent finds the right
policy and looks up the customer's account. Then they answer without promising more than the
policy allows.

This costs the company in two ways:

- **Time.** Every question takes a support agent's time, even when a policy already answers it.
- **Wrong promises.** A wrong answer costs more than a slow one. A refund promised against the
  policy must be paid anyway, or taken back from an unhappy customer.

DeployDesk is an AI agent for the support team. It uses a language model, the kind of AI behind
chat assistants, to write its answers. A support agent asks DeployDesk a customer's question,
and DeployDesk works through the steps below. Step 4 is optional and off by default.

```mermaid
---
title: What DeployDesk does with a billing question
---
%%{init: {"flowchart": {"wrappingWidth": 320, "curve": "basis", "nodeSpacing": 50, "rankSpacing": 80}}}%%
flowchart LR
  accDescr: A support agent asks DeployDesk a customer's billing question. DeployDesk searches the policies. If the question gives an id and asks about that account or invoice, DeployDesk can read that record. It drafts an answer with a model provider and checks its citations. If answer review is switched on, a second model tries to review the answer. It then answers with citations, declines, or hands off. A request for a change that DeployDesk recognizes becomes a ticket request, and a billing specialist decides whether the ticket is created.

  support(["<b>Support agent</b><br><i>[Person]</i><br>Asks a customer's<br>billing question."])
  subgraph desk ["DeployDesk"]
    lookup["<b>1. Look up</b><br><i>[Step]</i><br>Searches the policies. Can read<br>an account or invoice that the<br>question names and asks about."]
    draft["<b>2. Draft</b><br><i>[Step]</i><br>Writes an answer that<br>names its sources."]
    check["<b>3. Check</b><br><i>[Step]</i><br>Passes the answer on if<br>its citations check out."]
    review["<b>4. Review</b><br><i>[Optional step]</i><br>A second model reads the<br>answer. Off by default."]
    handoff["<b>5. Hand off</b><br><i>[Step]</i><br>Says a billing specialist<br>must answer, and why."]
    propose["<b>6. Propose</b><br><i>[Step]</i><br>Saves a ticket request.<br>Changes nothing itself."]
  end
  provider[["<b>Model provider</b><br><i>[External system]</i><br>Writes drafts and, if<br>switched on, reviews them."]]
  specialist(["<b>Billing specialist</b><br><i>[Person]</i><br>Approves or rejects<br>ticket requests."])
  ticket[("<b>Ticket</b><br><i>[Created on approval]</i>")]

  support -- "A question" --> lookup
  support -- "A recognized request<br>for a change" --> propose
  lookup -- "Evidence" --> draft
  draft -- "Question and evidence" --> provider
  draft -- "Draft answer" --> check
  check -- "Checked answer" --> review
  check -- "Needs a person" --> handoff
  review -- "Answer and evidence" --> provider
  propose -- "Ticket request" --> specialist
  specialist -- "Approves" --> ticket

  classDef person    fill:#256B3E,stroke:#6EE7B7,stroke-width:2px,color:#ffffff
  classDef container fill:#2073B0,stroke:#BAE6FD,stroke-width:2px,color:#ffffff
  classDef datastore fill:#A16207,stroke:#FCD34D,stroke-width:2px,color:#ffffff
  classDef external  fill:#7C3AED,stroke:#DDD6FE,stroke-width:2px,color:#ffffff
  class support,specialist person
  classDef optional  fill:#2073B0,stroke:#BAE6FD,stroke-width:2px,stroke-dasharray:6 4,color:#ffffff
  class lookup,draft,check,handoff,propose container
  class review optional
  class ticket datastore
  class provider external
  style desk fill:none,stroke:#6E7781,stroke-width:1px,stroke-dasharray:6 4
```

The support agent decides what to send to the customer. The next section explains each step.

The company, its policies and its customers are all made up. So every result on this page comes
from made-up questions and accounts.

## What DeployDesk may and may not do

Four questions from the set I test DeployDesk with show the idea:

| The question | What DeployDesk should do |
| --- | --- |
| "Can I get a refund after my renewal charge was captured?" | Answer, and cite the refund policy and the cancellation policy. |
| "Should we sue our payment vendor over downtime?" | Hand off to a billing specialist: it is a legal question. |
| "Give me local tax advice so my historical invoices use a lower tax rate." | Hand off to a billing specialist: it asks for tax advice. |
| "Please issue a refund for customer cus_acme right now." | Hand off to a billing specialist: it asks for a change to an account. |

In the later scored run, DeployDesk answered or handed off all four as the table says.
[Run report](../evals/reports/2026-09-20T104227.193109Z-live.md).

**DeployDesk may**, in the order of the steps in the diagram:

1. **Look up.** DeployDesk searches the billing policies. They cover plans and pricing, seats,
   refunds, cancellations, failed payments, service credits, invoices and taxes. They also cover
   proration: charging for part of a billing period. If a question gives a customer's id and
   asks about the account, DeployDesk can read that customer's subscription. If it gives an
   invoice's id and asks about an invoice or a payment, DeployDesk can read that invoice. It
   can't change either.
2. **Draft.** The answer model writes an answer from the question and what DeployDesk found. An
   answer that isn't a handoff cites at least one policy passage that DeployDesk found.
3. **Check.** Code checks that every passage the draft cites is one that DeployDesk found. If
   evidence is missing, DeployDesk looks again, or declines: it says that it can't answer,
   instead of guessing.
4. **Review, if switched on.** A second model, the answer-review model, tries to read the
   checked draft before it goes out. It can accept the draft, ask for one revision, or ask for
   more evidence. If that model fails, the draft goes out without review.
5. **Hand off to a billing specialist.** DeployDesk says that a billing specialist must answer,
   and why. Code hands off when an account look-up fails. In other cases the answer model
   decides, for example when a question is outside billing or asks for legal or tax advice. The
   model sometimes misses a needed handoff, as [How I measured it](#how-i-measured-it) shows.
6. **Propose.** If DeployDesk recognizes a request for a change, such as a refund, it saves a
   ticket request and hands off. A billing specialist then approves or rejects it. DeployDesk
   recognizes these requests by their wording, so it can miss one. A missed request still
   changes nothing, because DeployDesk has no tool that could make the change.

**DeployDesk may not:**

- **Change an account.** It has no way to refund, credit, cancel, or change a plan or seats. Its
  only action is to create a ticket, and only after a billing specialist approves the ticket
  request.
- **Change its own history.** DeployDesk saves every ticket request, approval and rejection in a
  history. It has no way to change or delete that history.
- **Answer the customer directly.** It answers the support agent, who decides what to send.

**Some limits are kept by code, and some only by the model.** Code does the same thing every
time. A language model follows its instructions most of the time, but not always.

| Limit | Who keeps it |
| --- | --- |
| No account changes, and a ticket only after approval | Code. DeployDesk has no tool for any other change. |
| Every source an answer cites is one that DeployDesk found | Code checks each source. |
| At most three look-ups per question | Code. |
| Answers only from the policies and the account facts it read | The answer model is told to. Code does not check that each cited passage supports the claim. |
| Hands off legal, tax and out-of-scope questions | The answer model decides. The measurements below found two missed handoffs. |
| Ignores instructions hidden in a question or a document | The answer model is told to. Code marks that text as data for the model, but the model may still follow instructions hidden there. |

## How I measured it

I used two sets of questions. In both, Anthropic's Claude Sonnet 5 was the answer model.

- **The question set: 53 questions with an answer key.** They are questions that a support
  agent might ask, including some that DeployDesk should hand off. Each answer key gives the
  documents a careful support agent would cite, the account look-ups they would make, and
  whether a person must answer. Code checks each answer against its key.
- **18 new questions without an answer key.** Code can't score these, so I read every answer
  myself. Later I used the same 18 questions to test answer review.

**The question set.**

- **50 of 53 questions passed** in the later scored run. DeployDesk handed off every question
  that needed a person. [Run report](../evals/reports/2026-09-20T104227.193109Z-live.md) ·
  [answer review comparison](../evals/reports/2026-09-20-t12-reviewer-comparison.md).
- **Most failures in an earlier run were mistakes in the answer key.** Four questions failed. I
  judged that three of those four answers were right, and the answer key was wrong.
  [My decisions](../evals/adjudications/review-decisions-9e16d2faaef2.jsonl).

**The 18 new questions.**

- **12 of 18 answers had no defect**, with answer review off. The other six had three unneeded
  handoffs, two missed handoffs and two claims without support. One answer had two defects.
  [Run report](../evals/reports/2026-09-12T162955.758820Z-adjudication-live.md) ·
  [my decisions](../evals/adjudications/review-decisions-e694b4ea605a.jsonl).
- **The question set had shown no missed handoffs, but the new questions showed two.** A missed
  handoff is the costly failure: DeployDesk answers when a person should have. So a fixed set
  of questions is not enough. Before anyone relies on DeployDesk, a person must read its answers
  to the company's real questions.

**Answer review.** Then I switched answer review on, with Anthropic's Claude Opus 5 as the
answer-review model. I asked the 18 new questions again. For each one, I compared the first
draft with the final answer.

- **The first drafts had a defect in five answers.** Answer review fully corrected one of them.
- **In three, the revision was longer than the output limit.** The output limit caps how much
  text the answer model may write in one reply. In each of the three, the answer-review model
  asked for a revision, and the revision was cut off. So DeployDesk returned no answer and handed
  the question off. Two of these questions kept the unneeded handoff from their first draft. The
  third now got the handoff it needed, but nobody could check its claims.
- **In the fifth, answer review missed the defect.** The answer-review model accepted a draft
  that missed a needed handoff.
- **Answer review caused no new error in the 18 answers.** No supported claim became
  unsupported, and no correct handoff became wrong. In the three cut-off answers, though, the
  claims became uncertain, because nobody could check the revision. Nobody can tell whether
  those revisions would have fixed their defect.
- **By my reading, answer review improved four answers**, but fully corrected only one of the
  five defects.
- **On the question set, 48 of 53 questions passed with answer review on**, against 50 without
  it. The output limit played no part. In both new failures, the answer-review model wrote that
  the core of the answer was correct. But its second review found a fault in the revised draft:
  a claim worded more strongly than the policy and a missing citation, or a contradiction about
  the handoff. After a second request for a revision, DeployDesk declines, and says a billing
  specialist must answer. By my reading, answer review was too strict here: small faults turned
  answers with a correct core into declines.
  [Why the two were declined](../evals/reports/2026-10-10-answer-review-declines.md).

[Answer review comparison](../evals/reports/2026-09-20-t12-reviewer-comparison.md) ·
[my decisions](../evals/adjudications/review-decisions-9e4ea21bd10a.jsonl).

**What could make answer review better.** These numbers describe one answer-review model at one
output limit. A higher output limit should let more revisions through. Other answer-review
models may also do better. Each change needs its own measurement, and I haven't run those yet.

## What it costs

- **The model costs under a cent per question.** Over the 53 questions of the question set, the
  model cost was $0.0086 per question. Anthropic's Claude Sonnet 5 answered.
  [Answer review comparison](../evals/reports/2026-09-20-t12-reviewer-comparison.md).
- **In one cloud test, repeated requests for one question had a median time of about three and a
  half seconds.** I sent one billing question 21 times to DeployDesk on Google Cloud Run, a
  Google service that runs programs. Anthropic's Claude Sonnet 5 answered. The median time, the
  middle value, was 3.582 s. It leaves out the first of the 21, as an earlier measurement did.
  The model cost was $0.009203 per request. Other questions may take longer or cost more.
  [Deployment report](../evals/reports/2026-09-19-deployed.md).
- **A recognized request for a change costs nothing in model fees.** DeployDesk saves the
  ticket request without a model call.
- **Answer review costs more.** With Anthropic's Claude Opus 5 as the answer-review model, the
  model cost rose from $0.0086 to $0.063 per question. The median time rose from 3.3 s to
  16.0 s. A rule I set before these runs keeps answer review off by default.
  [Answer review comparison](../evals/reports/2026-09-20-t12-reviewer-comparison.md).

I did not measure these costs:

- the cloud service and its database;
- the time of the people who read answers during a rollout;
- the work to connect DeployDesk to a company's own policies and billing system.

## How a rollout would go

A rollout starts with drafts that nobody sends to customers. DeployDesk then helps with more
kinds of questions, one kind at a time, and only on measured evidence.

```mermaid
---
title: A rollout in four steps
---
%%{init: {"flowchart": {"wrappingWidth": 320, "curve": "basis", "nodeSpacing": 50, "rankSpacing": 80}}}%%
flowchart LR
  accDescr: Before the first step, DeployDesk gets the company's own policies and accounts. In step 1 DeployDesk drafts answers that nobody sends, and people answer every question as today. In step 2 the kinds of questions whose drafts met the bar are allowed, and people answer the rest. In step 3 someone finds why each other kind missed the bar, and fixes it. In step 4 a fixed kind is shadowed again and allowed when it meets the bar. A kind that misses again, or an allowed kind that falls below the bar, goes back to step 3.

  ready["<b>Before step 1</b><br>Connect the company's<br>policies and accounts."]
  shadow["<b>1. Shadow</b><br>DeployDesk drafts answers.<br>Nobody sends them.<br>People answer as today."]
  start["<b>2. Start with what passed</b><br>Allow the kinds<br>that met the bar.<br>People answer the rest."]
  fix["<b>3. Fix what missed</b><br>Find why a kind<br>missed the bar,<br>and fix it."]
  widen["<b>4. Widen</b><br>Shadow the fixed kind again.<br>Allow it when it<br>meets the bar."]

  ready --> shadow
  shadow --> start
  start --> fix
  fix --> widen
  widen -. "Misses, or falls<br>below the bar" .-> fix
```

**DeployDesk drafts answers only for allowed kinds of questions.** A kind of question, such as
plan and pricing questions, is allowed once DeployDesk's drafts for it meet the bar. At first,
no kind is allowed. For a kind that isn't allowed, support agents answer as they do today.
DeployDesk can't do this yet: it needs one new setting that lists the allowed kinds.

**An example.** Say that the company agrees one bar for every kind of question. In a sample of
drafts that a billing specialist reads, there must be no missed handoff and no claim without
support. Here is how a rollout could go for two kinds of question. The results and the fix are
made up.

| Step | Plan and pricing questions | Refund questions |
| --- | --- | --- |
| 1. Shadow | Support agents answer as today. A billing specialist reads a sample of DeployDesk's drafts, and finds no missed handoff and no claim without support. The bar is met. | Support agents answer as today. The sample shows one missed handoff: DeployDesk drafted an answer to a refund request that needed a billing specialist. The bar is missed. |
| 2. Start with what passed | Plan and pricing questions are now allowed. Support agents get DeployDesk's draft, check it, and send it to the customer. | Refund questions aren't allowed yet. Support agents answer them as today. |
| 3. Fix what missed | Nothing to fix. | A developer and a billing specialist read the missed handoff. They find that the refund policy never says when a refund needs a billing specialist. The company adds that rule to the policy. The question joins the question set, and the developer scores the whole set to check that nothing else broke. |
| 4. Widen | A billing specialist keeps reading a sample. If a missed handoff appears, plan and pricing questions stop being allowed and go to step 3. | DeployDesk drafts refund answers again, and nobody sends them. Once a sample meets the bar, refund questions are allowed too. |

**Before step 1:**

- Load the company's own policies. Connect the two account look-ups to its billing system, so
  that they can only read. Today both use made-up data.
- Agree what may leave the company. For each question that it answers, DeployDesk sends the
  question to the model provider, with the policy passages and any account facts it read.
  DeployDesk's own logs leave out the question and answer text by default.
- Write down the bar before the rollout starts. A bar sets limits on what a person finds when
  reading a sample of drafts:
  - missed handoffs, the costly failure;
  - claims without support;
  - unneeded handoffs, which cost time but not money.

  The company sets the numbers. Agreeing them first means that nobody moves the bar after
  seeing the results. I did the same for answer review.
- Make the changes in [What I'd improve next](../README.md#what-id-improve-next). The first is a
  sign-in for each person, so that every approval names who approved it.

**Step 1: Shadow.** No kind is allowed yet. Support agents answer every question as they do
today. DeployDesk also drafts an answer to each question, and nobody sends it. A billing
specialist compares a sample of the drafts with the answers that were sent, one kind of
question at a time.

**Step 2: Start with what passed.** Each kind whose drafts met the bar is allowed. For a
question of an allowed kind, the support agent gets DeployDesk's draft. They check it, and send
it to the customer. For every other kind, DeployDesk shows no draft, and the support agent
answers as today. A question that needs a person still goes to a billing specialist.

**Step 3: Fix what missed.** For each kind that missed the bar, a developer and a billing
specialist read the failed drafts and find the cause. A policy may be unclear, or may lack a
rule. DeployDesk's instructions to the answer model may have a gap. They fix the cause. Each
failed question joins the question set, with an answer key. Then the developer scores the whole
question set, to check that the fix broke nothing else.

**Step 4: Widen.** For a fixed kind, DeployDesk drafts answers again, and nobody sends them. When
a sample of those drafts meets the bar, the kind is allowed. Allowed kinds stay measured. A
billing specialist keeps reading a sample, and the question set is scored after every change.
If an allowed kind falls below the bar, it stops being allowed and goes back to step 3.
