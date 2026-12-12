# ADR-0066: The demo site is open to anyone, on its own domain

- **Status:** Accepted
- **Date:** 2026-12-12
- **Supersedes:** In part, ADR-0052. This record changes who can see the pages, their address, and
  whether search engines may index them. It also changes when the domain is bought, and which files an
  upload sends. The rest still holds: plain static files, from a Cloudflare Worker, with no build step.

## Context

DeployDesk answers billing questions for the support desk of a made-up company. Its demo site
replays real, saved runs of made-up billing questions, and explains each step that answers them. The
site is plain files, sent by a **Worker**: a named program on Cloudflare's network, which runs no code
of ours
([ADR-0052](0052-demo-site-static-pages-on-cloudflare-workers.md)).

Until 2026-12-12 the site stood behind **Cloudflare Access**, Cloudflare's login for a site. It let
in only the email addresses that the person who runs DeployDesk had listed. Each visitor typed their
address, then a code sent to it.

The site is there so that anyone can understand how DeployDesk works, without reading its code. A login
works against that: the person must list each reader before they can look. Four things made opening the
site a decision of its own:

- **It can't be taken back.** The login can return, but anyone may have kept a copy.
- **Most visitors can't check a page against the code,** because DeployDesk's repository is private. So
  a wrong claim could stay until the person found it.
- **The Worker had a second address,** on Cloudflare's `workers.dev`. With the login off, it would
  serve a second copy of the site.
- **An upload used to be harmless.** It changed what a few listed readers saw. On an open site,
  everyone sees it at once.

## Decision

Anyone can open the demo site, with no login, at its own domain:
`https://deploydesk.dev`.

**The domain came first.** The person bought it from Cloudflare's registrar on 2026-11-22, before the
first of the site's pages was built. ADR-0052 had left that until just before the site opened. So the
person could look at each page at the address a visitor uses. `www.deploydesk.dev` redirects to it.

**The login stayed until the review.** It came off in this order, on 2026-12-12:

1. Two models checked every file of the site against the code and the data. The person decided each
   finding.
2. The person uploaded the commit with the fixes.
3. The person took the login off this Worker. The account's other Workers stay behind it.

**One address serves the site.** The Worker's `workers.dev` address is off. So are its preview
addresses, which Cloudflare can give to each uploaded version. Each upload sends that choice with
`wrangler.json`, the Worker's settings file. A switch in the dashboard, Cloudflare's settings pages,
would last only until the next upload.

**Search engines may index the site.** Until this decision each file came with the header
`X-Robots-Tag: noindex`, which asks them to leave it out of their results. The next upload takes the
header off every file. Then someone who searches for how such a system works can find the pages.

**An upload is now a publication.** `make demo-upload` sends only `site/`, the site's folder in the
repository. It prints the commit, so the person knows which version visitors see. The person looks at
a changed page on their own computer first, with `make demo-serve`.

**Edge cases and safeguards:**

- A checkout with any change that isn't committed uploads nothing:
  `tests/test_demo_upload.py::test_upload_dirty_checkout_refuses_before_checking_data`.
- A data file that differs from a fresh export stops the upload:
  `tests/test_demo_upload.py::test_upload_stops_before_wrangler_when_checks_fail`.
- The two other kinds of address stay off:
  `tests/test_demo_upload.py::test_upload_keeps_workers_dev_and_preview_urls_off`.
- `make demo-hosting-check OPEN=1` fails if a file asks for a login, or if the `workers.dev`
  address returns anything but 404:
  `tests/test_demo_hosting_check.py::test_open_bad_reply_fails_then_restoration_passes`.
- The same check fails if a file still comes with `X-Robots-Tag: noindex`:
  `tests/test_demo_hosting_check.py::test_hosting_each_plant_fails_then_restoration_passes`.

**What it records.** `dev/reviews/2026-12-12-site.md` holds each finding of the review, the person's
decision on it, and the first check of the open site.

## Before and after

```mermaid
---
title: Before - how a changed page reaches a visitor
---
%%{init: {"flowchart": {"wrappingWidth": 320}}}%%
flowchart LR
  accDescr: The person runs make demo-upload on a folder they name. The Worker serves it at its workers.dev address, behind Cloudflare Access. Only a visitor whom the person has listed can open it, after a code sent by email.
  person(["The person"])
  command["make demo-upload,<br>with a folder<br>the person names"]
  host["The Worker, at its<br>workers.dev address,<br>behind Access"]
  viewer(["A visitor<br>the person listed"])
  person -- "Runs" --> command
  command -- "Uploads" --> host
  host -- "After a code<br>by email" --> viewer
  classDef person    fill:#256B3E,stroke:#6EE7B7,stroke-width:2px,color:#ffffff
  classDef focus     fill:#124E8C,stroke:#7DD3FC,stroke-width:2px,color:#ffffff
  class person person
  class command,host,viewer focus
```

```mermaid
---
title: After - how a changed page reaches a visitor
---
%%{init: {"flowchart": {"wrappingWidth": 320}}}%%
flowchart LR
  accDescr: The person runs make demo-upload. It sends only the site folder, from a commit with nothing changed since. The Worker serves it at deploydesk.dev, with no login. Anyone with the address can open it at once.
  person(["The person"])
  command["make demo-upload,<br>with site/ from<br>a clean commit"]
  host["The Worker, at<br>deploydesk.dev,<br>with no login"]
  viewer(["Anyone with<br>the address"])
  person -- "Runs" --> command
  command -- "Uploads" --> host
  host -- "At once" --> viewer
  classDef person    fill:#256B3E,stroke:#6EE7B7,stroke-width:2px,color:#ffffff
  classDef focus     fill:#124E8C,stroke:#7DD3FC,stroke-width:2px,color:#ffffff
  class person person
  class command,host,viewer focus
```

An upload now reaches everyone who has the address, at once, so it can come only from a commit.

## Worked example

### The reviewed commit goes up, and a visitor opens it without a login

This is the flow the decision exists for. It happened on 2026-12-12, and it also shows what the login
had been hiding.

```mermaid
sequenceDiagram
  accDescr: The person runs make demo-upload with CONFIRM=1. It prints the domain, the commit and 85 files, and uploads them to the Worker. The person takes the login off in Cloudflare's dashboard. A visitor opens deploydesk.dev and gets the home page with no login. The person runs the hosting check, which finds that plain HTTP no longer redirects to HTTPS. The person turns on Always Use HTTPS, and the check passes.
  actor Person as The person
  participant Upload as make demo-upload
  participant Cloud as Cloudflare
  participant Check as make demo-hosting-check
  actor Visitor as A visitor
  Person->>Upload: Run, with CONFIRM=1
  Upload-->>Person: Domain, commit 7ac595e, Files: 85
  Upload->>Cloud: The 85 files, for the Worker
  Upload-->>Person: Deploy: passed.
  Person->>Cloud: Takes the login off this Worker
  Visitor->>Cloud: Opens https://deploydesk.dev
  Cloud-->>Visitor: The home page, with no login
  Person->>Check: Run, with OPEN=1
  Check->>Cloud: 88 checks, with no login
  Check-->>Person: Plain HTTP doesn't redirect to HTTPS
  Person->>Cloud: Turns on Always Use HTTPS
  Check-->>Person: On a later run, Checks failed: 0.
```

1. The review's fixes are committed, as `7ac595e`. The person runs `make demo-upload CONFIRM=1`. It
   finds no change since the commit, and no data file out of date. It prints the domain, the commit
   and `Files: 85.`
2. It uploads the 85 files to the Worker, and prints `Deploy: passed.` The site is still behind the
   login.
3. The person takes the login off this Worker, in Cloudflare's dashboard.
4. A visitor opens `https://deploydesk.dev`. Here it is the person, in a private browser window. The
   home page loads with no login, and plays a recorded question.
5. The person runs `make demo-hosting-check OPEN=1`. It makes 88 checks, and one finding is real:
   plain HTTP serves the page, instead of redirecting to HTTPS. Access had been doing that redirect.
6. The person turns on Cloudflare's setting **Always Use HTTPS**.
7. Two later runs find the redirect in place. In the first, 2 files didn't load, most likely because
   of the connection of the computer that ran it. The second ends with `Checks failed: 0.`

Test: `tests/test_demo_upload.py::test_upload_success_prints_only_result_after_plan` checks step 2, and
`tests/test_demo_hosting_check.py::test_hosting_each_plant_fails_then_restoration_passes` checks that a
missing redirect fails. Both use stand-ins for Cloudflare. `dev/reviews/2026-12-12-site.md` records the
real runs.

## Alternatives considered

- **Keep the login, and list each reader.** The person would have to know every reader in advance. A
  reader would need a code by email to look at a page that holds nothing private.
- **Open the Worker's `workers.dev` address, with no domain.** It costs nothing. But the address
  belongs to Cloudflare and names the account. If the site moved to another host, every link to it would
  break.
- **Open the site, but ask search engines to leave it out.** A search would then rarely bring someone to
  one policy of a made-up company, which they could take for a real company's. But people would find the
  site only through a link.
- **Upload each commit by itself, from CI.** The site would never lag behind the code. But a mistake
  would be public before anyone had looked at the page, and CI would hold a key to the Cloudflare account.
- **Wait until the repository is public too.** A visitor could then check each page against the code. But
  that needs a review of every file and of the whole history, and the site doesn't depend on it.

## Consequences

- A link is enough to show someone the site.
- Every upload is public at once. To correct a mistake, the person commits a fix and uploads again.
- A search can bring a visitor straight to any page, past the home page's line that the company is
  fictional.
- After a fix goes up, a search engine can show the old words until it reads the page again.
- The login can come back in one step, in the dashboard. A copy that someone kept stays with them.
- An unfinished page has no private address. The person looks at it on their own computer, with
  `make demo-serve`.
- The domain has a yearly fee. If it lapses, every link to the site breaks.
- The site can't link to the code or to the dated reports behind its figures, because the repository is
  private.
- Revisit this when the repository becomes public, because the pages could then link to it. Revisit it
  too when live mode is built, where visitors will ask questions of their own. This site takes none, and
  unfinished pages will then need a better place.
