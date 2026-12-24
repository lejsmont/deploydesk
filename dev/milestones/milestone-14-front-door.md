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
- The repository has a release that says what DeployDesk is, what was measured and what it can't
  do.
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

- [ ] **T0 — List what this milestone touches**
  - Tool: Claude Code reads and writes; Codex reviews the wording.
  - Why: read what exists before agreeing on a change.
  - Locked. A short list, each fact with its file:
    - every test and script that reads the README's opening, a page's `<head>`, a page's footer,
      the number of files in `site/`, or the home page's size;
    - what `make demo-upload` and `make demo-hosting-check` do with an image file, and whether
      `site/_headers` gives it the right type and caching;
    - each fact under "Why, from evidence" above, confirmed or corrected.
  - Done when (each asserted):
    - [ ] the list is in this file, under "What T0 found"
    - [ ] committed

- [ ] **T1 — The README's first screen**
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
    - [ ] you accept the README on GitHub at phone and desktop width, in light and dark mode
    - [ ] each new statement has its check in `dev/reviews/`
    - [ ] `make check` green
    - [ ] committed

- [ ] **T2 — A description and a preview for each page**
  - Tool: Claude Code writes the descriptions; Fable makes the image; Codex builds the tags and the
    test.
  - Locked:
    - Each page has a `description` of its own, at most 160 characters, in the page's own terms.
    - Each page has `og:title`, `og:description`, `og:url`, `og:image`, `og:image:alt` and
      `twitter:card`. The addresses are complete, starting with `https://deploydesk.dev`.
    - The image uses the site's colours and font, and its words can be read when it is 400 pixels
      wide.
    - A test reads every page under `site/`: it fails on a missing tag, a repeated description, an
      address that doesn't match the page, or an image that isn't there or has another size.
  - Done when (each asserted):
    - [ ] the test is seen failing on a planted missing tag and a planted repeated description
    - [ ] each description has its check in `dev/reviews/`
    - [ ] you accept the image by eye, at full size and 400 pixels wide
    - [ ] the home page's size is within its limit, and `make check` is green
    - [ ] committed

- [ ] **T3 — Keep the local settings file out of Git**
  - Tool: Codex.
  - Locked: `.gitignore` names `.claude/settings.local.json`. Nothing else under `.claude/`
    changes.
  - Done when (each asserted):
    - [ ] `git status --short` no longer lists the file, and `git check-ignore` names it
    - [ ] committed

- [ ] **T4 — The site links to its author's page**
  - Tool: Codex builds; Claude Code reviews.
  - Waits for: the page, open on its own address.
  - Locked:
    - The footer of every page gains one link, beside the link to the repository. The menu doesn't
      change.
    - The test that holds the footer checks both links on every page.
    - The README's last section names the author and links to the same address.
  - Done when (each asserted):
    - [ ] the footer fits at 320 px, and the browser checks pass
    - [ ] `make check` green
    - [ ] committed

- [ ] **T5 — Upload, and check it from outside**
  - Tool: you run it.
  - Steps: look with `make demo-serve`, then `make demo-upload CONFIRM=1` from a clean commit, then
    `make demo-hosting-check OPEN=1`.
  - Done when (each asserted):
    - [ ] the hosting check prints `Checks failed: 0.`
    - [ ] the image opens at its own address in a browser with no login
    - [ ] a link-preview checker shows the picture, the title and the description for the home page
      and for one deep dive
    - [ ] the uploaded commit is written here

- [ ] **T6 — The first release**
  - Tool: Claude Code writes the notes; Codex reviews the wording; you tag and publish.
  - Locked. The notes say, in this order:
    - what DeployDesk is, with the demo link;
    - what was measured, each figure with its date, its model and a link to its report;
    - what it can't do: the company and its data are made up, no customer uses it, and no reader
      new to DeployDesk has tested the site;
    - how to run it in three commands.
  - Done when (each asserted):
    - [ ] each figure in the notes matches its report
    - [ ] the release is public, on a tag whose CI run is green

- [ ] **T7 — Close**
  - Tool: Claude Code writes; Codex reviews the wording; you tag.
  - Steps:
    - run `make review-scan`, and save its record in `dev/reviews/`;
    - add the durable lessons to `LEARNINGS.md`;
    - tag the close `m14-front-door`.
  - Done when (each asserted):
    - [ ] the record and the lessons are committed
    - [ ] tagged

## What T0 found

To be written in T0.

## Learnings (append as you go → copy durable ones to `LEARNINGS.md`)

- Carried: **an upload is a publication.** Look with `make demo-serve` first.
- Carried: **when a check passes, ask which files it read and when.** The new test must read every
  page, not a list of pages.
- Watch: **a preview that outlives a fix.** Other sites keep a copy of a link's preview, so check
  it before the address is shared.

## Close checklist

- [ ] All tasks checked, or marked carried with a reason
- [ ] Exit criteria met, each with its evidence beside it
- [ ] `make check` green locally and in CI, with the run's address beside this box
- [ ] No file changed under `src/`, `prompt_loop/`, `data/`, `evals/` or `site/data/`
- [ ] The hosting check passes on the uploaded commit
- [ ] Durable lessons in `LEARNINGS.md`
- [ ] Tagged `m14-front-door`
