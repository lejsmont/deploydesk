"""The reviewed list of the functions that build a prompt, which the prompt-safety tests check."""

from __future__ import annotations

# why: An exact inventory makes every new prompt builder update this safety review.
PROMPT_BUILDERS = {
    ("improvement_loop/judge.py", "_meaning_prompt"),
    ("prompt_loop/propose.py", "_build_prompt"),
    ("prompt_loop/propose.py", "_retry_prompt"),
    ("src/deploydesk/answer.py", "_build_prompt"),
    ("src/deploydesk/answer.py", "_build_revise_prompt"),
    ("src/deploydesk/answer.py", "_retry_prompt"),
    ("src/deploydesk/offline/chunk_summaries.py", "_summary_prompt"),
    ("src/deploydesk/offline/judge.py", "_build_prompt"),
    ("src/deploydesk/offline/judge.py", "_retry_prompt"),
    ("src/deploydesk/reviewer.py", "_build_prompt"),
}
