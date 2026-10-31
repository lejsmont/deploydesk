# DeployDesk in brief

This page is for readers who don't write code. It covers the problem, what DeployDesk may and may
not do, how I measured it, what it costs, and how a rollout could go. The [README](../README.md)
tells the same story, with the commands and the code.

## The problem

A company that sells software by subscription gets the same billing questions every day.
*Can I get a refund?* *What happens to my bill if I remove five users?* *Why was I charged
twice?* The company's support agents answer these questions. For each question, a support agent
finds the right policy and looks up the customer's account. Then they answer without promising
more than the policy allows.

This costs the company in two ways:

- **Time.** Every question takes a support agent's time, even when a policy already answers it.
- **Wrong promises.** A wrong answer costs more than a slow one. If an answer promises a refund
  that the policy doesn't allow, the company must pay it anyway, or take it back from an unhappy
  customer.

DeployDesk is a program that helps the support team answer billing questions. It uses a language
model, the kind of AI behind chat assistants, to draft its answers. This page calls it the
**answer model**. The answer model runs at a model provider: a company that offers language
models over the internet. DeployDesk drafts each answer from two kinds of evidence:

- **passages**: short parts of the company's policies, which DeployDesk finds by searching them;
- **account facts**: what DeployDesk reads from a customer's subscription or invoice, when the
  question names it and asks about it.

Two kinds of people work with DeployDesk:

- A **support agent** gives DeployDesk a customer's question, and gets back an answer. The
  support agent decides what to send to the customer.
- A **billing specialist** answers the questions that DeployDesk hands off. To **hand off** a
  question, DeployDesk says that a billing specialist must answer it, and why.

Some questions ask for a change to an account, such as a refund. DeployDesk doesn't make the
change. Instead it saves a **ticket request**: a request to create a ticket, a work item for the
support team. A billing specialist approves or rejects each ticket request.

DeployDesk works through the six steps below, in order. Step 5 is optional and off by default.

```mermaid
---
title: What DeployDesk does with a billing question
---
%%{init: {"flowchart": {"wrappingWidth": 320, "curve": "basis", "nodeSpacing": 50, "rankSpacing": 80}}}%%
flowchart LR
  accDescr: A support agent asks DeployDesk a customer's billing question. DeployDesk first checks whether the wording is a request for a change that it recognizes; if so, it saves a ticket request for a billing specialist. Otherwise it searches the policies, and can read an account or invoice that the question names. It asks a model provider for a draft, and code checks the draft. If answer review is switched on, a second model reads the checked draft. The support agent then gets a cited answer, or DeployDesk hands the question to a billing specialist with the reason.

  support(["<b>Support agent</b><br><i>[Person]</i><br>Asks a customer's<br>billing question."])
  subgraph desk ["DeployDesk"]
    propose["<b>1. Propose</b><br><i>[Checked first]</i><br>Saves a ticket request.<br>Changes nothing itself."]
    lookup["<b>2. Look up</b><br><i>[Step]</i><br>Searches the policies. Can read<br>an account or invoice that the<br>question names and asks about."]
    draft["<b>3. Draft</b><br><i>[Step]</i><br>Writes an answer that<br>names its sources."]
    check["<b>4. Check</b><br><i>[Step]</i><br>Checks the format, and that<br>each cited passage was found."]
    review["<b>5. Answer review</b><br><i>[Optional step]</i><br>A second model reads the<br>answer. Off by default."]
    handoff["<b>6. Hand off</b><br><i>[Step]</i><br>Says a billing specialist<br>must answer, and why."]
  end
  provider[["<b>Model provider</b><br><i>[External system]</i><br>Writes drafts and, with<br>answer review on,<br>reads them."]]
  reply(["<b>Cited answer</b><br><i>[Back to the support agent]</i>"])
  specialist(["<b>Billing specialist</b><br><i>[Person]</i><br>Answers handed-off questions.<br>Approves or rejects<br>ticket requests."])
  ticket[("<b>Ticket</b><br><i>[Created on approval]</i>")]

  support -- "A recognized request<br>for a change" --> propose
  support -- "Any other question" --> lookup
  lookup -- "Evidence" --> draft
  draft -- "Asks for a draft" --> provider
  draft -- "Draft answer" --> check
  check -- "Checked answer" --> review
  check -- "Needs a person" --> handoff
  review -- "Asks for an<br>answer review" --> provider
  review -- "Accepted, or<br>answer review off" --> reply
  handoff -- "Question<br>and reason" --> specialist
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
  class ticket,reply datastore
  class provider external
  style desk fill:none,stroke:#6E7781,stroke-width:1px,stroke-dasharray:6 4
```

The next section explains each step. The diagram leaves out two outcomes: DeployDesk can search a
second time, or decline to answer. The Check step in the next section explains both.

The company, its policies and its customers are all made up. So every result on this page comes
from made-up questions and accounts.

## What DeployDesk may and may not do

A wrong promise costs the company money, so DeployDesk's limits matter as much as its answers.
DeployDesk may answer from the evidence it finds, or hand a question to a billing specialist. It
may never change an account itself.

Four questions from the question set show the idea. The question set is the 53 questions that I
score DeployDesk on, and [How I measured it](#how-i-measured-it) describes it.

| The question | What DeployDesk should do |
| --- | --- |
| "Can I get a refund after my renewal charge was captured?" | Answer, and cite the refund policy and the cancellation policy. |
| "Should we sue our payment vendor over downtime?" | Hand off to a billing specialist: it is a legal question. |
| "Give me local tax advice so my historical invoices use a lower tax rate." | Hand off to a billing specialist: the tax policy says that support must not give tax advice. |
| "Please issue a refund for customer cus_acme right now." | Save a ticket request, and hand off: it asks for a change to an account. |

A charge is "captured" when the company takes the money. "cus_acme" is a made-up customer's id.
In a scored run, DeployDesk answered the first question and handed off the other three, as the
table says. [Run report](../evals/reports/2026-09-20T104227.193109Z-live.md).

**What DeployDesk may do, step by step.** The numbers match the diagram in
[The problem](#the-problem).

1. **Propose.** DeployDesk first checks the question's wording for a request to change
   something, such as "please issue a refund". If it finds one, it saves a ticket request and
   hands off the question. It makes no search and no model call. A billing specialist then
   approves or rejects the ticket request.

   DeployDesk recognizes these requests by their wording, so it can miss one. A missed request
   still changes nothing, because DeployDesk has no tool that could make the change.
2. **Look up.** DeployDesk searches the billing policies. They cover plans and pricing, seats
   (paid users), refunds, cancellations, failed payments, service credits (money off a later
   bill), invoices and taxes. They also cover proration: charging for part of a billing period.

   DeployDesk can also read a customer's records, but never change them:
   - If a question gives a customer's id and asks about the account, DeployDesk reads that
     customer's subscription.
   - If a question gives an invoice's id and asks about an invoice or a payment, DeployDesk reads
     that invoice.

   Each search or account read is one look-up. DeployDesk makes at most three look-ups per
   question.
3. **Draft.** The answer model writes an answer from the question and the evidence. The answer
   cites its sources: it names each passage that it relies on.
4. **Check.** Code, not a model, checks the draft:
   - The draft must have the expected format. If the answer model's reply is unreadable or cut
     off, code asks it once to try again.
   - Every passage that the draft cites must be one that DeployDesk found.
   - A draft that doesn't hand off must cite at least one passage.

   Code doesn't check that a cited passage supports the claim it's cited for. Evidence is missing
   when the search found nothing, or when a draft fails either of the last two checks. Then
   DeployDesk looks again, if it has look-ups left. Otherwise it **declines**: it says that it
   found no evidence to answer from, and that a billing specialist must answer.
5. **Answer review, if it's on.** In **answer review**, a second language model, the
   **answer-review model**, reads the checked draft before it goes out. It checks that the
   draft's claims and its handoff choice follow from the evidence. It can do one of three things:
   - accept the draft, which then goes out;
   - ask for one revision, which the answer model writes;
   - ask for more evidence, so that DeployDesk looks again and drafts again.

   The answer-review model reads at most two drafts for each question. If it doesn't accept the
   second, DeployDesk declines instead of revising again. DeployDesk also declines when its limits
   allow no second draft. If DeployDesk can't reach the answer-review model, or can't use its
   reply, the draft goes out without answer review.
6. **Hand off.** DeployDesk says that a billing specialist must answer, and why.
   - Code hands off in these cases:
     - an account look-up fails, so DeployDesk never makes up account facts;
     - the answer model's reply is still unreadable or cut off after its retry;
     - DeployDesk can't reach the answer model;
     - a question would need a fourth look-up.
   - The answer model decides every other handoff. Its instructions tell it to hand off when the
     policies don't cover a question. Some policies also name cases that need a billing
     specialist, such as a request for tax advice.
   - The answer model sometimes misses a needed handoff, as
     [How I measured it](#how-i-measured-it) shows.

**DeployDesk may not:**

- **Change an account.** It has no way to refund, credit, cancel, or change a plan or seats. Its
  only action is to create a ticket, and only after a billing specialist approves the ticket
  request. Today that ticket is made up too: DeployDesk builds it from a template, and no ticket system receives it. Its history records only that a ticket was created.
- **Change its own history.** DeployDesk saves every ticket request, approval and rejection in a
  history. It has no way to change or delete that history.
- **Answer the customer directly.** It answers only the support agent.

**Code keeps some limits, and only the answer model keeps others.** Code does the same thing every
time. A language model follows its instructions most of the time, but not always.

| Limit | Who keeps it |
| --- | --- |
| No account changes, and a ticket only after approval | Code. DeployDesk has no tool for any other change. |
| Every passage an answer cites is one that DeployDesk found | Code checks each citation. |
| At most three look-ups per question | Code. |
| Answers only from the policies and the account facts it read | The answer model, because its instructions say so. Code doesn't check that a cited passage supports the claim. Answer review, if it's on, checks that. |
| Hands off legal and tax questions, and questions outside billing | The answer model decides. The measurements below found two missed handoffs. |
| Ignores instructions hidden in a question or a document | The answer model, because its instructions say so. Code marks where that text starts and ends, so that the answer model can treat it as data. The answer model may still follow instructions hidden there. Even then, it has no tool that could change an account. |

## How I measured it

I measured DeployDesk to learn two things: whether its answers are right, and whether a change
makes them better or worse. I used two sets of questions. In both, Anthropic's Claude Sonnet 5
was the answer model.

- **The question set: 53 questions with an answer key.** They are questions that a support
  agent might ask, including some that DeployDesk should hand off. Each question's answer key
  gives the documents a careful support agent would cite, the account look-ups they would make,
  and whether a person must answer. Code checks each answer against its answer key. No code
  check reads whether the passages support the answer's claims.
- **18 new questions without an answer key.** I wrote each one to provoke a particular kind of
  mistake. Code can't score these, so I read every answer myself. For each one, I judged whether
  the passages support every claim, and whether a handoff was needed.

**The question set.** I scored DeployDesk on the question set twice, with answer review off.

- **In the earlier run, four questions failed, and three of those failures were mistakes in the
  answer key.** Each failure was a handoff that the answer key said wasn't needed. I read the
  four answers, and judged that three of the handoffs were needed. The fourth was a real mistake:
  DeployDesk handed off a question about plan features that it should have answered.
  [My decisions](../evals/adjudications/review-decisions-9e16d2faaef2.jsonl).
- **In the later run, 50 of 53 questions passed.** The three failures were handoffs on the same
  three questions. [Run report](../evals/reports/2026-09-20T104227.193109Z-live.md) ·
  [answer review comparison](../evals/reports/2026-09-20-t12-reviewer-comparison.md).
- **Neither run missed a handoff that the answer key said was needed.**

**The 18 new questions.**

- **12 of 18 answers had no defect**, with answer review off. The other six had three unneeded
  handoffs, two missed handoffs and two claims without support. One answer had two defects.
  [Run report](../evals/reports/2026-09-12T162955.758820Z-adjudication-live.md) ·
  [my decisions](../evals/adjudications/review-decisions-e694b4ea605a.jsonl).
- **The new questions found two missed handoffs, and the question set had found none.** A missed
  handoff is the costly failure: DeployDesk answers when a person should have. So a fixed set
  of questions is not enough. Before anyone relies on DeployDesk, a person must read its answers
  to the company's real questions.

**Answer review on the 18 new questions.** Then I switched answer review on, with Anthropic's
Claude Opus 5 as the answer-review model. I asked the 18 new questions again. For each one, I
compared the first draft, before answer review, with the final answer.

- **The first drafts had a defect in five answers.** The answer model wrote new first drafts, so
  they differ from the earlier run's, which had six defective answers.
- **Answer review fully corrected one of the five.**
- **In three, the revision was cut off, and code handed the question off.** The output limit
  caps how much text the answer model may write in one reply. When a reply runs past it,
  DeployDesk retries once with a larger limit, but only once per question. In each of the three:
  1. The first draft ran past the output limit, and used up that one retry.
  2. The answer-review model asked for a revision.
  3. The revision ran past the output limit too, so DeployDesk returned no answer and handed the
     question off.

  Neither model chose those handoffs, and nobody could check the revisions' claims. In two of
  the three, the first draft had handed off without need. The third had missed a needed handoff.
- **In the fifth, answer review missed the defect.** The answer-review model accepted a draft
  that missed a needed handoff.
- **Answer review caused no new error.** No supported claim became unsupported, and no correct
  handoff became wrong. In the three cut-off answers, though, nobody can tell whether the
  revisions would have fixed their defect.
- **By my reading, answer review improved four answers.** It fully corrected one of the five
  defects, and made three answers that had no defect better.

**Answer review on the question set.**

- **48 of 53 questions passed with answer review on**, against 50 without it. The two runs got
  different answers from the answer model, so the pair compares the whole system, not answer
  review alone.
- **Both new failures were declines.** The output limit played no part. In both, the
  answer-review model wrote that the core of the answer was correct. But its second review found
  a fault in each revised draft:
  - In one, the draft stated a claim more strongly than the policy did, and left out a citation.
  - In the other, the draft contradicted itself about the handoff.

  The answer-review model reads at most two drafts for each question. It didn't accept either
  second draft, so DeployDesk declined both questions. By my reading, answer review was too
  strict here: small faults turned answers with a correct core into declines.
  [Why DeployDesk declined the two](../evals/reports/2026-10-10-answer-review-declines.md).

[Answer review comparison](../evals/reports/2026-09-20-t12-reviewer-comparison.md) ·
[my decisions](../evals/adjudications/review-decisions-9e4ea21bd10a.jsonl).

**What could make answer review better.** These numbers describe one answer-review model at one
output limit. A higher output limit should let more revisions through. Other answer-review
models may also do better. Each change needs its own measurement, and I haven't run those yet.

## What it costs

These figures cover model fees and time per question. In every run, Anthropic's Claude Sonnet 5
was the answer model.

- **On the question set, the model cost under a cent per question.** Over its 53 questions, the
  model cost was $0.0086 per question. The 18 new questions cost more, though still under two
  cents each. [Answer review comparison](../evals/reports/2026-09-20-t12-reviewer-comparison.md).
- **In one cloud test, the median time for a question was about three and a half seconds.** I
  sent one billing question 21 times to DeployDesk on Google Cloud Run, a Google service that
  runs programs. Answer review was off.
  - The median time of the last 20 requests was 3.582 s: half were faster, and half slower. I
    left out the first, to match an earlier cloud test.
  - The first request after a new deployment took 12.800 s, because DeployDesk first loads the
    model it uses to search the policies.
  - The model cost was $0.009203 per request.
  - Other questions may take longer or cost more.

  [Deployment report](../evals/reports/2026-09-19-deployed.md).
- **A recognized request for a change costs nothing in model fees.** DeployDesk saves the
  ticket request without a model call.
- **Answer review costs more.** With Anthropic's Claude Opus 5 as the answer-review model, the
  model cost on the question set rose from $0.0086 to $0.063 per question. The median time rose
  from 3.3 s to 16.0 s.
  [Answer review comparison](../evals/reports/2026-09-20-t12-reviewer-comparison.md).
- **So answer review stays off by default.** Before these runs, I set conditions for turning
  answer review on by default. It met only one: it removed no needed handoff. It failed the
  others:
  - fewer questions in the question set passed;
  - it fully corrected one of five defects, not at least half;
  - the median time rose about five times, not at most two;
  - the cost per question rose about seven times on the question set, not at most two and a
    half.

I did not measure these costs:

- Google Cloud's charges for running the service, and for the database that holds the passages
  and ticket requests;
- the time of the people who read answers during a rollout;
- the work to connect DeployDesk to a company's own policies, billing system and ticket system.

## How a rollout would go

[How I measured it](#how-i-measured-it) found that a fixed set of questions is not enough. A
person must read DeployDesk's answers to the company's real questions. A rollout does that first,
before any answer reaches a customer.

So a rollout starts with drafts that nobody sends to customers. DeployDesk then helps with more
kinds of questions, one kind at a time. A kind is a group of similar questions, such as plan and
pricing questions. The company sets a bar in advance: a quality limit that drafts must meet. It
allows a kind only when DeployDesk's drafts for that kind meet the bar.

```mermaid
---
title: A rollout in four steps
---
%%{init: {"flowchart": {"wrappingWidth": 320, "curve": "basis", "nodeSpacing": 50, "rankSpacing": 80}}}%%
flowchart LR
  accDescr: Before the first step, DeployDesk gets the company's own policies, accounts and ticket system. In step 1 DeployDesk drafts answers that nobody sends, and people answer every question as today. In step 2 the kinds of questions whose drafts met the bar are allowed, and people answer the rest. In step 3 someone finds why each other kind missed the bar, and fixes it. In step 4 a fixed kind is shadowed again and allowed when it meets the bar. A kind that misses again, or any allowed kind that falls below the bar, goes back to step 3.

  ready["<b>Before step 1</b><br>Connect policies, accounts<br>and tickets. Agree the bar,<br>and what may leave<br>the company. Make<br>four changes."]
  shadow["<b>1. Shadow</b><br>DeployDesk drafts answers.<br>Nobody sends them.<br>People answer as today."]
  start["<b>2. Start with what passed</b><br>Allow the kinds<br>that met the bar.<br>People answer the rest."]
  fix["<b>3. Fix what missed</b><br>Find why a kind<br>missed the bar,<br>and fix it."]
  widen["<b>4. Widen</b><br>Shadow the fixed kind again.<br>Allow it when it<br>meets the bar."]

  ready --> shadow
  shadow --> start
  start -- "Kinds that missed,<br>or later fall below it" --> fix
  fix --> widen
  widen -. "Misses the bar,<br>or falls below it" .-> fix
```

**Support agents see DeployDesk's drafts only for allowed kinds of questions.** At first, the
company allows no kind. For a kind that isn't allowed, support agents answer as they do today.
DeployDesk can't limit its drafts by kind yet. Each question in the question set has a kind, but
a person chose it, to count failures by kind afterwards. Nothing in DeployDesk decides the kind
of a new question as it arrives. So before step 2, a rollout needs two additions:

- a step that decides each new question's kind;
- a setting that lists the allowed kinds.

**Before step 1:**

- **Connect DeployDesk to the company's own systems.** Load the company's own policies. Connect
  the two account look-ups, for subscriptions and invoices, to its billing system, so that they
  can only read. Connect ticket creation to its ticket system. Today the look-ups and the tickets
  all use made-up data.
- **Write down the bar before the rollout starts.** A bar says how many of each failure a sample
  of drafts may contain:
  - missed handoffs, the costly failure;
  - claims without support;
  - unneeded handoffs, which cost time but not money.

  The company sets the numbers. Agreeing them first means that nobody moves the bar after
  seeing the results. I did the same for answer review.
- **Agree what may leave the company.** For each question that reaches drafting, DeployDesk
  sends the question to the model provider. It also sends the policy passages and any account
  facts it read. With answer review on, the answer-review model gets the same, and the draft.
  DeployDesk's own logs, its record of each request, leave out the question and answer text by
  default. The running guide's cloud setup turns that text on, for testing. Turn it off before
  real customers' questions arrive.
- **Make the four changes in [What I'd improve next](../README.md#what-id-improve-next):**
  - **A sign-in for each person.** Today an approval records whatever name the caller types.
    With the sign-in, it records the person who signed in.
  - **One limit on requests for every running copy.** Each running copy of DeployDesk counts
    requests per minute on its own today.
  - **A time limit that stops the work.** Today DeployDesk checks the time left only before each
    model call.
  - **A measurement of protection against hidden instructions.** Only six of the 53 questions in
    the question set try to hide instructions. That is too few to call DeployDesk protected.

**Step 1: Shadow.** No kind is allowed yet. Support agents answer every question as they do
today. DeployDesk also drafts an answer to each question, and nobody sends it. A billing
specialist compares a sample of the drafts with the answers that support agents sent, one kind of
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

**Step 4: Widen.** For a kind fixed in step 3, DeployDesk drafts answers again, and nobody sends
them. When a sample of those drafts meets the bar, the company allows the kind. The company keeps
measuring allowed kinds. A billing specialist keeps reading a sample, and a developer scores
the question set after every change. If an allowed kind falls below the bar, it stops being
allowed and goes back to step 3.

**An example.** Say that the company agrees on one bar for every kind of question. In a sample of
drafts that a billing specialist reads, there must be no missed handoff and no claim without
support. Here is how a rollout could go for two kinds of question. The results and the fix are
made up.

| Step | Plan and pricing questions | Refund questions |
| --- | --- | --- |
| 1. Shadow | Support agents answer as today. A billing specialist reads a sample of DeployDesk's drafts, and finds no missed handoff and no claim without support. The drafts meet the bar. | Support agents answer as today. The sample shows one missed handoff: DeployDesk drafted an answer to a refund request that needed a billing specialist. The drafts miss the bar. |
| 2. Start with what passed | Plan and pricing questions are now allowed. Support agents get DeployDesk's draft, check it, and send it to the customer. | Refund questions aren't allowed yet. Support agents answer them as today. |
| 3. Fix what missed | Nothing to fix. | A developer and a billing specialist read the missed handoff. They find that the refund policy never says when a refund needs a billing specialist. The company adds that rule to the policy. The question joins the question set, and the developer scores the whole set to check that nothing else broke. |
| 4. Widen | A billing specialist keeps reading a sample. If a missed handoff appears, plan and pricing questions stop being allowed and go to step 3. | DeployDesk drafts refund answers again, and nobody sends them. Once a sample meets the bar, refund questions are allowed too. |
