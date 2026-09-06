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
- Edit the document named by the user; otherwise update `docs/ARCHITECTURE.md`, the primary
  guide. `docs/ARCHITECTURE-old.md` is an archive, not a format reference or a second guide
  to update with code changes.
- Proposal notes explain a draft's status. Remove or revise them when adopting the guide
  so its introduction and closing notes correctly identify it as the primary document.

## Read before writing

- Read AGENTS.md, LEARNINGS.md, and the relevant parts of the primary guide (or its
  pre-rename filename above). The archived guide is for historical questions only.
- Read `src/`, the changed modules, and any relevant offline package. Use README.md,
  Makefile, Dockerfile, Compose, and documented cloud commands to establish what runs,
  where it runs, and why those options exist.
- Distinguish implemented behavior, optional configuration, simulated actions, and future
  plans. A documented cloud configuration is not proof of what is currently deployed.

## Reading order

Use this order for a new guide or a requested restructure. For routine maintenance, update
only affected sections; do not turn a small code change into a whole-document rewrite.

1. **Introduction:** explain the support problem with a concrete question, then walk through
   how DeployDesk checks the request, finds facts, drafts, checks the answer, and records
   evidence. Explain RAG and the answer graph in everyday language. State who benefits,
   what they receive, and what the demo's actions actually do. Give this enough space to
   make sense on a first read; do not restrict it to a two-sentence product summary.
2. **Features at a glance:** group functional features, search/RAG improvements, information
   security and approval controls, reliability/cost/operation, quality checks and improvement,
   and technology choices. Cover the implemented features across these groups, with a short
   explanation of the benefit of each. Include rate limits, access checks, secrets, traces,
   evaluation, and search optimization when present. State material limits beside the claim;
   demonstrate a thoughtful design through concrete behavior, not unsupported praise.
3. **How to read this page:** link the sections in reading order, so a new engineer can follow
   the whole guide or jump to the workflow they are changing.
4. **C4 Level 1 — system context:** users, DeployDesk, and outside systems; no internal modules,
   databases, or hosting details.
5. **C4 Level 2 — containers:** separately runnable programs and databases, each with its
   technology. Keep developer commands outside the deployed service.
6. **Why there are four run options:** compare terminal, local HTTP API, Docker, and Cloud Run
   in a table, then explain each with short bullets: purpose, request path, data, and access.
   Explain the shared implementation once. Distinguish how to call it, where it is hosted,
   which search store it uses, and which embedding mode it uses.
7. **C4 Level 3 — components:** major responsibilities inside the web-service process, with
   a table linking those responsibilities to files. Explain which code the CLI also reuses.
8. **Running live requests:** one answer graph, box explanations, request rules and limits,
   approval transitions, returned data/logs, and worked request sequences.
9. **Running evaluations and human review:** runners, saved evidence, judging, human labels,
   and a worked sequence. Identify outputs used by the improvement workflow.
10. **Running the self-improvement loop:** review stages, saved files, human decisions, and
    a worked fix. Distinguish the separate development program from the live answer graph.
11. **Preparing data and starting the service:** chunk loading, ranking, summaries, database
    setup, image build/startup, and the scope of readiness checks.
12. **Module reference, then decision records:** linked file responsibilities for lookup,
    followed by ADRs and further reading. Describe a release or deployed version only when
    the document has actually been checked against it.

## Writing and ownership

- Write for an engineer seeing this repository for the first time. Use short sentences,
  familiar words, and concrete examples; apply AGENTS.md's Plain language rules.
- Prefer bullets for features and explanations, tables for comparisons and decisions, and
  a numbered list for an ordered walkthrough. Avoid long paragraphs and nested lists.
- Under each C4 diagram, explain what it shows and what it deliberately leaves out.
  Name ambiguous choices, especially whether something is a separate process or code
  inside one. For example, embedded Chroma is not a running database server, and an
  offline command group is not one always-running service.
- The feature overview gives benefits; later sections explain mechanics. Link between
  them instead of repeating the same explanation or adding overlapping overview maps.
- Architecture owns structure and data flow. README owns complete operating commands and
  settings; explain why run options exist here and link to their steps there. ADRs own
  decision rationale. Docstrings own function contracts; link rather than restating them.
- A module reference should cover the files an engineer needs to find. Small helpers and
  command shims do not each need a diagram node or an artificial scenario for coverage.

## Diagrams

Follow [mermaid-c4/SKILL.md](mermaid-c4/SKILL.md) and its C4 conventions and palette.
C4 views show dependencies; worked sequences show calls in order. Keep the three C4
levels distinct rather than mixing modules, processes, and deployment platforms.

### The answer graph

- Keep **one horizontal graph**. Place `observe` above the main flow, with its return to
  `plan` along the top. Put `validate`, `abstain`, and `answer returned` on the right.
- Take nodes and routes from `compiled.get_graph().draw_mermaid()`. Reorder declarations
  and adjust Mermaid layout for readability, while preserving every registered route
  and the distinction between unconditional and router-selected connections.
- Explain every box directly below the diagram: its logic in plain language and where
  it goes next. Include the displayed exit and say which steps use Python rules or model
  calls. Explain arrow styles, colours, early exits, and retry routes.
- Distinguish a registered route from one current code can actually select. A drawn edge
  does not establish that dependency errors are caught. Repairs inside a node are not
  additional graph edges; explain their limits in the request rules.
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
