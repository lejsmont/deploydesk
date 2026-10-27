# Skill: pre-publication-review

Use this before opening a repository to new readers. Map the repository's code,
tests, documentation, and saved measurement reports before running the steps.
The procedure uses the repository's own commands and works without DeployDesk paths.

## Steps

1. Read the project's task guide, quality gate, review rules, and earlier findings.
   List the code and documents that this review covers. Record any historical files
   that may be read but may not be rewritten.
2. Run the project's normal quality gate, including its figure and relative-link
   checks. Run review-only scripts for unused code, similar blocks of at least the
   agreed line count, and unexecuted source lines. Keep raw tool output out of Git.
3. Review one module at a time. Ask one narrow question in each model pass:
   correctness and errors; dead code and duplication; names and flow; tests that
   cannot fail or repeat fixtures; then stale comments and docstrings. Ask two
   independent models when the project calls for them. Check each suggestion
   against the code and the script output.
4. After the documents stop changing, review one document at a time. Recheck
   relative links and figures. Run every command the README and `docs/running.md` give,
   in order, from a clean checkout, and record the output. Run the reader test in
   `write-for-readers.md` §5 on each document. Its questions ask what the product does. For a
   document that covers running it, they also ask how. The person who decides to publish is one
   of the readers. No reader may see the correct answers or another reader's answer. Have a reader describe each diagram, then compare the
   description with the text and the diagram's source.
5. Write a dated review record. Give each finding one line with severity, file
   and line, claim, decision, and reason. Link numeric claims to saved reports;
   record a reason for a design setting that has no measurement report. A person
   decides which model and script findings are real before a fix is accepted.

## Finding format and sorting

Use `blocker`, `should-fix`, or `nit`. Example:

`should-fix | path/file.py:42 | Repeated parser differs on empty text | fix in review task | One shared parser avoids different failures.`

Before a person sorts tool suggestions, record each as `unsorted | path | tool claim |
Decision: person checks in the review task`. The reason belongs on the line when the
person assigns a severity and decides whether to fix it.
An unrun line that refuses, limits, flags, or classifies is at least should-fix
until a test fails without it; a line count is never the reason to skip one.

Fix blockers and should-fix findings during the review, or record why a person
declined each one. A should-fix that waits names the milestone task that will fix it,
never "when the file is next edited". Fix a nit only when its file is already being edited. When the
same class appears at least three times, propose a test or another lasting check.
Record the decision on the same line as the finding so none disappear in a list.
