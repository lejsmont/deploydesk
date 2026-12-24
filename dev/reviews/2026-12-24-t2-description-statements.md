# A description for each page of the site: statement check, 2026-12-24

- **What it covers.** The 17 descriptions for T2 of `dev/milestones/milestone-14-front-door.md`. They
  are for each page's `description` and `og:description` tags.
- **Code checked.** HEAD was `4df026f`, before any page had these tags. The line numbers below are
  from that commit. Its `site/` is the same as in `98b5b65`, the last upload to `deploydesk.dev`.
- **Reader.** Someone who sees a link to the page on another site or in search results, and may
  never have heard of DeployDesk.
- **What counts as a finding.** A description that is false. The author chose easy reading over
  completeness, so one that leaves something out is no finding.
- **Descriptions checked.** Descriptions: 17. Findings: 0. They replace a longer first set, which no
  page ever held.

## The descriptions

The longest has 124 characters. The limit is 160.

| Page | Description | Characters |
| --- | --- | --- |
| `/` Home | An AI agent that answers billing questions for a made-up company. Watch it work, one step at a time. No login needed. | 117 |
| `/steps/read/` Read the question | The first step. Before any AI is used, simple rules spot requests to change something and pass them to a billing specialist. | 124 |
| `/steps/plan/` Plan the next step | Look something up, search, write or stop? Fixed rules choose DeployDesk's next step, not AI. | 92 |
| `/steps/account/` Look up the account | How DeployDesk looks up a customer's subscription or invoice, and what happens when the look-up fails. | 102 |
| `/steps/search/` Search the policies | How DeployDesk finds the right policy for a question: by meaning, and by matching words. | 88 |
| `/steps/draft/` Write a draft | AI writes a first draft from the question, the policies and the customer's account. Code checks every draft. | 108 |
| `/steps/check/` Check the result | Every draft is checked before it goes out. See what is checked, and what happens when a draft fails. | 100 |
| `/steps/review/` Review, if switched on | An optional second opinion: another AI model reads the draft before it goes out. Off by default. | 96 |
| `/steps/answer/` Answer, or a handoff that the draft wrote | The draft passed its checks. The support agent gets an answer, or hears that a billing specialist must reply. | 109 |
| `/steps/decline/` Decline | When DeployDesk can't answer, it says so and explains why, instead of guessing. | 79 |
| `/steps/handoff/` Hand off | Some questions need a human. See which ones DeployDesk passes straight to a billing specialist, and why. | 104 |
| `/policies/` Policies | The made-up billing policies behind DeployDesk's answers. Read them, and check its answers yourself. | 100 |
| `/account-records/` Account records | The made-up subscriptions and invoices that DeployDesk looks up. Use them to check its answers. | 95 |
| `/testing/` How DeployDesk is tested | How good are DeployDesk's answers? See its scores on 53 test questions, and what those scores can't show. | 105 |
| `/built/` How DeployDesk is built | The technology behind DeployDesk: Python, FastAPI and LangGraph, running on Google Cloud and Cloudflare. | 104 |
| `/prompt-loop/` The prompt loop | AI grades DeployDesk's answers and suggests changes to its instructions. A human decides which ones to keep. | 108 |
| `/cost/` Limits and cost | What each recorded question cost to answer, and the limits that stop DeployDesk from running too long. | 102 |

## Where each one holds

| Page | Where it holds | What was checked |
| --- | --- | --- |
| `/` | `src/deploydesk/answer.py:1685–1726`; `site/js/home.js:211–229`; `docs/discovery-brief.md:95` | The page steps through a recording one step at a time. It opens on recorded questions, which need no login, as `dev/reviews/2026-12-24-t1-readme-statements.md` records. "AI agent" was checked there too |
| `/steps/read/` | `src/deploydesk/answer.py:913–980, 1694–1699`; `src/deploydesk/tools.py:395–468` | The step runs first, before any search or model call. It compares wordings. A request to change something becomes a ticket request for a billing specialist, and is handed off |
| `/steps/plan/` | `_plan_node`, `src/deploydesk/answer.py:983–1013` | "Look something up, search, write or stop" are the function's four results. It calls no model |
| `/steps/account/` | `src/deploydesk/tools.py:34, 206–262`; `LOOK_UP_FAILURE_REPLIES`, `src/deploydesk/answer.py:219–225` | Two look-ups are allowed: a subscription and an invoice. The page shows the five ways to fail, and what the reply says for each |
| `/steps/search/` | `src/deploydesk/retrieve.py:227–261, 334–348` | The code finds the nearest chunks by meaning, and ranks the same chunks by matching words. It merges the two rankings |
| `/steps/draft/` | `_generate_node`, `src/deploydesk/answer.py:1101–1150` | The request holds the question, the policy chunks found and any account record. Each reply goes to the check |
| `/steps/check/` | `src/deploydesk/answer.py:507–571, 1476–1528` | A draft goes out only after it passes. The page shows the checks, the repairs and the decline |
| `/steps/review/` | `src/deploydesk/config.py:652–673`; `src/deploydesk/answer.py:1293–1311`; `dev/live-mode/service-env.yaml:8, 10` | With no `REVIEWER_MODEL` set, no second model is called. The live service and the recordings use a different model from the answer model |
| `/steps/answer/` | `src/deploydesk/answer.py:1196–1229, 1302–1307, 1357–1363` | Only a checked draft reaches this step. The draft's own field decides between an answer and a handoff |
| `/steps/decline/` | `src/deploydesk/answer.py:190, 201–218, 1241–1270` | The reply says that DeployDesk can't answer, and gives the reason |
| `/steps/handoff/` | `_gate_node`, `src/deploydesk/answer.py:947–980`; `src/deploydesk/tools.py:395–468` | Code hands off a request for a change or hostile wording at once. The page shows both, with the reason for each |
| `/policies/` | `src/deploydesk/offline/demo_data.py:197–225`; `site/js/policies.js:1–24`; `site/policies/index.html:35–36` | The page shows every policy document that the search reads. Policy documents: 30. One of them, "Customer Escalation Note", is a made-up customer message with hostile text, and says that it isn't a policy. A chunk that an answer cites has a link to this page |
| `/account-records/` | `site/js/account-records.js:27–40, 86–128`; `src/deploydesk/tools.py:228–262` | A look-up reads these subscriptions and invoices. A record that an answer uses has a link to this page |
| `/testing/` | `site/testing/index.html:213, 376`; `evals/reports/2026-11-05-reference-run.md`; `src/deploydesk/offline/eval.py:93–99` | Lines in `evals/datasets/golden_53.jsonl`: 53. The page gives the scores of three runs, and its last section says what the checks can't show |
| `/built/` | `src/deploydesk/answer.py:23–24`; `src/deploydesk/app.py:21`; `docs/running.md:979, 5948`; `dev/demo-design/hosting/wrangler.json:2–17` | DeployDesk's live service and the gateway run on Google Cloud. The site and its Worker run on Cloudflare |
| `/prompt-loop/` | `prompt_loop/judge.py:142`; `prompt_loop/propose.py:182`; `prompt_loop/result.py:340–376` | The judge model grades, and the proposer model suggests. "Its instructions" are DeployDesk's prompts. Code saves the choice made on the review page, and never chooses |
| `/cost/` | `site/cost/index.html:88, 325`; `site/data/limits.json`; `site/js/cost.js:232–257, 338–345` | The page works out a cost for each recording that `site/data/manifest.json` lists. Recordings: 11. The limits are on a question's time and on repeated steps |

## What some descriptions leave out

Each is true without the detail. The page itself gives it.

- **Home.** Live questions need an access code.
- **Read the question, and Hand off.** "Pass" means a handoff: the reply says that a billing
  specialist must answer. Only a request for a change is also saved as a ticket request. The live
  service keeps none.
- **Search the policies.** The search can miss the right policy.
- **Policies.** One of the 30 documents is a customer's message, kept to test hostile text.
- **How DeployDesk is built.** The parts on Cloudflare are in JavaScript, not Python.
- **Limits and cost.** A model call that has started can run past the time limit.

## Rules checked

- Each description is different, and none has more than 160 characters.
- No sentence has more than 25 words.
- None holds a double quotation mark, `&` or `<`, so each fits in a tag as it is.

Before the pages had these tags, the descriptions had two trials in a scratch copy of the
repository:

1. **As tags, on every page.** The tests of the site, of old paths and of wording passed.
   `tests/test_demo_sources.py` is one of them. It found no text from a policy or an account record in
   the Policies and Account records pages.
2. **As a paragraph on every page.** The wording test in `tests/test_demo_design.py` didn't read a
   description then. It read these paragraphs, and passed.

Two planted faults were caught: a listed word with a file name, and a policy document's title.

With the tags in place, a script compared both of them on every page with the table above. Pages: 17.
Differences: 0. The wording test now reads each page's description too.
