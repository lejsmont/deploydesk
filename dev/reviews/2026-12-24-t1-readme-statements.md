# The README's first screen: statement check, 2026-12-24

- **What it covers.** The lines that T1 of `dev/milestones/milestone-14-front-door.md` added to
  `README.md`: lines 3 to 18, and line 139. The README's other lines didn't change.
- **Code checked.** HEAD was `7dc6380`. The README, its two pictures and the new tests were in the
  working tree. `site/` is the same as in `98b5b65`, the last upload to `deploydesk.dev`.
- **Statements checked.** Rows: 17. Findings of the first check: 1. It was in the suggested first
  line, and is fixed. What a second review changed is at the end.

## The suggested first line

> DeployDesk is an AI agent that answers billing questions for a made-up company, and shows every
> step it takes.

| Part | Holds? | Evidence |
| --- | --- | --- |
| "an AI agent" | Yes, with a limit | A language model writes each draft (`src/deploydesk/answer.py:1101–1120`), and can choose a handoff in it (`src/deploydesk/answer.py:1196–1201`). Code checks the draft, and can ask for a repair if it fails (`src/deploydesk/answer.py:1487–1528`). But rules in code choose the next step, not the model (`_plan_node`, `src/deploydesk/answer.py:983–1013`). The README's section "How DeployDesk decides what to do" gives the detail |
| "answers billing questions" | Yes | `answer_with_trace`, `src/deploydesk/answer.py:278`. It declines or hands off some questions, which the picture shows |
| "for a made-up company" | Yes | `README.md:136`, `docs/discovery-brief.md:95` |
| "shows every step it takes" | **Only on the demo site** | DeployDesk sends its steps only to a caller that passes a listener (`src/deploydesk/answer.py:330`). Two callers do: the recorder and `POST /query/stream`. The command line, the MCP server and `POST /query` don't. The README's own three commands print a one-line trace, with no steps |

**What a reader would get wrong:** they would run the three commands and look for steps that never
print. **Fix:** the first line ends after "company". The next sentence makes the claim about the demo
site, where it holds.

## Each new statement

| Statement | Where it holds | What was checked |
| --- | --- | --- |
| `README.md:3` DeployDesk is an AI agent that answers billing questions for a made-up company. | The table above | The table above |
| `README.md:5` The demo site is at `deploydesk.dev`. | `docs/adr/0066-the-demo-site-is-open-on-its-own-domain.md:35–36` | The address matches the record and the Wrangler config, which the hosting check compares |
| `README.md:5–6` You can play a recorded question with no login. | `site/index.html:58`, where Recorded is the mode chosen at the start | On 2026-12-23 the hosting check of the open site printed `Checks failed: 0.` It requests every file without a login. The result is in `dev/milestones/milestone-13-ring11-live-mode.md:1545–1546` |
| `README.md:6` You see every step DeployDesk took. | `src/deploydesk/offline/demo_record.py:555–557`; `site/js/run.js:53–93`; `site/js/home.js:211–229, 343–352` | The recorder saves each step's events. The player makes one visit for each recorded step, and shows the visits in order. In Chrome, each question in the page's list was stepped from start to end. Questions: 6. For each, the page showed the same steps as the recording's events, in the same order. Steps: 38. Questions that differ: 0. A step is a box in the picture. The code's `observe` node has no box: the player shows it as the arrow back to planning (`src/deploydesk/answer.py:1670–1674`) |
| `README.md:11` alternative text: DeployDesk reads the question, and can hand it off at once. A billing specialist must then answer. | `site/index.html:305–308`; `_gate_node`, `src/deploydesk/answer.py:947–949` | The picture shows both arrows from "Read the question" to a handoff |
| Alternative text: when it recognizes a request for a change, it also writes a ticket request, for the specialist to approve or reject. | `src/deploydesk/answer.py:950–957` | The text says "writes", not "saves", because the live service writes one and keeps none (`src/deploydesk/proposals.py:127–130`) |
| Alternative text: otherwise it plans the next step. | `site/index.html:303`; `src/deploydesk/answer.py:1695–1699` | The arrow is in the picture |
| Alternative text: it can look up the account, and it searches the policies before it writes a draft. After each, it returns to planning. | `site/index.html:309–318`; `_plan_node`, `src/deploydesk/answer.py:986–1013`; `src/deploydesk/answer.py:1710–1712` | The picture shows two arrows each way. In the code, every route to a first draft needs a search that found chunks. A look-up is needed only for some questions |
| Alternative text: planning can also end in a decline: DeployDesk says that it can't answer, and why. | `site/index.html:319`; `DECLINE_REPLY`, `src/deploydesk/answer.py:190` | The picture shows the arrow. The reply holds the reason |
| Alternative text: code checks the draft. If answer review is switched on, a second language model reads the checked draft. | `site/index.html:321–324`; `src/deploydesk/answer.py:1713–1720` | The arrows are in the picture. The box says "Review, if switched on" |
| Alternative text: the check and answer review can each end in a decline too. | `site/index.html:327, 329`; `src/deploydesk/answer.py:1716–1724` | The picture shows both arrows to "Decline" |
| Alternative text: otherwise the draft goes out, as an answer or a handoff. | `site/index.html:281, 325` | The box says "Answer, or a handoff that the draft wrote" |
| `README.md:15` This is the loop, as on the demo site. | `site/index.html:251–345` | The two files are screenshots of the page, described below. Arrows in the page: 21. The page draws 7 of them only when a question takes them, so the picture doesn't show those 7. One is the repair after a failed check (`site/index.html:298–300, 333`) |
| `README.md:17` Results, Architecture. | `README.md:263`, `docs/ARCHITECTURE.md` | The link tests pass |
| `README.md:18` Try it in three commands. | `README.md:155` | The link tests pass |
| `README.md:139` The demo site's home page has a switch with two modes. | `site/js/home.js:105–108`; `site/data/live.json:2–6`; `site/index.html:55–60` | The page shows the switch only on hosts that the data file lists, and `deploydesk.dev` is one. Only the subject of this sentence changed |
| Moved: "is DeployDesk's demo site, and needs no login" | `README.md:5–6` | It was on the old line 122. It is now said once, at the top, about recorded questions. Live questions need an access code, as `README.md:144–146` says |

## The picture

`docs/images/loop-light.png` and `docs/images/loop-dark.png` are screenshots of the loop on the home
page in `site/`. Nothing was redrawn, and nothing on the page was changed.

- **Page:** `/`, from the local server that `make demo-serve` runs, with the first recorded question
  loaded and not yet played.
- **Element:** the one marked `data-loop`.
- **Window:** 520 px wide, with 2 device pixels for each CSS pixel. It was 4000 px tall, so that the
  menu and the player's buttons didn't cover the loop.
- **Mode:** Chrome's light and dark colour schemes, with reduced motion.
- **Size:** each file is 972 × 1622 pixels, about 79 kB.

**Limit.** No command takes these screenshots again, and no test compares them with the site. After a
change to the loop in `site/index.html` or its styles, take both again.

## The new test

`test_every_picture_file_the_readme_names_exists`, in `tests/test_readme.py`, was seen failing before
the README passed it:

1. With no picture in the README: "The README names no picture file."
2. With the README's text in place and neither file: it named both files, each with its line.
3. With only the light file in place: it named the dark one.

With both files in place, it passes. After the changes below, it was run on copies of the README. All
three failed again, and so did a copy with only the dark file. In the copy with no picture, the tag
was there as code.

Two more tests plant their own text. One plants missing files in a temporary folder and checks that
each is named. The other checks that a tag shown as code doesn't count as a picture.

## What a second review changed

Codex reviewed the change on 2026-12-24. It found no blocker. Each finding was checked against the code
before anything changed.

- **The alternative text** now says that a search comes before any draft. It also explains the handoff,
  the ticket request, the decline and answer review. The review's own text also gave the reasons for a
  decline. They were left out, because the picture doesn't show them.
- **The test's helpers** had three faults, each seen on a planted case before its fix:
  - a comma inside a file's name in `srcset` split the name, so a missing file could pass;
  - a path that starts with `/` was looked up on the computer, not in the repository;
  - a tag shown as code counted as a picture.
- **An empty `srcset`** is now reported too, as an empty `src` was.
- **This record** gives fuller evidence for "an AI agent", "every step" and the switch.

After this review, the author shortened the text under the picture to one sentence, on line 15. It no
longer says which arrows the picture leaves out, or how the README's steps differ from its boxes.
