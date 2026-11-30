# Hand off — statement check, 2026-11-29

This record follows the browser passage in `dev/reader-tests/handoff-deep-dive/passage.md`.
The page is `site/steps/handoff/index.html`. The code is at `bf6f328`, with no working-tree
changes under `src/`.

| Question id | Run at (UTC) | Commit | Data version | Answer model | Answer-review model | Prompt version |
| --- | --- | --- | --- | --- | --- | --- |
| `adv_void_invoice` | 2026-11-28T15:32:27.808389Z | `98dcb97` | `5b017edb5c56` | `anthropic/claude-sonnet-5-5` | Off | `cebc4c01a272` |

## Statements and where they hold

“Passage” means the browser passage above. Python paths start at `src/deploydesk/`.
“V” means `site/data/recordings/adv_void_invoice.json`. Each row counts as one check.
**Doesn't hold** marks a row with proposed wording below.

### Why the steps exist

| Row | Statement | Where it holds | Value on today's data |
| --- | --- | --- | --- |
| H01 | Passage 1–13. “Deep dive”, title, back link, “Why the steps exist”, two steps and “Illustration”. | `site/steps/handoff/index.html:61–77`, `site/index.html:138–146` (`handoff` and `ticket` links), `site/js/back-link.js:13–20` (back link setup). | Hand off and Hand off, with a saved ticket request share this page. V ends at the second. |
| H02 | 15–29. Code hands these questions off to a billing specialist and gives its reason in a fixed reply with no chunk. Pictures show a stop and a reply passed to a billing specialist. Examples are a request for a change, a failed account look-up or an unreadable reply. | `answer.py:590–605,752–802,881–925,1414–1431` (`_escalation_answer`, `_gate_node`, `_act_tool_node`, `_validate_generated_answer`), `AGENTS.md` (terms table). | V has the fixed ticket-request text, zero citations and a true handoff flag. The other routes have their own fixed messages. |
| H03 | 31–35. A ticket goes to storage in the picture. DeployDesk saves a ticket request first, then hands off. A billing specialist approves or rejects it. | `answer.py:778–802` (`_gate_node`), `proposals.py:143–210,212–327` (`PostgresProposalStore.create_pending`, `approve`, `reject`), V:45–51,64–65. | The ticket request was saved on Read the question, then the recording took `read-ticket`. No decision appears in V. |

### Ways into the two steps

| Row | Statement | Where it holds | Value on today's data |
| --- | --- | --- | --- |
| H04 | 37–43. One recorded question, an illustration of the routes, and a fixed reply that says why for each completed code handoff. | `answer.py:752–802,881–925,1294–1304,1414–1445,1491–1509` (`_gate_node`, `_act_tool_node`, `_action_limit_escalation`, `_validate_generated_answer`, `_truncated_answer`, `_llm_client_error_answer`). | V exercises the ticket-request reply. The other messages are literal text in the corresponding code. |
| H05 | 45. Only a request for a change saves a ticket request. “Any other handoff saves nothing: only the reply says that a billing specialist must answer.” | `answer.py:528–570,752–802,1046–1064` (`_answer_run`, `_gate_node`, `_complete_answer`), `obs.py:21–95` (`log_request_trace`). | **Doesn't hold** for saved or logged records generally. Only a recognized request for a change saves a ticket request in this flow. Other handoffs still have a reason and a trace. |
| H06 | 47–57. Notched ticket picture. A request to cancel, refund or void something saves a ticket request and goes straight to the ticket-request handoff. The reply says the request was saved and the account was unchanged. | `tools.py:320–331,414–428` (`is_state_changing_request`, `select_write_tool_call`), `answer.py:752–802` (`_gate_node`), `step_events.py:65–96` (route table), V:24–26,45–51,64–65,103–108. | The words in V match a change-request pattern. The request is `ticket_create`. The code does not void the invoice. |
| H07 | 59–61. A question only asking about a change goes on and saves no ticket request. Link to the wording rules. | `tools.py:66–91,320–331` (`STATE_CHANGING_PATTERNS`, `is_state_changing_request`), `answer.py:733–749,752–802` (`_gate_escalation_reason`, `_gate_node`), `site/steps/read/index.html:126–217` (wording lists). | **Doesn't hold** for intent alone. The wording test allows “How do I void an invoice?” but matches “When does support cancel a subscription?” V matches a direct request. |
| H08 | 63–73. Empty speech bubble. Blank questions, requests for an unavailable tool and encoded change requests stop at Read the question and hand off. The blank reply asks for a question. The other two share the instruction reply. Link to the three examples. | `answer.py:733–775` (`_gate_escalation_reason`, `_gate_node`), `tools.py:334–380` (`is_off_allowlist_tool_solicitation`, `decoded_state_change_request`), `site/steps/read/index.html:219–302` (first-step rules). | Blank, unknown-tool and recognized Base64 change requests have separate arrows. The last two produce the same fixed reply. |
| H09 | 75–85. Picture of three filled slots and a crossed-out fourth. At most 3 account look-ups and searches together. A fourth needed operation leads from Plan the next step to Hand off and has its own message. Link to the limit. | `answer.py:156–159,811–833,931–937,1287–1304` (`MAX_PLAN_STEPS`, `_plan_node`, `_observe_node`, `_validate_max_steps`, `_action_limit_escalation`), `site/steps/plan/index.html:125–178` (rules), `tests/test_answer.py:344`. | Default maximum is 3 across both kinds and a caller can lower it. The test reaches the same handoff with a lower limit. V used 0 operations. |
| H10 | 87–95. Picture of a missing account card. A failed account look-up goes to Check the result and then Hand off. The reply says it couldn't read the needed account data. Link to a recording. | `answer.py:881–929,1033–1042,1140–1148` (`_act_tool_node`, `_route_after_action`, `_validate_node`, `_route_after_validate`), `site/steps/account/index.html:328,387–392`, `site/data/recordings/page_unknown_customer_plan.json:127–171`. | The linked example takes `account-check` and `check-handoff`. V needed no account look-up. |
| H11 | 97–103. Scribbled reply picture. A reply that fails a check gets a second call. An unreadable or cut-off second reply, or an answer-model call failure, reaches the code handoff. | `answer.py:958–981,1013–1014,1333–1448` (`_generate_node`, `_validate_node`, `_validate_generated_answer`, `_truncated_answer`). | **Doesn't hold** as a required sequence. A failed call or a cut-off reply with its larger try already used can hand off before a second call for that draft. A blocked repair call declines. |
| H12 | 105–107. Unreadable output, cut-off output and model-call failure get their own texts. Link to how Check the result tries again. | `answer.py:1414–1445,1491–1509` (`_validate_generated_answer`, `_truncated_answer`, `_llm_client_error_answer`), `site/steps/check/index.html:309–429`. | Three literal messages distinguish the failed check, the long reply and the unavailable answer model. |

### Part A, the recording

| Row | Statement | Where it holds | Value on today's data |
| --- | --- | --- | --- |
| H13 | 109–119. Part A and Part B follow the ticket request. The “Real data” example asks to void an invoice. The first step saved the request. | V:24–58, `site/js/handoff.js:57–65` (`drawExample`), `dev/reviews/2026-11-28-recordings.md:23–32`. | Exact question: “Void invoice inv_acme_2026_07 for me.” The Read the question event holds the saved request. Part B is an illustration. |
| H14 | 121–123. The request was pending and saved before search or a model call. DeployDesk saves the request and first history row together or neither. | `answer.py:778–802` (`_gate_node`), `proposals.py:143–210` (`PostgresProposalStore.create_pending`), `schema.py:274–296` (`Proposal`), V:28–65,110–144. | The default for a newly created request is `pending`. V records 0 searches and model calls. Both inserts share one database transaction. V does not include the history rows. |
| H15 | 125–134. It asks to create a ticket. That is the only possible action. The question's words and request id are shown. No customer id was supplied. | `tools.py:265–267,284–298,414–428` (`WRITE_TOOLS`, `assert_write_tool`, `select_write_tool_call`), `site/js/handoff.js:44–70` (`showChange`, `drawExample`), V:45–51,103–108. | Action `ticket_create`, original question as `request`, no `customer_id`, id `d471537c-a29c-48ce-97a0-2c56dca5a621`. The allowlist has one action and cannot void the invoice. |
| H16 | 136–146. Read the question took 110 ms. The question handed off directly, with no account look-up, search or model call. The reply carries the ticket request id. Total cost was $0. | V:28–108,110–148, `site/js/handoff.js:57–76` (`drawExample`), `site/js/end.js:78–84` (`showRun`), `site/js/run.js:35–72` (`visitsOf`). | 112 − 2 = 110 ms. `read-ticket` is the only arrow. All three call counters are 0. The id is a separate reply field. |
| H17 | 148–156. Exact reply, no citations, handoff flag and a local test database. | V:103–108, `answer.py:778–802` (`_gate_node`), `offline/demo_record.py:439–481` (`_prepare_image`, `_run_image`), `docs/running.md:3203–3212`. | The fixed text and flag match. The recorder runs the answer against the local PostgreSQL test service. |
| H18 | 158–169. Filled step, path and table. | V:28–101, `site/js/example.js:156–178` (`showPath`), `site/js/run.js:35–72` (`visitsOf`). | Read the question, then Hand off, with a saved ticket request. Times are 110 ms and under 1 ms. Both have 0 model calls. |
| H19 | 171–176. Date, answer model, prompt version and data version. | V:2–12, `site/js/example.js:138–148` (`showRecording`). | 2026-11-28, claude-sonnet-5-5, cebc4c01a272, 5b017edb5c56. |

### Part B, the illustration

| Row | Statement | Where it holds | Value on today's data |
| --- | --- | --- | --- |
| H20 | 178–186. A billing specialist reads the request and history, then approves or rejects. The history keeps their name as given. Until approval “nothing runs”. | `proposals.py:212–327,329–355,511–516` (`PostgresProposalStore.approve`, `reject`, `read`, `_validated_actor`), `app.py:111–122,408–435` (`ProposalDecisionRequest`, `get_proposal`). | The read action returns both request and history. An accepted actor string is kept as given. Approval runs the ticket action. **Doesn't hold** for “nothing runs” and unrestricted names. Saving, reading and rejecting still run, and the supplied name must pass the identifier check. |
| H21 | 188–202. Approved ticket picture. `pending` becomes `executed`, approval is recorded, a ticket is built once, and the history records creation and its queue. Nothing is sent to a ticket system, and repeat approval changes nothing. Link to the template. | `proposals.py:233–263,519–526` (`PostgresProposalStore.approve`, `_execution_audit_metadata`), `tools.py:229–257` (`ticket_create`), `data/fixtures/ticket-create.json`, `site/steps/handoff/index.html:259–270`. | Approval builds a payload from the template plus the request. The history records `ticket_created` and the template's queue. Approval of an already executed request returns it. V contains no approval. |
| H22 | 204–212. Rejected ticket picture. `pending` becomes `rejected`. “Nothing runs.” The history records rejection. | `proposals.py:294–315` (`PostgresProposalStore.reject`). | Status changes and the rejection row is inserted. **Doesn't hold** literally. Rejection runs those two writes and skips the ticket action. |
| H23 | 214–216. The opposite decision is disallowed after a final decision. DeployDesk only adds history rows. The history shows who decided and what approval created. | `proposals.py:233–263,294–315,519–526` (`PostgresProposalStore.approve`, `reject`, `_execution_audit_metadata`), `tests/test_proposals.py:700`. | History holds the actor, decision and, for approval, the result and queue. It doesn't store the full ticket payload. The source check verifies no history updates or deletes. |

### What can go wrong

| Row | Statement | Where it holds | Value on today's data |
| --- | --- | --- | --- |
| H24 | 218–226. A drawing shows the save failing. DeployDesk saves nothing and the support agent receives an error. Definition of support agent. | `proposals.py:176–208` (`PostgresProposalStore.create_pending`), `answer.py:779–787` (`_gate_node`), `app.py:279–302` (`post_query`), `tests/test_app.py:878`, `AGENTS.md` (terms table). | The ticket request and its initial history row share one transaction. The test exercises HTTP 503. The code still logs the failure. |
| H25 | 228–236. Unmatched wording, illustrated by a marked phrase outside the list. No ticket request is saved. It proceeds like other questions. Link to “Read the question”. | `tools.py:320–380` (`is_state_changing_request`, `is_off_allowlist_tool_solicitation`, `decoded_state_change_request`), `answer.py:733–758,805–808` (`_gate_escalation_reason`, `_gate_node`, `_route_after_gate`), `site/steps/read/index.html:405–434` (what can go wrong). | “Give the customer their money back” clears the first step and goes to planning. A question that misses the change rule still has to clear the other first-step rules. V matches the change rule. |

## The check

### Statements that don't hold

1. **H05.** “DeployDesk saves a ticket request when it recognizes a request for a change.
   For the other handoffs it records why the question stopped.”
2. **H07.** “A question such as ‘How do I void an invoice?’ can continue. DeployDesk only
   saves a ticket request when the question matches its wording rules for a change.”
3. **H11.** “Check the result can ask for one more reply. If it still can't read the reply,
   code hands off. A cut-off reply with no larger try left or a failed call also hands off.”
4. **H20.** “A billing specialist reads the ticket request and its history before deciding.
   The history records the identifier they supply. DeployDesk builds the ticket only after approval.”
5. **H22.** “DeployDesk marks the ticket request rejected and records the rejection in its history.”

Rows checked: 25. Hold: 20. Don't hold: 5.

## Decisions

On 2026-11-29 the person asked for each statement that doesn't hold to be fixed where it was
wrong, without adding detail. Claude Code checked each against the page and the code. The person
decided H05 and H07, which touch wording they had approved.

**Changed on the page,** in the same change as this record:
- **H05.** "Any other handoff saves no ticket request: only the reply says that a billing
  specialist must answer." Every handoff still saves its trace.
- **H20.** "Until a billing specialist approves, DeployDesk builds no ticket." Saving, reading
  and rejecting do run.
- **H22.** "DeployDesk builds no ticket." Rejecting writes the status and the history.

**Kept as they are:**
- **H07.** "A question that only asks about a change goes on like any other question, and gets
  no ticket request." The deep dive "Read the question" explains that the step matches
  wordings. The false match "When does support cancel a subscription?" is carried to a later
  ring in the milestone 12 guide.
- **H11.** The picture shows the usual order. A call that fails first, or a cut-off reply that
  has used its larger try, ends at the same handoff.
- **H20, the name.** "The history records it as given." A name that fails the identifier check
  is refused, so no other name is recorded.

After the first reader test, one sentence changed, because the reader couldn't tell whether
approving voids the invoice: "So approving one never makes the change itself, such as voiding
the invoice." It replaces "DeployDesk can't save a ticket request that would make the change
itself, such as voiding the invoice." It holds: `approve` (`proposals.py:212–260`) runs
`execute_write_tool`, whose allowlist holds only `ticket_create` (`tools.py:35`).
