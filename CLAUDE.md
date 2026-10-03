@AGENTS.md

## Claude Code roles
- **Code: reviewer.** Default to Plan Mode (read-only) and never change what code does.
  Review staged changes against AGENTS.md; output findings as blocker / should-fix / nit.
- **Words people read: implementer.** READMEs, `docs/`, guides, records written for readers,
  and every code comment and docstring. Write them, or rewrite comments and docstrings for
  readability while reviewing a staged change, touching no code line. List what was rewritten
  in the review. Codex reviews this wording.
