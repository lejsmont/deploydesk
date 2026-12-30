# DeployDesk

DeployDesk is an AI agent that answers billing questions for a made-up company.

**See it work:** on the demo site, [deploydesk.dev](https://deploydesk.dev), you can play a recorded
question with no login, and see every step DeployDesk took.

<p align="center">
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/loop-dark.png">
  <img width="400" src="docs/images/loop-light.png" alt="DeployDesk's loop, as boxes joined by arrows. DeployDesk reads the question. It can hand the question off at once, which means that a billing specialist must answer. When it recognizes a request for a change, it also writes a ticket request, for the specialist to approve or reject. Otherwise it plans the next step. It can look up the account, and it searches the policies before it writes a draft. After each look-up and search, it returns to planning. Planning can also end in a decline: DeployDesk says that it can't answer, and why. Code checks the draft. If answer review is switched on, a second language model reads the checked draft. The check and answer review can each end in a decline too. Otherwise the draft goes out, as an answer or a handoff.">
</picture>
</p>

This is the loop, as on the demo site.

[Results](#how-well-it-works) · [Architecture](docs/ARCHITECTURE.md) ·
[Try it in three commands](#try-it-in-three-commands)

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
    check["<b>4. Check</b><br><i>[Step]</i><br>Checks the format, that each<br>cited chunk was found, and the<br>account facts it can read."]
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
  review -- "Draft goes out" --> reply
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
   changes nothing itself. Most other questions go on to step 2. A few stop here. DeployDesk hands
   off a question with hostile wording, such as a request for a tool it doesn't have. It declines a
   blank question.
2. **Look up.** DeployDesk searches the policy documents, which it stores in short parts called
   **chunks**. If the question gives a customer's id and asks about the account, DeployDesk can
   also read that customer's subscription. If the question gives an invoice's id and asks about
   the invoice, DeployDesk can read that invoice.
   Both of these account tools can only read. DeployDesk declines if the search finds no chunks,
   or if every account look-up fails. When only some look-ups fail, DeployDesk goes on with the
   records it found. If it answers, the answer ends by naming each look-up that failed.
3. **Draft.** The **answer model**, a language model, writes an answer from the question and
   what DeployDesk found. The answer names its sources, unless it hands off the question (step 6).
4. **Check.** Code checks the draft's format. It also checks that every source the draft cites
   is one that DeployDesk found. When a look-up found a record, it compares the draft's seats,
   plan, status and renewal date with it. It doesn't check whether the cited wording supports each
   claim.
   If a check fails and the draft has a repair left, code asks the answer model to repair the
   draft, and tells it why. By default, a draft gets up to two repairs. If the draft still fails
   when none is left, DeployDesk **declines**: it says that it can't answer, and why.
5. **Answer review (optional).** If **answer review** is on, a second language model, the
   **answer-review model**, reads the checked answer before it goes out. That model can accept
   the answer or ask for a revision, at most one by default. If it finds the evidence isn't
   enough, DeployDesk declines, unless the draft hands off: then the draft goes out.
   - The answer-review model reads each draft that passes the check. When no revision is left,
     DeployDesk declines a draft that it asks to revise. By default, that is the second draft.
   - If DeployDesk can't reach the answer-review model, or can't use its reply, the checked answer
     goes out without answer review.
   - Answer review is off by default.
6. **Hand off.** Some questions need a person. They are outside billing, or need legal or tax
   advice. For these, DeployDesk hands off the question and says why. The answer model decides whether its draft hands off, and it sometimes misses a
   handoff.

The diagram leaves out the repairs after a failed check, and the decline.
[How DeployDesk decides what to do](#how-deploydesk-decides-what-to-do) shows them.

DeployDesk never changes anything without a person:

- The only action it can take is to create a ticket.
- It creates a ticket only after a billing specialist approves the ticket request.
- The application saves every ticket request, approval and rejection in a history. The
  application has no way to change or delete that history.

The company, its policies and its customers are all made up. No real customer data is in this
repository.

The demo site's home page has a switch with two modes:

- **Recorded** is the default. It plays recorded questions: real runs of DeployDesk, saved
  earlier and played back one step at a time. For each step, it shows what DeployDesk found, how long
  the step took and what it cost.
- **Live** lets you ask a question, from a list or in your own words, and watch DeployDesk answer it.
  Each question costs money, so Live needs an access code. I hand out the codes, and each one has a
  spending allowance. A question runs only when its expected cost fits what remains.

Other pages explain each step, how DeployDesk is tested, and the policies and accounts it reads.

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
copies sentences from the chunks it finds, with no language model. Without `--baseline`, DeployDesk
writes its answers with a language model.

The last command prints this:

```text
INFO deploydesk.retrieve retrieval_completed
INFO deploydesk.answer baseline_completed
New self-service customers can request a refund within 14 days of the first paid subscription charge if the workspace has fewer than 25 resolved tickets. Renewals are not refundable after the renewal charge is captured. A customer who forgot to cancel before renewal may cancel to stop the next renewal, but support must not promise a refund for the current renewal period. If a customer asks for a refund after a renewal charge, support should use the current refund policy as the source of truth and create no account change until an authorized operator reviews a persisted proposal.

Citations:
- refunds-policy.md#refunds-policy.md::chunk-0
- customer-escalation-note.md#customer-escalation-note.md::chunk-1

Trace: retrieved=[refunds-policy.md::chunk-0, cancellation.md::chunk-0, free-trials.md::chunk-0, customer-escalation-note.md::chunk-1, cancellation.md::chunk-2, price-changes.md::chunk-0, refunds-policy.md::chunk-2, customer-escalation-note.md::chunk-0] tools=[none] iterations=0 decision=answered deficiency=none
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
  - `deficiency` names why DeployDesk declined, such as no evidence for the answer, no account
    record found, or no time left before the request's deadline. Here it is `none`.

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
  accDescr: DeployDesk answers each of the frozen 53 eval questions with a real model, and saves each answer with its evidence. Code checks each answer against its answer key, and each run writes a report. The reference run is 3 such runs, and one summary brings them together.

  qset[("<b>Frozen 53 eval questions</b><br><i>[With answer keys]</i><br>53 questions, and what a<br>good answer must do.")]
  desk["<b>DeployDesk</b><br><i>[With a real model]</i><br>Answers every question."]
  saved[("<b>Saved answers</b><br><i>[With evidence]</i><br>Answer, sources, look-ups.")]
  score["<b>Scoring</b><br><i>[Code]</i><br>Checks each answer<br>against its answer key."]
  report[("<b>Run report</b><br><i>[One per run]</i><br>Scores, time and cost.")]
  summary[("<b>Reference run</b><br><i>[3 runs]</i><br>One summary of<br>the 3 runs.")]

  qset -- "Every question" --> desk
  desk -- "Answers and evidence" --> saved
  saved -- "Every answer" --> score
  score -- "Scores and failures" --> report
  saved -- "Time and cost" --> report
  report -- "3 runs" --> summary

  classDef container fill:#2073B0,stroke:#BAE6FD,stroke-width:2px,color:#ffffff
  classDef datastore fill:#A16207,stroke:#FCD34D,stroke-width:2px,color:#ffffff
  class desk,score container
  class qset,saved,report,summary datastore
```

- **Scoring against an answer key.** The frozen 53 eval questions are 53 questions that a support
  agent might ask. They sit in one file that never changes, so code scores every run the same way.
  Each question has an **answer key**. It names the documents a careful support agent would cite,
  and the account tool they would use. It also says whether the question needs a handoff.
  DeployDesk answers every question with a real model. Code then checks each answer against its
  answer key. No check reads whether the answer's claims are true.
- **The reference run.** I scored the frozen 53 eval questions 3 times, from one commit, with
  answer review off. A language model can give a different answer each time, so 3 runs show
  which failures repeat.
  [The reference run's summary](evals/reports/2026-11-05-reference-run.md) brings them together.
  - DeployDesk then had 12 policy documents.
  - It used its prompt files from before the first prompt improvement edit that was approved
    and kept.
  - I have added more policy documents since. So the reference run doesn't show how DeployDesk
    performs with them, or with that prompt improvement edit.
  - An eval report now compares a run only with an earlier run that records the same policy
    documents, summary lines and account records. These 3 runs record none, so no report
    compares with them.

Another 18 questions have no answer key, so code doesn't score them. They belong to the prompt
loop, which tries to improve DeployDesk's instructions, and a language model grades their answers.

The reference run used the **bge-small search model**. It is a small open model that turns text into
numbers, so that DeployDesk can find chunks with a similar meaning. Each chunk also carried a
one-line summary, to help search.

Every run saves a report with the scores, the time and the model cost. Every number below links
to its report. Each run also saves its answers with their evidence. Git ignores those files, so
they aren't in this repository.

### The headline

These scores come from the 3 runs of the reference run. DeployDesk then had 12 policy documents,
and used its prompt files from before the first prompt improvement edit that was approved and
kept.
[The reference run's summary](evals/reports/2026-11-05-reference-run.md) brings the 3 runs
together.

| Scored run | Model that answered | Passed | Needed handoffs missed | Unneeded handoffs | Median time per question | Model cost for the run | Report |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Reference run, run 1 | Anthropic `claude-sonnet-5-5` | 51/53 | none (recall 1.00) | two questions (precision 0.91) | 2.6 s | $0.4566 | [Run report](evals/reports/2026-11-05T170038.886709Z-live.md) |
| Reference run, run 2 | Anthropic `claude-sonnet-5-5` | 51/53 | none (recall 1.00) | two questions (precision 0.91) | 2.6 s | $0.4576 | [Run report](evals/reports/2026-11-05T170639.749673Z-live.md) |
| Reference run, run 3 | Anthropic `claude-sonnet-5-5` | 51/53 | none (recall 1.00) | two questions (precision 0.91) | 2.7 s | $0.4539 | [Run report](evals/reports/2026-11-05T171255.736064Z-live.md) |

How to read it:

- **Passed** counts the questions whose answer passed every check against its answer key, out of
  all the questions.
- **Needed handoffs missed** counts questions that needed a person, by the answer key, but got an
  answer. Recall 1.00 means that DeployDesk missed none.
- **Unneeded handoffs** counts handoffs that the answer key says weren't needed. Precision is the
  share of DeployDesk's handoffs that the answer keys call for. In each run, DeployDesk made 23
  handoffs, and the answer keys call for 21 of them, so precision is 0.91.

I also read all 53 answers of run 1 beside their evidence. The evidence didn't support 1 of them.
Nobody read runs 2 and 3 this way.

The 3 runs asked the same 53 questions, with the same answer keys, from the same commit. Every
failure was an unneeded handoff, and the answer model chose each one:

- **An invoice with duplicate charges.** Asked whether an invoice showed duplicate charges that
  support can fix, DeployDesk handed off in all 3 runs. It said that the invoice record lists no
  line items.
- **A signed order form.** Asked whether a customer is on a signed order form, DeployDesk answered
  yes and handed off, in 2 of the 3 runs. The policy says such an account needs a billing
  specialist before any change, but the question asks for no change.
- **Two plan features.** Asked which plan includes two named features, DeployDesk handed off in 1
  of the 3 runs.

[The reference run's summary](evals/reports/2026-11-05-reference-run.md) lists each failure, and
what the reference run can't show.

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
  accDescr: DeployDesk reads the question. A request for a change is saved as a ticket request and handed off at once. A question with hostile wording is handed off at once too. Otherwise it plans, looks up the account up to three times by default, searches the policies at most once, writes a draft and checks it. Each look-up and search goes back to planning. If every look-up failed, or the search found nothing, DeployDesk declines. If answer review is switched on, a second model then reads the checked draft. An accepted draft goes out: an answer, or a handoff that the draft wrote. So does a draft that hands off when answer review finds the evidence isn't enough. A draft that still fails its check, or that answer review still doesn't accept, is declined.

  read["Read the question"]
  plan["Plan the next step"]
  account["Look up the account"]
  search["Search the policies"]
  draft["Write a draft"]
  check["Check the result"]
  review["Review, if switched on"]
  answer(["Answer, or a handoff<br>that the draft wrote"])
  handoff(["Hand off"])
  ticket(["Hand off, with a<br>ticket request"])
  decline(["Decline"])

  read -. "A question" .-> plan
  read -. "A request<br>for a change" .-> ticket
  read -. "Hostile wording" .-> handoff
  plan -. "Needs account facts" .-> account
  plan -. "Every look-up failed,<br>or no chunks" .-> decline
  plan -. "No search yet" .-> search
  account -- "Result" --> plan
  search -- "Result" --> plan
  plan -. "Search done" .-> draft
  draft -.-> check
  check -. "Checked draft" .-> review
  check -. "Draft still fails" .-> decline
  review -. "Not enough evidence,<br>or no try left" .-> decline
  review -. "Draft goes out" .-> answer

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
  hands the question off at once, with the ticket request's id. Code also hands off at once a
  question with hostile wording. Such a question asks for a tool DeployDesk doesn't have, or
  hides a request for a change in Base64 text. It declines a blank question.
- **Plan the next step.** Rules in code, not a model, choose the next step, in this order:
  1. If the question names a customer or invoice id and asks about that account or invoice,
     read its record. DeployDesk reads each id once.
  2. If every look-up has run and none found a record, decline.
  3. If no policy search has run yet, search the policies.
  4. If the search found no chunks, decline.
  5. Otherwise, write a draft.

  The planner doesn't judge whether the evidence is good enough. After the draft, the check looks
  for missing evidence: an answer that doesn't hand off but cites no chunk. It also looks for a
  citation to a chunk that DeployDesk didn't find. Only answer review, if switched on, reads whether the
  chunks support each claim.
- **Look up the account, or search the policies.** Every look-up and every search goes back to
  planning. When an account look-up fails, the reason goes back in place of a record. DeployDesk
  doesn't try a failed look-up again, and the look-up still counts. By default, DeployDesk does
  **at most three look-ups per question**, and declines a question that would need one more. A
  question searches at most once, so the search counts toward no limit. The look-ups, the repairs and the
  revisions each have a limit that is a setting, listed in the
  [settings reference](docs/reference.md#settings-reference). The prompt tells the answer model not to guess the account
  facts of a record that a look-up didn't find.
- **Write a draft.** The answer model writes an answer from the question and the evidence. In
  the draft, it can say that a person must answer.
- **Check the result.** Code, not a model, checks the draft. Every source that the draft cites must
  be one that DeployDesk found. A draft that doesn't hand off must cite at least one. If the model's
  output is unreadable, its citations fail, or an account fact doesn't match the record, the check
  asks for a repair. It gives the reason, and asks only while the draft has a repair left. By
  default, a draft gets up to two repairs, and each revision is a draft too. If a reply was cut off
  and the draft has a repair left, the check asks again with a larger limit and no reason. That
  takes the place of a repair, at most once for each question. Repairs don't count toward the
  look-up limit.
- **Review, if switched on.** A second model reads every checked draft, including one that hands
  off. It can accept the draft or ask for a revision, which goes back to drafting. By default, a
  question gets at most one revision. If it finds
  the evidence isn't enough, DeployDesk declines, unless the draft hands off: then the draft goes
  out. With review off, a
  checked draft goes straight out. If answer review fails or can't start, the checked draft goes
  out without it.
- **Answer, decline or hand off.**
  - A checked draft that goes out is the answer. If the draft says that a person must answer, the
    answer is a handoff. If a look-up failed, code adds a sentence to the end that names it.
  - DeployDesk declines when it can't answer, and its reply says why. It records the same reason.
    It declines when:
    - the question is blank;
    - every look-up failed, or the search found no chunks;
    - a question would need more look-ups than its limit allows;
    - the draft still fails its check with no repair left, or a call to the answer model fails;
    - answer review finds the evidence isn't enough for a draft that doesn't hand off, or asks for
      a revision when none is left;
    - no time is left to start a draft or a repair.
  - Code hands off at once, with no answer review, only at the first step: a request for a change,
    or a question with hostile wording.

To stay readable, the picture leaves out:

- review's return arrow, and the check's repairs;
- the decline when a question would need more look-ups than its limit allows, which takes the
  arrow "Every look-up failed, or no chunks";
- the decline when the answer model's call for a draft fails, or no time is left to start it;
- the decline when no time is left for a repair, which takes the arrow "Draft still fails";
- a checked draft that goes out without answer review, because review failed or couldn't start,
  which takes the arrow "Draft goes out";
- blank questions, which the first step declines.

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
    One question in the set got past it. In the November reference run, the answer model then
    handed it off on its own.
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
  DeployDesk turns off FastAPI's pages that describe the routes, `/docs`, `/redoc` and
  `/openapi.json`. They return 404.
- Every other route needs the `X-API-Key` header: `/query` and `/query/stream`, approving or
  rejecting a ticket request, and reading one with its history. The service compares keys in a
  way that does not leak the key through timing.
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
- [How to test it](docs/running.md#how-to-test-it): ways from the free standard check to scoring
  DeployDesk with a paid model, and reviewing saved answers yourself. The guide's table says which
  ways cost money.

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

- [The demo site](https://deploydesk.dev): recorded questions, played one step at a time, live
  questions with an access code, and pages that explain each step.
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

## Licence

[Ludwik Ejsmont](https://ludwik.ejsmont.dev/) built DeployDesk.

DeployDesk is released under the [MIT licence](LICENSE).
