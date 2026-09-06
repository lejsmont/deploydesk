# Skill: plan-fix

Turn one approved improvement recommendation into a reviewable plan. The plan
is words only. Do not edit source files, write a patch, run a billable command,
or commit.

1. Read `AGENTS.md`, `LEARNINGS.md`, and the selected case in the configured
   loop directory's `cases.md`. Read the saved judge reason, diagnosis evidence,
   and the person's recommendation comment.
2. Confirm the recommendation decision is `approved`. Stop and explain when it
   is not.
3. Choose one of the five reviewed change kinds. If the person's comment asks
   for a reviewed kind, use it unless the saved evidence gives a concrete reason
   not to; make that reason clear in the proposed change.
4. Write a short `proposed_change`, a complete `implementer_prompt`, one frozen
   set metric, and `increase` or `decrease`. The implementer prompt names the
   failing behavior, the intended code and test work, and the free checks to run.
   It must not contain code or a patch.
5. Save the plan with `python3 -m improvement_loop.improve plan --case <case-id>` and the
   four values from step 4. Read the generated Markdown plan to check that it
   matches the saved case. Then stop for the person's plan approval.

The person reviews the plan with `python3 -m improvement_loop.improve approve-plan --case
<case-id> --decision approved` or rejects it with a one-sentence `--comment`.
