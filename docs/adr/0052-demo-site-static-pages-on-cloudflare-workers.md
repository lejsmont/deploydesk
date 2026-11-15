# ADR-0052: The demo site is plain static files on a Cloudflare Worker, and live mode calls Cloud Run

- **Status:** Accepted
- **Date:** 2026-11-14
- **Builds on:** ADR-0007, which runs DeployDesk on Google Cloud Run.

## Context

DeployDesk will have a demo site: pages that show how the agentic loop answers a billing question. The site has two modes.

- **Recorded mode** replays 5 questions from a saved run. It makes no model call and no search. So
  every page and its data can be **static files**: files that a server sends exactly as they are.
- **Live mode** lets a visitor with an access code ask DeployDesk a question while they watch. It
  needs DeployDesk itself. The service
  already runs on Google Cloud Run. A later stage of the build adds live mode.

Three things made the choice less obvious than it looks.

- **The pages must stay private until the site goes public.** Throwaway prototypes and unfinished
  pages must never be public. Until now, they have been opened only with `make demo-serve`. It
  serves the design folder to localhost, at `http://127.0.0.1:8000`.
- **There is more than one way to draw the home page's loop.** The loop is DeployDesk's steps,
  which light up in turn as one question moves through them. Three throwaway prototypes drew it:
  - flat, in SVG, a drawing format that browsers show as part of the page;
  - as paper blocks, tilted slightly and seen from above;
  - as a 3D scene, drawn with WebGL by the three.js library.

  On 2026-11-13 Codex and Claude Code measured all three on a slowed phone profile. The flat one was chosen because it read the most easily.
- **Not every host can use every domain.** The public site will need a domain of its own, and none
  is bought yet. One
  of Cloudflare's two products for static sites can use a domain only when Cloudflare manages its
  DNS.

## Decision

We serve the demo site as plain static files from a Cloudflare Worker, and live mode's page calls
Cloud Run directly.

**Where the pages run.** A **Worker** is a named program on Cloudflare's network. Ours is
`deploydesk-demo`, on Cloudflare's free plan, and it runs no code of its own: it only sends the
site's files.

- Cloudflare sends the files from locations near each visitor.
- Requests for static files are free and unlimited.
- The free plan allows at most 20,000 files in each deployed version, and 25 MiB for one file.

**The tools the pages use.** Plain HTML, CSS and JavaScript, with no framework and no build
step, as the prototypes are. The folder in the repository is the folder that goes up.

- Pages lay out their boxes with *Every Layout*'s patterns. *Every Layout* is a book of CSS layout
  patterns that fit any screen width without rules for particular widths.
- The loop's boxes are HTML, and its arrows sit on an SVG layer drawn from where each box lands. The
  browser then wraps the step names, and the boxes grow when a reader enlarges the text.
- The look is the transit map: each step is a station sign, and
  each arrow a thick line.
- The site serves its own fonts, under open licences, such as Overpass under the SIL Open Font
  License.

**Who can see the pages before the site goes public.** The **preview** is the Worker's own
address, `https://deploydesk-demo.<account subdomain>.workers.dev`. **Cloudflare Access** stands in
front of it. Access is Cloudflare's login for a site: it checks every request before the Worker answers.
- It lets in the email addresses that the person lists. Each visitor logs in with a one-time code,
  which Access sends to their address.
- It also lets in one **service token**: a key that lets the hosting check's script past the login.
- Access covers all the account's Workers, new ones included, and the person switched it on before
  the first upload.
- Every file sends `X-Robots-Tag: noindex`, which asks search engines not to index it.

**How a page gets there.** The person runs `make demo-upload DIR=<folder> CONFIRM=1`. It uploads
the folder with **Wrangler**, Cloudflare's command-line tool, at a pinned version. Wrangler logs in
with an **API token** from `.env`: a key that can only edit Workers, in this one account. The folder's
`_headers` file tells Cloudflare which headers to send with each file.

**Live mode.** Live mode's page calls its **gateway** directly: the service between the page and
DeployDesk, on Cloud Run, which a later stage of the build adds. DeployDesk already runs on Cloud
Run, and stays there. Moving it to a Worker would need a check of its own. On the free plan, a
Worker gets 10 ms of CPU time for each request and 128 MB of memory. Python Workers also take only
some packages.

**The public domain.** Before the site goes public, a domain will be bought from Cloudflare's
registrar, or the domain's DNS will be moved to Cloudflare. A Worker can use another domain only when
Cloudflare manages that domain's DNS.

**What stays the same.**

- DeployDesk, and where it runs.
- Recorded mode makes no model call and no search.
- `make demo-serve` still serves the design folder to the person's own computer.

**Edge cases and safeguards.**

- Without `CONFIRM=1`, `make demo-upload` prints the Worker's name and the number of files, and
  uploads nothing. Test: `tests/test_demo_upload.py::test_upload_without_confirmation_only_prints_plan`.
- It refuses the repository's top folder, a folder outside the repository, and a folder that holds
  a `.env` file or a link. Test: `tests/test_demo_upload.py::test_upload_refuses_bad_folder`.
- `make demo-hosting-check` fails when a file lacks a header that `_headers` sets, or comes with the
  wrong type or status. It also fails when the preview doesn't redirect plain HTTP to HTTPS, or
  doesn't send a request without a login to the Access login page. Test:
  `tests/test_demo_hosting_check.py::test_hosting_each_plant_fails_then_restoration_passes`.

**What it records.** `dev/reviews/2026-11-14-hosting-check.md` holds the first upload, and the
output of the first hosting check.

## Before and after

```mermaid
---
title: Before - how a page reaches someone who wants to see it
---
%%{init: {"flowchart": {"wrappingWidth": 320}}}%%
flowchart LR
  accDescr: The person runs make demo-serve. Python's web server sends the design folder to the person's own computer only, so only the person can open the pages, at a local address.
  person(["The person"])
  command["make demo-serve"]
  host["Python's web server,<br>on the person's<br>computer only"]
  viewer(["The person,<br>in their own browser"])
  person -- "Runs" --> command
  command -- "Serves the folder" --> host
  host -- "http://127.0.0.1:8000" --> viewer
  classDef person    fill:#256B3E,stroke:#6EE7B7,stroke-width:2px,color:#ffffff
  classDef focus     fill:#124E8C,stroke:#7DD3FC,stroke-width:2px,color:#ffffff
  class person person
  class command,host,viewer focus
```

```mermaid
---
title: After - how a page reaches someone who wants to see it
---
%%{init: {"flowchart": {"wrappingWidth": 320}}}%%
flowchart LR
  accDescr: The person runs make demo-upload with CONFIRM=1. Wrangler uploads the folder to the Worker deploydesk-demo on Cloudflare, behind Cloudflare Access. A visitor the person lists opens it over HTTPS, after a one-time code by email.
  person(["The person"])
  command["make demo-upload<br>CONFIRM=1, with<br>Wrangler"]
  host["The Worker<br>deploydesk-demo,<br>behind Cloudflare Access"]
  viewer(["A visitor<br>the person lists"])
  person -- "Runs" --> command
  command -- "Uploads the folder" --> host
  host -- "HTTPS, after a<br>code by email" --> viewer
  classDef person    fill:#256B3E,stroke:#6EE7B7,stroke-width:2px,color:#ffffff
  classDef focus     fill:#124E8C,stroke:#7DD3FC,stroke-width:2px,color:#ffffff
  class person person
  class command,host,viewer focus
```

A page now reaches any visitor the person lists, over HTTPS through Cloudflare, instead of only the
person's own browser.

## Worked example

### The check folder is put on the preview, and a listed visitor opens it

This is the flow the decision exists for. One command puts pages on the preview, and a visitor
loads them over HTTPS after the Access login. It follows the first upload, on 2026-11-14.

```mermaid
sequenceDiagram
  accDescr: The person runs make demo-upload without CONFIRM, and it prints the Worker's name and 9 files. With CONFIRM=1, it starts Wrangler, which uploads the 9 files to the Worker deploydesk-demo, and it prints Deploy passed. A listed visitor opens the preview. Cloudflare Access shows its login page, takes the email address and the one-time code, and lets the request through. The Worker sends the page with its headers.
  actor Person as The person
  participant Upload as make demo-upload
  participant Wrangler as Wrangler
  participant Worker as The Worker deploydesk-demo
  participant Access as Cloudflare Access
  actor Visitor as A listed visitor
  Person->>Upload: DIR=dev/demo-design/hosting-check
  Upload-->>Person: Worker: deploydesk-demo. Files: 9.
  Person->>Upload: The same, with CONFIRM=1
  Upload->>Wrangler: Deploy, with the API token in its environment
  Wrangler->>Worker: The 9 files
  Upload-->>Person: Deploy: passed.
  Visitor->>Access: Opens the preview's address
  Access-->>Visitor: The login page
  Visitor->>Access: An email address, then the one-time code
  Access->>Worker: The request, let through
  Worker-->>Visitor: The page, with its headers
```

1. The person runs `make demo-upload DIR=dev/demo-design/hosting-check`. It prints
   `Worker: deploydesk-demo.` and `Files: 9.`, and uploads nothing, because `CONFIRM=1` is missing.
2. The person runs it again with `CONFIRM=1`. The command starts Wrangler 4.153.0, with the API
   token and the account id from `.env` in Wrangler's environment, never on its command line.
3. Wrangler uploads the 9 files to the Worker `deploydesk-demo`. Cloudflare reads `_headers` for
   the headers to send with each file. The command prints `Deploy: passed.`
4. A visitor the person listed opens the preview's address. Cloudflare Access answers before the
   Worker, and sends the browser to its login page.
5. The visitor types their email address, and Access emails them a one-time code. They type the
   code, and Access lets the request through to the Worker.
6. The Worker sends the page and its files over HTTPS, each with `X-Robots-Tag: noindex`. A browser
   may keep the font for a year, and checks every other file for a newer copy on each visit.
   Cloudflare compresses the text files in a format the browser accepts. The hosting check accepts
   Zstandard, Brotli and gzip, and got Zstandard.
7. `make demo-hosting-check` shows the same from the command line, with the service token instead of
   a login. It ends with `Checks failed: 0.`

Test: `tests/test_demo_upload.py::test_upload_confirmed_passes_credentials_only_in_environment`.
It uses a folder of 1 file and a stand-in for Wrangler. `dev/reviews/2026-11-14-hosting-check.md`
records the real run.

## Alternatives considered

- **Cloudflare Pages,** Cloudflare's other product for static sites. Unlike a Worker, it can use a
  subdomain that another company's DNS points at it. But Workers has the broader set of features,
  as Cloudflare's guide to moving from Pages says. The public domain will be on Cloudflare anyway.
- **Send the pages from Cloud Run, beside DeployDesk.** One host instead of two. But the pages
  would then go down with DeployDesk, and every page view would reach a service that bills for the
  time it handles requests. A Worker sends static files free, from near each visitor.
- **Run DeployDesk in the Worker too.** One host for everything. But DeployDesk already runs on
  Cloud Run. A Worker on the free plan gets 10 ms of CPU time for each request, and 128 MB of
  memory. Moving it would need a check of its own.
- **The WebGL loop.** It has real light, soft shadows and a camera that moves. But with Brotli
  compression it downloads 236.3 kB, against 95.0 kB for the flat loop, and 135.3 kB of that is
  three.js from another site. It also draws the scene again on every frame, which uses a phone's
  battery.
- **The loop as tilted paper blocks.** Its boxes read as blocks with visible sides, for about
  0.5 kB more than flat. But keeping names upright on tilted faces takes the most code, and
  *Every Layout*'s patterns don't suit tilted boxes.
- **A JavaScript framework with a build step, such as React or Svelte.** It brings components, and
  a toolchain to install and keep current. The folder that goes up would be the build's output,
  not the folder in the repository. Nothing on the pages needs it yet.
- **One shared password on the preview.** It is simple, but once people pass a password around,
  the person can't take it back from one of them alone. Access lists each address, and each login is a code
  sent to that address.

## Consequences

- Pages reach visitors from Cloudflare's locations near them, and requests for them cost nothing.
- Only the visitors the person lists, and the hosting check's service token, get past Access.
  Every file asks search engines not to index it.
- What a reviewer reads in the repository is exactly what goes up, with nothing built in between.
- The site depends on Cloudflare. An outage across Cloudflare takes it down, as on 18 November 2025,
  and the free plan promises no uptime.
- Zero Trust's free plan, which includes Access, allows at most 50 users. It asks for a payment
  card when the person switches it on.
- The pages and live mode sit on two hosts. Live mode's page calls Cloud Run at another address,
  so the gateway must accept calls from the site's address, which browsers check.
- With no build step, nothing shrinks or joins the files before they go up. The home page must
  keep within its limit of 150 kB with Brotli without one.
- Revisit this after another outage across Cloudflare that visitors notice, or if Cloudflare starts
  charging for static files. Revisit it too if the domain must stay outside Cloudflare, which would
  mean Pages, or if a page needs code on the server.
