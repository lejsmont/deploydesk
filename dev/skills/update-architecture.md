# Skill: update-architecture (maintainer = implementer; enforced by reviewer)

Keep [docs/ARCHITECTURE.md](../../docs/ARCHITECTURE.md) accurate and easy for a new engineer
to follow, from the customer problem down to the code. Use the agreed structure, writing
style, and diagrams described below. Check existing claims against the current code
rather than copying them as permanent facts.

## When to use it and which file to edit

- Use this skill when a change adds, removes, or renames a module; changes a cross-module
  interaction; or changes a public function's signature or contract. Also use it for an
  explicit request to create, revise, or reorganize architecture documentation.
- For a code change that triggers none of those conditions, skip the architecture edit
  and do not record a no-op update.
- Leave out the parked self-improvement loop. Also leave out the offline tools that neither an
  evaluation run nor a pass of the prompt loop uses. AGENTS.md § Definition of done names them.
- Edit the document named by the user; otherwise update `docs/ARCHITECTURE.md`, the primary
  guide. Earlier versions are available in Git history.
- Proposal notes explain a draft's status. Remove or revise them when adopting the guide
  so its introduction and closing notes correctly identify it as the primary document.

## Read before writing

- Read AGENTS.md, LEARNINGS.md, and the relevant parts of the primary guide. Use Git history
  for historical questions.
- Read `src/`, the changed modules, and any relevant offline package. Use `docs/running.md`,
  Makefile, Dockerfile, Compose, and documented cloud commands to establish what runs,
  where it runs, and why those options exist.
- Distinguish implemented behavior, optional configuration, simulated actions, and future
  plans. A documented cloud configuration is not proof of what is currently deployed.

## Reading order

Use this order for a new guide or a requested restructure. For routine maintenance, update
only affected sections; do not turn a small code change into a whole-document rewrite.

1. **Introduction:** say what the page covers and who it is for. Walk through one question's
   steps in the README's terms. Explain RAG and the answer graph in everyday language. Say what
   approving a ticket request does in this demo. Link the README and the brief for the business
   problem; don't retell it.
2. **How to read this page:** link the sections in reading order. Add a "Words and code names"
   table for each term whose code name differs.
3. **Features at a glance:** give one table of the features that set DeployDesk apart, about ten.
   Each row says what the feature does and how, its limit where one matters, and where it is
   explained. Leave ordinary functions to the sections that explain them.
4. **C4 Level 1 — system context:** users, DeployDesk, and outside systems; no internal modules,
   databases, or hosting details.
5. **C4 Level 2 — containers:** programs and databases that run on their own, each with its
   technology. Keep developer commands outside the deployed service.
6. **Why there are five run options:** compare the five run options in a table. Explain each
   option's purpose, request path, data and access in short bullets. Explain the shared code
   once. Keep apart the way of calling it, the hosting, the search store and the search model.
7. **C4 Level 3 — components:** the main jobs inside the web-service process, with a table that
   links each job to its files. Say which code the terminal program also reuses.
8. **Answering a question:** one answer graph, then a walk through every box in the order a
   question meets it. Then answer review, returned data and logs, and worked questions.
9. **Ticket requests and approval:** how a ticket request is saved and decided, its states, and a
   worked request.
10. **Running evaluations:** a diagram of one run with its numbered steps, the code checks, the
    runners, and a worked sequence. Describe only what that run does.
11. **Improving the prompt files:** one pass of the prompt loop with its numbered steps, including
    how the judge model grades. Then where it keeps its state, and the review pages and the history
    file. Then a retest's three question groups and what each one catches, and a worked pass.
    Describe only what a pass does.
12. **Preparing data and starting the service:** loading passages, ranking, summaries, database
    setup, image build and startup, and what the readiness check covers.
13. **Module reference, then decision records:** tables of files grouped by package, then the
    ADRs and further reading. Describe a release or deployed version only when the document has
    actually been checked against it.

## Writing and ownership

- Follow `write-for-readers.md`: it sets the reader, when to show an example or a diagram, and
  when to use a list. Use tables for comparisons and decisions. Avoid nested lists.
- Under each C4 diagram, explain what it shows and what it deliberately leaves out.
  Name ambiguous choices, especially whether something is a separate process or code
  inside one. For example, embedded Chroma is not a running database server, and an
  offline command group is not one always-running service.
- The feature overview gives benefits; later sections explain mechanics. Link between
  them instead of repeating the same explanation or adding overlapping overview maps.
- Architecture owns structure and data flow. `docs/running.md` owns complete operating commands
  and settings; explain why run options exist here and link to their steps there. ADRs own
  decision rationale. Docstrings own function contracts; link rather than restating them.
- A module reference should cover the files an engineer needs to find. Small helpers and
  command shims do not each need a diagram node or an artificial scenario for coverage.

## Diagrams

Follow [mermaid-c4/SKILL.md](mermaid-c4/SKILL.md) and its C4 conventions and palette.
C4 views show dependencies; worked sequences show calls in order. Keep the three C4
levels distinct rather than mixing modules, processes, and deployment platforms.

### The answer graph

- Keep **one horizontal graph**. Keep the evidence loop (`plan`, `act_tool`, `act_retrieve`,
  `observe`) on the left, and `validate`, `abstain`, and `answer returned` on the right.
  Describe the layout as the render draws it.
- Take nodes and routes from `compiled.get_graph().draw_mermaid()`. Reorder declarations
  and adjust Mermaid layout for readability, while preserving every registered route
  and the distinction between unconditional and router-selected connections.
- Below the diagram, explain only the arrow styles and the colours.
- Then walk through every box, including the displayed exit. Give its logic and where it goes next.
- State each rule and limit once, in the box that applies it. Don't add a separate rules list.
- Say which steps use Python rules and which call a model.
- Distinguish a registered route from one current code can actually select. A drawn edge
  does not establish that dependency errors are caught. Repairs inside a box are not
  graph routes; explain their limits in that box.
- Minimize crossings, but preserve this single complete view rather than splitting it to
  satisfy the layout checker. A few crossings are accepted for this graph. If needed,
  add `%% mermaid-c4: allow CROSSING` with a short reason in this block only. Fix label
  collisions, edges through unrelated nodes, and unreadable colours; do not give them
  automatic exceptions or extend this exception to the C4 diagrams.

### Worked sequences

- Choose a small set covering the important workflows and distinct failure paths, including
  missing evidence and a request that waits for a person. Each sequence shows one path;
  explain a minor variant in bullets or give a substantial branch its own scenario.
- Keep each example beside its sequence, with matching names, order, and inputs. A special
  test configuration must be identified as such, not presented as the normal API behavior.
- For a graph-based sequence, give each visited node its own lifeline inside a transparent
  `box`. Its node set must match the example's `**Graph path:**` line. Keep at most six
  participants outside that box; avoid nested `alt`/`opt` branches.
- Mermaid sequence messages cannot contain a bare semicolon; encode a literal one as `#59;`.
  Participant ids cannot be sequence keywords, including differently capitalized versions.
  Use a distinct id and a readable label, such as `LoopJudge as loop judge`.

## Update and verify

1. Identify which feature claims, C4 elements, module entries, routes, or worked examples
   the change affects. Update those together; keep unrelated sections intact.
2. If a public contract changed, update its docstring and the affected architectural flow
   or example. Do not copy the full function contract into the guide.
3. Check file/section links and compare an edited answer graph's routes against the compiled
   graph, including conditional versus unconditional arrows and the displayed exit name.
4. Run the verifier against the document edited. For the main guide:
   `node dev/skills/mermaid-c4/tools/verify.mjs --render .c4-renders docs/ARCHITECTURE.md`.
   When editing a draft instead, substitute its actual path as the final argument.
   Iterate until it exits 0, using only the graph-specific crossing exception above.
5. Open light and dark renders of every changed diagram at original resolution. Check
   reading order, visible labels, and whether arrows make sense; automated checks alone
   do not establish readability. Report any accepted crossings with the check results.
6. Run `make check` and obtain the independent review required by AGENTS.md. Architecture
   tests must check the primary guide's current structure and graph, not archived headings
   or the old layout. When adopting the new guide, update any tests tied to the old format
   while retaining checks that compare documented routes and examples with the code.
   When editing a draft, do not claim tests targeting the main guide verify that draft.
   Keep documentation with its related code change for human review; do not auto-commit.
