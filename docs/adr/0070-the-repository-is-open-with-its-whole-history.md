# ADR-0070: The repository is open with its whole history, and the demo site links to it

- **Status:** Accepted
- **Date:** 2026-12-22
- **Supersedes:** In part, ADR-0066. The site's pages can now link to the code and to the reports
  behind their figures. This record also answers the two events at which ADR-0066 says to revisit it.
  The rest still holds.
- **Builds on:** ADR-0069, which lets visitors ask the site questions and limits what that costs.

## Context

DeployDesk answers billing questions for the support desk of a made-up software company. Its **demo
site**, `https://deploydesk.dev`, replays saved runs and explains each step that answers a question.
Since 2026-12-12 anyone can open the site
([ADR-0066](0066-the-demo-site-is-open-on-its-own-domain.md)).

The code stayed in a private repository on GitHub. So did the **reports**: the dated files in
`evals/reports/`, each recording one measurement. On 2026-12-22 the site gained **live mode**, where
a visitor asks a question and watches DeployDesk answer it. It needs an **access code**: a random
string that the **operator**, the person who runs DeployDesk, hands out. A small service, the
**gateway**, checks the code and limits the spending
([ADR-0069](0069-a-gateway-checks-each-live-access-code-and-reserves-the-runs-cost.md)).

Four things made opening the repository a decision of its own:

- **A visitor couldn't check a figure.** The site named the report behind it, and nobody but the
  operator could open that report.
- **Live mode raises a harder question.** Each visitor's question costs money. An engineer will ask
  how the site stops a burst of requests, and the answer is in the code.
- **It can't be taken back.** Anyone may keep a copy.
- **The history opens too.** It holds every commit, with its author's name and email address.

## Decision

Anyone can read DeployDesk's repository, `https://github.com/lejsmont/deploydesk`, with its whole
history. The demo site links to it, and to the reports behind five pictures on its testing page.

**Why then.** The operator opened it on 2026-12-22, together with live mode. The site is about the
code, and it now runs that code for visitors. So they can read how it answers them, and what limits
the cost.

**The review came first.** Two models, each on its own, reviewed what was new since the tag
`m8-ring6`. The site's pages had had their own review. After a check of each finding, none was
serious enough to stop the opening. The 59 that the record marks "should-fix" are fixed. A scan of
every commit found no secret.

**The licence** is MIT: anyone may use, change and share the code. Each copy must keep the copyright
notice and the licence's text. The two fonts in `site/fonts/` keep their own licences.

**The history stays as it is.** Dated records cite commits by their hashes, as evidence, and a
rewrite would change those hashes. The commits before 2026-12-13, and one from that day, carry the
operator's personal email address. The operator agreed to publish it. The others use an address that
GitHub provides.

**The links.** Every page's footer links to the repository, and so does "How DeployDesk is built".
Each of the five pictures names its report. The name opens that report at one commit, by its full
hash, so a later edit can't change what a visitor sees there.

**ADR-0066's two events:**

- *The repository becomes public.* The pages now link to it.
- *Live mode is built.* Visitors' own questions go through the gateway, with an access code. The
  operator looks at an unfinished live page on their own computer, with `make live-serve`. The home
  page offers live mode only at the addresses in `site/data/live.json`. Adding one takes a reviewed
  change to the code.

**Safeguards:**

- Reading the code lets nobody use live mode. The access codes and the services' keys are kept
  outside the repository.
- Knowing the limits doesn't lift them. On 2026-12-19 the operator sent 10 questions at once, with
  room for 2 under the month's limit. Two ran, and the gateway refused the other 8.
- The repository's checks on GitHub use no secret. An outside contributor's change runs them only
  after the operator approves.

**Edge cases:**

- A link on the site to a file on GitHub fails `make check` if the file doesn't exist at its commit:
  `tests/test_demo_repository_links.py::test_blob_link_check_names_a_planted_link_that_leads_nowhere`.
- So does a page whose footer has no link to the repository:
  `tests/test_demo_repository_links.py::test_every_page_has_the_repository_link_in_its_footer`.

**What it records.** The review's record, `dev/reviews/2026-12-22-repository.md`, gives each finding,
and its fix or the reason it stays. The 10 questions sent at once are in
`dev/reviews/2026-12-19-live-runs.md`.

## Before and after

```mermaid
---
title: Before - how a visitor checks a figure on the site
---
%%{init: {"flowchart": {"wrappingWidth": 320}}}%%
flowchart LR
  accDescr: A visitor reads a figure on the testing page. The page names the report behind it, with no link. The repository is private, so it shows the report, the code and the questions only to the operator.
  visitor(["A visitor"])
  page["The testing page<br>names the report"]
  repository["The repository<br>is private"]
  measured["The report, and the<br>code and questions<br>it measured"]
  visitor -- "Reads a figure" --> page
  page -- "No link" --> repository
  repository -- "Shows it only<br>to the operator" --> measured
  classDef person    fill:#256B3E,stroke:#6EE7B7,stroke-width:2px,color:#ffffff
  classDef focus     fill:#124E8C,stroke:#7DD3FC,stroke-width:2px,color:#ffffff
  class visitor person
  class page,repository,measured focus
```

```mermaid
---
title: After - how a visitor checks a figure on the site
---
%%{init: {"flowchart": {"wrappingWidth": 320}}}%%
flowchart LR
  accDescr: A visitor reads a figure on the testing page. The report's name is a link to the report in the repository. The repository is public, so it shows anyone the report, and the code and questions that it measured.
  visitor(["A visitor"])
  page["The testing page<br>links to the report"]
  repository["The repository<br>is public"]
  measured["The report, and the<br>code and questions<br>it measured"]
  visitor -- "Reads a figure" --> page
  page -- "Opens the report<br>at one commit" --> repository
  repository -- "Shows it<br>to anyone" --> measured
  classDef person    fill:#256B3E,stroke:#6EE7B7,stroke-width:2px,color:#ffffff
  classDef focus     fill:#124E8C,stroke:#7DD3FC,stroke-width:2px,color:#ffffff
  class visitor person
  class page,repository,measured focus
```

A visitor can now follow a figure to its report, and from there to the code and questions that it
measured.

## Worked example

### A visitor checks "Each run passed 51 of 53 questions"

This is the flow the decision exists for: the visitor gets from a figure to its evidence with no
login, and without asking anyone.

In each of those runs, DeployDesk answered the same 53 questions. Its **answer model**, the language
model that drafts each answer, was Claude Sonnet 5.5. Each question has an **answer key**, which says
what a good answer must do. An answer passes when five checks, made by code, find that it did that.
The report also gives a **fingerprint** of the file of questions, a SHA-256. Any change to the file
would change it.

```mermaid
sequenceDiagram
  accDescr: A visitor opens the testing page and reads that each run passed 51 of 53 questions. They open the report that the picture names. GitHub shows it at commit 6133b34, with no login. The report gives 51/53 for each of 3 runs, the commit cd0d215 and the fingerprint of the question file. The visitor opens the repository at cd0d215 and downloads the question file. Their own computer works out the same fingerprint.
  actor Visitor as A visitor
  participant Page as The testing page
  participant GitHub
  participant Computer as The visitor's computer
  Visitor->>Page: Reads "Each run passed 51 of 53 questions"
  Visitor->>GitHub: Opens the report's link
  GitHub-->>Visitor: The report at commit 6133b34, with no login
  Visitor->>GitHub: Opens the repository at commit cd0d215
  GitHub-->>Visitor: The code and questions at that commit
  Visitor->>Computer: Downloads the question file, and runs shasum
  Computer-->>Visitor: The fingerprint that the report gives
```

1. A visitor opens `https://deploydesk.dev/testing/`, and reads "Each run passed 51 of 53 questions".
   The line above it says "Measured on 2026-11-05 · answer model Claude Sonnet 5.5 · report
   2026-11-05-reference-run".
2. The visitor opens the report's name, which is a link. GitHub shows
   `evals/reports/2026-11-05-reference-run.md` at commit `6133b34`, with no login.
3. The report's results table gives 51/53 for each of its 3 runs, and links to each run's own report.
4. Its table "What ran" names the commit that the runs used, `cd0d215`. It also gives the
   fingerprint of the file of questions, `golden_53.jsonl`. It starts with `faf87153`.
5. The visitor opens `https://github.com/lejsmont/deploydesk/tree/cd0d215`. It shows the code and the
   questions as they were on 2026-11-05. The visitor downloads `evals/datasets/golden_53.jsonl`.
6. On the visitor's computer, `shasum -a 256 golden_53.jsonl` prints the same fingerprint. So these
   are the 53 questions that DeployDesk was asked.

Test: `tests/test_demo_repository_links.py::test_each_picture_tag_links_to_the_report_it_names` checks
the link of step 2, and `test_each_repository_blob_link_names_a_file_at_its_commit` checks that the
report exists at that commit. Both read the copy of the repository they run in, and never open
GitHub.

## Alternatives considered

- **Keep the repository private.** That needs no review of the code or the history. But a visitor
  would have to believe every figure, and every claim about how live mode limits its spending.
- **Open a new repository that holds only today's files.** The old commits and the email address
  would stay private. But every commit that a record cites would be missing, so step 5 above would
  lead nowhere.
- **Rewrite the history to take the email address out.** The address is in the earliest commits, so
  every hash would change. Each record that cites a commit would then point at nothing.
- **Open it with no licence.** Anyone could read the code, but nobody would have permission to reuse it.
- **Choose a licence with more conditions,** such as the GPL, which asks that changed copies stay open
  too. DeployDesk is there for people to read and learn from, so a short licence with few conditions
  fits it.
- **Link each figure to the newest version of its report.** The link would never look old. But a later
  edit could change or move the report, and the figure would no longer match it.

## Consequences

- A visitor can check a figure on the testing page, and read how live mode spends, with no login and
  no help.
- A mistake is public as soon as the operator pushes it, and stays in the history. After pushing a
  secret by mistake, the operator must replace it, because deleting the file isn't enough.
- The report links name an older commit than the page's own. Writing a commit's hash into a file
  changes that hash, so a page can't link to its own commit.
- The figures measured on 2026-09-20 have no link. The testing page names their report, and "Review,
  if switched on" gives only their date. A visitor has to look for the report in `evals/reports/`.
- The tests of the links need the whole history. A copy made with `git clone --depth 1` fails them.
- Revisit this if the history ever has to be rewritten, for example to take out personal data. Readers
  would then need a list that pairs each old hash with its new one.
