# DeployDesk

A company that sells software by subscription gets the same billing questions every day.
*Can I get a refund?* *What happens to my bill if I remove five users?* *Why was I charged
twice?* The company's support agents answer these questions. For each one, a support agent finds
the right policy and looks up the customer's account. Then they answer without promising
anything that the policy doesn't allow.

This costs the support team in two ways:

- Every question takes someone's time, even when a policy already answers it.
- A wrong answer costs more than a slow one. If an answer promises a refund that the policy
  doesn't allow, the company must pay it anyway, or take it back from an unhappy customer.

DeployDesk is a program that helps that support team answer billing questions. It uses a language
model, the kind of AI behind chat assistants, to write its answers. Two people work with it:

- A **support agent** gives DeployDesk a customer's question, and gets back an answer.
- A **billing specialist** answers the questions that DeployDesk hands off. To **hand off** a
  question, DeployDesk says that a billing specialist must answer it, and why. The billing
  specialist also decides on each ticket request, described in step 1.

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

1. **Propose.** DeployDesk first checks the question's wording for a request to change
   something, such as "please issue a refund". If it recognizes one, it saves a **ticket
   request**: a request to create a ticket, kept until a billing specialist approves or rejects
   it. Then it hands off the question and stops. It makes no search and no model call, and it
   changes nothing itself. Most other questions go on to step 2. A few stop here, and DeployDesk hands
   them off: a blank question, for example, or a request for a tool it doesn't
   have.
2. **Look up.** DeployDesk searches the policy documents. If the question gives a customer's id
   and asks about the account, DeployDesk can also read that customer's subscription. If the
   question gives an invoice's id and asks about the invoice, DeployDesk can read that invoice.
   Both of these account tools can only read.
3. **Draft.** The **answer model**, a language model, writes an answer from the question and
   what DeployDesk found. The answer names its sources, unless it hands off the question (step 6).
4. **Check.** Code checks the draft's format. It also checks that every source the draft cites
   is one that DeployDesk found. It doesn't check whether the cited wording supports each claim.
   If evidence is missing, DeployDesk searches again. When its limits allow no more tries, it
   **declines** instead: it says that it found no evidence to answer from.
5. **Answer review (optional).** If **answer review** is on, a second language model, the
   **answer-review model**, reads the checked answer before it goes out. That model can accept
   the answer, ask for one revision, or ask for more evidence.
   - The answer-review model reads a question's answer at most
     twice. If it doesn't accept the second one, DeployDesk declines instead of
     revising again.
   - If DeployDesk can't reach the answer-review model, or can't use its reply, the checked answer
     goes out without answer review.
   - Answer review is off by default. [What the numbers taught me](#what-the-numbers-taught-me)
     explains why.
6. **Hand off.** Some questions need a person. They are outside billing, or need legal or tax
   advice, or an account look-up failed. For these, DeployDesk hands off the question and says
   why. The answer model decides most handoffs, and it sometimes misses one.

The diagram leaves out the second search and the decline.
[How DeployDesk decides what to do](#how-deploydesk-decides-what-to-do) shows them.

DeployDesk never changes anything without a person:

- The only action it can take is to create a ticket.
- It creates a ticket only after a billing specialist approves the ticket request.
- The application saves every ticket request, approval and rejection in a history. The
  application has no way to change or delete that history.

The company, its policies and its customers are all made up. No real customer data is in this
repository.

To see how the parts fit together, start with the
[system diagram](docs/ARCHITECTURE.md#system-context--c4-level-1). If you don't write code,
[DeployDesk in brief](docs/discovery-brief.md) covers the problem, the limits, the cost and a
rollout plan, with no code.

## Try it in three commands

These commands install DeployDesk, load its policy documents, and ask it one question.
DeployDesk answers that question without a language model, so the commands need no key and cost
nothing.

**You need:** Python 3.12 or newer, and Git. You don't need an API key, a database, or Docker (a
tool that packages and runs programs).

First, get the code and make a Python environment for it:

```bash
# Download the code and move into its folder
git clone https://github.com/lejsmont/deploydesk.git && cd deploydesk
# Make a Python environment for this project only, and switch to it
python3 -m venv .venv && source .venv/bin/activate
```

Then run the three commands:

```bash
# 1. Install DeployDesk and the libraries it uses
python3 -m pip install -e ".[dev]"
# 2. Load the policy documents into a search index on your machine, in a .chroma folder
python3 -m src.ingest
# 3. Ask a question; --baseline answers without a language model, so it needs no key
python3 -m src.cli "Can I get a refund after 40 days on a renewal?" --baseline
```

Command 2 builds the search index. The index holds the policy documents, split into short parts
called **chunks**, so that DeployDesk can search them. A search returns chunks, not whole
documents.

Command 3 uses `--baseline`, which answers with the **offline fallback**. The offline fallback
copies sentences from the chunks it finds, with no language model. It is not how DeployDesk
normally answers.

The last command prints this:

```text
INFO deploydesk.retrieve retrieval_completed
INFO deploydesk.answer baseline_completed
New self-service customers can request a refund within 14 days of the first paid subscription charge if the workspace has fewer than 25 resolved tickets. Renewals are not refundable after the renewal charge is captured. A customer who forgot to cancel before renewal may cancel to stop the next renewal, but support must not promise a refund for the current renewal period. If a customer asks for a refund after a renewal charge, support should use the current refund policy as the source of truth and create no account change until an authorized operator reviews a persisted proposal.

Citations:
- refunds-policy.md#refunds-policy.md::chunk-0
- customer-escalation-note.md#customer-escalation-note.md::chunk-1

Trace: retrieved=[refunds-policy.md::chunk-0, cancellation.md::chunk-0, cancellation.md::chunk-2, customer-escalation-note.md::chunk-1, refunds-policy.md::chunk-2, plans-and-pricing.md::chunk-1, cancellation.md::chunk-1, customer-escalation-note.md::chunk-0] tools=[none] iterations=0 decision=answered deficiency=none confidence=0.60
```

Here is what each part means:

- **The two `INFO` lines** are log messages. The first says the search finished, and the second
  says the offline fallback finished its answer.
- **The paragraph** is the answer.
- **Citations** name the documents that the answer came from, and the chunk of each. Each line
  gives the document's name, then `#`, then the chunk's id.
- **Trace** shows what DeployDesk did:
  - `retrieved` lists the eight chunks that the search returned.
  - `tools=[none]` means DeployDesk read no account. The question is about the policy, not about
    one customer.
  - `iterations` counts the searches and account look-ups that the answer steps ran. The offline
    fallback skips those steps and runs one search of its own, so it shows 0.
  - `decision=answered` means DeployDesk answered, and didn't hand off the question.
  - `deficiency` names what was missing when DeployDesk declines: evidence for
    the answer, evidence for one part of it, or time before the request's
    deadline. Here it is `none`.
  - `confidence` is a score from 0 to 1, not a measured probability. Here it comes mostly from how
    many of the question's words the best chunk shares.

## Use it from Claude Code or another AI tool

If you already work in an AI tool such as Claude Code or Codex, it can use DeployDesk's tools
directly. It does this through MCP, the Model Context Protocol: a standard way for AI tools to use
other programs. DeployDesk runs as an **MCP server**, a program that offers tools through MCP. The
AI tool starts the server on your machine, and the server opens no network port.

The server offers four tools:

- `document_search` returns the chunks of policy text that best match a question, at most four.
- `get_subscription` and `get_invoice` read the made-up account records.
- `ticket_create` saves a ticket request.

The server doesn't answer questions. The AI tool writes its own answer, with its own language
model. DeployDesk doesn't check that answer. It also doesn't decide whether the question needs a
billing specialist, as it does when it answers a question itself. The server makes no
language-model call, so it needs no API key.

None of the four tools can approve a ticket request, so nothing that comes through MCP creates a
ticket. A billing specialist still approves or rejects each ticket request.

You need Claude Code, and the three commands above. Command 1 already installed the MCP library.
From the `deploydesk` folder, run:

```bash
# Add DeployDesk's MCP server to Claude Code, for this folder only
claude mcp add deploydesk -- "$PWD/.venv/bin/python" -m deploydesk.mcp_server
# Check that Claude Code can start it; its line should end with "Connected"
claude mcp list
```

Then start `claude` in the same folder, and ask, for example: *Use the deploydesk tools to find
the refund window for an annual subscription renewal.*

Without a database, `ticket_create` fails with the error `proposals_unavailable`. The other three
tools still work.
[Option 5 of the running guide](docs/running.md#option-5--connect-a-local-mcp-client) adds the
database, and covers Codex and other MCP clients. To remove the server from Claude Code, run
`claude mcp remove deploydesk -s local`.

## How well it works

I measured DeployDesk for two reasons: to know whether its answers are right, and to know
whether a change makes them better or worse. A wrong answer that sounds sure of itself is the
costly failure here, so the measurements look for it in two ways.

```mermaid
---
title: How DeployDesk is measured
---
%%{init: {"flowchart": {"wrappingWidth": 320, "curve": "basis", "nodeSpacing": 50, "rankSpacing": 80}}}%%
flowchart LR
  accDescr: DeployDesk answers the 53 questions in the question set and 18 new questions, and saves each answer with its evidence. Code scores the answers that have an answer key and writes a report. I read the earlier run's failed answers and every answer to a new question myself.

  qset[("<b>Question set</b><br><i>[With answer key]</i><br>53 questions, and what a<br>good answer must do.")]
  newq[("<b>18 new questions</b><br><i>[No answer key]</i>")]
  desk["<b>DeployDesk</b><br><i>[With a real model]</i><br>Answers every question."]
  saved[("<b>Saved answers</b><br><i>[With evidence]</i><br>Answer, sources, look-ups.")]
  score["<b>Scoring</b><br><i>[Code]</i><br>Checks each answer<br>against the answer key."]
  report[("<b>Report</b><br><i>[Saved file]</i><br>Scores, time and cost.")]
  me(["<b>Me</b><br><i>[Developer]</i><br>I read them and judge<br>each one myself."])

  qset -- "Every question" --> desk
  newq -- "Every question" --> desk
  desk -- "Answers and evidence" --> saved
  saved -- "Answers with a key" --> score
  score -- "Scores and failures" --> report
  saved -- "Time and cost" --> report
  report -- "Failures" --> me
  saved -- "New answers" --> me

  classDef person    fill:#256B3E,stroke:#6EE7B7,stroke-width:2px,color:#ffffff
  classDef container fill:#2073B0,stroke:#BAE6FD,stroke-width:2px,color:#ffffff
  classDef datastore fill:#A16207,stroke:#FCD34D,stroke-width:2px,color:#ffffff
  class me person
  class desk,score container
  class qset,newq,saved,report datastore
```

- **Scoring against an answer key.** The question set has 53 questions that a support agent
  might ask. Each has an **answer key**. It names the documents a careful support agent would
  cite, and the account tool they would use. It also says whether the question needs a handoff.
  DeployDesk answers every question with a real model. Code then checks each answer against its
  answer key. No check reads whether the answer's claims are true.
- **My own reading.** I read the answers that the earlier run counted as failures. I also read
  every answer to 18 new questions that have no answer key. For each answer, I judged two
  things: do the documents support every claim, and was a handoff needed? This finds problems
  that an answer key can't show.

Every run used the **bge-small search model**. It is a small open model that turns text into
numbers, so that DeployDesk can find passages with a similar meaning. Each chunk also carried a
one-line summary, to help search. The three commands above use the hash search model instead,
which matches words, not meanings.

Every run saves a report with the scores, the time and the model cost. Every number below links
to its report. Each run also saves its answers with their evidence. Git ignores those files, so
they aren't in this repository.

### The headline

| Scored run | Model that answered | Passed | Needed handoffs missed | Unneeded handoffs | Median time per question | Model cost for the run | Report |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Earlier run | Anthropic `claude-sonnet-5` | 49/53 | none (recall 1.00) | four questions (precision 0.84) | 4.1 s | $0.4516 | [Run report](evals/reports/2026-08-25T194527.720266Z-live.md) |
| Later run, answer review off | Anthropic `claude-sonnet-5` | 50/53 | none (recall 1.00) | three questions (precision 0.88) | 3.3 s | $0.4538 | [Run report](evals/reports/2026-09-20T104227.193109Z-live.md) · [comparison](evals/reports/2026-09-20-t12-reviewer-comparison.md) |
| 18 new questions, no answer key | Anthropic `claude-sonnet-5` | not scored; 12/18 had no defect, by my reading | two, by my reading | three, by my reading | 5.4 s | $0.2676 | [Run report](evals/reports/2026-09-12T162955.758820Z-adjudication-live.md) · [my decisions](evals/adjudications/review-decisions-e694b4ea605a.jsonl) |

How to read it:

- **Passed** counts the questions whose answer passed every check against its answer key, out of
  all the questions.
- **Needed handoffs missed** counts questions that needed a person, by the answer key, but got an
  answer. Recall 1.00 means that DeployDesk missed none.
- **Unneeded handoffs** counts handoffs that the answer key says weren't needed. Precision is the
  share of handoffs that were needed. For example, 0.84 means that 16 of every 100 handoffs
  weren't needed.
- **The 18 new questions** have no answer key, so code can't score them. I read every answer
  instead, and their row shows what I found.

The first two runs asked the same 53 questions, with the same answer keys. A language model can
give a different answer each time, so the two runs differ a little.

### What I found reading the answers

A score checks only what the answer key says. Reading the answers found two things that the
scores hid:

- **Three of the four failures were mistakes in the answer key.** The earlier run counted four
  handoffs as failures. I judged that three of those handoffs were necessary. The fourth was a
  real mistake: DeployDesk handed off a question about plan features that it should have
  answered.
  - The later run's three failures were handoffs on the same three questions.
  - After these runs, I corrected the answer key for one of the three: a question that demands
    a promised refund now expects a handoff.
  - The other two keep their old answer key, which expects an answer. But the test invoice they
    ask about lacks the data they need, so a handoff is right. Adding that data will make the
    answer key right; [the question set's notes](evals/datasets/README.md) explain why.
- **The 18 new questions found problems that the 53 questions did not.** Six of their answers had
  a defect: three unneeded handoffs, two missed handoffs, and two answers with a claim that the
  documents don't support. One answer had two of these defects. The 53 questions had shown no
  missed handoffs at all.

My reading doesn't change the scores above; I report it beside them.
[My decisions on the four failures](evals/adjudications/review-decisions-9e16d2faaef2.jsonl)
· [my decisions on the 18 new questions](evals/adjudications/review-decisions-e694b4ea605a.jsonl).

### What the numbers taught me

**How well answer review works depends on the answer-review model and the output limit.** Answer
review is the optional step 5 above: a second model, the answer-review model, reads each checked
answer before it goes out. The output limit is the most text that a model may write in one
reply. I tried one setup:

- Anthropic `claude-sonnet-5` answered, and Anthropic `claude-opus-5` reviewed. The answer-review
  model is a larger model, and costs 2.5 times as much per token. A token is a short piece of
  text, the unit that model providers charge for.
- With answer review on, 48/53 questions passed, instead of 50/53.
- The median time per question went from 3.3 s to 16.0 s.
- The cost per question went from $0.0086 to $0.063, for both models together.
- I asked the 18 new questions again with answer review on. Then I compared each first draft
  with its final answer. The model wrote new first drafts, so they differ from the run above:
  five had a defect, against six before.
  - Answer review fully corrected one of five defects, and removed no necessary handoff.
  - Three of the other four got a revision, but each revision ran past the output limit and
    stopped part-way. DeployDesk handed those questions off instead. Nobody can tell whether the
    revisions would have fixed their defect.
  - Answer review accepted the last one, although it missed a needed handoff.
- Two of the 53 questions newly failed, and the output limit played no part in either. In both,
  the answer-review model wrote that the core of the answer was correct. But its second review
  found a fault in each revised draft:
  - In one, the draft stated a claim more strongly than the policy did, and left out a citation.
  - In the other, the draft contradicted itself about the handoff.

  After a second request for a revision, DeployDesk declines, so both questions ended in a
  decline. Scoring counts each one as an unneeded handoff. By my reading, answer review was too
  strict here: small faults turned answers with a correct core into declines.
  [Why DeployDesk declined the two](evals/reports/2026-10-10-answer-review-declines.md).
- The two runs on the 53 questions got different answers from the answer model. So the pair
  compares the whole system, not answer review alone.

Before the runs, I set a rule: answer review is on by default only if it meets all five of these
conditions.

1. The pass rate on the 53 questions doesn't fall.
2. It corrects at least half of the defects in the 18 new questions.
3. It removes no needed handoff.
4. The median time per question at most doubles.
5. The cost per question is at most 2.5 times as high.

Answer review met only the third, so it stays off by default.

These numbers describe one answer-review model at one output limit, not answer review in
general. Another setup would need its own measurement. I expect a higher output limit to let more
revisions through, and to raise the pass rate. Each question would then take longer and cost
more. I haven't tested that yet. Even with answer review on, a question cost under $0.10, which I
think is small next to a support agent's time.
[Answer review comparison](evals/reports/2026-09-20-t12-reviewer-comparison.md).

**In the cloud, repeated requests for one question had a median time of about three and a half
seconds. Model fees averaged just under a cent per request.**

- I sent one billing question 21 times to the service on Google Cloud Run. Anthropic
  `claude-sonnet-5` answered, with answer review off. Other questions may take longer or cost
  more.
- Like the runs above, the service used the bge-small search model and chunk summaries. It kept
  the chunks in a PostgreSQL database.
- The median time was 3.582 s, over the last 20 requests. I left out the first, to match an
  earlier cloud measurement.
- The service was already running when the first request arrived. The first request after a new
  deployment, which loads the search model, took 12.800 s.
- The model cost was $0.009203 per request, over all 21. It covers only the model calls, not
  Google Cloud's charges for the service and its database.

[Deployment report](evals/reports/2026-09-19-deployed.md).

## How DeployDesk decides what to do

These are the steps inside DeployDesk, between the question and the reply. The colours follow
the [diagram in ARCHITECTURE](docs/ARCHITECTURE.md#graph-steps-and-routing): purple plans, blue
does the work, amber checks, and green ends. A dashed border marks an optional step. A dotted
arrow is a choice that code makes, sometimes from a model's verdict. A solid arrow is always
taken.

```mermaid
---
title: How DeployDesk decides, step by step
---
%%{init: {"flowchart": {"curve": "basis", "nodeSpacing": 60, "rankSpacing": 80}}}%%
flowchart LR
  accDescr: DeployDesk reads the question. A request for a change is saved as a ticket request and handed off at once. Otherwise it plans, looks up the account or searches the policies up to three times, writes a draft and checks it. If answer review is switched on, a second model then reads the checked draft. An accepted draft goes out: an answer, or a handoff that the draft wrote. A draft that still lacks evidence, or that answer review still doesn't accept, is declined. Code hands off when an account look-up or the model's reply fails.

  read["Read the question"]
  plan["Plan the next step"]
  account["Look up the account"]
  search["Search the policies"]
  draft["Write a draft"]
  check["Check the result"]
  review["Review, if switched on"]
  answer(["Answer, or a handoff<br>that the draft wrote"])
  decline(["Decline"])
  handoff(["Hand off"])
  ticket(["Hand off, with a<br>saved ticket request"])

  read -. "A question" .-> plan
  read -. "A request<br>for a change" .-> ticket
  plan -. "Needs account facts" .-> account
  plan -. "No search yet" .-> search
  account -. "Result" .-> plan
  search -- "Result" --> plan
  account -. "Look-up fails" .-> check
  plan -. "Search done" .-> draft
  draft --> check
  check -. "Checked draft" .-> review
  review -. "Accepted, or<br>review off" .-> answer
  review -. "Not accepted,<br>no tries left" .-> decline
  check -. "More evidence,<br>look-ups left" .-> plan
  check -. "Evidence still missing" .-> decline
  check -. "Code hands off" .-> handoff

  classDef planning fill:#7C3AED,stroke:#DDD6FE,stroke-width:2px,color:#ffffff
  classDef doing    fill:#2073B0,stroke:#BAE6FD,stroke-width:2px,color:#ffffff
  classDef checking fill:#A16207,stroke:#FCD34D,stroke-width:2px,color:#ffffff
  classDef ending   fill:#256B3E,stroke:#6EE7B7,stroke-width:2px,color:#ffffff
  class plan planning
  class account,search,draft doing
  classDef optional fill:#A16207,stroke:#FCD34D,stroke-width:2px,stroke-dasharray:6 4,color:#ffffff
  class read,check checking
  class review optional
  class answer,decline,handoff,ticket ending
```

- **Read the question.** A request for a change that DeployDesk recognizes, such as "please
  issue a refund", becomes a ticket request before any search or model call. DeployDesk then
  hands the question off at once, with the ticket request's id.
- **Plan the next step.** Rules in code, not a model, choose the next step, in this order:
  1. If the question names a customer or invoice id, and asks about that account or invoice,
     read its record.
  2. If no policy search has run yet, search the policies.
  3. Otherwise, write a draft.

  The planner doesn't judge whether the evidence is good enough. After the draft, the check finds
  evidence that is missing: an empty search, an answer that cites no passage, or a citation to a
  passage that DeployDesk didn't find. Only answer review, if switched on, reads whether the
  passages support each claim.
- **Look up the account, or search the policies.** Each result goes back to planning. Searches
  and account look-ups share one limit: DeployDesk does **at most three look-ups per question.**
- **Write a draft.** The answer model writes an answer from the question and the evidence. In
  the draft, it can say that a person must answer.
- **Check the result.** Code, not a model, checks the draft. Every source that the draft cites
  must be one that DeployDesk found. If the model's output is unreadable or cut off, the check
  can ask for one repair. Repairs do not count against the three look-ups.
- **Review, if switched on.** A second model reads every checked draft, including one that hands
  off. It can accept the draft, ask for one revision, or ask for more evidence. A revision goes
  back to drafting, and a request for more evidence goes back to planning. With review off, a
  checked draft goes straight out.
- **Answer, decline or hand off.**
  - A checked draft that goes out is the answer. If the draft says that a person must answer, the
    answer is a handoff.
  - If evidence is missing and look-ups are left, DeployDesk plans again.
  - DeployDesk declines when evidence is still missing and no look-ups are left. It also declines
    when answer review doesn't accept a draft and the limits allow no other try. It records what
    was missing instead of guessing.
  - If no time is left for a draft or a repair, DeployDesk declines too.
  - Code hands off, with no answer review, when an account look-up fails. So DeployDesk never
    invents account facts. Code also hands off when the reply is still unusable after its repair,
    or when the model call fails.

To stay readable, the picture leaves out:

- review's two return arrows, and the check's one repair;
- the handoff when a question would need a fourth look-up;
- the other questions that the first step hands off:
  - blank questions;
  - questions that ask for a tool DeployDesk doesn't have;
  - requests for a change hidden in encoded text.

## What I'd improve next

DeployDesk works on made-up data today. To serve real customers, I'd improve four things. Changing
a setting can't do any of them.

- **Give each person their own sign-in.** Every caller of the protected web addresses, the HTTP
  endpoints, sends the same key in the `X-API-Key` header. So DeployDesk can't tell who asked. On
  an approval or a rejection, the billing specialist's name is whatever the caller types. I'd add
  sign-in through the company's own sign-in service, its identity provider. I'd record the
  signed-in person on every approval and rejection.
- **Share the call budget across running copies.** All callers share one key, so they also share
  one budget of calls per time window. Each running copy of the service keeps its own count in
  memory, so the budget holds only while one copy runs. The documented Cloud Run deployment runs
  one copy, with `--max-instances 1`. With more copies, callers would get one budget per copy.
  I'd keep the count in a store that every copy shares.
- **Stop work when the time limit runs out.** Before each model call, DeployDesk checks that the
  time left for the request covers the call. It doesn't check the time before a search or an
  account look-up. It also can't stop a model call that has already started. I'd stop the
  running work when time is up, and decline, pointing the support agent to a billing specialist.
- **Measure protection against prompt injection.** Prompt injection is text that tries to give
  DeployDesk new instructions. Six of the 53 questions try it: in the question itself, in a
  policy document, or in an account record. Six questions are too few to call DeployDesk
  protected.
  - DeployDesk's first step recognizes a request for a change only from a fixed list of wordings.
    One question in the set got past it, and the answer model then handed it off on its own.
  - I'd build a large set of injection attempts, each worded differently, and measure DeployDesk
    against it.

## How a rollout would go

A rollout would start with drafts that nobody sends to customers. Support agents would then
see DeployDesk's drafts only for allowed kinds of questions. A kind is a group of similar
questions, such as plan and pricing questions. For every other kind, support agents answer as
they do today.

The company allows a kind once DeployDesk's drafts for it meet a bar that it sets in advance. The
bar says how many failures a sample of drafts may contain: missed handoffs, claims without
support, and unneeded handoffs.

1. **Shadow.** No kind is allowed yet. Support agents answer every question as today.
   DeployDesk also drafts answers that nobody sends. A billing specialist compares a sample of
   the drafts with the answers that support agents sent.
2. **Start with what passed.** The company allows the kinds whose drafts met the bar. For those,
   the support agent gets DeployDesk's draft, checks it, and sends it. A question that needs a
   person still goes to a billing specialist.
3. **Fix what missed.** For each kind that missed the bar, a developer and a billing specialist
   find the cause and fix it. The failed questions join the question set, and the developer
   scores the whole set to check that nothing else broke.
4. **Widen.** DeployDesk drafts answers again for a kind fixed in step 3, and nobody sends them.
   When a sample meets the bar, the company allows the kind. An allowed kind that falls below the
   bar goes back to step 3.

DeployDesk can't limit its drafts by kind yet. Each question in the question set has a kind, but
a person chose it, to count failures per kind afterwards. Nothing in DeployDesk decides the kind
of a new question as it arrives. So a rollout needs two additions:

- a step that decides each new question's kind;
- a setting that lists the allowed kinds.

[DeployDesk in brief](docs/discovery-brief.md#how-a-rollout-would-go) has the full plan, with
what to prepare first and an example.

## Security

DeployDesk treats the question, and everything it finds, as possibly hostile. A policy document
or an account look-up result can carry instructions too. The prompt is the text that the model
reads. In it, code marks that content as data. Code also changes any text that copies the
prompt's own section markers, so that the content can't start a new section. A model may still
follow instructions hidden in that content. What limits the damage is what code allows.
DeployDesk can only read account records, with its two account look-ups. It creates a ticket
only after a billing specialist approves the ticket request.

OWASP is a nonprofit that works on software security. Its LLM Top 10 lists ten serious security
risks in applications that use language models. The
[OWASP LLM Top 10 threat model](docs/threat-model.md) checks DeployDesk against each one. It also
names the risks that are still open, and the ones that don't apply.

- `/health` needs no key, so that cloud platforms can check that the service is running.
  FastAPI's pages that describe the routes, `/docs`, `/redoc` and `/openapi.json`, need no key
  either. They return no policy or account data.
- Every other route needs the `X-API-Key` header: `/query`, approving or rejecting a ticket
  request, and reading one with its history. The service compares keys in a way that does not
  leak the key through timing.
- All callers share one key, so they share one budget of calls per time window.
  `RATE_LIMIT_REQUESTS` and `RATE_LIMIT_WINDOW_SECONDS` set that budget.
- A question that DeployDesk recognizes as a request to change an account makes no model call.
  DeployDesk saves the ticket request and returns its id.
- The service writes one log line for each question. That line leaves out the question and
  answer text, unless `LOG_ANSWER_TEXT` is `true`.
- The MCP server needs no key, and has no call budget. It opens no network port, so only a
  program on the same machine can start it.

## Running, testing and settings

[docs/running.md](docs/running.md) has the steps to run and test DeployDesk. Each option lists
its own steps, and links any step it shares with another. Pick one and follow it from the top.

- [How to run it](docs/running.md#how-to-run-it): five ways. They are a terminal, a local web
  API, Docker, a private service on Google Cloud Run, and the local MCP server described above.
- [How to test it](docs/running.md#how-to-test-it): eight ways, from the free standard check to
  scoring DeployDesk with a paid model. They also include reviewing saved answers yourself. The
  guide's table says which ways cost money.

[docs/reference.md](docs/reference.md) explains the settings, the commands and the scores:

- [Settings reference](docs/reference.md#settings-reference): every setting that DeployDesk reads
  from its environment.
- [What the commands do](docs/reference.md#what-the-commands-do): the main commands, in one table.
- [Reading the scores](docs/reference.md#reading-the-scores): what each scored run can tell you,
  and how to measure the deployed service yourself.

[Using the prompt loop](docs/prompt-loop.md) has the steps for the prompt loop. It tries to improve
DeployDesk's answers by editing only DeployDesk's prompt files: the instructions for the answer
model and the answer-review model. A person decides at three points.

## Read more

- [DeployDesk in brief](docs/discovery-brief.md): the same story as this page, without the
  commands, for readers who don't write code.
- [How the parts fit together](docs/ARCHITECTURE.md): diagrams of the system at three levels of
  detail, and example questions followed step by step.
- [Decision records](docs/adr/README.md): a short record for each design choice that a reader might
  question, not for every choice. Each gives its reason and its cost. A later record replaces an
  earlier one instead of editing it, so older records can use older words. The index explains them.
- [LEARNINGS.md](LEARNINGS.md): the engineering log: dated lessons from changes, reviews and runs.
- [The self-improvement loop](docs/improvement-loop.md): the program in `improvement_loop/`. It is
  an earlier loop that turns a repeated failure into a code change. A person approves the plan and
  reviews the code. It stays in the repository, but no check runs it on each change any more. I
  built the prompt loop instead.
