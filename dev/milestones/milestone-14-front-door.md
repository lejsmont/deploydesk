# Milestone 14 — DeployDesk's front door

**Deliverable:** someone who arrives from a link sees within one screen what DeployDesk is, and
reaches the demo in one click. A link to the site shows a picture and a description wherever it is
shared.

This is a small milestone, not a ring. It changes the README's first screen, the head of each page
on the site, and the repository's first release. It changes nothing that answers a question.

**Why, from evidence.** Each fact was read on 2026-12-23 at `d92edec`:
- `README.md` first links `https://deploydesk.dev` on line 122. It has no picture before its first
  diagram.
- None of the 17 pages under `site/` has a description, or a tag that names a preview image. So a
  site that shows link previews has only the title to show.
- The repository has no release.
- `.claude/settings.local.json` is neither tracked nor ignored. The repository is public, so one
  `git add -A` would publish it.

**What this milestone leaves alone:**
- `src/`, the prompt files, the question sets, the policy documents, the account records and the
  recordings;
- the README's text below its first screen, unless T0 finds a sentence that the new lines
  contradict;
- the site's content security policy, its menu and its pages' visible text, apart from the footer
  link in T4.

**Exit criteria:**
- The README's first screen names DeployDesk in one line, links the demo and shows one picture of
  the loop, in light and dark mode.
- Each of the 17 pages has its own description and the tags for a link preview, and a test fails
  when one is missing.
- The preview image and the descriptions are on `deploydesk.dev`, and the hosting check passes.
- The repository has a release that says what DeployDesk is, what it can do, its limits and what was
  measured.
- `make check` is green locally and in CI on the tagged commit.

**Decisions made in advance (override at kickoff):**
1. **No figure in the README's first screen.** `test_readme_keeps_results_in_how_well_it_works`
   keeps results in their own section, each beside its report. The first screen links to that
   section instead.
2. **One preview image for the whole site.** It shows the loop and DeployDesk's name, at 1200 × 630
   pixels. One image is one thing to keep true.
3. **The preview image is a PNG that no page loads.** Sites that show previews don't draw an SVG.
   Only the tags name the image, so the home page's 150 kB limit doesn't change.
4. **A description is a statement.** Each one is checked against the code, as the pages' text was,
   and the finding says what a visitor would get wrong.
5. **The picture in the README is made from the site,** not drawn again, so the two can't disagree.
   Its alternative text says what the picture shows.
6. **You run every upload, and you publish the release.**

> Read `AGENTS.md`, `dev/skills/write-readme.md`, `dev/skills/write-for-readers.md`,
> `dev/skills/write-tests.md` and this file before starting any task. One task = one coherent
> change. **T0 first. T1, T2 and T3 in any order. T4 waits until the author's page is open. T5
> after T1, T2 and T3, and again after T4. T6 after T5. T7 last.**

---

## Tasks

- [x] **T0 — List what this milestone touches**
  - Tool: Claude Code reads and writes; Codex reviews the wording.
  - Why: read what exists before agreeing on a change.
  - Locked. A short list, each fact with its file:
    - every test and script that reads the README's opening, a page's `<head>`, a page's footer,
      the number of files in `site/`, or the home page's size;
    - what `make demo-upload` and `make demo-hosting-check` do with an image file, and whether
      `site/_headers` gives it the right type and caching;
    - each fact under "Why, from evidence" above, confirmed or corrected.
  - Done when (each asserted):
    - [x] the list is in this file, under "What T0 found"
    - [x] committed — `0d940f4`

- [x] **T1 — The README's first screen**
  - Tool: Claude Code writes; Codex reviews the wording and checks each statement; you accept it by
    eye.
  - Locked:
    - In this order, before the text that is there now: one line on what DeployDesk is; the link to
      the demo, saying that recorded questions need no login; one picture of the loop; links to the
      results, the architecture and the three commands.
    - The picture has a light and a dark version, and GitHub shows the one that fits.
    - No figure, no date and no badge that isn't true on every commit.
    - The sentence on line 122 stays, or moves. It isn't said twice.
  - Done when (each asserted):
    - [x] you accept the README on GitHub at phone and desktop width, in light and dark mode —
      accepted on 2026-12-24
    - [x] each new statement has its check in `dev/reviews/` —
      `dev/reviews/2026-12-24-t1-readme-statements.md`, 17 rows
    - [x] `make check` green — CI run 51586671075 on `4df026f`, success on its first attempt
    - [x] committed — `4df026f`

- [x] **T2 — A description and a preview for each page**
  - Tool: Claude Code writes the descriptions; Fable makes the image; Codex builds the tags and the
    test.
  - Locked:
    - Each page has a `description` of its own, at most 160 characters, in plain words.
    - Each page has `og:title`, `og:description`, `og:url`, `og:image`, `og:image:alt` and
      `twitter:card`. The addresses are complete, starting with `https://deploydesk.dev`.
    - The image uses the site's colours and font, and its words can be read when it is 400 pixels
      wide.
    - A test reads every page under `site/`: it fails on a missing tag, a repeated description, an
      address that doesn't match the page, or an image that isn't there or has another size.
  - Done when (each asserted):
    - [x] the test is seen failing on a planted missing tag and a planted repeated description —
      `make test` ran `test_every_page_has_its_own_link_preview` on 2026-12-24. Without the home
      page's card it reported `expected one name=twitter:card, found 0`. With both description tags
      copied from the home page to Policies it reported
      `policies/index.html: repeated description from index.html`.
    - [x] each description has its check in `dev/reviews/` —
      `dev/reviews/2026-12-24-t2-description-statements.md` covers all 17 pages. The wording
      test passed on all 17 descriptions. The longest has 124 characters.
    - [x] you accept the image by eye, at full size and 400 pixels wide — accepted on 2026-12-24
    - [x] the home page's size is within its limit, and `make check` is green — on 2026-12-24,
      `make demo-site-measure` measured 116.355 kB across 23 files at 1440 px. Limit: 150 kB.
      `make check` passed locally with 99.23% coverage. Site pages checked: 17. Browser visits: 204.
    - [x] committed — `5a29c2f`, with CI run 51610914236 green on its first attempt

- [x] **T3 — Keep the local settings file out of Git**
  - Tool: Codex.
  - Locked: `.gitignore` names `.claude/settings.local.json`. Nothing else under `.claude/`
    changes.
  - Done when (each asserted):
    - [x] `git status --short` no longer lists the file, and `git check-ignore` names it — checked on
      2026-12-24 with the global ignore file switched off: `git check-ignore -v` names `.gitignore:37`
    - [x] committed — `7dc6380`, with CI run 51565741018 green

- [x] **T4 — The site links to its author's page**
  - Tool: Codex builds; Claude Code reviews.
  - Waits for: the page, open on its own address.
  - Locked:
    - The footer of every page links to the repository, then to the author's page with the words
      "Made by Ludwik Ejsmont". The menu doesn't change.
    - Every page's head includes `<meta property="og:site_name" content="DeployDesk">`.
      The preview test checks the tag on every page.
    - The test that holds the footer checks both links on every page.
    - The README's last section names the author and links to the same address.
  - Done when (each asserted):
    - [x] the footer fits at 320 px, and the browser checks pass — on 2026-12-30, both links
      fit on separate lines on every page in light and dark mode. Horizontal overflow: 0 px.
      `make demo-site-check` passed. Site pages checked: 17. Browser visits: 204.
    - [x] `make check` green — passed locally on 2026-12-30 with 99.23% coverage.
      `99/99 diagrams pass.` Site pages checked: 17. Browser visits: 204.
    - [x] committed — `00d9c7f`, with CI run 52770295647 green on its first attempt

- [x] **T5 — Upload, and check it from outside**
  - Tool: you run it.
  - Steps: look with `make demo-serve`, then `make demo-upload CONFIRM=1` from a clean commit, then
    `make demo-hosting-check OPEN=1`.
  - Done when (each asserted):
    - [x] the hosting check prints `Checks failed: 0.` — first upload, 2026-12-24:
      `make demo-hosting-check OPEN=1` printed `Requests sent again: 0.` and `Checks failed: 0.`
      Second upload, 2026-12-30: the same command printed `Requests sent again: 0.` and
      `Checks failed: 0.`
    - [x] the image opens at its own address in a browser with no login — first upload, seen on
      2026-12-24; second upload, seen on 2026-12-30
    - [x] a link-preview checker shows the picture, the title and the description for the home page
      and for one deep dive — first upload, seen on 2026-12-24 for the home page and
      `/steps/search/`; second upload, both link previews seen on 2026-12-30
    - [x] the uploaded commit is written here — first upload, 2026-12-24: `45eff69`. Files: 89.
      Second upload, 2026-12-30: `00d9c7f`. Files: 89

- [x] **T6 — The first release**
  - Tool: Claude Code writes the notes; you tag and publish. On 2026-12-26 you decided that the notes
    need no wording review.
  - Locked. The notes say, in this order:
    - what DeployDesk is, with the demo link;
    - what it can do (you decided this on 2026-12-24);
    - what was measured, each figure with its date, its model and a link to its report;
    - one sentence on its limits: the company and its data are made up, no customer uses it, and an
      answer can be wrong (you decided this on 2026-12-24);
    - how to run it in three commands.
  - Done when (each asserted):
    - [x] each figure in the notes matches its report — the published notes, checked on 2026-12-26
      against the three run reports of 2026-12-12
    - [x] the release is public, on a tag whose CI run is green — `v0.1.0`, published on 2026-12-26,
      on commit `45eff69`; the tag's CI run 51656763644 is green

- [x] **T7 — Close**
  - Tool: Claude Code writes; Codex reviews the wording; you tag.
  - Steps:
    - run `make review-scan`, and save its record in `dev/reviews/`;
    - add the durable lessons to `LEARNINGS.md`;
    - tag the close `m14-front-door`.
  - Done when (each asserted):
    - [x] the record and the lessons are committed — `e191d89`: `dev/reviews/2026-12-30-code.md`, and
      the two entries of 2026-12-30 in `LEARNINGS.md`
    - [x] tagged — `m14-front-door`, on `e191d89`, on 2026-12-30

## What T0 found

T0 read the repository on 2026-12-24, at commit `1ec9c95`. To see which checks would fail, it also
tried three changes, each in a temporary copy of the repository:
- **T1's trial:** a new opening for the README, with a `<picture>` that names two missing files.
- **T2's trial:** preview tags on every page, and a PNG in `site/`.
- **T4's trial:** a short second link in every footer.

**What the later tasks must do because of this:**
- **T1: check that the README's picture files exist.** A picture with a light and a dark version
  needs HTML. The link tests read only Markdown links. In T1's trial, no test noticed that both
  files were missing.
- **T2: add `".png": "image/png"` to `CONTENT_TYPES`** in `dev/demo-design/tools/hosting_check.py`.
  Without it, a PNG in `site/` stops the hosting check before its first request.
- **T2: add the PNG to the table of the site's files** in `docs/ARCHITECTURE.md`. It belongs in the
  row that names `icon.svg`, on line 1092.
- **T2: copy no text from the policies or the account records into two descriptions.** These are the
  descriptions of the Policies and Account records pages. `tests/test_demo_sources.py` fails if
  either page's HTML holds one of these, with the same capital letters:
  - a policy document's title of two words or more, such as "Free trials" or "Price changes";
  - a line of a policy document, or a chunk's summary, of 20 characters or more;
  - the id of a policy document, a chunk or an account record;
  - any other text of 10 characters or more from an account record.
- **T3: test the rule with this computer's global ignore file switched off.** That file already
  names the settings file, so T3's first box would pass before any change. Run
  `git -c core.excludesFile=/dev/null check-ignore -v .claude/settings.local.json`. It prints
  nothing today. After T3, it must name `.gitignore`.
- **T4: change the test that allows one footer link.** It is
  `test_every_page_has_the_repository_link_in_its_footer`, in `tests/test_demo_repository_links.py`.
  Keep its name, because ADR-0070, the decision to open the repository, cites it.

**The facts under "Why, from evidence":**
- **The README's link: confirmed.** `README.md` first links the site on line 122, and again on line
  594. It has no image, in Markdown or HTML. Its first diagram starts on line 25.
- **The pages' heads: confirmed.** Each of the 17 pages under `site/` has a `<title>`. None has a
  description, or a tag that starts with `og:` or `twitter:`.
- **The release: confirmed.** `gh release list` prints none.
- **The local settings file: corrected.** The repository's `.gitignore` doesn't name
  `.claude/settings.local.json`, but this computer's global ignore file, `~/.config/git/ignore`,
  does. So `git add -A` skips the settings file here. On a computer where no rule names it,
  `git add -A` would stage it.
- **`.claude/settings.json` is similar.** `.gitignore` doesn't name it. Only this clone's own ignore
  file, `.git/info/exclude`, does.

**What reads the README's opening:**
- The README tests, `tests/test_readme.py`:
  - no bash block may come before "Try it in three commands";
  - percentages, dollar amounts, times such as "2.6 s" and "N of M" counts stay out of the opening;
  - a visible date such as 2026-12-24 fails anywhere in the README, and so does the id of one of the
    frozen 53 eval questions;
  - a link to a heading in one of the repository's Markdown files must lead to that heading.
- The link test in `tests/test_threat_model.py`: the target of each relative Markdown link must
  exist. T1's trial passed it, with both picture files missing.
- The wording test, `tests/test_plain_language.py`: the word list and the terms table in
  `AGENTS.md`.
- The figure test, `tests/test_review_figures.py`: each amount of money, time, percentage and ratio
  needs a row in `dev/review_tools/figures.tsv` that gives its source or decision.
- The old-path test, `tests/test_retired_paths.py`: three paths that the repository no longer uses
  may not appear.
- `make diagrams` draws each Mermaid diagram in the README, and fails on one that it can't draw.
- `make review-scan` lists long sentences and likely passives. Neither list makes the command fail.

No sentence in the README contradicts T1's Locked lines. Two counts need telling apart. Line 23
gives six steps, for the README's own diagram. The loop in `site/index.html`, which T1's picture
will show, has 11: seven steps and four endings.

**What reads a page's `<head>`:**
- The tests of every page, in `tests/test_demo_deep_dive.py`: `tokens.css`, `base.css` and
  `layout.css` come in that order, and inline scripts and styles fail. "A person" and "piece of a
  word" may not appear anywhere in a page, so not in a description either.
- The wording test in `tests/test_demo_design.py`: it reads the `<title>`, but not a description. A
  planted description passed with a word banned by `AGENTS.md`, a file name and an ADR number.
- The test of the Policies and Account records pages, `tests/test_demo_sources.py`: it looks for the
  text that T2's item above lists. It reads each page, and the stylesheets and scripts that the page
  loads.
- The tests of the Testing and Prompt loop pages, `tests/test_demo_testing.py` and
  `tests/test_demo_prompt_loop.py`: each page loads one script, the right one.
- The old-path test, `tests/test_retired_paths.py`, reads each page too.
- The browser checks, in `dev/demo-site/checks/browser.mjs`: axe-core checks each page for
  accessibility.

In T2's trial, all 17 pages passed the Python tests above with the tags in place. The trial left out
the browser checks.

**What reads a page's footer:**
- The footer test, in `tests/test_demo_repository_links.py`: each footer holds one link, to the
  repository, with the words "DeployDesk's code on GitHub". T4's trial failed it. Another test in
  the file checks each `/blob/` link to DeployDesk's repository on GitHub, wherever it is on the
  page.
- The page-frame test, in `tests/test_demo_deep_dive.py`: each footer matches the home page's. So
  all 17 pages change together.
- The browser checks, in `dev/demo-site/checks/check.mjs`: sideways scrolling, accessibility and
  keyboard focus on every page. T4's trial passed all three at 320 px, in light mode.
- The old-path test reads the footers too.

**What counts the files in `site/`:** no test holds a fixed number. On 2026-12-24 there are 88
files, with `_headers`.
- `tests/test_demo_upload.py` counts every file as it runs.
- `tests/test_demo_hosting_check.py` counts every file except `_headers`, which isn't served.

**What reads the home page's size:**
- `make demo-site-check` fails when the page is over 150 kB, at 320, 768 or 1440 px. The limit is in
  `dev/demo-site/checks/browser.mjs`.
- `make demo-site-measure` prints the size at 1440 px, from `dev/demo-site/checks/measure.mjs`.
- Both count each file that the browser loads once: a font at its own size, and any other file
  compressed with Brotli.
- Size at 320 px on 2026-12-24: 116.5 kB. In T2's trial: 116.6 kB. The browser didn't load the PNG.

**What happens to an image file:**
- **Upload:** `make demo-upload`, in `dev/demo-design/tools/upload.py`, accepts a PNG that Git
  tracks, from a checkout with no uncommitted change. Its plan counted the PNG in T2's trial, which
  stopped at the plan.
- **Hosting check:** `make demo-hosting-check` needs each served file's type in `CONTENT_TYPES`. The
  list has `.svg`, but not `.png`. In T2's trial, one of the check's own tests failed:
  `test_hosting_checks_every_file_in_real_folder` in `tests/test_demo_hosting_check.py`. It looks up
  each served file's type in the same list to prepare its replies.
- **Local site:** `make demo-serve`, in `dev/demo-design/tools/serve.py`, also reads that list.
  Until `.png` is in it, the image comes back as `application/octet-stream`.
- **Type on `deploydesk.dev`:** `site/_headers` needs no rule for a PNG. Wrangler 4.176.0, the tool
  that uploads the site, gives `.png` files the type `image/png`. The list is in its own code,
  `dev/demo-design/hosting/node_modules/wrangler/wrangler-dist/cli.js`.
- **Caching:** the `/*` rule in `site/_headers` gives the PNG `public, max-age=0, must-revalidate`,
  as it does `icon.svg`. So a browser asks the site before it uses its copy again. A site that shows
  previews may keep an older image.

## Learnings (append as you go → copy durable ones to `LEARNINGS.md`)

- Carried: **an upload is a publication.** Look with `make demo-serve` first.
- Carried: **when a check passes, ask which files it read and when.** The new test must read every
  page, not a list of pages.
- Watch: **a preview that outlives a fix.** Other sites keep a copy of a link's preview, so check
  it before the address is shared.

## Close checklist

- [x] All tasks checked, or marked carried with a reason — T0 to T7, none carried
- [x] Exit criteria met, each with its evidence beside it — in the order of the exit criteria:
  - The README's first screen: you accepted it on GitHub on 2026-12-24, at phone and desktop width, in
    light and dark mode. `test_every_picture_file_the_readme_names_exists` checks its picture's files.
    Since then, only the README's last section has changed. T1's boxes.
  - The descriptions and the tags: `test_every_page_has_its_own_link_preview` reads every HTML file
    under `site/`. It was seen failing on a missing tag and on a repeated description. T2's boxes.
  - On `deploydesk.dev`: on 2026-12-30, all 17 live pages and `preview.png` matched `00d9c7f`, byte for
    byte. The hosting check printed `Checks failed: 0.` T5's boxes.
  - The release: `v0.1.0`, public since 2026-12-26. Its notes say what DeployDesk is, what it can do,
    what was measured and its limits. T6's boxes.
  - `make check` on the tagged commit, `e191d89`: the `make check` box below.
- [x] `make check` green locally and in CI, with the run's address beside this box. It passed locally on
  2026-12-30, on `cfb9aff` plus the close's three files. Coverage: 99.23%. `99/99 diagrams pass.` Site
  pages checked: 17. Browser visits: 204. CI passed on `e191d89`, on its first attempt:
  https://github.com/lejsmont/deploydesk/actions/runs/52787481435
- [x] No file changed under `src/`, `prompt_loop/`, `data/`, `evals/` or `site/data/` — on 2026-12-30,
  `git diff d92edec -- src prompt_loop data evals site/data` printed nothing. `d92edec` is the last
  commit before this milestone's first
- [x] The hosting check passes on the uploaded commit — `Checks failed: 0.` on 2026-12-30, for
  `00d9c7f`. T5's boxes. The site hasn't changed since: `git diff 00d9c7f -- site` prints nothing
- [x] Durable lessons in `LEARNINGS.md` — the entry dated 2026-12-24, and the two dated 2026-12-30
- [x] Tagged `m14-front-door` — on `e191d89`, on 2026-12-30
